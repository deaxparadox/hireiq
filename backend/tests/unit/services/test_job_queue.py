"""
Unit tests for the background job queue (services/job_queue.py).

Covers the public surface without hitting Supabase — we monkey-patch
get_shared_supabase_service_role to return a faked Supabase client whose
.table()...execute() chain we record + mutate in-memory.

Scope:
  - enqueue happy path returns the row
  - enqueue with idempotency_key collision returns None (no double insert)
  - _claim_next_job returns None when the queue is empty
  - register_handler + _execute_job marks a successful job 'done'
  - _execute_job retries with backoff on handler failure
  - _execute_job marks 'failed' once attempts >= max_attempts
"""

from __future__ import annotations

import asyncio
import pytest
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional


# ---- fake supabase client -------------------------------------------------- #

class _FakeQuery:
    """Records the chain so the test can assert what was attempted."""

    def __init__(self, store: "_FakeTable", op: str) -> None:
        self._store = store
        self._op = op  # 'select' | 'insert' | 'update'
        self._filters: List[tuple[str, str, Any]] = []
        self._payload: Optional[Dict[str, Any]] = None
        self._order: Optional[str] = None
        self._limit: Optional[int] = None

    # chainable
    def select(self, *_args, **_kwargs):
        self._op = "select"
        return self

    def insert(self, payload: Dict[str, Any]):
        self._op = "insert"
        self._payload = payload
        return self

    def update(self, payload: Dict[str, Any]):
        self._op = "update"
        self._payload = payload
        return self

    def eq(self, col: str, val: Any):
        self._filters.append(("eq", col, val))
        return self

    def lte(self, col: str, val: Any):
        self._filters.append(("lte", col, val))
        return self

    def lt(self, col: str, val: Any):
        self._filters.append(("lt", col, val))
        return self

    def order(self, col: str, *_args, **_kwargs):
        self._order = col
        return self

    def limit(self, n: int):
        self._limit = n
        return self

    # terminal
    def execute(self):
        return self._store.execute(
            op=self._op,
            payload=self._payload,
            filters=self._filters,
            order=self._order,
            limit=self._limit,
        )


class _ExecResult:
    def __init__(self, data: List[Dict[str, Any]]) -> None:
        self.data = data


class _FakeTable:
    def __init__(self) -> None:
        # Each row is a dict, indexed by 'id'.
        self.rows: List[Dict[str, Any]] = []
        # Capture every call for assertions.
        self.calls: List[Dict[str, Any]] = []

    def execute(self, *, op, payload, filters, order, limit):
        self.calls.append({"op": op, "payload": payload, "filters": filters, "order": order, "limit": limit})
        if op == "insert":
            # Idempotency check: if a row with same (job_type, idempotency_key)
            # exists AND key is set, raise to simulate a unique-violation.
            key = (payload or {}).get("idempotency_key")
            jtype = (payload or {}).get("job_type")
            if key is not None and any(
                r.get("job_type") == jtype and r.get("idempotency_key") == key
                for r in self.rows
            ):
                raise RuntimeError("duplicate key value violates unique constraint (23505)")
            row = {
                "id": payload.get("id") or f"job-{len(self.rows)+1}",
                "status": "pending",
                "attempts": 0,
                "max_attempts": payload.get("max_attempts", 3),
                "run_after": payload.get("run_after") or datetime.now(timezone.utc).isoformat(),
                **payload,
            }
            self.rows.append(row)
            return _ExecResult([row])

        # SELECT / UPDATE both narrow by filters.
        def matches(row: Dict[str, Any]) -> bool:
            for kind, col, val in filters:
                rv = row.get(col)
                if kind == "eq" and rv != val:
                    return False
                if kind == "lte" and not (rv is not None and rv <= val):
                    return False
                if kind == "lt" and not (rv is not None and rv < val):
                    return False
            return True

        matched = [r for r in self.rows if matches(r)]
        if order:
            matched.sort(key=lambda r: r.get(order) or "")
        if limit is not None:
            matched = matched[:limit]

        if op == "select":
            return _ExecResult([{k: v for k, v in r.items()} for r in matched])

        if op == "update":
            updated: List[Dict[str, Any]] = []
            for row in matched:
                row.update(payload or {})
                updated.append({k: v for k, v in row.items()})
            return _ExecResult(updated)

        return _ExecResult([])


class _FakeClient:
    def __init__(self, table: _FakeTable) -> None:
        self._table = table

    def table(self, name: str) -> _FakeQuery:
        assert name == "background_jobs", f"unexpected table: {name}"
        return _FakeQuery(self._table, op="select")


# ---- fixtures -------------------------------------------------------------- #

@pytest.fixture
def fake_table(monkeypatch):
    """Patch get_shared_supabase_service_role to return our fake client."""
    table = _FakeTable()
    fake = _FakeClient(table)

    def _get_shared_supabase_service_role():
        return fake, None

    # Patch at the import sites the module uses (inside-function imports).
    monkeypatch.setattr(
        "utils.db_auth.get_shared_supabase_service_role",
        _get_shared_supabase_service_role,
    )
    return table


@pytest.fixture(autouse=True)
def _isolate_handlers():
    """Each test gets a clean handler registry."""
    from services import job_queue
    saved = dict(job_queue.JOB_HANDLERS)
    job_queue.JOB_HANDLERS.clear()
    yield
    job_queue.JOB_HANDLERS.clear()
    job_queue.JOB_HANDLERS.update(saved)


# ---- tests ----------------------------------------------------------------- #

@pytest.mark.asyncio
async def test_enqueue_returns_row(fake_table):
    from services.job_queue import enqueue
    row = await enqueue("send_test_email", {"to": "x@example.com"}, max_attempts=5)
    assert row is not None
    assert row["job_type"] == "send_test_email"
    assert row["payload"] == {"to": "x@example.com"}
    assert row["max_attempts"] == 5
    assert len(fake_table.rows) == 1


@pytest.mark.asyncio
async def test_enqueue_idempotency_collision_returns_none(fake_table):
    from services.job_queue import enqueue
    first = await enqueue("diff_saved_search", {"q": "ml"}, idempotency_key="user-42-daily")
    second = await enqueue("diff_saved_search", {"q": "ml"}, idempotency_key="user-42-daily")
    assert first is not None
    assert second is None
    assert len(fake_table.rows) == 1


@pytest.mark.asyncio
async def test_enqueue_idempotency_different_key_no_collision(fake_table):
    from services.job_queue import enqueue
    first = await enqueue("diff_saved_search", {}, idempotency_key="user-1")
    second = await enqueue("diff_saved_search", {}, idempotency_key="user-2")
    assert first is not None
    assert second is not None
    assert len(fake_table.rows) == 2


@pytest.mark.asyncio
async def test_claim_next_returns_none_when_empty(fake_table):
    from services.job_queue import _claim_next_job
    result = await _claim_next_job("worker-1")
    assert result is None


@pytest.mark.asyncio
async def test_handler_success_marks_done(fake_table):
    from services.job_queue import enqueue, register_handler, _claim_next_job, _execute_job

    seen: List[Dict[str, Any]] = []

    @register_handler("ping")
    async def _ping(payload, user_id):
        seen.append({"payload": payload, "user_id": user_id})

    await enqueue("ping", {"x": 1}, user_id="user-1")
    claimed = await _claim_next_job("w-1")
    assert claimed is not None
    assert claimed["status"] == "running"
    assert claimed["attempts"] == 1

    await _execute_job(claimed)
    assert len(seen) == 1
    assert seen[0]["payload"] == {"x": 1}
    assert seen[0]["user_id"] == "user-1"
    # Row should now be 'done'.
    assert fake_table.rows[0]["status"] == "done"


@pytest.mark.asyncio
async def test_handler_failure_retries_with_backoff(fake_table):
    from services.job_queue import enqueue, register_handler, _claim_next_job, _execute_job

    @register_handler("flaky")
    async def _flaky(payload, user_id):
        raise RuntimeError("boom")

    await enqueue("flaky", {}, max_attempts=3)

    # First attempt: handler raises -> status flips back to pending,
    # attempts=1, run_after pushed into the future.
    claimed_1 = await _claim_next_job("w-1")
    assert claimed_1 is not None
    await _execute_job(claimed_1)
    row = fake_table.rows[0]
    assert row["status"] == "pending"
    assert row["attempts"] == 1
    # run_after pushed forward — coarse check via parsing.
    assert datetime.fromisoformat(row["run_after"]) > datetime.now(timezone.utc)


@pytest.mark.asyncio
async def test_handler_terminal_failure_after_max_attempts(fake_table):
    from services.job_queue import enqueue, register_handler, _claim_next_job, _execute_job

    @register_handler("always_fails")
    async def _af(payload, user_id):
        raise RuntimeError("nope")

    await enqueue("always_fails", {}, max_attempts=2)

    # Attempt 1
    job = await _claim_next_job("w-1")
    await _execute_job(job)
    assert fake_table.rows[0]["status"] == "pending"
    assert fake_table.rows[0]["attempts"] == 1

    # Force run_after to now so claim_next picks it up immediately.
    fake_table.rows[0]["run_after"] = datetime.now(timezone.utc).isoformat()

    # Attempt 2 — should fail terminally.
    job = await _claim_next_job("w-1")
    await _execute_job(job)
    assert fake_table.rows[0]["status"] == "failed"
    assert fake_table.rows[0]["attempts"] == 2
    assert "RuntimeError" in (fake_table.rows[0].get("last_error") or "")


@pytest.mark.asyncio
async def test_missing_handler_records_error(fake_table):
    from services.job_queue import enqueue, _claim_next_job, _execute_job
    await enqueue("unregistered_type", {}, max_attempts=1)
    job = await _claim_next_job("w-1")
    await _execute_job(job)
    assert fake_table.rows[0]["status"] == "failed"
    assert "no handler" in (fake_table.rows[0].get("last_error") or "").lower()
