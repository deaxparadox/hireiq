"""
Tests for template-based match reason generation (services/search/match_reasons.py).

Replaces old LLM-based _generate_match_reasons tests.
"""

from services.search.match_reasons import generate_match_reasons
from services.search.normalized_context import NormalizedContext, TaggedField, FieldSource


def _ctx(**kwargs) -> NormalizedContext:
    """Helper to build a NormalizedContext with tagged fields."""
    ctx = NormalizedContext()
    for k, v in kwargs.items():
        if hasattr(ctx, k) and isinstance(getattr(ctx, k), TaggedField):
            object.__setattr__(ctx, k, TaggedField(value=v, source=FieldSource.EXPLICIT))
        else:
            object.__setattr__(ctx, k, v)
    return ctx


def test_skills_match_reason():
    company = {"matched_skills": ["python", "sql", "pandas"], "matched_job_titles": []}
    ctx = _ctx(role="Data Engineer")
    reasons = generate_match_reasons(company, ctx)
    assert any("skills match" in r.lower() for r in reasons)


def test_role_match_reason():
    company = {"matched_skills": [], "matched_job_titles": ["Data Engineer", "ML Engineer"]}
    ctx = _ctx(role="Data Engineer")
    reasons = generate_match_reasons(company, ctx)
    assert any("hiring for" in r.lower() for r in reasons)


def test_role_match_suppressed_when_no_role():
    company = {"matched_skills": [], "matched_job_titles": ["Data Engineer"]}
    ctx = _ctx()  # No role set
    reasons = generate_match_reasons(company, ctx)
    assert not any("hiring for" in r.lower() for r in reasons)


def test_industry_alignment_reason():
    company = {
        "matched_skills": [],
        "matched_job_titles": [],
        "industry": "Financial Services",
    }
    ctx = _ctx(industry="Financial Services")
    reasons = generate_match_reasons(company, ctx)
    assert any("target industry" in r.lower() for r in reasons)


def test_no_fallback_to_tier_reason():
    """tier_reason should NOT appear in match reasons — it's used in badge only."""
    company = {
        "matched_skills": [],
        "matched_job_titles": [],
        "tier_reason": "12 open positions",
    }
    ctx = _ctx()
    reasons = generate_match_reasons(company, ctx)
    assert "12 open positions" not in " ".join(reasons)


def test_max_three_reasons():
    company = {
        "matched_skills": ["python", "sql"],
        "matched_job_titles": ["Engineer"],
        "industry": "Technology",
        "score_breakdown": {"location_match": 0.9},
        "location": "Berlin, Germany",
        "role_match_job_count": 10,
    }
    ctx = _ctx(role="Engineer", industry="Technology", location="Berlin")
    reasons = generate_match_reasons(company, ctx)
    assert len(reasons) <= 3


def test_handles_none_fields_gracefully():
    company = {"matched_skills": None, "matched_job_titles": None, "industry": None}
    ctx = _ctx()
    reasons = generate_match_reasons(company, ctx)
    assert isinstance(reasons, list)
