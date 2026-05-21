"""
Tests for Layer 2 retrieve() — 5-channel semantic retrieval from NormalizedContext.

Covers: _build_role_terms, _build_industry_terms, _channel_a/b/c/d_lmr/e_skills,
_dedupe_by_id, _batch_fetch_jobs, retrieve (parallel execution, dedup, blacklist,
job attachment, graceful failure, empty).
"""

import pytest
from unittest.mock import MagicMock, patch, AsyncMock

from services.search.normalized_context import (
    FieldSource,
    NormalizedContext,
    TaggedField,
)
from services.search.retriever import (
    _apply_common_filters,
    _apply_job_query_filters,
    _build_role_terms,
    _build_industry_terms,
    _channel_a_role,
    _channel_b_industry,
    _channel_c_geography,
    _channel_d_lmr,
    _channel_e_skills,
    _batch_fetch_jobs,
    _dedupe_by_id,
    _fetch_blacklist,
    _is_non_geographic_location,
    _sanitize_ilike,
    retrieve,
)


# ── helpers ────────────────────────────────────────────────────────

def _ctx(**overrides) -> NormalizedContext:
    """Build a minimal NormalizedContext with overrides."""
    defaults = {
        "thread_id": "test",
        "mode": "chat",
    }
    defaults.update(overrides)
    return NormalizedContext(**defaults)


def _tagged(value, source=FieldSource.EXPLICIT):
    return TaggedField(value=value, source=source)


def _mock_client(tables=None):
    """
    Create a mock Supabase client.
    tables: dict of table_name -> list of dicts (query results).
    """
    tables = tables or {}
    client = MagicMock()

    def table_factory(table_name):
        mock_table = MagicMock()
        data = tables.get(table_name, [])

        # Chain all query methods to return self
        for method in ("select", "eq", "ilike", "overlaps", "or_", "in_", "limit", "range", "gte"):
            getattr(mock_table, method).return_value = mock_table

        # Handle not_ (attribute-style access in PostgREST)
        not_mock = MagicMock()
        for method in ("ilike", "eq"):
            getattr(not_mock, method).return_value = mock_table
        mock_table.not_ = not_mock

        # Execute returns mock result with data
        mock_result = MagicMock()
        mock_result.data = data
        mock_table.execute.return_value = mock_result
        return mock_table

    client.table.side_effect = table_factory
    return client


# ── _is_non_geographic_location ───────────────────────────────────

class TestIsNonGeographicLocation:
    @pytest.mark.parametrize("loc", [
        "Flexible", "flexible", "Hybrid", "Remote", "remote",
        "onsite", "on-site", "on site",
    ])
    def test_bare_work_modes(self, loc):
        assert _is_non_geographic_location(loc) is True

    @pytest.mark.parametrize("loc", [
        "Open to remote or on-site",
        "Open to on-site, remote, or hybrid",
        "Open to various locations or Remote",
        "Flexible, open to travel",
    ])
    def test_phrases_with_open_to(self, loc):
        assert _is_non_geographic_location(loc) is True

    @pytest.mark.parametrize("loc", [
        "Netherlands", "Amsterdam", "Hyderabad", "London",
        "Bangalore, India", "Finland and Netherlands",
    ])
    def test_real_locations(self, loc):
        assert _is_non_geographic_location(loc) is False


# ── _sanitize_ilike ────────────────────────────────────────────────

class TestSanitizeIlike:
    def test_strips_special_chars(self):
        assert _sanitize_ilike("hello%world(foo),bar") == "helloworldfoobar"

    def test_empty_returns_empty(self):
        assert _sanitize_ilike("") == ""

    def test_clean_passthrough(self):
        assert _sanitize_ilike("Software Engineer") == "Software Engineer"


# ── _build_role_terms ────────────────────────────────────────────

class TestBuildRoleTerms:
    @patch("services.search.retriever.expand_for_search", return_value=("Product Manager", "Product Owner"))
    def test_raw_plus_expansion(self, mock_expand):
        ctx = _ctx(raw_role="PM", normalized_keys={"target_role": "product_managers"})
        terms = _build_role_terms(ctx)
        # PM is < 4 chars but comes from raw_role (no length filter there)
        assert "PM" in terms
        assert "Product Manager" in terms
        assert "Product Owner" in terms

    def test_empty_context(self):
        ctx = _ctx()
        assert _build_role_terms(ctx) == []

    @patch("services.search.retriever.expand_for_search", return_value=())
    def test_raw_only(self, _):
        ctx = _ctx(raw_role="Engineer")
        terms = _build_role_terms(ctx)
        assert "Engineer" in terms


# ── _build_industry_terms ─────────────────────────────────────────

class TestBuildIndustryTerms:
    @patch("services.search.retriever.expand_for_search", return_value=())
    def test_empty_context(self, _):
        ctx = _ctx()
        assert _build_industry_terms(ctx) == []

    @patch("services.search.retriever.expand_for_search", return_value=())
    def test_raw_industry(self, _):
        ctx = _ctx(raw_industry="fintech")
        terms = _build_industry_terms(ctx)
        assert "fintech" in terms

    @patch("services.search.retriever.expand_for_search", return_value=("Financial Services", "Banking"))
    def test_with_expansion(self, mock_expand):
        ctx = _ctx(raw_industry="finance", normalized_keys={"target_industry": "finance_insurance"})
        terms = _build_industry_terms(ctx)
        assert "finance" in terms
        assert "Financial Services" in terms

    @patch("services.search.retriever.expand_for_search", return_value=())
    def test_dedup_raw_and_canonical(self, _):
        ctx = _ctx(raw_industry="Finance", industry=_tagged("Finance"))
        terms = _build_industry_terms(ctx)
        assert terms.count("Finance") == 1

    @patch("services.search.retriever.expand_for_search", return_value=())
    def test_cap_respected(self, _):
        ctx = _ctx(raw_industry="a,b,c,d,e,f,g,h,i,j")
        terms = _build_industry_terms(ctx, cap=3)
        assert len(terms) == 3


# ── _dedupe_by_id ─────────────────────────────────────────────────

class TestDedupeById:
    def test_basic_dedup(self):
        companies = [
            {"id": "1", "name": "A"},
            {"id": "2", "name": "B"},
            {"id": "1", "name": "A duplicate"},
        ]
        result = _dedupe_by_id(companies)
        assert len(result) == 2
        assert result[0]["name"] == "A"

    def test_preserves_first(self):
        companies = [
            {"id": "1", "name": "First"},
            {"id": "1", "name": "Second"},
        ]
        result = _dedupe_by_id(companies)
        assert result[0]["name"] == "First"

    def test_empty_list(self):
        assert _dedupe_by_id([]) == []

    def test_no_id_skipped(self):
        companies = [{"name": "No ID"}, {"id": "1", "name": "Has ID"}]
        result = _dedupe_by_id(companies)
        assert len(result) == 1
        assert result[0]["name"] == "Has ID"

    def test_company_id_fallback(self):
        companies = [
            {"company_id": "c1", "name": "A"},
            {"company_id": "c1", "name": "B"},
        ]
        result = _dedupe_by_id(companies)
        assert len(result) == 1


# ── _channel_a_role ─────────────────────────────────────────────

class TestChannelARole:
    @pytest.mark.asyncio
    async def test_no_terms_returns_empty(self):
        client = _mock_client()
        result = await _channel_a_role(client, [], 100, "test")
        assert result == []

    @pytest.mark.asyncio
    async def test_match(self):
        client = MagicMock()
        jobs_table = MagicMock()
        companies_table = MagicMock()

        for m in ("select", "eq", "ilike", "or_", "in_", "limit", "gte"):
            getattr(jobs_table, m).return_value = jobs_table
            getattr(companies_table, m).return_value = companies_table
        not_mock_j = MagicMock()
        not_mock_j.ilike.return_value = jobs_table
        jobs_table.not_ = not_mock_j

        jobs_result = MagicMock()
        jobs_result.data = [{"company_id": "c1"}, {"company_id": "c2"}]
        jobs_table.execute = AsyncMock(return_value=jobs_result)

        companies_result = MagicMock()
        companies_result.data = [{"id": "c1", "name": "TechCo"}, {"id": "c2", "name": "EngCo"}]
        companies_table.execute = AsyncMock(return_value=companies_result)

        def table_switch(name):
            return jobs_table if name == "jobs" else companies_table
        client.table.side_effect = table_switch

        result = await _channel_a_role(client, ["Engineer", "Software Developer"], 100, "test")
        assert len(result) == 2

    @pytest.mark.asyncio
    async def test_no_jobs_returns_empty(self):
        client = _async_mock_client({"jobs": [], "companies": []})
        result = await _channel_a_role(client, ["Engineer"], 100, "test")
        assert result == []


# ── _channel_b_industry ──────────────────────────────────────────

class TestChannelBIndustry:
    @pytest.mark.asyncio
    async def test_no_terms_returns_empty(self):
        client = _mock_client()
        result = await _channel_b_industry(client, [], None, None, 100, "test")
        assert result == []

    @pytest.mark.asyncio
    async def test_match_with_jobs(self):
        client = MagicMock()
        companies_table = MagicMock()
        jobs_table = MagicMock()

        for m in ("select", "eq", "ilike", "or_", "in_", "limit", "gte"):
            getattr(companies_table, m).return_value = companies_table
            getattr(jobs_table, m).return_value = jobs_table
        not_mock = MagicMock()
        not_mock.ilike.return_value = companies_table
        companies_table.not_ = not_mock

        companies_result = MagicMock()
        companies_result.data = [{"id": "c1", "name": "Finco", "industry": "Finance"}]
        companies_table.execute = AsyncMock(return_value=companies_result)

        jobs_result = MagicMock()
        jobs_result.data = [{"company_id": "c1"}]
        jobs_table.execute = AsyncMock(return_value=jobs_result)

        def table_switch(name):
            return jobs_table if name == "jobs" else companies_table
        client.table.side_effect = table_switch

        result = await _channel_b_industry(client, ["Finance"], None, None, 100, "test")
        assert len(result) == 1


# ── _channel_c_geography ─────────────────────────────────────────

class TestChannelCGeography:
    @pytest.mark.asyncio
    async def test_no_location_returns_empty(self):
        client = _mock_client()
        result = await _channel_c_geography(client, "", None, 100, "test")
        assert result == []

    @pytest.mark.asyncio
    @patch("services.search.retriever._build_location_or_clause", return_value="location.ilike.%Amsterdam%")
    async def test_location_match(self, _):
        client = MagicMock()
        companies_table = MagicMock()
        jobs_table = MagicMock()

        for m in ("select", "eq", "ilike", "or_", "in_", "limit", "gte"):
            getattr(companies_table, m).return_value = companies_table
            getattr(jobs_table, m).return_value = jobs_table

        companies_result = MagicMock()
        companies_result.data = [{"id": "c1", "name": "NL Corp", "location": "Amsterdam"}]
        companies_table.execute = AsyncMock(return_value=companies_result)

        jobs_result = MagicMock()
        jobs_result.data = [{"company_id": "c1"}]
        jobs_table.execute = AsyncMock(return_value=jobs_result)

        def table_switch(name):
            return jobs_table if name == "jobs" else companies_table
        client.table.side_effect = table_switch

        result = await _channel_c_geography(client, "Amsterdam", None, 100, "test")
        assert len(result) == 1


# ── _channel_d_lmr ──────────────────────────────────────────────

class TestChannelDLmr:
    @pytest.mark.asyncio
    async def test_no_lmr_industries_returns_empty(self):
        client = _async_mock_client()
        result = await _channel_d_lmr(client, [], 100, "test")
        assert result == []

    @pytest.mark.asyncio
    @patch("services.search.retriever.expand_for_search", return_value=())
    async def test_match(self, _):
        client = MagicMock()
        companies_table = MagicMock()
        for m in ("select", "eq", "ilike", "or_", "in_", "limit", "gte"):
            getattr(companies_table, m).return_value = companies_table
        companies_result = MagicMock()
        companies_result.data = [
            {"id": "c1", "name": "FinCo", "industry": "Financial Technology"},
        ]
        companies_table.execute = AsyncMock(return_value=companies_result)
        client.table.side_effect = lambda name: companies_table

        result = await _channel_d_lmr(client, ["Financial Technology"], 100, "test")
        assert len(result) == 1
        assert result[0]["name"] == "FinCo"

    @pytest.mark.asyncio
    @patch("services.search.retriever.expand_for_search", return_value=())
    async def test_multiple_industries_get_separate_queries(self, _):
        """Each LMR industry fires its own query so no single industry dominates."""
        call_count = 0
        client = MagicMock()
        companies_table = MagicMock()
        for m in ("select", "eq", "ilike", "or_", "in_", "limit", "gte"):
            getattr(companies_table, m).return_value = companies_table

        async def _execute():
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                return MagicMock(data=[{"id": "c1", "name": "TechCo", "industry": "Software"}])
            elif call_count == 2:
                return MagicMock(data=[{"id": "c2", "name": "MfgCo", "industry": "Manufacturing"}])
            return MagicMock(data=[{"id": "c3", "name": "FinCo", "industry": "Financial"}])

        companies_table.execute = _execute
        client.table.side_effect = lambda name: companies_table

        result = await _channel_d_lmr(
            client, ["Technology", "Manufacturing", "Finance"], 200, "test",
        )
        assert call_count == 3, f"Expected 3 queries (one per industry), got {call_count}"
        assert len(result) == 3
        names = {c["name"] for c in result}
        assert names == {"TechCo", "MfgCo", "FinCo"}

    @pytest.mark.asyncio
    @patch("services.search.retriever.expand_for_search", return_value=())
    async def test_deduplicates_across_industries(self, _):
        """Same company from two LMR industries is only returned once."""
        client = MagicMock()
        companies_table = MagicMock()
        for m in ("select", "eq", "ilike", "or_", "in_", "limit", "gte"):
            getattr(companies_table, m).return_value = companies_table
        shared = {"id": "c1", "name": "SharedCo", "industry": "Mixed"}
        companies_table.execute = AsyncMock(return_value=MagicMock(data=[shared]))
        client.table.side_effect = lambda name: companies_table

        result = await _channel_d_lmr(client, ["Tech", "Finance"], 200, "test")
        assert len(result) == 1


# ── _channel_e_skills ─────────────────────────────────────────

class TestChannelESkills:
    @pytest.mark.asyncio
    async def test_no_skills_returns_empty(self):
        client = _async_mock_client()
        result = await _channel_e_skills(client, [], 100, "test")
        assert result == []

    @pytest.mark.asyncio
    @patch("core.ontology_cache.get_ontology_cache", return_value=None)
    async def test_match(self, _):
        client = MagicMock()
        jobs_table = MagicMock()
        companies_table = MagicMock()

        for m in ("select", "eq", "ilike", "or_", "in_", "limit", "gte", "overlaps"):
            getattr(jobs_table, m).return_value = jobs_table
            getattr(companies_table, m).return_value = companies_table

        jobs_result = MagicMock()
        jobs_result.data = [{"company_id": "c1"}, {"company_id": "c2"}]
        jobs_table.execute = AsyncMock(return_value=jobs_result)

        companies_result = MagicMock()
        companies_result.data = [
            {"id": "c1", "name": "SkillsCo"},
            {"id": "c2", "name": "TalentCo"},
        ]
        companies_table.execute = AsyncMock(return_value=companies_result)

        def table_switch(name):
            return jobs_table if name == "jobs" else companies_table
        client.table.side_effect = table_switch

        result = await _channel_e_skills(client, ["Python", "React"], 100, "test")
        assert len(result) == 2



# ── _fetch_blacklist ──────────────────────────────────────────────

def _async_mock_client(tables=None):
    """Like _mock_client but execute() returns an awaitable."""
    tables = tables or {}
    client = MagicMock()

    def table_factory(table_name):
        mock_table = MagicMock()
        data = tables.get(table_name, [])
        for method in ("select", "eq", "ilike", "overlaps", "or_", "in_", "limit", "range", "gte"):
            getattr(mock_table, method).return_value = mock_table
        not_mock = MagicMock()
        for method in ("ilike", "eq"):
            getattr(not_mock, method).return_value = mock_table
        mock_table.not_ = not_mock
        mock_result = MagicMock()
        mock_result.data = data
        mock_table.execute = AsyncMock(return_value=mock_result)
        return mock_table

    client.table.side_effect = table_factory
    return client


class TestFetchBlacklist:
    @pytest.mark.asyncio
    async def test_returns_ids(self):
        client = _async_mock_client({"company_blacklist": [
            {"company_id": "bad1"},
            {"company_id": "bad2"},
        ]})
        result = await _fetch_blacklist(client, "test")
        assert result == {"bad1", "bad2"}

    @pytest.mark.asyncio
    async def test_empty_blacklist(self):
        client = _async_mock_client({"company_blacklist": []})
        result = await _fetch_blacklist(client, "test")
        assert result == set()

    @pytest.mark.asyncio
    async def test_error_returns_empty(self):
        client = MagicMock()
        client.table.side_effect = ValueError("DB error")
        result = await _fetch_blacklist(client, "test")
        assert result == set()


# ── retrieve (integration) ────────────────────────────────────────

class TestRetrieve:
    """Integration tests for retrieve() — 5 channels + batch job fetch."""

    _CHANNEL_PATCHES = [
        "services.search.retriever._fetch_blacklist",
        "services.search.retriever._channel_e_skills",
        "services.search.retriever._channel_d_lmr",
        "services.search.retriever._channel_c_geography",
        "services.search.retriever._channel_b_industry",
        "services.search.retriever._channel_a_role",
        "services.search.retriever._batch_fetch_jobs",
        "services.search.retriever.get_supabase_client",
    ]

    @pytest.mark.asyncio
    @patch("services.search.retriever.get_supabase_client")
    @patch("services.search.retriever._batch_fetch_jobs", new_callable=AsyncMock, return_value={})
    @patch("services.search.retriever._channel_a_role", new_callable=AsyncMock, return_value=[
        {"id": "c1", "name": "Alpha"},
    ])
    @patch("services.search.retriever._channel_b_industry", new_callable=AsyncMock, return_value=[
        {"id": "c2", "name": "Beta"},
    ])
    @patch("services.search.retriever._channel_c_geography", new_callable=AsyncMock, return_value=[
        {"id": "c1", "name": "Alpha dupe"},
        {"id": "c3", "name": "Gamma"},
    ])
    @patch("services.search.retriever._channel_d_lmr", new_callable=AsyncMock, return_value=[
        {"id": "c4", "name": "Delta"},
    ])
    @patch("services.search.retriever._channel_e_skills", new_callable=AsyncMock, return_value=[
        {"id": "c5", "name": "Epsilon"},
    ])
    @patch("services.search.retriever._fetch_blacklist", new_callable=AsyncMock, return_value=set())
    async def test_parallel_dedup(self, mock_bl, mock_e, mock_d, mock_c, mock_b, mock_a, mock_batch, mock_client):
        mock_client.return_value = (MagicMock(), None)
        ctx = _ctx(
            normalized_keys={"target_industry": "it"},
            raw_industry="Tech",
            raw_role="Engineer",
        )
        result = await retrieve(ctx, limit=200)
        ids = [c["id"] for c in result]
        assert ids.count("c1") == 1
        assert "c2" in ids
        assert "c3" in ids
        assert "c4" in ids
        assert "c5" in ids
        assert len(result) == 5

    @pytest.mark.asyncio
    @patch("services.search.retriever.get_supabase_client")
    @patch("services.search.retriever._batch_fetch_jobs", new_callable=AsyncMock, return_value={})
    @patch("services.search.retriever._channel_a_role", new_callable=AsyncMock, return_value=[
        {"id": "c1", "name": "Good"},
    ])
    @patch("services.search.retriever._channel_b_industry", new_callable=AsyncMock, return_value=[
        {"id": "bad1", "name": "Blocked"},
    ])
    @patch("services.search.retriever._channel_c_geography", new_callable=AsyncMock, return_value=[])
    @patch("services.search.retriever._channel_d_lmr", new_callable=AsyncMock, return_value=[])
    @patch("services.search.retriever._channel_e_skills", new_callable=AsyncMock, return_value=[])
    @patch("services.search.retriever._fetch_blacklist", new_callable=AsyncMock, return_value={"bad1"})
    async def test_blacklist_exclusion(self, mock_bl, mock_e, mock_d, mock_c, mock_b, mock_a, mock_batch, mock_client):
        mock_client.return_value = (MagicMock(), None)
        ctx = _ctx(raw_industry="Tech")
        result = await retrieve(ctx, limit=200)
        ids = [c["id"] for c in result]
        assert "bad1" not in ids
        assert "c1" in ids

    @pytest.mark.asyncio
    @patch("services.search.retriever.get_supabase_client")
    @patch("services.search.retriever._batch_fetch_jobs", new_callable=AsyncMock, return_value={})
    @patch("services.search.retriever._channel_a_role", new_callable=AsyncMock, side_effect=ValueError("boom"))
    @patch("services.search.retriever._channel_b_industry", new_callable=AsyncMock, return_value=[
        {"id": "c1", "name": "Survivor"},
    ])
    @patch("services.search.retriever._channel_c_geography", new_callable=AsyncMock, return_value=[])
    @patch("services.search.retriever._channel_d_lmr", new_callable=AsyncMock, return_value=[])
    @patch("services.search.retriever._channel_e_skills", new_callable=AsyncMock, return_value=[])
    @patch("services.search.retriever._fetch_blacklist", new_callable=AsyncMock, return_value=set())
    async def test_channel_failure_graceful(self, mock_bl, mock_e, mock_d, mock_c, mock_b, mock_a, mock_batch, mock_client):
        mock_client.return_value = (MagicMock(), None)
        ctx = _ctx(raw_industry="Tech")
        result = await retrieve(ctx, limit=200)
        assert len(result) == 1
        assert result[0]["name"] == "Survivor"

    @pytest.mark.asyncio
    @patch("services.search.retriever.get_supabase_client")
    @patch("services.search.retriever._batch_fetch_jobs", new_callable=AsyncMock, return_value={})
    @patch("services.search.retriever._channel_a_role", new_callable=AsyncMock, return_value=[])
    @patch("services.search.retriever._channel_b_industry", new_callable=AsyncMock, return_value=[])
    @patch("services.search.retriever._channel_c_geography", new_callable=AsyncMock, return_value=[])
    @patch("services.search.retriever._channel_d_lmr", new_callable=AsyncMock, return_value=[])
    @patch("services.search.retriever._channel_e_skills", new_callable=AsyncMock, return_value=[])
    @patch("services.search.retriever._fetch_blacklist", new_callable=AsyncMock, return_value=set())
    async def test_empty_context_returns_empty(self, mock_bl, mock_e, mock_d, mock_c, mock_b, mock_a, mock_batch, mock_client):
        mock_client.return_value = (MagicMock(), None)
        ctx = _ctx()
        result = await retrieve(ctx, limit=200)
        assert result == []

    @pytest.mark.asyncio
    @patch("services.search.retriever.get_supabase_client")
    @patch("services.search.retriever._batch_fetch_jobs", new_callable=AsyncMock, return_value={})
    @patch("services.search.retriever._channel_a_role", new_callable=AsyncMock, return_value=[
        {"id": f"c{i}", "name": f"Company{i}"} for i in range(10)
    ])
    @patch("services.search.retriever._channel_b_industry", new_callable=AsyncMock, return_value=[])
    @patch("services.search.retriever._channel_c_geography", new_callable=AsyncMock, return_value=[])
    @patch("services.search.retriever._channel_d_lmr", new_callable=AsyncMock, return_value=[])
    @patch("services.search.retriever._channel_e_skills", new_callable=AsyncMock, return_value=[])
    @patch("services.search.retriever._fetch_blacklist", new_callable=AsyncMock, return_value=set())
    async def test_limit_applied(self, mock_bl, mock_e, mock_d, mock_c, mock_b, mock_a, mock_batch, mock_client):
        mock_client.return_value = (MagicMock(), None)
        ctx = _ctx(normalized_keys={"target_industry": "it"})
        result = await retrieve(ctx, limit=5)
        assert len(result) == 5

    @pytest.mark.asyncio
    @patch("services.search.retriever.get_supabase_client")
    async def test_no_supabase_returns_empty(self, mock_client):
        mock_client.return_value = (None, "Connection refused")
        ctx = _ctx()
        result = await retrieve(ctx, limit=200)
        assert result == []

    @pytest.mark.asyncio
    @patch("services.search.retriever.get_supabase_client")
    @patch("services.search.retriever._batch_fetch_jobs", new_callable=AsyncMock, return_value={
        "c1": [{"id": "j1", "company_id": "c1", "title": "SWE", "last_seen_at": "2026-05-20"}],
    })
    @patch("services.search.retriever._channel_a_role", new_callable=AsyncMock, return_value=[
        {"id": "c1", "name": "Alpha"},
    ])
    @patch("services.search.retriever._channel_b_industry", new_callable=AsyncMock, return_value=[])
    @patch("services.search.retriever._channel_c_geography", new_callable=AsyncMock, return_value=[])
    @patch("services.search.retriever._channel_d_lmr", new_callable=AsyncMock, return_value=[])
    @patch("services.search.retriever._channel_e_skills", new_callable=AsyncMock, return_value=[])
    @patch("services.search.retriever._fetch_blacklist", new_callable=AsyncMock, return_value=set())
    async def test_jobs_attached(self, mock_bl, mock_e, mock_d, mock_c, mock_b, mock_a, mock_batch, mock_client):
        """Phase 4: companies get _jobs, _open_job_count, _most_recent_job_seen_at."""
        mock_client.return_value = (MagicMock(), None)
        ctx = _ctx(raw_role="Engineer")
        result = await retrieve(ctx, limit=200)
        assert len(result) == 1
        company = result[0]
        assert len(company["_jobs"]) == 1
        assert company["_open_job_count"] == 1
        assert company["_most_recent_job_seen_at"] == "2026-05-20"

    @pytest.mark.asyncio
    @patch("services.search.retriever.get_supabase_client")
    @patch("services.search.retriever._batch_fetch_jobs", new_callable=AsyncMock, return_value={})
    @patch("services.search.retriever._channel_a_role", new_callable=AsyncMock, return_value=[
        {"id": "c1", "name": "NoJobs"},
    ])
    @patch("services.search.retriever._channel_b_industry", new_callable=AsyncMock, return_value=[])
    @patch("services.search.retriever._channel_c_geography", new_callable=AsyncMock, return_value=[])
    @patch("services.search.retriever._channel_d_lmr", new_callable=AsyncMock, return_value=[])
    @patch("services.search.retriever._channel_e_skills", new_callable=AsyncMock, return_value=[])
    @patch("services.search.retriever._fetch_blacklist", new_callable=AsyncMock, return_value=set())
    async def test_no_jobs_still_returned(self, mock_bl, mock_e, mock_d, mock_c, mock_b, mock_a, mock_batch, mock_client):
        """Companies with no jobs still returned (potential Watchlist)."""
        mock_client.return_value = (MagicMock(), None)
        ctx = _ctx(raw_role="Engineer")
        result = await retrieve(ctx, limit=200)
        assert len(result) == 1
        assert result[0]["_jobs"] == []
        assert result[0]["_open_job_count"] == 0
        assert result[0]["_most_recent_job_seen_at"] is None


# ── _apply_common_filters ─────────────────────────────────────────

class TestApplyCommonFilters:
    def test_empty_input(self):
        assert _apply_common_filters([]) == []

    def test_no_filters_passthrough(self):
        companies = [{"id": "1", "industry": "Tech"}]
        assert _apply_common_filters(companies) == companies

    @pytest.mark.parametrize("industry,terms,expected", [
        ("Financial Services", ["financial"], True),
        ("Utilities", ["financial", "fintech"], False),
        ("Fintech Platform", ["fintech"], True),
        ("", ["fintech"], False),
    ])
    def test_industry_filter(self, industry, terms, expected):
        companies = [{"id": "1", "industry": industry}]
        result = _apply_common_filters(companies, industry_terms=terms)
        assert (len(result) == 1) == expected

    def test_excluded_industry(self):
        companies = [
            {"id": "1", "industry": "Gambling"},
            {"id": "2", "industry": "Finance"},
        ]
        result = _apply_common_filters(companies, excluded_industry_terms=["gambling"])
        assert len(result) == 1
        assert result[0]["id"] == "2"

    def test_exclude_ids(self):
        companies = [
            {"id": "1", "industry": "Tech"},
            {"id": "2", "industry": "Tech"},
        ]
        result = _apply_common_filters(companies, exclude_ids={"1"})
        assert len(result) == 1
        assert result[0]["id"] == "2"

    def test_combined_filters(self):
        companies = [
            {"id": "1", "industry": "Financial Services"},
            {"id": "2", "industry": "Utilities"},
            {"id": "3", "industry": "Financial Technology"},
        ]
        result = _apply_common_filters(
            companies,
            industry_terms=["financial"],
            excluded_industry_terms=["technology"],
        )
        assert len(result) == 1
        assert result[0]["id"] == "1"

    def test_no_industry_field_excluded(self):
        companies = [{"id": "1"}]
        result = _apply_common_filters(companies, industry_terms=["tech"])
        assert result == []

    def test_no_industry_field_kept_without_filter(self):
        companies = [{"id": "1"}]
        result = _apply_common_filters(companies)
        assert len(result) == 1
