"""
Redis client with graceful degradation.

When REDIS_URL is set, returns a real redis.asyncio client.
When REDIS_URL is absent or the connection fails, all operations silently
no-op so the rest of the application continues without Redis.
"""

import logging
import time
from typing import Optional

logger = logging.getLogger(__name__)

_redis = None
_redis_available: bool = False

# ── In-process JTI revocation cache ──────────────────────────────────────────
# Tokens are written to the revocation list once (on logout) but checked on
# every authenticated request. Hitting Redis on every request is wasteful —
# the read:write ratio is thousands:1.
#
# Design: cache the result of each Redis check locally per worker process.
# - "not revoked" → cached 60s. Window where a revoked token on a different
#   uvicorn worker is still accepted after logout. Acceptable trade-off.
# - "revoked"     → cached 3700s (exceeds Supabase access_token max lifetime
#   of 3600s). A revoked token stays revoked within this worker.
#
# On blacklist_jti (logout), the local cache is updated immediately for the
# current worker. Other workers see the revocation within 60s when their
# "not revoked" entries expire and they re-check Redis.
#
# Multi-worker note: Railway prod runs up to min(cpu*2+1, 17) workers.
# Each has its own in-process cache. The 60s window is the known, accepted
# trade-off for local caching of revocation state.
_jti_cache: dict[str, tuple[bool, float]] = {}  # jti → (is_revoked, expires_monotonic)
_JTI_NOT_REVOKED_TTL = 60.0    # seconds to cache a "clean" token
_JTI_IS_REVOKED_TTL = 3700.0   # seconds to cache a revoked token (> Supabase token max)
_JTI_CACHE_MAX = 5000           # max entries before evicting expired items


def _evict_expired_jti_entries(now: float) -> None:
    expired = [k for k, (_, exp) in _jti_cache.items() if exp <= now]
    for k in expired:
        del _jti_cache[k]


async def get_redis():
    """Return the shared Redis client, or None if unavailable."""
    global _redis, _redis_available
    if _redis is not None:
        return _redis
    if not _redis_available and _redis is None:
        await _init_redis()
    return _redis


def _normalize_redis_url(url: str) -> str:
    """Accept the URL forms we've seen in production envs:

      - 'redis://...'                  → returned as-is
      - 'rediss://...'                 → returned as-is
      - 'host:port'                    → prefixed with 'redis://' (most
        Redis Cloud + Heroku one-line copies omit the scheme).
      - 'host:port' with REDIS_PASSWORD set in env → wraps as
        'redis://default:<password>@host:port'.

    Returns the input unchanged when it already has a recognised scheme.
    Returns '' for empty input (Redis is disabled).
    """
    import os
    url = (url or "").strip()
    if not url:
        return ""
    lower = url.lower()
    if lower.startswith(("redis://", "rediss://", "unix://")):
        return url
    # No scheme. Optionally fold in REDIS_PASSWORD when present so a
    # `REDIS_URL=host:port` + `REDIS_PASSWORD=…` split config works
    # without a code change. Don't use REDIS_API_KEY here — that's the
    # management API key for Redis Cloud, NOT the database password.
    password = os.getenv("REDIS_PASSWORD", "").strip()
    if password:
        # 'default' is Redis 6+ standard ACL username for the auto-created user.
        return f"redis://default:{password}@{url}"
    return f"redis://{url}"


async def _init_redis():
    global _redis, _redis_available
    from config.settings import settings
    raw_url = settings.redis_url
    if not raw_url:
        logger.info("REDIS_URL not set — Redis disabled (in-memory fallback active)")
        _redis_available = False
        return
    url = _normalize_redis_url(raw_url)
    try:
        import redis.asyncio as aioredis
        client = aioredis.from_url(
            url,
            decode_responses=True,
            socket_connect_timeout=1,
            socket_timeout=1,
            retry_on_timeout=False,
            max_connections=5,
        )
        await client.ping()
        _redis = client
        _redis_available = True
        logger.info("Redis connected: %s", url.split("@")[-1])
    except Exception as e:
        # Categorise the failure so the next developer / next deploy
        # knows exactly which env var to fix instead of seeing a vague
        # "Redis unavailable".
        err_str = str(e).lower()
        if "must specify one of the following schemes" in err_str:
            logger.warning(
                "Redis URL malformed (%s). REDIS_URL must start with 'redis://' or "
                "'rediss://'. Got %r — see backend/utils/redis_client._normalize_redis_url. "
                "Falling back to in-memory cache.",
                e, raw_url,
            )
        elif (
            "authentication" in err_str
            or "invalid username-password" in err_str
            or "wrongpass" in err_str
            or "noauth" in err_str
        ):
            logger.warning(
                "Redis authentication failed (%s). The 'Default user password' from "
                "your Redis Cloud / Upstash / Redis dashboard must be either embedded "
                "in REDIS_URL (redis://default:<password>@host:port) OR provided "
                "separately as REDIS_PASSWORD. REDIS_API_KEY is a different value — "
                "do not use it here. Falling back to in-memory cache.",
                e,
            )
        elif "connection refused" in err_str or "no route to host" in err_str or "name or service not known" in err_str:
            logger.warning(
                "Redis host unreachable (%s). Check the host in REDIS_URL and any "
                "VPC / firewall rules. Falling back to in-memory cache.", e,
            )
        else:
            logger.warning("Redis unavailable (%s) — falling back to in-memory cache", e)
        _redis_available = False


async def close_redis():
    global _redis, _redis_available
    if _redis is not None:
        try:
            await _redis.aclose()
        except Exception:
            pass
        _redis = None
        _redis_available = False


# ── JTI blacklist helpers ─────────────────────────────────────────────────────

async def blacklist_jti(jti: str, ttl_seconds: int) -> bool:
    """Mark a JWT JTI as revoked. Returns True if stored in Redis, False if degraded."""
    # Update local cache immediately so this worker enforces revocation at once.
    # Other workers see the revocation within _JTI_NOT_REVOKED_TTL seconds.
    _jti_cache[jti] = (True, time.monotonic() + min(ttl_seconds, _JTI_IS_REVOKED_TTL))

    client = await get_redis()
    if client is None:
        return False
    try:
        await client.setex(f"jti:revoked:{jti}", ttl_seconds, "1")
        return True
    except Exception as e:
        logger.warning("blacklist_jti failed: %s", e)
        return False


async def is_jti_revoked(jti: str) -> bool:
    """Return True if the JTI is in the revocation list.

    Checks the in-process cache first. Only calls Redis on a cache miss,
    reducing Redis connections from N-per-page-load to ~1 per 60s per session.
    """
    now = time.monotonic()

    entry = _jti_cache.get(jti)
    if entry is not None:
        is_revoked, expires = entry
        if now < expires:
            return is_revoked
        del _jti_cache[jti]

    # Cache miss — hit Redis
    client = await get_redis()
    if client is None:
        return False
    try:
        result = await client.exists(f"jti:revoked:{jti}") == 1
        ttl = _JTI_IS_REVOKED_TTL if result else _JTI_NOT_REVOKED_TTL
        if len(_jti_cache) >= _JTI_CACHE_MAX:
            _evict_expired_jti_entries(now)
        _jti_cache[jti] = (result, now + ttl)
        return result
    except Exception as e:
        logger.warning("is_jti_revoked check failed: %s", e)
        return False


# ── Generic cache helpers ─────────────────────────────────────────────────────

async def cache_get(key: str) -> Optional[str]:
    client = await get_redis()
    if client is None:
        return None
    try:
        return await client.get(key)
    except Exception:
        return None


async def cache_set(key: str, value: str, ttl_seconds: int) -> bool:
    client = await get_redis()
    if client is None:
        return False
    try:
        await client.setex(key, ttl_seconds, value)
        return True
    except Exception:
        return False


async def cache_delete(key: str) -> bool:
    client = await get_redis()
    if client is None:
        return False
    try:
        await client.delete(key)
        return True
    except Exception:
        return False
