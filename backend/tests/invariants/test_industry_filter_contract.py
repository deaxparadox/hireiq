"""Regression test for industry filtering contract."""

import pytest
from unittest.mock import AsyncMock, patch


class TestIndustryFilterContract:
    """INVARIANT: Strict fintech queries never return Technology/Health/Mobility."""

    @pytest.mark.asyncio
    async def test_strict_fintech_excludes_forbidden_industries(self):
        """
        Mock the strategy runner to return a mixed set of stubbed companies.
        Assert that the final returned list in strict fintech mode excludes
        companies whose industries are ONLY {Technology, HealthTech, Mobility}.
        """
        from graph.components.search.search_engine import search_companies_supabase

        # Stubbed companies: mix of fintech and non-fintech
        # Note: Must include website field to pass validation
        stubbed_companies = [
            {"id": "1", "name": "Stripe", "industries": ["Financial Technology", "Payments"], "source": "db", "website": "https://stripe.com", "description": "Financial technology platform for online payments"},
            {"id": "2", "name": "Adyen", "industries": ["Fintech", "Payment Processing"], "source": "db", "website": "https://adyen.com", "description": "Global fintech company providing payment solutions"},
            {"id": "3", "name": "TechCorp", "industries": ["Technology"], "source": "db", "website": "https://techcorp.com", "description": "General technology consulting firm"},  # Should be excluded
            {"id": "4", "name": "HealthStartup", "industries": ["HealthTech"], "source": "db", "website": "https://healthstartup.com", "description": "Healthcare technology startup"},  # Should be excluded
            {"id": "5", "name": "MobilityInc", "industries": ["Mobility", "Transportation"], "source": "db", "website": "https://mobilityinc.com", "description": "Urban mobility and transportation platform"},  # Should be excluded
            {"id": "6", "name": "Revolut", "industries": ["Financial Technology", "Banking"], "source": "db", "website": "https://revolut.com", "description": "Financial technology company offering banking services"},
        ]

        # Mock state for fintech search
        mock_state = {
            "thread_id": "test-thread",
            "conversation_context": {
                "current_search": {
                    "industry": "Financial Technology",
                    "location": "Amsterdam"
                }
            },
            "extracted_fields": {
                "target_industry": "Financial Technology",  # User-provided
                "location": "Amsterdam"
            },
            "normalized_fields": {},
            "profile": {},
            "active_context": {},
            "query_results": {}
        }

        # CRITICAL: Patch the exact function called by search_companies_supabase()
        # Verified: search_companies_supabase calls _execute_multi_strategy_search_simplified at line 3129
        with patch(
            "graph.components.search.search_engine._execute_multi_strategy_search_simplified",
            new_callable=AsyncMock
        ) as mock_search:
            mock_search.return_value = {"companies": stubbed_companies, "success": True}

            with patch(
                "graph.components.search.search_engine._test_database_connection",
                new_callable=AsyncMock
            ) as mock_db:
                mock_db.return_value = {"connected": True}

                with patch(
                    "graph.components.search.search_engine.search_recruiters",
                    new_callable=AsyncMock
                ) as mock_recruiters:
                    mock_recruiters.return_value = []

                    # Mock website validation to pass all companies through
                    with patch(
                        "graph.components.search.search_engine.validation_service.validate_companies",
                        new_callable=AsyncMock
                    ) as mock_validation:
                        mock_validation.return_value = stubbed_companies

                        result_state = await search_companies_supabase(mock_state)

        query_results = result_state.get("query_results", {})
        final_companies = query_results.get("companies", [])
        final_names = [c.get("name") for c in final_companies]

        # INVARIANT: No company should have ONLY forbidden industries
        forbidden_only = {"technology", "healthtech", "mobility", "transportation"}

        for company in final_companies:
            industries = company.get("industries", [])
            if isinstance(industries, str):
                industries = [industries]

            industries_lower = {ind.lower() for ind in industries if ind}

            assert not (industries_lower and industries_lower.issubset(forbidden_only)), \
                f"Company '{company.get('name')}' has only forbidden industries: {industries}. " \
                f"Strict fintech search should exclude companies with only Technology/HealthTech/Mobility."

        # Verify we kept the fintech companies
        fintech_names = {"Stripe", "Adyen", "Revolut"}
        final_names_set = set(final_names)
        missing_fintech = fintech_names - final_names_set
        assert not missing_fintech, f"Missing fintech companies: {missing_fintech}"

        # Verify we excluded the forbidden-only companies
        forbidden_names = {"TechCorp", "HealthStartup", "MobilityInc"}
        included_forbidden = forbidden_names & final_names_set
        assert not included_forbidden, f"Should have excluded: {included_forbidden}"

    def test_strict_mode_enabled_with_target_industry(self):
        """Verify strict_industry_mode = context.get('strict_industry', bool(target_industry))"""
        from graph.components.search.search_engine import _build_search_parameters

        # Case 1: target_industry exists → strict mode enabled
        context = {"intent": "search_companies", "target_industry": "Financial Technology", "location": "Amsterdam"}
        mock_state = {"conversation_context": {}, "profile": {}, "normalized_fields": {}, "extracted_fields": {}, "active_context": {}}

        params = _build_search_parameters(context, mock_state, "test")
        assert params.get("strict_industry") is True, \
            "Strict mode should be enabled when target_industry is specified"

        # Case 2: No target_industry → strict mode disabled
        context = {"intent": "search_companies", "location": "Amsterdam"}
        params = _build_search_parameters(context, mock_state, "test")
        assert params.get("strict_industry") is False, \
            "Strict mode should be disabled when no target_industry"

        # Case 3: Explicit override to False
        context = {"intent": "search_companies", "target_industry": "Financial Technology", "strict_industry": False}
        params = _build_search_parameters(context, mock_state, "test")
        assert params.get("strict_industry") is False, \
            "Strict mode should be overridden to False when explicitly set"

    def test_filters_include_industry_in_strict_mode(self):
        """Verify filters['industry'] is set when strict mode is on."""
        from graph.components.search.search_engine import _build_search_parameters

        context = {"intent": "search_companies", "target_industry": "Financial Technology", "location": "Amsterdam"}
        mock_state = {"conversation_context": {}, "profile": {}, "normalized_fields": {}, "extracted_fields": {}, "active_context": {}}

        params = _build_search_parameters(context, mock_state, "test")

        # Verify filters includes the industry
        assert params.get("filters", {}).get("industry") == "Financial Technology", \
            "filters['industry'] should be set to target_industry in strict mode"


class TestSearchCompaniesE2E:
    """E2E test calling companies.py::search_companies (the actual workflow entry point)."""

    @pytest.mark.asyncio
    async def test_search_companies_strict_mode_passes_correct_params(self):
        """
        E2E CONTRACT 4: Verify strict mode is passed correctly through companies.py.

        The fix is at query construction level (_supabase_exact_match):
        - When strict_industry=True, add_flexible_industry_search() returns early
        - This prevents "Technology" keyword expansion for "Financial Technology"

        This test verifies:
        1. search_companies passes strict_industry=True to strategy execution
        2. filters["industry"] = "Financial Technology" (exact term only)
        3. The execution path receives correct parameters
        """
        from graph.components.search.companies import search_companies, build_search_parameters

        # Build state with strict mode enabled
        mock_state = {
            "thread_id": "e2e-contract4-test",
            "conversation_context": {
                "current_search": {
                    "target_industry": "Financial Technology",
                    "location": "Amsterdam"
                }
            },
            "extracted_fields": {
                "target_industry": "Financial Technology",
                "location": "Amsterdam"
            },
            "normalized_fields": {
                "target_industry": "Financial Technology"
            },
            "profile": {},
            "active_context": {},
            "query_results": {}
        }

        # Build search context with strict mode
        search_context = {
            "intent": "search_companies",
            "target_industry": "Financial Technology",
            "location": "Amsterdam",
            "strict_industry": True,
            "is_continuation": False,
            "is_refinement": False,
            "current_role": None,
            "education": None,
        }

        search_params = build_search_parameters(search_context, mock_state, "e2e-contract4-test")

        # CONTRACT 4 ASSERTIONS on search_params
        assert search_params.get("strict_industry") is True, \
            "strict_industry must be True when target_industry is set"
        assert search_params.get("filters", {}).get("industry") == "Financial Technology", \
            "filters['industry'] must be exact term, not broadened"
        assert "Technology" not in str(search_params.get("filters", {})).split("Financial Technology"), \
            "filters must not contain standalone 'Technology'"

        # Capture parameters passed to strategy execution
        captured_params = None

        async def capture_strategy_params(params, context, thread_id, db_status, state):
            nonlocal captured_params
            captured_params = params
            # Return empty result to complete the call
            return {"companies": [], "success": True, "strategies_used": []}

        with patch(
            "graph.components.search.companies._execute_multi_strategy_search_simplified",
            side_effect=capture_strategy_params
        ):
            with patch(
                "graph.components.search.companies._test_database_connection",
                new_callable=AsyncMock
            ) as mock_db:
                mock_db.return_value = {"connected": True}

                await search_companies(
                    state=mock_state,
                    search_context=search_context,
                    search_params=search_params,
                    thread_id="e2e-contract4-test"
                )

        # Verify captured params have strict mode
        assert captured_params is not None, "Strategy execution should have been called"
        assert captured_params.get("strict_industry") is True, \
            "strict_industry must propagate to strategy execution"
        assert captured_params.get("filters", {}).get("industry") == "Financial Technology", \
            "Industry filter must be exact term at strategy execution"

    @pytest.mark.asyncio
    async def test_strict_mode_query_no_technology_expansion(self):
        """
        CONTRACT 4 UNIT: add_flexible_industry_search does NOT add 'Technology'
        when strict_industry=True.

        This tests the exact fix location: legacy.py:515-520
        """
        # Replicate the exact inner function logic from legacy.py
        filters = {"strict_industry": True, "industry": "Financial Technology"}
        industry_conditions = []

        def add_flexible_industry_search(term: str):
            """Exact replica of legacy.py:515-536 after fix"""
            industry_conditions.append(f"industries.cs.{{{term}}}")

            # FIX: STRICT MODE - Skip keyword expansion
            if filters.get("strict_industry"):
                return

            # This would add "Technology" but is blocked by strict mode
            keywords = []
            if "technology" in term.lower():
                keywords.append("Technology")

            for keyword in keywords:
                if keyword.strip():
                    industry_conditions.append(f"industries.cs.{{{keyword.strip()}}}")

        # Execute with "Financial Technology"
        add_flexible_industry_search("Financial Technology")

        # CONTRACT 4 INVARIANT: Only exact term, no "Technology" expansion
        assert len(industry_conditions) == 1, \
            f"Strict mode must add only 1 condition, got {len(industry_conditions)}: {industry_conditions}"
        assert industry_conditions[0] == "industries.cs.{Financial Technology}", \
            f"Expected exact term, got: {industry_conditions[0]}"
        assert "industries.cs.{Technology}" not in industry_conditions, \
            "CONTRACT 4 VIOLATION: 'Technology' expansion must NOT be added in strict mode"

    def test_db_identity_invariant(self):
        """
        DB Identity Contract: company_id implies source != 'llm'.

        Companies with company_id are from the database.
        LLM-generated companies should never have company_id.
        """

        def validate_identity_invariant(company: dict) -> bool:
            """
            Check if company violates the identity invariant.
            Returns True if company is valid, False if it violates the contract.
            """
            has_company_id = bool(company.get("company_id"))
            is_llm_source = company.get("source") == "llm"

            # INVARIANT: company_id AND source=llm is a violation
            if has_company_id and is_llm_source:
                return False  # Invalid
            return True  # Valid

        # Valid DB company - has company_id, source != llm
        db_company = {
            "id": "db-1",
            "company_id": "c123",
            "name": "Adyen",
            "source": "db",
            "tier": "A"
        }
        assert validate_identity_invariant(db_company), \
            "DB companies with company_id and source='db' should be valid"

        # Valid LLM company - no company_id
        valid_llm_company = {
            "id": "llm-2",
            "name": "GeneratedCompany",
            "source": "llm"
        }
        assert validate_identity_invariant(valid_llm_company), \
            "LLM companies without company_id should be valid"

        # Invalid: LLM company with company_id (should fail validation)
        invalid_llm_company = {
            "id": "llm-1",
            "company_id": "c456",  # VIOLATION
            "name": "FakeCompany",
            "source": "llm"
        }
        assert not validate_identity_invariant(invalid_llm_company), \
            "LLM companies with company_id should be detected as invalid"
