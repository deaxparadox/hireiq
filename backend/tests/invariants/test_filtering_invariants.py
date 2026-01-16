"""
Invariant tests for fact-based filtering.

These tests verify the CRITICAL INVARIANTS that must never be violated.
If any of these tests fail, the filtering contract is broken.

Invariants:
1. Jobs with unknown language are FLAGGED, never removed
2. Jobs with unknown level are FLAGGED, never removed
3. Jobs with unknown location/arrangement are FLAGGED, never removed
4. Only explicit fact mismatches cause removal
5. FilterResult is always complete (all jobs accounted for)
6. Pure functions produce same output for same input
"""

import pytest
from typing import Set

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(__file__))))

from services.filtering.models import (
    Job,
    UserProfile,
    FilterResult,
    FilterFlag,
    RemovalReason,
    FlaggedJob,
)
from services.filtering.fact_filter import remove_impossible_jobs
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
# Test Fixtures
# =============================================================================


def _filter(jobs: tuple[Job, ...], user: UserProfile) -> FilterResult:
    """Helper to call filter with default config."""
    return remove_impossible_jobs(
        jobs=jobs,
        user=user,
        language_aliases=LANGUAGE_ALIASES,
        level_order=LEVEL_ORDER,
        level_aliases=LEVEL_ALIASES,
        max_level_distance=MAX_LEVEL_DISTANCE,
        region_countries=REGION_COUNTRIES,
        onsite_keywords=ONSITE_ARRANGEMENTS,
        remote_keywords=REMOTE_ARRANGEMENTS,
        hybrid_keywords=HYBRID_ARRANGEMENTS,
    )


# =============================================================================
# INVARIANT 1: Unknown language → FLAG, never REMOVE
# =============================================================================


class TestLanguageUnknownInvariant:
    """Jobs with unknown language must be flagged, not removed."""

    def test_null_language_is_flagged_not_removed(self):
        """Job with language=None must be kept and flagged."""
        job = Job(id="1", title="Engineer", language=None)
        user = UserProfile(id="u1", language="english")

        result = _filter((job,), user)

        # Must be kept
        assert result.kept_count == 1
        assert result.removed_count == 0

        # Must be flagged
        assert "1" in result.flags
        assert FilterFlag.LANGUAGE_UNKNOWN in result.flags["1"]

    def test_empty_language_is_flagged_not_removed(self):
        """Job with language='' must be kept and flagged."""
        job = Job(id="1", title="Engineer", language="")
        user = UserProfile(id="u1", language="english")

        result = _filter((job,), user)

        # Must be kept
        assert result.kept_count == 1
        assert result.removed_count == 0

    def test_user_unknown_language_keeps_all_jobs(self):
        """If user has no language, jobs should not be filtered by language."""
        jobs = (
            Job(id="1", title="Engineer", language="dutch"),
            Job(id="2", title="Engineer", language="english"),
        )
        user = UserProfile(id="u1", language=None)

        result = _filter(jobs, user)

        # Both kept because we can't determine compatibility
        assert result.kept_count == 2
        assert result.removed_count == 0


# =============================================================================
# INVARIANT 2: Unknown level → FLAG, never REMOVE
# =============================================================================


class TestLevelUnknownInvariant:
    """Jobs with unknown level must be flagged, not removed."""

    def test_null_level_is_flagged_not_removed(self):
        """Job with level=None must be kept and flagged."""
        job = Job(id="1", title="Engineer", language="english", level=None)
        user = UserProfile(id="u1", language="english", level="mid")

        result = _filter((job,), user)

        # Must be kept
        assert result.kept_count == 1
        assert result.removed_count == 0

        # Must be flagged
        assert "1" in result.flags
        assert FilterFlag.LEVEL_UNKNOWN in result.flags["1"]

    def test_user_unknown_level_keeps_all_jobs(self):
        """If user has no level, jobs should not be filtered by level."""
        jobs = (
            Job(id="1", title="Engineer", language="english", level="intern"),
            Job(id="2", title="Engineer", language="english", level="vp"),
        )
        user = UserProfile(id="u1", language="english", level=None)

        result = _filter(jobs, user)

        # Both kept
        assert result.kept_count == 2
        assert result.removed_count == 0


# =============================================================================
# INVARIANT 3: Unknown location/arrangement → FLAG, never REMOVE
# =============================================================================


class TestLocationUnknownInvariant:
    """Jobs with unknown location data must be flagged, not removed."""

    def test_null_work_arrangement_is_kept_not_flagged(self):
        """Job with work_arrangement=None is location-agnostic, kept without flag.

        Distinction:
        - None (field not present) = job has no location constraint
        - Empty string or unparseable = unknown, should flag

        Jobs without work_arrangement are assumed to be flexible.
        """
        job = Job(
            id="1",
            title="Engineer",
            language="english",
            level="mid",
            work_arrangement=None,
        )
        user = UserProfile(
            id="u1", language="english", level="mid", location="amsterdam"
        )

        result = _filter((job,), user)

        # Must be kept (not filtered)
        assert result.kept_count == 1
        assert result.removed_count == 0

        # Should NOT be flagged - None means location-agnostic, not unknown
        assert "1" not in result.flags


# =============================================================================
# INVARIANT 4: Only explicit mismatches cause removal
# =============================================================================


class TestExplicitMismatchInvariant:
    """Only explicit fact mismatches should cause removal."""

    def test_explicit_language_mismatch_removes_job(self):
        """Job with explicit incompatible language must be removed."""
        job = Job(id="1", title="Engineer", language="dutch", level="mid")
        user = UserProfile(id="u1", language="english", level="mid")

        result = _filter((job,), user)

        assert result.removed_count == 1
        assert result.removed_jobs[0].reason == RemovalReason.LANGUAGE_MISMATCH

    def test_explicit_level_mismatch_removes_job(self):
        """Job with level too far from user must be removed."""
        job = Job(id="1", title="VP Engineering", language="english", level="vp")
        user = UserProfile(id="u1", language="english", level="junior")

        result = _filter((job,), user)

        # VP is 5 levels above junior (> MAX_LEVEL_DISTANCE of 2)
        assert result.removed_count == 1
        assert result.removed_jobs[0].reason == RemovalReason.LEVEL_MISMATCH

    def test_explicit_location_mismatch_removes_job(self):
        """Onsite job in wrong location must be removed."""
        job = Job(
            id="1",
            title="Engineer",
            language="english",
            level="mid",
            location="London",
            work_arrangement="onsite",
        )
        user = UserProfile(
            id="u1", language="english", level="mid", location="Amsterdam"
        )

        result = _filter((job,), user)

        assert result.removed_count == 1
        assert result.removed_jobs[0].reason == RemovalReason.LOCATION_MISMATCH


# =============================================================================
# INVARIANT 5: All jobs are accounted for
# =============================================================================


class TestCompletenessInvariant:
    """FilterResult must account for all input jobs."""

    def test_all_jobs_in_result(self):
        """Every input job must appear in kept OR removed."""
        jobs = (
            Job(id="1", title="Engineer", language="english", level="mid"),
            Job(id="2", title="Engineer", language="dutch", level="mid"),
            Job(id="3", title="Engineer", language=None, level="mid"),
            Job(id="4", title="VP", language="english", level="vp"),
        )
        user = UserProfile(id="u1", language="english", level="mid")

        result = _filter(jobs, user)

        # Total must equal input
        assert result.kept_count + result.removed_count == len(jobs)

        # Collect all IDs
        kept_ids = set()
        for item in result.kept_jobs:
            if isinstance(item, FlaggedJob):
                kept_ids.add(item.job.id)
            else:
                kept_ids.add(item.id)

        removed_ids = {r.job.id for r in result.removed_jobs}

        all_result_ids = kept_ids | removed_ids
        input_ids = {j.id for j in jobs}

        assert all_result_ids == input_ids


# =============================================================================
# INVARIANT 6: Pure function determinism
# =============================================================================


class TestPureFunctionInvariant:
    """Same inputs must always produce same outputs."""

    def test_deterministic_output(self):
        """Calling filter twice with same input produces same result."""
        jobs = (
            Job(id="1", title="Engineer", language="english", level="mid"),
            Job(id="2", title="Engineer", language="dutch", level="mid"),
        )
        user = UserProfile(id="u1", language="english", level="mid")

        result1 = _filter(jobs, user)
        result2 = _filter(jobs, user)

        assert result1.kept_count == result2.kept_count
        assert result1.removed_count == result2.removed_count
        assert result1.flags == result2.flags

    def test_no_mutation_of_input(self):
        """Filter must not mutate input data."""
        job = Job(id="1", title="Engineer", language="english", level="mid")
        jobs = (job,)
        user = UserProfile(id="u1", language="english", level="mid")

        # Store original values
        original_id = job.id
        original_title = job.title

        _filter(jobs, user)

        # Verify no mutation (frozen dataclass should prevent this anyway)
        assert job.id == original_id
        assert job.title == original_title


# =============================================================================
# INVARIANT 7: Only facts can filter
# =============================================================================


class TestOnlyFactsFilterInvariant:
    """Preferences should never cause filtering."""

    def test_salary_does_not_filter(self):
        """Jobs are never removed based on salary."""
        job = Job(
            id="1",
            title="Engineer",
            language="english",
            level="mid",
            salary_min=1000,  # Very low salary
            salary_max=2000,
        )
        user = UserProfile(id="u1", language="english", level="mid")

        result = _filter((job,), user)

        # Salary is not a fact - job must be kept
        assert result.kept_count == 1
        assert result.removed_count == 0


# =============================================================================
# INVARIANT 8: Negative Capability - NO hidden intelligence
# =============================================================================


class TestNegativeCapabilityInvariant:
    """
    Tests that ensure ABSENCE of behavior.

    These are NOT normal unit tests. They verify the system does NOT do
    things it shouldn't - no ranking, no sorting, no skills dependency.

    If filtering code "helpfully" adds intelligence, these tests catch it.
    """

    def test_filtering_never_changes_job_order(self):
        """Kept jobs must appear in same order as input."""
        jobs = (
            Job(id="A", title="First", language="english", level="mid"),
            Job(id="B", title="Second", language="english", level="mid"),
            Job(id="C", title="Third", language="dutch", level="mid"),  # Removed
            Job(id="D", title="Fourth", language="english", level="mid"),
            Job(id="E", title="Fifth", language="english", level="mid"),
        )
        user = UserProfile(id="u1", language="english", level="mid")

        result = _filter(jobs, user)

        # Extract kept job IDs in order
        kept_ids = []
        for item in result.kept_jobs:
            if isinstance(item, FlaggedJob):
                kept_ids.append(item.job.id)
            else:
                kept_ids.append(item.id)

        # Order must be preserved: A, B, D, E (C was removed)
        assert kept_ids == ["A", "B", "D", "E"], \
            f"Order was changed! Expected ['A', 'B', 'D', 'E'], got {kept_ids}"

    def test_filtering_never_ranks_or_sorts(self):
        """Output order must match input order exactly (subset)."""
        # Deliberately out of alphabetical/any obvious order
        jobs = (
            Job(id="Z", title="Zebra", language="english", level="mid"),
            Job(id="A", title="Apple", language="english", level="mid"),
            Job(id="M", title="Mango", language="english", level="mid"),
        )
        user = UserProfile(id="u1", language="english", level="mid")

        result = _filter(jobs, user)

        kept_ids = []
        for item in result.kept_jobs:
            if isinstance(item, FlaggedJob):
                kept_ids.append(item.job.id)
            else:
                kept_ids.append(item.id)

        # Must be Z, A, M - NOT sorted to A, M, Z
        assert kept_ids == ["Z", "A", "M"], \
            f"Jobs were sorted! Expected ['Z', 'A', 'M'], got {kept_ids}"

    def test_filtering_never_adds_jobs(self):
        """Output can only be a subset of input, never larger."""
        jobs = (
            Job(id="1", title="Engineer", language="english", level="mid"),
            Job(id="2", title="Engineer", language="english", level="mid"),
        )
        user = UserProfile(id="u1", language="english", level="mid")

        result = _filter(jobs, user)

        # kept + removed must equal input, never more
        assert result.kept_count + result.removed_count == len(jobs)
        assert result.kept_count <= len(jobs)

        # Verify no phantom jobs
        kept_ids = set()
        for item in result.kept_jobs:
            if isinstance(item, FlaggedJob):
                kept_ids.add(item.job.id)
            else:
                kept_ids.add(item.id)

        input_ids = {j.id for j in jobs}
        assert kept_ids.issubset(input_ids), \
            f"Filtering added jobs! kept_ids={kept_ids}, input_ids={input_ids}"

    def test_filtering_does_not_depend_on_skills(self):
        """Skills must have ZERO effect on filtering outcome."""
        jobs = (
            Job(id="1", title="Engineer", language="english", level="mid"),
            Job(id="2", title="Engineer", language="dutch", level="mid"),
            Job(id="3", title="Engineer", language="english", level="vp"),
        )

        # UserProfile doesn't even have skills field - by design
        # This test ensures we never accidentally add skills-based filtering
        user = UserProfile(id="u1", language="english", level="mid")

        result = _filter(jobs, user)

        # The filtering decision must be based ONLY on language, level, location
        # Not on skills, experience, education, or any other field
        assert result.kept_count == 1  # Only job 1 passes
        assert result.removed_count == 2  # Jobs 2 (language) and 3 (level)

    def test_filtering_is_idempotent(self):
        """Filtering twice produces same result as filtering once."""
        jobs = (
            Job(id="1", title="Engineer", language="english", level="mid"),
            Job(id="2", title="Engineer", language="dutch", level="mid"),
        )
        user = UserProfile(id="u1", language="english", level="mid")

        result1 = _filter(jobs, user)

        # Convert kept jobs back to tuple for second filter
        kept_as_jobs = tuple(
            item.job if isinstance(item, FlaggedJob) else item
            for item in result1.kept_jobs
        )

        result2 = _filter(kept_as_jobs, user)

        # Second pass should change nothing
        assert result2.kept_count == result1.kept_count
        assert result2.removed_count == 0, \
            "Filtering twice removed additional jobs - not idempotent!"


# =============================================================================
# INVARIANT 9: Import Boundary - NO knowledge of tiers/classification
# =============================================================================


class TestImportBoundaryInvariant:
    """
    Tests that filtering code has no knowledge of tiers or classification.

    This prevents the dual-tiering problem where filtering accidentally
    reimplements or depends on classification logic.
    """

    def test_fact_filtering_has_no_knowledge_of_tiers(self):
        """Filtering source code must not contain tier-related terms."""
        import inspect
        import services.filtering.fact_filter as ff

        source = inspect.getsource(ff)

        # These terms indicate tier/classification logic has leaked in
        forbidden_terms = [
            "Tier",
            "TIER",
            "tier_",
            "TierA",
            "TierB",
            "TierC",
            "ROLE_MATCH",
            "SKILLS_MATCH",
            "classification",
            "classify",
        ]

        violations = []
        for term in forbidden_terms:
            if term in source:
                violations.append(term)

        assert not violations, \
            f"Filtering code contains tier/classification terms: {violations}"

    def test_fact_filter_service_has_no_knowledge_of_tiers(self):
        """Service layer must also not contain tier-related terms."""
        import inspect
        import services.filtering.fact_filter_service as ffs

        source = inspect.getsource(ffs)

        forbidden_terms = [
            "Tier",
            "TIER",
            "tier_",
            "classification",
            "classify",
            "score",
            "rank",
            "priority",
        ]

        violations = []
        for term in forbidden_terms:
            if term in source:
                violations.append(term)

        assert not violations, \
            f"Service code contains forbidden terms: {violations}"

    def test_models_have_no_scoring_fields(self):
        """Data models must not have scoring/ranking fields."""
        from services.filtering.models import Job, UserProfile, FilterResult

        # Check Job fields
        job_fields = {f.name for f in Job.__dataclass_fields__.values()}
        forbidden_job_fields = {"score", "rank", "priority", "weight", "fit", "confidence"}
        job_violations = job_fields & forbidden_job_fields
        assert not job_violations, f"Job has scoring fields: {job_violations}"

        # Check UserProfile fields
        user_fields = {f.name for f in UserProfile.__dataclass_fields__.values()}
        forbidden_user_fields = {"skills", "experience_years", "education"}
        # Note: skills is forbidden because filtering should NOT use skills
        user_violations = user_fields & forbidden_user_fields
        assert not user_violations, f"UserProfile has forbidden fields: {user_violations}"

        # Check FilterResult doesn't have scoring
        result_fields = {f.name for f in FilterResult.__dataclass_fields__.values()}
        forbidden_result_fields = {"scores", "rankings", "sorted_jobs"}
        result_violations = result_fields & forbidden_result_fields
        assert not result_violations, f"FilterResult has scoring fields: {result_violations}"


# =============================================================================
# Run tests
# =============================================================================

if __name__ == "__main__":
    pytest.main([__file__, "-v"])
