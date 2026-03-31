# backend/middleware/security_headers.py
"""
Security headers middleware.
Adds CSP, HSTS (HTTPS only), X-Frame-Options, X-Content-Type-Options,
Referrer-Policy, X-XSS-Protection, and Permissions-Policy to all responses.
CSP connect-src includes LiveKit WebSocket URL; Permissions-Policy allows microphone (self) for voice agent.
"""

import logging
from urllib.parse import urlparse

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from config.settings import settings

logger = logging.getLogger(__name__)


def _livekit_connect_src() -> str:
    """Build CSP connect-src value: 'self' plus wss:// for LiveKit if configured."""
    parts = ["'self'"]
    url = (settings.LIVEKIT_URL or "").strip()
    if url:
        try:
            parsed = urlparse(url)
            host = parsed.netloc or parsed.path.split("/")[0]
            if host:
                # WebSocket to same host as LiveKit URL (wss if https, ws if http)
                scheme = "wss" if (parsed.scheme or "").lower() == "https" else "ws"
                parts.append(f"{scheme}://{host}")
        except (ValueError, AttributeError) as e:
            # TD1-2: Avoid blind exception handling; URL parsing can fail for expected shape errors.
            logger.warning("Security headers: could not parse LIVEKIT_URL for CSP: %s", e)
    return " ".join(parts)


def _build_csp() -> str:
    """Content-Security-Policy: allow self + LiveKit WebSocket; style 'unsafe-inline' for inline styles."""
    connect_src = _livekit_connect_src()
    return (
        "default-src 'self'; "
        "script-src 'self'; "
        "style-src 'self' 'unsafe-inline'; "
        f"connect-src {connect_src}"
    )


def _build_csp_for_docs() -> str:
    """Relaxed CSP for /docs and /redoc so Swagger UI inline scripts and CDN assets can load."""
    connect_src = _livekit_connect_src()
    return (
        "default-src 'self'; "
        "script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
        "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net https://fonts.googleapis.com; "
        f"connect-src {connect_src} 'self'; "
        "font-src 'self' https://fonts.gstatic.com https://cdn.jsdelivr.net; "
        "img-src 'self' data: https:; "
        "frame-ancestors 'self'"
    )


def _is_https(request: Request) -> bool:
    """True if request is considered over HTTPS (direct or via X-Forwarded-Proto)."""
    if request.url.scheme == "https":
        return True
    proto = (request.headers.get("x-forwarded-proto") or "").strip().lower()
    return proto == "https"


# Paths that serve Swagger/ReDoc UI (under /apiv1); use relaxed CSP so docs load correctly
DOCS_PATHS = ("/apiv1/docs", "/apiv1/redoc", "/apiv1/openapi.json")


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Add security headers to every response. HSTS only when request is HTTPS."""

    async def dispatch(self, request: Request, call_next) -> Response:
        response = await call_next(request)

        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        # Use relaxed CSP for docs so Swagger UI inline scripts and CDN assets are allowed
        csp = _build_csp_for_docs() if request.url.path in DOCS_PATHS else _build_csp()
        response.headers["Content-Security-Policy"] = csp
        response.headers["Permissions-Policy"] = "camera=(), microphone=(self), geolocation=()"

        if _is_https(request):
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"

        return response
