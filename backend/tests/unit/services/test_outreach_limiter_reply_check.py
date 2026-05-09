"""Regression: outreach_limiter must check the canonical EMAIL_REPLIED
activity, not a stale "reply_received" string.

Background — services/outreach/outreach_limiter.py used to query
.eq("activity_type", "reply_received") to decide whether the user
already got a reply from a company (and therefore shouldn't send
another outreach). But "reply_received" is not a value any code in
the system writes; the canonical activity is
ActivityType.EMAIL_REPLIED = "email_replied" (defined in
models/tracking.py and allowed by the activities CHECK constraint
in migration 005). The old string mismatch made the safety check
a silent no-op — every reply check matched zero rows.

These tests pin two invariants:
1. The reply-check query filters on activity_type == "email_replied"
   (the value of ActivityType.EMAIL_REPLIED).
2. When that query returns rows, can_send_outreach blocks the
   outreach. (Was previously dead because the query never matched.)
"""

from unittest.mock import MagicMock, patch

import pytest

from models.tracking import ActivityType
from services.outreach.outreach_limiter import OutreachLimiterService


def _chain_returning(by_table):
    """Build a Supabase service-role client mock where each table()
    call returns a chain whose .execute() yields a different result.
    by_table maps table name → list of dict rows to return."""

    def make_chain(rows):
        chain = MagicMock(name="chain")
        for method in ("select", "eq", "gte", "limit"):
            getattr(chain, method).return_value = chain
        chain.execute.return_value = MagicMock(data=rows)
        return chain

    chains = {table: make_chain(rows) for table, rows in by_table.items()}
    client = MagicMock(name="supabase")
    client.table.side_effect = lambda name: chains.get(name, make_chain([]))
    return client, chains


def _make_service(client):
    svc = OutreachLimiterService.__new__(OutreachLimiterService)
    svc._db = MagicMock(is_available=MagicMock(return_value=True))
    svc._service_client = lambda: client  # type: ignore[assignment]
    return svc


@pytest.mark.asyncio
async def test_reply_check_uses_email_replied_activity_type():
    """The activities query must filter activity_type=email_replied,
    not the stale 'reply_received' string."""
    # No outreach_log hits, no activities hits — just probing the query shape.
    client, chains = _chain_returning(
        {
            "outreach_log": [],
            "activities": [],
            "company_blacklist": [],
        }
    )

    svc = _make_service(client)
    with patch.object(svc, "get_blacklisted_company_ids", return_value=set()):
        await svc.can_send_outreach(user_id="u-1", company_id="c-1", contact_id="ct-1")

    # All .eq() calls landed on the activities chain (single chain reused).
    activities_chain = chains["activities"]
    eq_calls = [tuple(c.args) for c in activities_chain.eq.call_args_list]
    assert ("activity_type", ActivityType.EMAIL_REPLIED.value) in eq_calls, (
        f"reply check must filter activity_type=email_replied; saw {eq_calls!r}"
    )
    # The stale string must NOT appear anywhere in the query.
    assert ("activity_type", "reply_received") not in eq_calls, (
        "Audit regression: stale 'reply_received' string is back in outreach_limiter"
    )


@pytest.mark.asyncio
async def test_reply_already_received_blocks_further_outreach():
    """When the activities query returns at least one EMAIL_REPLIED row,
    can_send_outreach must return (False, ...). This was dead before —
    the wrong activity_type meant the rows never matched."""
    client, _ = _chain_returning(
        {
            "outreach_log": [],
            "activities": [{"id": "a-1"}],  # 1 reply already exists
            "company_blacklist": [],
        }
    )

    svc = _make_service(client)
    with patch.object(svc, "get_blacklisted_company_ids", return_value=set()):
        ok, reason = await svc.can_send_outreach(
            user_id="u-1",
            company_id="c-1",
            contact_id="ct-1",
        )

    assert ok is False
    assert reason and "Reply already received" in reason


@pytest.mark.asyncio
async def test_no_reply_lets_outreach_proceed():
    """Sanity: with zero email_replied activities and no other limits
    hit, can_send_outreach returns (True, None)."""
    client, _ = _chain_returning(
        {
            "outreach_log": [],
            "activities": [],
            "company_blacklist": [],
        }
    )

    svc = _make_service(client)
    with patch.object(svc, "get_blacklisted_company_ids", return_value=set()):
        ok, reason = await svc.can_send_outreach(
            user_id="u-1",
            company_id="c-1",
            contact_id="ct-1",
        )

    assert ok is True
    assert reason is None


def test_email_replied_enum_string_value_is_canonical():
    """Pin the enum value so a future rename is caught here, not in
    production where the activities CHECK constraint would reject the
    insert (or worse, silently miss this safety check again)."""
    assert ActivityType.EMAIL_REPLIED.value == "email_replied"
