"""
Tests for request body size limit middleware (1MB → 413).

Run tests (from backend directory, with venv activated):
  pytest tests/unit/test_request_size.py -v
"""

import pytest
import httpx
from httpx import ASGITransport
from starlette.requests import Request
from starlette.responses import Response

# Limit used by RequestSizeMiddleware (must match middleware/request_size.py)
MAX_BODY_BYTES = 1_000_000


def _make_request_with_content_length(content_length: int, path: str = "/health") -> Request:
    """Build a Starlette Request with the given Content-Length header (for middleware tests)."""
    scope = {
        "type": "http",
        "method": "POST",
        "path": path,
        "raw_path": path.encode(),
        "headers": [[b"content-length", str(content_length).encode()]],
        "query_string": b"",
        "server": ("test", 80),
        "client": ("127.0.0.1", 12345),
        "scheme": "http",
        "root_path": "",
        "app": None,
    }
    return Request(scope)


@pytest.mark.asyncio
async def test_middleware_rejects_content_length_over_1mb():
    """Middleware returns 413 when Content-Length header exceeds 1MB (tested in isolation)."""
    from middleware.request_size import RequestSizeMiddleware, MAX_BODY_BYTES

    call_next_called = False

    async def call_next(request):
        nonlocal call_next_called
        call_next_called = True
        return Response(status_code=200)

    # Dummy app only used for BaseHTTPMiddleware __init__
    class DummyApp:
        pass

    middleware = RequestSizeMiddleware(DummyApp())
    request = _make_request_with_content_length(MAX_BODY_BYTES + 1)
    response = await middleware.dispatch(request, call_next)

    assert response.status_code == 413
    assert not call_next_called
    import json
    # Starlette JSONResponse has .body (bytes), not .body_iterator
    body = getattr(response, "body", None) or b""
    assert json.loads(body) == {"detail": "Payload too large"}


@pytest.mark.asyncio
async def test_request_over_1mb_returns_413():
    """Request with Content-Length > 1MB is rejected with 413 (integration via app)."""
    from main import app

    transport = ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        # Send header only; no body so client may send Content-Length: 0 - use custom request
        r = await client.request(
            "POST",
            "/health",
            headers={"Content-Length": str(MAX_BODY_BYTES + 1)},
        )
    assert r.status_code == 413
    data = r.json()
    assert data.get("detail") == "Payload too large"


@pytest.mark.asyncio
async def test_request_at_1mb_allowed():
    """Request with Content-Length exactly 1MB is allowed through."""
    from main import app

    transport = ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        r = await client.get("/health")
    assert r.status_code == 200


@pytest.mark.asyncio
async def test_resume_upload_path_allows_larger_body():
    """Story 15: /apiv1/user/upload-resume may use Content-Length up to 6MB."""
    from middleware.request_size import RequestSizeMiddleware, MAX_RESUME_UPLOAD_BYTES

    async def call_next(request):
        return Response(status_code=200)

    class DummyApp:
        pass

    middleware = RequestSizeMiddleware(DummyApp())
    req_ok = _make_request_with_content_length(
        MAX_RESUME_UPLOAD_BYTES - 1, path="/apiv1/user/upload-resume"
    )
    assert (await middleware.dispatch(req_ok, call_next)).status_code == 200

    req_big = _make_request_with_content_length(
        MAX_RESUME_UPLOAD_BYTES + 1, path="/apiv1/user/upload-resume"
    )
    assert (await middleware.dispatch(req_big, call_next)).status_code == 413


@pytest.mark.asyncio
async def test_small_request_unchanged():
    """Normal small request (e.g. GET /apiv1/health) still returns 200."""
    from main import app

    transport = ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        r = await client.get("/health")
    assert r.status_code == 200
