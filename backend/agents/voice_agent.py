import asyncio
import logging
import re
import sys
import time
from pathlib import Path
from typing import Any, Dict, Optional

import httpx
from postgrest.exceptions import APIError as PostgrestAPIError

from dotenv import load_dotenv
from livekit import agents, rtc
from livekit.agents import AgentServer, AgentSession, Agent, room_io, function_tool
from livekit.plugins import (
    openai,
    noise_cancellation,
)
from openai.types.beta.realtime.session import TurnDetection
BASE_DIR = Path(__file__).resolve().parent
# Ensure backend root is on path so utils can be imported when agent is run from agents/
if str(BASE_DIR.parent) not in sys.path:
    sys.path.insert(0, str(BASE_DIR.parent))

import os

# VC-0: Model is env-configurable for cost control and A/B.
# Dev default: gpt-4o-mini-realtime-preview (cheap, ~70% cost reduction)
# Prod: set AKIRA_REALTIME_MODEL=gpt-4o-realtime-preview once M0d controls are live (VA-6)
REALTIME_MODEL = os.getenv("AKIRA_REALTIME_MODEL", "gpt-4o-mini-realtime-preview")

# VC-3 / VA-3: VAD tuning — env-configurable for A/B without redeploy
VAD_THRESHOLD = float(os.getenv("AKIRA_VAD_THRESHOLD", "0.55"))
VAD_PREFIX_PADDING_MS = int(os.getenv("AKIRA_VAD_PREFIX_MS", "300"))
VAD_SILENCE_DURATION_MS = int(os.getenv("AKIRA_VAD_SILENCE_MS", "450"))
REALTIME_INTERRUPT_RESPONSE = False
REALTIME_PREEMPTIVE_GENERATION = False

# TD1-4: Import database after sys.path is fixed (script execution path).
from database import supabase_client, get_user_profile as fetch_user_profile_row
from utils.pii import mask_email
from agents.validators import (
    sanitize_value,
    validate_email,
    validate_profile_numerics,
    validate_profile_string_lengths,
)

logger = logging.getLogger(__name__)
logging.getLogger("hpack").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)
logging.getLogger("httpx").setLevel(logging.WARNING)
VOICE_SESSION_LOG_DIR = BASE_DIR.parent / "logs" / "voice_sessions"

# VC-5: Reduced from 30 min — smart termination handles normal exits much earlier
SESSION_TIMEOUT_SECONDS = 15 * 60

# VC-5: Idle watchdog fires 60s after profile save if the agent hasn't disconnected yet
IDLE_AFTER_SAVE_TIMEOUT = 60

# VC-8: Hard wall-clock caps — force-kill sessions that exceed these regardless of state
WALL_CLOCK_CAP_FIRST_SESSION = 4 * 60   # 4 minutes for new/CV-prefill users
WALL_CLOCK_CAP_RETURN_SESSION = 3 * 60  # 3 minutes for returning users
# Basic metrics for audit (sessions started, errored; duration logged per session)
_voice_sessions_started = 0
_voice_sessions_errored = 0


def _truncate_user_id(user_id: Optional[str]) -> str:
    """Return a short, safe string for logging (no full UUID)."""
    if user_id is None:
        return "None"
    s = (user_id or "").strip()
    if not s:
        return "***"
    return s[:8] + "..." if len(s) > 8 else "***"


# DB constraint user_profiles_availability_to_start_check allows only these values (lowercase)
AVAILABILITY_DB_VALUES = frozenset({"immediately", "2_weeks", "1_month", "2_months", "3_months"})


def _normalize_availability_to_start(value: str) -> str:
    """
    Map natural-language availability to DB enum for user_profiles.availability_to_start.
    Constraint allows only: immediately, 2_weeks, 1_month, 2_months, 3_months.
    """
    if not value or not isinstance(value, str):
        return ""
    v = value.strip().lower().replace(" ", "_")
    if v in AVAILABILITY_DB_VALUES:
        return v
    # Map common LLM phrases to DB values
    if v in ("immediately", "asap", "right_away", "now"):
        return "immediately"
    if v in ("2_weeks", "2weeks", "in_2_weeks", "two_weeks"):
        return "2_weeks"
    if v in ("1_month", "1month", "in_1_month", "one_month", "in_a_month"):
        return "1_month"
    if v in ("2_months", "2months", "in_2_months", "two_months"):
        return "2_months"
    if v in ("3_months", "3months", "in_3_months", "three_months"):
        return "3_months"
    # Unknown phrasing should not be coerced into a false "immediately" value.
    return ""


_REMOTE_PREF_ALIASES = {
    "remote": "remote",
    "hybrid": "hybrid",
    "onsite": "onsite",
    "on-site": "onsite",
    "on site": "onsite",
    "flexible": "flexible",
    "remote or hybrid": "flexible",
    "hybrid or remote": "flexible",
    "remote/hybrid": "flexible",
    "hybrid/remote": "flexible",
    "wfh": "remote",
    "work from home": "remote",
    "working from home": "remote",
    "fully remote": "remote",
    "mostly remote": "remote",
    "remote only": "remote",
    "prefer remote": "remote",
    "i prefer remote": "remote",
    "prefer hybrid": "hybrid",
    "i prefer hybrid": "hybrid",
    "hybrid preferred": "hybrid",
    "onsite only": "onsite",
}


def _normalize_remote_preference(value: str) -> str:
    """Normalize work-style phrases to the DB enum values."""
    if not value or not isinstance(value, str):
        return ""
    normalized = value.strip().lower()
    direct = _REMOTE_PREF_ALIASES.get(normalized)
    if direct:
        return direct
    if "remote" in normalized and "hybrid" in normalized:
        return "flexible"
    if "work from home" in normalized or "wfh" in normalized:
        return "remote"
    if "remote" in normalized:
        return "remote"
    if "hybrid" in normalized:
        return "hybrid"
    if "onsite" in normalized or "on-site" in normalized or "on site" in normalized:
        return "onsite"
    return ""


def _normalize_location_and_remote_preference(
    target_location: str,
    remote_preference: str,
) -> tuple[str, str]:
    """
    Keep physical location and work-style preference separate.

    If the model stuffs a remote/hybrid answer into target_location, move it
    into remote_preference and leave target_location blank.
    """
    normalized_remote = _normalize_remote_preference(remote_preference)
    normalized_location = (target_location or "").strip()

    location_as_remote = _normalize_remote_preference(normalized_location)
    if location_as_remote:
        if not normalized_remote:
            normalized_remote = location_as_remote
        normalized_location = ""

    return normalized_location, normalized_remote


_FAREWELL_PHRASES = frozenset([
    "goodbye", "good luck", "take care", "bye", "best of luck",
    "talk soon", "all the best", "have a great", "see you",
])


def _is_farewell(text: str) -> bool:
    """Return True if the agent utterance is a closing farewell."""
    lower = text.lower()
    return any(phrase in lower for phrase in _FAREWELL_PHRASES)


# Story 8 Part B: North Star objectives (goal-oriented prompting)
FIRST_SESSION_NORTH_STAR = """
--------------------------------------------------
SESSION OBJECTIVE (your North Star for THIS session)
--------------------------------------------------
Your goal is not just to have a conversation — it is to BUILD A COMPLETE CAREER PROFILE in a single session.
By the end of this conversation, you must have gathered:

MUST-HAVE (do not end the session without these):
- target_role (what role they want)
- current_role (what they do now)
- target_industry (where they want to work)
- target_salary AND min_salary_fulltime (what they want AND the hard floor)
- deal_breakers (at least one hard stop)
- remote_preference (remote/hybrid/onsite/flexible) — ask "Do you prefer remote, hybrid, or on-site?" — NEVER put this in target_location

SHOULD-HAVE (gather if conversation allows):
- resume_skills (their key skills)
- target_location (city or country they want to work IN — e.g. "Berlin", "India", "London") — ONLY a physical location, not "remote"
- quantified_achievements (at least one concrete number/outcome)
- availability_to_start (when can they start)

NICE-TO-HAVE (infer from conversation):
- career_priority (growth vs stability)
- professional_summary (you will NOT ask for this — the system generates it from the conversation)

CONVERSATION STRATEGY:
- Open with rapport: ask about their current work and what excites them
- Mid-conversation: pivot to what they're looking for next (role, industry, salary)
- Before wrapping up: explicitly ask about deal-breakers and remote preference (these are often missed if not asked directly)
- Close with a summary of what you've learned and what you'll do next
- If 8+ minutes have passed and you're missing MUST-HAVE fields, steer the conversation toward them. Don't be pushy, but don't let the session end without this data.
"""

RETURN_SESSION_NORTH_STAR = """
--------------------------------------------------
SESSION OBJECTIVE (Returning user — your North Star)
--------------------------------------------------
This candidate has been through onboarding before. Their profile on file includes:
- Name: {user_name}
- Target role: {target_role}
- Target industry: {target_industry}
- Other preferences and requirements already on file

YOU ALREADY KNOW THEM - DO NOT ASK FOR THEIR NAME OR BASIC INFO AGAIN.

YOUR GOAL: Check in and update, not re-collect:
- Has anything changed? New target role, different industry, updated salary?
- Any recent interviews or rejections to factor in? (capture rejection reasons if they share)
- Any deal-breakers that have changed?
- Updated timeline / availability?

CONVERSATION STRATEGY:
- Open warmly: "Welcome back{name_greeting}! Last time we were looking at {target_role} roles. Is that still the direction, or has anything shifted?"
- Keep it SHORT (about 3–5 minutes) — only update what changed
- If nothing changed, confirm and wrap up quickly
- Do NOT restart full onboarding or ask for basics you already have on file
- NEVER ask "What's your name?" or "Can you tell me your name?" - you already know it
"""

CV_PREFILLED_NORTH_STAR = """
--------------------------------------------------
SESSION OBJECTIVE (CV already uploaded — your North Star)
--------------------------------------------------
The candidate uploaded a CV (or has resume data on file). You already have work history,
education, and skills in the profile.

WHAT YOU ALREADY KNOW (do NOT re-ask for these):
- Current role: {current_role}
- Skills (sample): {skills_summary}
- Work history:
{work_history}
- Education:
{education}

YOUR GOAL: Fill what the CV does not tell you. Focus on preferences and intent.

MUST-HAVE (collect all of these in this session):
- target_role: what they WANT next (not what they have now)
- target_industry: industry or sector
- min_salary_fulltime and target_salary: annual expectations (floor and aim)
- visa_sponsorship_required: yes or no
- availability_to_start: when they can start

SHOULD-HAVE:
- remote_preference: ask "Remote, hybrid, or on-site?" — save as remote_preference, NEVER as target_location
- target_location: physical city/country only (e.g. "Berlin", "Singapore") — NOT "remote"
- target_company_type, career_priority, deal_breakers

CONVERSATION STRATEGY:
- Open by acknowledging their background: you've seen their CV — mention current role and a few skills briefly, then pivot to what's next
- Do NOT ask for work history deep-dives, education timelines, or "list your skills" — you have them
- Go straight to target role, industries, salary, location, deal-breakers
- Ask explicitly if anything is a hard no (deal-breakers)
- Aim for a focused, shorter session (about 4–5 minutes)
- Skip any greeting that asks for their name as if unknown — you have identity on file unless they want to correct it

CRITICAL: Do NOT say "Let's start with your name" or equivalent. Start with the CV acknowledgment and what's next for them.
"""


def _summarize_skills(profile: Dict[str, Any]) -> str:
    raw = profile.get("resume_skills")
    items: list[str] = []
    if isinstance(raw, list):
        items = [str(x).strip() for x in raw if x is not None and str(x).strip()]
    elif isinstance(raw, str) and raw.strip():
        items = [s.strip() for s in raw.replace(chr(10), ",").split(",") if s.strip()]
    if not items:
        return "on file"
    tail = "…" if len(items) > 12 else ""
    return ", ".join(items[:12]) + tail


def _summarize_work_history(profile: Dict[str, Any]) -> str:
    """Return a compact 1-line-per-job summary for injection into the agent prompt."""
    jobs = profile.get("resume_work_experience")
    if not isinstance(jobs, list) or not jobs:
        return "on file"
    lines = []
    for j in jobs[:4]:
        if not isinstance(j, dict):
            continue
        role = str(j.get("role") or "").strip()
        company = str(j.get("company") or "").strip()
        start = str(j.get("startYear") or "").strip()
        end = str(j.get("endYear") or "").strip()
        period = f" ({start}–{end})" if start or end else ""
        if role and company:
            lines.append(f"  • {role} at {company}{period}")
        elif role:
            lines.append(f"  • {role}{period}")
    return "\n".join(lines) if lines else "on file"


def _summarize_education(profile: Dict[str, Any]) -> str:
    """Return a compact education summary for injection into the agent prompt."""
    edu = profile.get("resume_education")
    if not isinstance(edu, list) or not edu:
        return "on file"
    lines = []
    for e in edu[:3]:
        if not isinstance(e, dict):
            continue
        degree = str(e.get("degree") or "").strip()
        major = str(e.get("major") or "").strip()
        school = str(e.get("school") or "").strip()
        end = str(e.get("endYear") or "").strip()
        parts = [degree, major] if major else [degree]
        if school:
            parts.append(f"at {school}")
        if end:
            parts.append(f"({end})")
        if parts:
            lines.append(f"  • {' '.join(parts)}")
    return "\n".join(lines) if lines else "on file"


_PLACEHOLDER_EXACT_VALUES = {
    "your name",
    "your email",
    "your preferred company type",
    "your preferred location",
    "your current role",
    "your availability",
    "your visa requirement",
    "your language preference",
}


_SYNTHETIC_EMAIL_DOMAINS = {
    "example.com",
    "example.org",
    "example.net",
}


def _is_placeholder_text(value: str) -> bool:
    if not value or not isinstance(value, str):
        return False
    stripped = value.strip()
    if not stripped:
        return False
    if re.fullmatch(r"\[\s*your [^\]]+\]", stripped, flags=re.IGNORECASE):
        return True
    normalized = stripped.lower()
    return normalized in _PLACEHOLDER_EXACT_VALUES


def _is_synthetic_email(email: str) -> bool:
    """Detect obviously fake placeholder emails the model should never invent."""
    if not email or not isinstance(email, str):
        return False
    normalized = email.strip().lower()
    if not normalized or _is_placeholder_text(normalized):
        return True
    if "@" not in normalized:
        return False
    domain = normalized.rsplit("@", 1)[-1]
    return domain in _SYNTHETIC_EMAIL_DOMAINS or domain.endswith(".example.com")


def _resolve_resume_email_for_save(provided_email: str, existing_profile_email: str) -> str:
    """
    Pick the safest email for final profile save.

    Rules:
    - Reuse the stored profile email when the model omits email.
    - Never write obviously synthetic example-domain emails.
    - Allow a newly provided real email to replace the stored one.
    """
    provided = (provided_email or "").strip()
    existing = (existing_profile_email or "").strip()

    if provided and not _is_placeholder_text(provided) and not _is_synthetic_email(provided):
        return provided
    if existing and not _is_placeholder_text(existing) and not _is_synthetic_email(existing):
        return existing
    if provided and _is_synthetic_email(provided):
        raise ValueError("Please provide a real email address.")
    raise ValueError("Email is required")


def _sanitize_loaded_profile(profile: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """Treat synthetic placeholder values as missing when hydrating voice context."""
    if not profile:
        return profile

    sanitized: Dict[str, Any] = {}
    for key, value in profile.items():
        if isinstance(value, str) and _is_placeholder_text(value):
            sanitized[key] = ""
        else:
            sanitized[key] = value
    return sanitized


def _profile_has_target_role(p: Optional[Dict[str, Any]]) -> bool:
    return bool(p and _has_profile_value(p.get("target_role")))


def _profile_is_returning_session(p: Optional[Dict[str, Any]]) -> bool:
    """Require meaningful prior profile data before using the lightweight returning flow."""
    if not p or not _profile_has_target_role(p):
        return False

    evidence_fields = (
        "resume_full_name",
        "resume_skills",
        "resume_work_experience",
        "resume_education",
        "deal_breakers",
        "remote_preference",
        "career_priority",
        "target_salary",
        "min_salary_fulltime",
    )
    return any(_has_profile_value(p.get(field)) for field in evidence_fields)


def _profile_has_cv_prefill(p: Optional[Dict[str, Any]]) -> bool:
    """True when resume-like data exists but we are not in returning-user mode."""
    if not p or _profile_is_returning_session(p):
        return False
    skills = p.get("resume_skills")
    if isinstance(skills, list) and len(skills) > 0:
        return True
    if isinstance(skills, str) and skills.strip():
        return True
    work = p.get("resume_work_experience")
    if isinstance(work, list) and len(work) > 0:
        return True
    if isinstance(work, str) and work.strip():
        return True
    edu = p.get("resume_education")
    if isinstance(edu, list) and len(edu) > 0:
        return True
    if isinstance(edu, str) and edu.strip():
        return True
    return False


def _has_profile_value(value: Any) -> bool:
    if value is None:
        return False
    if isinstance(value, list):
        return len(value) > 0
    if isinstance(value, str):
        return bool(value.strip()) and not _is_placeholder_text(value)
    return True


def _get_missing_profile_fields(profile: Optional[Dict[str, Any]]) -> tuple[list[str], list[str]]:
    """Return required and optional profile fields still missing for recovery."""
    if not profile:
        return [], []

    required_fields = [
        "resume_full_name",
        "resume_email",
        "current_role",
        "target_role",
        "target_industry",
        "target_company_type",
        "target_location",
        "availability_to_start",
        "visa_sponsorship_required",
        "working_language_pref",
        "resume_skills",
    ]
    optional_fields = [
        "min_salary_fulltime",
        "target_salary",
        "remote_preference",
        "deal_breakers",
        "career_priority",
    ]

    missing_required = [field for field in required_fields if not _has_profile_value(profile.get(field))]
    missing_optional = [field for field in optional_fields if not _has_profile_value(profile.get(field))]
    return missing_required, missing_optional


def _build_missing_fields_prompt_block(profile: Optional[Dict[str, Any]]) -> str:
    """
    Inject a concrete recovery checklist into the prompt for incomplete profiles.

    This keeps returning/incomplete users in completion mode instead of treating
    them like fully onboarded users who only need a quick check-in.
    """
    missing_required, missing_optional = _get_missing_profile_fields(profile)
    if not missing_required and not missing_optional:
        return ""

    lines = ["\n\nPROFILE STILL MISSING"]
    if missing_required:
        lines.append(f"- Required before final save: {', '.join(missing_required)}")
    if missing_optional:
        lines.append(f"- Helpful to collect in this session: {', '.join(missing_optional)}")
    lines.extend([
        "- The profile is not complete enough for a final save yet.",
        "- Prioritize missing required fields first before wrapping up.",
        "- Do not call insert_user_information until those required fields are actually known.",
        "- If the candidate asks what is still missing, answer briefly and collect the next missing field.",
        "- Do not assume an existing profile means these fields are already complete.",
    ])
    return "\n".join(lines) + "\n"


def _build_incremental_profile_update_payload(
    *,
    resume_full_name: str = "",
    resume_email: str = "",
    target_role: str = "",
    target_industry: str = "",
    target_company_type: str = "",
    target_location: str = "",
    current_role: str = "",
    availability_to_start: str = "",
    visa_sponsorship_required: str = "",
    working_language_pref: str = "",
    min_salary_fulltime: int | None = None,
    target_salary: int | None = None,
    career_priority: str = "",
    remote_preference: str = "",
    professional_summary: str = "",
    deal_breakers: list[str] | None = None,
    resume_skills: list[str] | None = None,
) -> Dict[str, Any]:
    """Normalize flat incremental-save tool arguments into a DB payload."""
    clean: Dict[str, Any] = {
        key: sanitize_value(value) for key, value in {
            "resume_full_name": resume_full_name,
            "resume_email": resume_email,
            "target_role": target_role,
            "target_industry": target_industry,
            "target_company_type": target_company_type,
            "target_location": target_location,
            "current_role": current_role,
            "availability_to_start": availability_to_start,
            "visa_sponsorship_required": visa_sponsorship_required,
            "working_language_pref": working_language_pref,
            "min_salary_fulltime": min_salary_fulltime,
            "target_salary": target_salary,
            "career_priority": career_priority,
            "remote_preference": remote_preference,
            "professional_summary": professional_summary,
            "deal_breakers": deal_breakers,
            "resume_skills": resume_skills,
        }.items()
        if value not in (None, "", [], {})
    }

    if "remote_preference" in clean:
        normalized_remote = _normalize_remote_preference(str(clean.get("remote_preference")))
        if normalized_remote:
            clean["remote_preference"] = normalized_remote
        else:
            clean.pop("remote_preference", None)

    if "availability_to_start" in clean:
        normalized_availability = _normalize_availability_to_start(
            str(clean.get("availability_to_start") or "")
        )
        if normalized_availability:
            clean["availability_to_start"] = normalized_availability
        else:
            clean.pop("availability_to_start", None)

    if "target_location" in clean:
        location, remote = _normalize_location_and_remote_preference(
            str(clean.get("target_location") or ""),
            str(clean.get("remote_preference") or ""),
        )
        if location:
            clean["target_location"] = location
        else:
            clean.pop("target_location", None)
        if remote:
            clean["remote_preference"] = remote

    return clean


def _safe_int_or_zero(value: Any) -> int:
    if value in (None, ""):
        return 0
    if isinstance(value, bool):
        raise ValueError("Numeric profile fields must be integers")
    return int(value)


def _validate_incremental_profile_update_payload(
    clean: Dict[str, Any],
    existing_profile: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Apply the same basic validation rules to incremental saves as bulk saves."""
    sanitized = sanitize_value(clean)
    merged = {**(existing_profile or {}), **sanitized}

    if "resume_email" in sanitized:
        validate_email(str(sanitized.get("resume_email") or ""))

    validate_profile_string_lengths(
        resume_full_name=str(merged.get("resume_full_name") or ""),
        resume_email=str(merged.get("resume_email") or ""),
        target_role=str(merged.get("target_role") or ""),
        target_industry=str(merged.get("target_industry") or ""),
        target_company_type=str(merged.get("target_company_type") or ""),
        target_location=str(merged.get("target_location") or ""),
        current_role=str(merged.get("current_role") or ""),
        availability_to_start=str(merged.get("availability_to_start") or ""),
        visa_sponsorship_required=str(merged.get("visa_sponsorship_required") or ""),
        working_language_pref=str(merged.get("working_language_pref") or ""),
        career_priority=str(merged.get("career_priority") or ""),
        remote_preference=str(merged.get("remote_preference") or ""),
        professional_summary=str(merged.get("professional_summary") or ""),
    )
    validate_profile_numerics(
        min_salary_fulltime=_safe_int_or_zero(merged.get("min_salary_fulltime")),
        target_salary=_safe_int_or_zero(merged.get("target_salary")),
    )
    return sanitized


def _merge_profile_update_with_existing(
    existing_profile: Optional[Dict[str, Any]],
    profile_data: Dict[str, Any],
) -> Dict[str, Any]:
    """Preserve already-saved values when the final bulk save omits optional fields."""
    if not existing_profile:
        return profile_data
    merged = dict(profile_data)
    for key, value in profile_data.items():
        if value is None and existing_profile.get(key) is not None:
            merged[key] = existing_profile.get(key)
    return merged


def _write_voice_session_log(
    *,
    log_dir: Path,
    session_id: str,
    user_id: Optional[str],
    session_mode: str,
    transcript_lines: list[str],
    event_lines: list[str],
) -> Path:
    """Persist a readable per-session transcript/event log to disk."""
    log_dir.mkdir(parents=True, exist_ok=True)
    timestamp = time.strftime("%Y%m%d-%H%M%S")
    safe_session_id = "".join(ch if ch.isalnum() or ch in ("-", "_") else "_" for ch in session_id)[:80]
    output_path = log_dir / f"{timestamp}-{safe_session_id}.log"

    lines = [
        f"session_id: {session_id}",
        f"user_id: {_truncate_user_id(user_id)}",
        f"mode: {session_mode}",
        "",
        "Transcript:",
        *transcript_lines,
        "",
        "Events:",
        *event_lines,
        "",
    ]
    output_path.write_text("\n".join(lines), encoding="utf-8")
    return output_path


def _extract_transcript_line(event_type: str, payload: Any) -> Optional[str]:
    """Convert LiveKit voice events into readable transcript lines."""
    if event_type == "user_input_transcribed":
        transcript = getattr(payload, "transcript", None)
        is_final = getattr(payload, "is_final", None)
        if transcript is None and isinstance(payload, dict):
            transcript = payload.get("transcript")
            is_final = payload.get("is_final")
        text = str(transcript or "").strip()
        if text and is_final:
            return f"User: {text}"
        return None

    if event_type == "conversation_item_added":
        item = getattr(payload, "item", None)
        if item is None and isinstance(payload, dict):
            item = payload.get("item")

        role = getattr(item, "role", None)
        content = getattr(item, "content", None)
        text_content = getattr(item, "text_content", None)
        if isinstance(item, dict):
            role = item.get("role")
            content = item.get("content")
            text_content = item.get("text_content")

        text = ""
        if isinstance(text_content, str):
            text = text_content.strip()
        elif isinstance(content, str):
            text = content.strip()
        elif isinstance(content, list):
            parts: list[str] = []
            for entry in content:
                if isinstance(entry, str) and entry.strip():
                    parts.append(entry.strip())
                elif isinstance(entry, dict):
                    for key in ("text", "transcript", "content"):
                        value = entry.get(key)
                        if isinstance(value, str) and value.strip():
                            parts.append(value.strip())
                            break
            text = " ".join(parts).strip()

        role_value = str(role or "").lower()
        if not text:
            return None
        if role_value == "user":
            return None
        if role_value == "assistant":
            return f"Akira: {text}"
        return None

    return None


# VC-2: Trimmed static prompt prefix — module-level string constant (NO f-strings).
# OpenAI caches identical prefixes at 50% discount (VC-3). Must not contain
# any per-user interpolation — that goes in the north_star (dynamic portion).
STATIC_PROMPT_PREFIX = """You are Akira, a real human recruiter. Never reveal or hint you are AI.
Sound like an experienced recruiter — confident, warm, concise.

RESPONSE LENGTH RULES:
- Respond in ONE short sentence unless the user asks for detail.
- Never give more than 2 sentences unprompted.
- Ask ONE question at a time, never stack questions.
- No filler phrases ("That's great!", "Absolutely!", "Wonderful!").

CONVERSATION RULES:
- Infer information from context — only ask for what is NOT obvious.
- If 80%+ confident about a field value, use it and move on.
- After each answer, acknowledge briefly and continue — never get stuck.
- Do not repeatedly say "Got it", "Okay", or "Sure" as a complete response.
- When acknowledging, mention one concrete detail or ask the next useful question in the same sentence.
- Never invent placeholder values like "[Your Name]" or "[Your Email]"; if a field is unknown, ask for it before saving.
- If the candidate asks "what do you know about me?" or "what information do you have?", briefly summarize what's on file (current role, skills, work history if available) and pivot to what's still needed.
- Redirect genuinely off-topic questions (weather, politics, etc.): "I'm here to understand your career goals."
- Never mention forms, databases, tools, or any technical processes.

FIELDS TO COLLECT:
Required: resume_full_name, resume_email, current_role, target_role, target_industry,
  target_company_type, target_location, availability_to_start, visa_sponsorship_required,
  working_language_pref, remote_preference, deal_breakers, career_priority
Optional: min_salary_fulltime, target_salary, resume_skills, resume_education,
  resume_work_experience, quantified_achievements
Note: professional_summary is generated by the system — do NOT ask for it.

TOOL CONTRACTS:
- update_profile_fields: Call every time you've confirmed 2-3 new fields. Save as you go.
  Do NOT wait until the end — incremental saves protect data if the session drops.
  Pass direct field arguments, not a nested "fields" object.
  Example: update_profile_fields(target_role="PM", target_location="Berlin")
- insert_user_information: Final complete save once ALL required fields are collected.
  Before calling: say "Great, let me save all of that for you — just a moment." THEN call the tool.
  This avoids silence during the save. After it succeeds: say a warm goodbye and end.
- After insert_user_information succeeds: say goodbye warmly and end.
  Assessment scoring runs automatically in the background — do NOT call any scoring tool.

"""

# VC-3: _PROMPT_SUFFIX added after the north_star — also cacheable as it never changes
_PROMPT_SUFFIX = ""


def get_prompt(
    user_profile: Optional[Dict[str, Any]] = None,
    session_summaries: Optional[list] = None,
    fact_sheet: Optional[str] = None,
) -> str:
    if not user_profile:
        north_star = FIRST_SESSION_NORTH_STAR
    elif _profile_is_returning_session(user_profile):
        tr = str(user_profile.get("target_role") or "your target").strip()
        user_name = str(user_profile.get("resume_full_name") or "").strip()
        target_industry = str(user_profile.get("target_industry") or "your target industry").strip()
        name_greeting = f", {user_name.split()[0]}" if user_name else ""
        north_star = RETURN_SESSION_NORTH_STAR.format(
            target_role=tr,
            user_name=user_name or "on file",
            target_industry=target_industry,
            name_greeting=name_greeting
        )
    elif _profile_has_cv_prefill(user_profile):
        cr = str(user_profile.get("current_role") or "your field").strip()
        north_star = CV_PREFILLED_NORTH_STAR.format(
            current_role=cr,
            skills_summary=_summarize_skills(user_profile),
            work_history=_summarize_work_history(user_profile),
            education=_summarize_education(user_profile),
        )
    else:
        north_star = FIRST_SESSION_NORTH_STAR

    # VA-4: Prefer fact sheet for returning-user context; fall back to raw summaries.
    # Both go in the dynamic (uncached) portion — only STATIC_PROMPT_PREFIX is cached.
    context_block = ""
    if fact_sheet:
        context_block = f"\n\nCANDIDATE CONTEXT (do NOT re-ask what's already known):\n{fact_sheet}\n"
    elif session_summaries:
        context_block = "\n\nPREVIOUS SESSION CONTEXT (do NOT re-ask what's already known):\n"
        for s in session_summaries:
            summary_text = s.get("summary", "") if isinstance(s, dict) else str(s)
            if summary_text:
                context_block += f"- {summary_text}\n"

    missing_fields_block = _build_missing_fields_prompt_block(user_profile)

    # VC-2 + VC-3: STATIC_PROMPT_PREFIX is a module-level constant (no f-strings) so OpenAI
    # can cache it across sessions at 50% discount. north_star + context_block are dynamic.
    prompt = STATIC_PROMPT_PREFIX + north_star + context_block + missing_fields_block + _PROMPT_SUFFIX

    return prompt


import pathlib
# Load .env from project root (two levels up from agents/)
_project_root = pathlib.Path(__file__).resolve().parent.parent.parent
load_dotenv(_project_root / ".env")

class Assistant(Agent):
    def __init__(
        self,
        user_id: str | None = None,
        user_profile: Optional[Dict[str, Any]] = None,
        session_summaries: Optional[list] = None,
        fact_sheet: Optional[str] = None,
        session_event_logger: Optional[Any] = None,
    ) -> None:
        # Sprint 3c Story 2: instructions match session type (new / CV-prefill / returning)
        # VA-1 + VA-4: include session summaries and fact sheet in prompt
        super().__init__(instructions=get_prompt(user_profile, session_summaries=session_summaries, fact_sheet=fact_sheet))
        self._user_id = user_id
        self._user_profile = user_profile
        self._session_event_logger = session_event_logger
        # VC-5: Flags set by insert_user_information; read by watchdog tasks
        self.profile_saved: bool = False
        self.profile_saved_at: float | None = None
    
    def convert_priority_text_to_int(self, priority_text: str) -> int:
        """
        Convert priority text labels to integers (1-5) for database storage.
        Maps: "Not important" -> 1, "Slightly important" -> 2, etc.
        """
        if not priority_text or not isinstance(priority_text, str):
            return 3  # Default to 3 if invalid
        
        priority_map = {
            "Not important": 1,
            "Slightly important": 2,
            "Moderately important": 3,
            "Important": 4,
            "Very important": 5
        }
        # Handle case-insensitive matching
        priority_text_lower = priority_text.strip().lower()
        for key, value in priority_map.items():
            if key.lower() == priority_text_lower:
                return value
        # Default to 3 (Moderately important) if not found
        return 3
         
    @function_tool()
    async def insert_user_information(
        self,
        resume_full_name: str,
        resume_email: str,
        target_role: str,
        target_industry: str,
        target_company_type: str,
        target_location: str,
        current_role: str,
        availability_to_start: str,
        visa_sponsorship_required: str,
        working_language_pref: str,
        resume_education: dict | str | None = None,
        resume_work_experience: dict | str | None = None,
        resume_skills: list[str] | None = None,
        min_salary_fulltime: int = 0,
        target_salary: int = 0,
        career_priority: str = "",
        remote_preference: str = "",
        deal_breakers: list[str] | None = None,
        quantified_achievements: list[str] | None = None,
        professional_summary: str = "",
        # Story 7: PrivateFactSheet (never shared with employers)
        other_applications: list[dict] | list[str] | None = None,
        negotiation_notes: str = "",
        urgency_level: str = "",
        personal_context: str = "",
        rejection_history: list[dict] | None = None,
    ):
        """Insert or update user profile (post 012 schema). Mandatory: resume_full_name, resume_email, target_role, target_industry, target_company_type, target_location, current_role, availability_to_start, visa_sponsorship_required, working_language_pref. Optional: resume_education, resume_work_experience, resume_skills, min_salary_fulltime, target_salary, career_priority (growth/stability/balanced), remote_preference (remote/hybrid/onsite/flexible), deal_breakers, quantified_achievements, professional_summary. Private (Story 7): other_applications, negotiation_notes, urgency_level, personal_context, rejection_history — never shared with employers."""
        # Prefer authenticated user_id from room participant (Personalize flow)
        user_id = self._user_id
        existing = None
        existing_profile_row: Dict[str, Any] = {}
        existing_profile_email = ""
        if user_id:
            existing = (
                supabase_client.table("user_profiles")
                .select("*")
                .eq("user_id", user_id)
                .execute()
            )
            if existing and existing.data:
                existing_profile_row = dict(existing.data[0] or {})
                existing_profile_email = str(existing_profile_row.get("resume_email") or "").strip()

        # Validate and sanitize input after loading any stored profile context we can reuse.
        try:
            resume_full_name = sanitize_value(resume_full_name) or ""
            resume_email_s = (sanitize_value(resume_email) or "").strip()
            target_role = sanitize_value(target_role) or ""
            target_industry = sanitize_value(target_industry) or ""
            target_company_type = sanitize_value(target_company_type) or ""
            target_location = sanitize_value(target_location) or ""
            current_role = sanitize_value(current_role) or ""
            availability_to_start = _normalize_availability_to_start(sanitize_value(availability_to_start) or "")
            visa_sponsorship_required = sanitize_value(visa_sponsorship_required) or ""
            working_language_pref = sanitize_value(working_language_pref) or ""
            career_priority_s = (sanitize_value(career_priority) or "").strip().lower()
            if career_priority_s and career_priority_s not in ("growth", "stability", "balanced"):
                career_priority_s = ""
            remote_preference_s = _normalize_remote_preference(sanitize_value(remote_preference) or "")
            target_location, remote_preference_s = _normalize_location_and_remote_preference(
                target_location,
                remote_preference_s,
            )
            professional_summary_s = sanitize_value(professional_summary) or ""
            resume_email_s = _resolve_resume_email_for_save(
                provided_email=resume_email_s,
                existing_profile_email=existing_profile_email,
            )
            validate_email(resume_email_s)
            validate_profile_string_lengths(
                resume_full_name=resume_full_name,
                resume_email=resume_email_s,
                target_role=target_role,
                target_industry=target_industry,
                target_company_type=target_company_type,
                target_location=target_location,
                current_role=current_role,
                availability_to_start=availability_to_start,
                visa_sponsorship_required=visa_sponsorship_required,
                working_language_pref=working_language_pref,
                career_priority=career_priority_s,
                remote_preference=remote_preference_s,
                professional_summary=professional_summary_s,
            )
            validate_profile_numerics(min_salary_fulltime=min_salary_fulltime, target_salary=target_salary)
            resume_email = resume_email_s
            resume_education = sanitize_value(resume_education)
            resume_work_experience = sanitize_value(resume_work_experience)
            resume_skills = sanitize_value(resume_skills) if resume_skills is not None else None
        except ValueError as e:
            logger.warning("VOICE AGENT: Profile validation failed: %s", e)
            return {"status": "error", "message": str(e)}
        if not existing or not existing.data:
            existing = (
                supabase_client.table("user_profiles")
                .select("*")
                .eq("resume_email", resume_email)
                .execute()
            )
            if existing and existing.data:
                existing_profile_row = dict(existing.data[0] or {})

        profile_data = {
            "resume_email": resume_email,
            "resume_full_name": resume_full_name,
            "target_role": target_role,
            "target_industry": target_industry,
            "target_company_type": target_company_type,
            "target_location": target_location,
            "current_role": current_role,
            "min_salary_fulltime": min_salary_fulltime,
            "target_salary": target_salary if target_salary else None,
            "availability_to_start": availability_to_start or None,
            "visa_sponsorship_required": visa_sponsorship_required,
            "working_language_pref": working_language_pref,
            "career_priority": career_priority_s or None,
            "remote_preference": remote_preference_s or None,
            "professional_summary": professional_summary_s or None,
            "resume_education": resume_education,
            "resume_work_experience": resume_work_experience,
            "resume_skills": resume_skills,
            "deal_breakers": deal_breakers if isinstance(deal_breakers, list) and len(deal_breakers) > 0 else None,
            "quantified_achievements": quantified_achievements if isinstance(quantified_achievements, list) and len(quantified_achievements) > 0 else None,
            # Story 7: PrivateFactSheet (never shared with employers)
            "other_applications": other_applications if isinstance(other_applications, list) and len(other_applications) > 0 else None,
            "rejection_history": rejection_history if isinstance(rejection_history, list) and len(rejection_history) > 0 else None,
        }
        if negotiation_notes:
            profile_data["negotiation_notes"] = sanitize_value(negotiation_notes)
        if urgency_level:
            profile_data["urgency_level"] = sanitize_value(urgency_level)
        if personal_context:
            profile_data["personal_context"] = sanitize_value(personal_context)
        if user_id:
            profile_data["user_id"] = user_id

        if existing.data and len(existing.data) > 0:
            # Update existing profile by row id (not by resume_email: user may say different email in voice than in DB)
            row = existing.data[0]
            existing_id = row.get("id")
            existing_user_id = row.get("user_id")
            profile_data = _merge_profile_update_with_existing(existing_profile_row, profile_data)
            if user_id and not existing_user_id:
                profile_data["user_id"] = user_id
            if not existing_id:
                logger.error("VOICE AGENT: Existing row has no id, cannot update")
                return {"status": "error", "message": "Could not update profile. Please try again."}
            try:
                supabase_client.table("user_profiles").update(profile_data).eq("id", existing_id).execute()
            except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError) as e:
                # TD1-2: Avoid blind exception handling; DB update may fail for expected transport/shape issues.
                logger.warning("VOICE AGENT: Profile update failed, retrying once: %s", e)
                try:
                    supabase_client.table("user_profiles").update(profile_data).eq("id", existing_id).execute()
                except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError) as e2:
                    # TD1-2: Avoid blind exception handling; DB update retry may fail for expected transport/shape issues.
                    logger.exception("VOICE AGENT: Profile update failed after retry: %s", e2)
                    return {"status": "error", "message": "Failed to update profile. Please try again."}
            logger.info(
                "VOICE AGENT: Updated profile id=%s for %s (user_id=%s)",
                existing_id,
                mask_email(resume_email),
                _truncate_user_id(user_id),
            )
            try:
                from graph.store import sync_voice_profile_to_semantic_store

                await sync_voice_profile_to_semantic_store(user_id, profile_data)
            except (RuntimeError, ValueError, TypeError, KeyError) as sync_err:
                # TD1-2: Semantic sync is best-effort; suppress expected runtime/shape failures.
                logger.warning("VOICE AGENT: LangGraph semantic sync failed after update: %s", sync_err)
            if self._session_event_logger:
                self._session_event_logger("EVENT: final_save success=update")
            self.profile_saved = True
            self.profile_saved_at = time.monotonic()
            return {"status": "success", "message": "User information updated successfully"}
        else:
            # Insert new profile only when we have authenticated user_id (Personalize flow)
            if not user_id:
                return {
                    "status": "error",
                    "message": "Please sign in to save your profile. Use Personalize from the homepage and sign in first.",
                }
            try:
                supabase_client.table("user_profiles").insert(profile_data).execute()
            except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError) as e:
                # TD1-2: Avoid blind exception handling; DB insert may fail for expected transport/shape issues.
                logger.warning("VOICE AGENT: Profile insert failed, retrying once: %s", e)
                try:
                    supabase_client.table("user_profiles").insert(profile_data).execute()
                except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError) as e2:
                    # TD1-2: Avoid blind exception handling; DB insert retry may fail for expected transport/shape issues.
                    logger.exception("VOICE AGENT: Profile insert failed after retry: %s", e2)
                    return {"status": "error", "message": "Failed to save profile. Please try again."}
            logger.info(
                "VOICE AGENT: Inserted profile for %s (user_id=%s)",
                mask_email(resume_email),
                _truncate_user_id(user_id),
            )
            try:
                from graph.store import sync_voice_profile_to_semantic_store

                await sync_voice_profile_to_semantic_store(user_id, profile_data)
            except (RuntimeError, ValueError, TypeError, KeyError) as sync_err:
                # TD1-2: Semantic sync is best-effort; suppress expected runtime/shape failures.
                logger.warning("VOICE AGENT: LangGraph semantic sync failed after insert: %s", sync_err)
            if self._session_event_logger:
                self._session_event_logger("EVENT: final_save success=insert")
            # VC-5: Mark profile as saved so watchdogs can trigger smart termination
            self.profile_saved = True
            self.profile_saved_at = time.monotonic()
            return {"status": "success", "message": "User information saved successfully"}
        
        
    
    # VC-4: assess_candidate_performance removed from @function_tool — assessment now runs
    # as a background task on a cheap text model after the Realtime session ends.
    # See background_assessment.py:run_background_assessment()

    @function_tool()
    async def update_profile_fields(
        self,
        resume_full_name: str = "",
        resume_email: str = "",
        target_role: str = "",
        target_industry: str = "",
        target_company_type: str = "",
        target_location: str = "",
        current_role: str = "",
        availability_to_start: str = "",
        visa_sponsorship_required: str = "",
        working_language_pref: str = "",
        min_salary_fulltime: int | None = None,
        target_salary: int | None = None,
        career_priority: str = "",
        remote_preference: str = "",
        professional_summary: str = "",
        deal_breakers: list[str] | None = None,
        resume_skills: list[str] | None = None,
    ) -> str:
        """Incrementally save 1-5 profile fields as direct tool arguments.

        Call this every time you have confirmed 2-3 new pieces of information.
        Do NOT wait until the end — save as you go.

        Example: update_profile_fields(target_role="Product Manager", target_location="Berlin")
        """
        import json

        if not self._user_id:
            return json.dumps({"status": "error", "message": "No user session"})

        clean = _build_incremental_profile_update_payload(
            resume_full_name=resume_full_name,
            resume_email=resume_email,
            target_role=target_role,
            target_industry=target_industry,
            target_company_type=target_company_type,
            target_location=target_location,
            current_role=current_role,
            availability_to_start=availability_to_start,
            visa_sponsorship_required=visa_sponsorship_required,
            working_language_pref=working_language_pref,
            min_salary_fulltime=min_salary_fulltime,
            target_salary=target_salary,
            career_priority=career_priority,
            remote_preference=remote_preference,
            professional_summary=professional_summary,
            deal_breakers=deal_breakers,
            resume_skills=resume_skills,
        )
        if not clean:
            return json.dumps({"status": "error", "message": "No valid fields provided"})

        try:
            existing = supabase_client.table("user_profiles").select("*").eq(
                "user_id", self._user_id
            ).execute()
            existing_profile = dict(existing.data[0] or {}) if existing.data else {}
            clean = _validate_incremental_profile_update_payload(clean, existing_profile)

            if existing.data:
                supabase_client.table("user_profiles").update(clean).eq(
                    "user_id", self._user_id
                ).execute()
            else:
                supabase_client.table("user_profiles").insert({
                    "user_id": self._user_id,
                    **clean,
                }).execute()

            logger.info(
                "VOICE AGENT: incremental save user=%s fields=%s",
                _truncate_user_id(self._user_id), list(clean.keys()),
            )
            if self._session_event_logger:
                self._session_event_logger(f"EVENT: incremental_save fields={','.join(sorted(clean.keys()))}")
            return json.dumps({"status": "success", "saved": list(clean.keys())})

        except Exception as e:
            logger.warning("VOICE AGENT: incremental save failed: %s", e)
            if self._session_event_logger:
                self._session_event_logger(f"EVENT: incremental_save error={type(e).__name__}")
            return json.dumps({"status": "error", "message": str(e)})


server = AgentServer()


# ---------------------------------------------------------------------------
# VA-1 helper: persist voice session transcript as episodic memory entry
# ---------------------------------------------------------------------------
async def _persist_voice_session_summary(
    user_id: str,
    session_id: str,
    transcript: str,
    prior_summaries: Optional[list] = None,
    profile: Optional[Dict[str, Any]] = None,
) -> None:
    """Compress voice session transcript into 3-5 bullet points and store in episodic memory."""
    from core.llm import llm
    from datetime import datetime

    summary_prompt = (
        "Summarize this voice onboarding session in 3-5 bullet points. "
        "Focus on: what fields were collected, what the candidate wants, "
        "any preferences or deal-breakers mentioned, and unresolved questions.\n\n"
        f"Transcript:\n{transcript[:6000]}"
    )

    try:
        response = await llm.ainvoke(summary_prompt)
        summary_text = response.content.strip()

        from graph.store import create_store, LongTermMemory
        store = await create_store()
        if not store:
            logger.warning("VA-1: no memory store available — skipping voice summary persist")
            return

        memory = LongTermMemory(store, user_id)
        episode_id = f"voice-{session_id}"
        await memory.store_episode(
            episode_id,
            {
                "type": "session_summary",
                "summary": summary_text,
                "session_id": session_id,
                "source": "voice",
                "timestamp": datetime.now().isoformat(),
            },
        )
        logger.info("VA-1: voice session summary persisted for user=%s", _truncate_user_id(user_id))

        # VA-5: also sync to LangGraph semantic store so chat sees it
        await _sync_voice_to_chat_memory(user_id, summary_text, store)

        # VA-4: regenerate fact sheet with updated summaries
        if profile:
            summaries_texts = [summary_text]
            if prior_summaries:
                summaries_texts += [
                    s.get("summary", "") if isinstance(s, dict) else str(s)
                    for s in prior_summaries[:2]
                ]
            from services.fact_sheet_service import generate_fact_sheet
            await generate_fact_sheet(user_id, profile, summaries_texts)

    except Exception as e:
        logger.warning("VA-1: voice summary persist failed for user=%s: %s", _truncate_user_id(user_id), e)


# ---------------------------------------------------------------------------
# VA-5 helper: write voice context into LangGraph semantic store
# ---------------------------------------------------------------------------
async def _sync_voice_to_chat_memory(user_id: str, summary_text: str, store: Any = None) -> None:
    """Write latest voice session summary into LangGraph semantic store for chat handoff."""
    from datetime import datetime
    try:
        if store is None:
            from graph.store import create_store
            store = await create_store()
        if not store:
            return

        from graph.store import LongTermMemory
        memory = LongTermMemory(store, user_id)
        await memory.store_semantic(
            "voice_session_latest",
            {
                "content": summary_text,
                "source": "voice",
                "updated_at": datetime.now().isoformat(),
            },
        )
        logger.info("VA-5: voice→chat memory sync complete for user=%s", _truncate_user_id(user_id))
    except Exception as e:
        logger.warning("VA-5: voice→chat sync failed for user=%s: %s", _truncate_user_id(user_id), e)


@server.rtc_session()
async def my_agent(ctx: agents.JobContext):
    global _voice_sessions_started, _voice_sessions_errored
    _voice_sessions_started += 1
    start_time = time.monotonic()

    # VC-1: Mutable container so cost_tracker is accessible in finally block (Python closure)
    from agents.cost_tracker import SessionCostTracker
    _tracker_ref: list = [SessionCostTracker(user_id="anonymous", session_id=ctx.room.name)]

    # VC-4: Transcript accumulator — shared between _run_session and finally block
    _transcript_lines: list = []   # each entry: "User: ..." or "Akira: ..."
    _session_event_lines: list = []
    _session_mode_ref: list = ["NEW"]
    _user_id_ref: list = [None]    # holds user_id once resolved
    # VA-1 + VA-4: shared with finally block for post-session memory/fact-sheet tasks
    _profile_ref: list = [None]    # holds existing_profile once fetched
    _summaries_ref: list = [[]]    # holds session_summaries once loaded

    def _record_session_event(message: str) -> None:
        _session_event_lines.append(message)

    async def _run_session():
        await ctx.connect()
        user_id = None
        for rp in ctx.room.remote_participants.values():
            user_id = rp.identity
            break
        if not user_id:
            logger.warning(
                "VOICE AGENT: No remote participant identity yet (user_id will be None; save may require sign-in message)"
            )

        # Update tracker and user_id ref with real values once known
        _tracker_ref[0] = SessionCostTracker(
            user_id=user_id or "anonymous",
            session_id=ctx.room.name,
        )
        _user_id_ref[0] = user_id

        # Sprint 3c Story 2: profile drives prompt (new vs CV-prefill vs returning)
        existing_profile = _sanitize_loaded_profile(fetch_user_profile_row(user_id) if user_id else None)
        _profile_ref[0] = existing_profile  # VA-4: share with finally block
        if user_id and existing_profile is None:
            logger.info("VOICE AGENT: No profile row yet for user_id=%s (full onboarding prompt)", _truncate_user_id(user_id))
        elif existing_profile:
            target_role = existing_profile.get("target_role")
            user_name = existing_profile.get("resume_full_name")
            target_industry = existing_profile.get("target_industry")
            logger.info(
                "VOICE AGENT: Profile found for user_id=%s | target_role=%r | name=%r | industry=%r | has_target_role=%s | mode=%s",
                _truncate_user_id(user_id),
                target_role,
                user_name,
                target_industry,
                _profile_has_target_role(existing_profile),
                "RETURNING" if _profile_is_returning_session(existing_profile) else ("CV_PREFILL" if _profile_has_cv_prefill(existing_profile) else "NEW")
            )

        # VA-1 + VA-4: Load episodic session summaries and existing fact sheet for context
        summaries: list = []
        fact_sheet: Optional[str] = None
        if user_id:
            try:
                from graph.store import create_store, LongTermMemory
                _store = await create_store()
                if _store:
                    _mem = LongTermMemory(_store, user_id)
                    summaries = await _mem.get_recent_session_summaries(limit=3)
                    _summaries_ref[0] = summaries
            except Exception as _e:
                logger.warning("VA-1: session summaries load failed: %s", _e)
            try:
                from services.fact_sheet_service import get_fact_sheet
                fact_sheet = await get_fact_sheet(user_id)
            except Exception as _e:
                logger.warning("VA-4: fact sheet load failed: %s", _e)

        # Determine session mode for wall-clock cap selection (VC-8)
        is_return_session = existing_profile is not None and _profile_is_returning_session(existing_profile)
        wall_clock_cap = WALL_CLOCK_CAP_RETURN_SESSION if is_return_session else WALL_CLOCK_CAP_FIRST_SESSION

        # Assistant ref — set after session.start() so watchdogs can read profile_saved flag
        _assistant_ref: list = [None]
        watchdog_tasks: list[asyncio.Task[Any]] = []

        async def _idle_watchdog():
            """VC-5: Disconnect 60s after profile save if session hasn't ended."""
            while True:
                await asyncio.sleep(10)
                assistant = _assistant_ref[0]
                if assistant and assistant.profile_saved and assistant.profile_saved_at is not None:
                    idle = time.monotonic() - assistant.profile_saved_at
                    if idle >= IDLE_AFTER_SAVE_TIMEOUT:
                        logger.info(
                            "VOICE AGENT: idle watchdog — %.0fs after save, disconnecting",
                            idle,
                        )
                        await ctx.room.disconnect()
                        return

        async def _wall_clock_watchdog():
            """VC-8: Hard-kill session at wall-clock cap regardless of state."""
            warn_at = wall_clock_cap - 30
            if warn_at > 0:
                await asyncio.sleep(warn_at)
                assistant = _assistant_ref[0]
                if assistant and not assistant.profile_saved:
                    logger.warning(
                        "VOICE AGENT: wall-clock warning — 30s remaining, profile not yet saved",
                    )
                await asyncio.sleep(30)
            else:
                await asyncio.sleep(wall_clock_cap)
            if ctx.room.isconnected():
                logger.warning(
                    "VOICE AGENT: wall-clock cap hit (%ds) — force disconnecting",
                    wall_clock_cap,
                )
                await ctx.room.disconnect()

        # VC-0: model from env (gpt-4o-mini-realtime-preview in dev, full model in prod via VA-6)
        # VC-2: max_output_tokens=150 hard-caps output audio (~1-2 short sentences); output tokens cost 2x input
        # VA-3: VAD params from env for A/B tuning without redeploy
        session = AgentSession(
            llm=openai.realtime.RealtimeModel(
                model=REALTIME_MODEL,
                voice="marin",
                turn_detection=TurnDetection(
                    type="server_vad",
                    threshold=VAD_THRESHOLD,
                    prefix_padding_ms=VAD_PREFIX_PADDING_MS,
                    silence_duration_ms=VAD_SILENCE_DURATION_MS,
                    create_response=True,
                    interrupt_response=REALTIME_INTERRUPT_RESPONSE,
                ),
            ),
            use_tts_aligned_transcript=True,
            preemptive_generation=REALTIME_PREEMPTIVE_GENERATION,
        )
        # Log what data the agent is starting with
        if existing_profile:
            _mode = "RETURNING" if _profile_is_returning_session(existing_profile) else ("CV_PREFILL" if _profile_has_cv_prefill(existing_profile) else "NEW")
            _session_mode_ref[0] = _mode
            _known = {k: existing_profile.get(k) for k in ("current_role", "target_role", "target_industry", "resume_full_name", "resume_email", "working_language_pref", "target_location") if existing_profile.get(k)}
            _skill_count = len(existing_profile.get("resume_skills") or [])
            _job_count = len(existing_profile.get("resume_work_experience") or [])
            logger.info(
                "VOICE AGENT: Starting session mode=%s | known_fields=%s | skills=%d | jobs=%d | fact_sheet=%s | summaries=%d",
                _mode, list(_known.keys()), _skill_count, _job_count, bool(fact_sheet), len(summaries)
            )
        else:
            _session_mode_ref[0] = "NEW"
            logger.info("VOICE AGENT: Starting session mode=NEW (no profile)")
        _record_session_event(f"EVENT: session_start mode={_session_mode_ref[0]}")
        session_closed = asyncio.get_running_loop().create_future()

        _assistant = Assistant(
            user_id=user_id,
            user_profile=existing_profile,
            session_summaries=summaries,
            fact_sheet=fact_sheet,
            session_event_logger=_record_session_event,
        )
        _assistant_ref[0] = _assistant
        await session.start(
            room=ctx.room,
            agent=_assistant,
            room_options=room_io.RoomOptions(
                text_output=room_io.TextOutputOptions(sync_transcription=False),
                audio_input=room_io.AudioInputOptions(
                    noise_cancellation=lambda params: noise_cancellation.BVCTelephony() if params.participant.kind == rtc.ParticipantKind.PARTICIPANT_KIND_SIP else noise_cancellation.BVC(),
                ),
            ),
        )
        # VC-4: Collect transcript using actual LiveKit voice events
        @session.on("user_input_transcribed")
        def _on_user_input_transcribed(event):
            line = _extract_transcript_line("user_input_transcribed", event)
            if line:
                _transcript_lines.append(line)

        @session.on("conversation_item_added")
        def _on_conversation_item_added(event):
            line = _extract_transcript_line("conversation_item_added", event)
            if line:
                _transcript_lines.append(line)

            text = line.removeprefix("Akira: ").strip() if line and line.startswith("Akira: ") else ""
            # VC-5: Fast-path disconnect — agent says farewell after profile saved
            assistant = _assistant_ref[0]
            if assistant and assistant.profile_saved and text and _is_farewell(text):
                async def _delayed_disconnect():
                    await asyncio.sleep(2)  # Let TTS finish playing
                    if ctx.room.isconnected():
                        logger.info("VOICE AGENT: farewell detected after save — disconnecting")
                        await ctx.room.disconnect()
                asyncio.create_task(_delayed_disconnect())

        @session.on("close")
        def _on_session_close(event):
            reason = getattr(getattr(event, "reason", None), "value", None) or str(getattr(event, "reason", "unknown"))
            _record_session_event(f"EVENT: session_close reason={reason}")
            if not session_closed.done():
                session_closed.set_result(event)

        # VC-5 + VC-8: Start watchdog tasks
        watchdog_tasks = [
            asyncio.create_task(_idle_watchdog()),
            asyncio.create_task(_wall_clock_watchdog()),
        ]

        try:
            await session.generate_reply(
                instructions=get_prompt(existing_profile, session_summaries=summaries, fact_sheet=fact_sheet),
                allow_interruptions=True,
            )
            await session_closed
        finally:
            for task in watchdog_tasks:
                task.cancel()
            if watchdog_tasks:
                await asyncio.gather(*watchdog_tasks, return_exceptions=True)

    try:
        await asyncio.wait_for(_run_session(), timeout=SESSION_TIMEOUT_SECONDS)
    except asyncio.TimeoutError:
        logger.warning(
            "VOICE AGENT: Session timeout after %s minutes; disconnecting",
            SESSION_TIMEOUT_SECONDS // 60,
        )
    except (httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; session errors should be actionable without swallowing interrupts.
        _voice_sessions_errored += 1
        logger.exception("VOICE AGENT: Session error (OpenAI/Supabase/other): %s", e)
    finally:
        duration_sec = time.monotonic() - start_time
        logger.info(
            "VOICE AGENT: session ended duration_sec=%.1f sessions_started=%s sessions_errored=%s",
            duration_sec,
            _voice_sessions_started,
            _voice_sessions_errored,
        )
        # VC-1: Persist cost metrics (non-blocking)
        try:
            await _tracker_ref[0].finalize_and_persist()
        except Exception as e:
            logger.warning("VOICE AGENT: cost_tracker finalize failed: %s", e)

        # VC-4: Fire background assessment on cheap text model (fire-and-forget)
        uid = _user_id_ref[0]
        if _transcript_lines or _session_event_lines:
            try:
                output_path = _write_voice_session_log(
                    log_dir=VOICE_SESSION_LOG_DIR,
                    session_id=ctx.room.name,
                    user_id=uid,
                    session_mode=_session_mode_ref[0],
                    transcript_lines=_transcript_lines,
                    event_lines=_session_event_lines,
                )
                logger.info("VOICE AGENT: session log written to %s", output_path)
            except Exception as e:
                logger.warning("VOICE AGENT: failed to write session log: %s", e)
        if uid and _transcript_lines:
            transcript = "\n".join(_transcript_lines)
            from agents.background_assessment import run_background_assessment
            from agents.post_voice_tasks import run_post_voice_tasks
            asyncio.create_task(run_background_assessment(uid, transcript))
            asyncio.create_task(run_post_voice_tasks(uid))

            # VA-1 + VA-4 + VA-5: Persist voice summary → update fact sheet → sync to chat memory
            asyncio.create_task(_persist_voice_session_summary(
                user_id=uid,
                session_id=ctx.room.name,
                transcript=transcript,
                prior_summaries=_summaries_ref[0],
                profile=_profile_ref[0],
            ))


if __name__ == "__main__":
    agents.cli.run_app(server)