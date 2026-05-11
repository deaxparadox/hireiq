"""
Email routes - Send emails via platform (Phase 2A).

Contains endpoints for:
- POST /api/emails/send - Send an email
- GET /api/emails/sent - List user's sent emails

Design decisions (from GPT5.2 review):
- status is DELIVERY-ONLY: sent | failed | delivered | bounced
- Auto-update company status to 'contacted' only on first email
- body_hash stored instead of full body for privacy
"""

import logging
from typing import Optional

import httpx
from postgrest.exceptions import APIError as PostgrestAPIError
from fastapi import APIRouter, HTTPException, Request, Query
from pydantic import BaseModel, EmailStr

from middleware.auth import get_current_user
from middleware.rate_limit import limiter
from models.api_response import ApiListResponse
from services.email.email_service import email_service
from services.outreach import OutreachLimiterService

logger = logging.getLogger(__name__)
outreach_limiter = OutreachLimiterService()

# Initialize router
router = APIRouter(prefix="/emails", tags=["emails"])


# ============================================
# REQUEST/RESPONSE MODELS
# ============================================

class SendEmailRequest(BaseModel):
    """Request model for sending an email."""
    to_email: EmailStr
    subject: str
    body_html: str
    contact_id: Optional[str] = None
    company_id: Optional[str] = None


class SendEmailResponse(BaseModel):
    """Response model for email send operation."""
    success: bool
    email_id: Optional[str] = None
    message: str


class SentEmail(BaseModel):
    """Model for a sent email record.

    Audit G3: includes Phase-2B engagement fields so the frontend
    /app/emails page can render delivery status + opens + clicks +
    bounce reasons without a second round-trip.
    """
    id: str
    to_email: str
    subject: str
    status: str
    sent_at: str
    contact_id: Optional[str] = None
    company_id: Optional[str] = None
    # Engagement tracking (populated by Resend webhooks → email_events).
    delivered_at: Optional[str] = None
    first_opened_at: Optional[str] = None
    open_count: int = 0
    first_clicked_at: Optional[str] = None
    click_count: int = 0
    bounced_at: Optional[str] = None


class SentEmailsResponse(BaseModel):
    """Response model for listing sent emails."""
    emails: list[SentEmail]
    total_count: int


# ============================================
# EMAIL ENDPOINTS
# ============================================

@router.post("/send", response_model=SendEmailResponse)
@limiter.limit("5/minute")  # SEC-9: Resend has sending limits, prevent spam
async def send_email(
    email_request: SendEmailRequest,
    request: Request,
):
    """
    Send an email via the platform.

    The email is sent from the platform domain (noreply@mail.interestink.com)
    with the user's email set as reply-to, so recipients can reply directly
    to the user's personal email.

    This endpoint will:
    1. Send the email via Resend API
    2. Store the sent email record in database
    3. Log an email_sent activity
    4. Auto-update company status to 'contacted' (first email only)

    Returns:
        SendEmailResponse with email_id if successful
    """
    try:
        current_user = get_current_user(request)
        if not current_user:
            raise HTTPException(status_code=401, detail="Authentication required")

        logger.info(
            f"SEND_EMAIL: user={current_user.email}, "
            f"to={email_request.to_email}, "
            f"company_id={email_request.company_id}"
        )

        # Check if email service is configured
        if not email_service.is_configured():
            raise HTTPException(
                status_code=503,
                detail="Email service not configured. RESEND_API_KEY is missing."
            )

        # Get user display name (fallback to email prefix)
        user_name = getattr(current_user, 'full_name', None) or current_user.email.split('@')[0]

        # Send email
        if email_request.company_id:
            can_send, blocked_reason = await outreach_limiter.can_send_outreach(
                user_id=str(current_user.id),
                company_id=email_request.company_id,
                contact_id=email_request.contact_id,
            )
            if not can_send:
                raise HTTPException(status_code=429, detail=blocked_reason or "Outreach temporarily blocked")

        result = await email_service.send_email(
            user_id=str(current_user.id),
            user_name=user_name,
            user_email=current_user.email,
            to_email=email_request.to_email,
            subject=email_request.subject,
            body_html=email_request.body_html,
            contact_id=email_request.contact_id,
            company_id=email_request.company_id,
        )

        if not result.success:
            logger.error(f"   - Email send failed: {result.error}")
            raise HTTPException(status_code=500, detail=result.error)

        logger.info(f"   - Email sent successfully: {result.email_id}")
        if email_request.company_id:
            await outreach_limiter.log_outreach_attempt(
                user_id=str(current_user.id),
                company_id=email_request.company_id,
                contact_id=email_request.contact_id,
                channel="email",
            )

        return SendEmailResponse(
            success=True,
            email_id=result.email_id,
            message="Email sent successfully"
        )

    except HTTPException:
        raise
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; email send can fail for expected transport/DB issues.
        logger.exception(f"SEND_EMAIL failed: {e}")
        raise HTTPException(status_code=500, detail="Failed to send email")


@router.get("/sent", response_model=ApiListResponse[SentEmail])
async def get_sent_emails(
    request: Request,
    company_id: Optional[str] = Query(None, description="Filter by company ID"),
    contact_id: Optional[str] = Query(None, description="Filter by contact ID"),
    limit: int = Query(50, ge=1, le=200, description="Max items to return"),
):
    """
    Get user's sent emails, optionally filtered by company or contact.

    Returns emails in reverse chronological order (most recent first).
    """
    try:
        current_user = get_current_user(request)
        if not current_user:
            raise HTTPException(status_code=401, detail="Authentication required")

        logger.info(
            f"GET_SENT_EMAILS: user={current_user.email}, "
            f"company_id={company_id}, contact_id={contact_id}"
        )

        emails = await email_service.get_sent_emails(
            user_id=str(current_user.id),
            company_id=company_id,
            contact_id=contact_id,
            limit=limit,
        )

        logger.info(f"   - Found {len(emails)} sent emails")

        # Transform to response model (emails are now SentEmailRecord objects).
        # Audit G3: forward engagement fields too so the frontend can render
        # delivered/opened/clicked badges from a single payload.
        sent_emails = [
            SentEmail(
                id=e.id,
                to_email=e.to_email,
                subject=e.subject,
                status=e.status if isinstance(e.status, str) else e.status.value,
                sent_at=e.sent_at or "",
                contact_id=e.contact_id,
                company_id=e.company_id,
                delivered_at=e.delivered_at,
                first_opened_at=e.first_opened_at,
                open_count=e.open_count or 0,
                first_clicked_at=e.first_clicked_at,
                click_count=e.click_count or 0,
                bounced_at=e.bounced_at,
            )
            for e in emails
        ]

        # TD1-7: Standardize list endpoints to {data, count}.
        return ApiListResponse(data=sent_emails, count=len(sent_emails))

    except HTTPException:
        raise
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; email listing can fail for expected transport/DB issues.
        logger.exception(f"GET_SENT_EMAILS failed: {e}")
        raise HTTPException(status_code=500, detail="Failed to get sent emails")


@router.get("/status")
async def get_email_service_status():
    """
    Check if email service is configured and available.

    Useful for frontend to show/hide send button based on availability.
    """
    is_configured = email_service.is_configured()

    return {
        "configured": is_configured,
        "message": "Email service is ready" if is_configured else "Email service not configured (RESEND_API_KEY missing)"
    }
