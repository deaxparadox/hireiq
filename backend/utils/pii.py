# backend/utils/pii.py
"""
PII masking for logs and third-party LLM prompts.

Sprint 3c Story 3: allowlisted profile projection for Gemini — never send full
UserProfile JSON (name, email, visa, salary floor) to LLMs.
"""

import re
from typing import Any, Dict, List, Optional, Set, FrozenSet

# Redact likely emails in free-text memory blobs (session summaries, etc.)
_EMAIL_LIKE_RE = re.compile(
    r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"
)

# Career / resume fields safe to send to LLMs (no direct identity or legal-sensitive flags)
LLM_SAFE_FIELDS: Set[str] = {
    "current_role",
    "target_role",
    "target_industry",
    "target_location",
    "target_company_type",
    "resume_skills",
    "resume_education",
    "resume_work_experience",
    "quantified_achievements",
    "working_language_pref",
    "availability_to_start",
    "career_priority",
    "remote_preference",
    "deal_breakers",
    "professional_summary",
    "target_salary",
    "years_experience",
    "raw_cv_text",  # actual CV content — PII stripped at upload time, safe for LLMs
}

# Replace with fixed tokens so models never see raw values
LLM_REDACT_FIELDS: Dict[str, str] = {
    "resume_full_name": "[CANDIDATE]",
    "resume_email": "[EMAIL]",
}

# Omit entirely from LLM-facing dicts (legal / high-sensitivity)
LLM_BLOCKED_FIELDS: Set[str] = {
    "min_salary_fulltime",
    "visa_sponsorship_required",
    "negotiation_notes",
    "personal_context",
    "other_applications",
    "rejection_history",
    "urgency_level",
}

# Keys often passed into GlobalErrorHandler → Sentry scope
_SENSITIVE_ERROR_CONTEXT_KEYS: FrozenSet[str] = frozenset(
    {
        "profile",
        "messages",
        "current_message",
        "input_state",
        "state",
        "body",
        "raw_message",
        "user_message",
        "content",
        "chat_history",
        "password",
        "authorization",
        "token",
    }
)


def prepare_profile_for_llm(profile: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Return an allowlisted subset of profile for LLM prompts.

    Use this instead of json.dumps(profile) anywhere prompts go to Gemini
    or other external model APIs.
    """
    if not profile or not isinstance(profile, dict):
        return {}
    safe: Dict[str, Any] = {}
    for key, value in profile.items():
        if key in LLM_BLOCKED_FIELDS:
            continue
        if key in LLM_REDACT_FIELDS:
            safe[key] = LLM_REDACT_FIELDS[key]
        elif key in LLM_SAFE_FIELDS:
            safe[key] = value
    return safe


def redact_free_text_for_llm(text: str, max_len: int = 12_000) -> str:
    """Replace email-like substrings in arbitrary text before sending to an LLM."""
    if not text or not isinstance(text, str):
        return text if isinstance(text, str) else ""
    clipped = text[:max_len]
    return _EMAIL_LIKE_RE.sub("[EMAIL]", clipped)


def _maybe_redact_nested_memory_value(value: Any) -> Any:
    """Redact strings and common {value: ...} shapes from LangGraph store blobs."""
    if isinstance(value, str):
        return redact_free_text_for_llm(value, max_len=4000)
    if isinstance(value, dict):
        out = dict(value)
        inner = out.get("value")
        if isinstance(inner, str):
            out["value"] = redact_free_text_for_llm(inner, max_len=2000)
        return out
    if isinstance(value, list):
        return [_maybe_redact_nested_memory_value(x) for x in value[:80]]
    return value


def sanitize_user_fact_sheet_for_llm(
    fact_sheet: Optional[Dict[str, Any]],
) -> Dict[str, Any]:
    """
    Allowlist semantic memory keys for LLM prompts (Story 14 + Story 3).

    Drops unknown keys and blocked fields; strips voice_* prefix when classifying.
    """
    if not fact_sheet or not isinstance(fact_sheet, dict):
        return {}
    out: Dict[str, Any] = {}
    for raw_key, raw_val in fact_sheet.items():
        key_str = str(raw_key)
        logical = key_str[6:] if key_str.startswith("voice_") else key_str
        if logical in LLM_BLOCKED_FIELDS:
            continue
        if logical in LLM_REDACT_FIELDS or logical in ("resume_full_name", "resume_email"):
            out[raw_key] = LLM_REDACT_FIELDS.get(logical, "[REDACTED]")
            continue
        if "email" in logical.lower() or "phone" in logical.lower():
            out[raw_key] = "[REDACTED]"
            continue
        if logical in LLM_SAFE_FIELDS:
            out[raw_key] = _maybe_redact_nested_memory_value(raw_val)
    return out


def sanitize_previous_sessions_for_llm(
    sessions: Optional[List[Dict[str, Any]]],
) -> List[Dict[str, Any]]:
    """Redact email patterns inside episodic session summaries."""
    if not sessions:
        return []
    cleaned: List[Dict[str, Any]] = []
    for row in sessions:
        if not isinstance(row, dict):
            continue
        item = dict(row)
        summ = item.get("summary")
        if isinstance(summ, str):
            item["summary"] = redact_free_text_for_llm(summ, max_len=6000)
        cleaned.append(item)
    return cleaned


def scrub_context_for_sentry(context: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """Remove user content from error-handler context before Sentry scope."""
    if not context or not isinstance(context, dict):
        return {}
    out: Dict[str, Any] = {}
    for key, value in context.items():
        ks = str(key).lower()
        if key in _SENSITIVE_ERROR_CONTEXT_KEYS or any(
            s in ks for s in ("message", "profile", "password", "token", "secret", "content")
        ):
            out[key] = "[REDACTED]"
        else:
            out[key] = value
    return out


def mask_email(email: str) -> str:
    """
    Mask an email for safe logging (e.g. j***@example.com).
    Returns a fixed string if email is empty or invalid.
    """
    if not email or not isinstance(email, str):
        return "***@***"
    s = email.strip()
    if not s or "@" not in s:
        return "***@***"
    local, _, domain = s.partition("@")
    if not local:
        return "***@" + (domain[:3] + "***" if len(domain) >= 3 else "***")
    return local[0] + "***@" + (domain[:3] + "***" if len(domain) >= 3 else "***")
