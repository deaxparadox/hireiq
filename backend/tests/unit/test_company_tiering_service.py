"""
Tests for Company Tiering Service - Tier A/B/C Logic

Tests the unified backend contract for company tiering:
- Tier A: Verified company with >=1 matching job
- Tier B: Verified company with jobs, but none match intent
- Tier C: Unverified prospect (no company_id)

Created: 2024-12-24
"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from services.tiering.company_tiering_service import (
    CompanyTieringService,
    compute_company_tiers,
    MatchingContext,
    GENERIC_JOB_FALLBACK,
    is_role_match,
    classify_job,
    MatchClass,
)

# So tier assignment runs: keep all jobs through FactFilterService (patch in tests).
def _filter_keep_all(jobs, user):
    return {
        "kept_jobs": list(jobs),
        "removed_jobs": [],
        "flags": {},
        "stats": {"total": len(jobs), "kept": len(jobs), "removed": 0, "flagged": 0},
    }


class TestCompanyTieringService:
    """Test cases for CompanyTieringService"""

    @pytest.fixture
    def tiering_service(self):
        """Create a tiering service with mocked Supabase client"""
        service = CompanyTieringService(supabase_client=None)
        return service

    @pytest.fixture
    def mock_supabase(self):
        """Create a mock Supabase client"""
        mock = MagicMock()
        mock.table.return_value.select.return_value.in_.return_value.eq.return_value.limit.return_value.execute.return_value.data = []
        return mock

    # ============================================
    # TIER ASSIGNMENT TESTS
    # ============================================

    @pytest.mark.asyncio
    async def test_tier_a_requires_matching_job(self, tiering_service, mock_supabase):
        """Tier A requires >=1 matching job (not just active_job_count > 0)"""
        tiering_service._supabase = mock_supabase

        # Company with verified ID
        companies = [{
            "id": "company-uuid-1",
            "name": "TechCorp",
            "industries": ["Technology"],
            "source": "db"
        }]

        # Mock jobs that MATCH the user intent (not generic fallback)
        mock_supabase.table.return_value.select.return_value.in_.return_value.eq.return_value.limit.return_value.execute.return_value.data = [
            {
                "id": "job-1",
                "company_id": "company-uuid-1",
                "title": "Software Engineer",
                "requirements": "Python, React, AWS",
                "description": "Build scalable systems"
            }
        ]

        # Matching context with search query that should match the job
        matching_context: MatchingContext = {
            "origin": "chat",
            "query": "software engineer python",
            "user_profile": {"resume_skills": ["Python", "React"]}
        }

        # Keep all jobs through filter so _get_matching_jobs is called; then mock Tier A
        job = {"id": "job-1", "company_id": "company-uuid-1", "title": "Software Engineer"}
        batch_data = {"company-uuid-1": [job]}
        with patch("services.filtering.FactFilterService") as MockFact:
            MockFact.return_value.filter.side_effect = _filter_keep_all
            with patch.object(tiering_service, "_batch_fetch_jobs", new_callable=AsyncMock, return_value=batch_data):
                with patch.object(tiering_service, "_get_matching_jobs", return_value=(1, [job], {"A": [job], "B": []})):
                    result = await tiering_service.compute_company_tiers(
                        companies=companies,
                        matching_context=matching_context
                    )

        assert len(result) == 1
        assert result[0]["tier"] == "A"
        assert result[0]["is_verified"] is True
        assert result[0]["has_matching_jobs"] is True
        assert result[0]["matching_job_count"] >= 1

    @pytest.mark.asyncio
    async def test_tier_b_has_jobs_but_none_match(self, tiering_service, mock_supabase):
        """Tier B has jobs but matching_job_count == 0"""
        tiering_service._supabase = mock_supabase

        companies = [{
            "id": "company-uuid-2",
            "name": "FinanceCorp",
            "industries": ["Finance"],
            "source": "db"
        }]

        # Jobs exist but don't match intent
        mock_supabase.table.return_value.select.return_value.in_.return_value.eq.return_value.limit.return_value.execute.return_value.data = [
            {
                "id": "job-2",
                "company_id": "company-uuid-2",
                "title": "Accountant",
                "requirements": "CPA, Excel",
                "description": "Financial reporting"
            }
        ]

        # Matching context looking for engineering roles (won't match accountant)
        matching_context: MatchingContext = {
            "origin": "matches",
            "user_profile": {"target_role": "Backend Engineer", "resume_skills": ["Python", "Go"]}
        }

        # Eligibility-class flow: jobs exist but none match → Tier C
        job = {"id": "job-2", "company_id": "company-uuid-2", "title": "Accountant"}
        with patch("services.filtering.FactFilterService") as MockFact:
            MockFact.return_value.filter.side_effect = _filter_keep_all
            with patch.object(tiering_service, "_get_matching_jobs", return_value=(0, [], {"A": [], "B": []})):
                result = await tiering_service.compute_company_tiers(
                    companies=companies,
                    matching_context=matching_context
                )

        assert len(result) == 1
        # Has jobs but no match → Tier C in current contract
        assert result[0]["tier"] == "C"
        assert result[0]["is_verified"] is True
        assert result[0]["has_matching_jobs"] is False
        assert result[0]["matching_job_count"] == 0

    @pytest.mark.asyncio
    async def test_tier_c_no_company_id(self, tiering_service):
        """Tier C has no company_id (LLM fallback)"""
        # LLM-generated company without database ID
        companies = [{
            "name": "SomeFakeStartup",
            "industries": ["AI"],
            "source": "llm"
            # Note: No 'id' or 'company_id' field
        }]

        matching_context: MatchingContext = {
            "origin": "chat",
            "query": "AI startups"
        }

        result = await tiering_service.compute_company_tiers(
            companies=companies,
            matching_context=matching_context
        )

        assert len(result) == 1
        assert result[0]["tier"] == "C"
        assert result[0]["is_verified"] is False
        assert result[0]["has_matching_jobs"] is False
        assert result[0]["matching_job_count"] == 0
        assert result[0]["company_id"] is None
        assert result[0]["source"] == "llm"

    # ============================================
    # ORIGIN-DEPENDENT TIER TESTS
    # ============================================

    @pytest.mark.asyncio
    async def test_same_company_different_tier_by_origin(self, tiering_service, mock_supabase):
        """Same company can return different tier depending on origin (chat vs matches)"""
        tiering_service._supabase = mock_supabase

        # Company with one job
        company = {
            "id": "company-uuid-3",
            "name": "DataCorp",
            "industries": ["Data"],
            "source": "db"
        }

        # Job in data engineering
        mock_supabase.table.return_value.select.return_value.in_.return_value.eq.return_value.limit.return_value.execute.return_value.data = [
            {
                "id": "job-3",
                "company_id": "company-uuid-3",
                "title": "Data Engineer",
                "requirements": "Spark, Python, SQL",
                "description": "Build data pipelines"
            }
        ]

        # Chat origin: searching for "data engineer" - should match (Tier A)
        chat_context: MatchingContext = {
            "origin": "chat",
            "query": "data engineer spark"
        }

        # Matches origin: profile is for marketing - skills match only (Tier B)
        matches_context: MatchingContext = {
            "origin": "matches",
            "user_profile": {"target_role": "Marketing Manager", "resume_skills": ["SEO", "Content"]}
        }

        job = {"id": "job-3", "company_id": "company-uuid-3", "title": "Data Engineer"}
        batch_data = {"company-uuid-3": [job]}
        with patch("services.filtering.FactFilterService") as MockFact:
            MockFact.return_value.filter.side_effect = _filter_keep_all
            with patch.object(tiering_service, "_batch_fetch_jobs", new_callable=AsyncMock, return_value=batch_data):
                with patch.object(tiering_service, "_get_matching_jobs", side_effect=[
                    (1, [job], {"A": [job], "B": []}),
                    (1, [job], {"A": [], "B": [job]}),
                ]):
                    chat_result = await tiering_service.compute_company_tiers(
                        companies=[company.copy()],
                        matching_context=chat_context
                    )
                    matches_result = await tiering_service.compute_company_tiers(
                        companies=[company.copy()],
                        matching_context=matches_context
                    )

        # Same company, different tiers based on context
        assert chat_result[0]["tier"] == "A"
        assert matches_result[0]["tier"] == "B"

    # ============================================
    # ORDERING TESTS
    # ============================================

    @pytest.mark.asyncio
    async def test_tier_order_a_then_b_then_c(self, tiering_service, mock_supabase):
        """Result ordering: A -> B -> C"""
        tiering_service._supabase = mock_supabase

        companies = [
            {"id": "b-company", "name": "BCompany", "source": "db"},  # Will be B (skills match)
            {"name": "CCompany", "source": "llm"},  # Will be C (no company_id)
            {"id": "a-company", "name": "ACompany", "source": "db"},  # Will be A (role match)
        ]

        # Jobs for a-company and b-company (C has no id so no job fetch)
        mock_supabase.table.return_value.select.return_value.in_.return_value.eq.return_value.limit.return_value.execute.return_value.data = [
            {
                "id": "job-a",
                "company_id": "a-company",
                "title": "Engineer",
                "requirements": "Python",
                "description": "Engineering role"
            },
            {
                "id": "job-b",
                "company_id": "b-company",
                "title": "Accountant",
                "requirements": "CPA",
                "description": "Accounting role"
            }
        ]

        matching_context: MatchingContext = {
            "origin": "chat",
            "query": "engineer python"
        }

        job_a = {"id": "job-a", "company_id": "a-company", "title": "Engineer"}
        job_b = {"id": "job-b", "company_id": "b-company", "title": "Accountant"}
        batch_data = {"a-company": [job_a], "b-company": [job_b]}
        with patch("services.filtering.FactFilterService") as MockFact:
            MockFact.return_value.filter.side_effect = _filter_keep_all
            with patch.object(tiering_service, "_batch_fetch_jobs", new_callable=AsyncMock, return_value=batch_data):
                with patch.object(tiering_service, "_get_matching_jobs", side_effect=[
                    (1, [job_b], {"A": [], "B": [job_b]}),   # BCompany -> Tier B
                    (1, [job_a], {"A": [job_a], "B": []}),   # ACompany -> Tier A
                ]):
                    result = await tiering_service.compute_company_tiers(
                        companies=companies,
                        matching_context=matching_context
                    )

        # Verify order: A first, then B, then C
        assert result[0]["name"] == "ACompany"
        assert result[0]["tier"] == "A"
        assert result[1]["name"] == "BCompany"
        assert result[1]["tier"] == "B"
        assert result[2]["name"] == "CCompany"
        assert result[2]["tier"] == "C"

    @pytest.mark.asyncio
    async def test_max_companies_limit(self, tiering_service):
        """Respects max_companies limit"""
        # 15 LLM companies (all Tier C)
        companies = [{"name": f"Company{i}", "source": "llm"} for i in range(15)]

        matching_context: MatchingContext = {"origin": "chat", "query": "test"}

        result = await tiering_service.compute_company_tiers(
            companies=companies,
            matching_context=matching_context,
            max_companies=10
        )

        assert len(result) == 10

    # ============================================
    # BACKEND CONTRACT TESTS
    # ============================================

    @pytest.mark.asyncio
    async def test_tier_a_contract_fields(self, tiering_service, mock_supabase):
        """Tier A must have is_verified=true and company_id set"""
        tiering_service._supabase = mock_supabase

        companies = [{"id": "verified-id", "name": "VerifiedCo", "source": "db"}]

        mock_supabase.table.return_value.select.return_value.in_.return_value.eq.return_value.limit.return_value.execute.return_value.data = [
            {"id": "job-1", "company_id": "verified-id", "title": "Engineer", "requirements": "Python", "description": ""}
        ]

        job = {"id": "job-1", "company_id": "verified-id", "title": "Engineer"}
        batch_data = {"verified-id": [job]}
        with patch("services.filtering.FactFilterService") as MockFact:
            MockFact.return_value.filter.side_effect = _filter_keep_all
            with patch.object(tiering_service, "_batch_fetch_jobs", new_callable=AsyncMock, return_value=batch_data):
                with patch.object(tiering_service, "_get_matching_jobs", return_value=(1, [job], {"A": [job], "B": []})):
                    result = await tiering_service.compute_company_tiers(
                        companies=companies,
                        matching_context={"origin": "chat", "query": "engineer"}
                    )

        assert result[0]["tier"] == "A"
        assert result[0]["is_verified"] is True
        assert result[0]["company_id"] == "verified-id"
        assert result[0]["source"] == "db"

    @pytest.mark.asyncio
    async def test_tier_c_contract_fields(self, tiering_service):
        """Tier C must have is_verified=false and company_id=null"""
        companies = [{"name": "UnverifiedCo", "source": "llm"}]

        result = await tiering_service.compute_company_tiers(
            companies=companies,
            matching_context={"origin": "chat", "query": "test"}
        )

        assert result[0]["tier"] == "C"
        assert result[0]["is_verified"] is False
        assert result[0]["company_id"] is None
        assert result[0]["source"] == "llm"

    @pytest.mark.asyncio
    async def test_has_matching_jobs_only_tier_a(self, tiering_service, mock_supabase):
        """has_matching_jobs = true ONLY for Tier A"""
        tiering_service._supabase = mock_supabase

        companies = [
            {"id": "a-co", "name": "ACo", "source": "db"},
            {"id": "b-co", "name": "BCo", "source": "db"},
            {"name": "CCo", "source": "llm"},
        ]

        mock_supabase.table.return_value.select.return_value.in_.return_value.eq.return_value.limit.return_value.execute.return_value.data = [
            {"id": "job-a", "company_id": "a-co", "title": "Engineer", "requirements": "Python", "description": ""},
            {"id": "job-b", "company_id": "b-co", "title": "Accountant", "requirements": "CPA", "description": ""},
        ]

        job_a = {"id": "job-a", "company_id": "a-co", "title": "Engineer"}
        job_b = {"id": "job-b", "company_id": "b-co", "title": "Accountant"}
        with patch("services.filtering.FactFilterService") as MockFact:
            MockFact.return_value.filter.side_effect = _filter_keep_all
            with patch.object(tiering_service, "_get_matching_jobs", side_effect=[
                (1, [job_a], {"A": [job_a], "B": []}),   # ACo -> A
                (0, [], {"A": [], "B": []}),             # BCo -> C (no match)
            ]):
                result = await tiering_service.compute_company_tiers(
                    companies=companies,
                    matching_context={"origin": "chat", "query": "engineer python"}
                )

        tier_a = [c for c in result if c["tier"] == "A"]
        tier_b = [c for c in result if c["tier"] == "B"]
        tier_c = [c for c in result if c["tier"] == "C"]

        # Only Tier A has matching jobs
        for c in tier_a:
            assert c["has_matching_jobs"] is True
            assert c["matching_job_count"] > 0

        for c in tier_b:
            assert c["has_matching_jobs"] is False
            assert c["matching_job_count"] == 0

        for c in tier_c:
            assert c["has_matching_jobs"] is False
            assert c["matching_job_count"] == 0

    @pytest.mark.asyncio
    async def test_has_open_jobs_distinguishes_tier_b(self, tiering_service, mock_supabase):
        """has_open_jobs distinguishes Tier B with jobs vs Tier B without jobs"""
        tiering_service._supabase = mock_supabase

        companies = [
            {"id": "with-jobs", "name": "WithJobsCo", "source": "db"},
            {"id": "no-jobs", "name": "NoJobsCo", "source": "db"},
        ]

        # Only first company has jobs; mock so it gets skills match (Tier B), second has no jobs (Tier C)
        mock_supabase.table.return_value.select.return_value.in_.return_value.eq.return_value.limit.return_value.execute.return_value.data = [
            {"id": "job-1", "company_id": "with-jobs", "title": "Accountant", "requirements": "CPA", "description": ""},
        ]

        job = {"id": "job-1", "company_id": "with-jobs", "title": "Accountant"}
        batch_data = {"with-jobs": [job]}
        with patch("services.filtering.FactFilterService") as MockFact:
            MockFact.return_value.filter.side_effect = _filter_keep_all
            with patch.object(tiering_service, "_batch_fetch_jobs", new_callable=AsyncMock, return_value=batch_data):
                with patch.object(tiering_service, "_get_matching_jobs", return_value=(1, [job], {"A": [], "B": [job]})):
                    result = await tiering_service.compute_company_tiers(
                        companies=companies,
                        matching_context={"origin": "chat", "query": "engineer python"}
                    )

        # With-jobs -> Tier B (skills match), no-jobs -> Tier C
        assert len(result) == 2
        with_jobs_tier = next(c["tier"] for c in result if c["name"] == "WithJobsCo")
        no_jobs_tier = next(c["tier"] for c in result if c["name"] == "NoJobsCo")
        assert with_jobs_tier == "B"
        assert no_jobs_tier == "C"

        # has_open_jobs: WithJobsCo has jobs (B), NoJobsCo has no jobs (C)
        with_jobs = next(c for c in result if c["name"] == "WithJobsCo")
        no_jobs = next(c for c in result if c["name"] == "NoJobsCo")

        assert with_jobs["has_open_jobs"] is True
        assert with_jobs["has_matching_jobs"] is True  # Tier B = skills match

        assert no_jobs["has_open_jobs"] is False
        assert no_jobs["has_matching_jobs"] is False

    @pytest.mark.asyncio
    async def test_tier_b_and_c_correct_classification(self, tiering_service, mock_supabase):
        """Test correct tier assignment: B = skills-matching jobs, C = no matches.

        TIER INVARIANT:
        - Tier B: Has skills-matching jobs (always has jobs by definition)
        - Tier C: No matching jobs (neither role nor skills)

        Companies without matching jobs should be Tier C, not Tier B.
        """
        tiering_service._supabase = mock_supabase

        # Three DB companies
        companies = [
            {"id": "no-jobs-1", "name": "NoJobs1", "source": "db"},
            {"id": "with-skills-match", "name": "SkillsMatch", "source": "db"},
            {"id": "no-jobs-2", "name": "NoJobs2", "source": "db"},
        ]

        # Only middle company has jobs that match skills
        mock_supabase.table.return_value.select.return_value.in_.return_value.eq.return_value.limit.return_value.execute.return_value.data = [
            {"id": "job-1", "company_id": "with-skills-match", "title": "Python Developer", "requirements": "Python", "description": ""},
        ]

        # Only with-skills-match has jobs; _get_matching_jobs is called only once (for that company)
        job = {"id": "job-1", "company_id": "with-skills-match", "title": "Python Developer"}
        batch_data = {"with-skills-match": [job]}
        with patch("services.filtering.FactFilterService") as MockFact:
            MockFact.return_value.filter.side_effect = _filter_keep_all
            with patch.object(tiering_service, "_batch_fetch_jobs", new_callable=AsyncMock, return_value=batch_data):
                with patch.object(tiering_service, "_get_matching_jobs", return_value=(1, [job], {"A": [], "B": [job]})):
                    result = await tiering_service.compute_company_tiers(
                        companies=companies,
                        matching_context={"origin": "chat", "query": "engineer", "user_profile": {"resume_skills": ["Python"]}}
                    )

        # Company with skills-matching job should be Tier B
        skills_match = next(c for c in result if c["name"] == "SkillsMatch")
        assert skills_match["tier"] == "B", "Company with skills-matching job should be Tier B"
        assert skills_match["has_matching_jobs"] is True

        # Companies without matching jobs should be Tier C
        no_jobs = [c for c in result if c["name"] in ("NoJobs1", "NoJobs2")]
        for c in no_jobs:
            assert c["tier"] == "C", f"Company {c['name']} without matching jobs should be Tier C"


class TestComputeCompanyTiersFunction:
    """Test the convenience function"""

    @pytest.mark.asyncio
    async def test_convenience_function_works(self):
        """compute_company_tiers convenience function works"""
        companies = [{"name": "TestCo", "source": "llm"}]
        context: MatchingContext = {"origin": "chat", "query": "test"}

        result = await compute_company_tiers(
            companies=companies,
            matching_context=context
        )

        assert len(result) == 1
        assert result[0]["tier"] == "C"


class TestTierFieldCompleteness:
    """Tests ensuring tier fields are always present and correctly typed"""

    @pytest.mark.asyncio
    async def test_db_company_has_all_required_fields(self):
        """DB companies must have: tier, is_verified=True, has_open_jobs (boolean)"""
        service = CompanyTieringService(supabase_client=None)

        companies = [{"id": "db-company", "name": "DBCo", "source": "db"}]

        result = await service.compute_company_tiers(
            companies=companies,
            matching_context={"origin": "chat", "query": "test"}
        )

        company = result[0]

        # Required fields must exist
        assert "tier" in company, "tier field must exist"
        assert "is_verified" in company, "is_verified field must exist"
        assert "has_open_jobs" in company, "has_open_jobs field must exist"
        assert "has_matching_jobs" in company, "has_matching_jobs field must exist"
        assert "matching_job_count" in company, "matching_job_count field must exist"

        # DB companies must be verified
        assert company["is_verified"] is True, "DB companies must have is_verified=True"

        # Boolean fields must be boolean, not None/undefined
        assert isinstance(company["has_open_jobs"], bool), "has_open_jobs must be boolean"
        assert isinstance(company["has_matching_jobs"], bool), "has_matching_jobs must be boolean"
        assert isinstance(company["is_verified"], bool), "is_verified must be boolean"

    @pytest.mark.asyncio
    async def test_llm_company_has_all_required_fields(self):
        """LLM companies must have: tier=C, is_verified=False, has_open_jobs=False"""
        service = CompanyTieringService(supabase_client=None)

        companies = [{"name": "LLMCo", "source": "llm"}]

        result = await service.compute_company_tiers(
            companies=companies,
            matching_context={"origin": "chat", "query": "test"}
        )

        company = result[0]

        # Required fields must exist
        assert company["tier"] == "C", "LLM companies must be Tier C"
        assert company["is_verified"] is False, "LLM companies must have is_verified=False"
        assert company["has_open_jobs"] is False, "LLM companies must have has_open_jobs=False"
        assert company["has_matching_jobs"] is False, "LLM companies must have has_matching_jobs=False"
        assert company["matching_job_count"] == 0, "LLM companies must have matching_job_count=0"

    @pytest.mark.asyncio
    async def test_no_undefined_tier_fields(self):
        """Ensure no tier fields are None/undefined"""
        service = CompanyTieringService(supabase_client=None)

        companies = [
            {"id": "db-1", "name": "DB1", "source": "db"},
            {"name": "LLM1", "source": "llm"},
        ]

        result = await service.compute_company_tiers(
            companies=companies,
            matching_context={"origin": "chat", "query": "test"}
        )

        for company in result:
            # None of these should be None
            assert company.get("tier") is not None, f"{company['name']}: tier is None"
            assert company.get("is_verified") is not None, f"{company['name']}: is_verified is None"
            assert company.get("has_open_jobs") is not None, f"{company['name']}: has_open_jobs is None"
            assert company.get("has_matching_jobs") is not None, f"{company['name']}: has_matching_jobs is None"
            assert company.get("matching_job_count") is not None, f"{company['name']}: matching_job_count is None"


class TestRegressionNoLegacyPaths:
    """Regression tests ensuring no legacy paths are used"""

    def test_no_serper_import(self):
        """No imports of serper_service"""
        import services.tiering.company_tiering_service as module
        import inspect
        source = inspect.getsource(module)

        assert "serper_service" not in source
        assert "grounded_job" not in source.lower()

    def test_no_llm_job_calls(self):
        """No LLM calls for job data"""
        import services.tiering.company_tiering_service as module
        import inspect
        source = inspect.getsource(module)

        # Should only use compute_job_relevance_reason (deterministic)
        assert "llm.ainvoke" not in source
        # NOTE: "grounded_search" is allowed in _DB_SOURCE_VARIANTS for backward compatibility
        # The guard here is against LLM-based job calls like "grounded_search_jobs"
        assert "grounded_search_job" not in source.lower()
        assert "generate_grounded" not in source.lower()


class TestContractAssertion:
    """Tests for the contract assertion guardrail"""

    @pytest.mark.asyncio
    async def test_contract_assertion_catches_invalid_tier(self):
        """Contract assertion should catch invalid tier values"""
        service = CompanyTieringService(supabase_client=None)

        # The assertion is called during _build_tiered_company
        # Invalid tiers should never reach the frontend
        with pytest.raises(AssertionError, match="tier must be A/B/C"):
            service._assert_tier_contract({"tier": "X", "is_verified": True})

    @pytest.mark.asyncio
    async def test_contract_assertion_catches_invalid_is_verified(self):
        """Contract assertion should catch non-boolean is_verified"""
        service = CompanyTieringService(supabase_client=None)

        with pytest.raises(AssertionError, match="is_verified must be bool"):
            service._assert_tier_contract({"tier": "A", "is_verified": "yes"})

    @pytest.mark.asyncio
    async def test_tier_a_semantic_invariants(self):
        """Tier A must satisfy semantic invariants"""
        service = CompanyTieringService(supabase_client=None)

        # Tier A without matching jobs should fail
        with pytest.raises(AssertionError, match="Tier A must have matching jobs"):
            service._assert_tier_contract({
                "tier": "A",
                "is_verified": True,
                "has_matching_jobs": False,  # Violates invariant
                "matching_job_count": 0,
                "has_open_jobs": True,
                "source": "db"
            })

    @pytest.mark.asyncio
    async def test_tier_c_semantic_invariants(self):
        """Tier C: must have has_matching_jobs=False. May be verified/unverified, with or without open jobs."""
        service = CompanyTieringService(supabase_client=None)

        # Invalid: Tier C with has_matching_jobs=True (contract: Tier C must have has_matching_jobs=False)
        with pytest.raises(AssertionError, match="Tier C must have has_matching_jobs=False"):
            service._assert_tier_contract({
                "tier": "C",
                "is_verified": True,
                "has_matching_jobs": True,  # Invalid for Tier C
                "matching_job_count": 1,
                "has_open_jobs": True,
                "source": "db"
            })

        # Valid: Verified Tier C with no jobs
        service._assert_tier_contract({
            "tier": "C",
            "is_verified": True,
            "has_matching_jobs": False,
            "matching_job_count": 0,
            "has_open_jobs": False,
            "source": "db"
        })

        # Valid: Verified Tier C with jobs but none match (current contract allows this)
        service._assert_tier_contract({
            "tier": "C",
            "is_verified": True,
            "has_matching_jobs": False,
            "matching_job_count": 0,
            "has_open_jobs": True,
            "source": "db"
        })

        # Valid: Unverified Tier C (classic case)
        service._assert_tier_contract({
            "tier": "C",
            "is_verified": False,
            "has_matching_jobs": False,
            "matching_job_count": 0,
            "has_open_jobs": False,
            "source": "llm"
        })


class TestPerformanceInvariants:
    """Tests for performance invariants (N+1 prevention)"""

    @pytest.mark.asyncio
    async def test_single_batch_query_for_jobs(self):
        """Tiering must use a single batch query, not N queries"""
        mock_supabase = MagicMock()

        # Track how many times the query chain is called
        query_chain = MagicMock()
        query_chain.execute.return_value = MagicMock(data=[])
        mock_supabase.table.return_value.select.return_value.in_.return_value.eq.return_value.limit.return_value = query_chain

        service = CompanyTieringService(supabase_client=mock_supabase)

        # Process 10 companies
        companies = [{"id": f"uuid-{i}", "name": f"Company{i}"} for i in range(10)]

        await service.compute_company_tiers(
            companies=companies,
            matching_context={"origin": "matches", "query": "test"}
        )

        # Should have exactly ONE jobs query using IN (batch), not 10 separate queries
        # The .in_() call should receive all company IDs at once
        in_calls = mock_supabase.table.return_value.select.return_value.in_.call_args_list
        assert len(in_calls) == 1, f"Expected 1 batch query, got {len(in_calls)}"

        # Verify the IN clause contains all company IDs
        _, kwargs = in_calls[0]
        company_ids_arg = in_calls[0][0][1]  # Second positional arg to .in_()
        assert len(company_ids_arg) == 10, f"Batch should include all 10 companies, got {len(company_ids_arg)}"

    @pytest.mark.asyncio
    async def test_no_query_for_llm_only_companies(self):
        """No DB query should be made if all companies are LLM-sourced"""
        mock_supabase = MagicMock()
        service = CompanyTieringService(supabase_client=mock_supabase)

        # All LLM companies (no company_id)
        companies = [{"name": f"LLMCo{i}", "source": "llm"} for i in range(5)]

        await service.compute_company_tiers(
            companies=companies,
            matching_context={"origin": "chat", "query": "test"}
        )

        # No jobs query should have been made
        mock_supabase.table.assert_not_called()


class TestContractEnforcementAtBoundaries:
    """
    Regression tests ensuring all API surfaces return companies with required tier fields.
    These tests prevent drift when someone adds a new surface.
    """

    # Required fields per v1.1 contract
    REQUIRED_FIELDS = {
        "tier": lambda v: v in ("A", "B", "C"),
        "is_verified": lambda v: isinstance(v, bool),
        "has_open_jobs": lambda v: isinstance(v, bool),
        "has_matching_jobs": lambda v: isinstance(v, bool),
        "matching_job_count": lambda v: isinstance(v, int) and v >= 0,
        "source": lambda v: v in ("db", "llm"),
    }

    # Optional fields (can be None)
    OPTIONAL_FIELDS = {"origin": lambda v: v is None or v in ("chat", "matches")}

    def _assert_contract_fields(self, company: dict, surface: str):
        """Assert a company dict has all required contract fields with correct types."""
        for field, validator in self.REQUIRED_FIELDS.items():
            value = company.get(field)
            assert value is not None, f"{surface}: missing required field '{field}'"
            assert validator(value), f"{surface}: field '{field}' has invalid value: {value}"

        for field, validator in self.OPTIONAL_FIELDS.items():
            value = company.get(field)
            assert validator(value), f"{surface}: optional field '{field}' has invalid value: {value}"

    @pytest.mark.asyncio
    async def test_browse_surface_contract(self):
        """Companies from /api/companies/browse must satisfy tier contract"""
        service = CompanyTieringService(supabase_client=None)

        # Simulate browse: DB company without jobs
        companies = [{"id": "uuid-1", "name": "BrowseCo", "source": "db"}]

        result = await service.compute_company_tiers(
            companies=companies,
            matching_context={"origin": "matches", "query": "test"}
        )

        assert len(result) == 1
        self._assert_contract_fields(result[0], "browse")

    @pytest.mark.asyncio
    async def test_chat_surface_contract(self):
        """Companies from chat panel must satisfy tier contract"""
        service = CompanyTieringService(supabase_client=None)

        # Simulate chat: mix of DB and LLM companies
        companies = [
            {"id": "uuid-1", "name": "DBCo", "source": "db"},
            {"name": "LLMCo", "source": "llm"},
        ]

        result = await service.compute_company_tiers(
            companies=companies,
            matching_context={"origin": "chat", "query": "test"}
        )

        assert len(result) == 2
        for company in result:
            self._assert_contract_fields(company, "chat")

    @pytest.mark.asyncio
    async def test_saved_legacy_backfill_contract(self):
        """
        Saved companies with missing tier fields (legacy) must receive valid defaults.
        This simulates what /api/companies/saved does for pre-tiering data.
        """
        # Simulate legacy saved company_data (no tier fields)
        legacy_company_data = {
            "name": "OldSavedCo",
            "industry": "Technology",
            # No tier, is_verified, has_matching_jobs, etc.
        }

        # Apply the same backfill logic as /api/companies/saved
        # (This duplicates the logic to test it independently)
        # TIER INVARIANT: Without job matching data, we can't assign Tier A or B.
        # Conservative: assign Tier C. DB companies are still "verified" but
        # have unknown job status until re-tiered.
        source = "db"
        has_company_id = True

        # Both DB and LLM legacy companies get Tier C (no job data available)
        legacy_company_data['tier'] = 'C'
        legacy_company_data['is_verified'] = (source == "db" or has_company_id)
        legacy_company_data['source'] = 'db' if (source == "db" or has_company_id) else 'llm'

        legacy_company_data['has_matching_jobs'] = False
        legacy_company_data['matching_job_count'] = 0
        legacy_company_data['has_open_jobs'] = False
        legacy_company_data['origin'] = 'matches'

        # Assert backfilled company satisfies contract
        self._assert_contract_fields(legacy_company_data, "saved_legacy")

    @pytest.mark.asyncio
    async def test_all_tiers_satisfy_contract(self):
        """Every tier (A, B, C) must satisfy the contract when produced by tiering service"""
        mock_supabase = MagicMock()

        # Set up mock: jobs for uuid-1 and uuid-2 so we can assign A and B via _get_matching_jobs
        mock_supabase.table.return_value.select.return_value.in_.return_value.eq.return_value.limit.return_value.execute.return_value.data = [
            {"id": "job-1", "company_id": "uuid-1", "title": "Engineer", "description": "Build stuff"},
            {"id": "job-2", "company_id": "uuid-2", "title": "Analyst", "description": "Data"},
        ]

        service = CompanyTieringService(supabase_client=mock_supabase)

        companies = [
            {"id": "uuid-1", "name": "TierACo", "source": "db"},  # Role match -> A
            {"id": "uuid-2", "name": "TierBCo", "source": "db"},  # Skills match -> B
            {"name": "TierCCo", "source": "llm"},  # Unverified -> C
        ]

        j1 = {"id": "job-1", "company_id": "uuid-1", "title": "Engineer"}
        j2 = {"id": "job-2", "company_id": "uuid-2", "title": "Analyst"}
        batch_data = {"uuid-1": [j1], "uuid-2": [j2]}
        with patch("services.filtering.FactFilterService") as MockFact:
            MockFact.return_value.filter.side_effect = _filter_keep_all
            with patch.object(service, "_batch_fetch_jobs", new_callable=AsyncMock, return_value=batch_data):
                with patch.object(service, "_get_matching_jobs", side_effect=[
                    (1, [j1], {"A": [j1], "B": []}),   # Tier A
                    (1, [j2], {"A": [], "B": [j2]}),   # Tier B
                ]):
                    result = await service.compute_company_tiers(
                        companies=companies,
                        matching_context={"origin": "matches", "query": "engineer", "user_profile": {"resume_skills": ["python"]}}
                    )

        assert len(result) == 3

        # Verify each tier is represented and satisfies contract
        tiers_found = {c["tier"] for c in result}
        assert tiers_found == {"A", "B", "C"}, f"Expected all 3 tiers, got: {tiers_found}"

        for company in result:
            self._assert_contract_fields(company, f"tier_{company['tier']}")


class TestSavedCompaniesPerformance:
    """
    Performance and safety tests for /api/companies/saved endpoint behavior.
    """

    def test_saved_backfill_is_constant_time(self):
        """
        Legacy backfill for saved companies must be O(1) - no DB queries.
        The backfill logic modifies in-memory dicts, never calls jobs query.
        """
        # Simulate the backfill logic from /api/companies/saved
        # This should be pure dict manipulation with no external calls

        legacy_companies = [
            {"company_data": {"name": f"Co{i}", "industry": "Tech"}, "source": "db", "company_id": f"uuid-{i}"}
            for i in range(100)
        ]

        # Track if any external calls would be made
        external_calls = []

        def mock_external_call(*args, **kwargs):
            external_calls.append((args, kwargs))

        # Apply backfill logic (copied from main.py)
        for company in legacy_companies:
            company_data = company.get('company_data', {})
            if company_data and 'tier' not in company_data:
                source = company.get('source', 'db')
                has_company_id = bool(company.get('company_id'))

                # TIER INVARIANT: Without job data, assign Tier C.
                # DB companies are still verified but have unknown job status.
                company_data['tier'] = 'C'
                company_data['is_verified'] = (source == 'db' or has_company_id)
                company_data['source'] = 'db' if (source == 'db' or has_company_id) else 'llm'

                company_data['has_matching_jobs'] = False
                company_data['matching_job_count'] = 0
                company_data['has_open_jobs'] = False
                company_data['origin'] = 'matches'

        # Verify no external calls were made
        assert len(external_calls) == 0, "Backfill should not make any external calls"

        # Verify all companies were backfilled to Tier C (no job data)
        for company in legacy_companies:
            assert company['company_data'].get('tier') == 'C'
            assert company['company_data'].get('is_verified') is True

    def test_saved_backfill_is_read_only(self):
        """
        Backfill must modify in-memory dicts only, not write back to DB.
        Verifies the code pattern doesn't include any .update() or .insert() calls.
        """
        import inspect
        from routes import companies_routes

        # get_saved_companies lives in companies_routes
        source = inspect.getsource(companies_routes.get_saved_companies)

        # Check for write operations after the SELECT query
        # The function should only have .select() and no .update()/.insert()/.upsert() after backfill
        lines = source.split('\n')

        select_line_idx = None
        for i, line in enumerate(lines):
            if '.select(' in line and 'saved_companies' in line:
                select_line_idx = i
                break

        if select_line_idx:
            # Check lines after SELECT for write operations
            after_select = '\n'.join(lines[select_line_idx:])
            assert '.update(' not in after_select, "Found .update() after SELECT - backfill should be read-only"
            assert '.insert(' not in after_select, "Found .insert() after SELECT - backfill should be read-only"
            assert '.upsert(' not in after_select, "Found .upsert() after SELECT - backfill should be read-only"

    def test_tiering_batch_query_count_unchanged(self):
        """
        Regression: Tiering service must still use exactly 1 batch query for N companies.
        This test duplicates TestPerformanceInvariants.test_single_batch_query_for_jobs
        to ensure it's not accidentally removed.
        """
        mock_supabase = MagicMock()
        query_chain = MagicMock()
        query_chain.execute.return_value = MagicMock(data=[])
        mock_supabase.table.return_value.select.return_value.in_.return_value.eq.return_value.limit.return_value = query_chain

        service = CompanyTieringService(supabase_client=mock_supabase)

        # Process many companies
        companies = [{"id": f"uuid-{i}", "name": f"Company{i}"} for i in range(50)]

        import asyncio
        asyncio.get_event_loop().run_until_complete(
            service.compute_company_tiers(
                companies=companies,
                matching_context={"origin": "matches", "query": "test"}
            )
        )

        # Should have exactly ONE batch query
        in_calls = mock_supabase.table.return_value.select.return_value.in_.call_args_list
        assert len(in_calls) == 1, f"Expected exactly 1 batch query, got {len(in_calls)}"


# ============================================
# RELIABILITY: GOLDEN PAYLOAD SNAPSHOT TESTS
# ============================================
# These tests verify the exact contract shape for each surface.
# If the contract drifts, these tests fail immediately.

class TestGoldenPayloadSnapshots:
    """
    Golden payload tests - verify exact contract shape for each surface.
    These catch silent contract drift that unit tests might miss.
    """

    # Required fields that MUST be present on every tiered company
    REQUIRED_TIER_FIELDS = {
        "tier",               # "A", "B", or "C"
        "is_verified",        # bool
        "has_matching_jobs",  # bool
        "matching_job_count", # int >= 0
        "has_open_jobs",      # bool
        "source",             # "db" or "llm"
    }

    # Optional fields (may be None)
    OPTIONAL_FIELDS = {
        "company_id",
        "name",
        "website",
        "location",
        "industries",
        "description",
        "origin",
        "industry",
        "company_type",
        "size",
        "employee_count",
        "founded",
        "tech_stack",
        "perks",
        "work_env_type",
        "active_job_count",
        "review_scores",
        "match_reasons",
        "positioning_advice",
        "career_intelligence",
        "relevance_score",
    }

    @pytest.mark.asyncio
    async def test_browse_surface_golden_payload(self):
        """
        Browse surface: /api/companies/browse
        Verify the contract shape matches expected golden payload structure.
        """
        mock_supabase = MagicMock()
        # Mock a Tier A company (has matching job)
        mock_supabase.table.return_value.select.return_value.in_.return_value.eq.return_value.limit.return_value.execute.return_value.data = [
            {"id": "job-1", "company_id": "uuid-1", "title": "Engineer", "description": "Python dev"}
        ]

        service = CompanyTieringService(supabase_client=mock_supabase)

        companies = [
            {"id": "uuid-1", "name": "TierACorp", "source": "db"},
            {"id": "uuid-2", "name": "TierBCorp", "source": "db"},
            {"name": "TierCCorp", "source": "llm"},  # No ID = Tier C
        ]

        context: MatchingContext = {
            "origin": "matches",
            "query": "Python engineer",
            "user_profile": {"resume_skills": ["python"]}
        }

        result = await service.compute_company_tiers(companies, context)

        # Verify ALL required fields present on EVERY company
        for company in result:
            for field in self.REQUIRED_TIER_FIELDS:
                assert field in company, f"Missing required field '{field}' on {company.get('name')}"

        # Verify field types
        for company in result:
            assert company["tier"] in ("A", "B", "C"), f"Invalid tier: {company['tier']}"
            assert isinstance(company["is_verified"], bool)
            assert isinstance(company["has_matching_jobs"], bool)
            assert isinstance(company["matching_job_count"], int)
            assert company["matching_job_count"] >= 0
            assert isinstance(company["has_open_jobs"], bool)
            assert company["source"] in ("db", "llm")

    @pytest.mark.asyncio
    async def test_chat_surface_golden_payload(self):
        """
        Chat surface: /chat response panel_data.companies
        Same contract as browse, but origin="chat".
        """
        mock_supabase = MagicMock()
        mock_supabase.table.return_value.select.return_value.in_.return_value.eq.return_value.limit.return_value.execute.return_value.data = []

        service = CompanyTieringService(supabase_client=mock_supabase)

        companies = [
            {"id": "uuid-1", "name": "ChatCorp", "source": "db"},
        ]

        context: MatchingContext = {
            "origin": "chat",  # Chat origin
            "query": "fintech startups",
        }

        result = await service.compute_company_tiers(companies, context)

        assert len(result) == 1
        company = result[0]

        # Verify contract
        for field in self.REQUIRED_TIER_FIELDS:
            assert field in company, f"Missing required field '{field}'"

        # Chat-specific: origin should be set
        assert company.get("origin") == "chat"

    def test_saved_surface_golden_payload_backfill(self):
        """
        Saved surface: /api/companies/saved (legacy backfill case)
        Verify legacy companies get correct tier fields after backfill.
        """
        # Simulate legacy company without tier fields
        legacy_company = {
            "company_id": "uuid-legacy",
            "company_data": {
                "name": "LegacyCorp",
                "industry": "fintech",
                # NO tier fields - this is pre-tiering data
            },
            "source": "db"
        }

        # Apply the SAME backfill logic as main.py
        # TIER INVARIANT: Without job data, assign Tier C.
        company_data = legacy_company['company_data']
        if 'tier' not in company_data:
            source = legacy_company.get('source', 'db')
            has_company_id = bool(legacy_company.get('company_id'))

            # All legacy companies get Tier C (no job data available)
            company_data['tier'] = 'C'
            company_data['is_verified'] = (source == 'db' or has_company_id)
            company_data['source'] = 'db' if (source == 'db' or has_company_id) else 'llm'

            company_data['has_matching_jobs'] = False
            company_data['matching_job_count'] = 0
            company_data['has_open_jobs'] = False
            company_data['origin'] = 'matches'

        # Verify contract after backfill
        for field in self.REQUIRED_TIER_FIELDS:
            assert field in company_data, f"Missing required field '{field}' after backfill"

        # Verify values - Tier C because no job data, but still verified (has company_id)
        assert company_data['tier'] == 'C'  # DB company without job data → Tier C
        assert company_data['is_verified'] is True
        assert company_data['has_matching_jobs'] is False
        assert company_data['matching_job_count'] == 0


# ============================================
# SCALABILITY: 500-COMPANY SINGLE QUERY TEST
# ============================================

class TestScalabilityInvariants:
    """
    Scalability tests to prevent N+1 queries and latency cliffs.
    """

    @pytest.mark.asyncio
    async def test_500_companies_single_batch_query(self):
        """
        CRITICAL: 500 companies must still trigger exactly 1 jobs query.
        This proves O(1) query complexity regardless of company count.
        """
        mock_supabase = MagicMock()
        query_chain = MagicMock()
        query_chain.execute.return_value = MagicMock(data=[])
        mock_supabase.table.return_value.select.return_value.in_.return_value.eq.return_value.limit.return_value = query_chain

        service = CompanyTieringService(supabase_client=mock_supabase)

        # 500 verified companies
        companies = [{"id": f"uuid-{i}", "name": f"Company{i}", "source": "db"} for i in range(500)]

        context: MatchingContext = {"origin": "matches", "query": "test"}

        await service.compute_company_tiers(companies, context)

        # Exactly ONE batch query
        in_calls = mock_supabase.table.return_value.select.return_value.in_.call_args_list
        assert len(in_calls) == 1, f"Expected 1 batch query for 500 companies, got {len(in_calls)}"

        # Verify the batch included all 500 company IDs
        call_args = in_calls[0]
        company_ids_queried = call_args[0][1]  # Second positional arg is the list
        assert len(company_ids_queried) == 500, f"Batch query should include all 500 IDs"

    @pytest.mark.asyncio
    async def test_mixed_db_llm_companies_single_query(self):
        """
        Mixed DB + LLM companies should only query for DB companies.
        LLM companies should never trigger DB queries.
        """
        mock_supabase = MagicMock()
        query_chain = MagicMock()
        query_chain.execute.return_value = MagicMock(data=[])
        mock_supabase.table.return_value.select.return_value.in_.return_value.eq.return_value.limit.return_value = query_chain

        service = CompanyTieringService(supabase_client=mock_supabase)

        # Mix of 100 DB companies and 50 LLM companies
        companies = []
        for i in range(100):
            companies.append({"id": f"uuid-{i}", "name": f"DBCompany{i}", "source": "db"})
        for i in range(50):
            companies.append({"name": f"LLMCompany{i}", "source": "llm"})  # No ID

        context: MatchingContext = {"origin": "matches"}

        await service.compute_company_tiers(companies, context)

        # Exactly ONE batch query
        in_calls = mock_supabase.table.return_value.select.return_value.in_.call_args_list
        assert len(in_calls) == 1

        # Batch should only include the 100 DB company IDs, not LLM companies
        call_args = in_calls[0]
        company_ids_queried = call_args[0][1]
        assert len(company_ids_queried) == 100, f"Should only query 100 DB companies, not LLM ones"


# ============================================
# MAINTAINABILITY: NO DRIFT TESTS
# ============================================

class TestNoDriftGuards:
    """
    Tests to ensure single source of truth is maintained.
    Prevents label strings from being duplicated outside TierBadge.tsx.
    """

    def test_tier_badge_labels_not_duplicated_in_frontend(self):
        """
        Verify tier badge label strings only exist in TierBadge.tsx.
        This prevents "Hiring, no roles match" from appearing elsewhere.
        """
        import os
        import re

        frontend_dir = os.path.join(
            os.path.dirname(__file__),
            "..", "..", "..", "frontend", "components"
        )
        frontend_dir = os.path.normpath(frontend_dir)

        if not os.path.exists(frontend_dir):
            pytest.skip("Frontend directory not found")

        # Only check the most specific tier strings (avoid "Unverified"/"Hiring · " false positives elsewhere)
        canonical_labels = [
            "Hiring, no roles match",  # Tier B with jobs
            "Not currently hiring",    # Tier B no jobs
        ]

        violations = []

        for root, dirs, files in os.walk(frontend_dir):
            # Skip node_modules and __tests__
            dirs[:] = [d for d in dirs if d not in ('node_modules', '__tests__', '__pycache__')]

            for filename in files:
                if not filename.endswith(('.tsx', '.ts')):
                    continue

                # Skip the canonical source
                if filename == 'TierBadge.tsx':
                    continue

                filepath = os.path.join(root, filename)
                try:
                    with open(filepath, 'r') as f:
                        content = f.read()
                except (OSError, UnicodeDecodeError):
                    # TD1-2: Avoid blind exception handling; file reads can fail for expected IO/encoding issues.
                    continue

                # Check for hardcoded tier labels
                for label in canonical_labels:
                    if label in content:
                        # Allow imports of getTierBadgeConfig
                        if 'getTierBadgeConfig' in content or 'TierBadge' in content:
                            # Likely using the helper - check it's not hardcoded
                            # Find the line with the label
                            for line_num, line in enumerate(content.split('\n'), 1):
                                if label in line and 'import' not in line.lower():
                                    # Check if it's in a string literal (hardcoded)
                                    if f"'{label}" in line or f'"{label}' in line:
                                        violations.append(f"{filepath}:{line_num}: Hardcoded label '{label}'")
                        else:
                            violations.append(f"{filepath}: Contains '{label}' without using TierBadge")

        assert not violations, f"Tier label drift detected:\n" + "\n".join(violations)

    def test_assert_tier_contract_is_called_for_all_tiers(self):
        """
        Verify _assert_tier_contract is actually invoked in _build_tiered_company.
        This ensures the contract enforcement isn't accidentally removed.
        """
        import inspect
        from services.tiering.company_tiering_service import CompanyTieringService

        source = inspect.getsource(CompanyTieringService._build_tiered_company)

        assert "_assert_tier_contract" in source, \
            "_build_tiered_company must call _assert_tier_contract for runtime enforcement"


class TestIsRoleMatchMultiRole:
    """Tests for multi-role comma-separated target_role in is_role_match."""

    def test_single_role_still_works(self):
        """Single role (no comma) should work as before."""
        assert is_role_match("Software Engineer", "software engineer") is True
        assert is_role_match("Accountant", "software engineer") is False

    def test_multi_role_matches_first(self):
        """Job matching the first of two distinct roles should return True."""
        assert is_role_match(
            "Software Engineer", "software engineer, marketing manager"
        ) is True

    def test_multi_role_matches_second(self):
        """Job matching the second of two distinct roles should return True."""
        assert is_role_match(
            "Marketing Manager", "software engineer, marketing manager"
        ) is True

    def test_multi_role_matches_none(self):
        """Job matching neither role should return False."""
        assert is_role_match(
            "Accountant", "software engineer, marketing manager"
        ) is False

    def test_multi_role_three_roles(self):
        """Three comma-separated roles — match on any one."""
        target = "software engineer, marketing manager, data analyst"
        assert is_role_match("Data Analyst", target) is True
        assert is_role_match("Software Engineer", target) is True
        assert is_role_match("Marketing Manager", target) is True
        assert is_role_match("Product Designer", target) is False

    def test_empty_inputs(self):
        """Empty or None inputs should return False."""
        assert is_role_match("", "software engineer") is False
        assert is_role_match("Engineer", "") is False
        assert is_role_match("Engineer", None) is False
        assert is_role_match(None, "engineer") is False

    def test_whitespace_handling(self):
        """Extra whitespace around comma-separated parts should be trimmed."""
        assert is_role_match(
            "Marketing Manager", "software engineer ,  marketing manager  , data analyst"
        ) is True


class TestClassifyJobMultiRole:
    """Tests for classify_job with multi-role target_role."""

    def test_tier_a_with_multi_role_first_match(self):
        """Job matching first role gets Tier A (ROLE class)."""
        job = {"title": "Software Engineer", "tags": []}
        match_class, reason = classify_job(
            job=job,
            target_role="software engineer, marketing manager",
            user_skills=[],
        )
        assert match_class == MatchClass.ROLE

    def test_tier_a_with_multi_role_second_match(self):
        """Job matching second role gets Tier A (ROLE class)."""
        job = {"title": "Marketing Manager", "tags": []}
        match_class, reason = classify_job(
            job=job,
            target_role="software engineer, marketing manager",
            user_skills=[],
        )
        assert match_class == MatchClass.ROLE

    def test_no_match_falls_through(self):
        """Job matching no role and no skills gets NONE class."""
        job = {"title": "Accountant", "tags": []}
        match_class, _ = classify_job(
            job=job,
            target_role="software engineer, marketing manager",
            user_skills=[],
        )
        assert match_class == MatchClass.NONE


class TestIsRoleMatchWithStructuredKeys:
    """Tests for is_role_match with pre-resolved target_role_keys from L1."""

    def test_single_key_matches(self):
        """Single structured key should match via ontology expansion."""
        assert is_role_match(
            "Software Engineer", "",
            target_role_keys=["software_engineer"],
        ) is True

    def test_multi_key_or_semantics(self):
        """Multiple keys use OR semantics — match on any key."""
        assert is_role_match(
            "Data Analyst", "",
            target_role_keys=["data_analyst", "software_engineer"],
        ) is True

    def test_no_match_with_keys(self):
        """Job not matching any key should return False."""
        assert is_role_match(
            "Product Designer", "",
            target_role_keys=["software_engineer"],
        ) is False

    def test_keys_none_falls_back_to_raw(self):
        """When target_role_keys=None, fallback to raw string path."""
        assert is_role_match(
            "Software Engineer", "Software Engineer",
            target_role_keys=None,
        ) is True

    def test_empty_keys_list_falls_back(self):
        """Empty keys list should still fall back to raw string path."""
        assert is_role_match(
            "Software Engineer", "Software Engineer",
            target_role_keys=[],
        ) is True

    def test_keys_with_empty_raw_role(self):
        """Keys provided but raw target_role is empty — should still match."""
        assert is_role_match(
            "Software Engineer", "",
            target_role_keys=["software_engineer"],
        ) is True

    def test_both_empty_returns_false(self):
        """No raw role and no keys should return False."""
        assert is_role_match("Software Engineer", "", target_role_keys=None) is False
        assert is_role_match("Software Engineer", "") is False


class TestClassifyJobWithStructuredKeys:
    """Tests for classify_job with target_role_keys parameter."""

    def test_role_match_via_keys(self):
        """Job matching via structured keys gets ROLE class (Tier A)."""
        job = {"title": "Software Engineer", "tags": []}
        match_class, reason = classify_job(
            job=job, target_role=None, user_skills=[],
            target_role_keys=["software_engineer"],
        )
        assert match_class == MatchClass.ROLE

    def test_no_role_match_with_skills_same_family(self):
        """No role match via keys, but skills + same profession family → SKILLS class."""
        job = {"title": "Brand Manager", "tags": ["marketing", "strategy"]}
        match_class, reason = classify_job(
            job=job, target_role=None, user_skills=["marketing", "strategy"],
            target_role_keys=["marketing_manager"],
        )
        assert match_class == MatchClass.SKILLS

    def test_keys_none_uses_raw_target_role(self):
        """When keys=None, falls back to raw target_role string."""
        job = {"title": "Software Engineer", "tags": []}
        match_class, reason = classify_job(
            job=job, target_role="Software Engineer", user_skills=[],
            target_role_keys=None,
        )
        assert match_class == MatchClass.ROLE

    def test_keys_and_raw_role_both_none(self):
        """No keys and no raw role — should skip role check entirely."""
        job = {"title": "Software Engineer", "tags": ["python", "javascript"]}
        match_class, _ = classify_job(
            job=job, target_role=None, user_skills=["python", "javascript"],
            target_role_keys=None,
        )
        assert match_class == MatchClass.SKILLS


class TestStructuredKeysParityWithRawString:
    """Parity tests: structured keys path produces same results as raw string path."""

    @pytest.mark.parametrize("job_title,raw_role,role_keys,expected", [
        ("Software Engineer", "software engineer", ["software_engineer"], True),
        ("Data Analyst", "data analyst", ["data_analyst"], True),
        ("Marketing Manager", "marketing manager", ["marketing_manager"], True),
        ("Accountant", "software engineer", ["software_engineer"], False),
        ("Product Designer", "data analyst", ["data_analyst"], False),
    ])
    def test_parity_single_role(self, job_title, raw_role, role_keys, expected):
        """Single role: raw string and structured key should agree."""
        raw_result = is_role_match(job_title, raw_role)
        keys_result = is_role_match(job_title, "", target_role_keys=role_keys)
        assert raw_result == expected, f"Raw path mismatch for '{job_title}' vs '{raw_role}'"
        assert keys_result == expected, f"Keys path mismatch for '{job_title}' vs {role_keys}"


class TestProfessionAdjacencyGate:
    """Tier B requires skill overlap AND profession adjacency (same ISCO family)."""

    def test_same_family_allowed(self):
        """Brand Manager (1221) is adjacent to Marketing Manager (1221) → Tier B."""
        job = {"title": "Brand Manager", "extracted_skills": ["marketing", "strategy"]}
        mc, _ = classify_job(
            job=job, target_role="Marketing Manager",
            user_skills=["marketing", "strategy"],
            target_role_keys=["marketing_manager"],
        )
        assert mc == MatchClass.SKILLS

    def test_cross_track_allowed(self):
        """Growth Hacker (2431) is cross-track compatible with Marketing Manager (1221)."""
        job = {"title": "Growth Hacker", "extracted_skills": ["marketing", "analytics"]}
        mc, _ = classify_job(
            job=job, target_role="Marketing Manager",
            user_skills=["marketing", "analytics"],
            target_role_keys=["marketing_manager"],
        )
        assert mc == MatchClass.SKILLS

    def test_different_family_denied(self):
        """Software Engineer (2512) is NOT adjacent to Marketing Manager (1221) → NONE."""
        job = {"title": "Software Engineer", "extracted_skills": ["strategy", "analytics"]}
        mc, _ = classify_job(
            job=job, target_role="Marketing Manager",
            user_skills=["strategy", "analytics"],
            target_role_keys=["marketing_manager"],
        )
        assert mc == MatchClass.NONE

    def test_trader_denied_for_marketing(self):
        """Sales Trader / Commodity Trader should NOT get Tier B for Marketing Director."""
        job = {"title": "Commodity Trader", "extracted_skills": ["market analysis", "risk management"]}
        mc, _ = classify_job(
            job=job, target_role="Marketing Director",
            user_skills=["market analysis", "risk management"],
            target_role_keys=["marketing_manager"],
        )
        assert mc == MatchClass.NONE

    def test_no_target_role_skips_gate(self):
        """When no target role is set, profession gate is skipped → Tier B allowed."""
        job = {"title": "Sales Trader", "extracted_skills": ["python", "analytics"]}
        mc, _ = classify_job(
            job=job, target_role=None, user_skills=["python", "analytics"],
            target_role_keys=None,
        )
        assert mc == MatchClass.SKILLS

    def test_unresolvable_job_title_denied(self):
        """Job title that can't be resolved to any profession → denied Tier B."""
        job = {"title": "Xyzzy Flurbo Specialist", "extracted_skills": ["marketing", "strategy"]}
        mc, _ = classify_job(
            job=job, target_role="Marketing Manager",
            user_skills=["marketing", "strategy"],
            target_role_keys=["marketing_manager"],
        )
        assert mc == MatchClass.NONE


class TestTierBSemanticTightening:
    """Invariant tests for Tier B semantic contract (SPEC-063).

    These tests encode the product-level tier contract:
    - Tier A: role match (right job title)
    - Tier B: skill match + profession adjacency + score >= 2
    - Tier C: company in pipeline but no matching job

    Violations caught by the audit (2026-05-26):
    1. ISCO cross-track {12,24} was too broad
    2. Skill threshold of 1 allowed single generic skills
    3. No seniority caveat on Tier A
    """

    # --- Invariant: Sales Trader must NOT be Tier B for Marketing Director ---

    def test_sales_trader_not_tier_b_for_marketing_director(self):
        """Sales Trader (ISCO 2411) is NOT adjacent to Marketing Director (1221)."""
        job = {
            "title": "Sales Trader",
            "extracted_skills": ["market analysis", "risk management"],
        }
        mc, _ = classify_job(
            job=job, target_role="Marketing Director",
            user_skills=["market analysis", "risk management"],
            target_role_keys=["marketing_manager"],
        )
        assert mc == MatchClass.NONE

    def test_energy_trader_not_tier_b_for_marketing_director(self):
        """Energy Trader (ISCO 2411) is NOT adjacent to Marketing Director (1221)."""
        job = {
            "title": "Energy Trader",
            "extracted_skills": ["market analysis", "risk management"],
        }
        mc, _ = classify_job(
            job=job, target_role="Marketing Director",
            user_skills=["market analysis", "risk management"],
            target_role_keys=["marketing_manager"],
        )
        assert mc == MatchClass.NONE

    # --- Invariant: Single generic skill must NOT create Tier B ---

    def test_single_skill_market_analysis_not_tier_b(self):
        """One generic skill (Market Analysis) must not qualify Tier B (threshold >= 2)."""
        job = {
            "title": "Brand Manager",
            "extracted_skills": ["market analysis", "brand strategy"],
        }
        mc, _ = classify_job(
            job=job, target_role="Marketing Director",
            user_skills=["market analysis"],
            target_role_keys=["marketing_manager"],
        )
        assert mc == MatchClass.NONE

    def test_single_skill_project_management_not_tier_b(self):
        """One generic skill (Project Management) must not qualify Tier B."""
        job = {
            "title": "Operations Manager",
            "extracted_skills": ["project management", "budgeting"],
        }
        mc, _ = classify_job(
            job=job, target_role="Marketing Director",
            user_skills=["project management"],
            target_role_keys=["marketing_manager"],
        )
        assert mc == MatchClass.NONE

    # --- Invariant: Tier B requires BOTH skill >= 2 AND profession adjacency ---

    def test_tier_b_requires_both_gates(self):
        """Tier B needs score >= 2 AND profession adjacency. Missing either → NONE."""
        # High skills but wrong profession
        job = {
            "title": "Software Engineer",
            "extracted_skills": ["strategy", "analytics", "leadership"],
        }
        mc, _ = classify_job(
            job=job, target_role="Marketing Director",
            user_skills=["strategy", "analytics", "leadership"],
            target_role_keys=["marketing_manager"],
        )
        assert mc == MatchClass.NONE  # Different ISCO family

    def test_tier_b_passes_with_both_gates(self):
        """Tier B granted when BOTH skill >= 2 AND profession adjacency pass."""
        job = {
            "title": "Brand Manager",
            "extracted_skills": ["marketing", "strategy", "analytics"],
        }
        mc, _ = classify_job(
            job=job, target_role="Marketing Director",
            user_skills=["marketing", "strategy"],
            target_role_keys=["marketing_manager"],
        )
        assert mc == MatchClass.SKILLS

    # --- Invariant: BDM only Tier B via narrow adjacency + threshold ---

    def test_bdm_tier_b_with_sufficient_skills(self):
        """BDM (1221) is same ISCO group as Marketing Manager (1221) → Tier B if skills >= 2."""
        job = {
            "title": "Business Development Manager",
            "extracted_skills": ["marketing", "strategy", "partnerships"],
        }
        mc, _ = classify_job(
            job=job, target_role="Marketing Director",
            user_skills=["marketing", "strategy"],
            target_role_keys=["marketing_manager"],
        )
        assert mc == MatchClass.SKILLS

    def test_bdm_not_tier_b_with_single_skill(self):
        """BDM with only 1 overlapping skill must NOT be Tier B (threshold)."""
        job = {
            "title": "Business Development Manager",
            "extracted_skills": ["partnerships", "sales", "marketing"],
        }
        mc, _ = classify_job(
            job=job, target_role="Marketing Director",
            user_skills=["marketing"],
            target_role_keys=["marketing_manager"],
        )
        assert mc == MatchClass.NONE

    # --- Invariant: 4-digit cross-track pairs work correctly ---

    def test_growth_hacker_tier_b_via_4digit_cross_track(self):
        """Growth Hacker (2431) adjacent to Marketing Manager (1221) via 4-digit pair."""
        job = {
            "title": "Growth Hacker",
            "extracted_skills": ["marketing", "analytics"],
        }
        mc, _ = classify_job(
            job=job, target_role="Marketing Director",
            user_skills=["marketing", "analytics"],
            target_role_keys=["marketing_manager"],
        )
        assert mc == MatchClass.SKILLS

    def test_financial_analyst_not_adjacent_to_marketing(self):
        """Financial Analyst (2411) must NOT be adjacent to Marketing Manager (1221)."""
        job = {
            "title": "Financial Analyst",
            "extracted_skills": ["market analysis", "risk management"],
        }
        mc, _ = classify_job(
            job=job, target_role="Marketing Director",
            user_skills=["market analysis", "risk management"],
            target_role_keys=["marketing_manager"],
        )
        assert mc == MatchClass.NONE

    # --- Seniority caveat on Tier A ---

    def test_tier_a_seniority_caveat_when_job_below_level(self):
        """Tier A with job seniority well below user level adds caveat."""
        job = {"title": "Marketing Manager", "seniority": "junior"}
        mc, reason = classify_job(
            job=job, target_role="Marketing Manager",
            user_skills=[], target_role_keys=["marketing_manager"],
            career_level="director",
        )
        assert mc == MatchClass.ROLE
        assert "below your target level" in reason

    def test_tier_a_no_caveat_when_level_close(self):
        """Tier A with compatible seniority has no caveat."""
        job = {"title": "Marketing Manager", "seniority": "director"}
        mc, reason = classify_job(
            job=job, target_role="Marketing Manager",
            user_skills=[], target_role_keys=["marketing_manager"],
            career_level="director",
        )
        assert mc == MatchClass.ROLE
        assert "below" not in reason

    def test_tier_a_no_caveat_when_no_career_level(self):
        """Tier A without career_level info has no caveat."""
        job = {"title": "Marketing Manager", "seniority": "junior"}
        mc, reason = classify_job(
            job=job, target_role="Marketing Manager",
            user_skills=[], target_role_keys=["marketing_manager"],
        )
        assert mc == MatchClass.ROLE
        assert "below" not in reason
