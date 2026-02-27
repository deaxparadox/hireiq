"""
Unit tests for voice agent input validators (backend/agents/validators.py).

Validates: email format/length, string sanitization (HTML/script strip),
profile string lengths, profile numerics, assessment score ranges.

Run from backend directory: pytest tests/unit/test_voice_agent_validators.py -v
"""

import sys
from pathlib import Path

import pytest

# Ensure backend root is on path when tests run from project root
_backend = Path(__file__).resolve().parent.parent.parent
if str(_backend) not in sys.path:
    sys.path.insert(0, str(_backend))

from agents.validators import (
    ASSESSMENT_SCORE_MAX,
    ASSESSMENT_SCORE_MIN,
    EMAIL_MAX_LEN,
    MAX_LEN_EMAIL,
    MAX_LEN_NAME,
    MAX_LEN_TARGET_ROLE,
    MAX_LEN_TEXT,
    sanitize_string,
    sanitize_value,
    validate_assessment_scores,
    validate_email,
    validate_profile_numerics,
    validate_profile_string_lengths,
)


# -----------------------------------------------------------------------------
# sanitize_string
# -----------------------------------------------------------------------------


def test_sanitize_string_strips_html_tags():
    # Tags <...> are removed; content between tags may remain (tags are gone so no script execution)
    assert sanitize_string("Hello <script>alert(1)</script> world") == "Hello alert(1) world"
    assert sanitize_string("a<b>c") == "ac"
    assert sanitize_string("<div>text</div>") == "text"


def test_sanitize_string_strips_style_and_script():
    assert "<script>" not in sanitize_string("x <script>evil</script> y")
    assert "<style>" not in sanitize_string("x <style>.x{}</style> y")


def test_sanitize_string_returns_empty_for_none():
    assert sanitize_string(None) == ""


def test_sanitize_string_returns_empty_for_non_string():
    assert sanitize_string(123) == ""


# -----------------------------------------------------------------------------
# sanitize_value (recursive)
# -----------------------------------------------------------------------------


def test_sanitize_value_recursively_sanitizes_dict():
    out = sanitize_value({"a": "ok", "b": "x<script>y</script>z"})
    assert out == {"a": "ok", "b": "xyz"}


def test_sanitize_value_recursively_sanitizes_list():
    out = sanitize_value(["a", "<b>c</b>", "d"])
    assert out == ["a", "c", "d"]


def test_sanitize_value_passthrough_non_string():
    assert sanitize_value(42) == 42
    assert sanitize_value(None) is None


# -----------------------------------------------------------------------------
# validate_email
# -----------------------------------------------------------------------------


def test_validate_email_accepts_valid():
    validate_email("user@example.com")
    validate_email("a@b.co")
    validate_email("user.name+tag@example.co.uk")


def test_validate_email_rejects_empty():
    with pytest.raises(ValueError, match="required|empty"):
        validate_email("")
    with pytest.raises(ValueError):
        validate_email("   ")


def test_validate_email_rejects_no_at():
    with pytest.raises(ValueError, match="Invalid email"):
        validate_email("userexample.com")


def test_validate_email_rejects_no_dot():
    with pytest.raises(ValueError, match="Invalid email"):
        validate_email("user@examplecom")


def test_validate_email_rejects_too_long():
    # Total length must exceed 254 to be rejected
    long_email = "a" * (EMAIL_MAX_LEN - 4) + "@b.co"  # 250 + 5 = 255 chars
    with pytest.raises(ValueError, match=f"at most {MAX_LEN_EMAIL}"):
        validate_email(long_email)


def test_validate_email_rejects_none():
    with pytest.raises(ValueError):
        validate_email(None)


# -----------------------------------------------------------------------------
# validate_profile_string_lengths
# -----------------------------------------------------------------------------


def _valid_profile_strings():
    """Return a dict of all profile string args at valid lengths."""
    s = "x" * 50  # under all limits
    return {
        "resume_full_name": s,
        "resume_email": "a@b.co",
        "target_role": s,
        "target_industry": s,
        "target_company_type": s,
        "target_location": s,
        "current_role": s,
        "availability_to_start": s,
        "visa_sponsorship_required": "no",
        "working_language_pref": s,
        "work_life_balance_priority": s,
        "career_growth_priority": s,
        "tech_stack_priority": s,
        "diversity_inclusion_priority": s,
        "purpose_culture_priority": s,
        "location_flexibility_priority": s,
        "communication_style": s,
        "teamwork_leadership": s,
        "adaptability_creativity": s,
        "personality_type": s,
    }


def test_validate_profile_string_lengths_accepts_valid():
    kwargs = _valid_profile_strings()
    validate_profile_string_lengths(**kwargs)


def test_validate_profile_string_lengths_rejects_name_over_100():
    kwargs = _valid_profile_strings()
    kwargs["resume_full_name"] = "x" * (MAX_LEN_NAME + 1)
    with pytest.raises(ValueError, match="resume_full_name.*100"):
        validate_profile_string_lengths(**kwargs)


def test_validate_profile_string_lengths_rejects_target_role_over_200():
    kwargs = _valid_profile_strings()
    kwargs["target_role"] = "x" * (MAX_LEN_TARGET_ROLE + 1)
    with pytest.raises(ValueError, match="target_role.*200"):
        validate_profile_string_lengths(**kwargs)


def test_validate_profile_string_lengths_rejects_text_field_over_1000():
    kwargs = _valid_profile_strings()
    kwargs["communication_style"] = "x" * (MAX_LEN_TEXT + 1)
    with pytest.raises(ValueError, match="communication_style.*1000"):
        validate_profile_string_lengths(**kwargs)


# -----------------------------------------------------------------------------
# validate_profile_numerics
# -----------------------------------------------------------------------------


def test_validate_profile_numerics_accepts_valid():
    validate_profile_numerics(
        preferred_hours_per_week=40,
        min_salary_fulltime=50000,
        min_salary_parttime=50,
    )
    validate_profile_numerics(preferred_hours_per_week=0, min_salary_fulltime=0, min_salary_parttime=0)


def test_validate_profile_numerics_rejects_hours_negative():
    with pytest.raises(ValueError, match="preferred_hours_per_week"):
        validate_profile_numerics(
            preferred_hours_per_week=-1,
            min_salary_fulltime=0,
            min_salary_parttime=0,
        )


def test_validate_profile_numerics_rejects_hours_over_168():
    with pytest.raises(ValueError, match="168"):
        validate_profile_numerics(
            preferred_hours_per_week=169,
            min_salary_fulltime=0,
            min_salary_parttime=0,
        )


def test_validate_profile_numerics_rejects_salary_negative():
    with pytest.raises(ValueError, match="min_salary_fulltime"):
        validate_profile_numerics(
            preferred_hours_per_week=40,
            min_salary_fulltime=-1,
            min_salary_parttime=0,
        )


# -----------------------------------------------------------------------------
# validate_assessment_scores
# -----------------------------------------------------------------------------


def test_validate_assessment_scores_accepts_valid():
    validate_assessment_scores(
        communication_clarity=0.5,
        technical_depth=0.8,
        domain_expertise=0.0,
        problem_solving_rigor=1.0,
        ownership_accountability=0.3,
        experience_consistency=0.7,
        impact_evidence=0.5,
        overall_credibility=0.9,
    )


def test_validate_assessment_scores_rejects_below_zero():
    with pytest.raises(ValueError, match="between"):
        validate_assessment_scores(
            communication_clarity=-0.1,
            technical_depth=0.0,
            domain_expertise=0.0,
            problem_solving_rigor=0.0,
            ownership_accountability=0.0,
            experience_consistency=0.0,
            impact_evidence=0.0,
            overall_credibility=0.0,
        )


def test_validate_assessment_scores_rejects_above_one():
    with pytest.raises(ValueError, match="between"):
        validate_assessment_scores(
            communication_clarity=0.0,
            technical_depth=0.0,
            domain_expertise=0.0,
            problem_solving_rigor=0.0,
            ownership_accountability=0.0,
            experience_consistency=0.0,
            impact_evidence=1.1,
            overall_credibility=0.0,
        )


def test_validate_assessment_scores_accepts_boundaries():
    validate_assessment_scores(
        communication_clarity=ASSESSMENT_SCORE_MIN,
        technical_depth=ASSESSMENT_SCORE_MAX,
        domain_expertise=0.0,
        problem_solving_rigor=1.0,
        ownership_accountability=0.0,
        experience_consistency=1.0,
        impact_evidence=0.0,
        overall_credibility=1.0,
    )
