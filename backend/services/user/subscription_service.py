from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

import httpx
from postgrest.exceptions import APIError as PostgrestAPIError

from utils.db_auth import db_auth_manager

logger = logging.getLogger(__name__)

TRIAL_DAYS = 7
SUBSCRIPTION_STATUSES = frozenset({"trial", "active", "expired", "cancelled"})


@dataclass
class SubscriptionAccess:
    status: str
    access_allowed: bool
    reason: str
    trial_expires_at: Optional[str] = None
    current_period_end: Optional[str] = None
    # True when access was denied because the system couldn't determine the
    # real subscription status (DB outage, lookup error). Callers should
    # surface a "temporarily unavailable" 503 rather than a 402 "subscribe
    # to continue" — the user's subscription state is unknown, not denied.
    transient: bool = False


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _parse_timestamp(value: Any) -> Optional[datetime]:
    if not value or not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


class SubscriptionService:
    """Canonical subscription status loader and access evaluator."""

    def _trial_expiry_iso(self) -> str:
        return (_utcnow() + timedelta(days=TRIAL_DAYS)).isoformat()

    async def _bootstrap_trial_row(self, *, user_id: str, email: Optional[str]) -> None:
        """Best-effort row bootstrap so new users get a persisted trial window."""
        if not db_auth_manager.supabase:
            return

        bootstrap_payload = {
            "user_id": user_id,
            "resume_email": email,
            "subscription_status": "trial",
            "trial_expires_at": self._trial_expiry_iso(),
            "subscription_started_at": _utcnow().isoformat(),
            "subscription_updated_at": _utcnow().isoformat(),
        }
        bootstrap_payload = {k: v for k, v in bootstrap_payload.items() if v not in (None, "")}

        try:
            await db_auth_manager.supabase.table("user_profiles").insert(bootstrap_payload).execute()
            logger.info("SUBSCRIPTION: bootstrapped trial profile row for user=%s", user_id[:8])
        except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError) as exc:
            logger.warning("SUBSCRIPTION: bootstrap row skipped for user=%s: %s", user_id[:8], exc)

    async def _mark_trial_expired(self, *, user_id: str) -> None:
        """Best-effort transition from trial to expired once the window closes."""
        if not db_auth_manager.supabase:
            return
        try:
            await db_auth_manager.supabase.table("user_profiles").update({
                "subscription_status": "expired",
                "subscription_updated_at": _utcnow().isoformat(),
            }).eq("user_id", user_id).eq("subscription_status", "trial").execute()
        except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError) as exc:
            logger.warning("SUBSCRIPTION: could not mark expired for user=%s: %s", user_id[:8], exc)

    async def get_access(self, *, user_id: str, email: Optional[str]) -> SubscriptionAccess:
        """Return access status for a user. Fails CLOSED when DB is unavailable.

        Previously fail-open: a Supabase outage gave every user — including
        expired trials and cancelled subscriptions — full access and unlimited
        Gemini calls. Now fail-closed with transient=True so the middleware
        can return 503 (try again) rather than 402 (you must subscribe).
        Logs at ERROR level so the outage surfaces in alerting, not just as
        a customer-support spike.
        """
        if not db_auth_manager.is_available() or not db_auth_manager.supabase:
            logger.error(
                "SUBSCRIPTION: DB unavailable, denying access (fail-closed) for user=%s",
                user_id[:8],
            )
            return SubscriptionAccess(
                status="unknown",
                access_allowed=False,
                reason="db_unavailable",
                transient=True,
            )

        try:
            result = await (
                db_auth_manager.supabase.table("user_profiles")
                .select(
                    "subscription_status, trial_expires_at, subscription_current_period_end"
                )
                .eq("user_id", user_id)
                .limit(1)
                .execute()
            )
        except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError) as exc:
            logger.error(
                "SUBSCRIPTION: lookup failed for user=%s, denying access (fail-closed): %s",
                user_id[:8], exc,
            )
            return SubscriptionAccess(
                status="unknown",
                access_allowed=False,
                reason="lookup_failed",
                transient=True,
            )

        row = result.data[0] if result.data else None
        if not row:
            await self._bootstrap_trial_row(user_id=user_id, email=email)
            return SubscriptionAccess(
                status="trial",
                access_allowed=True,
                reason="new_user_trial",
                trial_expires_at=self._trial_expiry_iso(),
            )

        status = str(row.get("subscription_status") or "trial").strip().lower()
        if status not in SUBSCRIPTION_STATUSES:
            status = "trial"

        trial_expires_at = row.get("trial_expires_at")
        current_period_end = row.get("subscription_current_period_end")
        now = _utcnow()
        trial_expiry = _parse_timestamp(trial_expires_at)
        period_end = _parse_timestamp(current_period_end)

        if status == "active":
            return SubscriptionAccess(
                status="active",
                access_allowed=True,
                reason="active_subscription",
                current_period_end=current_period_end,
            )

        if status == "trial":
            if trial_expiry and now > trial_expiry:
                await self._mark_trial_expired(user_id=user_id)
                return SubscriptionAccess(
                    status="expired",
                    access_allowed=False,
                    reason="trial_expired",
                    trial_expires_at=trial_expires_at,
                )
            return SubscriptionAccess(
                status="trial",
                access_allowed=True,
                reason="trial_active",
                trial_expires_at=trial_expires_at or self._trial_expiry_iso(),
            )

        if status == "cancelled":
            if period_end and now <= period_end:
                return SubscriptionAccess(
                    status="cancelled",
                    access_allowed=True,
                    reason="cancelled_but_in_period",
                    current_period_end=current_period_end,
                )
            return SubscriptionAccess(
                status="cancelled",
                access_allowed=False,
                reason="cancelled_period_ended",
                current_period_end=current_period_end,
            )

        return SubscriptionAccess(
            status="expired",
            access_allowed=False,
            reason="expired_subscription",
            current_period_end=current_period_end,
        )


subscription_service = SubscriptionService()
