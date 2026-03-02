"""
Integration invariant tests for Hard Constraint Filtering.

These tests verify the end-to-end contract:
- Filtered jobs never appear in tiered results
- Filtering runs before classification
- Pipeline is deterministic

This is the SAFETY NET that locks the pipeline end-to-end.
"""

import pytest
from typing import Dict, List, Any

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(__file__))))

from services.filtering import FactFilterService
from services.filtering.models import (
    Job,
    UserProfile as FilteringUserProfile,
    FilterFlag,
    RemovalReason,
)
from services.filtering.constants import (
    LANGUAGE_ALIASES,
    LEVEL_ORDER,
    LEVEL_ALIASES,
    MAX_LEVEL_DISTANCE,
    REGION_COUNTRIES,
    ONSITE_ARRANGEMENTS,
    REMOTE_ARRANGEMENTS,
    HYBRID_ARRANGEMENTS,
)


# =============================================================================
# INTEGRATION INVARIANT: Filtered jobs never appear in tiered results
# =============================================================================


class TestFilteringIntegrationInvariant:
    """
    Tests that verify the filtering-to-tiering pipeline contract.

    Key invariant: A job removed by FactFilterService NEVER appears
    in any subsequent processing stage.
    """

    def test_filtered_jobs_never_in_kept_jobs(self):
        """Jobs removed by filter must not appear in kept_jobs."""
        service = FactFilterService()

        # Level filtering is disabled (career_level doesn't exist in user_profiles)
        # Only language and location filtering are active
        jobs = [
            {"id": "keep_1", "title": "Engineer", "language": "english", "level": "mid"},
            {"id": "remove_1", "title": "Engineer", "language": "dutch", "level": "mid"},
            {"id": "keep_2", "title": "Engineer", "language": "english", "level": "senior"},
            {"id": "keep_3", "title": "VP", "language": "english", "level": "vp"},
        ]

        user = {
            "id": "u1",
            "language": "english",
        }

        result = service.filter(jobs, user)

        # Extract kept job IDs
        kept_ids = {job["id"] for job in result["kept_jobs"]}
        removed_ids = {job["id"] for job in result["removed_jobs"]}

        # Invariant: removed jobs are NOT in kept_jobs
        assert "remove_1" in removed_ids, "Dutch job should be removed"
        assert "remove_1" not in kept_ids, "Removed job appeared in kept_jobs!"

        # Invariant: kept jobs are NOT in removed_jobs
        assert "keep_1" in kept_ids
        assert "keep_2" in kept_ids
        assert "keep_3" in kept_ids  # VP job kept (level filtering disabled)
        assert "keep_1" not in removed_ids
        assert "keep_2" not in removed_ids
        assert "keep_3" not in removed_ids

    def test_filtering_is_deterministic_across_runs(self):
        """Same input always produces same output (pipeline determinism)."""
        service = FactFilterService()

        jobs = [
            {"id": "1", "title": "Engineer", "language": "english", "level": "mid"},
            {"id": "2", "title": "Engineer", "language": "dutch", "level": "mid"},
            {"id": "3", "title": "Engineer", "language": None, "level": "mid"},
        ]

        user = {"id": "u1", "language": "english", "level": "mid"}

        # Run multiple times
        results = [service.filter(jobs, user) for _ in range(5)]

        # All results must be identical
        first_kept_ids = {j["id"] for j in results[0]["kept_jobs"]}
        first_removed_ids = {j["id"] for j in results[0]["removed_jobs"]}

        for i, result in enumerate(results[1:], 2):
            kept_ids = {j["id"] for j in result["kept_jobs"]}
            removed_ids = {j["id"] for j in result["removed_jobs"]}

            assert kept_ids == first_kept_ids, f"Run {i} had different kept_jobs"
            assert removed_ids == first_removed_ids, f"Run {i} had different removed_jobs"

    def test_empty_jobs_handled_gracefully(self):
        """Empty job list doesn't break the pipeline."""
        service = FactFilterService()

        result = service.filter([], {"id": "u1", "language": "english"})

        assert result["kept_jobs"] == []
        assert result["removed_jobs"] == []
        assert result["stats"]["kept"] == 0
        assert result["stats"]["removed"] == 0

    def test_empty_user_profile_handled_gracefully(self):
        """Empty/minimal user profile doesn't break the pipeline."""
        service = FactFilterService()

        jobs = [
            {"id": "1", "title": "Engineer", "language": "english", "level": "mid"},
            {"id": "2", "title": "Engineer", "language": "dutch", "level": "mid"},
        ]

        # Minimal user - no filtering criteria
        result = service.filter(jobs, {"id": "u1"})

        # All jobs should be kept (can't filter without criteria)
        assert result["stats"]["kept"] == 2
        assert result["stats"]["removed"] == 0

    def test_tiering_receives_only_kept_jobs(self):
        """
        Simulate the tiering pipeline receiving filtered results.

        This test mimics what happens in company_tiering_service.py:
        1. Jobs are fetched
        2. Jobs are filtered
        3. Only kept_jobs go to tiering

        Note: Level filtering is disabled (career_level doesn't exist in user_profiles).
        Only language and location filtering are active.
        """
        service = FactFilterService()

        # Simulate jobs_by_company structure from tiering service
        jobs_by_company = {
            "company_1": [
                {"id": "j1", "title": "Engineer", "language": "english", "level": "mid"},
                {"id": "j2", "title": "Engineer", "language": "dutch", "level": "mid"},
            ],
            "company_2": [
                {"id": "j3", "title": "Senior Dev", "language": "english", "level": "senior"},
                {"id": "j4", "title": "CTO", "language": "english", "level": "c_level"},
            ],
        }

        user = {"id": "u1", "language": "english"}

        # Simulate filtering step (as done in company_tiering_service.py)
        filtered_jobs_by_company = {}
        all_removed_ids = set()

        for company_id, company_jobs in jobs_by_company.items():
            filter_result = service.filter(company_jobs, user)
            filtered_jobs_by_company[company_id] = filter_result["kept_jobs"]
            all_removed_ids.update(j["id"] for j in filter_result["removed_jobs"])

        # Invariant: removed jobs never appear in filtered results
        for company_id, kept_jobs in filtered_jobs_by_company.items():
            kept_ids = {j["id"] for j in kept_jobs}
            leaked_jobs = kept_ids & all_removed_ids
            assert not leaked_jobs, \
                f"Removed jobs leaked into company {company_id}: {leaked_jobs}"

        # Verify expected filtering (only language-based)
        assert "j2" in all_removed_ids, "Dutch job should be removed"

        # Verify kept jobs (level filtering disabled, so j4 is kept)
        company_1_kept = {j["id"] for j in filtered_jobs_by_company["company_1"]}
        company_2_kept = {j["id"] for j in filtered_jobs_by_company["company_2"]}

        assert company_1_kept == {"j1"}, f"Company 1 should only have j1, got {company_1_kept}"
        assert company_2_kept == {"j3", "j4"}, f"Company 2 should have j3 and j4 (level filtering disabled), got {company_2_kept}"


class TestFilteringDoesNotLeakIntoTiering:
    """
    Tests that filtering concerns don't leak into tiering concerns.

    These are boundary tests that ensure the separation of concerns
    is maintained at the integration level.
    """

    def test_filtering_result_has_no_tier_information(self):
        """Filter results must not contain tier-related fields."""
        service = FactFilterService()

        jobs = [{"id": "1", "title": "Engineer", "language": "english", "level": "mid"}]
        user = {"id": "u1", "language": "english", "level": "mid"}

        result = service.filter(jobs, user)

        # Check kept_jobs don't have tier fields
        for job in result["kept_jobs"]:
            assert "tier" not in job, "Filtering added tier to job"
            assert "tier_reason" not in job, "Filtering added tier_reason to job"
            assert "match_class" not in job, "Filtering added match_class to job"
            assert "score" not in job, "Filtering added score to job"

    def test_filtering_result_structure_is_stable(self):
        """Filter result structure must be exactly as documented."""
        service = FactFilterService()

        jobs = [{"id": "1", "title": "Engineer", "language": "english", "level": "mid"}]
        user = {"id": "u1", "language": "english", "level": "mid"}

        result = service.filter(jobs, user)

        # Required top-level keys
        assert "kept_jobs" in result
        assert "removed_jobs" in result
        assert "flags" in result
        assert "stats" in result

        # Required stats keys
        assert "total" in result["stats"]
        assert "kept" in result["stats"]
        assert "removed" in result["stats"]
        assert "flagged" in result["stats"]

        # No extra keys (prevents scope creep)
        allowed_keys = {"kept_jobs", "removed_jobs", "flags", "stats"}
        extra_keys = set(result.keys()) - allowed_keys
        assert not extra_keys, f"Unexpected keys in filter result: {extra_keys}"


# =============================================================================
# Run tests
# =============================================================================

if __name__ == "__main__":
    pytest.main([__file__, "-v"])
