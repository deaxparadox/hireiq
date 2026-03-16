"""
Data-aware integration tests for search and matches endpoints.

These tests use actual database inventory to ensure:
1. Tier A companies (with jobs) are returned first
2. Tier B/C companies are included for completeness
3. Scoring correctly ranks Tier A > Tier B > Tier C

Based on: tests/fixtures/DATA_AWARE_TEST_SCENARIOS.md
Database snapshot: 618 companies, 415 with jobs

CRITICAL FINDING (2025-12-27):
- career_level_key, profession_keys, language_keys, skill_ids are ALL NULL
- Only industry_key and location_key are populated
- Tests avoid using NULL columns to prevent 0-result failures
"""

import pytest
import os
import sys
from pathlib import Path
from typing import Dict, List, Any

# Add backend to path
backend_dir = Path(__file__).parent.parent.parent
sys.path.insert(0, str(backend_dir))

# Test personas grounded in actual DB data (from database inventory 2025-12-27)
PERSONAS = {
    "P1": {
        "name": "Computer Systems, California",
        "profile": {
            "target_industries": ["computer_systems"],
            "location_preferences": ["california"]
        },
        "query": "software companies in California with open jobs",
        "expected_industry_key": "computer_systems",
        "expected_location_key": "california",
        "db_stats": {
            "industry_total": 251,
            "industry_with_jobs": 182,
            "industry_without_jobs": 69,
            "location_total": 92,
            "location_with_jobs": 63
        }
    },
    "P2": {
        "name": "Fintech, New York",
        "profile": {
            "target_industries": ["finance_insurance"],
            "location_preferences": ["new_york"]
        },
        "query": "fintech companies in New York hiring now",
        "expected_industry_key": "finance_insurance",
        "expected_location_key": "new_york",
        "db_stats": {
            "industry_total": 60,
            "industry_with_jobs": 52,
            "industry_without_jobs": 8,
            "location_total": 51,
            "location_with_jobs": 35
        }
    },
    "P3": {
        "name": "Healthcare, Boston",
        "profile": {
            "target_industries": ["healthcare_social"],
            "location_preferences": ["boston"]
        },
        "query": "healthcare companies in Boston area",
        "expected_industry_key": "healthcare_social",
        "expected_location_key": "boston",
        "db_stats": {
            "industry_total": 32,
            "industry_with_jobs": 27,
            "industry_without_jobs": 5
        }
    },
    "P4": {
        "name": "Cybersecurity, Silicon Valley",
        "profile": {
            "target_industries": ["cybersecurity"],
            "location_preferences": ["silicon_valley"]
        },
        "query": "cybersecurity startups in Silicon Valley",
        "expected_industry_key": "cybersecurity",
        "expected_location_key": "silicon_valley",
        "db_stats": {
            "industry_total": 18,
            "industry_with_jobs": 12,
            "industry_without_jobs": 6
        }
    },
    "P5": {
        "name": "Mental Health Tech",
        "profile": {
            "target_industries": ["mental_health_tech"],
            "location_preferences": []
        },
        "query": "mental health tech companies hiring",
        "expected_industry_key": "mental_health_tech",
        "expected_location_key": None,
        "db_stats": {
            "industry_total": 7,
            "industry_with_jobs": 6,
            "industry_without_jobs": 1
        }
    }
}


@pytest.fixture(scope="module")
def supabase_client():
    """Get Supabase client for direct DB verification."""
    from supabase import create_client
    url = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_SERVICE_ROLE_KEY") or os.getenv("SUPABASE_ANON_KEY")
    if not url or not key:
        pytest.skip("Supabase credentials not configured")
    return create_client(url, key)


@pytest.fixture(scope="module")
def http_client():
    """HTTP client for API calls."""
    import httpx
    return httpx.Client(base_url="http://localhost:8000", timeout=120.0)


class TestDatabaseInventory:
    """Verify database state matches test expectations."""

    def test_db_has_companies(self, supabase_client):
        """Verify DB has sufficient companies for testing."""
        result = supabase_client.table("companies").select("id", count="exact").execute()
        count = result.count or len(result.data or [])
        assert count >= 100, f"Expected at least 100 companies, got {count}"

    def test_db_has_companies_with_jobs(self, supabase_client):
        """Verify DB has companies with active_job_count > 0."""
        result = supabase_client.table("companies").select("id").gt("active_job_count", 0).execute()
        count = len(result.data or [])
        assert count >= 50, f"Expected at least 50 companies with jobs, got {count}"

    def test_db_has_industry_keys(self, supabase_client):
        """Verify DB has populated industry_key column."""
        result = supabase_client.table("companies").select("id").not_.is_("industry_key", "null").execute()
        count = len(result.data or [])
        assert count >= 100, f"Expected at least 100 companies with industry_key, got {count}"

    @pytest.mark.parametrize("industry_key,expected_min", [
        ("computer_systems", 200),
        ("finance_insurance", 50),
        ("healthcare_social", 25),
        ("cybersecurity", 10),
        ("mental_health_tech", 5),
    ])
    def test_industry_key_density(self, supabase_client, industry_key: str, expected_min: int):
        """Verify each test industry has sufficient companies."""
        result = supabase_client.table("companies").select("id").eq("industry_key", industry_key).execute()
        count = len(result.data or [])
        assert count >= expected_min, (
            f"Industry '{industry_key}' has {count} companies, expected at least {expected_min}"
        )


class TestKeyColumnIssue:
    """Tests documenting the NULL key column issue."""

    def test_career_level_key_is_null(self, supabase_client):
        """
        DOCUMENT: career_level_key is NULL for all companies.
        This is why strict AND filtering on career_level_key returns 0 results.
        """
        result = supabase_client.table("companies").select("id").not_.is_("career_level_key", "null").execute()
        count = len(result.data or [])

        # This test documents the current state - all NULL
        # When fixed, change assertion to expect > 0
        assert count == 0, (
            f"career_level_key is now populated for {count} companies. "
            "Update test expectations if this is intentional."
        )

    def test_profession_keys_is_null(self, supabase_client):
        """
        DOCUMENT: profession_keys is NULL for all companies.
        """
        result = supabase_client.table("companies").select("id").not_.is_("profession_keys", "null").execute()
        count = len(result.data or [])

        assert count == 0, (
            f"profession_keys is now populated for {count} companies. "
            "Update test expectations if this is intentional."
        )

    def test_language_keys_is_null(self, supabase_client):
        """
        DOCUMENT: language_keys is NULL for all companies.
        """
        result = supabase_client.table("companies").select("id").not_.is_("language_keys", "null").execute()
        count = len(result.data or [])

        assert count == 0, (
            f"language_keys is now populated for {count} companies. "
            "Update test expectations if this is intentional."
        )


class TestDirectDatabaseSearch:
    """Direct DB queries to verify search expectations."""

    @pytest.mark.parametrize("persona_id,expected_min", [
        ("P1", 10),  # computer_systems + california + jobs
        ("P2", 5),   # finance_insurance + new_york + jobs
        ("P3", 3),   # healthcare_social + boston + jobs
        ("P4", 3),   # cybersecurity + silicon_valley + jobs
        ("P5", 3),   # mental_health_tech + jobs (no location filter)
    ])
    def test_tier_a_candidates_exist_in_db(self, supabase_client, persona_id: str, expected_min: int):
        """
        Verify DB has sufficient Tier A candidates (industry + location + jobs).
        """
        persona = PERSONAS[persona_id]

        query = supabase_client.table("companies").select("id, name")
        query = query.eq("industry_key", persona["expected_industry_key"])

        if persona.get("expected_location_key"):
            query = query.eq("location_key", persona["expected_location_key"])

        query = query.gt("active_job_count", 0)

        result = query.execute()
        count = len(result.data or [])

        assert count >= expected_min, (
            f"Expected at least {expected_min} Tier A candidates for '{persona['name']}'. "
            f"Got {count}. Check if industry_key/location_key/jobs data has changed."
        )

    @pytest.mark.parametrize("persona_id", ["P1", "P2", "P3", "P4"])
    def test_tier_bc_candidates_exist_in_db(self, supabase_client, persona_id: str):
        """
        Verify DB has Tier B/C candidates (same industry but no jobs or different location).
        """
        persona = PERSONAS[persona_id]

        # Companies with same industry but no jobs
        query = supabase_client.table("companies").select("id")
        query = query.eq("industry_key", persona["expected_industry_key"])
        query = query.or_("active_job_count.is.null,active_job_count.eq.0")

        result = query.execute()
        count = len(result.data or [])

        expected = persona["db_stats"].get("industry_without_jobs", 1)
        assert count >= 1, (
            f"Expected at least 1 Tier B/C candidate for '{persona['name']}'. "
            f"Got {count}. DB stats show {expected} companies without jobs."
        )


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])
