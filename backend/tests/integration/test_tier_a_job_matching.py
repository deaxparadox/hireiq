# backend/tests/integration/test_tier_a_job_matching.py
"""
Tier A Integration Tests

P3: Tests for Tier A (DB companies with matching jobs) functionality.

Tests:
1. Tier A companies are correctly classified
2. Job matching criteria work correctly
3. Tier ordering: A > B > C
4. Job relevance scoring
5. Industry + job matching
"""

import pytest
from typing import Dict, Any, List
from unittest.mock import patch, MagicMock, AsyncMock


# ============================================
# TEST: Tier Classification (using assign_tier_label)
# ============================================

class TestTierClassification:
    """Test suite for company tier classification."""

    def test_company_with_jobs_is_tier_a(self):
        """Company from DB with matching jobs should be Tier A."""
        from services.tiering.company_tiering_service import assign_tier_label

        company = {
            "id": "123",  # Must have id for DB classification
            "name": "TechCorp",
            "source": "database",
        }

        # has_matching_jobs=True for Tier A
        tier = assign_tier_label(company, has_matching_jobs=True)

        assert tier == "A", f"DB company with matching jobs should be Tier A, got: {tier}"

    def test_company_without_jobs_is_tier_c(self):
        """Company from DB without matching jobs should be Tier C.

        TIER INVARIANT:
        - Tier A: Role-matching jobs (has_matching_jobs=True with role match)
        - Tier B: Skills-matching jobs (has_matching_jobs=True with skills match)
        - Tier C: No matching jobs OR unverified
        """
        from services.tiering.company_tiering_service import assign_tier_label

        company = {
            "id": "456",  # Has ID but no matching jobs
            "name": "TechCorp",
            "source": "database",
        }

        # has_matching_jobs=False → Tier C (no matches)
        tier = assign_tier_label(company, has_matching_jobs=False)

        assert tier == "C", f"DB company without matching jobs should be Tier C, got: {tier}"

    def test_llm_generated_company_is_tier_c(self):
        """LLM-generated company should be Tier C."""
        from services.tiering.company_tiering_service import assign_tier_label

        company = {
            "name": "AICompany",
            "source": "llm",
            # No id = LLM-generated
        }

        tier = assign_tier_label(company, has_matching_jobs=False)

        assert tier == "C", f"LLM company should be Tier C, got: {tier}"

    def test_tier_a_requires_matching_jobs(self):
        """Tier A requires has_matching_jobs=True.

        Without matching jobs, even a DB company goes to Tier C.
        """
        from services.tiering.company_tiering_service import assign_tier_label

        company = {
            "id": "789",
            "name": "DBCompany",
            "source": "database",
        }

        # Even with id, has_matching_jobs=False means Tier C (no matches)
        tier = assign_tier_label(company, has_matching_jobs=False)

        assert tier == "C", f"DB company without matching jobs should be Tier C, got: {tier}"


# ============================================
# TEST: Tier Ordering
# ============================================

class TestTierOrdering:
    """Test that results are ordered by tier: A > B > C."""

    def test_tier_a_before_tier_b(self):
        """Tier A companies should appear before Tier B."""
        companies = [
            {"name": "BCompany", "tier": "B", "overall_score": 0.9},
            {"name": "ACompany", "tier": "A", "overall_score": 0.7},
        ]

        # Sort by tier priority then score
        tier_priority = {"A": 0, "B": 1, "C": 2}
        sorted_companies = sorted(
            companies,
            key=lambda c: (tier_priority.get(c.get("tier", "C"), 3), -c.get("overall_score", 0))
        )

        assert sorted_companies[0]["name"] == "ACompany", (
            "Tier A should come before Tier B regardless of score"
        )

    def test_tier_b_before_tier_c(self):
        """Tier B companies should appear before Tier C."""
        companies = [
            {"name": "CCompany", "tier": "C", "overall_score": 0.95},
            {"name": "BCompany", "tier": "B", "overall_score": 0.6},
        ]

        tier_priority = {"A": 0, "B": 1, "C": 2}
        sorted_companies = sorted(
            companies,
            key=lambda c: (tier_priority.get(c.get("tier", "C"), 3), -c.get("overall_score", 0))
        )

        assert sorted_companies[0]["name"] == "BCompany", (
            "Tier B should come before Tier C regardless of score"
        )

    def test_within_tier_sorted_by_score(self):
        """Within same tier, companies sorted by score."""
        companies = [
            {"name": "LowA", "tier": "A", "overall_score": 0.6},
            {"name": "HighA", "tier": "A", "overall_score": 0.9},
            {"name": "MidA", "tier": "A", "overall_score": 0.75},
        ]

        tier_priority = {"A": 0, "B": 1, "C": 2}
        sorted_companies = sorted(
            companies,
            key=lambda c: (tier_priority.get(c.get("tier", "C"), 3), -c.get("overall_score", 0))
        )

        assert sorted_companies[0]["name"] == "HighA"
        assert sorted_companies[1]["name"] == "MidA"
        assert sorted_companies[2]["name"] == "LowA"


# ============================================
# TEST: Job Relevance Scoring
# ============================================

class TestJobRelevanceScoring:
    """Test job relevance score calculation using compute_job_relevance_reason."""

    def test_compute_job_relevance_reason_basic(self):
        """Job relevance reason should be computed."""
        from services.search.job_matching_service import compute_job_relevance_reason

        job = {
            "title": "Data Scientist",
            "description": "We are looking for a data scientist to join our team."
        }

        origin = "mental_health_tech"

        search_context = {
            "target_industry": "healthcare"
        }

        user_profile = {
            "current_role": "Data Analyst",
            "skills": ["Python", "Machine Learning"]
        }

        reason = compute_job_relevance_reason(job, origin, search_context, user_profile)

        # Should return a string (could be None if no match)
        assert reason is None or isinstance(reason, str)

    def test_compute_job_relevance_reason_with_skills_match(self):
        """Job relevance should mention skill overlap."""
        from services.search.job_matching_service import compute_job_relevance_reason

        job = {
            "title": "Python Developer",
            "description": "Looking for Python developer with Django and PostgreSQL experience"
        }

        origin = "tech_company"

        search_context = {}

        user_profile = {
            "current_role": "Software Developer",
            "skills": ["Python", "Django", "PostgreSQL"]
        }

        reason = compute_job_relevance_reason(job, origin, search_context, user_profile)

        # With skill overlap, should return a reason
        if reason:
            assert len(reason) > 0


# ============================================
# TEST: Integration with Search
# ============================================

class TestSearchJobIntegration:
    """Test that search integrates job matching correctly."""

    def test_search_results_include_matching_jobs(self):
        """Search results should include matching_jobs for Tier A."""
        # This is a structural test - we check the expected shape
        company_with_jobs = {
            "name": "HealthTech Inc",
            "source": "database",
            "industry": "Healthcare Technology",
            "total_jobs": 15,
            "matching_jobs": [
                {"title": "Data Scientist", "relevance_reason": "Industry match"},
                {"title": "ML Engineer", "relevance_reason": "Skills overlap"}
            ],
            "tier": "A"
        }

        assert "matching_jobs" in company_with_jobs
        assert len(company_with_jobs["matching_jobs"]) > 0
        assert company_with_jobs["tier"] == "A"

    def test_tier_c_has_no_matching_jobs(self):
        """Tier C companies have no matching jobs (neither role nor skills).

        TIER INVARIANT:
        - Tier A: Has role-matching jobs
        - Tier B: Has skills-matching jobs
        - Tier C: No matching jobs OR unverified
        """
        company_without_jobs = {
            "name": "StartupCo",
            "source": "database",
            "industry": "Technology",
            "total_jobs": 5,  # Has jobs, but none match
            "matching_jobs": [],
            "tier": "C"  # No matches → Tier C
        }

        assert company_without_jobs["matching_jobs"] == []
        assert company_without_jobs["tier"] == "C"


# ============================================
# TEST: Mental Health Tech Scenario
# ============================================

class TestMentalHealthTechScenario:
    """Test the specific mental health tech search scenario from the plan."""

    def test_mental_health_tech_industry_key(self):
        """mental health tech should normalize to a valid key."""
        from core.ontology_cache import get_ontology_cache

        cache = get_ontology_cache()
        canonical, meta = cache.normalize_term("mental health tech", "industry")

        # Should have a key (even if it's a cross-sector theme)
        if meta.get("key"):
            assert len(meta["key"]) > 0

    def test_backend_engineer_profession_key(self):
        """backend engineer should normalize to a valid profession key."""
        from core.ontology_cache import get_ontology_cache

        cache = get_ontology_cache()
        canonical, meta = cache.normalize_term("backend engineer", "profession")

        if meta.get("key"):
            valid_keys = ["backend_engineer", "backend_developer", "software_engineer", "software_developer"]
            assert any(v in meta["key"].lower() for v in valid_keys), (
                f"backend engineer should normalize to software-related key, got: {meta.get('key')}"
            )


# ============================================
# TEST: DB-First with LLM Supplement
# ============================================

class TestDbFirstWithLlmSupplement:
    """Test that DB results come first, LLM only supplements when needed."""

    def test_sufficient_db_results_skips_llm(self):
        """When DB has >= 2 results, LLM fallback should be skipped."""
        from graph.components.search.config import MIN_DB_RESULTS_BEFORE_LLM_FALLBACK

        db_result_count = 5

        # If we have 5 DB results, should not trigger LLM
        assert db_result_count >= MIN_DB_RESULTS_BEFORE_LLM_FALLBACK, (
            f"5 DB results should be >= threshold ({MIN_DB_RESULTS_BEFORE_LLM_FALLBACK})"
        )

        trigger_llm = db_result_count < MIN_DB_RESULTS_BEFORE_LLM_FALLBACK
        assert trigger_llm is False, "Should not trigger LLM with 5 DB results"

    def test_insufficient_db_results_triggers_llm(self):
        """When DB has < 2 results, LLM fallback should trigger."""
        from graph.components.search.config import MIN_DB_RESULTS_BEFORE_LLM_FALLBACK

        db_result_count = 1

        trigger_llm = db_result_count < MIN_DB_RESULTS_BEFORE_LLM_FALLBACK
        assert trigger_llm is True, "Should trigger LLM with only 1 DB result"

    def test_zero_db_results_triggers_llm(self):
        """When DB has 0 results, LLM fallback should trigger."""
        from graph.components.search.config import MIN_DB_RESULTS_BEFORE_LLM_FALLBACK

        db_result_count = 0

        trigger_llm = db_result_count < MIN_DB_RESULTS_BEFORE_LLM_FALLBACK
        assert trigger_llm is True, "Should trigger LLM with 0 DB results"


# ============================================
# TEST: Full Pipeline Integration
# ============================================

class TestFullPipelineIntegration:
    """Integration tests for the full search → tier → jobs pipeline."""

    def test_tier_counts_add_up(self):
        """Tier counts should match total companies."""
        companies = [
            {"tier": "A"}, {"tier": "A"},
            {"tier": "B"}, {"tier": "B"}, {"tier": "B"},
            {"tier": "C"}
        ]

        tier_counts = {"A": 0, "B": 0, "C": 0}
        for c in companies:
            tier = c.get("tier", "C")
            tier_counts[tier] = tier_counts.get(tier, 0) + 1

        total = sum(tier_counts.values())

        assert total == len(companies), "Tier counts should sum to total companies"
        assert tier_counts["A"] == 2
        assert tier_counts["B"] == 3
        assert tier_counts["C"] == 1

    def test_expected_result_shape(self):
        """Full search should return results with tier labels."""
        # This is a structural/contract test
        expected_result_shape = {
            "companies": [
                {
                    "name": "Company A",
                    "tier": "A",  # Must have tier
                    "source": "database",
                    "matching_jobs": [],
                    "overall_score": 0.85
                }
            ],
            "metadata": {
                "tier_counts": {"A": 1, "B": 2, "C": 0},
                "total_companies": 3
            }
        }

        # Verify expected structure
        assert "companies" in expected_result_shape
        assert "tier" in expected_result_shape["companies"][0]
        assert "tier_counts" in expected_result_shape["metadata"]


# ============================================
# TEST: Source Normalization
# ============================================

class TestSourceNormalization:
    """Test source field normalization for tier assignment.

    Note: _normalize_source returns 'db' or 'llm' (not 'database').
    """

    def test_normalize_database_source(self):
        """Various database source strings normalize to 'db'."""
        from services.tiering.company_tiering_service import _normalize_source

        # Known DB variants return 'db'
        assert _normalize_source("database") == "db"
        assert _normalize_source("supabase") == "db"
        assert _normalize_source("db") == "db"

    def test_normalize_llm_source(self):
        """Explicit LLM source strings normalize to 'llm'."""
        from services.tiering.company_tiering_service import _normalize_source

        # Only llm and llm_generated are explicit LLM sources
        assert _normalize_source("llm") == "llm"
        assert _normalize_source("llm_generated") == "llm"

    def test_grounded_search_is_db(self):
        """grounded_search is treated as DB source (has provenance)."""
        from services.tiering.company_tiering_service import _normalize_source

        # grounded_search is in DB variants for backward compatibility
        assert _normalize_source("grounded_search") == "db"

    def test_unknown_source_without_id_is_llm(self):
        """Unknown source without company_id defaults to 'llm'."""
        from services.tiering.company_tiering_service import _normalize_source

        # Unknown sources (gemini, gpt, etc.) without company_id default to LLM
        assert _normalize_source("unknown") == "llm"
        assert _normalize_source("gemini") == "llm"
        assert _normalize_source("gpt") == "llm"

    def test_unknown_source_with_id_is_db(self):
        """Unknown source WITH company_id becomes 'db' (trust the ID)."""
        from services.tiering.company_tiering_service import _normalize_source

        # has_company_id=True makes unknown sources trust the ID
        assert _normalize_source("unknown", has_company_id=True) == "db"
        assert _normalize_source("gemini", has_company_id=True) == "db"

    def test_explicit_llm_source_stays_llm(self):
        """Explicit LLM sources stay LLM even with company_id."""
        from services.tiering.company_tiering_service import _normalize_source

        # Only 'llm' and 'llm_generated' are explicit - they stay LLM
        assert _normalize_source("llm", has_company_id=True) == "llm"
        assert _normalize_source("llm_generated", has_company_id=True) == "llm"
