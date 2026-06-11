"""
Agent tools for the Akira voice agent.

Three tools replacing the old insert_user_information + update_profile_fields:
  1. get_profile_status  -- read what's saved, what's missing
  2. save_profile_fields -- write confirmed fields (all optional kwargs)
  3. get_platform_info   -- answer platform questions (lookup, no LLM call)
"""

import json
import logging
import re
import time
from typing import Any, Optional

from livekit.agents import Agent, function_tool

from agents.conversation_state import (
    ConversationState,
    FIELD_DISPLAY_NAMES,
    ALL_PROFILE_FIELDS,
)
from agents.session_logger import SessionLogger
from agents.validators import (
    sanitize_value,
    validate_email,
    validate_profile_numerics,
    validate_profile_string_lengths,
)

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Normalization helpers (reused from old voice_agent.py)
# ---------------------------------------------------------------------------

_REMOTE_PREF_ALIASES = {
    "remote": "remote", "hybrid": "hybrid", "onsite": "onsite",
    "on-site": "onsite", "on site": "onsite", "flexible": "flexible",
    "remote or hybrid": "flexible", "hybrid or remote": "flexible",
    "remote/hybrid": "flexible", "hybrid/remote": "flexible",
    "wfh": "remote", "work from home": "remote", "fully remote": "remote",
    "mostly remote": "remote", "remote only": "remote",
    "prefer remote": "remote", "prefer hybrid": "hybrid",
    "hybrid preferred": "hybrid", "onsite only": "onsite",
}

AVAILABILITY_DB_VALUES = frozenset({
    "immediately", "2_weeks", "1_month", "2_months", "3_months",
})

_AVAILABILITY_ALIASES = {
    "asap": "immediately", "right_away": "immediately", "now": "immediately",
    "2weeks": "2_weeks", "in_2_weeks": "2_weeks", "two_weeks": "2_weeks",
    "1month": "1_month", "in_1_month": "1_month", "one_month": "1_month",
    "in_a_month": "1_month",
    "2months": "2_months", "in_2_months": "2_months", "two_months": "2_months",
    "3months": "3_months", "in_3_months": "3_months", "three_months": "3_months",
}


def _normalize_remote_preference(value: str) -> str:
    if not value or not isinstance(value, str):
        return ""
    normalized = value.strip().lower()
    direct = _REMOTE_PREF_ALIASES.get(normalized)
    if direct:
        return direct
    if "remote" in normalized and "hybrid" in normalized:
        return "flexible"
    if "remote" in normalized:
        return "remote"
    if "hybrid" in normalized:
        return "hybrid"
    if "onsite" in normalized or "on-site" in normalized:
        return "onsite"
    return ""


def _normalize_availability(value: str) -> str:
    if not value or not isinstance(value, str):
        return ""
    v = value.strip().lower().replace(" ", "_")
    if v in AVAILABILITY_DB_VALUES:
        return v
    return _AVAILABILITY_ALIASES.get(v, "")


# P2.2: Ontology normalisation for free-text profile fields.
# The matches search pipeline expects ontology-canonical keys for industry,
# profession, and location. The voice agent was saving raw strings, causing
# matches to miss when the user said "fintech" but the search expected
# "Financial Technology". We now look up the canonical form via the ontology
# cache before saving.
#
# Loaded lazily on first use to avoid the ~200ms init cost on agent startup
# when no save has happened yet. Falls back to the raw value if the ontology
# isn't available or doesn't contain the term -- never blocks a save.

_ontology_cache = None
_ontology_load_attempted = False
_ontology_lock = __import__("threading").Lock()


def _get_ontology():
    """Return the ontology cache instance, loading it lazily on first call.

    Returns None if loading fails -- callers must handle that case by
    falling back to the raw value.
    """
    global _ontology_cache, _ontology_load_attempted
    if _ontology_load_attempted:
        return _ontology_cache
    with _ontology_lock:
        if _ontology_load_attempted:
            return _ontology_cache
        _ontology_load_attempted = True
    try:
        from core.ontology_cache import get_ontology_cache
        oc = get_ontology_cache()
        # The cache has a lazy-init pattern; calling lookup_term triggers load.
        if not getattr(oc, "_loaded", False):
            try:
                oc.load_all_ontologies()
            except Exception as e:
                logger.warning("P2.2: ontology load failed: %s", e)
                return None
        _ontology_cache = oc
        return oc
    except Exception as e:
        logger.warning("P2.2: ontology cache import failed: %s", e)
        return None


def _normalize_with_ontology(value: str, ontology_type: str) -> str:
    """Look up the canonical form of `value` in the given ontology.

    STRICT dict-only lookup. Why not use ontology_cache.lookup_term()?
    Because it has a built-in semantic fallback that triggers BERT
    (all-MiniLM-L6-v2, ~500-800MB RAM, 10+ seconds to load) when the exact
    dict match fails. In the voice worker this is catastrophic:
      - First unknown term (e.g. "MLOps") triggers the load
      - Memory balloons from ~200MB to ~1GB
      - Observed live: voice-1776078308610 went from 679MB to 1034MB
        after BERT loaded for a single "MLOps" target_role save

    Instead we reach into the synonym maps the cache populated at load time
    and return the raw value if the term isn't there. Saving raw "MLOps" is
    better than loading BERT for every voice worker process.

    Returns the canonical form if exact match found, else the trimmed raw.
    """
    if not value or not isinstance(value, str):
        return ""
    raw = value.strip()
    if not raw:
        return ""
    oc = _get_ontology()
    if oc is None:
        return raw
    lookup_key = raw.lower()
    try:
        # Bypass lookup_term() -- it calls _semantic_lookup() on miss.
        if ontology_type == "industry":
            result = getattr(oc, "_industry_synonyms", {}).get(lookup_key)
        elif ontology_type == "profession":
            result = getattr(oc, "_profession_synonyms", {}).get(lookup_key)
        elif ontology_type == "location":
            result = getattr(oc, "_location_synonyms", {}).get(lookup_key)
        elif ontology_type == "skill":
            result = getattr(oc, "_skill_synonyms", {}).get(lookup_key)
        elif ontology_type == "education":
            result = getattr(oc, "_education_synonyms", {}).get(lookup_key)
        else:
            result = None

        if result and isinstance(result, dict):
            canonical = str(result.get("canonical") or "").strip()
            if canonical:
                return canonical
    except Exception as e:
        logger.warning("P2.2: ontology lookup failed for %r (%s): %s", raw[:30], ontology_type, e)
    return raw


import re as _re_placeholder

# LLMs sometimes leak prompt-template placeholders into tool arguments,
# producing values like "[Your Company Type]" or "[your location]".
# These look like real strings to the validator and get persisted to the DB,
# then the user sees literal "[Your X]" in their profile form.
# This regex catches the bracketed-placeholder pattern in any case.
_PLACEHOLDER_PATTERN = _re_placeholder.compile(
    r"^\s*\[\s*your\s+[^\]]+\]\s*$",
    _re_placeholder.IGNORECASE,
)
# A few common bare phrases that look like real values but are just the LLM
# echoing the prompt instruction back at us.
_PLACEHOLDER_BARE_VALUES = frozenset({
    "your name",
    "your email",
    "your full name",
    "your email address",
    "your preferred company type",
    "your preferred location",
    "your current role",
    "your target role",
    "your target industry",
    "your availability",
    "your visa requirement",
    "your language preference",
    "your target salary",
    "your minimum salary",
    "not specified",
    "n/a",
    "none",
    "tbd",
    "to be determined",
})


def _is_placeholder_value(value: Any) -> bool:
    """True if the LLM dropped a prompt-template placeholder into the tool args."""
    if not isinstance(value, str):
        return False
    stripped = value.strip()
    if not stripped:
        return True
    if _PLACEHOLDER_PATTERN.match(stripped):
        return True
    if stripped.lower() in _PLACEHOLDER_BARE_VALUES:
        return True
    return False


def _normalize_fields(data: dict[str, Any]) -> dict[str, Any]:
    """Apply normalization rules to profile fields before saving."""
    clean = {}
    for key, value in data.items():
        if key not in ALL_PROFILE_FIELDS:
            continue
        sanitized = sanitize_value(value)
        if sanitized is None or sanitized == "":
            continue
        if isinstance(sanitized, list) and len(sanitized) == 0 and key != "deal_breakers":
            continue
        if isinstance(sanitized, dict) and len(sanitized) == 0:
            continue
        # Drop LLM-leaked placeholders like "[Your Company Type]" so they
        # don't end up persisted as if they were real user data.
        if _is_placeholder_value(sanitized):
            logger.info(
                "P0: dropping placeholder value for field=%s value=%r",
                key, str(sanitized)[:60],
            )
            continue
        # For list fields, also drop placeholder entries within the list.
        # Exception: deal_breakers=[] is a valid explicit value ("no deal-breakers")
        # and must be preserved even when the list is empty after filtering.
        if isinstance(sanitized, list):
            sanitized = [v for v in sanitized if not _is_placeholder_value(v)]
            if not sanitized and key != "deal_breakers":
                continue
        clean[key] = sanitized

    # Normalize remote_preference
    if "remote_preference" in clean:
        norm = _normalize_remote_preference(str(clean["remote_preference"]))
        if norm:
            clean["remote_preference"] = norm
        else:
            clean.pop("remote_preference", None)

    # Normalize availability
    if "availability_to_start" in clean:
        norm = _normalize_availability(str(clean["availability_to_start"]))
        if norm:
            clean["availability_to_start"] = norm
        else:
            clean.pop("availability_to_start", None)

    # Fix location/remote confusion
    if "target_location" in clean:
        loc = str(clean["target_location"]).strip().lower()
        remote_check = _normalize_remote_preference(loc)
        if remote_check:
            if "remote_preference" not in clean:
                clean["remote_preference"] = remote_check
            clean.pop("target_location", None)

    # P2.2: Normalise free-text fields against the ontology so the search
    # pipeline (which expects ontology-canonical keys) can match what the
    # voice agent saved. If the ontology doesn't have the term, the raw
    # value is preserved -- never blocks a save.
    if "target_role" in clean:
        clean["target_role"] = _normalize_with_ontology(str(clean["target_role"]), "profession")
    if "current_role" in clean:
        clean["current_role"] = _normalize_with_ontology(str(clean["current_role"]), "profession")
    if "target_industry" in clean:
        clean["target_industry"] = _normalize_with_ontology(str(clean["target_industry"]), "industry")
    if "target_location" in clean:
        clean["target_location"] = _normalize_with_ontology(str(clean["target_location"]), "location")

    return clean


def _validate_fields(data: dict[str, Any]) -> None:
    """Validate field values. Raises ValueError on failure."""
    if "resume_email" in data:
        validate_email(str(data["resume_email"]))

    # String length checks
    str_fields = {}
    for field in (
        "resume_full_name", "resume_email", "target_role", "target_industry",
        "target_company_type", "target_location", "current_role",
        "availability_to_start", "visa_sponsorship_required",
        "working_language_pref", "remote_preference",
        "professional_summary",
    ):
        str_fields[field] = str(data.get(field) or "")
    validate_profile_string_lengths(**str_fields)

    # Numeric checks
    validate_profile_numerics(
        min_salary_fulltime=int(data.get("min_salary_fulltime") or 0),
        target_salary=int(data.get("target_salary") or 0),
    )


# ---------------------------------------------------------------------------
# Platform info responses (canned, no LLM call)
# ---------------------------------------------------------------------------

PLATFORM_FAQ: dict[str, str] = {
    "what_is_trajectry": (
        "Trajectry is a career platform that matches you with companies "
        "and roles based on your skills, preferences, and career goals. "
        "We use AI to find the best opportunities for you."
    ),
    "how_matching_works": (
        "Once your profile is complete, we match you with companies and "
        "job openings that fit your target role, industry, location, and "
        "salary expectations. The more detail we have, the better the matches."
    ),
    "after_onboarding": (
        "After we've captured your profile, you'll be able to browse matched "
        "companies, save them to your pipeline, and reach out to contacts. "
        "You can also chat with me any time to refine your search."
    ),
    "data_privacy": (
        "Your data is stored securely and only used to match you with "
        "opportunities. You can view, update, or delete your data at any time "
        "through the platform settings."
    ),
    "default": (
        "I'm your career advisor at Trajectry. I can help you with your "
        "job search, profile, and finding the right opportunities. "
        "What specifically would you like to know?"
    ),
}

def _match_faq(question: str) -> str:
    """Simple keyword matching for platform questions."""
    q = question.lower()
    if "what is" in q and "trajectry" in q:
        return PLATFORM_FAQ["what_is_trajectry"]
    if "match" in q or "how does" in q:
        return PLATFORM_FAQ["how_matching_works"]
    if "after" in q or "next" in q or "then what" in q:
        return PLATFORM_FAQ["after_onboarding"]
    if "data" in q or "privacy" in q or "delete" in q or "secure" in q:
        return PLATFORM_FAQ["data_privacy"]
    return PLATFORM_FAQ["default"]


# ---------------------------------------------------------------------------
# AkiraAgent: the Agent subclass with 3 tools
# ---------------------------------------------------------------------------

class AkiraAgent(Agent):
    """Akira voice agent with 3 function tools."""

    def __init__(
        self,
        state: ConversationState,
        slog: SessionLogger,
        instructions: str = "",
    ) -> None:
        super().__init__(instructions=instructions)
        self._state = state
        self._slog = slog

    @function_tool()
    async def get_profile_status(self) -> str:
        """Check what information is saved for this user and what's still missing.
        Call this when the user asks about their profile, what you know about them,
        or when you need to decide what to ask next."""

        self._slog.system("tool_called", tool="get_profile_status")

        # Refresh from DB to get latest
        await self._state.load_profile()
        summary = self._state.get_profile_summary()

        present = summary["present"]
        missing_req = summary["missing_required"]
        missing_opt = summary["missing_optional"]

        lines = []
        if present:
            lines.append("Information on file:")
            for field, value in present.items():
                display = FIELD_DISPLAY_NAMES.get(field, field)
                if isinstance(value, list):
                    lines.append(f"  {display}: {', '.join(str(v) for v in value[:5])}")
                else:
                    lines.append(f"  {display}: {value}")

        if missing_req:
            display_names = [FIELD_DISPLAY_NAMES.get(f, f) for f in missing_req]
            lines.append(f"\nStill needed: {', '.join(display_names)}")

        if missing_opt:
            display_names = [FIELD_DISPLAY_NAMES.get(f, f) for f in missing_opt]
            lines.append(f"Nice to have: {', '.join(display_names)}")

        if summary["is_complete"]:
            lines.append("\nProfile is complete! All required information has been collected.")

        result = "\n".join(lines) if lines else "No profile data on file yet."
        return result

    @function_tool()
    async def save_profile_fields(
        self,
        resume_full_name: str = "",
        resume_email: str = "",
        current_role: str = "",
        target_role: str = "",
        target_industry: str = "",
        target_company_type: str = "",
        target_location: str = "",
        availability_to_start: str = "",
        visa_sponsorship_required: str = "",
        working_language_pref: str = "",
        min_salary_fulltime: int = 0,
        target_salary: int = 0,
        remote_preference: str = "",
        deal_breakers: str = "",
        resume_skills: str = "",
        quantified_achievements: str = "",
    ) -> str:
        """Save confirmed profile fields to the database.
        Only call this AFTER you have confirmed the values with the user.
        Pass only the fields you want to save -- all are optional.
        For quantified_achievements, pass a comma-separated string of metrics/wins,
        e.g. quantified_achievements="grew revenue 17% YoY, reduced churn by 30%, led team of 12"
        Example: save_profile_fields(target_role="Software Engineer", target_industry="Fintech")"""

        if not self._state.user_id:
            self._slog.system("tool_called", tool="save_profile_fields", result="error", reason="no_user_id")
            return json.dumps({"status": "error", "message": "No user session. Please sign in first."})

        # Build payload from non-empty args
        raw: dict[str, Any] = {}
        for field, value in {
            "resume_full_name": resume_full_name,
            "resume_email": resume_email,
            "current_role": current_role,
            "target_role": target_role,
            "target_industry": target_industry,
            "target_company_type": target_company_type,
            "target_location": target_location,
            "availability_to_start": availability_to_start,
            "visa_sponsorship_required": visa_sponsorship_required,
            "working_language_pref": working_language_pref,
            "min_salary_fulltime": min_salary_fulltime,
            "target_salary": target_salary,
            "remote_preference": remote_preference,
        }.items():
            if value not in (None, "", 0, [], {}):
                raw[field] = value

        # Handle list-like fields passed as strings
        if deal_breakers is not None and isinstance(deal_breakers, str):
            stripped = deal_breakers.strip().lower()
            if stripped in ("none", "no", "no deal breakers", "n/a", "not applicable", "nothing", ""):
                raw["deal_breakers"] = []
            elif stripped:
                raw["deal_breakers"] = [s.strip() for s in deal_breakers.split(",") if s.strip()]
        if resume_skills and isinstance(resume_skills, str):
            new_skills = [s.strip() for s in resume_skills.split(",") if s.strip()]
            existing_skills: list[str] = self._state.profile.get("resume_skills") or []
            if isinstance(existing_skills, str):
                existing_skills = [s.strip() for s in existing_skills.split(",") if s.strip()]
            existing_lower = {s.lower() for s in existing_skills}
            raw["resume_skills"] = existing_skills + [s for s in new_skills if s.lower() not in existing_lower]
        if quantified_achievements and isinstance(quantified_achievements, str):
            raw["quantified_achievements"] = [s.strip() for s in quantified_achievements.split(",") if s.strip()]

        if not raw:
            self._slog.system("tool_called", tool="save_profile_fields", result="error", reason="no_fields")
            return json.dumps({"status": "error", "message": "No fields provided to save."})

        # Normalize
        clean = _normalize_fields(raw)
        if not clean:
            self._slog.system("tool_called", tool="save_profile_fields", result="error", reason="normalization_empty")
            return json.dumps({"status": "error", "message": "Fields could not be normalized. Please try again."})

        # Validate only the fields being saved (not the entire profile)
        try:
            _validate_fields(clean)
        except ValueError as e:
            self._slog.system("tool_called", tool="save_profile_fields", result="error", reason=str(e))
            return json.dumps({"status": "error", "message": str(e)})

        # Log CV vs voice conflicts (phase 1: log only, voice wins)
        conflicts = {}
        for field, new_val in clean.items():
            existing = self._state.profile.get(field)
            if existing and existing != new_val and field not in ("resume_skills", "quantified_achievements"):
                conflicts[field] = {"was": existing, "now": new_val}
        if conflicts:
            self._slog.system("profile_conflict_detected", conflicts=conflicts)

        # Save to DB
        try:
            from agents.database import async_upsert_profile
            success = await async_upsert_profile(self._state.user_id, clean)
            if not success:
                self._slog.system("tool_called", tool="save_profile_fields", result="error", reason="db_upsert_failed")
                return json.dumps({"status": "error", "message": "Failed to save. Please try again."})
        except Exception as e:
            self._slog.system("tool_called", tool="save_profile_fields", result="error", reason=str(e))
            logger.warning("save_profile_fields DB error: %s", e)
            return json.dumps({"status": "error", "message": "Failed to save. Please try again."})

        # Update conversation state
        saved_fields = list(clean.keys())
        for field, value in clean.items():
            self._state.mark_confirmed(field, value)

        # Refresh profile from DB
        await self._state.load_profile()

        # Mark profile saved if all required fields are now present
        if self._state.is_profile_complete():
            self._state.profile_saved = True
            self._state.profile_saved_at = time.monotonic()

        # Log
        self._slog.system(
            "tool_called",
            tool="save_profile_fields",
            fields=saved_fields,
            result="success",
        )
        self._slog.conversation_event(f"[SAVED: {', '.join(f'{k}={v}' for k, v in clean.items())}]")

        # Build response with updated status
        missing = self._state.get_missing_required_fields()
        if missing:
            display = [FIELD_DISPLAY_NAMES.get(f, f) for f in missing]
            return json.dumps({
                "status": "success",
                "saved": saved_fields,
                "still_missing": display,
            })
        return json.dumps({
            "status": "success",
            "saved": saved_fields,
            "profile_complete": True,
        })

    @function_tool()
    async def save_job_achievement(self, company_name: str, achievement: str) -> str:
        """Add a confirmed quantifiable achievement as a bullet point to the user's
        experience entry for the given company.

        Call this AFTER confirming the achievement with the user.
        Example: save_job_achievement(company_name="Acme Corp", achievement="Reduced deployment time by 40%")

        If the company name doesn't match any job on file, returns an error message."""

        if not self._state.user_id:
            self._slog.system("tool_called", tool="save_job_achievement", result="error", reason="no_user_id")
            return json.dumps({"status": "error", "message": "No user session. Please sign in first."})

        company_name = (company_name or "").strip()
        achievement = (achievement or "").strip()
        if not company_name or not achievement:
            return json.dumps({"status": "error", "message": "Company name and achievement are required."})

        jobs: list[Any] = list(self._state.profile.get("resume_work_experience") or [])

        # Find the matching job by word-boundary match to prevent "app" matching "Apple"
        target_idx: Optional[int] = None
        for i, job in enumerate(jobs):
            if not isinstance(job, dict):
                continue
            stored = str(job.get("company") or "").strip().lower()
            needle = company_name.strip().lower()
            pattern = r'\b' + re.escape(needle) + r'\b'
            if re.search(pattern, stored) or re.search(r'\b' + re.escape(stored) + r'\b', needle):
                target_idx = i
                break

        if target_idx is None:
            return json.dumps({
                "status": "error",
                "message": f"No job found for company '{company_name}'. Check the company name and try again.",
            })

        # Append the achievement bullet to that job's description
        job_copy = dict(jobs[target_idx])
        desc = job_copy.get("description") or []
        if isinstance(desc, str):
            desc = [line.strip(" -•") for line in re.split(r"[\n•]+", desc) if line.strip()]
        elif not isinstance(desc, list):
            desc = []
        desc = list(desc)
        desc.append(achievement)
        job_copy["description"] = desc
        jobs[target_idx] = job_copy

        # Enrich matching achievement in quantified_achievements or append new one
        qa: list[Any] = list(self._state.profile.get("quantified_achievements") or [])
        job_role = str(job_copy.get("role") or "").strip().lower()
        matched_qa_idx: Optional[int] = None
        for qi, qa_item in enumerate(qa):
            if not isinstance(qa_item, dict):
                continue
            qa_company = str(qa_item.get("company") or "").strip().lower()
            qa_role = str(qa_item.get("role") or "").strip().lower()
            if (company_name.lower() in qa_company or qa_company in company_name.lower()
                    or (job_role and job_role == qa_role)):
                matched_qa_idx = qi
                break

        if matched_qa_idx is not None:
            qa_copy = dict(qa[matched_qa_idx])
            qa_copy["enriched_text"] = achievement
            qa_copy["source"] = "cv+voicebot"
            qa_copy["has_metric"] = True
            qa[matched_qa_idx] = qa_copy
        else:
            qa.append({
                "text": achievement,
                "role": job_copy.get("role"),
                "company": company_name,
                "impact": None,
                "skills_used": [],
                "has_metric": True,
                "enriched_text": None,
                "source": "voicebot",
            })

        try:
            from agents.database import async_upsert_profile
            success = await async_upsert_profile(
                self._state.user_id,
                {"resume_work_experience": jobs, "quantified_achievements": qa},
            )
            if not success:
                return json.dumps({"status": "error", "message": "Failed to save. Please try again."})
        except Exception as e:
            logger.warning("save_job_achievement DB error: %s", e)
            return json.dumps({"status": "error", "message": "Failed to save. Please try again."})

        # Update local state so subsequent prompts reflect the change
        self._state.profile["resume_work_experience"] = jobs
        self._state.profile["quantified_achievements"] = qa

        self._slog.system(
            "tool_called",
            tool="save_job_achievement",
            company=company_name,
            achievement=achievement[:80],
            result="success",
        )
        self._slog.conversation_event(f"[JOB_ACHIEVEMENT: {company_name} → {achievement[:80]}]")

        return json.dumps({
            "status": "success",
            "company": company_name,
            "saved_achievement": achievement,
        })

    @function_tool()
    async def save_achievement_update(
        self,
        achievement_index: int,
        enriched_text: str,
        additional_skills: Optional[list[str]] = None,
    ) -> str:
        """Update a specific CV achievement with richer context provided during the conversation.

        Call this after the user provides metrics, scale, or business impact for an
        achievement that previously lacked quantifiable data.

        achievement_index: 0-based index into the user's quantified_achievements list.
        enriched_text: improved achievement text including the new detail (e.g. numbers, team size, revenue).
        additional_skills: optional list of new skills the user mentioned in their explanation.

        Example: save_achievement_update(achievement_index=2, enriched_text="Reduced deployment time by 40%, saving 8 hours per week across 12 teams", additional_skills=["CI/CD", "GitLab"])
        """
        if not self._state.user_id:
            self._slog.system("tool_called", tool="save_achievement_update", result="error", reason="no_user_id")
            return json.dumps({"status": "error", "message": "No user session. Please sign in first."})

        enriched_text = (enriched_text or "").strip()
        if not enriched_text:
            return json.dumps({"status": "error", "message": "enriched_text is required."})

        qa: list[Any] = list(self._state.profile.get("quantified_achievements") or [])
        if achievement_index < 0 or achievement_index >= len(qa):
            return json.dumps({
                "status": "error",
                "message": f"Achievement index {achievement_index} is out of range (0–{len(qa) - 1}).",
            })

        raw = qa[achievement_index]
        if isinstance(raw, dict):
            item: dict[str, Any] = dict(raw)
        else:
            item = {
                "text": str(raw),
                "role": None,
                "company": None,
                "impact": None,
                "skills_used": [],
                "relevance_tags": [],
                "has_metric": False,
                "enriched_text": None,
                "source": "cv",
            }

        item["enriched_text"] = enriched_text
        item["has_metric"] = True
        item["source"] = "cv+voicebot"

        if additional_skills:
            existing: list[str] = item.get("skills_used") or []
            existing_lower = {s.lower() for s in existing}
            new_skills = [s.strip() for s in additional_skills if s.strip() and s.strip().lower() not in existing_lower]
            item["skills_used"] = existing + new_skills

        qa[achievement_index] = item

        try:
            from agents.database import async_upsert_profile
            success = await async_upsert_profile(
                self._state.user_id,
                {"quantified_achievements": qa},
            )
            if not success:
                return json.dumps({"status": "error", "message": "Failed to save. Please try again."})
        except Exception as e:
            logger.warning("save_achievement_update DB error: %s", e)
            return json.dumps({"status": "error", "message": "Failed to save. Please try again."})

        self._state.profile["quantified_achievements"] = qa

        self._slog.system(
            "tool_called",
            tool="save_achievement_update",
            index=achievement_index,
            result="success",
        )
        self._slog.conversation_event(
            f"[ACHIEVEMENT_UPDATED: index={achievement_index} → {enriched_text[:80]}]"
        )

        return json.dumps({
            "status": "success",
            "achievement_index": achievement_index,
            "original_text": item.get("text") or "",
            "enriched_text": enriched_text,
        })

    @function_tool()
    async def get_platform_info(self, question: str) -> str:
        """Answer questions about the Trajectry platform, job matching,
        how the service works, or what happens with user data.
        Call this when the user asks about the platform rather than providing profile information."""

        self._slog.system("tool_called", tool="get_platform_info", question=question[:100])
        answer = _match_faq(question)
        return answer
