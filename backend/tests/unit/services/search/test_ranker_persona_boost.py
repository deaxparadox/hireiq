"""Audit fix #5 — persona-driven category boost in ranker.

Background — the post-voicebot persona pipeline writes
labor_market_research.recommended_categories to user_profiles. The
migration comment explicitly described those categories as "PL category
strings for search boost". But until this fix nothing in the search
pipeline read them: persona was computed and displayed but had zero
influence on which companies appeared or how they ranked.

These tests pin the new contract:
1. _extract_persona_categories pulls the right field from the profile.
2. compute_unified_score adds PERSONA_CATEGORY_BOOST when company.categories
   overlaps with the persona's recommended_categories.
3. No overlap / no recommended_categories → no boost.
4. The boost is exact-match (lowercased) since PL categories are a
   fixed taxonomy.
5. Final score is bounded by the 0-100 cap.
"""

from services.search.ranker import (
    PERSONA_CATEGORY_BOOST,
    _extract_persona_categories,
    compute_unified_score,
)


def _company_with_cats(categories):
    return {
        "id": "co-1",
        "name": "Acme",
        "industry": "Software",
        "description": ".",
        "categories": list(categories),
    }


def _job():
    return {
        "id": "j-1",
        "title": "Engineer",
        "extracted_skills": ["python"],
        "salary_min_usd": 80000,
        "salary_max_usd": 120000,
    }


PROFILE = {"user_id": "u-1", "resume_skills": ["python"], "target_salary": 100000}


# ---------------------------------------------------------------------------
# Helper tests
# ---------------------------------------------------------------------------


def test_extract_handles_missing_lmr_blob():
    assert _extract_persona_categories({}) == []
    assert _extract_persona_categories({"labor_market_research": None}) == []


def test_extract_handles_non_dict_lmr_blob():
    """Defensive — if some upstream wrote a string instead of a dict, return []."""
    assert _extract_persona_categories({"labor_market_research": "oops"}) == []


def test_extract_handles_missing_recommended_categories_key():
    profile = {"labor_market_research": {"top_industries": [{"name": "x"}]}}
    assert _extract_persona_categories(profile) == []


def test_extract_handles_non_list_recommended_categories():
    profile = {"labor_market_research": {"recommended_categories": "fintech"}}
    assert _extract_persona_categories(profile) == []


def test_extract_returns_clean_strings():
    profile = {
        "labor_market_research": {
            "recommended_categories": ["Fintech", "  Banking  ", "", None, 42, "Insurance"],
        }
    }
    out = _extract_persona_categories(profile)
    assert "Fintech" in out
    assert "Banking" in out
    assert "Insurance" in out
    assert "" not in out
    assert None not in out
    assert 42 not in out


# ---------------------------------------------------------------------------
# Boost integration tests
# ---------------------------------------------------------------------------


def test_no_persona_categories_means_no_boost():
    score, br = compute_unified_score(
        company=_company_with_cats(["fintech", "banking"]),
        best_job=_job(),
        user_profile=PROFILE,
        persona_favored_categories=None,
    )
    assert br["persona_category_boost"] == 0.0


def test_persona_category_match_applies_boost():
    company = _company_with_cats(["fintech", "banking"])
    base, br_base = compute_unified_score(
        company=company,
        best_job=_job(),
        user_profile=PROFILE,
        persona_favored_categories=None,
    )
    boosted, br_boosted = compute_unified_score(
        company=company,
        best_job=_job(),
        user_profile=PROFILE,
        persona_favored_categories=["fintech", "logistics"],
    )
    assert br_base["persona_category_boost"] == 0.0
    assert br_boosted["persona_category_boost"] == PERSONA_CATEGORY_BOOST
    assert boosted >= base


def test_no_overlap_means_no_boost():
    score, br = compute_unified_score(
        company=_company_with_cats(["construction"]),
        best_job=_job(),
        user_profile=PROFILE,
        persona_favored_categories=["fintech", "saas"],
    )
    assert br["persona_category_boost"] == 0.0


def test_match_is_case_insensitive():
    score, br = compute_unified_score(
        company=_company_with_cats(["FinTech"]),
        best_job=_job(),
        user_profile=PROFILE,
        persona_favored_categories=["fintech"],
    )
    assert br["persona_category_boost"] == PERSONA_CATEGORY_BOOST


def test_company_with_empty_categories_is_safe():
    score, br = compute_unified_score(
        company=_company_with_cats([]),
        best_job=_job(),
        user_profile=PROFILE,
        persona_favored_categories=["fintech"],
    )
    assert br["persona_category_boost"] == 0.0


def test_company_with_no_categories_field_is_safe():
    company = {"id": "co-1", "name": "Acme", "industry": "Software", "description": "."}
    # No categories key at all.
    score, br = compute_unified_score(
        company=company,
        best_job=_job(),
        user_profile=PROFILE,
        persona_favored_categories=["fintech"],
    )
    assert br["persona_category_boost"] == 0.0


def test_persona_boost_constant_documented_value():
    """0.04 is the audit-prescribed magnitude — slightly smaller than
    LMR (0.05) since persona categories are narrower."""
    assert PERSONA_CATEGORY_BOOST == 0.04


def test_score_capped_at_100_with_persona_boost():
    company = _company_with_cats(["fintech"])
    score, _ = compute_unified_score(
        company=company,
        best_job=_job(),
        user_profile=PROFILE,
        persona_favored_categories=["fintech"],
    )
    assert score <= 100
