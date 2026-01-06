# tests/integration/test_key_based_search.py
"""
Acceptance Tests for Key-Based Search

Phase 3: Verify that key-based queries work correctly and fall back
appropriately when keys are missing.
"""

import pytest
import os
import sys

# Add backend to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '../..'))

from dotenv import load_dotenv
load_dotenv()


@pytest.fixture
def supabase_client():
    """Get Supabase client for testing."""
    from supabase import create_client
    url = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_SERVICE_ROLE_KEY") or os.getenv("SUPABASE_ANON_KEY")
    if not url or not key:
        pytest.skip("Supabase credentials not available")
    return create_client(url, key)


class TestKeyBasedSearch:
    """Test key-based search functionality."""

    def test_industry_key_column_exists(self, supabase_client):
        """Verify industry_key column exists in companies table."""
        result = supabase_client.table("companies").select("id, industry_key").limit(1).execute()
        assert result.data is not None, "Query should succeed"
        # Column should exist (even if null)
        if result.data:
            assert "industry_key" in result.data[0], "industry_key column should exist"

    def test_location_key_column_exists(self, supabase_client):
        """Verify location_key column exists in companies table."""
        result = supabase_client.table("companies").select("id, location_key").limit(1).execute()
        assert result.data is not None, "Query should succeed"
        if result.data:
            assert "location_key" in result.data[0], "location_key column should exist"

    def test_skill_ids_column_exists(self, supabase_client):
        """Verify skill_ids column exists in companies table."""
        result = supabase_client.table("companies").select("id, skill_ids").limit(1).execute()
        assert result.data is not None, "Query should succeed"
        if result.data:
            assert "skill_ids" in result.data[0], "skill_ids column should exist"

    def test_industry_key_query(self, supabase_client):
        """Test querying by industry_key."""
        # Query companies with computer_systems industry key
        result = supabase_client.table("companies").select("id, name, industry_key").eq(
            "industry_key", "computer_systems"
        ).limit(10).execute()

        # Should return results (we backfilled this key)
        assert result.data is not None
        if result.data:
            for company in result.data:
                assert company["industry_key"] == "computer_systems"

    def test_location_key_query(self, supabase_client):
        """Test querying by location_key."""
        # Query companies in Berlin
        result = supabase_client.table("companies").select("id, name, location_key").eq(
            "location_key", "berlin"
        ).limit(10).execute()

        assert result.data is not None
        if result.data:
            for company in result.data:
                assert company["location_key"] == "berlin"

    def test_combined_key_query(self, supabase_client):
        """Test querying by industry_key AND location_key."""
        # Query software companies in specific location
        result = supabase_client.table("companies").select(
            "id, name, industry_key, location_key"
        ).eq("industry_key", "information").eq("location_key", "chicago").limit(10).execute()

        assert result.data is not None
        # Results should match both filters
        for company in result.data or []:
            assert company["industry_key"] == "information"
            assert company["location_key"] == "chicago"

    def test_key_coverage_statistics(self, supabase_client):
        """Verify backfill coverage meets threshold."""
        # Get total count
        total_result = supabase_client.table("companies").select("id", count="exact").execute()
        total = total_result.count or 0

        # Get count with industry_key
        industry_key_result = supabase_client.table("companies").select(
            "id", count="exact"
        ).not_.is_("industry_key", "null").execute()
        with_industry_key = industry_key_result.count or 0

        # Get count with location_key
        location_key_result = supabase_client.table("companies").select(
            "id", count="exact"
        ).not_.is_("location_key", "null").execute()
        with_location_key = location_key_result.count or 0

        # Calculate coverage
        industry_coverage = (with_industry_key / total * 100) if total > 0 else 0
        location_coverage = (with_location_key / total * 100) if total > 0 else 0

        print(f"\nKey Coverage Statistics:")
        print(f"  Total companies: {total}")
        print(f"  With industry_key: {with_industry_key} ({industry_coverage:.1f}%)")
        print(f"  With location_key: {with_location_key} ({location_coverage:.1f}%)")

        # Assert minimum coverage thresholds
        assert industry_coverage >= 50, f"Industry key coverage {industry_coverage:.1f}% below 50% threshold"
        assert location_coverage >= 50, f"Location key coverage {location_coverage:.1f}% below 50% threshold"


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

        # Reset to clean state
        reset_search_metrics()
        metrics = get_search_metrics()

        # Record some events
        metrics.record_key_success("exact", ["industry_key=fintech"])
        metrics.record_key_success("exact", ["industry_key=healthcare"])
        metrics.record_key_no_results("fuzzy", ["industry_key=unknown"])

        # Verify counts
        assert metrics.key_based_success == 2
        assert metrics.key_based_no_results == 1
        assert metrics.total_searches == 2

    def test_metrics_summary(self):
        """Test metrics summary generation."""
        from graph.components.search.metrics import get_search_metrics, reset_search_metrics

        reset_search_metrics()
        metrics = get_search_metrics()

        # Record events
        metrics.record_key_success("exact", ["industry_key=test"])
        metrics.record_label_fallback("fuzzy", "no_key", "industry", "Unknown Industry")

        summary = metrics.get_summary()

        assert "total_searches" in summary
        assert "key_success_rate_pct" in summary
        assert "fallback_rate_pct" in summary
        assert "top_missing_keys" in summary


class TestOntologyCacheIntegration:
    """Test ontology cache integration with search."""

    def test_ontology_cache_loads(self):
        """Verify ontology cache loads successfully."""
        from core.ontology_cache import init_ontology_cache, get_ontology_cache

        stats = init_ontology_cache()
        cache = get_ontology_cache()

        assert cache is not None
        assert stats.industry_entries > 0
        assert stats.profession_entries > 0

    def test_industry_lookup(self):
        """Test industry key lookup from cache."""
        from core.ontology_cache import init_ontology_cache, get_ontology_cache

        init_ontology_cache()
        cache = get_ontology_cache()

        # Test known industry lookup
        industries = cache.get_industry_taxonomy()
        assert "industries" in industries
        assert len(industries["industries"]) > 0

    def test_location_lookup(self):
        """Test location lookup from cache."""
        from core.ontology_cache import init_ontology_cache, get_ontology_cache

        init_ontology_cache()
        cache = get_ontology_cache()

        # Test location data
        locations = cache.get_locations()
        assert "locations" in locations


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
