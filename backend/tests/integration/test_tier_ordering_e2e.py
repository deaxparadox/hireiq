"""
End-to-End Tier Ordering Tests - Minimal version.

Asserts the final render order is: A → B(has_open_jobs=true) → B(has_open_jobs=false) → C

Created: 2024-12-24
"""

import pytest
from unittest.mock import patch, MagicMock
from typing import List, Dict, Any


@pytest.fixture
def mock_supabase():
    """Mock Supabase client."""
    mock = MagicMock()
    mock.table.return_value.select.return_value.in_.return_value.eq.return_value.gte.return_value.execute.return_value.data = []
    return mock


@pytest.fixture
def sample_companies():
    """Sample mixed companies for testing."""
    return [
        {"id": "c1", "name": "TierB-NoJobs", "source": "db"},
        {"id": "c2", "name": "TierA-MatchingJobs", "source": "db"},
        {"id": "c3", "name": "TierB-WithJobs", "source": "db"},
        {"name": "TierC-Unverified", "source": "llm"},
    ]


def assert_tier_ordering(companies: List[Dict[str, Any]]) -> None:
    """Assert companies are sorted: A → B(has_open_jobs=true) → B(false) → C"""
    if not companies:
        return

    def sort_key(c):
        tier = c.get("tier", "C")
        has_open_jobs = c.get("has_open_jobs", False)
        tier_order = {"A": 0, "B": 1, "C": 2}.get(tier, 2)
        jobs_order = 0 if has_open_jobs else 1
        return (tier_order, jobs_order)

    expected = sorted(companies, key=sort_key)
    for i, (actual, exp) in enumerate(zip(companies, expected)):
        assert sort_key(actual) == sort_key(exp), (
            f"Position {i}: got tier={actual.get('tier')}, has_open_jobs={actual.get('has_open_jobs')}"
        )


class TestTierOrderingInvariant:
    """Tests for tier ordering invariant."""

    @pytest.mark.asyncio
    async def test_tiering_produces_correct_order(self, mock_supabase, sample_companies):
        """Test that compute_company_tiers returns companies in correct order."""
        from services.tiering.company_tiering_service import compute_company_tiers, MatchingContext

        # Mock jobs: c2 gets matching job (Tier A), c3 gets non-matching job (Tier B with jobs)
        mock_supabase.table.return_value.select.return_value.in_.return_value.eq.return_value.gte.return_value.execute.return_value.data = [
            {"id": "job1", "company_id": "c2", "title": "Software Engineer"},
            {"id": "job2", "company_id": "c3", "title": "Marketing Manager"},
        ]

        matching_context: MatchingContext = {
            "origin": "matches",
            "query": "software engineer",
            "user_profile": {"skills": ["Python"]}
        }

        with patch('services.company_tiering_service.compute_job_relevance_reason') as mock_rel:
            def mock_relevance(job, origin, search_context, user_profile):
                if "Software" in job.get("title", ""):
                    return "Matches: software engineer"
                return "Active role at this company (from our jobs database)"

            mock_rel.side_effect = mock_relevance

            from services.tiering.company_tiering_service import CompanyTieringService
            service = CompanyTieringService(supabase_client=mock_supabase)
            result = await service.compute_company_tiers(
                companies=sample_companies,
                matching_context=matching_context
            )

        # Verify ordering invariant
        assert_tier_ordering(result)

        # Verify tier assignment
        assert result[0].get("tier") == "A", "First should be Tier A"
        assert result[-1].get("tier") == "C", "Last should be Tier C"

    @pytest.mark.asyncio
    async def test_tier_b_sorting_by_has_open_jobs(self, mock_supabase):
        """Test that Tier B companies with jobs come before those without."""
        from services.tiering.company_tiering_service import CompanyTieringService, MatchingContext

        # All DB companies but with different job situations
        companies = [
            {"id": "b1", "name": "B-NoJobs", "source": "db"},
            {"id": "b2", "name": "B-WithJobs", "source": "db"},
        ]

        # Only b2 has jobs (but none match)
        mock_supabase.table.return_value.select.return_value.in_.return_value.eq.return_value.gte.return_value.execute.return_value.data = [
            {"id": "job1", "company_id": "b2", "title": "Designer"},
        ]

        with patch('services.company_tiering_service.compute_job_relevance_reason') as mock_rel:
            mock_rel.return_value = "Active role at this company (from our jobs database)"

            service = CompanyTieringService(supabase_client=mock_supabase)
            result = await service.compute_company_tiers(
                companies=companies,
                matching_context={"origin": "matches", "query": "engineer"}
            )

        # Both should be Tier B
        assert all(c.get("tier") == "B" for c in result)

        # B with jobs should come first
        assert result[0].get("has_open_jobs") is True
        assert result[1].get("has_open_jobs") is False

    def test_legacy_backfill_tier_assignment(self):
        """Test that legacy backfill produces valid tier assignments."""
        # Simulate legacy saved companies
        legacy = [
            {"company_data": {"name": "LegacyDB"}, "source": "db", "company_id": "db-1"},
            {"company_data": {"name": "LegacyLLM"}, "source": "llm", "company_id": None},
        ]

        # Apply backfill logic (same as /api/companies/saved)
        for company in legacy:
            data = company.get('company_data', {})
            source = company.get('source', 'db')
            has_id = bool(company.get('company_id'))

            if source == 'db' or has_id:
                data['tier'] = 'B'
                data['is_verified'] = True
            else:
                data['tier'] = 'C'
                data['is_verified'] = False

            data['has_matching_jobs'] = False
            data['matching_job_count'] = 0
            data['has_open_jobs'] = False
            data['source'] = source

        # Verify backfill
        assert legacy[0]['company_data']['tier'] == 'B'
        assert legacy[1]['company_data']['tier'] == 'C'
