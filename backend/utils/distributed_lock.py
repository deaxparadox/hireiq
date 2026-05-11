"""
backend/utils/distributed_lock.py
=================================

Lightweight async distributed locks via Redis. Audit D3.

Why this exists
---------------
Several flows ran `SELECT … then INSERT/UPDATE` against Supabase with no
inter-request lock. Two concurrent callers can both pass the SELECT and
both perform side effects (an extra Resend send, a double-claimed
referral conversion, etc.). The audit's reference fix was a Postgres
`pg_advisory_lock`, but Supabase's PostgREST is connection-less so we
can't keep a server-side lock across two HTTP round-trips.

A Redis `SET key value NX EX ttl` is the equivalent for a stateless
backend: atomic acquire-or-fail, with a TTL that bounds liveness loss
if the holder crashes between acquire and release.

Graceful degradation
--------------------
Redis is a soft dependency (REDIS_URL may be unset in dev). When
unavailable, `acquire_lock` yields `True` (no-op lock) so callers fall
back to whatever DB-level guarantees exist:

  - sent_emails has UNIQUE (user_id, to_email, sent_at) from C4
  - referral_clicks already uses atomic UPDATE-WHERE from D5
  - background_jobs uses UNIQUE (job_type, idempotency_key) from D1

The lock is a defense-in-depth layer — it eliminates the race window
that would otherwise let two side effects fire before the DB caught
the second. The DB-level guards still catch the second writer if
Redis is down.

Usage
-----
    async with acquire_lock("email:send:" + user_id + ":" + to_email,
                            ttl_seconds=10) as got_lock:
        if not got_lock:
            return EmailResult(success=False, error="Another send is in flight")
        # ...do the side effect...
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import AsyncIterator, Optional

logger = logging.getLogger(__name__)

# Prefix all locks so we can clear them from Redis (FLUSHDB / KEYS lock:*)
# without nuking other state.
_LOCK_KEY_PREFIX = "lock:"


@asynccontextmanager
async def acquire_lock(
    key: str,
    *,
    ttl_seconds: int = 10,
) -> AsyncIterator[bool]:
    """Async context manager. Yields True if the caller now holds the lock,
    False if another caller already holds it.

    Args:
        key: Logical lock name (no prefix needed — applied internally).
        ttl_seconds: Auto-expiry on the Redis key. The holder is expected to
            finish well within this window; the TTL is a liveness fallback
            for crashed holders.

    Behaviour when Redis is unavailable:
        Yields True (no-op lock). Callers MUST rely on a downstream
        DB-level guard for the rare double-fire case.

    The lock is released in the finally block. If `delete` fails (e.g.
    Redis disconnected mid-flow) the TTL handles eventual release.
    """
    from utils.redis_client import get_redis

    full_key = f"{_LOCK_KEY_PREFIX}{key}"
    redis = None
    acquired = False
    try:
        redis = await get_redis()
    except Exception as e:
        logger.warning("DISTRIBUTED_LOCK_REDIS_INIT_FAILED key=%s error=%s", key, e)

    if redis is None:
        # Redis unavailable — degrade to no-op lock.
        logger.debug("DISTRIBUTED_LOCK_NOOP key=%s (Redis unavailable)", key)
        yield True
        return

    try:
        # SET key value NX EX ttl — atomic in a single round trip.
        # redis.asyncio.set returns None on NX collision, True on success.
        # decode_responses=True is set in redis_client._init_redis() so the
        # return type is plain str/None.
        acquired = bool(await redis.set(full_key, "1", nx=True, ex=ttl_seconds))
        yield acquired
    finally:
        if acquired and redis is not None:
            try:
                await redis.delete(full_key)
            except Exception as e:
                # Lock will still expire via TTL; don't bubble the cleanup
                # error to callers.
                logger.warning("DISTRIBUTED_LOCK_RELEASE_FAILED key=%s error=%s", key, e)
