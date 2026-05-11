import logging
from typing import Optional

import httpx
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field
from postgrest.exceptions import APIError as PostgrestAPIError

from middleware.auth import get_current_user
from services.user.stripe_billing_service import stripe_billing_service

logger = logging.getLogger(__name__)

router = APIRouter(tags=["billing"])


class CheckoutRequest(BaseModel):
    plan: str = Field(..., pattern="^(monthly|annual)$")


# ---- Response models ---- #

class BillingStatus(BaseModel):
    """Snapshot of the user's Stripe subscription state."""

    class Config:
        extra = "allow"

    subscription_status: Optional[str] = None
    stripe_customer_id: Optional[str] = None
    stripe_subscription_id: Optional[str] = None
    stripe_price_id: Optional[str] = None
    trial_expires_at: Optional[str] = None
    current_period_end: Optional[str] = None
    access_allowed: bool = False


class CheckoutSessionResult(BaseModel):
    url: str
    session_id: str


class PortalSessionResult(BaseModel):
    url: str


class StripeWebhookResult(BaseModel):
    status: str


@router.get("/billing/status", response_model=BillingStatus)
async def get_billing_status(request: Request):
    current_user = get_current_user(request)
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")

    try:
        result = await stripe_billing_service.get_status(
            user_id=current_user.id,
            email=current_user.email,
        )
        return {
            "subscription_status": result.subscription_status,
            "stripe_customer_id": result.stripe_customer_id,
            "stripe_subscription_id": result.stripe_subscription_id,
            "stripe_price_id": result.stripe_price_id,
            "trial_expires_at": result.trial_expires_at,
            "current_period_end": result.current_period_end,
            "access_allowed": result.access_allowed,
        }
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as exc:
        logger.error("BILLING_STATUS_FAILED: %s", exc)
        raise HTTPException(status_code=500, detail="Failed to load billing status")


@router.post("/billing/checkout", response_model=CheckoutSessionResult)
async def create_checkout_session(request: Request, body: CheckoutRequest):
    current_user = get_current_user(request)
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")

    try:
        result = stripe_billing_service.create_checkout_session(
            user_id=current_user.id,
            email=current_user.email,
            plan=body.plan,
        )
        return {"url": result.url, "session_id": result.session_id}
    except ValueError as exc:
        logger.warning("BILLING_CHECKOUT_VALIDATION: %s", exc)
        raise HTTPException(status_code=400, detail="Invalid checkout request")
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, TypeError, KeyError) as exc:
        logger.error("BILLING_CHECKOUT_FAILED: %s", exc)
        raise HTTPException(status_code=500, detail="Failed to create checkout session")


@router.post("/billing/portal", response_model=PortalSessionResult)
async def create_billing_portal_session(request: Request):
    current_user = get_current_user(request)
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")

    try:
        url = stripe_billing_service.create_billing_portal_session(
            user_id=current_user.id,
            email=current_user.email,
        )
        return {"url": url}
    except ValueError as exc:
        logger.warning("BILLING_PORTAL_VALIDATION: %s", exc)
        raise HTTPException(status_code=400, detail="Invalid billing portal request")
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, TypeError, KeyError) as exc:
        logger.error("BILLING_PORTAL_FAILED: %s", exc)
        raise HTTPException(status_code=500, detail="Failed to create billing portal session")


@router.post("/billing/webhook", response_model=StripeWebhookResult)
async def stripe_webhook(request: Request):
    # CA.10: Catch specific Stripe exceptions explicitly (signature
    # verification, invalid payload) so we can log/respond differently
    # rather than swallowing all errors as one "Invalid Stripe webhook".
    try:
        payload = await request.body()
        signature = request.headers.get("Stripe-Signature", "")
        event = stripe_billing_service.construct_webhook_event(payload=payload, signature=signature)
        stripe_billing_service.handle_webhook_event(event)
        return {"status": "ok"}
    except ValueError as exc:
        logger.warning("STRIPE_WEBHOOK_VALIDATION: %s", exc)
        raise HTTPException(status_code=400, detail="Invalid webhook payload")
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError) as exc:
        logger.error("STRIPE_WEBHOOK_DOWNSTREAM: %s", exc)
        raise HTTPException(status_code=500, detail="Webhook downstream error")
    except Exception:
        # Stripe SDK raises SignatureVerificationError (a subclass of
        # stripe.error.StripeError) for bad signatures. Importing stripe at
        # module scope can fail in environments without the SDK; catch
        # broadly here. logger.exception captures the full traceback so we
        # can see what actually came out of the SDK.
        logger.exception("STRIPE_WEBHOOK_FAILED")
        raise HTTPException(status_code=400, detail="Invalid Stripe webhook")
