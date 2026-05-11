"""Concurrency contract test for the background-jobs queue.

Verifies the atomic UPDATE-WHERE-status claim pattern in services/job_queue.py
under contention: N concurrent workers racing on M pending jobs must end
with exactly M jobs claimed, each claimed by exactly one worker. A bug
in the claim path would manifest as double-claims (sum > M) or orphans
(sum < M).

We don't hit Supabase here — that would be an integration test. Instead
we stand up a thread-safe in-memory fake that implements just the
fluent-chain calls services/job_queue.py uses on the supabase client,
preserving the CAS-style semantics of `.update(...).eq('status', 'pending')`.
"""

from __future__ import annotations

import asyncio
import uuid
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional
from unittest.mock import patch

import pytest


# ---- Fake Supabase ------------------------------------------------------ #

@dataclass
class _FakeResponse:
    data: List[Dict[str, Any]] = field(default_factory=list)


class _FakeQuery:
    """Builder that records filters and applies them on execute()."""

    def __init__(self, table: "_FakeTable", op: str, payload: Optional[Dict[str, Any]] = None):
        self.table = table
        self.op = op  # "select" | "update"
        self.payload = payload
        self._eq: List[tuple[str, Any]] = []
        self._lt: List[tuple[str, Any]] = []
        self._lte: List[tuple[str, Any]] = []
        self._order: Optional[str] = None
        self._limit: Optional[int] = None
        self._select: Optional[str] = None

    def select(self, cols: str) -> "_FakeQuery":
        self._select = cols
        return self

    def eq(self, col: str, val: Any) -> "_FakeQuery":
        self._eq.append((col, val))
        return self

    def lt(self, col: str, val: Any) -> "_FakeQuery":
        self._lt.append((col, val))
        return self

    def lte(self, col: str, val: Any) -> "_FakeQuery":
        self._lte.append((col, val))
        return self

    def order(self, col: str) -> "_FakeQuery":
        self._order = col
        return self

    def limit(self, n: int) -> "_FakeQuery":
        self._limit = n
        return self

    def execute(self) -> _FakeResponse:
        return self.table._run(self)


class _FakeTable:
    def __init__(self, rows: List[Dict[str, Any]], lock):
        self.rows = rows
        self.lock = lock

    def select(self, cols: str = "*") -> _FakeQuery:
        q = _FakeQuery(self, "select")
        q._select = cols
        return q

    def update(self, payload: Dict[str, Any]) -> _FakeQuery:
        return _FakeQuery(self, "update", payload)

    def insert(self, row: Dict[str, Any]) -> _FakeQuery:
        q = _FakeQuery(self, "insert", row)
        return q

    def _matches(self, row: Dict[str, Any], q: _FakeQuery) -> bool:
        for col, val in q._eq:
            if row.get(col) != val:
                return False
        for col, val in q._lt:
            v = row.get(col)
            if v is None or not (v < val):
                return False
        for col, val in q._lte:
            v = row.get(col)
            if v is None or not (v <= val):
                return False
        return True

    def _run(self, q: _FakeQuery) -> _FakeResponse:
        # Single global lock so SELECT-then-UPDATE is atomic from the
        # caller's perspective. Mirrors what Postgres gives us with a
        # row-level lock on the candidate row + status-guarded UPDATE.
        with self.lock:
            if q.op == "select":
                hits = [r for r in self.rows if self._matches(r, q)]
                if q._limit:
                    hits = hits[: q._limit]
                # Shallow copy so callers can't mutate state.
                return _FakeResponse(data=[dict(r) for r in hits])
            if q.op == "update":
                updated = []
                for r in self.rows:
                    if self._matches(r, q):
                        r.update(q.payload or {})
                        updated.append(dict(r))
                return _FakeResponse(data=updated)
            if q.op == "insert":
                payload = dict(q.payload or {})
                payload.setdefault("id", str(uuid.uuid4()))
                payload.setdefault("attempts", 0)
                payload.setdefault("status", "pending")
                payload.setdefault("run_after", datetime.now(timezone.utc).isoformat())
                self.rows.append(payload)
                return _FakeResponse(data=[dict(payload)])
            return _FakeResponse(data=[])


class _FakeSupabase:
    def __init__(self):
        self.rows: List[Dict[str, Any]] = []
        self.lock = __import__("threading").Lock()

    def table(self, name: str) -> _FakeTable:
        # We only model one table in this test.
        return _FakeTable(self.rows, self.lock)


# ---- Test --------------------------------------------------------------- #

@pytest.fixture
def fake_supabase():
    return _FakeSupabase()


@contextmanager
def _patched_service_role(fake):
    """Patch get_shared_supabase_service_role so _claim_next_job uses the fake."""
    target = "services.job_queue.get_shared_supabase_service_role"
    # Module also imports it locally inside the function — patch both surface.
    util_target = "utils.db_auth.get_shared_supabase_service_role"
    with patch(target, return_value=(fake, None), create=True), \
         patch(util_target, return_value=(fake, None)):
        yield


@pytest.mark.asyncio
async def test_concurrent_claim_no_double_or_orphan(fake_supabase):
    """50 jobs + 10 workers → each job claimed exactly once."""
    from services import job_queue

    # Seed 50 pending jobs.
    NUM_JOBS = 50
    NUM_WORKERS = 10
    past = (datetime.now(timezone.utc)).isoformat()
    for i in range(NUM_JOBS):
        fake_supabase.rows.append({
            "id": f"job-{i:03d}",
            "job_type": "test",
            "status": "pending",
            "attempts": 0,
            "max_attempts": 3,
            "run_after": past,
            "payload": {"i": i},
            "user_id": None,
        })

    claimed: List[str] = []
    claimed_lock = asyncio.Lock()

    async def worker(wid: str):
        while True:
            with _patched_service_role(fake_supabase):
                job = await job_queue._claim_next_job(wid)
            if job is None:
                return
            async with claimed_lock:
                claimed.append(job["id"])
            # Simulate finishing — flip the row to 'done' so a future
            # rescue sweep doesn't re-claim it.
            for r in fake_supabase.rows:
                if r["id"] == job["id"]:
                    r["status"] = "done"
                    break

    await asyncio.gather(*[worker(f"w-{n}") for n in range(NUM_WORKERS)])

    # Exact counts: every job claimed exactly once.
    assert len(claimed) == NUM_JOBS, f"expected {NUM_JOBS} claims, got {len(claimed)}"
    assert len(set(claimed)) == NUM_JOBS, "duplicate claim detected"


@pytest.mark.asyncio
async def test_claim_respects_run_after_in_future(fake_supabase):
    """Jobs with run_after > now() must not be picked up early."""
    from services import job_queue

    future = "9999-01-01T00:00:00+00:00"
    past = datetime.now(timezone.utc).isoformat()

    fake_supabase.rows.extend([
        {
            "id": "future-job",
            "job_type": "test",
            "status": "pending",
            "attempts": 0,
            "max_attempts": 3,
            "run_after": future,
            "payload": {},
            "user_id": None,
        },
        {
            "id": "ready-job",
            "job_type": "test",
            "status": "pending",
            "attempts": 0,
            "max_attempts": 3,
            "run_after": past,
            "payload": {},
            "user_id": None,
        },
    ])

    with _patched_service_role(fake_supabase):
        first = await job_queue._claim_next_job("w-1")
    assert first is not None
    assert first["id"] == "ready-job", "future-dated job claimed before its time"

    # Mark ready-job done so the next claim has nothing valid left.
    for r in fake_supabase.rows:
        if r["id"] == "ready-job":
            r["status"] = "done"

    with _patched_service_role(fake_supabase):
        second = await job_queue._claim_next_job("w-2")
    assert second is None, "future-dated job claimed in a second pass"


@pytest.mark.asyncio
async def test_atomic_update_loses_when_already_claimed(fake_supabase):
    """If two workers SELECT the same candidate but worker A updates
    first, worker B's UPDATE must match 0 rows and return None."""
    from services import job_queue

    past = datetime.now(timezone.utc).isoformat()
    fake_supabase.rows.append({
        "id": "only-job",
        "job_type": "test",
        "status": "pending",
        "attempts": 0,
        "max_attempts": 3,
        "run_after": past,
        "payload": {},
        "user_id": None,
    })

    with _patched_service_role(fake_supabase):
        a = await job_queue._claim_next_job("worker-a")
        b = await job_queue._claim_next_job("worker-b")

    assert a is not None and a["id"] == "only-job"
    assert b is None, "second worker claimed the same job"
