"""Audit (Part 8): scoring-weight verification.

The 2026-05-07 backend audit flagged that two parallel weight sets exist
and pipeline_audit doesn't verify which one applies where:

  - 8-component WEIGHT_* in config/search_config.py drives the per-job
    Apply-Now composite score in services/tiering/apply_now_composite_
    scoring.py (called from company_tiering_service for Tier A/B jobs).

  - 6-component _UNIFIED_WEIGHTS in services/search/ranker.py drives
    the per-company unified relevance score.

Both are intentional but the divergence is easy to mis-read as
duplication. These tests pin the invariants so a refactor that
silently drops one or breaks the sum-to-1 contract fails loudly.
"""

import math


def test_apply_now_weights_sum_to_one():
    """8-component Apply-Now weights must sum to exactly 1.0.

    There's already a module-level assert in search_config.py that runs
    at import time. This test re-asserts it from outside the module so
    the failure surfaces in the test report instead of as an opaque
    ImportError, and gives us a single place to amend the contract if
    the weight count ever changes.
    """
    from config.search_config import (
        WEIGHT_ROLE,
        WEIGHT_SKILLS,
        WEIGHT_SENIORITY,
        WEIGHT_SALARY,
        WEIGHT_LOCATION,
        WEIGHT_LANGUAGE,
        WEIGHT_FRESHNESS,
        WEIGHT_COMPANY_TYPE,
    )

    total = (
        WEIGHT_ROLE
        + WEIGHT_SKILLS
        + WEIGHT_SENIORITY
        + WEIGHT_SALARY
        + WEIGHT_LOCATION
        + WEIGHT_LANGUAGE
        + WEIGHT_FRESHNESS
        + WEIGHT_COMPANY_TYPE
    )
    assert math.isclose(total, 1.0, abs_tol=1e-9), (
        f"Apply-Now WEIGHT_* must sum to 1.0; got {total}"
    )


def test_unified_ranker_weights_sum_to_one():
    """6-component ranker weights must sum to exactly 1.0.

    Mirrors the invariant on the Apply-Now weights. Before this test
    existed there was no assertion on _UNIFIED_WEIGHTS — a typo could
    silently shift scoring without anyone noticing.
    """
    from services.search.ranker import _UNIFIED_WEIGHTS

    total = sum(_UNIFIED_WEIGHTS.values())
    assert math.isclose(total, 1.0, abs_tol=1e-9), f"_UNIFIED_WEIGHTS must sum to 1.0; got {total}"


def test_unified_ranker_has_six_components():
    """The 6-component contract is documented in ranker.py and consumed
    explicitly by name at the scoring site (skill_overlap,
    hiring_activity, salary_match, seniority_role, freshness,
    career_priority). Adding/removing a key without updating the
    scoring formula would silently zero a component."""
    from services.search.ranker import _UNIFIED_WEIGHTS

    expected = {
        "skill_overlap",
        "hiring_activity",
        "salary_match",
        "seniority_role",
        "freshness",
        "career_priority",
    }
    assert set(_UNIFIED_WEIGHTS.keys()) == expected, (
        f"_UNIFIED_WEIGHTS keys must match the scoring formula at "
        f"ranker.py:~423. Got {sorted(_UNIFIED_WEIGHTS.keys())!r}, "
        f"expected {sorted(expected)!r}."
    )


def test_two_scoring_contexts_remain_separate():
    """Regression: the 8-component Apply-Now weights and the 6-component
    ranker weights are two different things. Don't accidentally collapse
    them by importing one set into the other module."""
    from config import search_config
    from services.search import ranker

    # search_config exports the apply-now WEIGHT_* names but NOT the
    # ranker's _UNIFIED_WEIGHTS — and vice versa. If someone re-exports
    # one through the other, this test catches it.
    assert hasattr(search_config, "WEIGHT_ROLE")
    assert not hasattr(search_config, "_UNIFIED_WEIGHTS")
    assert hasattr(ranker, "_UNIFIED_WEIGHTS")
    assert not hasattr(ranker, "WEIGHT_ROLE")
