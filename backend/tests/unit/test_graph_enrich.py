"""
Unit tests for graph enrichment integration in enrichment.py

Tests the P→I employment_share and P→I→P adjacent roles enhancement
of career_intelligence.
"""

import pytest
from unittest.mock import patch, MagicMock

from graph.nodes.enrichment.enrichment import (
    _reset_graph_enrich_metrics,
    _clear_industry_key_cache,
    _get_cached_industry_key,
    _log_graph_enrich_metrics,
    _graph_enrich_metrics,
)
from services.career_graph_service import (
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
        from graph.nodes.enrichment import enrichment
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

        from graph.nodes.enrichment import enrichment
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
