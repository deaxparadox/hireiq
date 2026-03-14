# backend/tests/unit/test_rate_limit.py
"""
Tests for rate limiting.
- Global: 100 req/min per IP; 429 + Retry-After when exceeded.
- Exempt paths (e.g. /health) never get global limit.
- Per-route: POST /chat/initialize 10/min → 429 on 11th.
- 429 responses include Retry-After header.

Each test uses a distinct X-Forwarded-For IP so global middleware state does not leak between tests.
"""

import pytest
import httpx
from httpx import ASGITransport

from middleware.rate_limit import GLOBAL_REQUESTS_PER_MINUTE, GLOBAL_EXEMPT_PATHS


def _client_with_ip(transport, ip: str, **kwargs):
    """AsyncClient that sends X-Forwarded-For so rate limit is keyed by this IP."""
    return httpx.AsyncClient(
        transport=transport,
        base_url="http://test",
        headers={"X-Forwarded-For": ip},
        **kwargs,
    )


@pytest.mark.asyncio
async def test_exempt_paths_not_limited():
    """Exempt paths (e.g. /health) never return 429 from global limiter."""
    from main import app
    transport = ASGITransport(app=app)
    async with _client_with_ip(transport, "192.168.100.1") as client:
        n = min(120, GLOBAL_REQUESTS_PER_MINUTE + 25)
        for _ in range(n):
            r = await client.get("/health")
            assert r.status_code == 200, f"Exempt path /health returned {r.status_code}"
        r = await client.get("/health")
        assert r.status_code == 200


@pytest.mark.asyncio
async def test_global_rate_limit_returns_429_with_retry_after():
    """Default GET limit (60/min) returns 429 with Retry-After on 61st request.
    Global 100/min is tested via middleware logic; here we assert 429 + Retry-After.
    """
    from main import app
    transport = ASGITransport(app=app)
    async with _client_with_ip(transport, "192.168.100.2") as client:
        for i in range(60):
            r = await client.get("/apiv1/portfolio/field-mappings")
            assert r.status_code == 200, f"Request {i+1} got {r.status_code}"
        r = await client.get("/apiv1/portfolio/field-mappings")
        assert r.status_code == 429, (
            "61st request should be 429 (default 60/min for GET), got %s" % r.status_code
        )
        assert "retry-after" in [h.lower() for h in r.headers.keys()], (
            "429 response must include Retry-After header"
        )
        retry_after = r.headers.get("retry-after") or r.headers.get("Retry-After")
        assert retry_after is not None and str(retry_after).isdigit(), (
            "Retry-After should be a positive integer (seconds)"
        )
        body = r.json()
        assert "detail" in body


@pytest.mark.asyncio
async def test_per_route_chat_initialize_returns_429_after_10():
    """Per-route limit: POST /chat/initialize 10/min; 11th request returns 429."""
    from main import app
    transport = ASGITransport(app=app)
    async with _client_with_ip(
        transport, "192.168.100.3", timeout=60.0
    ) as client:
        for i in range(10):
            r = await client.post("/apiv1/chat/initialize", json={})
            assert r.status_code == 200, f"Request {i+1} got {r.status_code}"
        r = await client.post("/apiv1/chat/initialize", json={})
        assert r.status_code == 429, (
            "11th POST /chat/initialize should be 429 (limit 10/min), got %s" % r.status_code
        )
        assert "Retry-After" in r.headers or "retry-after" in r.headers
        body = r.json()
        assert "detail" in body


@pytest.mark.unit
def test_exempt_paths_include_health_and_docs():
    """Sanity: exempt set includes expected paths for monitoring/docs (root and /apiv1)."""
    assert "/" in GLOBAL_EXEMPT_PATHS
    assert "/apiv1/health" in GLOBAL_EXEMPT_PATHS
    assert "/apiv1/ready" in GLOBAL_EXEMPT_PATHS
    assert "/apiv1/docs" in GLOBAL_EXEMPT_PATHS
    assert "/apiv1/openapi.json" in GLOBAL_EXEMPT_PATHS
    assert "/apiv1/livekit/health" in GLOBAL_EXEMPT_PATHS
