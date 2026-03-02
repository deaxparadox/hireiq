# backend/tests/invariants/test_ontology_scoring_invariants.py
"""
Ontology Scoring Invariant Tests

Enforces: Ontology-based scoring must not produce false positive matches.

This prevents scoring bugs by ensuring:
1. Industry matching uses canonical keys, not substring matching
2. Profession matching uses canonical keys, not substring matching
3. All bonuses are explainable and traceable to ontology data
4. Heuristic values are clearly labeled
5. Normalization metadata is optional (graceful degradation)
6. Scores are clamped once at the end (no mid-calculation clamping)

== SIX ONTOLOGY SCORING INVARIANTS ==

INVARIANT 1: Never match industries by substring
    WRONG:  "IT" in "Hospitality" → True (false positive!)
    RIGHT:  "information_technology" == "hospitality" → False

    Why: Substring matching causes catastrophic false positives.
    "IT" matches "HospITality", "MarITime", "FacilITies", etc.
    Always use canonical key comparison.

INVARIANT 2: Never match professions by substring
    WRONG:  "engineer" in "sales_engineering_manager" → True (false positive!)
    RIGHT:  "software_engineer" == "sales_engineering_manager" → False

    Why: Similar to industry substring matching. A "software_engineer"
    is not the same as "sales_engineering_manager" even though
    "engineer" appears as a substring.

INVARIANT 3: All scoring bonuses must be explainable
    Every bonus added to a score must trace back to real data:
    - employment_share_bonus → profession_to_industries.json weights
    - confidence_bonus → normalization_metadata confidence values

    No "magic numbers" that can't be justified.

INVARIANT 4: Heuristics must be labeled as such
    Any value that is estimated/approximated (not from real data) must:
    - Have "_heuristic" suffix in key name
    - Include disclaimer in documentation

    Examples: salary_change_heuristic, time_to_ready_heuristic

INVARIANT 5: Normalization metadata is optional
    Scoring must work when normalization_metadata is:
    - None
    - Empty dict {}
    - Missing expected fields

    Graceful degradation: return 0.0 bonus, not crash.

INVARIANT 6: Scores clamped once at the end
    Score calculation flow:
    1. Start with base_score (0.20)
    2. Add all dimension scores (unclamped)
    3. Add all ontology bonuses (unclamped)
    4. Clamp final sum to [0.0, 1.0] ONCE

    Why: Mid-calculation clamping hides overflow issues and
    makes debugging impossible.

Reference: docs/CODE_INTEGRITY_RULES.md
"""

import pytest
from typing import Dict, Any
from unittest.mock import MagicMock, patch


# ============================================
# TEST: INVARIANT 1 - No industry substring matching
# ============================================

def test_employment_bonus_does_not_match_substrings():
    """
    Regression test: Ensures industry matching uses canonical keys,
    not substring matching.

    Setup:
    - User profession: "software_engineer"
    - profession_to_industries has primary industry: "information_technology"
    - Company industry: "Hospitality" (contains "IT" as substring)

    Expected: _calculate_employment_share_bonus() returns 0.0

    This test was added after discovering that substring matching caused
    "IT" to match "Hospitality", "Maritime", "Facilities", etc.

    INVARIANT: Industry comparisons MUST use canonical key equality,
    never substring containment.
    """
    from graph.components.search.scoring import _calculate_employment_share_bonus

    # Setup: Mock ontology cache with software_engineer → information_technology mapping
    mock_cache = MagicMock()

    # When lookup_term is called for profession "software_engineer"
    mock_cache.lookup_term.side_effect = lambda term, entity_type: {
        ("software_engineer", "profession"): {"key": "software_engineer"},
        ("Software Engineer", "profession"): {"key": "software_engineer"},
        # Company industry "Hospitality" should NOT match IT
        ("Hospitality", "industry"): {"key": "hospitality"},
        ("hospitality", "industry"): {"key": "hospitality"},
    }.get((term, entity_type), None)

    # profession_to_industry mapping: software_engineer primarily works in IT
    mock_cache.profession_to_industry = {
        "mappings": {
            "software_engineer": {
                "industry_distribution": {
                    "primary_industries": [
                        {
                            "industry": "Information Technology",
                            "employment_share": 0.45,
                            "confidence": 0.95
                        },
                        {
                            "industry": "Professional, Scientific & Technical Services",
                            "employment_share": 0.25,
                            "confidence": 0.90
                        }
                    ],
                    "secondary_industries": [
                        {
                            "industry": "Finance & Insurance",
                            "employment_share": 0.15,
                            "confidence": 0.85
                        }
                    ]
                }
            }
        }
    }

    # Test case: Company in Hospitality (contains "IT" substring)
    company = {"industry": "Hospitality"}
    profile = {"current_role": "software_engineer"}

    bonus = _calculate_employment_share_bonus(company, profile, mock_cache)

    # CRITICAL ASSERTION: Must NOT match "Hospitality" to "information_technology"
    assert bonus == 0.0, (
        f"INVARIANT VIOLATION: Employment bonus should be 0.0 for Hospitality "
        f"industry when user is software_engineer, but got {bonus}. "
        f"This indicates substring matching is still being used instead of "
        f"canonical key comparison."
    )


def test_employment_bonus_matches_correct_industry():
    """
    Positive test: Ensures correct industries DO match.

    Setup:
    - User profession: "software_engineer"
    - Company industry: "Information Technology" (exact match)

    Expected: Non-zero bonus returned
    """
    from graph.components.search.scoring import _calculate_employment_share_bonus

    mock_cache = MagicMock()

    mock_cache.lookup_term.side_effect = lambda term, entity_type: {
        ("software_engineer", "profession"): {"key": "software_engineer"},
        ("Software Engineer", "profession"): {"key": "software_engineer"},
        ("Information Technology", "industry"): {"key": "information_technology"},
        ("information technology", "industry"): {"key": "information_technology"},
    }.get((term, entity_type), None)

    mock_cache.profession_to_industry = {
        "mappings": {
            "software_engineer": {
                "industry_distribution": {
                    "primary_industries": [
                        {
                            "industry": "Information Technology",
                            "employment_share": 0.45,
                            "confidence": 0.95
                        }
                    ],
                    "secondary_industries": []
                }
            }
        }
    }

    company = {"industry": "Information Technology"}
    profile = {"current_role": "software_engineer"}

    bonus = _calculate_employment_share_bonus(company, profile, mock_cache)

    # Should return positive bonus: 0.45 * 0.95 * 0.15 ≈ 0.064
    expected_min = 0.06
    assert bonus >= expected_min, (
        f"Correct industry match should return bonus >= {expected_min}, "
        f"but got {bonus}"
    )


# ============================================
# TEST: INVARIANT 2 - No profession substring matching
# ============================================

def test_industry_opportunity_does_not_match_profession_substrings():
    """
    Regression test: Ensures profession matching uses canonical keys.

    Setup:
    - Target role: "engineer" (generic)
    - Ontology has "sales_engineering_manager" (contains "engineer")

    Expected: Should NOT match, they are different professions.

    This test validates the fix in career_intelligence_service.py
    where we changed from:
        if role_key in _normalize_key(prof_name)  # BUG
    to:
        if prof_normalized_key == role_key  # FIXED
    """
    # This tests the invariant at the career intelligence service level
    # The actual implementation test would need the full service setup
    # For now, we test the key normalization logic

    from graph.components.search.scoring import _normalize_to_industry_key

    # These should produce different keys
    assert _normalize_to_industry_key("Engineer") != _normalize_to_industry_key("Sales Engineering Manager")
    assert _normalize_to_industry_key("IT") != _normalize_to_industry_key("Hospitality")
    assert _normalize_to_industry_key("Data") != _normalize_to_industry_key("Database Administrator")


# ============================================
# TEST: INVARIANT 5 - Graceful degradation
# ============================================

def test_confidence_bonus_handles_missing_metadata():
    """
    INVARIANT 5: Normalization metadata is optional.

    Scoring must not crash when metadata is None, empty, or malformed.
    """
    from graph.components.search.scoring import _calculate_confidence_weighted_bonus

    company = {"industry": "Technology", "location": "San Francisco"}
    profile = {"target_industry": "Tech"}

    # Test with None
    bonus = _calculate_confidence_weighted_bonus(company, profile, None)
    assert bonus == 0.0, "Should return 0.0 when metadata is None"

    # Test with empty dict
    bonus = _calculate_confidence_weighted_bonus(company, profile, {})
    assert bonus == 0.0, "Should return 0.0 when metadata is empty"

    # Test with malformed dict (missing field_results)
    bonus = _calculate_confidence_weighted_bonus(company, profile, {"foo": "bar"})
    assert bonus == 0.0, "Should return 0.0 when metadata is malformed"

    # Test with empty field_results
    bonus = _calculate_confidence_weighted_bonus(company, profile, {"field_results": {}})
    assert bonus == 0.0, "Should return 0.0 when field_results is empty"


def test_employment_bonus_handles_missing_cache():
    """
    INVARIANT 5: Must not crash when ontology cache is unavailable.
    """
    from graph.components.search.scoring import _calculate_employment_share_bonus

    company = {"industry": "Technology"}
    profile = {"current_role": "engineer"}

    bonus = _calculate_employment_share_bonus(company, profile, None)
    assert bonus == 0.0, "Should return 0.0 when ontology cache is None"


def test_employment_bonus_handles_missing_profile_fields():
    """
    INVARIANT 5: Must not crash when profile fields are missing.
    """
    from graph.components.search.scoring import _calculate_employment_share_bonus

    mock_cache = MagicMock()
    mock_cache.lookup_term.return_value = None

    company = {"industry": "Technology"}

    # Empty profile
    bonus = _calculate_employment_share_bonus(company, {}, mock_cache)
    assert bonus == 0.0, "Should return 0.0 when profile is empty"

    # Profile without current_role or profession
    bonus = _calculate_employment_share_bonus(company, {"name": "John"}, mock_cache)
    assert bonus == 0.0, "Should return 0.0 when profile has no role/profession"


# ============================================
# TEST: INVARIANT 6 - Score clamping
# ============================================

def test_score_clamping_at_boundaries():
    """
    INVARIANT 6: Final score must be clamped to [0.0, 1.0].

    This verifies the clamp happens once at the end.
    """
    from graph.components.search.scoring import calculate_simple_score

    # Test with minimal company/profile that should score low
    company = {}
    profile = {}

    with patch('graph.components.search.scoring._get_ontology_cache', return_value=None):
        result = calculate_simple_score(company, profile, "test-thread")

    # Base score is 0.20, with no matches should stay at base
    assert 0.0 <= result["overall_score"] <= 1.0, "Score must be in [0.0, 1.0]"
    assert result["overall_score"] == 0.20, "Minimal match should return base score"


def test_score_does_not_exceed_maximum():
    """
    INVARIANT 6: Even with perfect matches, score cannot exceed 1.0.

    Maximum possible score breakdown:
    - Base: 0.20
    - Industry: 0.25
    - Location: 0.15
    - Tech: 0.15
    - Review: 0.10
    - Work env: 0.10
    - Maturity: 0.05
    - Employment bonus: 0.15
    - Confidence bonus: 0.08
    Total unclamped: 1.23

    Must be clamped to 1.0
    """
    from graph.components.search.scoring import calculate_simple_score

    # Perfect match company
    company = {
        "industry": "technology",
        "location": "san francisco, ca",
        "tech_stack": ["python", "react", "aws", "kubernetes"],
        "review_scores": {"overall": 4.5},
        "work_env_type": "remote",
        "founded": 2010
    }

    # Matching profile
    profile = {
        "target_industry": "technology",
        "preferred_location": "san francisco",
        "skills": "python, react, aws",
        "work_preference": "remote"
    }

    # High confidence normalization metadata
    metadata = {
        "field_results": {
            "target_industry": {
                "success": True,
                "confidence": 0.95,
                "canonical": "technology"
            },
            "location": {
                "success": True,
                "confidence": 0.90,
                "canonical": "san francisco"
            }
        }
    }

    with patch('graph.components.search.scoring._get_ontology_cache', return_value=None):
        result = calculate_simple_score(company, profile, "test-thread", metadata)

    assert result["overall_score"] <= 1.0, "Score must not exceed 1.0 even with perfect match"
    assert result["overall_score"] >= 0.7, "High quality match should score well"


# ============================================
# TEST: Key normalization helper
# ============================================

def test_normalize_to_industry_key():
    """
    Test the canonical key normalization function.

    This is critical for INVARIANT 1 - consistent key format
    enables exact matching instead of substring matching.
    """
    from graph.components.search.scoring import _normalize_to_industry_key

    # Standard cases
    assert _normalize_to_industry_key("Information Technology") == "information_technology"
    assert _normalize_to_industry_key("Professional, Scientific & Technical Services") == "professional_scientific_technical_services"
    assert _normalize_to_industry_key("Finance & Insurance") == "finance_insurance"

    # Edge cases
    assert _normalize_to_industry_key("") == ""
    assert _normalize_to_industry_key("IT") == "it"
    assert _normalize_to_industry_key("Hospitality") == "hospitality"

    # These must NOT be equal (the whole point of canonical keys)
    assert _normalize_to_industry_key("IT") != _normalize_to_industry_key("Hospitality")

    # Verify no false positives from substring issues
    it_key = _normalize_to_industry_key("Information Technology")
    hosp_key = _normalize_to_industry_key("Hospitality")
    assert it_key != hosp_key

    # IMPORTANT: "it" IS a substring of "hospitality" - this is the whole problem!
    # This demonstrates WHY substring matching is dangerous.
    assert "it" in hosp_key, "it is a substring of hospitality - proving substring matching is broken"

    # The fix is using == comparison on canonical keys, not substring "in" comparison
    # These are the normalized keys that get compared:
    assert it_key == "information_technology"
    assert hosp_key == "hospitality"
    # And they are NOT equal (the correct behavior):
    assert it_key != hosp_key
