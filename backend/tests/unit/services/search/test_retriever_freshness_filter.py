"""Regression: retriever paths A and C must apply the last_seen_at cutoff.

Background — the freshness gate (.gte("last_seen_at", cutoff)) was
added on 2026-04-24, removed three days later because last_seen_at had
no index and a 90K-row sequential scan was timing out. Migration 031
adds the composite index idx_jobs_status_last_seen so the gate can
return.

These tests fail loudly if anyone removes the .gte() again. Mock-only
— no Supabase round-trip. We assert the chained .gte("last_seen_at",
...) calls land on the jobs query for both paths.
"""

from unittest.mock import MagicMock

import pytest

from services.search import retriever as r


def _make_jobs_chain():
    """Mock supabase chain that returns no rows from .execute().

    Records every .eq()/.gte()/.or_()/.ilike() call so the test can
    inspect what predicates the retriever applied.
    """
    chain = MagicMock(name="jobs_query_chain")
    # All builder methods return the same mock so we can introspect chains.
    for method in ("select", "eq", "gte", "ilike", "or_", "overlaps", "limit", "not_", "in_"):
        getattr(chain, method).return_value = chain
    chain.execute.return_value = MagicMock(data=[])
    return chain


def _make_client_returning_chain(jobs_chain, companies_chain=None):
    """Mock supabase client where table('jobs') and table('companies')
    return distinct chains, so we can assert filters were applied to
    the right table."""
    if companies_chain is None:
        companies_chain = _make_jobs_chain()

    client = MagicMock(name="supabase")

    def _table(name: str):
        if name == "jobs":
            return jobs_chain
        return companies_chain

    client.table.side_effect = _table
    return client, companies_chain


# ---------------------------------------------------------------------------
# Path A — categories / onet codes → jobs.company_id → companies
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_path_a_applies_last_seen_cutoff_when_provided():
    jobs_chain = _make_jobs_chain()
    client, _ = _make_client_returning_chain(jobs_chain)

    cutoff = "2026-04-08T00:00:00+00:00"
    await r._path_a_jobs_backed(
        client=client,
        categories=["software_development"],
        onet_codes=[],
        location="",
        company_name=None,
        cap=300,
        thread_id="t1",
        cutoff=cutoff,
    )

    gte_calls = [tuple(c.args) for c in jobs_chain.gte.call_args_list]
    assert ("last_seen_at", cutoff) in gte_calls, (
        f"Audit regression: Path A must filter by last_seen_at >= cutoff. "
        f"gte() calls were {gte_calls!r}"
    )


@pytest.mark.asyncio
async def test_path_a_skips_cutoff_when_none():
    """When cutoff is None (e.g. caller disabled the freshness gate
    intentionally), the .gte() call must NOT happen — otherwise we'd
    accidentally pass None to PostgREST and crash the query."""
    jobs_chain = _make_jobs_chain()
    client, _ = _make_client_returning_chain(jobs_chain)

    await r._path_a_jobs_backed(
        client=client,
        categories=["software_development"],
        onet_codes=[],
        location="",
        company_name=None,
        cap=300,
        thread_id="t1",
        cutoff=None,
    )

    gte_calls = [tuple(c.args) for c in jobs_chain.gte.call_args_list]
    assert not any(c[0] == "last_seen_at" for c in gte_calls), (
        "Path A must NOT apply gte('last_seen_at', None) when cutoff is None"
    )


# ---------------------------------------------------------------------------
# Path C — raw role title ILIKE → jobs.company_id → companies
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_path_c_applies_last_seen_cutoff_when_provided():
    jobs_chain = _make_jobs_chain()
    client, _ = _make_client_returning_chain(jobs_chain)

    cutoff = "2026-04-08T00:00:00+00:00"
    await r._path_c_job_title_ilike(
        client=client,
        raw_role="software engineer",
        location="",
        company_name=None,
        cap=300,
        thread_id="t1",
        cutoff=cutoff,
    )

    gte_calls = [tuple(c.args) for c in jobs_chain.gte.call_args_list]
    assert ("last_seen_at", cutoff) in gte_calls, (
        f"Audit regression: Path C must filter by last_seen_at >= cutoff. "
        f"gte() calls were {gte_calls!r}"
    )


@pytest.mark.asyncio
async def test_path_c_skips_cutoff_when_none():
    jobs_chain = _make_jobs_chain()
    client, _ = _make_client_returning_chain(jobs_chain)

    await r._path_c_job_title_ilike(
        client=client,
        raw_role="software engineer",
        location="",
        company_name=None,
        cap=300,
        thread_id="t1",
        cutoff=None,
    )

    gte_calls = [tuple(c.args) for c in jobs_chain.gte.call_args_list]
    assert not any(c[0] == "last_seen_at" for c in gte_calls)


# ---------------------------------------------------------------------------
# Migration 031 must be present so the index exists in deployed envs
# ---------------------------------------------------------------------------


def test_max_job_age_days_is_env_driven_via_settings(monkeypatch):
    """The cutoff days must be read from settings.max_job_age_days
    (env-driven), not a frozen module constant. Regressing to a
    hardcoded literal would silently undo the env override."""
    from config.settings import settings

    # Default holds when the env var is unset.
    monkeypatch.delenv("MAX_JOB_AGE_DAYS", raising=False)
    assert settings.max_job_age_days == 30

    # Env override is read fresh on each access.
    monkeypatch.setenv("MAX_JOB_AGE_DAYS", "5")
    assert settings.max_job_age_days == 5


def test_search_config_no_longer_exports_max_job_age_days():
    """Regression: the module constant was removed in favor of
    settings.max_job_age_days. Re-introducing it would mask the env
    override because the constant is captured at import time."""
    from config import search_config

    assert not hasattr(search_config, "MAX_JOB_AGE_DAYS"), (
        "MAX_JOB_AGE_DAYS must live on settings (env-driven), not as a "
        "module-level constant. See config/settings.py:max_job_age_days."
    )


def test_migration_031_index_file_present_with_composite_index():
    from pathlib import Path

    # parents[0]=search/, [1]=services/, [2]=unit/, [3]=tests/, [4]=backend/
    migration_dir = Path(__file__).resolve().parents[4] / "database"
    candidates = sorted(migration_dir.glob("*jobs_status_last_seen*"))
    assert candidates, (
        "Missing migration adding idx_jobs_status_last_seen. The retriever "
        "freshness filter requires this index to avoid statement timeouts "
        "on the 90K-row jobs table."
    )
    sql = candidates[-1].read_text(encoding="utf-8").lower()
    assert "create index" in sql
    assert "idx_jobs_status_last_seen" in sql
    assert "last_seen_at" in sql
    assert "if not exists" in sql, (
        "Migration must use IF NOT EXISTS so re-running is safe on a "
        "deployment where the index was added by hand."
    )
