"""Audit follow-up: /user/accept-terms must surface a clear 503 when the
schema migration (028_terms_consent.sql) hasn't been applied to the
target database — instead of an opaque 500 that gets silently swallowed
by the signup flow.

Tests run the route handler in-process via FastAPI's TestClient with the
DB layer mocked so we can simulate a "column does not exist" response
from Supabase without needing a real database."""

from unittest.mock import MagicMock, patch

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from postgrest.exceptions import APIError as PostgrestAPIError

from routes import user_routes


@pytest.fixture
def client():
    """Build a tiny FastAPI app mounting only the user router."""
    app = FastAPI()
    app.include_router(user_routes.router)
    return TestClient(app)


@pytest.fixture
def fake_user():
    u = MagicMock()
    u.id = "00000000-0000-0000-0000-000000000001"
    u.email = "user@example.com"
    return u


def _make_postgrest_error(message: str) -> PostgrestAPIError:
    """PostgrestAPIError takes a dict-shaped error payload."""
    return PostgrestAPIError({
        "message": message,
        "code": "PGRST204",
        "details": None,
        "hint": None,
    })


def _mock_update_chain(side_effect):
    """Build a Supabase fluent chain whose final .execute() raises."""
    chain = MagicMock()
    chain.table.return_value = chain
    chain.update.return_value = chain
    chain.eq.return_value = chain
    chain.execute.side_effect = side_effect
    return chain


def test_accept_terms_returns_503_when_columns_missing(client, fake_user, caplog):
    """When Supabase reports the column does not exist, we must return 503
    + log a loud MIGRATION_MISSING line — not 500."""
    err = _make_postgrest_error(
        "Could not find the 'terms_accepted_at' column of 'user_profiles' in the schema cache"
    )
    fake_supabase = _mock_update_chain(side_effect=err)

    with patch.object(user_routes, "get_current_user", return_value=fake_user), \
         patch.object(user_routes, "db_auth_manager") as fake_db:
        fake_db.is_available.return_value = True
        fake_db.supabase = fake_supabase

        with caplog.at_level("ERROR"):
            resp = client.post("/user/accept-terms")

    assert resp.status_code == 503
    body = resp.json()
    assert "migrated" in body["detail"].lower() or "unavailable" in body["detail"].lower()
    assert any("TERMS_ACCEPT_MIGRATION_MISSING" in r.message for r in caplog.records), (
        "Expected MIGRATION_MISSING log line; got: "
        + "\n".join(r.message for r in caplog.records)
    )


def test_accept_terms_returns_500_for_unrelated_db_error(client, fake_user):
    """A generic DB error (not column-missing) must still return 500."""
    err = _make_postgrest_error("connection refused")
    fake_supabase = _mock_update_chain(side_effect=err)

    with patch.object(user_routes, "get_current_user", return_value=fake_user), \
         patch.object(user_routes, "db_auth_manager") as fake_db:
        fake_db.is_available.return_value = True
        fake_db.supabase = fake_supabase

        resp = client.post("/user/accept-terms")

    assert resp.status_code == 500
    assert "Failed to record" in resp.json()["detail"]


def test_accept_terms_happy_path_returns_200(client, fake_user):
    """When the columns exist (post-migration), the endpoint stamps and returns 200."""
    chain = MagicMock()
    chain.table.return_value = chain
    chain.update.return_value = chain
    chain.eq.return_value = chain
    chain.execute.return_value = MagicMock(data=[{"user_id": fake_user.id}])

    with patch.object(user_routes, "get_current_user", return_value=fake_user), \
         patch.object(user_routes, "db_auth_manager") as fake_db:
        fake_db.is_available.return_value = True
        fake_db.supabase = chain

        resp = client.post("/user/accept-terms")

    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["terms_version"] == user_routes.CURRENT_TERMS_VERSION
    assert body["terms_accepted_at"]
