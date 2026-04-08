from datetime import timedelta

import httpx
import pytest
from fastapi import FastAPI, Request
from httpx import ASGITransport

from middleware.auth import AuthenticatedUser, AuthenticationMiddleware, get_current_user
from middleware.subscription import SubscriptionMiddleware
from services.user.subscription_service import SubscriptionAccess, subscription_service, _utcnow


def _make_user() -> AuthenticatedUser:
    return AuthenticatedUser(
        {
            "sub": "user-123",
            "email": "trial@example.com",
            "exp": int((_utcnow() + timedelta(hours=1)).timestamp()),
            "role": "authenticated",
        }
    )


def _build_test_app() -> FastAPI:
    app = FastAPI()
    app.add_middleware(SubscriptionMiddleware)
    app.add_middleware(AuthenticationMiddleware)

    @app.get("/protected")
    async def protected(request: Request):
        return {
            "ok": True,
            "user_id": get_current_user(request).id if get_current_user(request) else None,
        }

    @app.get("/apiv1/api/companies/browse")
    async def browse(request: Request):
        user = get_current_user(request)
        return {"ok": True, "authenticated": user is not None}

    return app


@pytest.mark.asyncio
async def test_browse_route_allows_anonymous_access(monkeypatch):
    monkeypatch.setenv("SUBSCRIPTION_GATING_ENABLED", "true")
    app = _build_test_app()

    transport = ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/apiv1/api/companies/browse")

    assert response.status_code == 200
    assert response.json() == {"ok": True, "authenticated": False}


@pytest.mark.asyncio
async def test_subscription_middleware_blocks_expired_user(monkeypatch):
    monkeypatch.setenv("SUBSCRIPTION_GATING_ENABLED", "true")

    async def _validate_token(_token: str):
        return _make_user()

    async def _get_access(**_kwargs):
        return SubscriptionAccess(
            status="expired",
            access_allowed=False,
            reason="trial_expired",
        )

    monkeypatch.setattr("middleware.auth.jwt_validator.validate_token", _validate_token)
    monkeypatch.setattr("middleware.subscription.subscription_service.get_access", _get_access)

    app = _build_test_app()
    transport = ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get(
            "/protected",
            headers={"Authorization": "Bearer fake-token"},
        )

    assert response.status_code == 402
    body = response.json()
    assert body["error"] == "subscription_required"
    assert body["subscription_status"] == "expired"


@pytest.mark.asyncio
async def test_subscription_middleware_allows_trial_user(monkeypatch):
    monkeypatch.setenv("SUBSCRIPTION_GATING_ENABLED", "true")

    async def _validate_token(_token: str):
        return _make_user()

    async def _get_access(**_kwargs):
        return SubscriptionAccess(
            status="trial",
            access_allowed=True,
            reason="trial_active",
            trial_expires_at=(_utcnow() + timedelta(days=7)).isoformat(),
        )

    monkeypatch.setattr("middleware.auth.jwt_validator.validate_token", _validate_token)
    monkeypatch.setattr("middleware.subscription.subscription_service.get_access", _get_access)

    app = _build_test_app()
    transport = ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get(
            "/protected",
            headers={"Authorization": "Bearer fake-token"},
        )

    assert response.status_code == 200
    assert response.json()["ok"] is True


@pytest.mark.asyncio
async def test_subscription_service_returns_trial_for_new_user(monkeypatch):
    class _NoRowsQuery:
        def select(self, *_args, **_kwargs):
            return self

        def eq(self, *_args, **_kwargs):
            return self

        def limit(self, *_args, **_kwargs):
            return self

        def execute(self):
            return type("Result", (), {"data": []})()

    class _FakeSupabase:
        def table(self, _name: str):
            return _NoRowsQuery()

    monkeypatch.setattr("services.user.subscription_service.db_auth_manager.is_available", lambda: True)
    monkeypatch.setattr("services.user.subscription_service.db_auth_manager.supabase", _FakeSupabase())
    monkeypatch.setattr(subscription_service, "_bootstrap_trial_row", lambda **_kwargs: None)

    access = await subscription_service.get_access(user_id="user-123", email="new@example.com")

    assert access.status == "trial"
    assert access.access_allowed is True
    assert access.reason == "new_user_trial"


@pytest.mark.asyncio
async def test_subscription_service_allows_cancelled_until_period_end(monkeypatch):
    current_period_end = (_utcnow() + timedelta(days=3)).isoformat()

    class _RowQuery:
        def select(self, *_args, **_kwargs):
            return self

        def eq(self, *_args, **_kwargs):
            return self

        def limit(self, *_args, **_kwargs):
            return self

        def execute(self):
            return type(
                "Result",
                (),
                {
                    "data": [
                        {
                            "subscription_status": "cancelled",
                            "trial_expires_at": None,
                            "subscription_current_period_end": current_period_end,
                        }
                    ]
                },
            )()

    class _FakeSupabase:
        def table(self, _name: str):
            return _RowQuery()

    monkeypatch.setattr("services.user.subscription_service.db_auth_manager.is_available", lambda: True)
    monkeypatch.setattr("services.user.subscription_service.db_auth_manager.supabase", _FakeSupabase())

    access = await subscription_service.get_access(user_id="user-123", email="cancelled@example.com")

    assert access.status == "cancelled"
    assert access.access_allowed is True
    assert access.reason == "cancelled_but_in_period"
