# backend/middleware/rate_limit.py
"""
Rate limiting: global per-IP cap and key function for per-route (per-user) limits.
429 with Retry-After; log rate limit hits.
"""

import logging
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


def _client_ip(request: Request) -> str:
    """Client IP, respecting X-Forwarded-For when present (e.g. behind proxy)."""
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    if request.client:
        return request.client.host or "127.0.0.1"
    return "127.0.0.1"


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
limiter = Limiter(key_func=get_user_or_ip, default_limits=["300/minute"])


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

        try:
            return await call_next(request)
        except AttributeError as e:
            # slowapi bug: its internal handler crashes with AttributeError when it
            # receives a RuntimeError instead of RateLimitExceeded (missing .detail).
            # Catch here to prevent the crash from propagating to auth middleware.
            logger.error("slowapi internal crash caught in GlobalRateLimitMiddleware: %s", e)
            return JSONResponse(status_code=500, content={"detail": "Internal server error"})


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
