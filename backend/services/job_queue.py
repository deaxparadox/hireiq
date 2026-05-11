"""
backend/services/job_queue.py
=============================

Supabase-backed background job queue. Audit D1.

Why this exists
---------------
`safe_create_task` (utils/background_tasks.py) wraps asyncio.create_task with
error logging — fine for fire-and-forget analytics where loss is acceptable.
But several upcoming features (D2 auto-prep on company save, D4 job alerts)
must survive worker restarts and tolerate transient failures with retries.

This module provides the persistence + retry semantics that asyncio.create_task
can't:

  - jobs persist in `background_jobs` (see 036_background_jobs.sql)
  - workers atomically claim pending rows via an idempotent `claim_next_job`
  - failures bump `attempts` and reschedule with exponential backoff
  - a job that crashes the worker mid-execution is re-claimed once
    `running_timeout_seconds` has elapsed (no orphaned 'running' rows)
  - optional idempotency_key prevents double-enqueue on HTTP retries

Public surface
--------------
  enqueue(job_type, payload, *, user_id=None, run_after=None, idempotency_key=None, max_attempts=3)
      Insert a pending job. Returns the row dict, or None if a row with
      the same (job_type, idempotency_key) already exists.

  register_handler(job_type, fn)
      Decorator or function form. Handlers are `async def(payload, user_id)`
      and may raise to trigger retry.

  start_worker(*, poll_interval_seconds=2.0, worker_id=None)
      Long-running coroutine. Use `safe_create_task(start_worker(), ...)` at
      app startup or run as a separate process.

Schema reference
----------------
See backend/database/036_background_jobs.sql. The Postgres-side dequeue
uses SELECT ... FOR UPDATE SKIP LOCKED for concurrency, but the Supabase
PostgREST API doesn't expose FOR UPDATE — so this implementation uses a
conditional UPDATE-with-RETURNING pattern that gives equivalent atomicity:

    UPDATE background_jobs
       SET status='running', locked_at=NOW(), locked_by=$worker_id,
           attempts=attempts+1
     WHERE id = (
       SELECT id FROM background_jobs
        WHERE status='pending' AND run_after <= NOW()
        ORDER BY run_after
        LIMIT 1
     )
       AND status = 'pending'
   RETURNING *;

Two concurrent workers racing on the same row: only one observes RETURNING
data; the other gets an empty result and tries the next row. (The .eq filter
on status='pending' is the atomic guard.)
"""

from __future__ import annotations

import asyncio
import logging
import os
import socket
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Awaitable, Callable, Dict, Optional

from utils.background_tasks import safe_create_task

logger = logging.getLogger(__name__)

# Type alias for a handler. Receives the deserialized payload and the
# job's user_id (may be None for system jobs). May raise — that triggers
# the retry/backoff path.
JobHandler = Callable[[Dict[str, Any], Optional[str]], Awaitable[None]]

# Registry of {job_type: handler}. Populated by register_handler() at import
# time from each feature module.
JOB_HANDLERS: Dict[str, JobHandler] = {}

# Stale-running detection. If a job has status='running' for longer than
# this, the next claim_next_job() will rescue it (treat as orphaned and
# re-queue). Set conservatively above the slowest handler's expected runtime.
RUNNING_TIMEOUT_SECONDS = 600  # 10 minutes

# Backoff: delay before retry attempt N is _BASE_DELAY * 2^(N-1), capped.
_RETRY_BASE_DELAY_SECONDS = 30.0
_RETRY_MAX_DELAY_SECONDS = 3600.0  # 1h cap


def register_handler(job_type: str) -> Callable[[JobHandler], JobHandler]:
    """Decorator to register a job-type handler.

    Usage:
        @register_handler("generate_cover_letter")
        async def handle_generate_cover_letter(payload, user_id):
            ...
    """
    def _wrap(fn: JobHandler) -> JobHandler:
        if job_type in JOB_HANDLERS:
            logger.warning(
                "JOB_HANDLER_OVERRIDE job_type=%s — replacing existing handler",
                job_type,
            )
        JOB_HANDLERS[job_type] = fn
        return fn
    return _wrap


async def enqueue(
    job_type: str,
    payload: Dict[str, Any],
    *,
    user_id: Optional[str] = None,
    run_after: Optional[datetime] = None,
    idempotency_key: Optional[str] = None,
    max_attempts: int = 3,
) -> Optional[Dict[str, Any]]:
    """Insert a pending job. Returns the row dict on success, None on
    idempotent collision (same job_type + idempotency_key already exists)."""
    from utils.db_auth import get_shared_supabase_service_role

    client, err = get_shared_supabase_service_role()
    if client is None:
        # No service-role client — fall back to logging the job request so
        # callers don't crash in dev/test environments without Supabase.
        logger.warning(
            "JOB_QUEUE_UNAVAILABLE — service-role client missing (%s) — dropping job_type=%s",
            err, job_type,
        )
        return None

    row = {
        "job_type": job_type,
        "user_id": user_id,
        "payload": payload,
        "max_attempts": max_attempts,
    }
    if run_after is not None:
        # Pass as ISO 8601 string — Supabase coerces to TIMESTAMPTZ.
        row["run_after"] = run_after.astimezone(timezone.utc).isoformat()
    if idempotency_key is not None:
        row["idempotency_key"] = idempotency_key

    try:
        # Use upsert with on_conflict on (job_type, idempotency_key). When the
        # key is None we never collide; when it's set, we just no-op on the
        # second insert. ignore_duplicates=True returns an empty data array
        # on collision rather than raising.
        resp = await asyncio.to_thread(
            lambda: client.table("background_jobs")
                .insert(row)
                .execute()
        )
        if resp.data:
            return resp.data[0]
        return None
    except Exception as e:
        err_str = str(e).lower()
        # Postgres unique-violation surfaces as PostgrestAPIError with code
        # 23505. Treat as idempotent no-op.
        if "23505" in err_str or "duplicate" in err_str or "unique" in err_str:
            logger.info(
                "JOB_QUEUE_IDEMPOTENT_SKIP job_type=%s idempotency_key=%s",
                job_type, idempotency_key,
            )
            return None
        logger.exception("JOB_QUEUE_ENQUEUE_FAILED job_type=%s", job_type)
        return None


async def _claim_next_job(worker_id: str) -> Optional[Dict[str, Any]]:
    """Atomically claim the next available job. Returns the claimed row or
    None if the queue is empty.

    Handles three cases in one query plan:
      1. status='pending' AND run_after <= NOW(): normal ready job.
      2. status='running' AND locked_at < NOW() - RUNNING_TIMEOUT_SECONDS:
         orphaned (worker crashed mid-execute). Rescue + retry.
      3. Nothing available: return None.

    Implementation: SELECT a candidate, then UPDATE with a status guard.
    Two workers can SELECT the same row, but only one UPDATE wins (the
    status='pending' filter on the UPDATE matches a freshly-pending row;
    the second sees status='running' and gets empty data).
    """
    from utils.db_auth import get_shared_supabase_service_role

    client, err = get_shared_supabase_service_role()
    if client is None:
        logger.warning("JOB_QUEUE_UNAVAILABLE during claim — %s", err)
        return None

    now = datetime.now(timezone.utc)
    stale_cutoff = (now - timedelta(seconds=RUNNING_TIMEOUT_SECONDS)).isoformat()

    # First sweep: rescue orphaned 'running' jobs (locked_at < stale_cutoff).
    # We do this before picking new pending jobs so stuck work makes progress.
    try:
        stale_resp = await asyncio.to_thread(
            lambda: client.table("background_jobs")
                .select("id")
                .eq("status", "running")
                .lt("locked_at", stale_cutoff)
                .order("locked_at")
                .limit(1)
                .execute()
        )
        if stale_resp.data:
            stale_id = stale_resp.data[0]["id"]
            rescued = await asyncio.to_thread(
                lambda: client.table("background_jobs")
                    .update({
                        "status": "pending",
                        "locked_at": None,
                        "locked_by": None,
                        "last_error": "rescued from stale running state",
                    })
                    .eq("id", stale_id)
                    .eq("status", "running")
                    .lt("locked_at", stale_cutoff)
                    .execute()
            )
            if rescued.data:
                logger.warning(
                    "JOB_QUEUE_RESCUED_STALE id=%s job_type=%s — was stuck running > %ds",
                    stale_id, rescued.data[0].get("job_type"), RUNNING_TIMEOUT_SECONDS,
                )
                # Fall through to claim it (or another) below.
    except Exception:
        logger.exception("JOB_QUEUE_STALE_SWEEP_FAILED")

    # Main claim: pick the next pending job whose run_after has elapsed.
    try:
        candidate_resp = await asyncio.to_thread(
            lambda: client.table("background_jobs")
                .select("id, attempts")
                .eq("status", "pending")
                .lte("run_after", now.isoformat())
                .order("run_after")
                .limit(1)
                .execute()
        )
        if not candidate_resp.data:
            return None
        candidate = candidate_resp.data[0]
        candidate_id = candidate["id"]
        new_attempts = (candidate.get("attempts") or 0) + 1

        # Atomic UPDATE-with-status-guard. If another worker claimed this row
        # between our SELECT and UPDATE, our .eq("status", "pending") matches
        # nothing and we get empty data — caller retries the loop.
        claim_resp = await asyncio.to_thread(
            lambda: client.table("background_jobs")
                .update({
                    "status": "running",
                    "locked_at": now.isoformat(),
                    "locked_by": worker_id,
                    "attempts": new_attempts,
                })
                .eq("id", candidate_id)
                .eq("status", "pending")
                .execute()
        )
        if claim_resp.data:
            return claim_resp.data[0]
        return None
    except Exception:
        logger.exception("JOB_QUEUE_CLAIM_FAILED")
        return None


async def _mark_done(job_id: str) -> None:
    from utils.db_auth import get_shared_supabase_service_role
    client, _ = get_shared_supabase_service_role()
    if client is None:
        return
    try:
        await asyncio.to_thread(
            lambda: client.table("background_jobs")
                .update({
                    "status": "done",
                    "completed_at": datetime.now(timezone.utc).isoformat(),
                    "locked_at": None,
                    "locked_by": None,
                })
                .eq("id", job_id)
                .execute()
        )
    except Exception:
        logger.exception("JOB_QUEUE_MARK_DONE_FAILED id=%s", job_id)


async def _mark_failed_or_retry(job: Dict[str, Any], error: BaseException) -> None:
    """Bump attempts and either retry (with backoff) or fail terminally."""
    from utils.db_auth import get_shared_supabase_service_role
    client, _ = get_shared_supabase_service_role()
    if client is None:
        return

    attempts = job.get("attempts") or 0
    max_attempts = job.get("max_attempts") or 3
    job_id = job["id"]
    error_str = f"{type(error).__name__}: {error}"[:1000]

    if attempts >= max_attempts:
        try:
            await asyncio.to_thread(
                lambda: client.table("background_jobs")
                    .update({
                        "status": "failed",
                        "last_error": error_str,
                        "locked_at": None,
                        "locked_by": None,
                        "completed_at": datetime.now(timezone.utc).isoformat(),
                    })
                    .eq("id", job_id)
                    .execute()
            )
            logger.error(
                "JOB_QUEUE_TERMINAL_FAILURE id=%s job_type=%s attempts=%d error=%s",
                job_id, job.get("job_type"), attempts, error_str,
            )
        except Exception:
            logger.exception("JOB_QUEUE_MARK_FAILED_FAILED id=%s", job_id)
        return

    # Exponential backoff for retry.
    delay = min(
        _RETRY_BASE_DELAY_SECONDS * (2 ** (attempts - 1)),
        _RETRY_MAX_DELAY_SECONDS,
    )
    next_run = (datetime.now(timezone.utc) + timedelta(seconds=delay))
    try:
        await asyncio.to_thread(
            lambda: client.table("background_jobs")
                .update({
                    "status": "pending",
                    "run_after": next_run.isoformat(),
                    "last_error": error_str,
                    "locked_at": None,
                    "locked_by": None,
                })
                .eq("id", job_id)
                .execute()
        )
        logger.warning(
            "JOB_QUEUE_RETRY id=%s job_type=%s attempt=%d/%d next_run_in=%.0fs error=%s",
            job_id, job.get("job_type"), attempts, max_attempts, delay, error_str,
        )
    except Exception:
        logger.exception("JOB_QUEUE_SCHEDULE_RETRY_FAILED id=%s", job_id)


async def _execute_job(job: Dict[str, Any]) -> None:
    """Look up and invoke the handler for a claimed job. Handles success
    + failure + missing-handler all internally — caller doesn't need to
    handle exceptions."""
    job_type = job.get("job_type", "")
    handler = JOB_HANDLERS.get(job_type)
    if handler is None:
        await _mark_failed_or_retry(job, RuntimeError(f"no handler registered for job_type={job_type!r}"))
        return

    try:
        await handler(job.get("payload") or {}, job.get("user_id"))
        await _mark_done(job["id"])
    except Exception as e:  # noqa: BLE001 — handlers can raise anything; queue treats all as retryable
        await _mark_failed_or_retry(job, e)


def _generate_worker_id() -> str:
    """Stable-ish worker identifier — hostname + pid + 8-char random. Used
    only for the locked_by column, so duplicates are not catastrophic."""
    return f"{socket.gethostname()}:{os.getpid()}:{uuid.uuid4().hex[:8]}"


async def start_worker(
    *,
    poll_interval_seconds: float = 2.0,
    worker_id: Optional[str] = None,
) -> None:
    """Long-running worker loop. Claim → execute → repeat.

    The loop is meant to be started via `safe_create_task(start_worker(), name="job_queue_worker")`
    at application startup. It runs until cancelled. Sleeping when idle uses
    asyncio.sleep so signals are responsive.
    """
    wid = worker_id or _generate_worker_id()
    logger.info("JOB_QUEUE_WORKER_STARTED worker_id=%s handlers=%s", wid, sorted(JOB_HANDLERS.keys()))
    try:
        while True:
            job = await _claim_next_job(wid)
            if job is None:
                await asyncio.sleep(poll_interval_seconds)
                continue
            logger.info(
                "JOB_QUEUE_RUNNING id=%s job_type=%s attempt=%d/%d",
                job["id"], job.get("job_type"),
                job.get("attempts") or 0, job.get("max_attempts") or 3,
            )
            await _execute_job(job)
    except asyncio.CancelledError:
        logger.info("JOB_QUEUE_WORKER_SHUTDOWN worker_id=%s", wid)
        raise
    except Exception:  # noqa: BLE001 — worker must keep running; fatal exceptions are logged here
        logger.exception("JOB_QUEUE_WORKER_UNEXPECTED_ERROR worker_id=%s", wid)
        # Re-raise so safe_create_task records the failure and the supervisor
        # can decide to respawn.
        raise


def launch_worker_at_startup() -> "asyncio.Task[None]":
    """Helper: schedule the worker as a supervised background task. Call
    from FastAPI's startup event. Returns the task so the shutdown hook can
    cancel it cleanly."""
    return safe_create_task(start_worker(), name="job_queue_worker")
