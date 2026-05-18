# backend/services/email/webhook_service.py
"""
Webhook processing service for Phase 2B.

Processes incoming Resend webhooks to track email delivery and engagement.

Design decisions (from GPT5.2 review):
1. status is DELIVERY-ONLY: sent | delivered | bounced | failed
2. "opened" and "clicked" are derived from counters, NOT stored as status
3. Use datetime.now(timezone.utc).isoformat(), NOT 'now()' strings
4. Log activities for opens/bounces to enable follow-up rules

Following CODING_STANDARDS.md:
- Single responsibility: This service ONLY processes webhooks
- Pure functions for business logic
- IO at the edges (DB calls in service layer)
- Structured logging
- Dependency injection for testability
"""

import os
import hmac
import hashlib
import logging
from collections.abc import Mapping
from datetime import datetime, timezone
from typing import Optional, Dict, Any, Tuple

import httpx
from postgrest.exceptions import APIError as PostgrestAPIError
from svix.webhooks import Webhook, WebhookVerificationError

from .constants import (
    EmailStatus,
    WebhookEventType,
    ActivityType,
    WebhookDecision,
    WEBHOOK_SIGNATURE_HEADER,
    VALID_STATUS_TRANSITIONS,
)
from .models import (
    ResendWebhookPayload,
    WebhookProcessResult,
    EmailEngagementUpdate,
    EmailEventRecord,
    SentEmailRecord,
)
from .exceptions import (
    WebhookSignatureError,
    WebhookPayloadError,
    WebhookEventTypeError,
    EmailNotFoundError,
)
from utils.db_auth import get_shared_supabase_service_role

logger = logging.getLogger(__name__)


class WebhookService:
    """
    Service for processing Resend webhook events.

    Responsibilities:
    - Verify webhook signatures
    - Store raw events in email_events table
    - Update engagement counters on sent_emails
    - Log activities for engagement events

    Does NOT:
    - Send emails (that's EmailService)
    - Generate responses
    - Handle routing
    """

    def __init__(self, db_manager=None):
        """
        Initialize webhook service.

        Args:
            db_manager: Optional database manager for dependency injection.
                       If not provided, will import from utils.db_auth.
        """
        self.webhook_secret = os.getenv("RESEND_WEBHOOK_SECRET", "")
        self._db_manager = db_manager

    def _get_db_manager(self):
        """Get database manager (lazy load if not injected)."""
        if self._db_manager is None:
            from utils.db_auth import db_auth_manager
            self._db_manager = db_auth_manager
        return self._db_manager

    async def _get_service_client(self):
        """Get explicit service-role client for webhook-managed tables."""
        client, _ = await get_shared_supabase_service_role()
        return client

    def verify_signature(self, payload: bytes, headers: Mapping[str, str]) -> bool:
        """
        Verify Resend (Svix) webhook signature.

        Resend rides on Svix for webhook delivery. The Svix signature format
        is `v1,<base64(HMAC-SHA256(msg_id.timestamp.body))>` — NOT plain
        HMAC-SHA256-hex of the body. The previous implementation hashed only
        the body and hex-encoded the result, which never matched Svix's
        actual signatures, so verification silently failed for every real
        webhook callback. This now uses the official svix library which
        handles the canonical signed-string construction, base64 decoding,
        constant-time comparison, AND replay protection (timestamp window).

        Args:
            payload: Raw request body bytes (NOT JSON-decoded — the signed
                bytes must be exactly what Resend sent).
            headers: Request headers. Svix needs `svix-id`,
                `svix-timestamp`, and `svix-signature`. Pass
                `request.headers` directly — Starlette's Headers object is
                case-insensitive and Mapping-compatible.

        Returns:
            True if signature is valid, False otherwise.
        """
        if not self.webhook_secret:
            # SEC-2: Reject webhooks when secret is not configured (security fail-safe)
            logger.error(
                "WEBHOOK_SECRET_NOT_CONFIGURED",
                extra={"detail": "Rejecting webhook — set RESEND_WEBHOOK_SECRET to enable"}
            )
            return False

        # Svix expects exactly these three headers in the dict it receives.
        # Build a small dict so we work with both Starlette Headers and
        # plain dicts (case-insensitive lookup either way).
        svix_headers = {
            "svix-id": headers.get("svix-id", ""),
            "svix-timestamp": headers.get("svix-timestamp", ""),
            "svix-signature": headers.get("svix-signature", ""),
        }

        try:
            wh = Webhook(self.webhook_secret)
            wh.verify(payload, svix_headers)
            return True
        except WebhookVerificationError as e:
            # Bad signature, expired timestamp (>5min), or missing headers.
            # Logged at WARNING — operationally interesting but expected for
            # forged or replayed requests.
            logger.warning(
                "WEBHOOK_SIGNATURE_INVALID",
                extra={"error": str(e)}
            )
            return False
        except (ValueError, TypeError) as e:
            # Malformed secret format etc. ERROR-level — points at config bug.
            logger.error(
                "WEBHOOK_SIGNATURE_ERROR",
                extra={"error": str(e)}
            )
            return False

    # ============================================
    # Phase 2B.2: Idempotency & Invariant Methods
    # ============================================

    async def _is_duplicate_event(self, resend_event_id: Optional[str]) -> bool:
        """
        Check if event was already processed (idempotency).

        Args:
            resend_event_id: Resend's unique event ID

        Returns:
            True if event already exists in database, False otherwise
        """
        if not resend_event_id:
            return False  # No ID = can't dedupe, accept it

        db = self._get_db_manager()
        service_client = await self._get_service_client()
        if not db.is_available() or service_client is None:
            return False  # Can't check, accept it

        try:
            result = await service_client.table('email_events')\
                .select('id')\
                .eq('resend_event_id', resend_event_id)\
                .limit(1)\
                .execute()

            return bool(result.data)
        except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; idempotency check is best-effort.
            logger.error(
                "IDEMPOTENCY_CHECK_ERROR",
                extra={"error": str(e), "resend_event_id": resend_event_id}
            )
            return False  # On error, accept the event

    def _is_valid_status_transition(self, current: str, new: str) -> bool:
        """
        Check if status transition is valid (no regression).

        Enforces the delivery lifecycle:
        - sent → delivered, bounced, failed
        - delivered → bounced (complaint)
        - bounced → (terminal, no transitions)
        - failed → (terminal, no transitions)

        Args:
            current: Current email status
            new: Proposed new status

        Returns:
            True if transition is valid, False otherwise
        """
        allowed = VALID_STATUS_TRANSITIONS.get(current, [])
        return new in allowed

    async def _mark_contact_email_invalid(
        self,
        contact_id: Optional[str],
        bounce_reason: str,
        timestamp: str,
    ) -> None:
        """
        Mark contact's email as invalid after bounce.

        This prevents future sends to bounced addresses.

        Args:
            contact_id: ID of the contact to update
            bounce_reason: Reason from Resend webhook
            timestamp: When the bounce occurred
        """
        if not contact_id:
            return

        db = self._get_db_manager()
        service_client = await self._get_service_client()
        if not db.is_available() or service_client is None:
            return

        try:
            await service_client.table('company_contacts')\
                .update({
                    'email_status': 'invalid',
                    'bounce_reason': bounce_reason,
                    'bounced_at': timestamp,
                })\
                .eq('id', contact_id)\
                .execute()

            logger.info(
                "CONTACT_EMAIL_INVALIDATED",
                extra={
                    "contact_id": contact_id,
                    "reason": bounce_reason
                }
            )
        except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; DB updates are best-effort.
            logger.error(
                "MARK_INVALID_ERROR",
                extra={
                    "contact_id": contact_id,
                    "error": str(e)
                }
            )

    async def _add_to_suppression_list(self, email_address: str, reason: str) -> None:
        """Add email hash to suppression_list (matches email_service hash format)."""
        if not email_address:
            return
        service_client = await self._get_service_client()
        if service_client is None:
            return
        email_hash = hashlib.sha256(email_address.strip().lower().encode("utf-8")).hexdigest()
        try:
            await service_client.table("suppression_list").upsert(
                {"email_hash": email_hash, "reason": reason},
                on_conflict="email_hash",
            ).execute()
            logger.info("SUPPRESSION_ADDED", extra={"email_hash": email_hash[:12], "reason": reason})
        except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
            logger.error("SUPPRESSION_ADD_ERROR", extra={"error": str(e)})

    async def process_webhook(
        self,
        payload: ResendWebhookPayload,
    ) -> WebhookProcessResult:
        """
        Process a Resend webhook event.

        This is the main entry point for webhook processing.
        Phase 2B.2 adds idempotency, invariant enforcement, and bounce handling.

        It orchestrates:
        1. Idempotency check (dedupe webhook retries)
        2. Finding the email in our database
        3. Storing the raw event with resend_event_id
        4. Invariant-checked engagement updates
        5. Bounce handling (mark contact invalid)
        6. Logging activities where appropriate

        Args:
            payload: Parsed webhook payload from Resend

        Returns:
            WebhookProcessResult with decision field for operational visibility
        """
        # Extract resend_event_id for idempotency (Resend's unique event ID)
        resend_event_id = payload.data.get("id")

        try:
            # Extract event type
            try:
                event_type = payload.get_event_type()
            except ValueError as e:
                logger.warning(
                    "UNKNOWN_WEBHOOK_EVENT",
                    extra={"type": payload.type, "resend_event_id": resend_event_id}
                )
                return WebhookProcessResult(
                    success=True,
                    ignored=True,
                    decision=WebhookDecision.IGNORED_UNKNOWN_TYPE.value,
                    message=f"Unknown event type: {payload.type}",
                    resend_event_id=resend_event_id,
                )

            # Get external ID (Resend's email ID for lookup)
            external_id = payload.get_external_id()
            if not external_id:
                logger.warning(
                    "WEBHOOK_MISSING_EMAIL_ID",
                    extra={"type": payload.type, "resend_event_id": resend_event_id}
                )
                return WebhookProcessResult(
                    success=True,
                    ignored=True,
                    decision=WebhookDecision.IGNORED_MISSING_ID.value,
                    message="No email_id in webhook payload",
                    resend_event_id=resend_event_id,
                )

            # Phase 2B.2: Idempotency check - dedupe webhook retries
            if await self._is_duplicate_event(resend_event_id):
                logger.info(
                    "WEBHOOK_DUPLICATE",
                    extra={
                        "resend_event_id": resend_event_id,
                        "event_type": event_type.value,
                    }
                )
                return WebhookProcessResult(
                    success=True,
                    ignored=True,
                    decision=WebhookDecision.IGNORED_DUPLICATE.value,
                    message="Duplicate event ignored",
                    resend_event_id=resend_event_id,
                )

            logger.info(
                "WEBHOOK_RECEIVED",
                extra={
                    "event_type": event_type.value,
                    "external_id": external_id,
                    "resend_event_id": resend_event_id,
                }
            )

            # Find our email record
            email = await self._find_email_by_external_id(external_id)
            if not email:
                logger.warning(
                    "WEBHOOK_EMAIL_NOT_FOUND",
                    extra={"external_id": external_id, "resend_event_id": resend_event_id}
                )
                return WebhookProcessResult(
                    success=True,
                    ignored=True,
                    decision=WebhookDecision.IGNORED_NOT_FOUND.value,
                    message=f"Email not found: {external_id}",
                    resend_event_id=resend_event_id,
                )

            now = datetime.now(timezone.utc).isoformat()

            # Store raw event WITH resend_event_id for idempotency
            await self._store_event(
                email_id=email.id,
                event_type=event_type,
                metadata=payload.data,
                occurred_at=now,
                resend_event_id=resend_event_id,
            )

            # Phase 2B.2: Compute update with invariant checks
            update = self._compute_engagement_update(
                event_type=event_type,
                email=email,
                timestamp=now,
            )

            # Phase 2B.2: Check for invariant violation (status regression)
            if update is None and event_type in [WebhookEventType.DELIVERED, WebhookEventType.BOUNCED]:
                # Invariant violation - status regression attempted
                logger.warning(
                    "INVARIANT_REJECTED",
                    extra={
                        "email_id": email.id,
                        "event_type": event_type.value,
                        "current_status": email.status,
                        "resend_event_id": resend_event_id,
                    }
                )
                return WebhookProcessResult(
                    success=True,
                    email_id=email.id,
                    event_type=event_type.value,
                    ignored=True,
                    decision=WebhookDecision.REJECTED_INVARIANT.value,
                    message="Status regression rejected",
                    resend_event_id=resend_event_id,
                )

            # Apply updates to sent_emails
            if update:
                await self._update_email_engagement(email.id, update)

            # Phase 2B.2: Handle bounce - mark contact email invalid + suppress
            if event_type == WebhookEventType.BOUNCED:
                if email.contact_id:
                    bounce_reason = payload.data.get("reason", "Email bounced")
                    await self._mark_contact_email_invalid(
                        contact_id=email.contact_id,
                        bounce_reason=bounce_reason,
                        timestamp=now,
                    )
                await self._add_to_suppression_list(
                    email.to_email, reason=f"bounced: {payload.data.get('reason', 'hard bounce')}"
                )

            # Handle complaint - add to suppression list
            if event_type == WebhookEventType.COMPLAINED:
                await self._add_to_suppression_list(email.to_email, reason="complaint")

            # Log activity for significant events
            await self._log_activity_if_needed(
                event_type=event_type,
                email=email,
                metadata=payload.data,
            )

            logger.info(
                "WEBHOOK_PROCESSED",
                extra={
                    "email_id": email.id,
                    "event_type": event_type.value,
                    "decision": WebhookDecision.PROCESSED.value,
                    "resend_event_id": resend_event_id,
                }
            )

            return WebhookProcessResult(
                success=True,
                email_id=email.id,
                event_type=event_type.value,
                decision=WebhookDecision.PROCESSED.value,
                message="Event processed successfully",
                resend_event_id=resend_event_id,
            )

        except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; webhook processing can fail for expected transport/DB issues.
            logger.error(
                "WEBHOOK_PROCESS_ERROR",
                extra={
                    "error": str(e),
                    "type": payload.type,
                    "resend_event_id": resend_event_id,
                }
            )
            return WebhookProcessResult(
                success=False,
                decision=WebhookDecision.ERROR.value,
                message=str(e),
                resend_event_id=resend_event_id,
            )

    def _compute_engagement_update(
        self,
        event_type: WebhookEventType,
        email: SentEmailRecord,
        timestamp: str,
    ) -> Optional[EmailEngagementUpdate]:
        """
        Compute what fields to update on sent_emails.

        Pure function: No side effects, just computes the update.
        Phase 2B.2 adds invariant enforcement for status transitions.

        Args:
            event_type: Type of webhook event
            email: Current email record
            timestamp: ISO timestamp for the event

        Returns:
            EmailEngagementUpdate with fields to update, or None if:
            - No update needed (e.g., complaint event)
            - Invariant violation (status regression attempted)
        """
        # Get current status as string for comparison
        current_status = email.status if isinstance(email.status, str) else email.status.value

        if event_type == WebhookEventType.DELIVERED:
            # Phase 2B.2: INVARIANT - Status never regresses
            if not self._is_valid_status_transition(current_status, EmailStatus.DELIVERED.value):
                logger.warning(
                    "INVARIANT_REJECTED",
                    extra={
                        "reason": "status_regression",
                        "current": current_status,
                        "attempted": "delivered",
                    }
                )
                return None  # Reject update

            return EmailEngagementUpdate(
                status=EmailStatus.DELIVERED,
                delivered_at=timestamp,
            )

        elif event_type == WebhookEventType.OPENED:
            # Engagement tracking - increment counter
            new_count = (email.open_count or 0) + 1

            # Phase 2B.2: INVARIANT - Counters only increment
            # Defensive check: ensure we never decrease
            if new_count <= (email.open_count or 0):
                logger.warning(
                    "INVARIANT_REJECTED",
                    extra={
                        "reason": "counter_not_incrementing",
                        "current_count": email.open_count,
                        "computed_count": new_count,
                    }
                )
                return None

            update = EmailEngagementUpdate(open_count=new_count)

            # Set first_opened_at only on first open
            if new_count == 1:
                update.first_opened_at = timestamp

            return update

        elif event_type == WebhookEventType.CLICKED:
            # Engagement tracking - increment counter
            new_count = (email.click_count or 0) + 1

            # Phase 2B.2: INVARIANT - Counters only increment
            if new_count <= (email.click_count or 0):
                logger.warning(
                    "INVARIANT_REJECTED",
                    extra={
                        "reason": "counter_not_incrementing",
                        "current_count": email.click_count,
                        "computed_count": new_count,
                    }
                )
                return None

            update = EmailEngagementUpdate(click_count=new_count)

            # Set first_clicked_at only on first click
            if new_count == 1:
                update.first_clicked_at = timestamp

            return update

        elif event_type == WebhookEventType.BOUNCED:
            # Phase 2B.2: INVARIANT - Status never regresses
            if not self._is_valid_status_transition(current_status, EmailStatus.BOUNCED.value):
                logger.warning(
                    "INVARIANT_REJECTED",
                    extra={
                        "reason": "status_regression",
                        "current": current_status,
                        "attempted": "bounced",
                    }
                )
                return None  # Reject update

            return EmailEngagementUpdate(
                status=EmailStatus.BOUNCED,
                bounced_at=timestamp,
            )

        elif event_type == WebhookEventType.COMPLAINED:
            return None

        return None

    async def _find_email_by_external_id(
        self,
        external_id: str,
    ) -> Optional[SentEmailRecord]:
        """
        Find our email record by Resend's external ID.

        Args:
            external_id: Resend's message ID

        Returns:
            SentEmailRecord if found, None otherwise
        """
        db = self._get_db_manager()
        service_client = await self._get_service_client()

        if not db.is_available() or service_client is None:
            logger.warning("DB_UNAVAILABLE: cannot find email")
            return None

        try:
            result = await service_client.table('sent_emails')\
                .select('*')\
                .eq('external_id', external_id)\
                .execute()

            if not result.data:
                return None

            row = result.data[0]
            return SentEmailRecord(
                id=row['id'],
                user_id=row['user_id'],
                contact_id=row.get('contact_id'),
                company_id=row.get('company_id'),
                to_email=row['to_email'],
                subject=row['subject'],
                body_hash=row.get('body_hash'),
                external_id=row.get('external_id'),
                status=row.get('status', EmailStatus.SENT.value),
                sent_at=row.get('sent_at'),
                created_at=row.get('created_at'),
                delivered_at=row.get('delivered_at'),
                first_opened_at=row.get('first_opened_at'),
                open_count=row.get('open_count', 0),
                first_clicked_at=row.get('first_clicked_at'),
                click_count=row.get('click_count', 0),
                bounced_at=row.get('bounced_at'),
            )

        except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; email lookup can fail for expected transport/DB issues.
            logger.error(
                "FIND_EMAIL_ERROR",
                extra={"error": str(e), "external_id": external_id}
            )
            return None

    async def _store_event(
        self,
        email_id: str,
        event_type: WebhookEventType,
        metadata: Dict[str, Any],
        occurred_at: str,
        resend_event_id: Optional[str] = None,
    ) -> None:
        """
        Store raw webhook event in email_events table.

        Phase 2B.2 adds resend_event_id for idempotency.

        Args:
            email_id: Our internal email ID
            event_type: Type of event
            metadata: Raw webhook payload data
            occurred_at: When the event occurred
            resend_event_id: Resend's unique event ID for idempotency
        """
        db = self._get_db_manager()
        service_client = await self._get_service_client()

        if not db.is_available() or service_client is None:
            logger.warning("DB_UNAVAILABLE: skipping event storage")
            return

        try:
            insert_data = {
                'email_id': email_id,
                'event_type': event_type.value,
                'metadata': metadata,
                'occurred_at': occurred_at,
                'created_at': datetime.now(timezone.utc).isoformat(),
            }

            # Phase 2B.2: Include resend_event_id for idempotency
            if resend_event_id:
                insert_data['resend_event_id'] = resend_event_id

            await service_client.table('email_events').insert(insert_data).execute()

            logger.debug(
                "STORED_EMAIL_EVENT",
                extra={
                    "email_id": email_id,
                    "event_type": event_type.value,
                    "resend_event_id": resend_event_id,
                }
            )

        except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; event storage is best-effort.
            logger.error(
                "STORE_EVENT_ERROR",
                extra={"error": str(e), "email_id": email_id, "resend_event_id": resend_event_id}
            )

    async def _update_email_engagement(
        self,
        email_id: str,
        update: EmailEngagementUpdate,
    ) -> None:
        """
        Update engagement fields on sent_emails.

        Args:
            email_id: Our internal email ID
            update: Fields to update
        """
        db = self._get_db_manager()
        service_client = await self._get_service_client()

        if not db.is_available() or service_client is None:
            logger.warning("DB_UNAVAILABLE: skipping engagement update")
            return

        update_dict = update.to_update_dict()
        if not update_dict:
            return

        try:
            await service_client.table('sent_emails')\
                .update(update_dict)\
                .eq('id', email_id)\
                .execute()

            logger.debug(
                "UPDATED_EMAIL_ENGAGEMENT",
                extra={"email_id": email_id, "fields": list(update_dict.keys())}
            )

        except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; engagement update is best-effort.
            logger.error(
                "UPDATE_ENGAGEMENT_ERROR",
                extra={"error": str(e), "email_id": email_id}
            )

    async def _log_activity_if_needed(
        self,
        event_type: WebhookEventType,
        email: SentEmailRecord,
        metadata: Dict[str, Any],
    ) -> None:
        """
        Log activity for engagement events that warrant it.

        We log activities for:
        - email_opened (first open only, to trigger follow-up rules)
        - email_bounced (to surface delivery issues)
        - email_complained (spam complaints)

        We do NOT log activities for:
        - delivered (too noisy, expected outcome)
        - clicked (could add later if needed for insights)

        Args:
            event_type: Type of webhook event
            email: Email record
            metadata: Webhook payload for activity metadata
        """
        db = self._get_db_manager()
        service_client = await self._get_service_client()

        if not db.is_available() or service_client is None:
            return

        # Determine activity type
        activity_type: Optional[ActivityType] = None

        if event_type == WebhookEventType.OPENED:
            # Only log first open to avoid spam
            if email.open_count == 0:  # This is before increment
                activity_type = ActivityType.EMAIL_OPENED
        elif event_type == WebhookEventType.BOUNCED:
            activity_type = ActivityType.EMAIL_BOUNCED
        elif event_type == WebhookEventType.COMPLAINED:
            activity_type = ActivityType.EMAIL_COMPLAINED

        if not activity_type:
            return

        try:
            await service_client.table('activities').insert({
                'user_id': email.user_id,
                'contact_id': email.contact_id,
                'company_id': email.company_id,
                'activity_type': activity_type.value,
                'metadata': {
                    'email_id': email.id,
                    'to_email': email.to_email,
                    'subject': email.subject,
                    **{k: v for k, v in metadata.items() if k in ['bounce_type', 'reason']}
                }
            }).execute()

            logger.info(
                "LOGGED_ENGAGEMENT_ACTIVITY",
                extra={
                    "activity_type": activity_type.value,
                    "email_id": email.id,
                }
            )

        except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; activity logging is best-effort.
            logger.error(
                "LOG_ACTIVITY_ERROR",
                extra={"error": str(e), "email_id": email.id}
            )


# Singleton instance for shared use
webhook_service = WebhookService()
