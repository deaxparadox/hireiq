"""
Regression tests for tiering source classification.

Tests the fix for the "database" vs "db" source mismatch bug where
DB companies were being misclassified due to source string mismatch.

INVARIANTS:
- company_id exists → source must be "db" (not "llm")
- company_id exists → is_verified must be True
- Tier assignment depends on JOB MATCHING, not just company_id:
  - Role-matching jobs → Tier A
  - Skills-matching jobs → Tier B
  - No matching jobs (even for DB companies) → Tier C
- Explicit LLM sources → source must be "llm" (even with company_id)

UPDATED 2026-01-19: Fixed incorrect invariant that said "company_id → never Tier C".
A DB company CAN be Tier C if it has jobs but none match user's criteria.

Created: 2024-12-25
"""

import pytest
import sys
import os

# Add backend to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '../..'))


class TestSourceNormalization:
    """Test _normalize_source function handles all source variants correctly."""

    def test_database_source_normalizes_to_db(self):
        """source='database' should normalize to 'db'."""
        from services.tiering.company_tiering_service import _normalize_source, DB_SOURCE

        result = _normalize_source("database", has_company_id=True)
        assert result == DB_SOURCE, f"Expected 'db', got '{result}'"

    def test_db_source_stays_db(self):
        """source='db' should stay 'db'."""
        from services.tiering.company_tiering_service import _normalize_source, DB_SOURCE

        result = _normalize_source("db", has_company_id=True)
        assert result == DB_SOURCE

    def test_grounded_search_normalizes_to_db(self):
        """source='grounded_search' should normalize to 'db'."""
        from services.tiering.company_tiering_service import _normalize_source, DB_SOURCE

        result = _normalize_source("grounded_search", has_company_id=True)
        assert result == DB_SOURCE

    def test_supabase_normalizes_to_db(self):
        """source='supabase' should normalize to 'db'."""
        from services.tiering.company_tiering_service import _normalize_source, DB_SOURCE

        result = _normalize_source("supabase", has_company_id=True)
        assert result == DB_SOURCE

    def test_llm_source_stays_llm(self):
        """source='llm' should stay 'llm'."""
        from services.tiering.company_tiering_service import _normalize_source, LLM_SOURCE

        result = _normalize_source("llm", has_company_id=False)
        assert result == LLM_SOURCE

    def test_llm_generated_normalizes_to_llm(self):
        """source='llm_generated' should normalize to 'llm'."""
        from services.tiering.company_tiering_service import _normalize_source, LLM_SOURCE

        result = _normalize_source("llm_generated", has_company_id=False)
        assert result == LLM_SOURCE

    def test_none_with_company_id_returns_db(self):
        """source=None + company_id should return 'db'."""
        from services.tiering.company_tiering_service import _normalize_source, DB_SOURCE

        result = _normalize_source(None, has_company_id=True)
        assert result == DB_SOURCE

    def test_none_without_company_id_returns_llm(self):
        """source=None + no company_id should return 'llm'."""
        from services.tiering.company_tiering_service import _normalize_source, LLM_SOURCE

        result = _normalize_source(None, has_company_id=False)
        assert result == LLM_SOURCE

    def test_unknown_source_with_company_id_returns_db(self):
        """Unknown source + company_id should return 'db' (trust the ID)."""
        from services.tiering.company_tiering_service import _normalize_source, DB_SOURCE

        result = _normalize_source("some_random_source", has_company_id=True)
        assert result == DB_SOURCE

    def test_unknown_source_without_company_id_returns_llm(self):
        """Unknown source + no company_id should return 'llm'."""
        from services.tiering.company_tiering_service import _normalize_source, LLM_SOURCE

        result = _normalize_source("some_random_source", has_company_id=False)
        assert result == LLM_SOURCE

    def test_explicit_llm_source_wins_over_company_id(self):
        """Explicit LLM sources should return 'llm' even with company_id."""
        from services.tiering.company_tiering_service import _normalize_source, LLM_SOURCE

        # This tests the priority: explicit LLM > company_id presence
        result = _normalize_source("llm", has_company_id=True)
        assert result == LLM_SOURCE

        result = _normalize_source("llm_generated", has_company_id=True)
        assert result == LLM_SOURCE

    def test_case_insensitive_normalization(self):
        """Source normalization should be case-insensitive."""
        from services.tiering.company_tiering_service import _normalize_source, DB_SOURCE, LLM_SOURCE

        assert _normalize_source("DATABASE", has_company_id=True) == DB_SOURCE
        assert _normalize_source("Database", has_company_id=True) == DB_SOURCE
        assert _normalize_source("LLM_GENERATED", has_company_id=False) == LLM_SOURCE
        assert _normalize_source("Llm_Generated", has_company_id=False) == LLM_SOURCE


class TestTieringOutputInvariants:
    """
    INVARIANT ASSERTIONS:
    - If company_id exists → source must be "db" (not "llm")
    - If company_id exists → is_verified must be True
    - Tier depends on JOB MATCHING:
      - With matching jobs → Tier A or B
      - Without matching jobs (or no job data) → Tier C
    """

    @pytest.mark.asyncio
    async def test_database_source_company_has_correct_source(self):
        """
        INVARIANT: company with id + source='database' must have source='db'.

        This tests the source normalization fix.
        Note: Without job data (supabase_client=None), tier will be C.
        """
        from services.tiering.company_tiering_service import CompanyTieringService, MatchingContext

        companies = [
            {"id": "abc-123", "name": "Test Corp", "source": "database"},
        ]

        context: MatchingContext = {
            "origin": "chat",
            "query": "test",
            "user_profile": {}
        }

        service = CompanyTieringService(supabase_client=None)
        result = await service.compute_company_tiers(companies, context, max_companies=10)

        assert len(result) == 1
        company = result[0]

        # INVARIANT: DB company must have source="db" (normalized)
        assert company["source"] == "db", \
            f"Company with id should have source='db', got '{company['source']}'"

        # INVARIANT: DB company must be verified
        assert company["is_verified"] is True, \
            f"Company with id should be verified"

        # INVARIANT: company_id must be preserved
        assert company["company_id"] == "abc-123", \
            f"company_id should be preserved, got '{company['company_id']}'"

        # Note: Without job data (supabase_client=None), tier will be C
        # because we can't determine job matches. This is CORRECT behavior.

    @pytest.mark.asyncio
    async def test_grounded_search_source_company_has_correct_source(self):
        """
        INVARIANT: company with id + source='grounded_search' must have source='db'.

        Note: Without job data (supabase_client=None), tier will be C because
        we can't determine job matches. This is CORRECT behavior - tier depends
        on job matching, not just company_id presence.
        """
        from services.tiering.company_tiering_service import CompanyTieringService, MatchingContext

        companies = [
            {"id": "def-456", "name": "Grounded Inc", "source": "grounded_search"},
        ]

        context: MatchingContext = {
            "origin": "chat",
            "query": "test",
            "user_profile": {}
        }

        service = CompanyTieringService(supabase_client=None)
        result = await service.compute_company_tiers(companies, context, max_companies=10)

        assert len(result) == 1
        company = result[0]

        # INVARIANT: DB company must have source="db" (normalized)
        assert company["source"] == "db", \
            f"Company with id should have source='db', got '{company['source']}'"

        # INVARIANT: DB company must be verified
        assert company["is_verified"] is True, \
            f"Company with id should be verified"

        # Note: Without job data (supabase_client=None), tier will be C
        # because we can't determine job matches. This is CORRECT behavior.

    @pytest.mark.asyncio
    async def test_llm_company_without_id_is_tier_c(self):
        """
        INVARIANT: company without id + source='llm' must be Tier C.
        """
        from services.tiering.company_tiering_service import CompanyTieringService, MatchingContext

        companies = [
            {"name": "LLM Company", "source": "llm_generated"},
        ]

        context: MatchingContext = {
            "origin": "chat",
            "query": "test",
            "user_profile": {}
        }

        service = CompanyTieringService(supabase_client=None)
        result = await service.compute_company_tiers(companies, context, max_companies=10)

        assert len(result) == 1
        company = result[0]

        # INVARIANT: LLM company must be Tier C
        assert company["tier"] == "C", \
            f"Company without id should be Tier C, got tier={company['tier']}"

        # INVARIANT: LLM company must have source="llm"
        assert company["source"] == "llm", \
            f"Company without id should have source='llm', got '{company['source']}'"

        # INVARIANT: company_id should be None
        assert company["company_id"] is None, \
            f"LLM company should have company_id=None"

    @pytest.mark.asyncio
    async def test_mixed_db_and_llm_companies(self):
        """
        INVARIANT: Mixed batch should correctly classify each company by source.

        Note: Without job data (supabase_client=None), ALL companies will be Tier C
        because we can't determine job matches. The key invariants here are:
        - DB companies (with id) → source="db", is_verified=True
        - LLM companies (no id) → source="llm", is_verified=False
        """
        from services.tiering.company_tiering_service import CompanyTieringService, MatchingContext

        companies = [
            {"id": "abc-123", "name": "DB Corp", "source": "database"},
            {"name": "LLM Inc", "source": "llm_generated"},
            {"id": "def-456", "name": "Grounded LLC", "source": "grounded_search"},
        ]

        context: MatchingContext = {
            "origin": "chat",
            "query": "test",
            "user_profile": {}
        }

        service = CompanyTieringService(supabase_client=None)
        result = await service.compute_company_tiers(companies, context, max_companies=10)

        # Find each company by name
        db_corp = next(c for c in result if c["name"] == "DB Corp")
        llm_inc = next(c for c in result if c["name"] == "LLM Inc")
        grounded_llc = next(c for c in result if c["name"] == "Grounded LLC")

        # DB Corp: source=db, is_verified=True, company_id preserved
        # Tier will be C without job data (correct behavior)
        assert db_corp["source"] == "db", f"DB Corp should have source='db'"
        assert db_corp["is_verified"] is True, f"DB Corp should be verified"
        assert db_corp["company_id"] == "abc-123"

        # LLM Inc: tier=C, source=llm, is_verified=False
        assert llm_inc["tier"] == "C", f"LLM Inc should be Tier C"
        assert llm_inc["source"] == "llm", f"LLM Inc should have source='llm'"
        assert llm_inc["is_verified"] is False, f"LLM Inc should not be verified"
        assert llm_inc["company_id"] is None

        # Grounded LLC: source=db, is_verified=True, company_id preserved
        # Tier will be C without job data (correct behavior)
        assert grounded_llc["source"] == "db", f"Grounded LLC should have source='db'"
        assert grounded_llc["is_verified"] is True, f"Grounded LLC should be verified"
        assert grounded_llc["company_id"] == "def-456"


class TestTieringRegressionScenarios:
    """
    Regression tests for specific bug scenarios that were fixed.
    """

    @pytest.mark.asyncio
    async def test_exact_bug_scenario_database_source(self):
        """
        This is the EXACT bug that was reported:
        - legacy.py line 2351 set source="database"
        - company_tiering_service.py line 145 checked source=="db"
        - Result: DB companies were mis-routed to unverified_companies

        After the fix:
        - _normalize_source("database") returns "db"
        - DB companies are correctly routed to verified_companies
        """
        from services.tiering.company_tiering_service import _normalize_source, DB_SOURCE

        # This is what legacy.py was setting
        raw_source = "database"
        company_id = "some-uuid-123"

        # This should now correctly normalize to "db"
        normalized = _normalize_source(raw_source, has_company_id=bool(company_id))

        assert normalized == DB_SOURCE, \
            f"Bug regression: source='database' should normalize to 'db', got '{normalized}'"
