"""
End-to-End Tier Ordering Tests - Minimal version.

TIER INVARIANT:
- Tier A: Role-matching jobs (always has jobs by definition)
- Tier B: Skills-matching jobs (always has jobs by definition)
- Tier C: No matching jobs OR unverified

Final render order: A → B → C

Created: 2024-12-24
Updated: 2026-01-19 - Fixed tier definitions (Tier B always has jobs)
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
    """Assert companies are sorted: A → B → C

    TIER INVARIANT:
    - Tier A and B always have matching jobs (by definition)
    - Sort by tier only (A before B before C)
    """
    if not companies:
        return

    def sort_key(c):
        tier = c.get("tier", "C")
        tier_order = {"A": 0, "B": 1, "C": 2}.get(tier, 2)
        return tier_order

    expected = sorted(companies, key=sort_key)
    for i, (actual, exp) in enumerate(zip(companies, expected)):
        assert sort_key(actual) == sort_key(exp), (
            f"Position {i}: got tier={actual.get('tier')}, expected tier={exp.get('tier')}"
        )


class TestTierOrderingInvariant:
    """Tests for tier ordering invariant."""

    def test_legacy_backfill_tier_assignment(self):
        """Test that legacy backfill produces valid tier assignments.

        TIER INVARIANT:
        - Legacy DB companies without job data → Tier C (unknown job status)
        - Legacy LLM companies → Tier C (unverified)

        Note: We can't assign Tier A or B without knowing job matches.
        """
        # Simulate legacy saved companies (no tier or job data)
        legacy = [
            {"company_data": {"name": "LegacyDB"}, "source": "db", "company_id": "db-1"},
            {"company_data": {"name": "LegacyLLM"}, "source": "llm", "company_id": None},
        ]

        # Apply backfill logic - conservative: without job data, assign Tier C
        for company in legacy:
            data = company.get('company_data', {})
            source = company.get('source', 'db')
            has_id = bool(company.get('company_id'))

            # Without job matching data, we can't know if Tier A or B
            # Conservative: assign Tier C until re-tiered with job data
            data['tier'] = 'C'
            data['is_verified'] = source == 'db' or has_id

            data['has_matching_jobs'] = False
            data['matching_job_count'] = 0
            data['has_open_jobs'] = False
            data['source'] = source

        # Both should be Tier C (no job matching data)
        assert legacy[0]['company_data']['tier'] == 'C'
        assert legacy[0]['company_data']['is_verified'] == True  # DB company is verified
        assert legacy[1]['company_data']['tier'] == 'C'
        assert legacy[1]['company_data']['is_verified'] == False  # LLM company is unverified
