# backend/agents/validators.py
"""
Input validation for voice agent (insert_user_information, assess_candidate_performance).
Validates email format, string lengths, strips HTML/script, and enforces numeric ranges.
Raises ValueError with a clear message on failure; callers return {"status": "error", "message": str(e)}.
"""

import re
from typing import Any, Optional

# Email: simple regex + max length (RFC 5322 max local+domain = 254)
EMAIL_MAX_LEN = 254
_EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")

# Max lengths for profile fields (reject if over)
MAX_LEN_NAME = 100
MAX_LEN_EMAIL = 254
MAX_LEN_TARGET_ROLE = 200
MAX_LEN_TEXT = 1000

# Numeric ranges
HOURS_PER_WEEK_MIN = 0
HOURS_PER_WEEK_MAX = 168
SALARY_MIN = 0
SALARY_MAX = 10**9  # 1e9 cap
ASSESSMENT_SCORE_MIN = 0.0
ASSESSMENT_SCORE_MAX = 1.0

# Strip HTML/script tags (remove any <...>)
_HTML_TAG_RE = re.compile(r"<[^>]*>")


def sanitize_string(value: Optional[str]) -> str:
    """
    Strip HTML/script tags from a string. Returns empty string for None/non-string.
    """
    if value is None:
        return ""
    if not isinstance(value, str):
        return ""
    return _HTML_TAG_RE.sub("", value).strip()


def sanitize_value(value: Any) -> Any:
    """
    Recursively sanitize strings in dicts/lists; strip HTML from strings.
    """
    if value is None:
        return value
    if isinstance(value, str):
        return sanitize_string(value)
    if isinstance(value, dict):
        return {k: sanitize_value(v) for k, v in value.items()}
    if isinstance(value, list):
        return [sanitize_value(item) for item in value]
    return value


def validate_email(email: str) -> None:
    """
    Validate email format and length. Raises ValueError if invalid.
    """
    if not email or not isinstance(email, str):
        raise ValueError("Email is required")
    s = email.strip()
    if not s:
        raise ValueError("Email cannot be empty")
    if len(s) > MAX_LEN_EMAIL:
        raise ValueError(f"Email must be at most {MAX_LEN_EMAIL} characters")
    if not _EMAIL_RE.match(s):
        raise ValueError("Invalid email format")


def _check_length(field_name: str, value: str, max_len: int) -> None:
    if len(value) > max_len:
        raise ValueError(f"{field_name} must be at most {max_len} characters")


def validate_profile_string_lengths(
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
    work_life_balance_priority: str,
    career_growth_priority: str,
    tech_stack_priority: str,
    diversity_inclusion_priority: str,
    purpose_culture_priority: str,
    location_flexibility_priority: str,
    communication_style: str,
    teamwork_leadership: str,
    adaptability_creativity: str,
    personality_type: str,
) -> None:
    """
    Validate all profile string field lengths. Raises ValueError if any exceed limit.
    """
    _check_length("resume_full_name", (resume_full_name or ""), MAX_LEN_NAME)
    _check_length("resume_email", (resume_email or ""), MAX_LEN_EMAIL)
    _check_length("target_role", (target_role or ""), MAX_LEN_TARGET_ROLE)
    for name, val in [
        ("target_industry", target_industry),
        ("target_company_type", target_company_type),
        ("target_location", target_location),
        ("current_role", current_role),
        ("availability_to_start", availability_to_start),
        ("visa_sponsorship_required", visa_sponsorship_required),
        ("working_language_pref", working_language_pref),
        ("work_life_balance_priority", work_life_balance_priority),
        ("career_growth_priority", career_growth_priority),
        ("tech_stack_priority", tech_stack_priority),
        ("diversity_inclusion_priority", diversity_inclusion_priority),
        ("purpose_culture_priority", purpose_culture_priority),
        ("location_flexibility_priority", location_flexibility_priority),
        ("communication_style", communication_style),
        ("teamwork_leadership", teamwork_leadership),
        ("adaptability_creativity", adaptability_creativity),
        ("personality_type", personality_type),
    ]:
        _check_length(name, (val or ""), MAX_LEN_TEXT)


def validate_profile_numerics(
    preferred_hours_per_week: int,
    min_salary_fulltime: int,
    min_salary_parttime: int,
) -> None:
    """
    Validate profile numeric fields (hours 0-168, salaries non-negative and capped).
    Raises ValueError if out of range.
    """
    if not isinstance(preferred_hours_per_week, int):
        raise ValueError("preferred_hours_per_week must be an integer")
    if preferred_hours_per_week < HOURS_PER_WEEK_MIN or preferred_hours_per_week > HOURS_PER_WEEK_MAX:
        raise ValueError(
            f"preferred_hours_per_week must be between {HOURS_PER_WEEK_MIN} and {HOURS_PER_WEEK_MAX}"
        )
    for name, val in [
        ("min_salary_fulltime", min_salary_fulltime),
        ("min_salary_parttime", min_salary_parttime),
    ]:
        if not isinstance(val, int):
            raise ValueError(f"{name} must be an integer")
        if val < SALARY_MIN or val > SALARY_MAX:
            raise ValueError(f"{name} must be between {SALARY_MIN} and {SALARY_MAX}")


def validate_assessment_scores(
    communication_clarity: float,
    technical_depth: float,
    domain_expertise: float,
    problem_solving_rigor: float,
    ownership_accountability: float,
    experience_consistency: float,
    impact_evidence: float,
    overall_credibility: float,
) -> None:
    """
    Validate all assessment scores are in [0.0, 1.0]. Raises ValueError if not.
    """
    scores = [
        ("communication_clarity", communication_clarity),
        ("technical_depth", technical_depth),
        ("domain_expertise", domain_expertise),
        ("problem_solving_rigor", problem_solving_rigor),
        ("ownership_accountability", ownership_accountability),
        ("experience_consistency", experience_consistency),
        ("impact_evidence", impact_evidence),
        ("overall_credibility", overall_credibility),
    ]
    for name, val in scores:
        if not isinstance(val, (int, float)):
            raise ValueError(f"{name} must be a number")
        v = float(val)
        if v < ASSESSMENT_SCORE_MIN or v > ASSESSMENT_SCORE_MAX:
            raise ValueError(f"{name} must be between {ASSESSMENT_SCORE_MIN} and {ASSESSMENT_SCORE_MAX}")
