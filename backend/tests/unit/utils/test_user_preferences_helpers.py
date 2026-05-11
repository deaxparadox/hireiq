"""
Unit tests for the new G1 user-preferences helpers in utils/db_auth.py:

  - get_user_preferences (read path used by ranker callers)
  - record_company_save_preference (write path used by /companies/save)

Both must be best-effort: callers treat any error as "no preferences"
and never crash a search / save because of a preference glitch.
"""

from __future__ import annotations

import pytest
from typing import Any, Dict, List, Optional


# ── Fake Supabase ----------------------------------------------------------- #

class _Result:
    def __init__(self, data: Optional[List[Dict[str, Any]]] = None) -> None:
        self.data = data or []


class _FakeTable:
    """Minimal stub: select().eq()...execute() returns the seeded rows
    that match all filters. insert(...) appends to inserts."""

    def __init__(self) -> None:
        self.rows: List[Dict[str, Any]] = []
        self.inserts: List[Any] = []
        self._raise_on_insert: Optional[Exception] = None
        self._raise_on_select: Optional[Exception] = None

    def select(self, *_a, **_k):
        self._op, self._filters, self._limit = "select", [], None
        return self

    def insert(self, payload):
        if self._raise_on_insert is not None:
            exc = self._raise_on_insert
            raise exc
        self.inserts.append(payload)
        self._op = "insert_done"
        return self

    def eq(self, col, val):
        self._filters.append((col, val))
        return self

    def limit(self, n):
        self._limit = n
        return self

    def execute(self):
        if self._op == "insert_done":
            return _Result([])
        if self._raise_on_select is not None:
            raise self._raise_on_select
        matched = [r for r in self.rows if all(r.get(c) == v for c, v in self._filters)]
        if self._limit:
            matched = matched[: self._limit]
        return _Result([dict(r) for r in matched])


class _FakeSupabase:
    def __init__(self) -> None:
        self.user_preferences = _FakeTable()

    def table(self, name: str):
        assert name == "user_preferences", f"unexpected table {name!r}"
        return self.user_preferences


@pytest.fixture
def fake_db(monkeypatch):
    """Patch db_auth_manager to expose our fake supabase + is_available=True."""
    from utils import db_auth

    class _Manager:
        def __init__(self) -> None:
            self.supabase = _FakeSupabase()

        def is_available(self) -> bool:
            return True

    fake = _Manager()
    monkeypatch.setattr(db_auth, "db_auth_manager", fake)
    return fake


@pytest.fixture
def db_unavailable(monkeypatch):
    from utils import db_auth

    class _Manager:
        supabase = None

        def is_available(self) -> bool:
            return False

    monkeypatch.setattr(db_auth, "db_auth_manager", _Manager())


# ── get_user_preferences ---------------------------------------------------- #

@pytest.mark.asyncio
async def test_get_user_preferences_returns_active_rows(fake_db):
    fake_db.supabase.user_preferences.rows = [
        {"id": "1", "user_id": "u-1", "preference_type": "industry_signal",
         "category": "industry", "value": "Information", "is_active": True},
        {"id": "2", "user_id": "u-1", "preference_type": "exclusion",
         "category": "industry", "value": "banks", "is_active": True},
        # Inactive — must be filtered out.
        {"id": "3", "user_id": "u-1", "preference_type": "exclusion",
         "category": "industry", "value": "retail", "is_active": False},
        # Different user — must be filtered out.
        {"id": "4", "user_id": "u-other", "preference_type": "industry_signal",
         "category": "industry", "value": "X", "is_active": True},
    ]
    from utils.db_auth import get_user_preferences
    rows = await get_user_preferences("u-1")
    ids = sorted(r["id"] for r in rows)
    assert ids == ["1", "2"]


@pytest.mark.asyncio
async def test_get_user_preferences_anon_returns_empty(fake_db):
    from utils.db_auth import get_user_preferences
    assert await get_user_preferences(None) == []
    assert await get_user_preferences("") == []


@pytest.mark.asyncio
async def test_get_user_preferences_db_unavailable_returns_empty(db_unavailable):
    from utils.db_auth import get_user_preferences
    assert await get_user_preferences("u-1") == []


@pytest.mark.asyncio
async def test_get_user_preferences_swallows_db_error(fake_db):
    fake_db.supabase.user_preferences._raise_on_select = RuntimeError("supabase 500")
    from utils.db_auth import get_user_preferences
    # MUST NOT raise — callers treat empty as "no preferences".
    assert await get_user_preferences("u-1") == []


# ── record_company_save_preference ----------------------------------------- #

@pytest.mark.asyncio
async def test_record_save_writes_three_rows(fake_db):
    from utils.db_auth import record_company_save_preference
    await record_company_save_preference(
        user_id="u-1",
        company_id="co-1",
        industry="Information",
        company_type="enterprise",
    )
    inserts = fake_db.supabase.user_preferences.inserts
    assert len(inserts) == 1  # one .insert() call with a list of 3 rows
    rows = inserts[0]
    assert len(rows) == 3
    by_type = {r["preference_type"]: r for r in rows}
    assert by_type["company_reaction"]["sentiment"] == "positive"
    assert by_type["company_reaction"]["company_id"] == "co-1"
    assert by_type["industry_signal"]["value"] == "Information"
    assert by_type["company_type_signal"]["value"] == "enterprise"


@pytest.mark.asyncio
async def test_record_save_partial_inputs(fake_db):
    """No company_id + no industry + no company_type → no insert at all."""
    from utils.db_auth import record_company_save_preference
    await record_company_save_preference(
        user_id="u-1", company_id=None, industry=None, company_type=None,
    )
    assert fake_db.supabase.user_preferences.inserts == []


@pytest.mark.asyncio
async def test_record_save_anon_is_noop(fake_db):
    from utils.db_auth import record_company_save_preference
    await record_company_save_preference(
        user_id="", company_id="co-1", industry="X", company_type=None,
    )
    assert fake_db.supabase.user_preferences.inserts == []


@pytest.mark.asyncio
async def test_record_save_db_error_is_swallowed(fake_db):
    fake_db.supabase.user_preferences._raise_on_insert = RuntimeError("supabase down")
    from utils.db_auth import record_company_save_preference
    # MUST NOT raise.
    await record_company_save_preference(
        user_id="u-1", company_id="co-1", industry="X", company_type="Y",
    )
