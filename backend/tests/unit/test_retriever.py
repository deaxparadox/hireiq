"""
Tests for Layer 2 retrieve() — 3-channel industry-first retrieval from NormalizedContext.

Covers: _build_role_terms, _build_industry_terms, _channel_a_industry, _channel_b_lmr,
_channel_c_kg_adjacent, _apply_location_filter, _dedupe_by_id, _batch_fetch_role_jobs,
_batch_fetch_skill_jobs, retrieve (parallel execution, dedup, blacklist, job attachment,
graceful failure, empty).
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
    _apply_location_filter,
    _build_role_terms,
    _build_industry_terms,
    _channel_a_industry,
    _channel_b_lmr,
    _channel_c_kg_adjacent,
    _batch_fetch_role_jobs,
    _batch_fetch_skill_jobs,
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
        assert "PM" not in terms  # <4 chars filtered by min-length gate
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
    def test_no_artificial_cap(self, _):
        ctx = _ctx(raw_industry="alpha,bravo,charlie,delta,echo,foxtrot,golf,hotel,india,juliet")
        terms = _build_industry_terms(ctx)
        assert len(terms) == 10  # all >= 4 chars, no cap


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


# ── _channel_a_industry ──────────────────────────────────────────

class TestChannelAIndustry:
    @pytest.mark.asyncio
    async def test_no_terms_returns_empty(self):
        client = _mock_client()
        result = await _channel_a_industry(client, [], None, None, 100, "test")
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

        result = await _channel_a_industry(client, ["Finance"], None, None, 100, "test")
        assert len(result) == 1


# ── _channel_b_lmr ──────────────────────────────────────────────

class TestChannelBLmr:
    @pytest.mark.asyncio
    async def test_no_lmr_industries_returns_empty(self):
        client = _async_mock_client()
        result = await _channel_b_lmr(client, [], 100, "test")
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

        result = await _channel_b_lmr(client, ["Financial Technology"], 100, "test")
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

        result = await _channel_b_lmr(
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

        result = await _channel_b_lmr(client, ["Tech", "Finance"], 200, "test")
        assert len(result) == 1


# ── _channel_c_kg_adjacent ──────────────────────────────────────

class TestChannelCKgAdjacent:
    @pytest.mark.asyncio
    async def test_no_industry_keys_returns_empty(self):
        client = _async_mock_client()
        result = await _channel_c_kg_adjacent(client, [], None, 100, "test")
        assert result == []

    @pytest.mark.asyncio
    @patch("services.search.retriever.expand_for_search", return_value=("Investment Banking",))
    @patch("services.search.retriever.get_knowledge_graph")
    async def test_kg_traversal(self, mock_kg_fn, mock_expand):
        """Industry keys are traversed through KG INDUSTRY_ADJACENT to find adjacent industries."""
        mock_edge = MagicMock()
        mock_edge.dst = "industry:investment_banking"
        mock_kg = MagicMock()
        mock_kg.get_neighbors.return_value = [mock_edge]
        mock_kg_fn.return_value = mock_kg

        client = MagicMock()
        companies_table = MagicMock()
        for m in ("select", "eq", "ilike", "or_", "in_", "limit", "gte"):
            getattr(companies_table, m).return_value = companies_table
        not_mock = MagicMock()
        not_mock.ilike.return_value = companies_table
        companies_table.not_ = not_mock
        companies_result = MagicMock()
        companies_result.data = [{"id": "c1", "name": "BankCo", "industry": "Finance"}]
        companies_table.execute = AsyncMock(return_value=companies_result)
        client.table.side_effect = lambda name: companies_table

        result = await _channel_c_kg_adjacent(client, ["fintech"], None, 100, "test")
        assert len(result) == 1
        assert result[0]["name"] == "BankCo"
        mock_kg.get_neighbors.assert_called_once()

    @pytest.mark.asyncio
    @patch("services.search.retriever.get_knowledge_graph")
    async def test_no_kg_edges_returns_empty(self, mock_kg_fn):
        """If KG has no adjacent industry edges, return empty."""
        mock_kg = MagicMock()
        mock_kg.get_neighbors.return_value = []
        mock_kg_fn.return_value = mock_kg

        client = _async_mock_client()
        result = await _channel_c_kg_adjacent(client, ["obscure_industry"], None, 100, "test")
        assert result == []


# ── _apply_location_filter ────────────────────────────────────────

class TestApplyLocationFilter:
    @patch("services.search.retriever.expand_for_search", return_value=())
    def test_city_match(self, _):
        companies = [
            {"id": "1", "name": "A", "location": "Amsterdam, Netherlands"},
            {"id": "2", "name": "B", "location": "Berlin, Germany"},
        ]
        result = _apply_location_filter(companies, "Amsterdam", [], "test")
        assert len(result) == 1
        assert result[0]["name"] == "A"

    @patch("services.search.retriever.expand_for_search", return_value=())
    def test_country_match(self, _):
        companies = [
            {"id": "1", "name": "A", "location": "Amsterdam, Netherlands"},
            {"id": "2", "name": "B", "location": "Berlin, Germany"},
        ]
        result = _apply_location_filter(companies, "Netherlands", [], "test")
        assert len(result) == 1
        assert result[0]["name"] == "A"

    @patch("services.search.retriever.expand_for_search", return_value=())
    def test_location_data_match(self, _):
        companies = [
            {"id": "1", "name": "A", "location": "", "location_data": [{"city": "Amsterdam", "country": "Netherlands"}]},
            {"id": "2", "name": "B", "location": "", "location_data": [{"city": "Berlin", "country": "Germany"}]},
        ]
        result = _apply_location_filter(companies, "Amsterdam", [], "test")
        assert len(result) == 1
        assert result[0]["name"] == "A"

    @patch("services.search.retriever.expand_for_search", return_value=())
    def test_no_match_filtered(self, _):
        companies = [
            {"id": "1", "name": "A", "location": "Tokyo, Japan"},
        ]
        result = _apply_location_filter(companies, "Amsterdam", [], "test")
        assert len(result) == 0

    @patch("services.search.retriever.expand_for_search", return_value=())
    def test_empty_location_passthrough(self, _):
        companies = [
            {"id": "1", "name": "A", "location": "Tokyo, Japan"},
        ]
        result = _apply_location_filter(companies, "", [], "test")
        assert len(result) == 1

    @patch("services.search.retriever.expand_for_search", return_value=("Amsterdam", "Rotterdam", "The Hague"))
    def test_expanded_location_keys(self, _):
        companies = [
            {"id": "1", "name": "A", "location": "Rotterdam, Netherlands"},
            {"id": "2", "name": "B", "location": "Berlin, Germany"},
        ]
        result = _apply_location_filter(companies, "", ["netherlands"], "test")
        assert len(result) == 1
        assert result[0]["name"] == "A"


# ── _fetch_blacklist ──────────────────────────────────────────────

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
    """Integration tests for retrieve() — 3 channels + dual job fetch."""

    @pytest.mark.asyncio
    @patch("services.search.retriever.get_supabase_client")
    @patch("services.search.retriever._batch_fetch_role_jobs", new_callable=AsyncMock, return_value={})
    @patch("services.search.retriever._batch_fetch_skill_jobs", new_callable=AsyncMock, return_value={})
    @patch("services.search.retriever._channel_a_industry", new_callable=AsyncMock, return_value=[
        {"id": "c1", "name": "Alpha"},
        {"id": "c2", "name": "Beta"},
    ])
    @patch("services.search.retriever._channel_b_lmr", new_callable=AsyncMock, return_value=[
        {"id": "c1", "name": "Alpha dupe"},
        {"id": "c3", "name": "Gamma"},
    ])
    @patch("services.search.retriever._channel_c_kg_adjacent", new_callable=AsyncMock, return_value=[
        {"id": "c4", "name": "Delta"},
    ])
    @patch("services.search.retriever._fetch_blacklist", new_callable=AsyncMock, return_value=set())
    async def test_parallel_dedup(self, mock_bl, mock_c, mock_b, mock_a, mock_skill, mock_role, mock_client):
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
        assert len(result) == 4

    @pytest.mark.asyncio
    @patch("services.search.retriever.get_supabase_client")
    @patch("services.search.retriever._batch_fetch_role_jobs", new_callable=AsyncMock, return_value={})
    @patch("services.search.retriever._batch_fetch_skill_jobs", new_callable=AsyncMock, return_value={})
    @patch("services.search.retriever._channel_a_industry", new_callable=AsyncMock, return_value=[
        {"id": "c1", "name": "Good"},
    ])
    @patch("services.search.retriever._channel_b_lmr", new_callable=AsyncMock, return_value=[
        {"id": "bad1", "name": "Blocked"},
    ])
    @patch("services.search.retriever._channel_c_kg_adjacent", new_callable=AsyncMock, return_value=[])
    @patch("services.search.retriever._fetch_blacklist", new_callable=AsyncMock, return_value={"bad1"})
    async def test_blacklist_exclusion(self, mock_bl, mock_c, mock_b, mock_a, mock_skill, mock_role, mock_client):
        mock_client.return_value = (MagicMock(), None)
        ctx = _ctx(raw_industry="Tech")
        result = await retrieve(ctx, limit=200)
        ids = [c["id"] for c in result]
        assert "bad1" not in ids
        assert "c1" in ids

    @pytest.mark.asyncio
    @patch("services.search.retriever.get_supabase_client")
    @patch("services.search.retriever._batch_fetch_role_jobs", new_callable=AsyncMock, return_value={})
    @patch("services.search.retriever._batch_fetch_skill_jobs", new_callable=AsyncMock, return_value={})
    @patch("services.search.retriever._channel_a_industry", new_callable=AsyncMock, side_effect=ValueError("boom"))
    @patch("services.search.retriever._channel_b_lmr", new_callable=AsyncMock, return_value=[
        {"id": "c1", "name": "Survivor"},
    ])
    @patch("services.search.retriever._channel_c_kg_adjacent", new_callable=AsyncMock, return_value=[])
    @patch("services.search.retriever._fetch_blacklist", new_callable=AsyncMock, return_value=set())
    async def test_channel_failure_graceful(self, mock_bl, mock_c, mock_b, mock_a, mock_skill, mock_role, mock_client):
        mock_client.return_value = (MagicMock(), None)
        ctx = _ctx(raw_industry="Tech")
        result = await retrieve(ctx, limit=200)
        assert len(result) == 1
        assert result[0]["name"] == "Survivor"

    @pytest.mark.asyncio
    @patch("services.search.retriever.get_supabase_client")
    @patch("services.search.retriever._batch_fetch_role_jobs", new_callable=AsyncMock, return_value={})
    @patch("services.search.retriever._batch_fetch_skill_jobs", new_callable=AsyncMock, return_value={})
    @patch("services.search.retriever._channel_a_industry", new_callable=AsyncMock, return_value=[])
    @patch("services.search.retriever._channel_b_lmr", new_callable=AsyncMock, return_value=[])
    @patch("services.search.retriever._channel_c_kg_adjacent", new_callable=AsyncMock, return_value=[])
    @patch("services.search.retriever._fetch_blacklist", new_callable=AsyncMock, return_value=set())
    async def test_empty_context_returns_empty(self, mock_bl, mock_c, mock_b, mock_a, mock_skill, mock_role, mock_client):
        mock_client.return_value = (MagicMock(), None)
        ctx = _ctx()
        result = await retrieve(ctx, limit=200)
        assert result == []

    @pytest.mark.asyncio
    @patch("services.search.retriever.get_supabase_client")
    @patch("services.search.retriever._batch_fetch_role_jobs", new_callable=AsyncMock, return_value={})
    @patch("services.search.retriever._batch_fetch_skill_jobs", new_callable=AsyncMock, return_value={})
    @patch("services.search.retriever._channel_a_industry", new_callable=AsyncMock, return_value=[
        {"id": f"c{i}", "name": f"Company{i}"} for i in range(10)
    ])
    @patch("services.search.retriever._channel_b_lmr", new_callable=AsyncMock, return_value=[])
    @patch("services.search.retriever._channel_c_kg_adjacent", new_callable=AsyncMock, return_value=[])
    @patch("services.search.retriever._fetch_blacklist", new_callable=AsyncMock, return_value=set())
    async def test_limit_applied(self, mock_bl, mock_c, mock_b, mock_a, mock_skill, mock_role, mock_client):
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
    @patch("services.search.retriever._batch_fetch_role_jobs", new_callable=AsyncMock, return_value={
        "c1": [{"id": "j1", "company_id": "c1", "title": "SWE", "last_seen_at": "2026-05-20"}],
    })
    @patch("services.search.retriever._batch_fetch_skill_jobs", new_callable=AsyncMock, return_value={})
    @patch("services.search.retriever._channel_a_industry", new_callable=AsyncMock, return_value=[
        {"id": "c1", "name": "Alpha"},
    ])
    @patch("services.search.retriever._channel_b_lmr", new_callable=AsyncMock, return_value=[])
    @patch("services.search.retriever._channel_c_kg_adjacent", new_callable=AsyncMock, return_value=[])
    @patch("services.search.retriever._fetch_blacklist", new_callable=AsyncMock, return_value=set())
    async def test_jobs_attached(self, mock_bl, mock_c, mock_b, mock_a, mock_skill, mock_role, mock_client):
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
    @patch("services.search.retriever._batch_fetch_role_jobs", new_callable=AsyncMock, return_value={})
    @patch("services.search.retriever._batch_fetch_skill_jobs", new_callable=AsyncMock, return_value={})
    @patch("services.search.retriever._channel_a_industry", new_callable=AsyncMock, return_value=[
        {"id": "c1", "name": "NoJobs"},
    ])
    @patch("services.search.retriever._channel_b_lmr", new_callable=AsyncMock, return_value=[])
    @patch("services.search.retriever._channel_c_kg_adjacent", new_callable=AsyncMock, return_value=[])
    @patch("services.search.retriever._fetch_blacklist", new_callable=AsyncMock, return_value=set())
    async def test_no_jobs_still_returned(self, mock_bl, mock_c, mock_b, mock_a, mock_skill, mock_role, mock_client):
        """Companies with no jobs still returned (potential Watchlist)."""
        mock_client.return_value = (MagicMock(), None)
        ctx = _ctx(raw_role="Engineer")
        result = await retrieve(ctx, limit=200)
        assert len(result) == 1
        assert result[0]["_jobs"] == []
        assert result[0]["_open_job_count"] == 0
        assert result[0]["_most_recent_job_seen_at"] is None

    @pytest.mark.asyncio
    @patch("services.search.retriever.get_supabase_client")
    @patch("services.search.retriever._batch_fetch_role_jobs", new_callable=AsyncMock, return_value={
        "c1": [{"id": "j1", "company_id": "c1", "title": "SWE", "last_seen_at": "2026-05-20"}],
    })
    @patch("services.search.retriever._batch_fetch_skill_jobs", new_callable=AsyncMock, return_value={
        "c1": [
            {"id": "j1", "company_id": "c1", "title": "SWE", "last_seen_at": "2026-05-20"},
            {"id": "j2", "company_id": "c1", "title": "Data Eng", "last_seen_at": "2026-05-19"},
        ],
    })
    @patch("services.search.retriever._channel_a_industry", new_callable=AsyncMock, return_value=[
        {"id": "c1", "name": "Alpha"},
    ])
    @patch("services.search.retriever._channel_b_lmr", new_callable=AsyncMock, return_value=[])
    @patch("services.search.retriever._channel_c_kg_adjacent", new_callable=AsyncMock, return_value=[])
    @patch("services.search.retriever._fetch_blacklist", new_callable=AsyncMock, return_value=set())
    async def test_dual_path_jobs_deduped(self, mock_bl, mock_c, mock_b, mock_a, mock_skill, mock_role, mock_client):
        """Jobs from both paths are deduped by job ID."""
        mock_client.return_value = (MagicMock(), None)
        ctx = _ctx(raw_role="Engineer")
        result = await retrieve(ctx, limit=200)
        assert len(result) == 1
        company = result[0]
        job_ids = [j["id"] for j in company["_jobs"]]
        assert job_ids.count("j1") == 1
        assert "j2" in job_ids
        assert company["_open_job_count"] == 2

    @pytest.mark.asyncio
    @patch("services.search.retriever.get_supabase_client")
    @patch("services.search.retriever._batch_fetch_role_jobs", new_callable=AsyncMock, return_value={})
    @patch("services.search.retriever._batch_fetch_skill_jobs", new_callable=AsyncMock, return_value={})
    @patch("services.search.retriever._channel_a_industry", new_callable=AsyncMock, return_value=[
        {"id": "c1", "name": "Alpha", "location": "Berlin, Germany"},
    ])
    @patch("services.search.retriever._channel_b_lmr", new_callable=AsyncMock, return_value=[])
    @patch("services.search.retriever._channel_c_kg_adjacent", new_callable=AsyncMock, return_value=[])
    @patch("services.search.retriever._fetch_blacklist", new_callable=AsyncMock, return_value=set())
    @patch("services.search.retriever._apply_location_filter")
    async def test_location_fallback_retries_without_filter(
        self, mock_loc_filter, mock_bl, mock_c, mock_b, mock_a,
        mock_skill, mock_role, mock_client,
    ):
        """When location filter drops all results to 0, retrieve() retries
        _run_channels() without location filter and returns unfiltered results."""
        mock_client.return_value = (MagicMock(), None)
        # First call: location filter kills everything → empty list
        # After fallback: _run_channels runs again, location filter is NOT called
        mock_loc_filter.return_value = []

        ctx = _ctx(
            normalized_keys={"target_industry": "it", "target_location": "amsterdam"},
            raw_industry="Tech",
            location=_tagged("Amsterdam"),
        )
        result = await retrieve(ctx, limit=200)

        # _run_channels called twice (initial + fallback)
        assert mock_a.call_count == 2

        # After fallback, companies are returned unfiltered
        assert len(result) == 1
        assert result[0]["id"] == "c1"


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
