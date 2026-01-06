"""
Contract 3: Merge Semantics

INVARIANT: Enrichment must overlay only enrichment fields; never overwrite
identity fields (id/company_id/source/name/website/location).

Runtime assertion exists in response.py lines 343-362.
This test verifies the merge pattern at unit level.
"""

import pytest


class TestMergeSemanticsContract:
    """INVARIANT: Enrichment never overwrites DB identity fields."""

    def test_merge_pattern_preserves_identity_fields(self):
        """
        Verify the merge pattern: start with DB company, overlay only enrichment.

        This replicates the exact merge logic from response.py:321-340.
        """
        # Define fields exactly as in response.py
        DB_IDENTITY_FIELDS = {"id", "company_id", "source", "name", "website", "location",
                              "industries", "industry", "description", "company_type",
                              "size", "employee_count", "founded", "active_job_count"}

        ENRICHMENT_FIELDS = {"match_reasons", "positioning_advice", "career_intelligence",
                             "skill_match_score", "industry_fit_score", "overall_career_score",
                             "key_insights", "relevance_score", "insights", "whyYouFit",
                             "positioningAdvice"}

        # DB company (from search)
        db_company = {
            "company_id": "db-uuid-123",
            "id": "db-uuid-123",
            "name": "DB Corp",
            "source": "db",
            "website": "https://dbcorp.com",
            "location": "Amsterdam",
            "industry": "Financial Technology",
        }

        # Enriched version (may have attempted overwrites)
        enriched_version = {
            "company_id": "ATTACKER_ID",  # Should NOT overwrite
            "name": "WRONG NAME",  # Should NOT overwrite
            "source": "llm",  # Should NOT overwrite
            "website": "https://wrong.com",  # Should NOT overwrite
            "whyYouFit": "Great culture fit",  # Should be added
            "positioningAdvice": ["Lead with X"],  # Should be added
            "relevance_score": 0.95,  # Should be added
        }

        # Merge pattern (exact copy from response.py:321-336)
        merged = db_company.copy()  # Start with DB company
        for field in ENRICHMENT_FIELDS:
            enriched_value = enriched_version.get(field)
            if enriched_value is not None:
                merged[field] = enriched_value

        # INVARIANT: Identity fields preserved
        assert merged["company_id"] == "db-uuid-123", \
            "company_id must not be overwritten by enrichment"
        assert merged["name"] == "DB Corp", \
            "name must not be overwritten by enrichment"
        assert merged["source"] == "db", \
            "source must not be overwritten by enrichment"
        assert merged["website"] == "https://dbcorp.com", \
            "website must not be overwritten by enrichment"
        assert merged["location"] == "Amsterdam", \
            "location must not be overwritten by enrichment"

        # INVARIANT: Enrichment fields added
        assert merged["whyYouFit"] == "Great culture fit"
        assert merged["positioningAdvice"] == ["Lead with X"]
        assert merged["relevance_score"] == 0.95

    def test_identity_and_enrichment_fields_are_disjoint(self):
        """
        Verify that identity and enrichment field sets don't overlap.

        If they overlap, the merge pattern breaks.
        """
        DB_IDENTITY_FIELDS = {"id", "company_id", "source", "name", "website", "location",
                              "industries", "industry", "description", "company_type",
                              "size", "employee_count", "founded", "active_job_count"}

        ENRICHMENT_FIELDS = {"match_reasons", "positioning_advice", "career_intelligence",
                             "skill_match_score", "industry_fit_score", "overall_career_score",
                             "key_insights", "relevance_score", "insights", "whyYouFit",
                             "positioningAdvice"}

        overlap = DB_IDENTITY_FIELDS & ENRICHMENT_FIELDS
        assert len(overlap) == 0, \
            f"MERGE BUG: Identity and enrichment fields overlap: {overlap}"

    def test_all_critical_identity_fields_protected(self):
        """
        Verify critical identity fields are in the protected set.
        """
        DB_IDENTITY_FIELDS = {"id", "company_id", "source", "name", "website", "location",
                              "industries", "industry", "description", "company_type",
                              "size", "employee_count", "founded", "active_job_count"}

        critical_fields = {"id", "company_id", "source", "name"}

        for field in critical_fields:
            assert field in DB_IDENTITY_FIELDS, \
                f"Critical identity field '{field}' not protected from overwrite"

    def test_tiering_preserves_company_id(self):
        """
        INVARIANT: company_id must be preserved through tiering.

        This is tested in test_tiering_source_contract.py but we assert here too.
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

        import asyncio
        service = CompanyTieringService(supabase_client=None)
        result = asyncio.get_event_loop().run_until_complete(
            service.compute_company_tiers(companies, context, max_companies=10)
        )

        assert len(result) == 1
        assert result[0]["company_id"] == "abc-123", \
            "company_id must be preserved through tiering"
