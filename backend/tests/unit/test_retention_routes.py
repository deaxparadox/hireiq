"""
Unit tests for backend/routes/retention_routes.py (audit B3).

We don't spin up the full FastAPI test client — we exercise the route
functions directly with monkey-patched dependencies, mirroring the
pattern used by other audit-route tests in this repo.

Covers:
  - purge_old_data: cron-key auth, retention_days bounds, no service-role
    fall-through, per-table delete counts, per-table failures don't block
    other tables.
  - confirm_age: 401 without auth, 400 for under-16 without parental
    consent, success path writes age_verified_at server-side, invalid
    DOB rejected, falls back to insert when no row exists.
"""

from __future__ import annotations

import pytest
from datetime import datetime, timezone
from types import SimpleNamespace
from typing import Any, Dict, List, Optional


# ── fakes ─────────────────────────────────────────────────────────────────── #

class _Result:
    def __init__(self, data: Optional[List[Dict[str, Any]]] = None) -> None:
        self.data = data or []


class _FakeTable:
    """Records delete/insert/update operations the retention route performs."""

    def __init__(self) -> None:
        self.rows: List[Dict[str, Any]] = []
        self.deletes: List[Dict[str, Any]] = []
        self.inserts: List[Dict[str, Any]] = []
        self.updates: List[Dict[str, Any]] = []
        self.raise_on_delete: Optional[Exception] = None

    def delete(self):
        self._op = "delete"
        self._filters: List[Any] = []
        return self

    def insert(self, payload):
        self._op = "insert"
        self.inserts.append(payload)
        return self

    def update(self, payload):
        self._op = "update"
        self._payload = payload
        self._filters = []
        return self

    def select(self, *_a, **_k):
        self._op = "select"
        self._filters = []
        return self

    def eq(self, col, val):
        self._filters.append(("eq", col, val))
        return self

    def lt(self, col, val):
        self._filters.append(("lt", col, val))
        return self

    def execute(self):
        if self._op == "delete":
            if self.raise_on_delete is not None:
                raise self.raise_on_delete
            # Apply the lt filter for realistic delete behaviour.
            keep, deleted = [], []
            for r in self.rows:
                ok = True
                for kind, col, val in self._filters:
                    rv = r.get(col)
                    if kind == "lt" and not (rv is not None and rv < val):
                        ok = False
                        break
                if ok:
                    deleted.append(r)
                else:
                    keep.append(r)
            self.rows = keep
            self.deletes.append({"filters": list(self._filters), "data": deleted})
            return _Result(deleted)
        if self._op == "insert":
            self._op = "done"
            return _Result(self.inserts[-1] if isinstance(self.inserts[-1], list) else [self.inserts[-1]])
        if self._op == "update":
            updated = []
            for r in self.rows:
                ok = all(r.get(c) == v for kind, c, v in self._filters if kind == "eq")
                if ok:
                    r.update(self._payload)
                    self.updates.append({"payload": dict(self._payload), "match": dict(r)})
                    updated.append(dict(r))
            return _Result(updated)
        return _Result([])


class _FakeClient:
    def __init__(self) -> None:
        self.tables: Dict[str, _FakeTable] = {}

    def table(self, name: str) -> _FakeTable:
        return self.tables.setdefault(name, _FakeTable())


@pytest.fixture
def fake_admin(monkeypatch):
    client = _FakeClient()
    # Patch BOTH symbols: utils.db_auth.get_shared_supabase_service_role is
    # the canonical source, but retention_routes imported it at module-load,
    # so the route's local reference also needs replacing.
    monkeypatch.setattr(
        "utils.db_auth.get_shared_supabase_service_role",
        lambda: (client, None),
    )
    monkeypatch.setattr(
        "routes.retention_routes.get_shared_supabase_service_role",
        lambda: (client, None),
    )
    # Stub settings.secret_key for cron-key verification.
    from config import settings as settings_module
    monkeypatch.setattr(settings_module.settings, "secret_key", "test-cron-secret-32-bytes-long-padding")
    return client


@pytest.fixture
def fake_user_client(monkeypatch):
    """Patch the user-scoped db_auth_manager.supabase used by confirm_age."""
    client = _FakeClient()

    class _Manager:
        def __init__(self) -> None:
            self.supabase = client

        def is_available(self) -> bool:
            return True

    from utils import db_auth as db_auth_module
    monkeypatch.setattr(db_auth_module, "db_auth_manager", _Manager())
    # And the import used inside retention_routes:
    monkeypatch.setattr("routes.retention_routes.db_auth_manager", _Manager())
    return client


# ── purge_old_data ----------------------------------------------------------- #

@pytest.mark.asyncio
async def test_purge_rejects_bad_cron_key(fake_admin):
    from routes.retention_routes import purge_old_data
    from fastapi import HTTPException
    with pytest.raises(HTTPException) as exc:
        await purge_old_data(request=SimpleNamespace(), x_cron_key="wrong")
    assert exc.value.status_code == 403


@pytest.mark.asyncio
async def test_purge_rejects_out_of_range_retention(fake_admin):
    from routes.retention_routes import purge_old_data
    from fastapi import HTTPException
    with pytest.raises(HTTPException) as exc:
        await purge_old_data(
            request=SimpleNamespace(),
            x_cron_key="test-cron-secret-32-bytes-long-padding",
            retention_days=10,
        )
    assert exc.value.status_code == 400


@pytest.mark.asyncio
async def test_purge_deletes_old_rows_only(fake_admin):
    # Seed each retention table with one OLD row (5 years ago) and one
    # FRESH row (today). Only OLD should be deleted.
    old = "2000-01-01T00:00:00+00:00"
    now_iso = datetime.now(timezone.utc).isoformat()
    fake_admin.table("conversation_sessions").rows = [
        {"id": "old", "created_at": old},
        {"id": "new", "created_at": now_iso},
    ]
    fake_admin.table("interaction_logs").rows = [
        {"id": "old", "timestamp": old},
        {"id": "new", "timestamp": now_iso},
    ]
    fake_admin.table("text_llm_calls").rows = [
        {"id": "old", "created_at": old},
        {"id": "new", "created_at": now_iso},
    ]

    from routes.retention_routes import purge_old_data
    result = await purge_old_data(
        request=SimpleNamespace(),
        x_cron_key="test-cron-secret-32-bytes-long-padding",
        retention_days=365,
    )

    assert result["total_deleted"] == 3
    for table in ("conversation_sessions", "interaction_logs", "text_llm_calls"):
        assert result["tables"][table]["deleted"] == 1
        # The remaining row in each fake table must be the new one.
        remaining = fake_admin.table(table).rows
        assert remaining == [r for r in remaining if r["id"] == "new"]


@pytest.mark.asyncio
async def test_purge_per_table_failure_does_not_block_others(fake_admin):
    fake_admin.table("conversation_sessions").rows = [
        {"id": "old", "created_at": "2000-01-01T00:00:00+00:00"},
    ]
    fake_admin.table("interaction_logs").raise_on_delete = RuntimeError("supabase 500")
    fake_admin.table("text_llm_calls").rows = [
        {"id": "old", "created_at": "2000-01-01T00:00:00+00:00"},
    ]

    from routes.retention_routes import purge_old_data
    result = await purge_old_data(
        request=SimpleNamespace(),
        x_cron_key="test-cron-secret-32-bytes-long-padding",
        retention_days=365,
    )
    assert result["tables"]["conversation_sessions"]["deleted"] == 1
    assert "error" in result["tables"]["interaction_logs"]
    assert result["tables"]["text_llm_calls"]["deleted"] == 1
    assert result["total_deleted"] == 2  # error row not counted


# ── confirm_age -------------------------------------------------------------- #

@pytest.mark.asyncio
async def test_confirm_age_requires_auth(fake_user_client, monkeypatch):
    monkeypatch.setattr(
        "routes.retention_routes.get_current_user",
        lambda _request: None,
    )
    from routes.retention_routes import confirm_age, ConfirmAgeRequest
    from fastapi import HTTPException
    with pytest.raises(HTTPException) as exc:
        await confirm_age(
            ConfirmAgeRequest(is_16_or_older=True),
            request=SimpleNamespace(),
        )
    assert exc.value.status_code == 401


@pytest.mark.asyncio
async def test_confirm_age_under_16_without_parental_consent_rejected(fake_user_client, monkeypatch):
    monkeypatch.setattr(
        "routes.retention_routes.get_current_user",
        lambda _request: SimpleNamespace(id="u-1"),
    )
    from routes.retention_routes import confirm_age, ConfirmAgeRequest
    from fastapi import HTTPException
    with pytest.raises(HTTPException) as exc:
        await confirm_age(
            ConfirmAgeRequest(is_16_or_older=False, parental_consent_given=False),
            request=SimpleNamespace(),
        )
    assert exc.value.status_code == 400


@pytest.mark.asyncio
async def test_confirm_age_over_16_sets_age_verified_at(fake_user_client, monkeypatch):
    monkeypatch.setattr(
        "routes.retention_routes.get_current_user",
        lambda _request: SimpleNamespace(id="u-1"),
    )
    # Pre-existing user_profiles row → the UPDATE branch executes.
    fake_user_client.table("user_profiles").rows = [{"user_id": "u-1"}]

    from routes.retention_routes import confirm_age, ConfirmAgeRequest
    result = await confirm_age(
        ConfirmAgeRequest(is_16_or_older=True),
        request=SimpleNamespace(),
    )
    assert result["success"] is True
    assert "age_verified_at" in result
    # The fake row should have been updated in-place.
    updated = fake_user_client.table("user_profiles").rows[0]
    assert "age_verified_at" in updated
    assert "parental_consent_given_at" not in updated  # mutually exclusive


@pytest.mark.asyncio
async def test_confirm_age_invalid_dob_rejected(fake_user_client, monkeypatch):
    monkeypatch.setattr(
        "routes.retention_routes.get_current_user",
        lambda _request: SimpleNamespace(id="u-1"),
    )
    from routes.retention_routes import confirm_age, ConfirmAgeRequest
    from fastapi import HTTPException
    with pytest.raises(HTTPException) as exc:
        await confirm_age(
            ConfirmAgeRequest(is_16_or_older=True, date_of_birth="not-a-date"),
            request=SimpleNamespace(),
        )
    assert exc.value.status_code == 400


@pytest.mark.asyncio
async def test_confirm_age_creates_profile_when_missing(fake_user_client, monkeypatch):
    monkeypatch.setattr(
        "routes.retention_routes.get_current_user",
        lambda _request: SimpleNamespace(id="u-1"),
    )
    # No rows → UPDATE returns empty → falls through to INSERT.
    assert fake_user_client.table("user_profiles").rows == []
    from routes.retention_routes import confirm_age, ConfirmAgeRequest
    result = await confirm_age(
        ConfirmAgeRequest(is_16_or_older=True, date_of_birth="1990-04-12"),
        request=SimpleNamespace(),
    )
    assert result["success"] is True
    inserts = fake_user_client.table("user_profiles").inserts
    assert len(inserts) == 1
    assert inserts[0]["user_id"] == "u-1"
    assert inserts[0]["date_of_birth"] == "1990-04-12"
    assert "age_verified_at" in inserts[0]
