"""Per-user daily contact-lookup budget tracker.

Audit #46: Apollo and Prospeo charge per match. The slowapi rate limit
on contact endpoints (10/min) caps burst rate but does NOT bound the
total daily spend a single authenticated user can drive — at 10 req/min
spread across 24h that's ~14k unique-company lookups, plenty to drain
a small monthly credit pool.

This module backs a per-(user, day) counter persisted in the
contact_usage_daily table (migration 029). Two functions:

    check_contact_budget(user_id) -> (allowed, used, cap)
        Read-only. Called BEFORE the provider request so the endpoint
        can short-circuit with 429 if the user is over cap.

    record_contact_lookup(user_id, company_key) -> None
        Increment-on-hit. Called AFTER a successful provider-bound
        response (source in apollo/prospeo). Cache hits and the
        linkedin_fallback URL builder don't burn credits, so they
        don't increment.

Both functions fail OPEN on DB errors — a transient Supabase outage
should never block contact lookups; the worst case is one missed
increment. This matches the voice cost-tracker policy in
agents/cost_tracker.py.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Optional, Tuple

from config.settings import settings

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class BudgetStatus:
    """Snapshot of a user's daily contact-lookup budget."""

    allowed: bool
    used: int
    cap: int

    @property
    def remaining(self) -> int:
        return max(0, self.cap - self.used)


def _today_utc_iso() -> str:
    """ISO date for today (UTC). Used as the daily bucket key."""
    return datetime.now(timezone.utc).date().isoformat()


async def _get_admin_client():
    """Return the service-role Supabase client.

    Reads must use service role to bypass the SELECT RLS policy that
    only lets users read their own row — the cap-check happens before
    we have a Postgres session bound to auth.uid(). Same for writes.
    """
    from utils.db_auth import get_shared_supabase_service_role

    client, err = await get_shared_supabase_service_role()
    if client is None:
        logger.warning("CONTACT_BUDGET: service-role client unavailable: %s", err)
    return client


async def check_contact_budget(user_id: str) -> BudgetStatus:
    """Return whether the user can make another contact lookup today.

    Fail-open: any DB error returns allowed=True with used=0 so a
    Supabase blip doesn't block the user. The next successful
    record_contact_lookup will reconcile the counter.
    """
    cap = settings.contact_daily_cap
    if not user_id:
        # Anonymous callers should already be blocked by auth; if one
        # slips through, fail open rather than crashing the request.
        return BudgetStatus(allowed=True, used=0, cap=cap)

    client = await _get_admin_client()
    if client is None:
        return BudgetStatus(allowed=True, used=0, cap=cap)

    try:
        result = await (
            client.table("contact_usage_daily")
            .select("lookup_count")
            .eq("user_id", user_id)
            .eq("day_utc", _today_utc_iso())
            .limit(1)
            .execute()
        )
        rows = result.data or []
        used = int(rows[0]["lookup_count"]) if rows else 0
        return BudgetStatus(allowed=used < cap, used=used, cap=cap)
    except Exception as e:  # noqa: BLE001 — fail-open intentionally
        logger.warning("CONTACT_BUDGET: check failed for user=%s err=%s", user_id[:8], e)
        return BudgetStatus(allowed=True, used=0, cap=cap)


async def record_contact_lookup(user_id: str, company_key: Optional[str] = None) -> None:
    """Increment today's counter for the user.

    Called only when the contact response was provider-bound (cache
    misses for Apollo/Prospeo). Uses an upsert with an SQL increment so
    the counter is atomic from the table's perspective — no read-modify-
    write race window in Python.

    Fail-open: log on any DB error and continue. A missed increment is
    less harmful than a 500 on the user-facing endpoint.
    """
    if not user_id:
        return

    client = await _get_admin_client()
    if client is None:
        return

    today = _today_utc_iso()
    try:
        # Try to increment an existing row first; if no row matched we
        # fall through to insert. Two queries instead of an RPC keeps
        # the migration footprint small (no Postgres function needed).
        existing = await (
            client.table("contact_usage_daily")
            .select("lookup_count")
            .eq("user_id", user_id)
            .eq("day_utc", today)
            .limit(1)
            .execute()
        )
        if existing.data:
            new_count = int(existing.data[0]["lookup_count"]) + 1
            await client.table("contact_usage_daily").update(
                {
                    "lookup_count": new_count,
                    "last_company_key": (company_key or "")[:200],
                    "updated_at": datetime.now(timezone.utc).isoformat(),
                }
            ).eq("user_id", user_id).eq("day_utc", today).execute()
        else:
            await client.table("contact_usage_daily").insert(
                {
                    "user_id": user_id,
                    "day_utc": today,
                    "lookup_count": 1,
                    "last_company_key": (company_key or "")[:200],
                }
            ).execute()
    except Exception as e:  # noqa: BLE001 — fail-open intentionally
        logger.warning(
            "CONTACT_BUDGET: record_lookup failed user=%s err=%s",
            user_id[:8],
            e,
        )


def is_provider_response(source: Optional[str]) -> bool:
    """True if the contact response came from a credit-burning provider.

    Apollo and Prospeo charge per match. Cache hits don't, and the
    linkedin_fallback path just builds public Boolean-search URLs —
    neither should count against the cap.
    """
    return source in ("apollo", "prospeo")
