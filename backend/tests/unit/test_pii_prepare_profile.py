# backend/tests/unit/test_pii_prepare_profile.py
"""Sprint 3c Story 3: PII helpers for LLM-bound payloads."""

from utils.pii import (
    prepare_profile_for_llm,
    redact_free_text_for_llm,
    sanitize_previous_sessions_for_llm,
    sanitize_user_fact_sheet_for_llm,
)


def test_prepare_profile_for_llm_blocks_and_redacts():
    raw = {
        "resume_full_name": "Jane Doe",
        "resume_email": "jane@example.com",
        "min_salary_fulltime": 150000,
        "visa_sponsorship_required": True,
        "current_role": "Engineer",
        "resume_skills": ["Python"],
        "extra_noise": "should not appear",
    }
    out = prepare_profile_for_llm(raw)
    assert out["resume_full_name"] == "[CANDIDATE]"
    assert out["resume_email"] == "[EMAIL]"
    assert "min_salary_fulltime" not in out
    assert "visa_sponsorship_required" not in out
    assert out["current_role"] == "Engineer"
    assert out["resume_skills"] == ["Python"]
    assert "extra_noise" not in out


def test_sanitize_user_fact_sheet_allowlist_and_voice_prefix():
    fs = {
        "voice_current_role": {"value": "PM"},
        "voice_resume_email": "x@y.com",
        "voice_secret_notes": "nope",
        "random_key": "drop me",
    }
    out = sanitize_user_fact_sheet_for_llm(fs)
    assert "voice_current_role" in out
    assert "random_key" not in out
    assert "voice_secret_notes" not in out
    assert out["voice_resume_email"] == "[EMAIL]"


def test_sanitize_previous_sessions_redacts_emails_in_summary():
    rows = [{"summary": "User said reach me at a@b.co for updates", "id": 1}]
    cleaned = sanitize_previous_sessions_for_llm(rows)
    assert "[EMAIL]" in cleaned[0]["summary"]
    assert "a@b.co" not in cleaned[0]["summary"]


def test_redact_free_text_for_llm():
    assert redact_free_text_for_llm("ping foo@bar.com end") == "ping [EMAIL] end"
