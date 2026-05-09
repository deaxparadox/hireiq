"""Audit fix #2 — 5 of 8 assessment dimensions previously had zero
effect on ranking.

Background — _sig_seniority_role consumed overall_credibility,
technical_depth, and communication_clarity. The other 5 dimensions
(domain_expertise, problem_solving_rigor, ownership_accountability,
experience_consistency, impact_evidence) were collected by the
post-voicebot persona pipeline but only displayed on the persona
page — they had zero effect on which companies the user saw.

These tests pin the new contract: a small additive boost
(ASSESSMENT_STRENGTH_BOOST_MAX = 0.05) is applied to compute_unified_score
proportional to the average of the 5 dimensions. Strong assessments
nudge the score up by ~5 points, weak ones by ~1-2, missing/no
assessments by zero.
"""

from services.search.ranker import (
    ASSESSMENT_STRENGTH_BOOST_MAX,
    _ASSESSMENT_BOOST_DIMENSIONS,
    _compute_assessment_strength_boost,
    compute_unified_score,
)


# ---------------------------------------------------------------------------
# Pure helper tests
# ---------------------------------------------------------------------------


def test_no_assessments_means_zero_boost():
    assert _compute_assessment_strength_boost(None) == 0.0
    assert _compute_assessment_strength_boost({}) == 0.0


def test_only_old_dimensions_present_means_zero_boost():
    """The 3 dimensions already consumed by _sig_seniority_role do NOT
    contribute to the new boost — only the 5 unused dims count."""
    assessments = {
        "overall_credibility": 1.0,
        "technical_depth": 1.0,
        "communication_clarity": 1.0,
    }
    assert _compute_assessment_strength_boost(assessments) == 0.0


def test_all_5_dims_at_one_yields_max_boost():
    assessments = {dim: 1.0 for dim in _ASSESSMENT_BOOST_DIMENSIONS}
    boost = _compute_assessment_strength_boost(assessments)
    assert boost == ASSESSMENT_STRENGTH_BOOST_MAX


def test_all_5_dims_at_zero_yields_zero_boost():
    assessments = {dim: 0.0 for dim in _ASSESSMENT_BOOST_DIMENSIONS}
    boost = _compute_assessment_strength_boost(assessments)
    assert boost == 0.0


def test_average_drives_boost_proportionally():
    """Mean 0.5 → boost 0.025 (half of max)."""
    assessments = {dim: 0.5 for dim in _ASSESSMENT_BOOST_DIMENSIONS}
    boost = _compute_assessment_strength_boost(assessments)
    assert abs(boost - (ASSESSMENT_STRENGTH_BOOST_MAX * 0.5)) < 1e-9


def test_partial_dims_use_only_present_values():
    """If only 2 of the 5 are present, average over those 2, not over 5."""
    assessments = {"impact_evidence": 1.0, "ownership_accountability": 1.0}
    boost = _compute_assessment_strength_boost(assessments)
    # Two values both 1.0 → mean 1.0 → max boost
    assert boost == ASSESSMENT_STRENGTH_BOOST_MAX


def test_out_of_range_values_clamped_into_unit_interval():
    """Defensive: a corrupt upstream value of 5.0 must not produce a
    boost of 0.25. Clamp to [0, 1] before averaging."""
    assessments = {dim: 5.0 for dim in _ASSESSMENT_BOOST_DIMENSIONS}
    boost = _compute_assessment_strength_boost(assessments)
    assert boost == ASSESSMENT_STRENGTH_BOOST_MAX

    assessments_neg = {dim: -3.0 for dim in _ASSESSMENT_BOOST_DIMENSIONS}
    assert _compute_assessment_strength_boost(assessments_neg) == 0.0


def test_non_numeric_values_skipped_not_crashed():
    """A non-numeric value must be skipped, not crash."""
    assessments = {
        "domain_expertise": "high",  # bad shape
        "impact_evidence": 1.0,
    }
    boost = _compute_assessment_strength_boost(assessments)
    # Only impact_evidence counts → mean 1.0 → max boost
    assert boost == ASSESSMENT_STRENGTH_BOOST_MAX


# ---------------------------------------------------------------------------
# Integration with compute_unified_score
# ---------------------------------------------------------------------------


def _company_and_job():
    return (
        {"id": "co-1", "name": "Acme", "industry": "Software", "description": "."},
        {
            "id": "j-1",
            "title": "Software Engineer",
            "extracted_skills": ["python"],
            "salary_min_usd": 80000,
            "salary_max_usd": 120000,
        },
    )


def test_strong_assessment_boosts_unified_score():
    company, job = _company_and_job()
    profile = {"user_id": "u-1", "resume_skills": ["python"], "target_salary": 100000}
    strong = {dim: 1.0 for dim in _ASSESSMENT_BOOST_DIMENSIONS}

    base, br_base = compute_unified_score(
        company=company,
        best_job=job,
        user_profile=profile,
    )
    boosted, br_boosted = compute_unified_score(
        company=company,
        best_job=job,
        user_profile=profile,
        assessments=strong,
    )

    assert br_base["assessment_boost"] == 0.0
    assert br_boosted["assessment_boost"] == ASSESSMENT_STRENGTH_BOOST_MAX
    assert boosted >= base
    if base < 95:
        # +5 points expected (within rounding)
        assert boosted - base >= int(ASSESSMENT_STRENGTH_BOOST_MAX * 100) - 1


def test_weak_assessment_yields_smaller_boost_than_strong():
    company, job = _company_and_job()
    profile = {"user_id": "u-1", "resume_skills": ["python"]}
    weak = {dim: 0.2 for dim in _ASSESSMENT_BOOST_DIMENSIONS}
    strong = {dim: 0.9 for dim in _ASSESSMENT_BOOST_DIMENSIONS}

    _, br_weak = compute_unified_score(
        company=company,
        best_job=job,
        user_profile=profile,
        assessments=weak,
    )
    _, br_strong = compute_unified_score(
        company=company,
        best_job=job,
        user_profile=profile,
        assessments=strong,
    )

    assert 0 < br_weak["assessment_boost"] < br_strong["assessment_boost"]


def test_assessment_boost_capped_at_score_100():
    """If raw + boost > 1.0, the final score must still be ≤ 100."""
    company, job = _company_and_job()
    profile = {"user_id": "u-1", "resume_skills": ["python"]}
    strong = {dim: 1.0 for dim in _ASSESSMENT_BOOST_DIMENSIONS}
    score, _ = compute_unified_score(
        company=company,
        best_job=job,
        user_profile=profile,
        assessments=strong,
    )
    assert score <= 100


def test_assessment_boost_constant_is_documented_value():
    """0.05 max is the audit-prescribed magnitude. Don't drift."""
    assert ASSESSMENT_STRENGTH_BOOST_MAX == 0.05
