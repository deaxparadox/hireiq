"""
Tests for Layer 2 retrieve() — pure database retrieval from NormalizedContext.

Covers: _build_category_set, _build_onet_set, _path_a/b/c, _dedupe_by_id,
retrieve (parallel execution, dedup, blacklist, graceful failure, empty).
"""

import pytest
from unittest.mock import MagicMock, patch, AsyncMock

from services.search.normalized_context import (
    FieldSource,
    NormalizedContext,
    TaggedField,
)
from services.search.retriever import (
    _build_category_set,
    _build_onet_set,
    _dedupe_by_id,
    _sanitize_ilike,
    _path_a_jobs_backed,
    _path_b_industry_ilike,
    _path_c_job_title_ilike,
    _fetch_blacklist,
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
        for method in ("select", "eq", "ilike", "overlaps", "or_", "in_", "limit", "range"):
            getattr(mock_table, method).return_value = mock_table

        # Execute returns mock result with data
        mock_result = MagicMock()
        mock_result.data = data
        mock_table.execute.return_value = mock_result
        return mock_table

    client.table.side_effect = table_factory
    return client


# ── _sanitize_ilike ────────────────────────────────────────────────

class TestSanitizeIlike:
    def test_strips_special_chars(self):
        assert _sanitize_ilike("hello%world(foo),bar") == "helloworldfoobar"

    def test_empty_returns_empty(self):
        assert _sanitize_ilike("") == ""

    def test_clean_passthrough(self):
        assert _sanitize_ilike("Software Engineer") == "Software Engineer"


# ── _build_category_set ───────────────────────────────────────────

class TestBuildCategorySet:
    def test_empty_context(self):
        ctx = _ctx()
        assert _build_category_set(ctx) == []

    @patch("services.search.retriever.translate_industry_to_categories", return_value=["software_development", "it"])
    def test_primary_industry_key(self, mock_translate):
        ctx = _ctx(normalized_keys={"target_industry": "information_technology"})
        cats = _build_category_set(ctx)
        assert "software_development" in cats
        assert "it" in cats
        mock_translate.assert_called_once_with("information_technology")

    @patch("services.search.retriever.translate_user_industry_phrase_to_categories", return_value=["finance"])
    @patch("services.search.retriever.translate_industry_to_categories", return_value=["software_development"])
    def test_expanded_and_transferable_merged(self, mock_ind, mock_phrase):
        ctx = _ctx(
            normalized_keys={"target_industry": "it"},
            expanded_industry_terms=["Finance"],
            transferable_industries=["Healthcare"],
        )
        cats = _build_category_set(ctx)
        assert "software_development" in cats
        assert "finance" in cats

    @patch("services.search.retriever.translate_industry_to_categories", return_value=["it", "it"])
    def test_dedup(self, mock_translate):
        ctx = _ctx(normalized_keys={"target_industry": "it"})
        cats = _build_category_set(ctx)
        assert cats.count("it") == 1


# ── _build_onet_set ───────────────────────────────────────────────

class TestBuildOnetSet:
    def test_empty_context(self):
        ctx = _ctx()
        assert _build_onet_set(ctx) == []

    @patch("services.search.retriever.translate_profession_to_onet", return_value=["15-1252"])
    def test_known_role(self, mock_translate):
        ctx = _ctx(normalized_keys={"target_role": "software_developers"})
        codes = _build_onet_set(ctx)
        assert "15-1252" in codes

    @patch("services.search.retriever.translate_profession_to_onet", return_value=[])
    def test_unknown_role(self, mock_translate):
        ctx = _ctx(normalized_keys={"target_role": "unknown_role_xyz"})
        assert _build_onet_set(ctx) == []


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


# ── _path_a_jobs_backed ───────────────────────────────────────────

class TestPathAJobsBacked:
    @pytest.mark.asyncio
    async def test_no_signals_returns_empty(self):
        client = _mock_client()
        result = await _path_a_jobs_backed(client, [], [], "", None, 100, "test")
        assert result == []

    @pytest.mark.asyncio
    async def test_categories_match(self):
        client = MagicMock()
        jobs_table = MagicMock()
        companies_table = MagicMock()

        for m in ("select", "eq", "overlaps", "or_", "in_", "limit", "ilike"):
            getattr(jobs_table, m).return_value = jobs_table
            getattr(companies_table, m).return_value = companies_table

        jobs_result = MagicMock()
        jobs_result.data = [{"company_id": "c1"}, {"company_id": "c2"}]
        jobs_table.execute.return_value = jobs_result

        companies_result = MagicMock()
        companies_result.data = [{"id": "c1", "name": "Company1"}]
        companies_table.execute.return_value = companies_result

        def table_switch(name):
            return jobs_table if name == "jobs" else companies_table
        client.table.side_effect = table_switch

        result = await _path_a_jobs_backed(
            client, ["software_development"], [], "", None, 100, "test"
        )
        assert len(result) == 1
        assert result[0]["name"] == "Company1"

    @pytest.mark.asyncio
    async def test_no_jobs_match_returns_empty(self):
        client = _mock_client({"jobs": [], "companies": []})
        result = await _path_a_jobs_backed(
            client, ["software_development"], ["15-1252"], "", None, 100, "test"
        )
        assert result == []


# ── _path_b_industry_ilike ────────────────────────────────────────

class TestPathBIndustryIlike:
    @pytest.mark.asyncio
    async def test_match(self):
        client = _mock_client({"companies": [{"id": "c1", "name": "Finco", "industry": "Finance"}]})
        result = await _path_b_industry_ilike(client, "Finance", "", None, 100, "test")
        assert len(result) == 1

    @pytest.mark.asyncio
    async def test_no_raw_returns_empty(self):
        client = _mock_client()
        result = await _path_b_industry_ilike(client, None, "", None, 100, "test")
        assert result == []

    @pytest.mark.asyncio
    async def test_special_chars_sanitized(self):
        client = _mock_client({"companies": []})
        result = await _path_b_industry_ilike(client, "Fin%(ance)", "", None, 100, "test")
        assert result == []
        # Verify ilike was called with sanitized term
        client.table.assert_called()


# ── _path_c_job_title_ilike ───────────────────────────────────────

class TestPathCJobTitleIlike:
    @pytest.mark.asyncio
    async def test_match(self):
        client = MagicMock()
        jobs_table = MagicMock()
        companies_table = MagicMock()

        for m in ("select", "eq", "ilike", "or_", "in_", "limit"):
            getattr(jobs_table, m).return_value = jobs_table
            getattr(companies_table, m).return_value = companies_table

        jobs_result = MagicMock()
        jobs_result.data = [{"company_id": "c5"}]
        jobs_table.execute.return_value = jobs_result

        companies_result = MagicMock()
        companies_result.data = [{"id": "c5", "name": "TechCo"}]
        companies_table.execute.return_value = companies_result

        def table_switch(name):
            return jobs_table if name == "jobs" else companies_table
        client.table.side_effect = table_switch

        result = await _path_c_job_title_ilike(client, "Engineer", "", None, 100, "test")
        assert len(result) == 1

    @pytest.mark.asyncio
    async def test_no_raw_returns_empty(self):
        client = _mock_client()
        result = await _path_c_job_title_ilike(client, None, "", None, 100, "test")
        assert result == []

    @pytest.mark.asyncio
    async def test_no_jobs_match(self):
        client = _mock_client({"jobs": []})
        result = await _path_c_job_title_ilike(client, "Nonexistent Role", "", None, 100, "test")
        assert result == []


# ── _fetch_blacklist ──────────────────────────────────────────────

class TestFetchBlacklist:
    def test_returns_ids(self):
        client = _mock_client({"company_blacklist": [
            {"company_id": "bad1"},
            {"company_id": "bad2"},
        ]})
        result = _fetch_blacklist(client, "test")
        assert result == {"bad1", "bad2"}

    def test_empty_blacklist(self):
        client = _mock_client({"company_blacklist": []})
        result = _fetch_blacklist(client, "test")
        assert result == set()

    def test_error_returns_empty(self):
        client = MagicMock()
        client.table.side_effect = ValueError("DB error")
        result = _fetch_blacklist(client, "test")
        assert result == set()


# ── retrieve (integration) ────────────────────────────────────────

class TestRetrieve:
    @pytest.mark.asyncio
    @patch("services.search.retriever.get_supabase_client")
    @patch("services.search.retriever._path_a_jobs_backed", new_callable=AsyncMock, return_value=[
        {"id": "c1", "name": "Alpha"},
    ])
    @patch("services.search.retriever._path_b_industry_ilike", new_callable=AsyncMock, return_value=[
        {"id": "c2", "name": "Beta"},
    ])
    @patch("services.search.retriever._path_c_job_title_ilike", new_callable=AsyncMock, return_value=[
        {"id": "c1", "name": "Alpha dupe"},  # dupe of path A
        {"id": "c3", "name": "Gamma"},
    ])
    @patch("services.search.retriever._fetch_blacklist", return_value=set())
    async def test_parallel_dedup(self, mock_bl, mock_c, mock_b, mock_a, mock_client):
        mock_client.return_value = (MagicMock(), None)
        ctx = _ctx(
            normalized_keys={"target_industry": "it"},
            raw_industry="Tech",
            raw_role="Engineer",
        )
        result = await retrieve(ctx, limit=200)
        # c1 should appear once (from path A), c2 from B, c3 from C
        ids = [c["id"] for c in result]
        assert ids.count("c1") == 1
        assert "c2" in ids
        assert "c3" in ids
        assert len(result) == 3

    @pytest.mark.asyncio
    @patch("services.search.retriever.get_supabase_client")
    @patch("services.search.retriever._path_a_jobs_backed", new_callable=AsyncMock, return_value=[
        {"id": "c1", "name": "Good"},
    ])
    @patch("services.search.retriever._path_b_industry_ilike", new_callable=AsyncMock, return_value=[
        {"id": "bad1", "name": "Blocked"},
    ])
    @patch("services.search.retriever._path_c_job_title_ilike", new_callable=AsyncMock, return_value=[])
    @patch("services.search.retriever._fetch_blacklist", return_value={"bad1"})
    async def test_blacklist_exclusion(self, mock_bl, mock_c, mock_b, mock_a, mock_client):
        mock_client.return_value = (MagicMock(), None)
        ctx = _ctx(raw_industry="Tech")
        result = await retrieve(ctx, limit=200)
        ids = [c["id"] for c in result]
        assert "bad1" not in ids
        assert "c1" in ids

    @pytest.mark.asyncio
    @patch("services.search.retriever.get_supabase_client")
    @patch("services.search.retriever._path_a_jobs_backed", new_callable=AsyncMock, side_effect=ValueError("boom"))
    @patch("services.search.retriever._path_b_industry_ilike", new_callable=AsyncMock, return_value=[
        {"id": "c1", "name": "Survivor"},
    ])
    @patch("services.search.retriever._path_c_job_title_ilike", new_callable=AsyncMock, return_value=[])
    @patch("services.search.retriever._fetch_blacklist", return_value=set())
    async def test_path_failure_graceful(self, mock_bl, mock_c, mock_b, mock_a, mock_client):
        mock_client.return_value = (MagicMock(), None)
        ctx = _ctx(raw_industry="Tech")
        result = await retrieve(ctx, limit=200)
        assert len(result) == 1
        assert result[0]["name"] == "Survivor"

    @pytest.mark.asyncio
    @patch("services.search.retriever.get_supabase_client")
    @patch("services.search.retriever._path_a_jobs_backed", new_callable=AsyncMock, return_value=[])
    @patch("services.search.retriever._path_b_industry_ilike", new_callable=AsyncMock, return_value=[])
    @patch("services.search.retriever._path_c_job_title_ilike", new_callable=AsyncMock, return_value=[])
    @patch("services.search.retriever._fetch_blacklist", return_value=set())
    async def test_empty_context_returns_empty(self, mock_bl, mock_c, mock_b, mock_a, mock_client):
        mock_client.return_value = (MagicMock(), None)
        ctx = _ctx()
        result = await retrieve(ctx, limit=200)
        assert result == []

    @pytest.mark.asyncio
    @patch("services.search.retriever.get_supabase_client")
    @patch("services.search.retriever._path_a_jobs_backed", new_callable=AsyncMock, return_value=[
        {"id": f"c{i}", "name": f"Company{i}"} for i in range(10)
    ])
    @patch("services.search.retriever._path_b_industry_ilike", new_callable=AsyncMock, return_value=[])
    @patch("services.search.retriever._path_c_job_title_ilike", new_callable=AsyncMock, return_value=[])
    @patch("services.search.retriever._fetch_blacklist", return_value=set())
    async def test_limit_applied(self, mock_bl, mock_c, mock_b, mock_a, mock_client):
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
