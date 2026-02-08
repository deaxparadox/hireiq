# backend/tests/invariants/test_graph_ranking_invariants.py
"""
Graph Ranking Invariant Tests

Enforces Rule from CODE_INTEGRITY_RULES.md:
Graph ranking affects SORT ORDER only, never tier assignment.

CRITICAL INVARIANTS:
1. Graph ranking never changes tier (A/B/C classification)
2. Graph ranking only affects sort order within tier
3. Graph ranking gracefully degrades if profession_key is missing
4. Feature flag controls activation
5. All input companies are returned (no filtering)

Created: 2026-02-08
Context: Week 1 - Ontology-Powered Ranking Implementation
"""

import pytest
import sys
from pathlib import Path
from typing import Dict, Any, List

# Ensure backend is in path
backend_path = Path(__file__).parent.parent.parent
sys.path.insert(0, str(backend_path))


# =============================================================================
# TEST FIXTURES - Mock companies with known characteristics
# =============================================================================

MOCK_COMPANIES = [
    {
        "company_id": "company-a",
        "name": "TechCorp",
        "industry_key": "information",
        "tier": "A",
        "tier_reason": "2 matching jobs",
    },
    {
        "company_id": "company-b",
        "name": "FinanceInc",
        "industry_key": "finance",
        "tier": "A",
        "tier_reason": "1 matching job",
    },
    {
        "company_id": "company-c",
        "name": "ManufactureCo",
        "industry_key": "manufacturing",
        "tier": "B",
        "tier_reason": "Skills match",
    },
    {
        "company_id": "company-d",
        "name": "HealthPlus",
        "industry_key": "healthcare",
        "tier": "C",
        "tier_reason": "Industry exploration",
    },
    {
        "company_id": "company-e",
        "name": "UnknownCorp",
        "industry_key": None,  # No industry key
        "tier": "C",
        "tier_reason": "Unknown industry",
    },
]


# =============================================================================
# INVARIANT 1: Graph ranking never changes tier
# =============================================================================

class TestGraphRankingNeverChangesTier:
    """
    CRITICAL: Graph ranking must NEVER modify tier assignment.
    Tier is determined by CompanyTieringService based on job matching.
    Graph ranking only affects sort order within the assigned tier.
    """

    def test_tier_preserved_after_graph_ranking(self):
        """Tier values must be identical before and after graph ranking."""
        from services.intelligence.graph_ranking import apply_graph_ranking

        # Record original tiers
        original_tiers = {c["company_id"]: c["tier"] for c in MOCK_COMPANIES}

        # Apply graph ranking
        result = apply_graph_ranking(
            companies=MOCK_COMPANIES,
            profession_key="software_developers",
            thread_id="test-invariant-1"
        )

        # Verify tiers unchanged
        for company in result.companies:
            company_id = company["company_id"]
            assert company["tier"] == original_tiers[company_id], \
                f"Company {company_id} tier changed from {original_tiers[company_id]} to {company['tier']}"

    def test_tier_reason_preserved_after_graph_ranking(self):
        """Tier reason must be preserved (graph adds graph_why, not tier_reason)."""
        from services.intelligence.graph_ranking import apply_graph_ranking

        original_reasons = {c["company_id"]: c["tier_reason"] for c in MOCK_COMPANIES}

        result = apply_graph_ranking(
            companies=MOCK_COMPANIES,
            profession_key="software_developers",
            thread_id="test-invariant-2"
        )

        for company in result.companies:
            company_id = company["company_id"]
            assert company["tier_reason"] == original_reasons[company_id], \
                f"Company {company_id} tier_reason changed"


# =============================================================================
# INVARIANT 2: All input companies returned
# =============================================================================

class TestGraphRankingReturnsAllCompanies:
    """
    Graph ranking must NEVER filter companies.
    All input companies must be present in output.
    """

    def test_all_companies_returned(self):
        """Every input company must appear in output."""
        from services.intelligence.graph_ranking import apply_graph_ranking

        result = apply_graph_ranking(
            companies=MOCK_COMPANIES,
            profession_key="software_developers",
            thread_id="test-invariant-3"
        )

        input_ids = {c["company_id"] for c in MOCK_COMPANIES}
        output_ids = {c["company_id"] for c in result.companies}

        assert input_ids == output_ids, \
            f"Missing companies: {input_ids - output_ids}, Extra: {output_ids - input_ids}"

    def test_empty_input_returns_empty(self):
        """Empty input must return empty output."""
        from services.intelligence.graph_ranking import apply_graph_ranking

        result = apply_graph_ranking(
            companies=[],
            profession_key="software_developers",
            thread_id="test-invariant-4"
        )

        assert result.companies == []
        assert result.applied is False


# =============================================================================
# INVARIANT 3: Graceful degradation without profession_key
# =============================================================================

class TestGraphRankingGracefulDegradation:
    """
    Graph ranking must gracefully degrade when inputs are missing.
    Must never throw, must return input unchanged.
    """

    def test_no_profession_key_returns_unchanged(self):
        """Missing profession_key must return companies unchanged."""
        from services.intelligence.graph_ranking import apply_graph_ranking

        result = apply_graph_ranking(
            companies=MOCK_COMPANIES,
            profession_key=None,
            thread_id="test-invariant-5"
        )

        assert result.applied is False
        assert result.reason == "No profession_key provided"
        assert len(result.companies) == len(MOCK_COMPANIES)

    def test_invalid_profession_key_returns_unchanged(self):
        """Invalid profession_key must not throw, must return companies."""
        from services.intelligence.graph_ranking import apply_graph_ranking

        result = apply_graph_ranking(
            companies=MOCK_COMPANIES,
            profession_key="nonexistent_profession_xyz",
            thread_id="test-invariant-6"
        )

        # Should not throw, should return companies
        assert len(result.companies) == len(MOCK_COMPANIES)
        # May or may not apply depending on ontology lookup


# =============================================================================
# INVARIANT 4: Graph ranking adds fields, doesn't remove
# =============================================================================

class TestGraphRankingAddsFieldsOnly:
    """
    Graph ranking must only ADD fields (graph_score, graph_why).
    Must never remove existing fields.
    """

    def test_existing_fields_preserved(self):
        """All existing fields must be preserved."""
        from services.intelligence.graph_ranking import apply_graph_ranking

        result = apply_graph_ranking(
            companies=MOCK_COMPANIES,
            profession_key="software_developers",
            thread_id="test-invariant-7"
        )

        for i, company in enumerate(result.companies):
            original = MOCK_COMPANIES[i]
            for key in original.keys():
                assert key in company, f"Field '{key}' missing after graph ranking"

    def test_graph_score_field_added(self):
        """graph_score field must be added to all companies."""
        from services.intelligence.graph_ranking import apply_graph_ranking

        result = apply_graph_ranking(
            companies=MOCK_COMPANIES,
            profession_key="software_developers",
            thread_id="test-invariant-8"
        )

        if result.applied:
            for company in result.companies:
                assert "graph_score" in company, \
                    f"Company {company['company_id']} missing graph_score"
                assert isinstance(company["graph_score"], (int, float)), \
                    f"graph_score must be numeric, got {type(company['graph_score'])}"


# =============================================================================
# INVARIANT 5: Sort order respects tier hierarchy
# =============================================================================

class TestGraphRankingSortOrder:
    """
    When sorting within tier, tier hierarchy must be preserved.
    Tier A before Tier B before Tier C.
    """

    def test_tier_order_preserved_when_sorting(self):
        """Sorting by graph_score must preserve tier order."""
        from services.intelligence.graph_ranking import sort_companies_by_graph_score

        # Create companies with known graph scores
        companies = [
            {"company_id": "1", "tier": "C", "graph_score": 0.9},  # High score, low tier
            {"company_id": "2", "tier": "A", "graph_score": 0.1},  # Low score, high tier
            {"company_id": "3", "tier": "B", "graph_score": 0.5},
            {"company_id": "4", "tier": "A", "graph_score": 0.8},  # High score, high tier
        ]

        sorted_companies = sort_companies_by_graph_score(companies, within_tier=True)

        # Verify tier order: all A's before all B's before all C's
        tier_sequence = [c["tier"] for c in sorted_companies]

        a_indices = [i for i, t in enumerate(tier_sequence) if t == "A"]
        b_indices = [i for i, t in enumerate(tier_sequence) if t == "B"]
        c_indices = [i for i, t in enumerate(tier_sequence) if t == "C"]

        if a_indices and b_indices:
            assert max(a_indices) < min(b_indices), "All A's must come before B's"
        if b_indices and c_indices:
            assert max(b_indices) < min(c_indices), "All B's must come before C's"

    def test_within_tier_sorted_by_graph_score(self):
        """Within each tier, companies must be sorted by graph_score descending."""
        from services.intelligence.graph_ranking import sort_companies_by_graph_score

        companies = [
            {"company_id": "1", "tier": "A", "graph_score": 0.3},
            {"company_id": "2", "tier": "A", "graph_score": 0.7},
            {"company_id": "3", "tier": "A", "graph_score": 0.5},
        ]

        sorted_companies = sort_companies_by_graph_score(companies, within_tier=True)

        scores = [c["graph_score"] for c in sorted_companies]
        assert scores == sorted(scores, reverse=True), \
            "Within tier, companies must be sorted by graph_score descending"


# =============================================================================
# INVARIANT 6: Idempotency
# =============================================================================

class TestGraphRankingIdempotency:
    """
    Graph ranking must be idempotent.
    Applying it multiple times must produce same result.
    """

    def test_applying_twice_gives_same_result(self):
        """Applying graph ranking twice must be idempotent."""
        from services.intelligence.graph_ranking import apply_graph_ranking

        result1 = apply_graph_ranking(
            companies=MOCK_COMPANIES,
            profession_key="software_developers",
            thread_id="test-idempotent-1"
        )

        result2 = apply_graph_ranking(
            companies=result1.companies,
            profession_key="software_developers",
            thread_id="test-idempotent-2"
        )

        # Scores should be the same
        for c1, c2 in zip(result1.companies, result2.companies):
            assert c1.get("graph_score") == c2.get("graph_score"), \
                f"Graph score changed on second application for {c1['company_id']}"


# =============================================================================
# RUN TESTS
# =============================================================================

if __name__ == "__main__":
    pytest.main([__file__, "-v"])
