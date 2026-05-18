from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Optional

import httpx
from postgrest.exceptions import APIError as PostgrestAPIError
from stripe import StripeClient

from config.settings import settings
from services.user.subscription_service import SubscriptionAccess, subscription_service
from utils.db_auth import db_auth_manager

logger = logging.getLogger(__name__)

PLAN_TO_PRICE_ID = {
    "monthly": lambda: settings.stripe_price_monthly_id,
    "annual": lambda: settings.stripe_price_annual_id,
}


@dataclass
class CheckoutSessionResult:
    url: str
    session_id: str


@dataclass
class BillingStatusResult:
    subscription_status: str
    stripe_customer_id: Optional[str]
    stripe_subscription_id: Optional[str]
    stripe_price_id: Optional[str]
    trial_expires_at: Optional[str]
    current_period_end: Optional[str]
    access_allowed: bool


def _utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _stripe_attr(obj: Any, *path: str) -> Any:
    current = obj
    for part in path:
        if current is None:
            return None
        if isinstance(current, dict):
            current = current.get(part)
        else:
            current = getattr(current, part, None)
    return current


class StripeBillingService:
    def __init__(self) -> None:
        self._client: Optional[StripeClient] = None

    def _get_client(self) -> StripeClient:
        if not settings.stripe_secret_key:
            raise ValueError("Stripe is not configured")
        if self._client is None:
            self._client = StripeClient(settings.stripe_secret_key)
        return self._client

    def _price_id_for_plan(self, plan: str) -> str:
        getter = PLAN_TO_PRICE_ID.get(plan)
        if not getter:
            raise ValueError("Unsupported billing plan")
        price_id = getter()
        if not price_id:
            raise ValueError(f"Stripe price ID is not configured for plan '{plan}'")
        return price_id

    def map_stripe_status(self, stripe_status: Optional[str]) -> str:
        """Canonical mapping from Stripe subscription state to app access state.

        Unknown statuses fail-closed to "cancelled". Previously they defaulted
        to "active" — any Stripe state we hadn't seen (e.g. "incomplete",
        "paused", or anything Stripe adds in future) silently granted full
        access. New unknowns get logged so the operator can extend the map.
        """
        status = (stripe_status or "").strip().lower()
        if status == "trialing":
            return "trial"
        if status in {"active", "past_due"}:
            return "active"
        if status in {"canceled", "cancelled", "unpaid", "incomplete_expired", "incomplete", "paused"}:
            return "cancelled"
        logger.warning(
            "STRIPE: unknown subscription status %r — mapping to 'cancelled' (fail-closed). "
            "Add to map_stripe_status if this is a legitimate active state.",
            stripe_status,
        )
        return "cancelled"

    async def _upsert_billing_fields(self, *, user_id: str, email: Optional[str], fields: dict[str, Any]) -> None:
        """Single write path for billing fields in user_profiles."""
        if not db_auth_manager.supabase:
            return

        clean_fields = {k: v for k, v in fields.items() if v is not None}
        payload = {
            "user_id": user_id,
            "resume_email": email,
            "subscription_updated_at": _utcnow_iso(),
            **clean_fields,
        }
        payload = {k: v for k, v in payload.items() if v is not None}
        try:
            existing = await (
                db_auth_manager.supabase.table("user_profiles")
                .select("id")
                .eq("user_id", user_id)
                .limit(1)
                .execute()
            )
            if existing.data:
                await db_auth_manager.supabase.table("user_profiles").update(payload).eq("user_id", user_id).execute()
            else:
                await db_auth_manager.supabase.table("user_profiles").insert(payload).execute()
        except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError) as exc:
            logger.error("BILLING: failed to upsert billing fields for user=%s: %s", user_id[:8], exc)
            raise

    async def _load_billing_row(self, user_id: str) -> dict[str, Any]:
        if not db_auth_manager.supabase:
            return {}
        result = await (
            db_auth_manager.supabase.table("user_profiles")
            .select(
                "resume_email, subscription_status, trial_expires_at, subscription_current_period_end, "
                "stripe_customer_id, stripe_subscription_id, stripe_price_id"
            )
            .eq("user_id", user_id)
            .limit(1)
            .execute()
        )
        return result.data[0] if result.data else {}

    async def ensure_customer(self, *, user_id: str, email: str) -> str:
        row = await self._load_billing_row(user_id)
        existing_customer_id = row.get("stripe_customer_id")
        if existing_customer_id:
            return str(existing_customer_id)

        client = self._get_client()
        customer = client.v1.customers.create(
            params={
                "email": email,
                "metadata": {"user_id": user_id},
            }
        )
        customer_id = str(_stripe_attr(customer, "id"))
        await self._upsert_billing_fields(
            user_id=user_id,
            email=email,
            fields={"stripe_customer_id": customer_id},
        )
        return customer_id

    async def get_status(self, *, user_id: str, email: str) -> BillingStatusResult:
        access: SubscriptionAccess = await subscription_service.get_access(user_id=user_id, email=email)
        row = await self._load_billing_row(user_id)
        return BillingStatusResult(
            subscription_status=access.status,
            stripe_customer_id=row.get("stripe_customer_id"),
            stripe_subscription_id=row.get("stripe_subscription_id"),
            stripe_price_id=row.get("stripe_price_id"),
            trial_expires_at=access.trial_expires_at or row.get("trial_expires_at"),
            current_period_end=access.current_period_end or row.get("subscription_current_period_end"),
            access_allowed=access.access_allowed,
        )

    async def create_checkout_session(self, *, user_id: str, email: str, plan: str) -> CheckoutSessionResult:
        client = self._get_client()
        customer_id = await self.ensure_customer(user_id=user_id, email=email)
        price_id = self._price_id_for_plan(plan)
        session = client.v1.checkout.sessions.create(
            params={
                "mode": "subscription",
                "customer": customer_id,
                "line_items": [{"price": price_id, "quantity": 1}],
                "success_url": f"{settings.frontend_url}/app/settings?tab=upgrade&checkout=success",
                "cancel_url": f"{settings.frontend_url}/app/settings?tab=upgrade&checkout=cancelled",
                "client_reference_id": user_id,
                "metadata": {"user_id": user_id, "plan": plan, "price_id": price_id},
            }
        )
        return CheckoutSessionResult(
            url=str(_stripe_attr(session, "url")),
            session_id=str(_stripe_attr(session, "id")),
        )

    async def create_billing_portal_session(self, *, user_id: str, email: str) -> str:
        row = await self._load_billing_row(user_id)
        customer_id = row.get("stripe_customer_id")
        if not customer_id:
            customer_id = await self.ensure_customer(user_id=user_id, email=email)

        client = self._get_client()
        portal = client.v1.billing_portal.sessions.create(
            params={
                "customer": customer_id,
                "return_url": f"{settings.frontend_url}/app/settings?tab=upgrade",
            }
        )
        return str(_stripe_attr(portal, "url"))

    def construct_webhook_event(self, *, payload: bytes, signature: str):
        if not settings.stripe_webhook_secret:
            raise ValueError("Stripe webhook secret is not configured")
        client = self._get_client()
        return client.construct_event(payload, signature, settings.stripe_webhook_secret)

    async def handle_webhook_event(self, event: Any) -> None:
        event_type = _stripe_attr(event, "type")
        if event_type not in {
            "checkout.session.completed",
            "customer.subscription.created",
            "customer.subscription.updated",
            "customer.subscription.deleted",
        }:
            return

        obj = _stripe_attr(event, "data", "object")
        metadata = _stripe_attr(obj, "metadata") or {}
        user_id = metadata.get("user_id")

        customer_id = _stripe_attr(obj, "customer")
        subscription_id = _stripe_attr(obj, "id")
        price_id = _stripe_attr(obj, "items", "data")
        if isinstance(price_id, list) and price_id:
            price_id = _stripe_attr(price_id[0], "price", "id")
        if event_type == "checkout.session.completed":
            subscription_id = _stripe_attr(obj, "subscription")

        if event_type.startswith("customer.subscription."):
            stripe_status = _stripe_attr(obj, "status")
            current_period_end = _stripe_attr(obj, "current_period_end")
        else:
            stripe_status = "active"
            current_period_end = None

        if not user_id and customer_id:
            result = await (
                db_auth_manager.supabase.table("user_profiles")
                .select("user_id, resume_email")
                .eq("stripe_customer_id", customer_id)
                .limit(1)
                .execute()
            )
            if result.data:
                user_id = result.data[0].get("user_id")
        if not user_id:
            logger.warning("BILLING: webhook ignored, no user mapping for event=%s", event_type)
            return

        row = await self._load_billing_row(user_id)
        email = row.get("resume_email")
        subscription_status = self.map_stripe_status(stripe_status)
        fields = {
            "stripe_customer_id": customer_id,
            "stripe_subscription_id": subscription_id,
            "stripe_price_id": price_id,
            "subscription_status": subscription_status,
            "subscription_current_period_end": (
                datetime.fromtimestamp(current_period_end, tz=timezone.utc).isoformat()
                if isinstance(current_period_end, (int, float))
                else row.get("subscription_current_period_end")
            ),
        }
        await self._upsert_billing_fields(user_id=user_id, email=email, fields=fields)


stripe_billing_service = StripeBillingService()
