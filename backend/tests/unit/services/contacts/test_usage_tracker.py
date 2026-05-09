"""Audit #46: per-user daily contact-lookup budget tracker."""

from unittest.mock import MagicMock, patch

import pytest

from services.contacts import usage_tracker as ut


def _make_supabase_with_select_data(data):
    """Mock service-role client that returns `data` from .select()...execute()."""
    chain = MagicMock(name="query_chain")
    chain.select.return_value = chain
    chain.update.return_value = chain
    chain.insert.return_value = chain
    chain.eq.return_value = chain
    chain.limit.return_value = chain
    chain.execute.return_value = MagicMock(data=data)
    client = MagicMock(name="supabase")
    client.table.return_value = chain
    return client, chain


def test_is_provider_response_only_apollo_and_prospeo():
    assert ut.is_provider_response("apollo") is True
    assert ut.is_provider_response("prospeo") is True
    # Cache hits and linkedin_fallback do NOT burn credits — must NOT count.
    assert ut.is_provider_response("cache") is False
    assert ut.is_provider_response("linkedin_fallback") is False
    assert ut.is_provider_response(None) is False
    assert ut.is_provider_response("") is False


@pytest.mark.asyncio
async def test_check_contact_budget_returns_used_zero_when_no_row():
    client, _ = _make_supabase_with_select_data(data=[])
    with patch.object(ut, "_get_admin_client", return_value=client):
        status = await ut.check_contact_budget("user-1")
    assert status.allowed is True
    assert status.used == 0
    assert status.cap >= 1
    assert status.remaining == status.cap


@pytest.mark.asyncio
async def test_check_contact_budget_blocks_when_over_cap(monkeypatch):
    """When today's lookup_count >= cap, allowed must be False."""
    monkeypatch.setattr(ut.settings.__class__, "contact_daily_cap",
                        property(lambda self: 5))
    client, _ = _make_supabase_with_select_data(data=[{"lookup_count": 5}])
    with patch.object(ut, "_get_admin_client", return_value=client):
        status = await ut.check_contact_budget("user-1")
    assert status.allowed is False
    assert status.used == 5
    assert status.cap == 5
    assert status.remaining == 0


@pytest.mark.asyncio
async def test_check_contact_budget_allows_when_under_cap(monkeypatch):
    monkeypatch.setattr(ut.settings.__class__, "contact_daily_cap",
                        property(lambda self: 5))
    client, _ = _make_supabase_with_select_data(data=[{"lookup_count": 4}])
    with patch.object(ut, "_get_admin_client", return_value=client):
        status = await ut.check_contact_budget("user-1")
    assert status.allowed is True
    assert status.used == 4


@pytest.mark.asyncio
async def test_check_contact_budget_fails_open_on_db_error():
    """A Supabase outage must NOT block contact lookups — fail open."""
    chain = MagicMock()
    chain.select.return_value = chain
    chain.eq.return_value = chain
    chain.limit.return_value = chain
    chain.execute.side_effect = RuntimeError("supabase down")
    client = MagicMock()
    client.table.return_value = chain
    with patch.object(ut, "_get_admin_client", return_value=client):
        status = await ut.check_contact_budget("user-1")
    assert status.allowed is True
    assert status.used == 0


@pytest.mark.asyncio
async def test_check_contact_budget_fails_open_when_no_admin_client():
    with patch.object(ut, "_get_admin_client", return_value=None):
        status = await ut.check_contact_budget("user-1")
    assert status.allowed is True
    assert status.used == 0


@pytest.mark.asyncio
async def test_record_lookup_inserts_when_no_existing_row():
    client, chain = _make_supabase_with_select_data(data=[])
    with patch.object(ut, "_get_admin_client", return_value=client):
        await ut.record_contact_lookup("user-1", "company-abc")

    # Insert path — verify .insert() was called, not .update().
    chain.insert.assert_called_once()
    insert_payload = chain.insert.call_args.args[0]
    assert insert_payload["user_id"] == "user-1"
    assert insert_payload["lookup_count"] == 1
    assert insert_payload["last_company_key"] == "company-abc"
    chain.update.assert_not_called()


@pytest.mark.asyncio
async def test_record_lookup_updates_when_row_exists():
    client, chain = _make_supabase_with_select_data(data=[{"lookup_count": 7}])
    with patch.object(ut, "_get_admin_client", return_value=client):
        await ut.record_contact_lookup("user-1", "company-abc")

    chain.update.assert_called_once()
    update_payload = chain.update.call_args.args[0]
    assert update_payload["lookup_count"] == 8  # 7 + 1
    chain.insert.assert_not_called()


@pytest.mark.asyncio
async def test_record_lookup_swallows_db_error():
    """A DB error during increment must NOT raise — fail-open policy."""
    chain = MagicMock()
    chain.select.return_value = chain
    chain.eq.return_value = chain
    chain.limit.return_value = chain
    chain.execute.side_effect = RuntimeError("supabase down")
    client = MagicMock()
    client.table.return_value = chain
    with patch.object(ut, "_get_admin_client", return_value=client):
        # Must not raise.
        await ut.record_contact_lookup("user-1", "company-abc")


@pytest.mark.asyncio
async def test_record_lookup_no_op_for_anonymous_user():
    client, chain = _make_supabase_with_select_data(data=[])
    with patch.object(ut, "_get_admin_client", return_value=client):
        await ut.record_contact_lookup("", "company-abc")
    # No DB call attempted for empty user_id.
    chain.select.assert_not_called()
    chain.insert.assert_not_called()


@pytest.mark.asyncio
async def test_record_lookup_truncates_long_company_key():
    client, chain = _make_supabase_with_select_data(data=[])
    long_key = "x" * 500
    with patch.object(ut, "_get_admin_client", return_value=client):
        await ut.record_contact_lookup("user-1", long_key)
    insert_payload = chain.insert.call_args.args[0]
    assert len(insert_payload["last_company_key"]) == 200
