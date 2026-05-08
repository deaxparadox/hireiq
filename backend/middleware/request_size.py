# backend/middleware/request_size.py
"""
Request body size limit middleware.

Two-layer defense:
  1. If Content-Length is present, reject 413 before reading the body.
  2. If it's absent (Transfer-Encoding: chunked), wrap the ASGI receive
     callable so we count bytes as the application reads them. Once
     accumulated body exceeds the cap, return 413 even if the client
     keeps sending — the app never sees the over-cap data.

Without (2), a chunked POST of any size silently bypasses the cap. The
audit specifically called this out as a gap.
"""

import logging
from typing import Callable

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

logger = logging.getLogger(__name__)

# 1MB global limit; reject before app reads body
MAX_BODY_BYTES = 1_000_000
# Sprint 3 Story 15: resume upload (5 MB file + multipart overhead)
MAX_RESUME_UPLOAD_BYTES = 6 * 1024 * 1024
RESUME_UPLOAD_PATH_SUFFIX = "/user/upload-resume"


def _max_for_path(path: str) -> int:
    return (
        MAX_RESUME_UPLOAD_BYTES
        if path.endswith(RESUME_UPLOAD_PATH_SUFFIX)
        else MAX_BODY_BYTES
    )


class _BodySizeExceeded(Exception):
    """Raised by the receive wrapper when accumulated body bytes exceed cap."""


def _make_size_limited_receive(receive: Callable, max_bytes: int) -> Callable:
    """Return a wrapper around ASGI ``receive`` that tracks total body bytes
    across all http.request messages and raises _BodySizeExceeded once the
    accumulated size crosses ``max_bytes``."""
    accumulated = 0

    async def wrapped():
        nonlocal accumulated
        message = await receive()
        if message["type"] == "http.request":
            chunk = message.get("body", b"") or b""
            accumulated += len(chunk)
            if accumulated > max_bytes:
                raise _BodySizeExceeded(accumulated)
        return message

    return wrapped


class RequestSizeMiddleware(BaseHTTPMiddleware):
    """
    Reject requests whose body exceeds the configured cap. Handles both
    Content-Length-declared and chunked-encoded requests.
    """

    async def dispatch(self, request: Request, call_next):
        path = request.url.path
        max_bytes = _max_for_path(path)

        # Layer 1: cheap header check. Reject before the app reads anything.
        content_length = request.headers.get("content-length")
        if content_length is not None:
            try:
                size = int(content_length)
                if size > max_bytes:
                    logger.info(
                        "Request body too large (Content-Length): size=%s max=%s path=%s",
                        size, max_bytes, path,
                    )
                    return JSONResponse(
                        status_code=413,
                        content={"detail": "Payload too large"},
                    )
            except ValueError:
                # Invalid Content-Length — let the app handle it (likely 400).
                pass

        # Layer 2: chunked or no Content-Length. Wrap receive so the cap
        # applies as the body streams in. The wrapper raises if accumulated
        # bytes exceed the limit; we catch it and return 413.
        original_receive = request.scope.get("receive") or request._receive  # type: ignore[attr-defined]
        request._receive = _make_size_limited_receive(original_receive, max_bytes)  # type: ignore[attr-defined]

        try:
            return await call_next(request)
        except _BodySizeExceeded as exc:
            logger.info(
                "Request body too large (streamed): size=%s max=%s path=%s",
                int(str(exc) or 0), max_bytes, path,
            )
            return JSONResponse(
                status_code=413,
                content={"detail": "Payload too large"},
            )
