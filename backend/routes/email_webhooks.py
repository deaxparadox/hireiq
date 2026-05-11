# backend/routes/email_webhooks.py
"""
Webhook routes for Resend email tracking (Phase 2B).

Contains endpoint for:
- POST /webhooks/resend - Receive Resend webhook events

Design decisions:
- No authentication required (webhooks come from Resend, not users)
- Signature verification for security
- Always return 200 OK to prevent Resend retries (we handle errors internally)

Following CODING_STANDARDS.md:
- Routes are thin - delegate to service layer
- Structured logging
- Clear error handling
"""

import logging
from typing import Optional

from fastapi import APIRouter, Request, HTTPException
from pydantic import BaseModel

import httpx
from services.email.webhook_service import webhook_service
from services.email.models import ResendWebhookPayload
from services.email.constants import WEBHOOK_SIGNATURE_HEADER

logger = logging.getLogger(__name__)

# Initialize router
router = APIRouter(prefix="/webhooks", tags=["webhooks"])


class ResendWebhookResult(BaseModel):
    """Response for POST /webhooks/resend.

    Always returns 200 OK so Resend doesn't retry; the `status` field
    distinguishes success vs internal error (logged + monitored, but
    Resend should not back off)."""
    status: str
    message: Optional[str] = None
    email_id: Optional[str] = None
    event_type: Optional[str] = None


class WebhookHealth(BaseModel):
    status: str
    endpoint: str
    signature_verification: bool


@router.post("/resend", response_model=ResendWebhookResult)
async def resend_webhook(request: Request):
    """
    Handle Resend webhook events.

    Resend sends events for:
    - email.delivered - Email was delivered to recipient
    - email.opened - Recipient opened the email
    - email.clicked - Recipient clicked a link
    - email.bounced - Email bounced
    - email.complained - Recipient marked as spam

    IMPORTANT (from GPT5.2 review):
    - status is DELIVERY-ONLY: sent | delivered | bounced | failed
    - opened/clicked are tracked via counters, NOT status
    - Use datetime.now(timezone.utc).isoformat(), NOT 'now()' strings

    Returns:
        Always 200 OK to prevent Resend retries.
        Processing errors are logged but don't cause HTTP errors.
    """
    try:
        # Get raw body for signature verification — must be the exact bytes
        # Resend signed (no JSON re-encoding).
        body = await request.body()

        # Pass the full headers Mapping. Svix needs svix-id, svix-timestamp,
        # and svix-signature; the service extracts them itself.
        if not webhook_service.verify_signature(body, request.headers):
            logger.warning(
                "WEBHOOK_SIGNATURE_INVALID",
                extra={"signature_present": bool(request.headers.get(WEBHOOK_SIGNATURE_HEADER))}
            )
            # Return 401 for invalid signature
            # This tells Resend not to retry (bad signature won't fix itself)
            raise HTTPException(status_code=401, detail="Invalid signature")

        # Parse payload
        try:
            payload_data = await request.json()
            payload = ResendWebhookPayload(**payload_data)
        except (ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; payload parsing/validation can fail for expected shape errors.
            logger.error(
                "WEBHOOK_PARSE_ERROR",
                extra={"error": str(e)}
            )
            # Return 200 even for parse errors to prevent retries
            return {"status": "error", "message": "Invalid payload format"}

        # Process the webhook
        result = await webhook_service.process_webhook(payload)

        logger.info(
            "WEBHOOK_HANDLED",
            extra={
                "event_type": payload.type,
                "success": result.success,
                "ignored": result.ignored,
            }
        )

        return {
            "status": "ok" if result.success else "error",
            "message": result.message,
            "email_id": result.email_id,
            "event_type": result.event_type,
        }

    except HTTPException:
        raise
    except (httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; webhook handler should degrade on expected transport/state issues.
        logger.error(
            "WEBHOOK_HANDLER_ERROR",
            extra={"error": str(e)}
        )
        # Return 200 to prevent Resend retries
        # We log the error for debugging but don't fail the webhook
        return {"status": "error", "message": "Internal processing error"}


@router.get("/resend/health", response_model=WebhookHealth)
async def webhook_health():
    """
    Health check for webhook endpoint.

    Useful for monitoring and verifying the endpoint is reachable.
    """
    return {
        "status": "healthy",
        "endpoint": "/webhooks/resend",
        "signature_verification": bool(webhook_service.webhook_secret),
    }
