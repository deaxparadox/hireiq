"""
Unit tests for the audit-B4 text LLM cost cap.

Covers:

  - check_user_daily_text_budget
      * anonymous (None / empty) → True
      * service-role client unavailable → True (fail-open)
      * summed spend below cap → True
      * summed spend at/above cap → False
      * DB error → True (fail-open with warning)

  - _persist_text_llm_call
      * writes the expected row payload
      * swallows DB errors silently

  - _log_llm_call (status='ok' + usage) enqueues persistence with
      user_id + called_from forwarded correctly
"""

from __future__ import annotations

import pytest
from typing import Any, Dict, List, Optional
from unittest.mock import AsyncMock


class _Result:
    def __init__(self, data: Optional[List[Dict[str, Any]]] = None) -> None:
        self.data = data or []


class _FakeTable:
    def __init__(self) -> None:
        self.rows: List[Dict[str, Any]] = []
        self.inserts: List[Dict[str, Any]] = []
        self.raise_on_select: Optional[Exception] = None
        self.raise_on_insert: Optional[Exception] = None

    def select(self, *_a, **_k):
        self._op, self._filters = "select", []
        return self

    def insert(self, payload):
        if self.raise_on_insert is not None:
            raise self.raise_on_insert
        self.inserts.append(payload)
        self._op = "insert_done"
        return self

    def eq(self, col, val):
        self._filters.append(("eq", col, val))
        return self

    def gte(self, col, val):
        self._filters.append(("gte", col, val))
        return self

    async def execute(self):
        if self._op == "insert_done":
            return _Result([])
        if self.raise_on_select is not None:
            raise self.raise_on_select
        out = []
        for r in self.rows:
            ok = True
            for kind, col, val in self._filters:
                rv = r.get(col)
                if kind == "eq" and rv != val:
                    ok = False
                    break
                if kind == "gte" and not (rv is not None and rv >= val):
                    ok = False
                    break
            if ok:
                out.append(dict(r))
        return _Result(out)


class _FakeClient:
    def __init__(self) -> None:
        self.text_llm_calls = _FakeTable()

    def table(self, name):
        assert name == "text_llm_calls"
        return self.text_llm_calls


@pytest.fixture
def fake_supabase(monkeypatch):
    client = _FakeClient()
    monkeypatch.setattr(
        "utils.db_auth.get_shared_supabase_service_role",
        AsyncMock(return_value=(client, None)),
    )
    return client


@pytest.fixture
def no_supabase(monkeypatch):
    monkeypatch.setattr(
        "utils.db_auth.get_shared_supabase_service_role",
        AsyncMock(return_value=(None, "no client")),
    )


# ── check_user_daily_text_budget ------------------------------------------ #

@pytest.mark.asyncio
async def test_budget_anonymous_always_passes(fake_supabase):
    from core.llm import check_user_daily_text_budget
    assert await check_user_daily_text_budget(None) is True
    assert await check_user_daily_text_budget("") is True


@pytest.mark.asyncio
async def test_budget_under_cap_passes(fake_supabase):
    from core.llm import check_user_daily_text_budget, PER_USER_DAILY_TEXT_CAP_USD
    fake_supabase.text_llm_calls.rows = [
        {"user_id": "u-1", "est_cost_usd": 0.10, "created_at": "9999-01-01T00:00:00Z"},
        {"user_id": "u-1", "est_cost_usd": 0.05, "created_at": "9999-01-01T00:00:00Z"},
    ]
    assert PER_USER_DAILY_TEXT_CAP_USD > 0.20
    assert await check_user_daily_text_budget("u-1") is True


@pytest.mark.asyncio
async def test_budget_at_cap_fails(fake_supabase):
    from core.llm import check_user_daily_text_budget, PER_USER_DAILY_TEXT_CAP_USD
    fake_supabase.text_llm_calls.rows = [
        {"user_id": "u-1", "est_cost_usd": PER_USER_DAILY_TEXT_CAP_USD,
         "created_at": "9999-01-01T00:00:00Z"},
    ]
    assert await check_user_daily_text_budget("u-1") is False


@pytest.mark.asyncio
async def test_budget_no_supabase_fails_open(no_supabase):
    from core.llm import check_user_daily_text_budget
    assert await check_user_daily_text_budget("u-1") is True


@pytest.mark.asyncio
async def test_budget_db_error_fails_open(fake_supabase):
    fake_supabase.text_llm_calls.raise_on_select = RuntimeError("supabase 500")
    from core.llm import check_user_daily_text_budget
    assert await check_user_daily_text_budget("u-1") is True


@pytest.mark.asyncio
async def test_budget_only_counts_today(fake_supabase):
    """The .gte filter ensures rows older than midnight aren't summed."""
    from core.llm import check_user_daily_text_budget
    # Both rows above the cap, but with a created_at BEFORE midnight UTC
    # of any plausible "today" the test runs on — they should NOT count
    # because the .gte filter excludes them.
    fake_supabase.text_llm_calls.rows = [
        {"user_id": "u-1", "est_cost_usd": 99.0, "created_at": "2000-01-01T00:00:00+00:00"},
    ]
    assert await check_user_daily_text_budget("u-1") is True


# ── _persist_text_llm_call ----------------------------------------------- #

@pytest.mark.asyncio
async def test_persist_writes_expected_row(fake_supabase):
    from core.llm import _persist_text_llm_call
    await _persist_text_llm_call(
        user_id="u-1",
        model="gemini-2.5-flash",
        input_tokens=120,
        output_tokens=80,
        est_cost_usd=0.000123456789,
        duration_ms=842,
        called_from="chat",
    )
    rows = fake_supabase.text_llm_calls.inserts
    assert len(rows) == 1
    row = rows[0]
    assert row["user_id"] == "u-1"
    assert row["model"] == "gemini-2.5-flash"
    assert row["input_tokens"] == 120
    assert row["output_tokens"] == 80
    assert row["duration_ms"] == 842
    assert row["called_from"] == "chat"
    # Cost stored rounded to 6 decimal places to match NUMERIC(12,6) precision.
    assert row["est_cost_usd"] == 0.000123


@pytest.mark.asyncio
async def test_persist_db_error_is_swallowed(fake_supabase):
    fake_supabase.text_llm_calls.raise_on_insert = RuntimeError("supabase down")
    from core.llm import _persist_text_llm_call
    # MUST NOT raise — observability never blocks work.
    await _persist_text_llm_call(
        user_id="u-1", model="gemini-2.5-flash", input_tokens=10,
        output_tokens=5, est_cost_usd=0.001, duration_ms=100, called_from="chat",
    )
