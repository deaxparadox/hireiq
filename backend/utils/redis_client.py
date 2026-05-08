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


async def _init_redis():
    global _redis, _redis_available
    from config.settings import settings
    url = settings.redis_url
    if not url:
        logger.info("REDIS_URL not set — Redis disabled (in-memory fallback active)")
        _redis_available = False
        return
    try:
        import redis.asyncio as aioredis
        client = aioredis.from_url(url, decode_responses=True, socket_connect_timeout=2)
        await client.ping()
        _redis = client
        _redis_available = True
        logger.info("Redis connected: %s", url.split("@")[-1])
    except Exception as e:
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
