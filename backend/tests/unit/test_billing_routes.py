import httpx
import pytest
from httpx import ASGITransport

from middleware.auth import AuthenticatedUser


def _fake_user() -> AuthenticatedUser:
    return AuthenticatedUser(
        {
            "sub": "user-123",
            "email": "billing@example.com",
            "exp": 9999999999,
            "role": "authenticated",
        }
    )


@pytest.mark.asyncio
async def test_billing_status_endpoint_returns_service_payload(monkeypatch):
    from main import app

    async def _validate_token(_token: str):
        return _fake_user()

    async def _get_status(**_kwargs):
        return type(
            "StatusResult",
            (),
            {
                "subscription_status": "trial",
                "stripe_customer_id": "cus_123",
                "stripe_subscription_id": None,
                "stripe_price_id": None,
                "trial_expires_at": "2026-04-15T00:00:00+00:00",
                "current_period_end": None,
                "access_allowed": True,
            },
        )()

    monkeypatch.setattr("middleware.auth.jwt_validator.validate_token", _validate_token)
    monkeypatch.setattr("routes.billing_routes.stripe_billing_service.get_status", _get_status)

    transport = ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get(
            "/apiv1/api/billing/status",
            headers={"Authorization": "Bearer fake-token"},
        )

    assert response.status_code == 200
    assert response.json()["subscription_status"] == "trial"
    assert response.json()["stripe_customer_id"] == "cus_123"


@pytest.mark.asyncio
async def test_billing_checkout_endpoint_returns_checkout_url(monkeypatch):
    from main import app

    async def _validate_token(_token: str):
        return _fake_user()

    def _create_checkout_session(**_kwargs):
        return type("CheckoutResult", (), {"url": "https://checkout.stripe.test/session", "session_id": "cs_123"})()

    monkeypatch.setattr("middleware.auth.jwt_validator.validate_token", _validate_token)
    monkeypatch.setattr("routes.billing_routes.stripe_billing_service.create_checkout_session", _create_checkout_session)

    transport = ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/apiv1/api/billing/checkout",
            headers={"Authorization": "Bearer fake-token"},
            json={"plan": "monthly"},
        )

    assert response.status_code == 200
    assert response.json()["url"] == "https://checkout.stripe.test/session"
    assert response.json()["session_id"] == "cs_123"


@pytest.mark.asyncio
async def test_stripe_webhook_rejects_invalid_signature(monkeypatch):
    from main import app

    def _construct_event(**_kwargs):
        raise ValueError("Invalid Stripe signature")

    monkeypatch.setattr("routes.billing_routes.stripe_billing_service.construct_webhook_event", _construct_event)

    transport = ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/apiv1/api/billing/webhook",
            content=b"{}",
            headers={"Stripe-Signature": "bad-signature"},
        )

    assert response.status_code == 400
    assert response.json()["detail"] == "Invalid Stripe signature"
