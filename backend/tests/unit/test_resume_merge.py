# backend/tests/unit/test_resume_merge.py
"""Sprint 3 Story 15: merge resume candidate fields without touching SearchBrief."""

from models.profile import merge_resume_candidate_fields


def test_merge_fills_empty_scalar_and_skips_search_brief():
    existing = {
        "target_role": "PM",
        "resume_full_name": None,
        "current_role": None,
        "resume_skills": [],
    }
    resume = {
        "resume_full_name": "Alex Example",
        "current_role": "Engineer",
        "resume_skills": ["Python", "Go"],
        "target_role": "CEO",
        "target_industry": "Defense",
    }
    out = merge_resume_candidate_fields(existing, resume)
    assert out["target_role"] == "PM"
    assert out["resume_full_name"] == "Alex Example"
    assert out["current_role"] == "Engineer"
    assert out["resume_skills"] == ["Python", "Go"]


def test_merge_prefers_longer_work_history():
    existing = {
        "resume_work_experience": [{"company": "A", "role": "Dev"}],
    }
    resume = {
        "resume_work_experience": [
            {"company": "A", "role": "Dev"},
            {"company": "B", "role": "Lead"},
        ],
    }
    out = merge_resume_candidate_fields(existing, resume)
    assert len(out["resume_work_experience"]) == 2


def test_cv_pii_redacts_email():
    from utils.cv_pii import redact_pii, detect_pii

    text = "Contact me at jane.doe@example.com for details."
    pii = detect_pii(text)
    out = redact_pii(text, pii)
    assert "[EMAIL]" in out
    assert "jane.doe@example.com" not in out


def test_merge_tier_into_saved_card_preserves_name():
    from services.saved_companies_refresh import _merge_tier_into_saved_card

    existing = {"name": "Acme", "industry": "Tech", "tier": "B"}
    tiered = {"tier": "A", "composite_score": 88, "tier_reason": "2 jobs for you", "matching_jobs": [{"id": "1"}]}
    out = _merge_tier_into_saved_card(existing, tiered)
    assert out["name"] == "Acme"
    assert out["tier"] == "A"
    assert out["composite_score"] == 88
    assert len(out["matching_jobs"]) == 1
