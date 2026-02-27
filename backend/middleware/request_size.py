# backend/middleware/request_size.py
"""
Request body size limit middleware.
Rejects requests with Content-Length > MAX_BODY_BYTES with 413 Payload Too Large
without invoking the application, to avoid consuming large bodies.
Requests without Content-Length (e.g. chunked) are allowed through.
"""

import logging

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

logger = logging.getLogger(__name__)

# 1MB global limit; reject before app reads body
MAX_BODY_BYTES = 1_000_000


class RequestSizeMiddleware(BaseHTTPMiddleware):
    """
    Return 413 when Content-Length exceeds MAX_BODY_BYTES.
    Does not read the body; only checks the Content-Length header.
    """

    async def dispatch(self, request: Request, call_next):
        content_length = request.headers.get("content-length")
        if content_length is not None:
            try:
                size = int(content_length)
                if size > MAX_BODY_BYTES:
                    logger.info(
                        "Request body too large: Content-Length=%s (max=%s), path=%s",
                        size,
                        MAX_BODY_BYTES,
                        request.url.path,
                    )
                    return JSONResponse(
                        status_code=413,
                        content={"detail": "Payload too large"},
                    )
            except ValueError:
                # Invalid Content-Length: let the app handle it (e.g. 400)
                pass
        return await call_next(request)
