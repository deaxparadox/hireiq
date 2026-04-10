import uuid
from types import SimpleNamespace

import httpx
import pytest
from fastapi import HTTPException
from httpx import ASGITransport

from main import app
from middleware.auth import AuthenticatedUser


def _fake_user(user_id: str, email: str | None = None) -> AuthenticatedUser:
    return AuthenticatedUser(
        {
            "sub": user_id,
            "email": email or f"{user_id}@example.com",
            "email_confirmed_at": "2026-01-01T00:00:00Z",
            "role": "authenticated",
            "exp": 4102444800,
        }
    )


class _WorkflowStub:
    def __init__(self, state_values):
        self._state_values = state_values

    async def aget_state(self, config):
        return SimpleNamespace(values=self._state_values)

    async def ainvoke(self, input_state, config):
        return {"response": "ok"}


@pytest.fixture
async def client(monkeypatch):
    async def _validate_token(token: str):
        if token == "owner-token":
            return _fake_user("owner-user")
        if token == "other-token":
            return _fake_user("other-user")
        return None

    monkeypatch.setattr("middleware.auth.jwt_validator.validate_token", _validate_token)

    transport = ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


class TestChatSessionOwnership:
    @pytest.mark.asyncio
    async def test_initialize_rejects_other_users_owned_session(self, client, monkeypatch):
        workflow = _WorkflowStub(
            {
                "conversation_context": {"user_id": "owner-user", "authenticated": True},
                "messages": [],
                "profile": {},
            }
        )
        async def _get_workflow():
            return workflow

        monkeypatch.setattr("routes.chat_routes.get_enhanced_workflow", _get_workflow)

        response = await client.post(
            "/apiv1/chat/initialize",
            json={"session_id": f"thread-{uuid.uuid4().hex[:8]}"},
            headers={"Authorization": "Bearer other-token"},
        )

        assert response.status_code == 403
        assert response.json()["detail"] == "Access denied"

    @pytest.mark.asyncio
    async def test_chat_rejects_other_users_owned_session(self, client, monkeypatch):
        workflow = _WorkflowStub(
            {
                "conversation_context": {"user_id": "owner-user", "authenticated": True},
                "messages": [],
                "profile": {},
            }
        )
        async def _get_workflow():
            return workflow

        monkeypatch.setattr("routes.chat_routes.get_enhanced_workflow", _get_workflow)

        response = await client.post(
            "/apiv1/chat",
            json={"content": "hello", "session_id": f"thread-{uuid.uuid4().hex[:8]}"},
            headers={"Authorization": "Bearer other-token"},
        )

        assert response.status_code == 403
        assert response.json()["detail"] == "Access denied"


class TestAdminCleanupAuthorization:
    @pytest.mark.asyncio
    async def test_admin_cleanup_requires_admin(self, client, monkeypatch):
        def _raise_forbidden(request):
            raise HTTPException(status_code=403, detail="Admin access required")

        monkeypatch.setattr("main.require_admin", _raise_forbidden)

        response = await client.post(
            "/admin/cleanup",
            headers={"Authorization": "Bearer owner-token"},
        )

        assert response.status_code == 403
        assert response.json()["detail"] == "Admin access required"


class TestContactsAuthorization:
    @pytest.mark.asyncio
    async def test_company_contacts_requires_authentication(self, client):
        response = await client.get(
            f"/apiv1/api/companies/{uuid.uuid4()}/contacts",
            params={"match_quality": "explore"},
        )

        assert response.status_code == 401
