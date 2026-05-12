"""
Redis client with graceful degradation.

When REDIS_URL is set, returns a real redis.asyncio client.
When REDIS_URL is absent or the connection fails, all operations silently
no-op so the rest of the application continues without Redis.
"""

import logging
from typing import Optional

logger = logging.getLogger(__name__)

_redis = None
_redis_available: bool = False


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
            socket_connect_timeout=1,  # fail fast — don't stall requests on saturated Redis
            socket_timeout=1,
            retry_on_timeout=False,
            max_connections=2,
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
    """Return True if the JTI is in the revocation list."""
    client = await get_redis()
    if client is None:
        return False
    try:
        return await client.exists(f"jti:revoked:{jti}") == 1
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
