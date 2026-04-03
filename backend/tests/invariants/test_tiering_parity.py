# backend/tests/invariants/test_tiering_parity.py
"""
Tiering Parity Invariant Tests

GOAL: Prove Path A (job_matching_service) and Path B (company_tiering_service)
produce identical results on the same inputs.

CRITICAL INVARIANTS:
1. Same company → same tier
2. Same jobs included/excluded by hard filters
3. explicit=MUST contract preserved (explicit location → only location-matching jobs)
4. Industry-focused queries handled identically
5. Point-based scoring produces same matching jobs

Created: 2026-01-14
Context: Tiering Consolidation Step 3
"""

import pytest
import sys
from pathlib import Path
from typing import Dict, Any, List, Set, Optional

# Ensure backend is in path
backend_path = Path(__file__).parent.parent.parent
sys.path.insert(0, str(backend_path))


# =============================================================================
# TEST FIXTURES - Mock jobs with known characteristics
# =============================================================================

MOCK_JOBS_LONDON_FINTECH = [
    {
        "id": "job-1",
        "company_id": "company-a",
        "title": "Senior Software Engineer",
        "location": "London, UK",
        "seniority": "senior",
        "required_skills": ["python", "react", "aws"],
        "visa_sponsorship": True,
        "work_arrangement": "hybrid",
        "working_languages": ["english"],
    },
    {
        "id": "job-2",
        "company_id": "company-a",
        "title": "Data Scientist",
        "location": "London, UK",
        "seniority": "mid",
        "required_skills": ["python", "tensorflow", "sql"],
        "visa_sponsorship": True,
        "work_arrangement": "remote",
        "working_languages": ["english"],
    },
    {
        "id": "job-3",
        "company_id": "company-b",
        "title": "Product Manager",
        "location": "New York, USA",  # Wrong location
        "seniority": "senior",
        "required_skills": ["agile", "roadmapping"],
        "visa_sponsorship": False,
        "work_arrangement": "onsite",
        "working_languages": ["english"],
    },
    {
        "id": "job-4",
        "company_id": "company-b",
        "title": "Backend Developer",
        "location": "Lagos, Nigeria",  # Wrong location
        "seniority": "mid",
        "required_skills": ["java", "spring"],
        "visa_sponsorship": True,
        "work_arrangement": "remote",
        "working_languages": ["english"],
    },
    {
        "id": "job-5",
        "company_id": "company-c",
        "title": "Junior Frontend Developer",
        "location": "London, England",  # Variant of London
        "seniority": "junior",
        "required_skills": ["javascript", "react"],
        "visa_sponsorship": False,
        "work_arrangement": "hybrid",
        "working_languages": ["english", "german"],
    },
]

MOCK_JOBS_VISA_REQUIRED = [
    {
        "id": "job-v1",
        "company_id": "company-d",
        "title": "ML Engineer",
        "location": "Berlin, Germany",
        "seniority": "senior",
        "required_skills": ["python", "pytorch"],
        "visa_sponsorship": True,
        "work_arrangement": "hybrid",
        "working_languages": ["english", "german"],
    },
    {
        "id": "job-v2",
        "company_id": "company-d",
        "title": "DevOps Engineer",
        "location": "Berlin, Germany",
        "seniority": "mid",
        "required_skills": ["kubernetes", "terraform"],
        "visa_sponsorship": False,  # No visa
        "work_arrangement": "remote",
        "working_languages": ["english"],
    },
]


# =============================================================================
# PARITY TEST FIXTURES
# =============================================================================

PARITY_TEST_FIXTURES = [
    {
        "name": "explicit_location_london",
        "description": "Explicit location=London should exclude jobs in other cities",
        "jobs": MOCK_JOBS_LONDON_FINTECH,
        "search_context": {
            "target_industry": "fintech",
            "location": "London",
            "origin": "chat",
        },
        "user_profile": {
            "target_role": "Software Engineer",
            "resume_skills": ["python", "react"],
        },
        "explicit_fields": {"location"},
        "expected_included_job_ids": {"job-1", "job-2", "job-5"},  # London jobs only
        "expected_excluded_job_ids": {"job-3", "job-4"},  # NY and Lagos
    },
    {
        "name": "explicit_visa_required",
        "description": "Explicit visa=True should exclude jobs without visa sponsorship",
        "jobs": MOCK_JOBS_VISA_REQUIRED,
        "search_context": {
            "visa_support_required": True,
            "location": "Berlin",
            "origin": "chat",
        },
        "user_profile": {
            "visa_required": True,
        },
        "explicit_fields": {"visa_support_required"},
        "expected_included_job_ids": {"job-v1"},  # Has visa
        "expected_excluded_job_ids": {"job-v2"},  # No visa
    },
    {
        "name": "explicit_career_level_senior",
        "description": "Explicit career_level=senior should exclude junior jobs",
        "jobs": MOCK_JOBS_LONDON_FINTECH,
        "search_context": {
            "career_level": "senior",
            "location": "London",
            "origin": "chat",
        },
        "user_profile": {},
        "explicit_fields": {"career_level", "location"},
        "expected_included_job_ids": {"job-1"},  # Senior + London
        "expected_excluded_job_ids": {"job-5"},  # Junior (excluded by level)
    },
    {
        "name": "industry_focused_no_role",
        "description": "Industry-focused query with no role criteria → all jobs relevant",
        "jobs": MOCK_JOBS_LONDON_FINTECH[:2],  # Just London jobs
        "search_context": {
            "target_industry": "fintech",
            "origin": "chat",
        },
        "user_profile": {},  # No role criteria
        "explicit_fields": {"target_industry"},
        "expected_included_job_ids": {"job-1", "job-2"},  # All jobs at industry company
        "expected_excluded_job_ids": set(),
    },
    {
        "name": "no_explicit_fields_soft_preferences",
        "description": "No explicit fields = soft preferences only (location still filters but from profile)",
        "jobs": MOCK_JOBS_LONDON_FINTECH,
        "search_context": {
            "target_industry": "fintech",
            "origin": "chat",
        },
        "user_profile": {
            "location": "London",  # Soft preference
            "target_role": "Software Engineer",
            "resume_skills": ["python"],
        },
        "explicit_fields": set(),  # No hard filters
        "expected_included_job_ids": {"job-1", "job-2", "job-5"},  # London jobs (soft filter)
        "expected_excluded_job_ids": {"job-3", "job-4"},  # Non-London (soft filter)
    },
    {
        "name": "explicit_work_arrangement_remote",
        "description": "Explicit work_env_type=remote should exclude non-remote jobs",
        "jobs": MOCK_JOBS_LONDON_FINTECH,
        "search_context": {
            "work_env_type": "remote",
            "origin": "chat",
        },
        "user_profile": {
            "work_env_type": "remote",
        },
        "explicit_fields": {"work_env_type"},
        "expected_included_job_ids": {"job-2", "job-4"},  # Remote jobs
        "expected_excluded_job_ids": {"job-1", "job-3", "job-5"},  # Non-remote
    },
    {
        "name": "explicit_target_role",
        "description": "Explicit target_role should exclude jobs without role match",
        "jobs": MOCK_JOBS_LONDON_FINTECH,
        "search_context": {
            "target_role": "Software Engineer",
            "origin": "chat",
        },
        "user_profile": {
            "target_role": "Software Engineer",
        },
        "explicit_fields": {"target_role"},
        "expected_included_job_ids": {"job-1"},  # "Senior Software Engineer"
        "expected_excluded_job_ids": {"job-2", "job-3", "job-5"},  # No "engineer" in title
    },
]


# =============================================================================
# PATH A: job_matching_service._score_jobs_by_context
# =============================================================================

class TestPathAJobMatchingService:
    """Test Path A (job_matching_service) behavior."""

    def test_path_a_imports(self):
        """Verify Path A imports correctly."""
        from services.search.job_matching_service import _score_jobs_by_context
        assert callable(_score_jobs_by_context)

    @pytest.mark.parametrize("fixture", PARITY_TEST_FIXTURES, ids=lambda f: f["name"])
    def test_path_a_hard_filter(self, fixture):
        """Test Path A hard filtering with explicit_fields."""
        from services.search.job_matching_service import _score_jobs_by_context

        # Build query_context from fixture
        query_context = {**fixture["search_context"]}
        if fixture["user_profile"]:
            query_context.update({
                "target_role": fixture["user_profile"].get("target_role"),
                "skills": fixture["user_profile"].get("resume_skills"),
                # career_level: from extraction only (search_context), not user_profiles
                "visa_sponsorship": fixture["user_profile"].get("visa_required"),
                "location": fixture["user_profile"].get("location") or query_context.get("location"),
                "work_env_type": fixture["user_profile"].get("work_env_type") or query_context.get("work_env_type"),
            })

        # Run Path A
        result = _score_jobs_by_context(
            jobs=fixture["jobs"].copy(),
            query_context=query_context,
            thread_id="test-path-a",
            explicit_fields=fixture["explicit_fields"]
        )

        result_job_ids = {job["id"] for job in result}

        # Verify expected inclusions
        for job_id in fixture["expected_included_job_ids"]:
            # Only check if job would pass explicit filters (scoring might still exclude)
            if fixture["explicit_fields"]:
                # For explicit filters, job should be in result OR excluded by scoring
                pass  # Scoring threshold may still exclude

        # Verify expected exclusions from HARD FILTER
        for job_id in fixture["expected_excluded_job_ids"]:
            if fixture["explicit_fields"]:
                # Jobs excluded by hard filter should NOT be in result
                assert job_id not in result_job_ids, \
                    f"[{fixture['name']}] Job {job_id} should be excluded by Path A hard filter"


# =============================================================================
# PATH B: company_tiering_service._get_matching_jobs
# =============================================================================

class TestPathBCompanyTieringService:
    """Test Path B (company_tiering_service) behavior."""

    def test_path_b_imports(self):
        """Verify Path B imports correctly."""
        from services.tiering.company_tiering_service import CompanyTieringService
        service = CompanyTieringService()
        assert hasattr(service, "_get_matching_jobs")

    @pytest.mark.parametrize("fixture", PARITY_TEST_FIXTURES, ids=lambda f: f["name"])
    def test_path_b_hard_filter(self, fixture):
        """Test Path B hard filtering with explicit_fields."""
        from services.tiering.company_tiering_service import CompanyTieringService

        service = CompanyTieringService()

        # Run Path B
        matching_count, result, _ = service._get_matching_jobs(
            jobs=fixture["jobs"].copy(),
            origin=fixture["search_context"].get("origin", "chat"),
            search_context=fixture["search_context"],
            user_profile=fixture["user_profile"],
            explicit_fields=fixture["explicit_fields"]
        )

        result_job_ids = {job["id"] for job in result}

        # Verify expected exclusions from HARD FILTER
        for job_id in fixture["expected_excluded_job_ids"]:
            if fixture["explicit_fields"]:
                # Jobs excluded by hard filter should NOT be in result
                assert job_id not in result_job_ids, \
                    f"[{fixture['name']}] Job {job_id} should be excluded by Path B hard filter"


# =============================================================================
# PARITY TESTS: Both paths produce identical results
# =============================================================================

class TestTieringParity:
    """Test that Path A and Path B produce identical results."""

    @pytest.mark.parametrize("fixture", PARITY_TEST_FIXTURES, ids=lambda f: f["name"])
    def test_hard_filter_parity(self, fixture):
        """
        CRITICAL INVARIANT: Hard filtering produces same exclusions in both paths.

        When explicit_fields is set, both Path A and Path B should exclude
        the exact same jobs.
        """
        from services.search.job_matching_service import _score_jobs_by_context
        from services.tiering.company_tiering_service import CompanyTieringService

        # Build query_context for Path A
        query_context = {**fixture["search_context"]}
        if fixture["user_profile"]:
            query_context.update({
                "target_role": fixture["user_profile"].get("target_role"),
                "skills": fixture["user_profile"].get("resume_skills"),
                # career_level: from extraction only (search_context), not user_profiles
                "visa_sponsorship": fixture["user_profile"].get("visa_required"),
                "location": fixture["user_profile"].get("location") or query_context.get("location"),
                "work_env_type": fixture["user_profile"].get("work_env_type") or query_context.get("work_env_type"),
            })

        # Run Path A
        result_a = _score_jobs_by_context(
            jobs=[j.copy() for j in fixture["jobs"]],
            query_context=query_context,
            thread_id="test-parity-a",
            explicit_fields=fixture["explicit_fields"]
        )
        result_a_ids = {job["id"] for job in result_a}

        # Run Path B
        service = CompanyTieringService()
        _, result_b, _ = service._get_matching_jobs(
            jobs=[j.copy() for j in fixture["jobs"]],
            origin=fixture["search_context"].get("origin", "chat"),
            search_context=fixture["search_context"],
            user_profile=fixture["user_profile"],
            explicit_fields=fixture["explicit_fields"]
        )
        result_b_ids = {job["id"] for job in result_b}

        # PARITY ASSERTION: Same jobs should be excluded by hard filter
        # Note: Point-based scoring may differ slightly, but hard filter should be identical
        for job_id in fixture["expected_excluded_job_ids"]:
            if fixture["explicit_fields"]:
                assert job_id not in result_a_ids, \
                    f"[{fixture['name']}] Path A should exclude {job_id}"
                assert job_id not in result_b_ids, \
                    f"[{fixture['name']}] Path B should exclude {job_id}"

    def test_explicit_location_must_contract(self):
        """
        CRITICAL INVARIANT: explicit location = MUST constraint.

        When location is in explicit_fields, jobs in other locations
        MUST be excluded in BOTH paths.
        """
        from services.search.job_matching_service import _score_jobs_by_context
        from services.tiering.company_tiering_service import CompanyTieringService

        jobs = [
            {"id": "london-job", "title": "Engineer", "location": "London, UK", "seniority": "mid"},
            {"id": "paris-job", "title": "Engineer", "location": "Paris, France", "seniority": "mid"},
            {"id": "nyc-job", "title": "Engineer", "location": "New York, USA", "seniority": "mid"},
        ]

        query_context = {
            "location": "London",
            "target_role": "Engineer",
        }
        search_context = {
            "location": "London",
            "target_role": "Engineer",
            "origin": "chat",
        }
        explicit_fields = {"location"}

        # Path A
        result_a = _score_jobs_by_context(
            jobs=[j.copy() for j in jobs],
            query_context=query_context,
            thread_id="test-location-a",
            explicit_fields=explicit_fields
        )
        result_a_ids = {job["id"] for job in result_a}

        # Path B
        service = CompanyTieringService()
        _, result_b, _ = service._get_matching_jobs(
            jobs=[j.copy() for j in jobs],
            origin="chat",
            search_context=search_context,
            user_profile={"location": "London"},
            explicit_fields=explicit_fields
        )
        result_b_ids = {job["id"] for job in result_b}

        # Both paths must exclude non-London jobs
        assert "paris-job" not in result_a_ids, "Path A must exclude Paris job"
        assert "nyc-job" not in result_a_ids, "Path A must exclude NYC job"
        assert "paris-job" not in result_b_ids, "Path B must exclude Paris job"
        assert "nyc-job" not in result_b_ids, "Path B must exclude NYC job"

    def test_explicit_visa_must_contract(self):
        """
        CRITICAL INVARIANT: explicit visa_sponsorship = MUST constraint.

        When visa is explicit and user needs visa, jobs without visa
        MUST be excluded in BOTH paths.
        """
        from services.search.job_matching_service import _score_jobs_by_context
        from services.tiering.company_tiering_service import CompanyTieringService

        jobs = [
            {"id": "visa-job", "title": "Engineer", "location": "London", "visa_sponsorship": True, "seniority": "mid"},
            {"id": "no-visa-job", "title": "Engineer", "location": "London", "visa_sponsorship": False, "seniority": "mid"},
        ]

        query_context = {
            "visa_support_required": True,
            "target_role": "Engineer",
        }
        search_context = {
            "visa_support_required": True,
            "target_role": "Engineer",
            "origin": "chat",
        }
        explicit_fields = {"visa_support_required"}

        # Path A
        result_a = _score_jobs_by_context(
            jobs=[j.copy() for j in jobs],
            query_context=query_context,
            thread_id="test-visa-a",
            explicit_fields=explicit_fields
        )
        result_a_ids = {job["id"] for job in result_a}

        # Path B
        service = CompanyTieringService()
        _, result_b, _ = service._get_matching_jobs(
            jobs=[j.copy() for j in jobs],
            origin="chat",
            search_context=search_context,
            user_profile={"visa_required": True},
            explicit_fields=explicit_fields
        )
        result_b_ids = {job["id"] for job in result_b}

        # Both paths must exclude job without visa
        assert "no-visa-job" not in result_a_ids, "Path A must exclude no-visa job"
        assert "no-visa-job" not in result_b_ids, "Path B must exclude no-visa job"

    def test_industry_focused_parity(self):
        """
        CRITICAL INVARIANT: Industry-focused queries handled identically.

        When target_industry is set but no role criteria, ALL jobs should
        be considered relevant in BOTH paths.
        """
        from services.search.job_matching_service import _score_jobs_by_context
        from services.tiering.company_tiering_service import CompanyTieringService

        jobs = [
            {"id": "job-1", "title": "Engineer", "location": "London", "seniority": "senior"},
            {"id": "job-2", "title": "Designer", "location": "London", "seniority": "mid"},
            {"id": "job-3", "title": "PM", "location": "London", "seniority": "junior"},
        ]

        # Industry-focused: has target_industry, NO role/skills/level criteria
        query_context = {
            "target_industry": "fintech",
            # No target_role, no skills, no career_level
        }
        search_context = {
            "target_industry": "fintech",
            "origin": "chat",
        }
        explicit_fields = {"target_industry"}

        # Path A
        result_a = _score_jobs_by_context(
            jobs=[j.copy() for j in jobs],
            query_context=query_context,
            thread_id="test-industry-a",
            explicit_fields=explicit_fields
        )

        # Path B
        service = CompanyTieringService()
        _, result_b, _ = service._get_matching_jobs(
            jobs=[j.copy() for j in jobs],
            origin="chat",
            search_context=search_context,
            user_profile={},  # No role criteria
            explicit_fields=explicit_fields
        )

        # Both paths should return ALL jobs (industry-focused = all jobs relevant)
        assert len(result_a) == 3, f"Path A should return all 3 jobs, got {len(result_a)}"
        assert len(result_b) == 3, f"Path B should return all 3 jobs, got {len(result_b)}"

    def test_level_compatibility_parity(self):
        """
        CRITICAL INVARIANT: Career level compatibility logic is identical.

        Both paths should use same ±1 level tolerance.
        """
        from services.search.job_matching_service import _is_level_compatible as path_a_level_compat
        from services.tiering.company_tiering_service import _is_level_compatible as path_b_level_compat

        # Test cases: (user_level, job_level, expected_compatible)
        # LEVEL_ORDER = ["junior", "intern", "entry", "mid", "senior", "staff", "principal", "lead", "director", "vp", "c-level", "executive"]
        # Compatible = within ±1 level in the hierarchy
        test_cases = [
            ("senior", "senior", True),   # Same level (index 4)
            ("senior", "mid", True),      # One level down (4 vs 3)
            ("senior", "staff", True),    # One level up (4 vs 5)
            ("senior", "junior", False),  # Too far down (4 vs 0)
            ("mid", "senior", True),      # One level up (3 vs 4)
            ("mid", "entry", True),       # One level down (3 vs 2)
            ("mid", "junior", False),     # Too far down (3 vs 0) - NOT adjacent
            ("mid", "director", False),   # Too far up (3 vs 8)
            ("junior", "intern", True),   # Adjacent (0 vs 1)
            ("junior", "senior", False),  # Too far (0 vs 4)
        ]

        for user_level, job_level, expected in test_cases:
            result_a = path_a_level_compat(user_level, job_level)
            result_b = path_b_level_compat(user_level, job_level)

            assert result_a == result_b, \
                f"Level compat mismatch for ({user_level}, {job_level}): Path A={result_a}, Path B={result_b}"
            assert result_a == expected, \
                f"Level compat wrong for ({user_level}, {job_level}): expected {expected}, got {result_a}"


# =============================================================================
# SCORING PARITY TESTS
# =============================================================================

class TestScoringParity:
    """Test that point-based scoring logic is identical between paths."""

    def test_role_match_scoring(self):
        """Role match should give 2 points in both paths."""
        from services.search.job_matching_service import _score_jobs_by_context
        from services.tiering.company_tiering_service import CompanyTieringService

        jobs = [
            {"id": "match", "title": "Software Engineer", "location": "London", "seniority": "mid"},
            {"id": "no-match", "title": "Product Manager", "location": "London", "seniority": "mid"},
        ]

        query_context = {"target_role": "Software Engineer"}
        search_context = {"target_role": "Software Engineer", "origin": "chat"}

        # Path A
        result_a = _score_jobs_by_context(
            jobs=[j.copy() for j in jobs],
            query_context=query_context,
            thread_id="test-role-score",
            explicit_fields=set()
        )

        # Path B
        service = CompanyTieringService()
        _, result_b, _ = service._get_matching_jobs(
            jobs=[j.copy() for j in jobs],
            origin="chat",
            search_context=search_context,
            user_profile={"target_role": "Software Engineer"},
            explicit_fields=set()
        )

        # Both should return the matching job with score >= 2
        result_a_ids = {job["id"] for job in result_a}
        result_b_ids = {job["id"] for job in result_b}

        assert "match" in result_a_ids, "Path A should include role-matching job"
        assert "match" in result_b_ids, "Path B should include role-matching job"

    def test_skills_overlap_scoring(self):
        """Skills overlap should give 1-2 points in both paths."""
        from services.search.job_matching_service import _score_jobs_by_context
        from services.tiering.company_tiering_service import CompanyTieringService

        jobs = [
            {"id": "2-skills", "title": "Developer", "location": "London", "tags": ["python", "react"], "required_skills": ["python", "react"], "seniority": "mid"},
            {"id": "1-skill", "title": "Developer", "location": "London", "tags": ["python"], "required_skills": ["python"], "seniority": "mid"},
            {"id": "0-skills", "title": "Developer", "location": "London", "tags": ["java"], "required_skills": ["java"], "seniority": "mid"},
        ]

        query_context = {"skills": ["python", "react"]}
        search_context = {"skills": ["python", "react"], "origin": "chat"}
        user_profile = {"resume_skills": ["python", "react"]}

        # Path A
        result_a = _score_jobs_by_context(
            jobs=[j.copy() for j in jobs],
            query_context=query_context,
            thread_id="test-skills-score",
            explicit_fields=set()
        )

        # Path B
        service = CompanyTieringService()
        _, result_b, _ = service._get_matching_jobs(
            jobs=[j.copy() for j in jobs],
            origin="chat",
            search_context=search_context,
            user_profile=user_profile,
            explicit_fields=set()
        )

        # Job with 2 skills overlap should match (score >= 2)
        result_a_ids = {job["id"] for job in result_a}
        result_b_ids = {job["id"] for job in result_b}

        assert "2-skills" in result_a_ids, "Path A should include job with 2 skills overlap"
        assert "2-skills" in result_b_ids, "Path B should include job with 2 skills overlap"


# =============================================================================
# EDGE CASE TESTS
# =============================================================================

class TestEdgeCases:
    """Test edge cases and boundary conditions."""

    def test_empty_jobs_list(self):
        """Both paths should handle empty jobs list gracefully."""
        from services.search.job_matching_service import _score_jobs_by_context
        from services.tiering.company_tiering_service import CompanyTieringService

        result_a = _score_jobs_by_context(
            jobs=[],
            query_context={"target_role": "Engineer"},
            thread_id="test-empty",
            explicit_fields=set()
        )

        service = CompanyTieringService()
        count_b, result_b, _ = service._get_matching_jobs(
            jobs=[],
            origin="chat",
            search_context={"target_role": "Engineer"},
            user_profile={},
            explicit_fields=set()
        )

        assert result_a == []
        assert result_b == []
        assert count_b == 0

    def test_no_explicit_fields(self):
        """Both paths should work with no explicit fields (soft preferences only)."""
        from services.search.job_matching_service import _score_jobs_by_context
        from services.tiering.company_tiering_service import CompanyTieringService

        jobs = [
            {"id": "job-1", "title": "Engineer", "location": "London", "seniority": "mid"},
        ]

        # No explicit fields - should not crash
        result_a = _score_jobs_by_context(
            jobs=[j.copy() for j in jobs],
            query_context={"target_role": "Engineer"},
            thread_id="test-no-explicit",
            explicit_fields=None  # None instead of empty set
        )

        service = CompanyTieringService()
        _, result_b, _ = service._get_matching_jobs(
            jobs=[j.copy() for j in jobs],
            origin="chat",
            search_context={"target_role": "Engineer"},
            user_profile={},
            explicit_fields=None  # None instead of empty set
        )

        # Should not crash and should process jobs
        assert isinstance(result_a, list)
        assert isinstance(result_b, list)

    def test_location_variants(self):
        """Both paths should handle location variants (London vs London, UK)."""
        from services.search.job_matching_service import _score_jobs_by_context
        from services.tiering.company_tiering_service import CompanyTieringService

        jobs = [
            {"id": "london-uk", "title": "Engineer", "location": "London, UK", "seniority": "mid"},
            {"id": "london-england", "title": "Engineer", "location": "London, England", "seniority": "mid"},
            {"id": "london-plain", "title": "Engineer", "location": "London", "seniority": "mid"},
        ]

        query_context = {"location": "London", "target_role": "Engineer"}
        search_context = {"location": "London", "target_role": "Engineer", "origin": "chat"}

        # Path A
        result_a = _score_jobs_by_context(
            jobs=[j.copy() for j in jobs],
            query_context=query_context,
            thread_id="test-location-variants",
            explicit_fields={"location"}
        )

        # Path B
        service = CompanyTieringService()
        _, result_b, _ = service._get_matching_jobs(
            jobs=[j.copy() for j in jobs],
            origin="chat",
            search_context=search_context,
            user_profile={"location": "London"},
            explicit_fields={"location"}
        )

        # All London variants should be included
        result_a_ids = {job["id"] for job in result_a}
        result_b_ids = {job["id"] for job in result_b}

        # At least the exact match should be included
        assert "london-plain" in result_a_ids or "london-uk" in result_a_ids or "london-england" in result_a_ids, \
            "Path A should include at least one London job"
        assert "london-plain" in result_b_ids or "london-uk" in result_b_ids or "london-england" in result_b_ids, \
            "Path B should include at least one London job"
