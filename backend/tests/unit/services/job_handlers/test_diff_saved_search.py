"""
Unit tests for the diff_saved_search handler (audit D4).

Goals:
  - missing payload field → ValueError (queue retries / fails terminally)
  - missing/inactive saved_search row → no-op, no notification, no error
  - new companies appear → notification row inserted + last_match_ids updated
  - no new companies → no notification row, last_match_ids still bumped
  - core_search failure → re-raises so queue retries
  - owner mismatch (worker passes wrong user_id) → defensive RuntimeError
"""

from __future__ import annotations

import pytest
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


# ── fake Supabase + core_search ─────────────────────────────────────────── #

@dataclass
class _Result:
    data: List[Dict[str, Any]] = field(default_factory=list)


class _FakeTable:
    def __init__(self) -> None:
        self.rows: List[Dict[str, Any]] = []
        # Captured operations the handler performs so tests can assert.
        self.inserts: List[Dict[str, Any]] = []
        self.updates: List[Dict[str, Any]] = []
        self._raise_on_insert: Optional[Exception] = None
        # Filter state per query chain.
        self._filters: List[Any] = []
        self._op = "select"
        self._payload: Optional[Dict[str, Any]] = None

    # query builders
    def select(self, *_args, **_kwargs):
        self._op, self._filters = "select", []
        return self

    def insert(self, payload: Dict[str, Any]):
        self._op, self._payload = "insert", payload
        return self

    def update(self, payload: Dict[str, Any]):
        self._op, self._payload, self._filters = "update", payload, []
        return self

    def eq(self, col, val):
        self._filters.append(("eq", col, val))
        return self

    def limit(self, _n):
        return self

    def execute(self):
        if self._op == "insert":
            if self._raise_on_insert is not None:
                exc = self._raise_on_insert
                self._raise_on_insert = None
                raise exc
            self.inserts.append(self._payload or {})
            return _Result([self._payload or {}])

        # SELECT or UPDATE: filter by eq on rows
        def matches(row):
            for kind, col, val in self._filters:
                if kind == "eq" and row.get(col) != val:
                    return False
            return True

        matched = [r for r in self.rows if matches(r)]
        if self._op == "select":
            return _Result([dict(r) for r in matched])
        if self._op == "update":
            updated = []
            for r in matched:
                r.update(self._payload or {})
                self.updates.append({"filters": list(self._filters), "payload": dict(self._payload or {})})
                updated.append(dict(r))
            return _Result(updated)
        return _Result([])


class _FakeClient:
    def __init__(self) -> None:
        self.saved_searches = _FakeTable()
        self.notifications = _FakeTable()

    def table(self, name: str):
        if name == "saved_searches":
            return self.saved_searches
        if name == "notifications":
            return self.notifications
        raise AssertionError(f"unexpected table {name!r}")


@pytest.fixture
def fake_client(monkeypatch):
    client = _FakeClient()
    monkeypatch.setattr(
        "utils.db_auth.get_shared_supabase_service_role",
        lambda: (client, None),
    )
    return client


# ── fake core search ───────────────────────────────────────────────────── #

@dataclass
class _FakeSearchResult:
    success: bool = True
    companies: List[Dict[str, Any]] = field(default_factory=list)
    error: Optional[str] = None


@pytest.fixture
def fake_search(monkeypatch):
    """Return a controller so tests can set what execute_core_search returns."""

    class _Controller:
        def __init__(self) -> None:
            self.result = _FakeSearchResult()
            self.calls: List[Dict[str, Any]] = []

        async def fake(self, **kwargs):
            self.calls.append(kwargs)
            return self.result

    ctrl = _Controller()
    monkeypatch.setattr(
        "services.search.core_search_service.execute_core_search",
        ctrl.fake,
    )
    # Profile fetch returns None to keep the test isolated.
    async def _no_profile(_uid):
        return None
    monkeypatch.setattr("utils.db_auth.get_user_profile", _no_profile)
    return ctrl


# ── tests ──────────────────────────────────────────────────────────────── #

@pytest.mark.asyncio
async def test_missing_payload_raises_value_error(fake_client):
    from services.job_handlers.diff_saved_search import handle_diff_saved_search
    with pytest.raises(ValueError, match="saved_search_id"):
        await handle_diff_saved_search({}, user_id="u-1")


@pytest.mark.asyncio
async def test_missing_saved_search_row_is_noop(fake_client, fake_search):
    from services.job_handlers.diff_saved_search import handle_diff_saved_search
    await handle_diff_saved_search({"saved_search_id": "ss-missing"}, user_id="u-1")
    assert fake_client.notifications.inserts == []
    assert fake_client.saved_searches.updates == []
    assert fake_search.calls == []  # never called search


@pytest.mark.asyncio
async def test_inactive_saved_search_is_noop(fake_client, fake_search):
    fake_client.saved_searches.rows.append({
        "id": "ss-1",
        "user_id": "u-1",
        "name": "ML",
        "query_text": "ml",
        "filters": {},
        "is_active": False,
        "last_match_ids": [],
    })
    from services.job_handlers.diff_saved_search import handle_diff_saved_search
    await handle_diff_saved_search({"saved_search_id": "ss-1"}, user_id="u-1")
    assert fake_client.notifications.inserts == []
    assert fake_client.saved_searches.updates == []
    assert fake_search.calls == []


@pytest.mark.asyncio
async def test_new_companies_create_notification(fake_client, fake_search):
    fake_client.saved_searches.rows.append({
        "id": "ss-1",
        "user_id": "u-1",
        "name": "ML Roles",
        "query_text": "ml engineer",
        "filters": {"target_industry": "Information"},
        "is_active": True,
        "last_match_ids": ["c-old1", "c-old2"],
    })
    fake_search.result = _FakeSearchResult(
        success=True,
        companies=[{"id": "c-old1"}, {"id": "c-new1"}, {"id": "c-new2"}],
    )

    from services.job_handlers.diff_saved_search import handle_diff_saved_search
    await handle_diff_saved_search({"saved_search_id": "ss-1"}, user_id="u-1")

    # One notification with the 2 new IDs.
    assert len(fake_client.notifications.inserts) == 1
    notif = fake_client.notifications.inserts[0]
    assert notif["user_id"] == "u-1"
    assert notif["notification_type"] == "new_match"
    assert sorted(notif["payload"]["match_ids"]) == ["c-new1", "c-new2"]
    assert notif["payload"]["match_count"] == 2
    assert notif["payload"]["saved_search_id"] == "ss-1"
    assert notif["payload"]["saved_search_name"] == "ML Roles"

    # last_match_ids updated to the FULL new set (sorted), not just the delta.
    assert len(fake_client.saved_searches.updates) == 1
    update_payload = fake_client.saved_searches.updates[0]["payload"]
    assert sorted(update_payload["last_match_ids"]) == ["c-new1", "c-new2", "c-old1"]
    assert "last_run_at" in update_payload


@pytest.mark.asyncio
async def test_no_new_companies_skips_notification_but_bumps_run(fake_client, fake_search):
    fake_client.saved_searches.rows.append({
        "id": "ss-1",
        "user_id": "u-1",
        "name": "ML",
        "query_text": "ml",
        "filters": {},
        "is_active": True,
        "last_match_ids": ["c-1", "c-2"],
    })
    fake_search.result = _FakeSearchResult(
        success=True,
        companies=[{"id": "c-1"}, {"id": "c-2"}],
    )

    from services.job_handlers.diff_saved_search import handle_diff_saved_search
    await handle_diff_saved_search({"saved_search_id": "ss-1"}, user_id="u-1")

    assert fake_client.notifications.inserts == []
    # last_run_at still updated.
    assert len(fake_client.saved_searches.updates) == 1
    assert "last_run_at" in fake_client.saved_searches.updates[0]["payload"]


@pytest.mark.asyncio
async def test_core_search_failure_re_raises_for_queue_retry(fake_client, fake_search):
    fake_client.saved_searches.rows.append({
        "id": "ss-1",
        "user_id": "u-1",
        "name": "ML",
        "query_text": "ml",
        "filters": {},
        "is_active": True,
        "last_match_ids": [],
    })
    fake_search.result = _FakeSearchResult(success=False, companies=[], error="provider down")

    from services.job_handlers.diff_saved_search import handle_diff_saved_search
    with pytest.raises(RuntimeError, match="core_search failed"):
        await handle_diff_saved_search({"saved_search_id": "ss-1"}, user_id="u-1")

    # No notification, no last_run_at bump on failure.
    assert fake_client.notifications.inserts == []
    assert fake_client.saved_searches.updates == []


@pytest.mark.asyncio
async def test_owner_mismatch_raises(fake_client, fake_search):
    fake_client.saved_searches.rows.append({
        "id": "ss-1",
        "user_id": "u-owner",
        "name": "ML",
        "query_text": "ml",
        "filters": {},
        "is_active": True,
        "last_match_ids": [],
    })
    from services.job_handlers.diff_saved_search import handle_diff_saved_search
    with pytest.raises(RuntimeError, match="owner mismatch"):
        await handle_diff_saved_search({"saved_search_id": "ss-1"}, user_id="u-attacker")


@pytest.mark.asyncio
async def test_idempotent_notification_collision_is_swallowed(fake_client, fake_search):
    fake_client.saved_searches.rows.append({
        "id": "ss-1",
        "user_id": "u-1",
        "name": "ML",
        "query_text": "ml",
        "filters": {},
        "is_active": True,
        "last_match_ids": [],
    })
    fake_search.result = _FakeSearchResult(success=True, companies=[{"id": "c-new"}])

    # Simulate the UNIQUE-index collision the migration installs.
    fake_client.notifications._raise_on_insert = RuntimeError(
        "duplicate key value violates unique constraint (23505)"
    )

    from services.job_handlers.diff_saved_search import handle_diff_saved_search
    # Should not raise — the collision is swallowed so we still update
    # last_match_ids in the same run.
    await handle_diff_saved_search({"saved_search_id": "ss-1"}, user_id="u-1")
    assert len(fake_client.saved_searches.updates) == 1
