# tests/unit/test_search_metrics.py
"""
Extracted from tests/integration/test_key_based_search.py — passing classes only.
Tests search metrics and ontology cache integration (no DB columns required).
"""

import pytest


class TestSearchMetrics:
    """Test search metrics functionality."""

    def test_metrics_module_imports(self):
        """Verify metrics module can be imported."""
        from graph.components.search.metrics import get_search_metrics, reset_search_metrics
        assert get_search_metrics is not None
        assert reset_search_metrics is not None

    def test_metrics_recording(self):
        """Test recording metrics."""
        from graph.components.search.metrics import get_search_metrics, reset_search_metrics

        reset_search_metrics()
        metrics = get_search_metrics()

        metrics.record_key_success("exact", ["industry_key=fintech"])
        metrics.record_key_success("exact", ["industry_key=healthcare"])
        metrics.record_key_no_results("fuzzy", ["industry_key=unknown"])

        assert metrics.key_based_success == 2
        assert metrics.key_based_no_results == 1
        assert metrics.total_searches == 2

    def test_metrics_summary(self):
        """Test metrics summary generation."""
        from graph.components.search.metrics import get_search_metrics, reset_search_metrics

        reset_search_metrics()
        metrics = get_search_metrics()

        metrics.record_key_success("exact", ["industry_key=test"])
        metrics.record_label_fallback("fuzzy", "no_key", "industry", "Unknown Industry")

        summary = metrics.get_summary()

        assert "total_searches" in summary
        assert "key_success_rate_pct" in summary
        assert "fallback_rate_pct" in summary
        assert "top_missing_keys" in summary


class TestOntologyCacheIntegration:
    """Test ontology cache integration with search."""

    def test_location_lookup(self):
        """Test location lookup from cache."""
        from core.ontology_cache import init_ontology_cache, get_ontology_cache

        init_ontology_cache()
        cache = get_ontology_cache()

        locations = cache.get_locations()
        assert "locations" in locations
