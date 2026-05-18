"""Unit tests for the three primary write paths in user_interactions_routes:

  - POST /feedback   — thumbs up/down on a chat message
  - POST /bookmarks  — save a chat message
  - POST /reports    — report bad content

The full route file is 1100+ lines and exercises Supabase + LangGraph
checkpointer. We mock both so these run hermetically against an in-
memory FastAPI app.
"""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from routes import user_interactions_routes as routes_mod


@pytest.fixture
def fake_user():
    u = MagicMock()
    u.id = "00000000-0000-0000-0000-000000000001"
    u.email = "user@example.com"
    return u


@pytest.fixture
def fake_supabase():
    """Returns a fluent chain that records calls + can be inspected."""
    # build is *very* fluent — chain everything to return self.
    chain = MagicMock(name="supabase")
    chain.table.return_value = chain
    chain.select.return_value = chain
    chain.insert.return_value = chain
    chain.update.return_value = chain
    chain.eq.return_value = chain
    chain.is_.return_value = chain
    # Default execute → empty data (no pre-existing rows). Tests override
    # for the "duplicate row" path.
    chain.execute.return_value = MagicMock(data=[])
    return chain


@pytest.fixture
def client(fake_user, fake_supabase):
    app = FastAPI()
    app.include_router(routes_mod.router)

    # Patches that survive per-test via the fixtures below.
    with patch.object(routes_mod, "get_current_user", return_value=fake_user), \
         patch.object(routes_mod, "validate_session",
                      new=AsyncMock(return_value=(True, ""))), \
         patch.object(routes_mod, "get_db_connection", return_value=fake_supabase), \
         patch.object(routes_mod, "is_database_available", return_value=True), \
         patch("utils.db_auth.log_user_interaction", new=AsyncMock()):
        yield TestClient(app)


# ============================================
# POST /feedback
# ============================================

def test_submit_feedback_creates_new_row(client, fake_supabase):
    """Happy path: no prior feedback for this (thread, message) → insert."""
    # Existing-feedback check returns empty; insert returns the new row.
    fake_supabase.execute.side_effect = [
        MagicMock(data=[]),                              # existing check
        MagicMock(data=[{"id": "fb-1"}]),                # insert
    ]

    resp = client.post(
        "/feedback",
        json={
            "message_id": 1,
            "feedback_type": "thumbs_up",
            "feedback_value": True,
            "thread_id": "conv-1",
        },
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["message"].startswith("Feedback created")
    assert body["data"]["action"] == "created"
    assert body["data"]["feedback_type"] == "thumbs_up"


def test_submit_feedback_updates_existing_row(client, fake_supabase):
    """If the user already gave feedback on this message, route updates."""
    fake_supabase.execute.side_effect = [
        MagicMock(data=[{"id": "fb-existing", "feedback_value": False}]),
        MagicMock(data=[{"id": "fb-existing"}]),
    ]

    resp = client.post(
        "/feedback",
        json={
            "message_id": 1,
            "feedback_type": "thumbs_down",
            "feedback_value": False,
            "thread_id": "conv-1",
        },
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["data"]["action"] == "updated"


def test_submit_feedback_rejects_invalid_payload(client):
    """Missing required field → 422 from Pydantic without touching DB."""
    resp = client.post("/feedback", json={"message_id": 1, "thread_id": "x"})
    assert resp.status_code == 422


def test_submit_feedback_invalid_session_returns_422(client, fake_supabase):
    """When validate_session returns False AND recovery doesn't unstick it,
    the route should refuse with 422 + requires_refresh hint."""
    with patch.object(routes_mod, "validate_session",
                      new=AsyncMock(return_value=(False, "session not found"))), \
         patch.object(routes_mod, "recover_or_create_session",
                      new=AsyncMock(return_value=("conv-1", "requires_initialization", "init needed"))):
        resp = client.post(
            "/feedback",
            json={
                "message_id": 1,
                "feedback_type": "thumbs_up",
                "feedback_value": True,
                "thread_id": "conv-stale",
            },
        )
    assert resp.status_code == 422
    detail = resp.json()["detail"]
    assert detail["error"] == "session_invalid"
    assert detail["requires_refresh"] is True


# ============================================
# POST /bookmarks
# ============================================

def test_create_bookmark_happy_path(client, fake_supabase):
    """Happy path: duplicate-check returns empty, insert returns new row."""
    fake_supabase.execute.side_effect = [
        MagicMock(data=[]),                              # dup check
        MagicMock(data=[{"id": "bm-1"}]),                # insert
    ]

    resp = client.post(
        "/bookmarks",
        json={
            "message_id": 7,
            "thread_id": "conv-1",
            "message_content": "Some bookmarked content here",
            "message_type": "bot",
            "tags": ["fintech", "saved"],
        },
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["data"]["bookmark_id"]
    assert body["data"]["action"] == "created"


def test_create_bookmark_returns_already_exists_when_dup(client, fake_supabase):
    """If the user already bookmarked this message, route short-circuits."""
    fake_supabase.execute.return_value = MagicMock(data=[{"id": "bm-prev"}])

    resp = client.post(
        "/bookmarks",
        json={
            "message_id": 7,
            "thread_id": "conv-1",
            "message_content": "x",
            "message_type": "bot",
        },
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["data"]["action"] == "already_exists"
    assert body["data"]["bookmark_id"] == "bm-prev"


def test_create_bookmark_tags_normalised_before_insert(client, fake_supabase):
    """Whitespace + casing on tags should be normalised by the validator.

    Tags aren't echoed in the response, but the insert payload should
    have already been normalised. Verify by inspecting the supabase
    insert() call args."""
    fake_supabase.execute.side_effect = [
        MagicMock(data=[]),
        MagicMock(data=[{"id": "bm-1"}]),
    ]

    resp = client.post(
        "/bookmarks",
        json={
            "message_id": 8,
            "thread_id": "conv-1",
            "message_content": "x",
            "message_type": "user",
            "tags": ["  FINTECH  ", "fintech", " Saved "],
        },
    )
    assert resp.status_code == 200

    # The .insert() call is the one with the bookmark dict payload —
    # find it in the call history and verify the normalised tags.
    inserts = [c for c in fake_supabase.insert.call_args_list if c.args]
    assert inserts, "no insert call recorded"
    inserted_row = inserts[0].args[0]
    assert inserted_row["tags"] == ["fintech", "saved"]


# ============================================
# POST /reports
# ============================================

def test_submit_report_happy_path(client, fake_supabase):
    # Reports flow has no existence check — just one insert.
    fake_supabase.execute.return_value = MagicMock(data=[{"id": "r-1"}])

    resp = client.post(
        "/reports",
        json={
            "message_id": 9,
            "thread_id": "conv-1",
            "report_type": "incorrect_information",
            "report_reason": "The salary range is wildly off for this market",
            "reported_content": "Engineers make $30k in NYC",
            "content_type": "bot_response",
            "severity": "medium",
        },
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["data"]["report_id"]
    assert body["data"]["severity"] == "medium"


def test_submit_report_rejects_too_short_reason(client):
    """report_reason has min_length=10 — shorter input → 422."""
    resp = client.post(
        "/reports",
        json={
            "message_id": 9,
            "thread_id": "conv-1",
            "report_type": "incorrect_information",
            "report_reason": "bad",  # < 10 chars
            "reported_content": "x",
        },
    )
    assert resp.status_code == 422
