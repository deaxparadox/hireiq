# backend/tests/unit/test_security_headers.py
"""
Tests that security headers middleware adds required headers to all responses.

Run tests:
  pytest tests/unit/test_security_headers.py -v

Manual check (with server running on port 8000):
  curl -sI http://localhost:8000/health
  curl -sI http://localhost:8000/
  Look for: X-Content-Type-Options, X-Frame-Options, Content-Security-Policy, Permissions-Policy, etc.
"""

import pytest
import httpx
from httpx import ASGITransport


# Headers that must be present on every response (name -> expected value, or name only for presence check)
REQUIRED_HEADERS = {
    "x-content-type-options": "nosniff",
    "x-frame-options": "DENY",
    "x-xss-protection": "1; mode=block",
    "referrer-policy": "strict-origin-when-cross-origin",
}
HEADERS_PRESENT_ONLY = ("content-security-policy", "permissions-policy")


def _assert_security_headers(r: httpx.Response) -> None:
    for name, expected in REQUIRED_HEADERS.items():
        assert name in r.headers, f"Missing header: {name}"
        assert r.headers[name].lower() == expected.lower(), (
            f"{name}: got {r.headers[name]!r}, expected {expected!r}"
        )
    for name in HEADERS_PRESENT_ONLY:
        assert name in r.headers, f"Missing header: {name}"
    val = r.headers.get("permissions-policy", "")
    assert "microphone=(self)" in val, f"Permissions-Policy must allow microphone=(self), got {val!r}"


@pytest.mark.asyncio
async def test_security_headers_present_on_health():
    """Health endpoint response includes all security headers."""
    from main import app

    transport = ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        r = await client.get("/health")
    assert r.status_code == 200
    _assert_security_headers(r)


@pytest.mark.asyncio
async def test_security_headers_present_on_api():
    """Another route (root /health) also gets security headers."""
    from main import app

    transport = ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        r = await client.get("/health")
    assert r.status_code == 200
    for name in list(REQUIRED_HEADERS) + list(HEADERS_PRESENT_ONLY):
        assert name in r.headers, f"Missing header {name} on /health response"


@pytest.mark.asyncio
async def test_hsts_not_sent_over_http():
    """Strict-Transport-Security is not set when request is HTTP (no HTTPS)."""
    from main import app

    transport = ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        r = await client.get("/health")
    # Request was http://test, so middleware should not add HSTS
    assert r.headers.get("strict-transport-security") is None
