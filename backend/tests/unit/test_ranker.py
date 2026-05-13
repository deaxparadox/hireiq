"""Tests confirming LMR industries boost in ranker (P-076)."""


def test_lmr_industry_boost_constant_is_positive_and_bounded():
    """LMR_INDUSTRY_BOOST must be > 0 and small enough not to override skill matches."""
    from services.search.ranker import LMR_INDUSTRY_BOOST
    assert 0 < LMR_INDUSTRY_BOOST <= 0.10, (
        f"LMR_INDUSTRY_BOOST={LMR_INDUSTRY_BOOST} should be small (0 < x <= 0.10)"
    )


def test_compute_unified_score_applies_lmr_boost():
    """compute_unified_score must boost companies in lmr_favored_industries."""
    from services.search.ranker import compute_unified_score

    company = {
        "id": "c1",
        "name": "FinTech BV",
        "industry": "Financial Technology",
        "company_type": "startup",
        "jobs_by_class": {"A": [], "B": []},
        "has_matching_jobs": False,
    }
    user_profile = {"resume_skills": [], "career_priority": ""}

    # Score without LMR boost
    score_without, _ = compute_unified_score(
        company=company,
        best_job=None,
        user_profile=user_profile,
        profession_key=None,
        assessments={},
        lmr_favored_industries=[],
    )

    # Score with LMR boost (company industry matches)
    score_with, _ = compute_unified_score(
        company=company,
        best_job=None,
        user_profile=user_profile,
        profession_key=None,
        assessments={},
        lmr_favored_industries=["Financial Technology"],
    )

    assert score_with > score_without, (
        "LMR-boosted score should be higher than non-boosted score"
    )
