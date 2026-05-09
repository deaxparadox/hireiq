"""Audit fix: LMR-favored industries must rank higher.

Background — post_voice_tasks._generate_lmr writes the user's top
labor-market-relevant industries to user_profiles.cached_lmr_industries.
The normalizer reads them and appends to ctx.expanded_industry_terms,
which the retriever uses to broaden the candidate set. But the ranker
had zero references to those terms — so LMR-favored companies SURFACED
but didn't rank higher than equivalent non-LMR companies. The product
vision of "LMR-favored industries rank first" was unimplemented.

These tests pin the fix:
- compute_unified_score adds LMR_INDUSTRY_BOOST when company.industry
  matches one of the user's lmr_favored_industries
- The boost is not applied when no LMR list is supplied
- The boost is not applied when the company's industry doesn't match
- The boost is bounded by the 0-100 score cap
- breakdown["lmr_boost"] reflects what was applied
"""

from services.search.ranker import (
    LMR_INDUSTRY_BOOST,
    compute_unified_score,
)


def _make_company(industry: str) -> dict:
    return {
        "id": "co-1",
        "name": "Acme",
        "industry": industry,
        # Minimal fields for the scorer to not deal-break.
        "description": "A test company.",
    }


def _make_job() -> dict:
    return {
        "id": "job-1",
        "title": "Software Engineer",
        "description": "Python role",
        "extracted_skills": ["python"],
        "salary_min_usd": 80000,
        "salary_max_usd": 120000,
    }


PROFILE = {
    "user_id": "u-1",
    "resume_skills": ["python"],
    "experience_level": "mid",
    "target_salary": 100000,
}


def test_no_lmr_list_means_no_boost():
    """When lmr_favored_industries is None the breakdown's lmr_boost
    must be 0 — the prior behavior."""
    score, br = compute_unified_score(
        company=_make_company("Software"),
        best_job=_make_job(),
        user_profile=PROFILE,
        lmr_favored_industries=None,
    )
    assert br["lmr_boost"] == 0.0
    assert 0 <= score <= 100


def test_empty_lmr_list_means_no_boost():
    score, br = compute_unified_score(
        company=_make_company("Software"),
        best_job=_make_job(),
        user_profile=PROFILE,
        lmr_favored_industries=[],
    )
    assert br["lmr_boost"] == 0.0


def test_lmr_match_boosts_score():
    """Score with LMR boost > score without, when the company's
    industry matches an LMR-favored industry."""
    company = _make_company("Software Development")
    job = _make_job()

    base, br_base = compute_unified_score(
        company=company,
        best_job=job,
        user_profile=PROFILE,
        lmr_favored_industries=None,
    )
    boosted, br_boosted = compute_unified_score(
        company=company,
        best_job=job,
        user_profile=PROFILE,
        lmr_favored_industries=["Software"],
    )

    assert br_base["lmr_boost"] == 0.0
    assert br_boosted["lmr_boost"] == LMR_INDUSTRY_BOOST
    # Boost translates to ~5 score points (LMR_INDUSTRY_BOOST * 100).
    # Allow 1-point tolerance for rounding when raw is near a 0.5 boundary.
    assert boosted >= base
    if base < 95:  # only assert when not already at the cap
        assert boosted - base >= int(LMR_INDUSTRY_BOOST * 100) - 1


def test_lmr_no_match_no_boost():
    """Company industry doesn't overlap with any LMR favorite → no boost."""
    score, br = compute_unified_score(
        company=_make_company("Construction"),
        best_job=_make_job(),
        user_profile=PROFILE,
        lmr_favored_industries=["Software", "Data Infrastructure", "Fintech"],
    )
    assert br["lmr_boost"] == 0.0


def test_lmr_match_is_case_insensitive():
    """LMR list often comes from KG with mixed casing; matching must
    be case-insensitive on both sides."""
    score, br = compute_unified_score(
        company=_make_company("SOFTWARE DEVELOPMENT"),
        best_job=_make_job(),
        user_profile=PROFILE,
        lmr_favored_industries=["software"],
    )
    assert br["lmr_boost"] == LMR_INDUSTRY_BOOST


def test_lmr_match_substring_either_direction():
    """'Software' should match 'Software Development' AND vice versa,
    so KG-style short labels and DB-style long labels both connect."""
    # Company industry is the longer label, LMR has the short one
    _, br1 = compute_unified_score(
        company=_make_company("Software Development"),
        best_job=_make_job(),
        user_profile=PROFILE,
        lmr_favored_industries=["Software"],
    )
    assert br1["lmr_boost"] == LMR_INDUSTRY_BOOST

    # Company industry is the short label, LMR has the longer one
    _, br2 = compute_unified_score(
        company=_make_company("Software"),
        best_job=_make_job(),
        user_profile=PROFILE,
        lmr_favored_industries=["Software Development"],
    )
    assert br2["lmr_boost"] == LMR_INDUSTRY_BOOST


def test_lmr_boost_cannot_push_score_above_100():
    """Score is capped at 100 even when raw + boost would exceed 1.0."""
    # Build a company whose base score is already near 100.
    company = _make_company("Software")
    job = _make_job()
    profile = {
        **PROFILE,
        # Skills aligned with the job to drive base score high
        "resume_skills": ["python"],
    }

    score, br = compute_unified_score(
        company=company,
        best_job=job,
        user_profile=profile,
        lmr_favored_industries=["Software"],
    )
    assert score <= 100


def test_lmr_skips_blank_entries():
    """Defensive: LMR list with empty/whitespace entries shouldn't
    falsely match any company."""
    _, br = compute_unified_score(
        company=_make_company("Construction"),
        best_job=_make_job(),
        user_profile=PROFILE,
        lmr_favored_industries=["", "   ", None],  # type: ignore[list-item]
    )
    assert br["lmr_boost"] == 0.0


def test_lmr_boost_constant_is_documented_value():
    """Don't let LMR_INDUSTRY_BOOST drift accidentally — 0.05 is the
    audit-prescribed magnitude (5 points on the 0-100 scale)."""
    assert LMR_INDUSTRY_BOOST == 0.05
