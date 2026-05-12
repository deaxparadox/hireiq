# backend/middleware/rate_limit.py
"""
Rate limiting: global per-IP cap and key function for per-route (per-user) limits.
429 with Retry-After; log rate limit hits.
"""

import logging
import os
import time
from typing import Optional, Tuple

from fastapi import Request
from slowapi import Limiter
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

logger = logging.getLogger(__name__)

# SEC-9: Lowered from 5000 to prevent unbounded API abuse (DDoS handled by CDN/WAF)
GLOBAL_REQUESTS_PER_MINUTE = 200
# Paths excluded from global IP limit (health, readiness, docs). API is mounted at /apiv1.
GLOBAL_EXEMPT_PATHS = {
    "/", "/health", "/ready", "/docs", "/redoc", "/openapi.json", "/livekit/health",
    "/apiv1", "/apiv1/", "/apiv1/health", "/apiv1/ready", "/apiv1/docs", "/apiv1/redoc",
    "/apiv1/openapi.json", "/apiv1/livekit/health",
}

# SEC: number of trusted reverse-proxy hops between client and this server.
# Set to N when there are N proxies appending to X-Forwarded-For. Defaults
# to 0 — the safe default that ignores XFF entirely. With 0, an attacker
# cannot spoof their IP (the rate limiter uses request.client.host which
# is the actual TCP connection peer). Set to 1 behind a single proxy
# (Cloudflare, Vercel, Render, single ALB), 2 behind CDN+ALB, etc.
TRUSTED_PROXY_HOPS = int(os.getenv("TRUSTED_PROXY_HOPS", "0"))

# SEC: cap the in-memory rate-limit dict. Without this, an attacker spoofing
# a fresh IP per request (when behind a misconfigured proxy) inflates the
# dict unbounded → memory exhaustion. With the cap + LRU-style eviction,
# the worst case is bounded memory.
_STORE_MAX_SIZE = int(os.getenv("RATE_LIMIT_STORE_MAX_SIZE", "10000"))


def _client_ip(request: Request) -> str:
    """Resolve the client IP, defending against X-Forwarded-For spoofing.

    Strategy: the IP that connected to *this* server is `request.client.host`
    — that's the TCP peer and cannot be forged by the client. When behind
    proxies, that peer is the proxy itself, not the client; we then read
    the XFF chain to find the real client IP. The Nth-from-the-right entry
    is the actual client when N proxies append to XFF (each hop appends
    the IP it received from). Anything LEFT of position -N is
    user-controlled and must not be trusted.

    With TRUSTED_PROXY_HOPS=0 (default), XFF is ignored entirely — an
    attacker setting `X-Forwarded-For: 1.2.3.4` cannot influence the
    rate-limit bucket because we don't read the header.
    """
    direct = request.client.host if request.client and request.client.host else "127.0.0.1"
    if TRUSTED_PROXY_HOPS <= 0:
        return direct

    forwarded = request.headers.get("x-forwarded-for", "")
    chain = [ip.strip() for ip in forwarded.split(",") if ip.strip()]
    if len(chain) >= TRUSTED_PROXY_HOPS:
        # Nth-from-the-right is the IP supplied by the most-distant trusted
        # proxy in the chain — that's the real client. Anything further
        # left could be spoofed before reaching the trusted edge.
        return chain[-TRUSTED_PROXY_HOPS]

    # Chain is shorter than the configured trust depth — log once per
    # incident and fall back to the direct peer rather than guessing.
    logger.warning(
        "XFF chain shorter than TRUSTED_PROXY_HOPS (got=%d, expected>=%d) — "
        "using direct peer; check proxy configuration",
        len(chain), TRUSTED_PROXY_HOPS,
    )
    return direct


def get_user_or_ip(request: Request) -> str:
    """
    Key for per-route limits: authenticated user ID or client IP.
    Used by slowapi so rate limits are per-user when logged in, per-IP otherwise.
    """
    user = getattr(request.state, "user", None)
    if user is not None and getattr(user, "id", None):
        return f"user:{user.id}"
    return f"ip:{_client_ip(request)}"


# Shared limiter for per-route decorators (Story 9: 300/min default; stricter on chat/portfolio)
# swallow_errors=True: if the limits storage backend raises an internal error (e.g. RuntimeError
# under concurrent load), slowapi logs it and lets the request through instead of re-raising.
# Without this, the RuntimeError propagates to _rate_limit_exceeded_handler which crashes trying
# to access exc.detail → AttributeError → 500 on all requests including /auth/session.
#
# Audit D6: when REDIS_URL is set, slowapi uses Redis as the limit store so
# multiple workers / instances share counts. When it's unset (or the URL is
# malformed — see utils/redis_client._normalize_redis_url for the error
# diagnostics), slowapi falls back to its default in-memory store. This is
# Phase 1: the GlobalRateLimitMiddleware below still uses an in-memory dict
# (its windowing is bespoke; Redis switch is Phase 2).
def _slowapi_storage_uri() -> Optional[str]:
    """Return a slowapi-friendly storage URI when REDIS_URL is usable.

    slowapi/limits expects a redis URL with the `redis://` scheme. We
    reuse the same URL-normalisation as utils/redis_client so the env
    behaviour stays consistent between the two systems.
    """
    raw = os.getenv("REDIS_URL", "").strip()
    if not raw:
        return None
    try:
        from utils.redis_client import _normalize_redis_url
        normalised = _normalize_redis_url(raw)
        if not normalised:
            return None
        # Sanity: the normaliser guarantees a scheme prefix.
        if not normalised.startswith(("redis://", "rediss://", "unix://")):
            return None
        # Cap connection pool to 2 so free-tier Redis (max 30 clients) isn't
        # exhausted. Add fast-fail timeouts so a saturated Redis doesn't stall
        # requests for 23+ seconds while the retry loop burns time.
        sep = "&" if "?" in normalised else "?"
        return (
            f"{normalised}{sep}"
            "max_connections=2"
            "&socket_connect_timeout=1"
            "&socket_timeout=1"
            "&retry_on_timeout=False"
        )
    except Exception:
        # If we can't even normalise, fall back to in-memory. Real
        # connection health is verified later by slowapi itself.
        return None


_RATE_LIMIT_STORAGE_URI = _slowapi_storage_uri()
if _RATE_LIMIT_STORAGE_URI:
    logger.info("rate_limit storage: Redis-backed via slowapi")
    limiter = Limiter(
        key_func=get_user_or_ip,
        default_limits=["300/minute"],
        swallow_errors=True,
        storage_uri=_RATE_LIMIT_STORAGE_URI,
    )
else:
    logger.info("rate_limit storage: in-memory (REDIS_URL not configured)")
    limiter = Limiter(
        key_func=get_user_or_ip,
        default_limits=["300/minute"],
        swallow_errors=True,
    )


class GlobalRateLimitMiddleware(BaseHTTPMiddleware):
    """
    Global cap: GLOBAL_REQUESTS_PER_MINUTE per IP.
    Returns 429 with Retry-After and logs hit for monitoring.
    """

    def __init__(self, app, requests_per_minute: int = GLOBAL_REQUESTS_PER_MINUTE):
        super().__init__(app)
        self.requests_per_minute = requests_per_minute
        # ip -> (count, window_end_ts)
        self._store: dict[str, Tuple[int, float]] = {}
        self._lock: Optional[object] = None  # asyncio.Lock set on first use

    async def _get_lock(self):
        import asyncio
        if self._lock is None:
            self._lock = asyncio.Lock()
        return self._lock

    def _clean_old_windows(self, now: float):
        """Remove entries whose window has expired."""
        expired = [ip for ip, (_, end) in self._store.items() if end <= now]
        for ip in expired:
            del self._store[ip]

    def _enforce_store_cap(self, now: float):
        """Cap _store so an attacker can't grow it unboundedly.

        Order: drop expired entries first (cheap, always correct), then if
        still over cap drop the entries with the oldest window_end (FIFO
        approximation — the ones that have been idle longest). Without this
        cap, a flood of distinct IPs (real or spoofed-via-misconfigured-proxy)
        consumes process memory until OOM.
        """
        if len(self._store) <= _STORE_MAX_SIZE:
            return
        self._clean_old_windows(now)
        if len(self._store) <= _STORE_MAX_SIZE:
            return
        sorted_items = sorted(self._store.items(), key=lambda kv: kv[1][1])
        overflow = len(self._store) - _STORE_MAX_SIZE
        for ip, _ in sorted_items[:overflow]:
            del self._store[ip]

    async def dispatch(self, request: Request, call_next):
        path = request.url.path
        if path in GLOBAL_EXEMPT_PATHS:
            return await call_next(request)

        ip = _client_ip(request)
        now = time.time()
        window_sec = 60.0
        lock = await self._get_lock()

        async with lock:
            self._clean_old_windows(now)
            self._enforce_store_cap(now)
            if ip not in self._store:
                self._store[ip] = (0, now + window_sec)
            count, window_end = self._store[ip]
            if now >= window_end:
                count = 0
                window_end = now + window_sec
                self._store[ip] = (count, window_end)
            count += 1
            self._store[ip] = (count, window_end)

            if count > self.requests_per_minute:
                retry_after = max(1, int(window_end - now))
                logger.warning(
                    "rate_limit_global hit ip=%s path=%s count=%s limit=%s retry_after=%s",
                    ip, path, count, self.requests_per_minute, retry_after,
                    extra={"event": "rate_limit", "scope": "global", "ip": ip, "path": path},
                )
                return JSONResponse(
                    status_code=429,
                    content={"detail": "Too many requests. Please slow down."},
                    headers={"Retry-After": str(retry_after)},
                )

        # Ensure view_rate_limit always exists on request.state before handing
        # off to SlowAPIMiddleware. When slowapi swallows a Redis ConnectionError
        # (swallow_errors=True), it skips setting this attribute — then
        # SlowAPIMiddleware.dispatch:138 crashes with AttributeError trying to
        # inject rate-limit headers. Setting None here is the fallback: slowapi
        # overwrites it on success, leaves it as None on error (safe default).
        if not hasattr(request.state, "view_rate_limit"):
            request.state.view_rate_limit = None

        return await call_next(request)


def rate_limit_exceeded_handler(request: Request, exc: Exception):
    """
    Custom 429 handler for slowapi: add Retry-After and log.
    Use with app.add_exception_handler(RateLimitExceeded, rate_limit_exceeded_handler).
    """
    from slowapi.errors import RateLimitExceeded
    if not isinstance(exc, RateLimitExceeded):
        from fastapi.responses import JSONResponse
        return JSONResponse(status_code=429, content={"detail": "Too many requests."})

    # Slowapi may set description with retry-after; default 60s
    detail = getattr(exc, "description", "Too many requests.")
    retry_after = getattr(exc, "retry_after", 60)
    if retry_after is None:
        retry_after = 60
    retry_after = max(1, int(retry_after))

    ip = _client_ip(request)
    user_id = None
    user = getattr(request.state, "user", None)
    if user is not None:
        user_id = getattr(user, "id", None)
    logger.warning(
        "rate_limit_per_route hit path=%s ip=%s user_id=%s retry_after=%s",
        request.url.path, ip, user_id, retry_after,
        extra={"event": "rate_limit", "scope": "route", "path": request.url.path},
    )

    from fastapi.responses import JSONResponse
    return JSONResponse(
        status_code=429,
        content={"detail": detail or "Too many requests. Please slow down."},
        headers={"Retry-After": str(retry_after)},
    )
