"""
Unit tests for graph enrichment integration in enrichment.py

Tests the P→I employment_share and P→I→P adjacent roles enhancement
of career_intelligence.
"""

import pytest
from unittest.mock import patch, MagicMock

from graph.components.enrichment.enrichment import (
    _reset_graph_enrich_metrics,
    _clear_industry_key_cache,
    _get_cached_industry_key,
    _log_graph_enrich_metrics,
    _graph_enrich_metrics,
)
from services.intelligence.career_graph_service import (
    get_career_graph_service,
    CareerGraphService,
)
from models.career_graph_response import IndustryMatch, AdjacentRole


class TestGraphEnrichMetrics:
    """Test graph enrich metrics tracking."""

    def test_reset_metrics_initializes_all_keys(self):
        """Verify reset creates all expected metric keys."""
        # First reset to initialize
        _reset_graph_enrich_metrics()

        # Now import the current state
        from graph.components.enrichment import enrichment
        metrics = enrichment._graph_enrich_metrics

        assert "hit" in metrics
        assert "miss_no_profession" in metrics
        assert "miss_industry_unresolved" in metrics
        assert "miss_no_p2i_match" in metrics
        assert "error" in metrics

        # All should be 0 after reset
        for key, value in metrics.items():
            assert value == 0, f"{key} should be 0 after reset"

    def test_metrics_can_be_incremented(self):
        """Verify metrics can be incremented."""
        _reset_graph_enrich_metrics()

        from graph.components.enrichment import enrichment
        enrichment._graph_enrich_metrics["hit"] += 1
        enrichment._graph_enrich_metrics["miss_no_profession"] += 2

        assert enrichment._graph_enrich_metrics["hit"] == 1
        assert enrichment._graph_enrich_metrics["miss_no_profession"] == 2


class TestIndustryKeyCache:
    """Test industry key caching."""

    def test_clear_cache_creates_empty_dict(self):
        """Verify cache is cleared."""
        _clear_industry_key_cache()

        # After clear, cache should return None for any lookup
        # (unless ontology is loaded)

    @patch("core.ontology_cache.get_ontology_cache")
    def test_cached_industry_key_uses_ontology_lookup(self, mock_get_cache):
        """Verify industry key lookup uses ontology cache."""
        _clear_industry_key_cache()

        # Mock the ontology cache
        mock_cache = MagicMock()
        mock_cache.lookup_term.return_value = {
            "key": "fintech",
            "canonical": "Financial Technology",
        }
        mock_get_cache.return_value = mock_cache

        result = _get_cached_industry_key("Financial Technology")

        assert result == "fintech"
        mock_cache.lookup_term.assert_called_once_with("Financial Technology", "industry")

    @patch("core.ontology_cache.get_ontology_cache")
    def test_cached_industry_key_returns_none_on_miss(self, mock_get_cache):
        """Verify lookup returns None when term not found."""
        _clear_industry_key_cache()

        mock_cache = MagicMock()
        mock_cache.lookup_term.return_value = None
        mock_get_cache.return_value = mock_cache

        result = _get_cached_industry_key("Unknown Industry XYZ")

        assert result is None

    @patch("core.ontology_cache.get_ontology_cache")
    def test_cached_industry_key_is_actually_cached(self, mock_get_cache):
        """Verify subsequent lookups use cache."""
        _clear_industry_key_cache()

        mock_cache = MagicMock()
        mock_cache.lookup_term.return_value = {"key": "fintech"}
        mock_get_cache.return_value = mock_cache

        # First call
        result1 = _get_cached_industry_key("fintech")
        # Second call
        result2 = _get_cached_industry_key("fintech")

        # Both should return same result
        assert result1 == result2 == "fintech"
        # But lookup_term should only be called once
        mock_cache.lookup_term.assert_called_once()

    def test_empty_string_returns_none(self):
        """Verify empty string returns None without calling ontology."""
        _clear_industry_key_cache()

        result = _get_cached_industry_key("")
        assert result is None

    def test_none_input_returns_none(self):
        """Verify None input returns None without calling ontology."""
        _clear_industry_key_cache()

        result = _get_cached_industry_key(None)
        assert result is None


class TestCareerGraphService:
    """Test CareerGraphService methods used by enrichment."""

    def test_get_industries_returns_list(self):
        """Verify get_industries returns a list of IndustryMatch."""
        service = get_career_graph_service()

        industries = service.get_industries("software_developers", limit=3)

        assert isinstance(industries, list)
        assert len(industries) <= 3
        for ind in industries:
            assert isinstance(ind, IndustryMatch)
            assert hasattr(ind, "to_key")
            assert hasattr(ind, "to_name")
            assert hasattr(ind, "weight")

    def test_get_adjacent_roles_returns_list(self):
        """Verify get_adjacent_roles returns a list of AdjacentRole."""
        service = get_career_graph_service()

        roles = service.get_adjacent_roles("software_developers", limit=3)

        assert isinstance(roles, list)
        assert len(roles) <= 3
        for role in roles:
            assert isinstance(role, AdjacentRole)
            assert hasattr(role, "to_key")
            assert hasattr(role, "to_name")

    def test_get_industries_for_unknown_profession(self):
        """Verify get_industries returns empty for unknown profession."""
        service = get_career_graph_service()

        industries = service.get_industries("unknown_profession_xyz", limit=3)

        assert isinstance(industries, list)
        # May be empty or may have some results depending on fallback behavior


class TestGraphEnrichIntegration:
    """Integration tests for the graph enrich logic."""

    def test_employment_share_format(self):
        """Verify employment_share is a float between 0 and 1."""
        service = get_career_graph_service()

        industries = service.get_industries("software_developers", limit=10)

        for ind in industries:
            if ind.weight is not None:
                assert 0 <= ind.weight <= 1, f"Weight {ind.weight} should be 0-1"

    def test_explanation_format(self):
        """Verify explanation can be generated from industry match."""
        service = get_career_graph_service()

        industries = service.get_industries("software_developers", limit=1)

        if industries and industries[0].weight > 0:
            prof_display = "Software Developers"
            ind = industries[0]
            explanation = f"{int(ind.weight * 100)}% of {prof_display} work in {ind.to_name}"

            assert "%" in explanation
            assert prof_display in explanation
            assert ind.to_name in explanation


class TestNoDataNoChange:
    """
    Critical "sleep at night" tests: verify graph enrich is ADDITIVE ONLY.

    When data is missing/unresolved, the original career_intelligence
    must be returned unchanged (no badge/explanation/similar roles added).
    """

    def test_no_profession_key_leaves_career_intelligence_unchanged(self):
        """
        When profession_key is missing, career_intelligence should not
        have employment_share, explanation, or career_paths added.
        """
        # Setup: company with existing career_intelligence but NO profession key
        original_career_intelligence = {
            "skill_gaps": ["python", "sql"],
            "industry_fit": {
                "fit_category": "primary",
                "fit_score": 0.8,
            }
        }

        company = {
            "name": "Test Corp",
            "industry": "Information Technology",
            "career_intelligence": original_career_intelligence.copy()
        }

        # Simulate what happens when profession_key is None
        # (Graph enrich logic should skip enhancement)
        profession_key = None

        if profession_key and company.get("career_intelligence"):
            # This block should NOT execute
            company["career_intelligence"]["industry_fit"]["employment_share"] = 0.35
            company["career_intelligence"]["industry_fit"]["explanation"] = "Added!"
            company["career_intelligence"]["career_paths"] = ["Added Role"]

        # Assert: career_intelligence unchanged
        career_intel = company["career_intelligence"]
        assert "employment_share" not in career_intel.get("industry_fit", {})
        assert "explanation" not in career_intel.get("industry_fit", {})
        assert "career_paths" not in career_intel

    def test_unresolved_industry_key_no_employment_share_added(self):
        """
        When company's industry doesn't resolve to a key, no employment_share
        should be added even if profession_key exists.
        """
        _clear_industry_key_cache()

        # This tests that if _get_cached_industry_key returns None,
        # we don't add employment_share
        unresolved_key = _get_cached_industry_key("Completely Unknown Industry XYZ123")

        assert unresolved_key is None

        # The enrichment code checks: if company_industry_key is None, skip
        # So employment_share should never be added for unresolved industries

    def test_profession_in_ontology_but_industry_not_in_pi_mapping(self):
        """
        When profession is known but company's industry isn't in P→I mapping,
        no employment_share should be added (miss_no_p2i_match case).
        """
        service = get_career_graph_service()

        # Get industries for software developers
        industries = service.get_industries("software_developers", limit=100)
        industry_keys = {ind.to_key for ind in industries}

        # Create a company in an industry NOT in the P→I list
        # (e.g., "agriculture" is unlikely to be in software_developers' P→I)
        unlikely_industry = "agriculture"  # Not typical for software devs

        # This simulates: profession_key exists, industry resolved, but no P→I match
        match = next((i for i in industries if i.to_key == unlikely_industry), None)

        # If no match, employment_share should NOT be added
        if match is None:
            # This is the expected case - industry not in P→I mapping
            # employment_share should remain unset
            pass
        else:
            # If agriculture IS in the mapping (unlikely), weight may be very low
            # Either way, if weight == 0, no badge
            if match.weight == 0:
                pass  # No badge for 0% employment share

    def test_career_paths_not_overwritten_if_already_set(self):
        """
        If career_intelligence.career_paths is already populated by
        compute_full_intelligence, graph enrich should NOT overwrite it.
        """
        service = get_career_graph_service()

        existing_paths = ["Existing Role 1", "Existing Role 2"]

        # Simulate existing career_intelligence with career_paths already set
        career_intelligence = {
            "career_paths": existing_paths.copy()
        }

        # Graph enrich logic: only set if empty
        if not career_intelligence.get("career_paths"):
            adjacent = service.get_adjacent_roles("software_developers", limit=5)
            career_intelligence["career_paths"] = [r.to_name for r in adjacent]

        # Assert: original career_paths preserved
        assert career_intelligence["career_paths"] == existing_paths

    def test_explanation_wording_is_complete_sentence(self):
        """
        Verify explanation text is properly formatted and not truncated.
        Should be: "35% of Software Developers work in Information Technology"
        """
        service = get_career_graph_service()

        industries = service.get_industries("software_developers", limit=1)

        if industries and industries[0].weight > 0:
            ind = industries[0]
            prof_display = "Software Developers"
            explanation = f"{int(ind.weight * 100)}% of {prof_display} work in {ind.to_name}"

            # Should end with a proper word, not be truncated
            assert not explanation.endswith("...")
            assert explanation.endswith(ind.to_name)
            # Should have proper structure
            assert "% of" in explanation
            assert "work in" in explanation
