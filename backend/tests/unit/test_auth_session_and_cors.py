import httpx
import pytest
from httpx import ASGITransport

from middleware.auth import AuthenticatedUser


def _fake_user(user_id: str = "user-123", email: str = "user@example.com") -> AuthenticatedUser:
    return AuthenticatedUser(
        {
            "sub": user_id,
            "email": email,
            "email_confirmed_at": "2026-01-01T00:00:00Z",
            "role": "authenticated",
            "exp": 4102444800,
        }
    )


@pytest.mark.asyncio
async def test_protected_route_401_keeps_cors_headers_for_allowed_origin():
    from main import app

    transport = ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="https://api.example.com") as client:
        response = await client.get(
            "/apiv1/user/profile",
            headers={"Origin": "http://localhost:3000"},
        )

    assert response.status_code == 401
    assert response.headers.get("access-control-allow-origin") == "http://localhost:3000"
    assert response.headers.get("access-control-allow-credentials") == "true"


@pytest.mark.asyncio
async def test_session_cookie_uses_cross_site_settings_for_production_origin(monkeypatch):
    from main import app

    async def _validate_token(_token: str):
        return _fake_user()

    monkeypatch.setattr("routes.auth_routes.jwt_validator.validate_token", _validate_token)

    transport = ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="https://career-advisor-bot-production.up.railway.app") as client:
        response = await client.post(
            "/apiv1/auth/session",
            headers={"Origin": "https://frontend-flax-three-46.vercel.app"},
            json={"supabase_jwt": "valid-token"},
        )

    assert response.status_code == 200
    set_cookie = response.headers.get("set-cookie", "")
    assert "samesite=none" in set_cookie.lower()
    assert "Secure" in set_cookie
