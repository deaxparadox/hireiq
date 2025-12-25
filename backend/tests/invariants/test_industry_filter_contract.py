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
        from graph.nodes.search.legacy import search_companies_supabase

        # Stubbed companies: mix of fintech and non-fintech
        # Note: Must include website field to pass validation
        stubbed_companies = [
            {"id": "1", "name": "Stripe", "industries": ["Financial Technology", "Payments"], "source": "db", "website": "https://stripe.com"},
            {"id": "2", "name": "Adyen", "industries": ["Fintech", "Payment Processing"], "source": "db", "website": "https://adyen.com"},
            {"id": "3", "name": "TechCorp", "industries": ["Technology"], "source": "db", "website": "https://techcorp.com"},  # Should be excluded
            {"id": "4", "name": "HealthStartup", "industries": ["HealthTech"], "source": "db", "website": "https://healthstartup.com"},  # Should be excluded
            {"id": "5", "name": "MobilityInc", "industries": ["Mobility", "Transportation"], "source": "db", "website": "https://mobilityinc.com"},  # Should be excluded
            {"id": "6", "name": "Revolut", "industries": ["Financial Technology", "Banking"], "source": "db", "website": "https://revolut.com"},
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
            "graph.nodes.search.legacy._execute_multi_strategy_search_simplified",
            new_callable=AsyncMock
        ) as mock_search:
            mock_search.return_value = {"companies": stubbed_companies, "success": True}

            with patch(
                "graph.nodes.search.legacy._test_database_connection",
                new_callable=AsyncMock
            ) as mock_db:
                mock_db.return_value = {"connected": True}

                with patch(
                    "graph.nodes.search.legacy.search_recruiters",
                    new_callable=AsyncMock
                ) as mock_recruiters:
                    mock_recruiters.return_value = []

                    # Mock website validation to pass all companies through
                    with patch(
                        "graph.nodes.search.legacy.validation_service.validate_companies",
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
        from graph.nodes.search.legacy import _build_search_parameters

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
        from graph.nodes.search.legacy import _build_search_parameters

        context = {"intent": "search_companies", "target_industry": "Financial Technology", "location": "Amsterdam"}
        mock_state = {"conversation_context": {}, "profile": {}, "normalized_fields": {}, "extracted_fields": {}, "active_context": {}}

        params = _build_search_parameters(context, mock_state, "test")

        # Verify filters includes the industry
        assert params.get("filters", {}).get("industry") == "Financial Technology", \
            "filters['industry'] should be set to target_industry in strict mode"
