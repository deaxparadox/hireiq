# backend/services/email/email_service.py
"""
Email sending service for Phase 2A.

Sends emails via Resend API, stores records, and auto-updates company status.

Design decisions (from GPT5.2 review):
1. status is DELIVERY-ONLY: sent | failed | delivered | bounced
2. Auto-update company status is SAFE - only if NO prior email_sent activity exists
3. Use datetime.utcnow().isoformat(), NOT 'now()' strings
4. Store body_hash instead of full body for privacy

Following CODING_STANDARDS.md:
- Typed inputs/outputs (Pydantic models)
- Enums for fixed values
- Domain exceptions
- Structured logging
"""

import os
import uuid
import hashlib
import logging
from datetime import datetime
from typing import Optional, List

from .constants import (
    EmailStatus,
    ActivityType,
    DEFAULT_FROM_DOMAIN,
    CUSTOM_HEADER_EMAIL_ID,
)
from .models import SentEmailRecord, EmailResult
from .exceptions import (
    EmailNotConfiguredError,
    EmailSendError,
    EmailStorageError,
)

logger = logging.getLogger(__name__)


class EmailService:
    """
    Minimal email service - send only, tracking in Phase 2B.

    Thread-safe and can be shared across requests.
    """

    def __init__(self, db_manager=None):
        """
        Initialize email service.

        Args:
            db_manager: Optional database manager for dependency injection.
                       If not provided, will import from utils.db_auth.
        """
        self.api_key = os.getenv("RESEND_API_KEY")
        self.from_domain = os.getenv("EMAIL_FROM_DOMAIN", DEFAULT_FROM_DOMAIN)
        self._resend = None
        self._db_manager = db_manager

    def _get_db_manager(self):
        """Get database manager (lazy load if not injected)."""
        if self._db_manager is None:
            from utils.db_auth import db_auth_manager
            self._db_manager = db_auth_manager
        return self._db_manager

    def _get_resend(self):
        """Lazy-load resend to avoid import errors if not installed."""
        if self._resend is None:
            try:
                import resend
                if self.api_key:
                    resend.api_key = self.api_key
                self._resend = resend
            except ImportError:
                logger.warning("RESEND_IMPORT_FAILED: resend package not installed")
                return None
        return self._resend

    def is_configured(self) -> bool:
        """Check if email service is properly configured."""
        return bool(self.api_key)

    async def send_email(
        self,
        user_id: str,
        user_name: str,
        user_email: str,
        to_email: str,
        subject: str,
        body_html: str,
        contact_id: Optional[str] = None,
        company_id: Optional[str] = None,
    ) -> EmailResult:
        """
        Send email via Resend and store in database.

        Args:
            user_id: ID of the user sending the email
            user_name: Display name for the from field
            user_email: User's email for reply-to
            to_email: Recipient email address
            subject: Email subject line
            body_html: HTML body content
            contact_id: Optional contact ID for tracking
            company_id: Optional company ID for tracking

        Returns:
            EmailResult with success status and IDs

        Note:
            Does not raise exceptions - returns EmailResult with error field set.
            This ensures email failures don't crash the caller.
        """
        if not self.is_configured():
            return EmailResult(
                success=False,
                error="Email service not configured. Set RESEND_API_KEY."
            )

        resend = self._get_resend()
        if resend is None:
            return EmailResult(
                success=False,
                error="Resend package not installed"
            )

        # Generate email ID first
        email_id = str(uuid.uuid4())

        # From address (platform sends on behalf of user)
        from_email = f"{user_name} <noreply@{self.from_domain}>"

        try:
            # Send via Resend
            response = resend.Emails.send({
                "from": from_email,
                "to": to_email,
                "subject": subject,
                "html": body_html,
                "reply_to": user_email,
                "headers": {
                    CUSTOM_HEADER_EMAIL_ID: email_id,
                }
            })

            external_id = (
                response.get("id") if isinstance(response, dict)
                else getattr(response, 'id', None)
            )

            # Create typed record
            record = SentEmailRecord(
                id=email_id,
                user_id=user_id,
                contact_id=contact_id,
                company_id=company_id,
                to_email=to_email,
                subject=subject,
                body_hash=hashlib.sha256(body_html.encode()).hexdigest(),
                external_id=external_id,
                status=EmailStatus.SENT,
            )

            # Store in database
            await self._store_sent_email(record)

            # Log activity
            await self._log_email_activity(
                user_id=user_id,
                contact_id=contact_id,
                company_id=company_id,
                subject=subject,
                to_email=to_email,
            )

            # Auto-update company status to 'contacted' if appropriate
            if company_id:
                await self._auto_update_company_status(user_id, company_id)

            logger.info(
                "EMAIL_SENT",
                extra={
                    "email_id": email_id,
                    "to_email": to_email,
                    "external_id": external_id,
                }
            )
            return EmailResult(
                success=True,
                email_id=email_id,
                external_id=external_id
            )

        except Exception as e:
            logger.error(
                "EMAIL_SEND_ERROR",
                extra={"error": str(e), "to_email": to_email}
            )
            return EmailResult(success=False, error=str(e))

    async def _store_sent_email(self, record: SentEmailRecord) -> None:
        """Store sent email record in database."""
        db = self._get_db_manager()

        if not db.is_available():
            logger.warning("DB_UNAVAILABLE: skipping sent_email storage")
            return

        try:
            now = datetime.utcnow().isoformat()

            db.supabase.table('sent_emails').insert({
                'id': record.id,
                'user_id': record.user_id,
                'contact_id': record.contact_id,
                'company_id': record.company_id,
                'to_email': record.to_email,
                'subject': record.subject,
                'body_hash': record.body_hash,
                'external_id': record.external_id,
                'status': record.status.value if isinstance(record.status, EmailStatus) else record.status,
                'sent_at': now,
                'created_at': now,
            }).execute()

            logger.debug(
                "STORED_SENT_EMAIL",
                extra={"email_id": record.id}
            )

        except Exception as e:
            logger.error(
                "STORE_SENT_EMAIL_ERROR",
                extra={"error": str(e), "email_id": record.id}
            )
            # Don't fail the send operation if storage fails

    async def _log_email_activity(
        self,
        user_id: str,
        contact_id: Optional[str],
        company_id: Optional[str],
        subject: str,
        to_email: str,
    ) -> None:
        """Log email_sent activity to activities table."""
        db = self._get_db_manager()

        if not db.is_available():
            logger.warning("DB_UNAVAILABLE: skipping activity log")
            return

        try:
            db.supabase.table('activities').insert({
                'user_id': user_id,
                'contact_id': contact_id,
                'company_id': company_id,
                'activity_type': ActivityType.EMAIL_SENT.value,
                'metadata': {
                    'subject': subject,
                    'to_email': to_email,
                }
            }).execute()

            logger.debug(
                "LOGGED_EMAIL_ACTIVITY",
                extra={"activity_type": ActivityType.EMAIL_SENT.value, "to_email": to_email}
            )

        except Exception as e:
            logger.error(
                "LOG_EMAIL_ACTIVITY_ERROR",
                extra={"error": str(e)}
            )

    async def _auto_update_company_status(self, user_id: str, company_id: str) -> None:
        """
        Auto-update company status to 'contacted' - but only if safe.

        SAFE RULE (from GPT5.2 review):
        - Only auto-update if NO prior email_sent activity exists for this company
        - Otherwise: User sends second email → status flips again → confusing
        """
        db = self._get_db_manager()

        if not db.is_available():
            return

        try:
            # Check if any prior email_sent activity exists for this company
            prior_emails = db.supabase.table('activities')\
                .select('id')\
                .eq('user_id', user_id)\
                .eq('company_id', company_id)\
                .eq('activity_type', ActivityType.EMAIL_SENT.value)\
                .execute()

            # If we have more than 1 email_sent activity, this is not the first email
            if prior_emails.data and len(prior_emails.data) > 1:
                logger.info(
                    "SKIP_AUTO_UPDATE",
                    extra={
                        "company_id": company_id,
                        "reason": "prior_email_exists",
                        "email_count": len(prior_emails.data)
                    }
                )
                return

            # Check current status - only update if 'interested'
            result = db.supabase.table('saved_companies')\
                .select('status')\
                .eq('id', company_id)\
                .eq('user_id', user_id)\
                .execute()

            if result.data and result.data[0].get('status') == 'interested':
                now = datetime.utcnow().isoformat()

                db.supabase.table('saved_companies')\
                    .update({
                        'status': 'contacted',
                        'contacted_at': now,
                    })\
                    .eq('id', company_id)\
                    .eq('user_id', user_id)\
                    .execute()

                logger.info(
                    "AUTO_STATUS_UPDATE",
                    extra={"company_id": company_id, "new_status": "contacted"}
                )

        except Exception as e:
            logger.error(
                "AUTO_UPDATE_STATUS_ERROR",
                extra={"error": str(e), "company_id": company_id}
            )

    async def get_sent_emails(
        self,
        user_id: str,
        company_id: Optional[str] = None,
        contact_id: Optional[str] = None,
        limit: int = 50,
    ) -> List[SentEmailRecord]:
        """
        Get user's sent emails with optional filtering.

        Args:
            user_id: ID of the user
            company_id: Optional company ID filter
            contact_id: Optional contact ID filter
            limit: Max number of results (default 50)

        Returns:
            List of SentEmailRecord objects
        """
        db = self._get_db_manager()

        if not db.is_available():
            return []

        try:
            query = db.supabase.table('sent_emails')\
                .select('*')\
                .eq('user_id', user_id)\
                .order('sent_at', desc=True)\
                .limit(limit)

            if company_id:
                query = query.eq('company_id', company_id)
            if contact_id:
                query = query.eq('contact_id', contact_id)

            result = query.execute()

            # Convert to typed records
            records = []
            for row in (result.data or []):
                try:
                    records.append(SentEmailRecord(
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
                    ))
                except Exception as e:
                    logger.warning(
                        "PARSE_EMAIL_RECORD_ERROR",
                        extra={"error": str(e), "row_id": row.get('id')}
                    )

            return records

        except Exception as e:
            logger.error(
                "GET_SENT_EMAILS_ERROR",
                extra={"error": str(e), "user_id": user_id}
            )
            return []


# Singleton instance for shared use
email_service = EmailService()
