"""Audit #43: ownership scoping on conversation_sessions update/end.

Verifies that update_conversation_session and end_conversation_session
filter the UPDATE by both thread_id AND user_id, so a caller with
another user's thread_id can't overwrite their session.

Tests are mock-only — they assert the chained .eq() calls Supabase
receives. Hitting a live DB isn't needed to prove the auth filter is
present.
"""

from unittest.mock import MagicMock

import pytest

from utils.db_auth import DatabaseAuthManager


def _make_manager_with_mock_supabase():
    """Build a manager with a mocked supabase client. Each .eq() returns the
    same mock so we can introspect the call chain."""
    mgr = DatabaseAuthManager.__new__(DatabaseAuthManager)
    chain = MagicMock(name="query_chain")
    chain.update.return_value = chain
    chain.select.return_value = chain
    chain.eq.return_value = chain
    chain.execute.return_value = MagicMock(data=[{"id": "row-1"}])
    supabase = MagicMock(name="supabase")
    supabase.table.return_value = chain
    mgr.supabase = supabase
    return mgr, chain


@pytest.mark.asyncio
async def test_update_conversation_session_filters_by_thread_and_user_id():
    mgr, chain = _make_manager_with_mock_supabase()

    ok = await mgr.update_conversation_session(
        thread_id="thread-abc",
        user_id="user-xyz",
        updates={"first_message": "hi"},
    )

    assert ok is True
    eq_calls = [tuple(c.args) for c in chain.eq.call_args_list]
    assert ("thread_id", "thread-abc") in eq_calls
    assert ("user_id", "user-xyz") in eq_calls, (
        "Audit #43: UPDATE must be scoped to the owning user_id"
    )


@pytest.mark.asyncio
async def test_update_conversation_session_returns_false_when_no_rows_match():
    """0 matching rows means either no such session OR not owned —
    both should return False without disclosing which."""
    mgr, chain = _make_manager_with_mock_supabase()
    chain.execute.return_value = MagicMock(data=[])  # ownership-denied path

    ok = await mgr.update_conversation_session(
        thread_id="thread-abc",
        user_id="not-the-owner",
        updates={"first_message": "hi"},
    )

    assert ok is False


@pytest.mark.asyncio
async def test_end_conversation_session_filters_select_and_update_by_user_id():
    mgr, chain = _make_manager_with_mock_supabase()

    ok = await mgr.end_conversation_session(
        thread_id="thread-abc",
        user_id="user-xyz",
        summary="done",
    )

    assert ok is True
    eq_calls = [tuple(c.args) for c in chain.eq.call_args_list]
    # Both the started_at SELECT and the UPDATE must be owner-scoped.
    # We expect ('thread_id', 'thread-abc') and ('user_id', 'user-xyz')
    # to appear at least twice each — once per query.
    assert eq_calls.count(("thread_id", "thread-abc")) >= 2
    assert eq_calls.count(("user_id", "user-xyz")) >= 2, (
        "Audit #43: both the SELECT and UPDATE in end_conversation_session "
        "must be scoped to the owning user_id"
    )


@pytest.mark.asyncio
async def test_update_conversation_session_requires_user_id_argument():
    """Signature regression: removing user_id (or making it optional)
    would silently let callers skip the ownership filter."""
    import inspect

    sig = inspect.signature(DatabaseAuthManager.update_conversation_session)
    params = sig.parameters
    assert "user_id" in params
    assert params["user_id"].default is inspect.Parameter.empty, (
        "user_id must be a required argument; an optional default reopens the audit hole"
    )


@pytest.mark.asyncio
async def test_end_conversation_session_requires_user_id_argument():
    import inspect

    sig = inspect.signature(DatabaseAuthManager.end_conversation_session)
    params = sig.parameters
    assert "user_id" in params
    assert params["user_id"].default is inspect.Parameter.empty
