# backend/services/email/email_service.py
"""
Email sending service for Phase 2A.

Sends emails via Resend API, stores records, and auto-updates company status.

Design decisions (from GPT5.2 review):
1. status is DELIVERY-ONLY: sent | failed | delivered | bounced
2. Auto-update company status is SAFE - only if NO prior email_sent activity exists
3. Use datetime.now(timezone.utc).isoformat(), NOT 'now()' strings
4. Store body_hash instead of full body for privacy

Following CODING_STANDARDS.md:
- Typed inputs/outputs (Pydantic models)
- Enums for fixed values
- Domain exceptions
- Structured logging
"""

import asyncio
import os
import uuid
import hashlib
import logging
from datetime import datetime, timezone
from typing import Any, Dict, Optional, List, Tuple

from utils.pii import mask_email

import httpx
from postgrest.exceptions import APIError as PostgrestAPIError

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
from config.settings import settings
from utils.db_auth import get_shared_supabase_service_role
from utils.tokens import generate_unsubscribe_token

logger = logging.getLogger(__name__)

# Resend SDK is synchronous and has no built-in timeout/retry. The audit
# called out hangs on transient errors. We wrap the call in asyncio.to_thread
# so we can apply a per-attempt timeout, and retry transient failures with
# exponential backoff. Permanent errors (auth, validation) fail fast — those
# raise on the first attempt and won't be retried because we only retry
# the explicit transient bucket below.
RESEND_PER_ATTEMPT_TIMEOUT_S = 10.0
RESEND_MAX_ATTEMPTS = 3
RESEND_BACKOFF_BASE_S = 0.5

# Transient errors worth retrying. We deliberately DO NOT include broad
# Exception here — auth failures, malformed payloads, etc. should surface
# immediately rather than burn 3× the latency.
_RESEND_TRANSIENT_ERRORS = (
    asyncio.TimeoutError,
    TimeoutError,
    ConnectionError,
    OSError,
    httpx.TransportError,
    httpx.TimeoutException,
)


async def _send_via_resend_with_retry(
    resend_module: Any,
    payload: Dict[str, Any],
    *,
    idempotency_key: Optional[str] = None,
) -> Any:
    """Run the synchronous resend.Emails.send in a worker thread with a
    per-attempt timeout and bounded retries on transient errors.

    The resend module is passed in (rather than imported here) so tests
    can supply a mock; in production it's the lazy-loaded module returned
    by EmailService._get_resend().

    When `idempotency_key` is provided, it is forwarded to Resend as the
    `Idempotency-Key` header via SendOptions (SDK >= 2.30). Resend dedupes
    server-side within a 24h window — so two racing requests with the
    same key won't double-charge or double-deliver, even if our app-level
    distributed lock is bypassed (e.g. Redis unavailable). Audit #25.

    Raises the last transient exception if all attempts time out / fail
    transiently. Re-raises any non-transient exception immediately.
    """
    # SendOptions is the kw the SDK uses for non-payload knobs like the
    # idempotency key. Older SDKs that don't accept it would 500 on the
    # extra positional, so only pass when we have a key.
    options = {"idempotency_key": idempotency_key} if idempotency_key else None

    last_exc: Optional[BaseException] = None
    for attempt in range(1, RESEND_MAX_ATTEMPTS + 1):
        try:
            if options is None:
                return await asyncio.wait_for(
                    asyncio.to_thread(resend_module.Emails.send, payload),
                    timeout=RESEND_PER_ATTEMPT_TIMEOUT_S,
                )
            return await asyncio.wait_for(
                asyncio.to_thread(resend_module.Emails.send, payload, options),
                timeout=RESEND_PER_ATTEMPT_TIMEOUT_S,
            )
        except _RESEND_TRANSIENT_ERRORS as exc:
            last_exc = exc
            logger.warning(
                "RESEND_TRANSIENT_ERROR attempt=%d/%d error=%s",
                attempt, RESEND_MAX_ATTEMPTS, type(exc).__name__,
            )
            if attempt == RESEND_MAX_ATTEMPTS:
                break
            await asyncio.sleep(RESEND_BACKOFF_BASE_S * (2 ** (attempt - 1)))

    assert last_exc is not None  # only path that breaks the loop
    raise last_exc


def _compute_email_idempotency_key(user_id: str, to_email: str, body_hash: str) -> str:
    """Stable idempotency key for a (user, recipient, content) triple.

    Same body to same recipient from same user → same key → Resend
    dedupes server-side within its 24h window. Different body (intentional
    follow-up with rewritten copy) → different key → goes through. The
    app-level 24h dedup query and DB-level UNIQUE on
    (user_id, to_email, sent_at) cover the same-content-different-time
    case.

    sha256 hex is 64 chars; Resend accepts up to 256."""
    h = hashlib.sha256()
    h.update(user_id.encode("utf-8"))
    h.update(b":")
    h.update(to_email.lower().encode("utf-8"))
    h.update(b":")
    h.update(body_hash.encode("utf-8"))
    return h.hexdigest()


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
        env_from_domain = os.getenv("EMAIL_FROM_DOMAIN")
        self.from_domain = env_from_domain or DEFAULT_FROM_DOMAIN
        # Audit fix: surface deployments that forgot to set EMAIL_FROM_DOMAIN
        # so misconfig is visible at startup rather than after emails ship
        # from an unverified sender. Logged once per service init.
        if not env_from_domain:
            logger.warning(
                "EMAIL_FROM_DOMAIN env var not set — falling back to default %r. "
                "Set EMAIL_FROM_DOMAIN explicitly in production to ensure SPF/DKIM alignment.",
                DEFAULT_FROM_DOMAIN,
            )
        self._resend = None
        self._db_manager = db_manager

    def _get_db_manager(self):
        """Get database manager (lazy load if not injected)."""
        if self._db_manager is None:
            from utils.db_auth import db_auth_manager
            self._db_manager = db_auth_manager
        return self._db_manager

    async def _get_service_client(self):
        """Get explicit service-role client for shared/compliance tables."""
        client, _ = await get_shared_supabase_service_role()
        return client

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

    # ============================================
    # Phase 2B.2: Bounce Prevention
    # ============================================

    async def _is_contact_email_valid(
        self,
        contact_id: Optional[str],
    ) -> Tuple[bool, Optional[str]]:
        """
        Check if contact's email is valid for sending.

        Phase 2B.2: Prevents sending to emails that have previously bounced.

        Args:
            contact_id: ID of the contact to check

        Returns:
            Tuple of (is_valid, reason):
            - (True, None) if email is valid for sending
            - (False, reason) if email is invalid (previously bounced)
        """
        if not contact_id:
            return True, None  # No contact = can't check, allow send

        db = self._get_db_manager()
        service_client = await self._get_service_client()
        if not db.is_available() or service_client is None:
            logger.warning("CONTACT_VALIDITY_CHECK_UNAVAILABLE")
            return False, "Email safety check unavailable"

        try:
            result = await service_client.table('company_contacts')\
                .select('email_status, bounce_reason')\
                .eq('id', contact_id)\
                .execute()

            if result.data:
                status = result.data[0].get('email_status')
                if status == 'invalid':
                    reason = result.data[0].get('bounce_reason', 'Previously bounced')
                    return False, reason

            return True, None

        except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Fail closed when bounce-safety checks cannot be completed.
            logger.error(
                "CHECK_CONTACT_VALID_ERROR",
                extra={"error": str(e), "contact_id": contact_id}
            )
            return False, "Email safety check unavailable"

    async def _is_contact_suppressed(
        self,
        to_email: str,
    ) -> Tuple[bool, Optional[str]]:
        """
        Block sends to globally suppressed emails (unsubscribe/bounce abuse control).
        """
        db = self._get_db_manager()
        service_client = await self._get_service_client()
        if not db.is_available() or service_client is None:
            logger.warning("SUPPRESSION_CHECK_UNAVAILABLE")
            return True, "Suppression check unavailable"

        email_hash = hashlib.sha256((to_email or "").strip().lower().encode("utf-8")).hexdigest()
        try:
            suppression = await service_client.table("suppression_list").select("reason").eq("email_hash", email_hash).limit(1).execute()
            if suppression.data:
                reason = suppression.data[0].get("reason") or "suppressed"
                return True, reason
        except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError,
                ValueError, TypeError, KeyError, OSError) as e:
            # Fail-closed: if we can't verify suppression status, block the send.
            # Sending to a suppressed recipient is a compliance violation (GDPR/CAN-SPAM).
            # A transient DB error should delay outreach, not bypass suppression.
            logger.error("SUPPRESSION_CHECK_ERROR", extra={"error": str(e), "to_email": mask_email(to_email)})
            return True, "Suppression check error"
        return False, None

    async def _get_referral_code(self, user_id: str) -> Optional[str]:
        """Look up the sender's referral code for CTA injection. Never raises."""
        try:
            from utils.db_auth import db_auth_manager
            if not db_auth_manager.is_available():
                return None
            result = await (
                db_auth_manager.supabase.table("referral_codes")
                .select("code")
                .eq("user_id", user_id)
                .limit(1)
                .execute()
            )
            return result.data[0]["code"] if result.data else None
        except Exception:  # noqa: BLE001 — referral code is best-effort; missing referral must not block the email send
            return None

    def _append_unsubscribe_footer(
        self, to_email: str, body_html: str, referral_code: Optional[str] = None
    ) -> tuple[str, str]:
        """
        Add legal unsubscribe footer and RFC-compliant List-Unsubscribe header value.
        Optionally appends a branded Trajectry CTA with the sender's referral link.
        """
        token = generate_unsubscribe_token(to_email)
        unsubscribe_url = f"{settings.backend_url.rstrip('/')}/apiv1/api/unsubscribe?token={token}"

        referral_cta = ""
        if referral_code:
            click_url = (
                f"{settings.backend_url.rstrip('/')}/apiv1/api/referral/click"
                f"?code={referral_code}"
            )
            referral_cta = (
                f'<p style="font-size:12px;color:#6b7280;margin-bottom:4px;">'
                f'Sent via <a href="{click_url}" style="color:#2589C9;">Trajectry</a>'
                f' — AI-powered job search.</p>'
            )

        footer = (
            '<hr style="margin-top:24px;margin-bottom:12px;border:0;border-top:1px solid #e5e7eb;" />'
            f'{referral_cta}'
            f'<p style="font-size:12px;color:#6b7280;">If you prefer not to receive future outreach, '
            f'<a href="{unsubscribe_url}">unsubscribe here</a>.</p>'
        )
        return f"{body_html}{footer}", f"<{unsubscribe_url}>"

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

        # Sanitize user-drafted HTML before anything touches it. The
        # /apiv1/email/send endpoint accepts body_html directly from
        # the client (the user can edit a draft in the UI), so a
        # determined user could try to inject scripts, tracking
        # pixels, or style blocks. utils.html_sanitize runs nh3 with
        # a tight allowlist tuned for plain-prose outreach. Digest
        # emails do not pass through this method — they have their
        # own server-rendered template that's already escaped.
        from utils.html_sanitize import sanitize_outreach_html
        body_html = sanitize_outreach_html(body_html)

        # Phase 2B.2: Check if contact's email is valid before sending
        if contact_id:
            valid, reason = await self._is_contact_email_valid(contact_id)
            if not valid:
                logger.warning(
                    "SEND_BLOCKED_INVALID_EMAIL",
                    extra={
                        "contact_id": contact_id,
                        "reason": reason,
                        "to_email": mask_email(to_email),
                    }
                )
                return EmailResult(
                    success=False,
                    error=f"Cannot send: email previously bounced ({reason})"
                )

        suppressed, suppression_reason = await self._is_contact_suppressed(to_email)
        if suppressed:
            return EmailResult(
                success=False,
                error=f"Cannot send: recipient suppressed ({suppression_reason})",
            )

        # Audit D3: distributed lock around dedup + send + insert. Two
        # concurrent send-email requests for the same (user, recipient)
        # would otherwise both pass the 24h check, both call Resend (real
        # email delivered twice), and only the second INSERT would fail
        # against the C4 UNIQUE on sent_emails. The lock collapses the
        # race window to a single in-flight send per (user, recipient);
        # when Redis is unavailable the C4 UNIQUE still blocks the second
        # row but the duplicate Resend send is unrecoverable.
        from utils.distributed_lock import acquire_lock

        lock_key = f"email:send:{user_id}:{to_email.lower()}"
        async with acquire_lock(lock_key, ttl_seconds=15) as got_lock:
            if not got_lock:
                logger.warning(
                    "SEND_BLOCKED_LOCK_HELD",
                    extra={"user_id": user_id, "to_email": mask_email(to_email)},
                )
                return EmailResult(
                    success=False,
                    error="Cannot send: another email to this recipient is already in flight",
                )

            # Deduplication: block same (user_id, to_email) within 24 hours
            try:
                service_client = await self._get_service_client()
                if service_client is not None:
                    from datetime import timedelta, timezone
                    cutoff = (datetime.now(timezone.utc) - timedelta(hours=24)).isoformat()
                    dup_check = await (
                        service_client.table("sent_emails")
                        .select("id")
                        .eq("user_id", user_id)
                        .eq("to_email", to_email)
                        .gte("created_at", cutoff)
                        .limit(1)
                        .execute()
                    )
                    if dup_check.data:
                        logger.warning("SEND_BLOCKED_DUPLICATE", extra={"user_id": user_id, "to_email": mask_email(to_email)})
                        return EmailResult(
                            success=False,
                            error="Cannot send: duplicate email to same recipient within 24 hours",
                        )
            except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
                logger.warning("DEDUP_CHECK_ERROR", extra={"error": str(e)})

            return await self._do_send_and_record(
                user_id=user_id,
                user_name=user_name,
                user_email=user_email,
                to_email=to_email,
                subject=subject,
                body_html=body_html,
                contact_id=contact_id,
                company_id=company_id,
                resend=resend,
            )

    async def _do_send_and_record(
        self,
        *,
        user_id: str,
        user_name: str,
        user_email: str,
        to_email: str,
        subject: str,
        body_html: str,
        contact_id: Optional[str],
        company_id: Optional[str],
        resend,
    ) -> "EmailResult":
        """Inner send path. Extracted so the lock context manager in
        send_email reads as one straight-through flow. All side effects
        (Resend call + DB insert + activity log + status update) run
        inside the same lock window held by the caller.
        """

        # Generate email ID first
        email_id = str(uuid.uuid4())

        # From address (platform sends on behalf of user)
        from_email = f"{user_name} <noreply@{self.from_domain}>"
        referral_code = await self._get_referral_code(user_id)
        body_with_footer, list_unsubscribe_header = self._append_unsubscribe_footer(
            to_email, body_html, referral_code=referral_code
        )

        # Audit #25: stable idempotency key for the Resend send. Resend
        # dedupes server-side within a 24h window, so even if the app-
        # level distributed lock is bypassed (Redis down) and two racing
        # requests both pass the 24h DB check, Resend will only deliver
        # one email and return the same response to both callers. The
        # subsequent DB INSERT race is blocked by the UNIQUE constraint
        # (sent_emails_user_recipient_sent_at_unique) added in 035.
        body_hash = hashlib.sha256(body_with_footer.encode()).hexdigest()
        idempotency_key = _compute_email_idempotency_key(user_id, to_email, body_hash)

        try:
            # Send via Resend (with per-attempt timeout + bounded retries
            # — see _send_via_resend_with_retry above)
            response = await _send_via_resend_with_retry(
                resend,
                {
                    "from": from_email,
                    "to": to_email,
                    "subject": subject,
                    "html": body_with_footer,
                    "reply_to": user_email,
                    "headers": {
                        CUSTOM_HEADER_EMAIL_ID: email_id,
                        "List-Unsubscribe": list_unsubscribe_header,
                    },
                },
                idempotency_key=idempotency_key,
            )

            external_id = (
                response.get("id") if isinstance(response, dict)
                else getattr(response, 'id', None)
            )

            # Create typed record (reuse body_hash computed for the
            # idempotency key above so we hash the body once, not twice).
            record = SentEmailRecord(
                id=email_id,
                user_id=user_id,
                contact_id=contact_id,
                company_id=company_id,
                to_email=to_email,
                subject=subject,
                body_hash=body_hash,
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
                    "to_email": mask_email(to_email),
                    "external_id": external_id,
                }
            )
            return EmailResult(
                success=True,
                email_id=email_id,
                external_id=external_id
            )

        except (httpx.HTTPError, asyncio.TimeoutError, TimeoutError, ConnectionError, OSError, RuntimeError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; Resend call failures should be explicit.
            # Includes transient errors that survived all retries, plus
            # non-retryable errors (validation, auth) that fail-fast.
            logger.error(
                "EMAIL_SEND_ERROR",
                extra={"error": str(e), "to_email": mask_email(to_email)}
            )
            return EmailResult(success=False, error=str(e))

    async def _store_sent_email(self, record: SentEmailRecord) -> None:
        """Store sent email record in database."""
        db = self._get_db_manager()
        service_client = await self._get_service_client()

        if not db.is_available() or service_client is None:
            logger.warning("DB_UNAVAILABLE: skipping sent_email storage")
            return

        try:
            now = datetime.now(timezone.utc).isoformat()

            await service_client.table('sent_emails').insert({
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

        except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; storage is best-effort.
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
        service_client = await self._get_service_client()

        if not db.is_available() or service_client is None:
            logger.warning("DB_UNAVAILABLE: skipping activity log")
            return

        try:
            await service_client.table('activities').insert({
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
                extra={"activity_type": ActivityType.EMAIL_SENT.value, "to_email": mask_email(to_email)}
            )

        except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError,
                ValueError, TypeError, KeyError, OSError) as e:
            # TD1-2: Avoid blind exception handling; activity log is best-effort.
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
        service_client = await self._get_service_client()

        if not db.is_available() or service_client is None:
            return

        try:
            # Check if any prior email_sent activity exists for this company
            prior_emails = await service_client.table('activities')\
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
            result = await service_client.table('saved_companies')\
                .select('status')\
                .eq('id', company_id)\
                .eq('user_id', user_id)\
                .execute()

            if result.data and result.data[0].get('status') == 'interested':
                now = datetime.now(timezone.utc).isoformat()

                await service_client.table('saved_companies')\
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

        except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; auto-update is best-effort.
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
        service_client = await self._get_service_client()

        if not db.is_available() or service_client is None:
            return []

        try:
            query = service_client.table('sent_emails')\
                .select('*')\
                .eq('user_id', user_id)\
                .order('sent_at', desc=True)\
                .limit(limit)

            if company_id:
                query = query.eq('company_id', company_id)
            if contact_id:
                query = query.eq('contact_id', contact_id)

            result = await query.execute()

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
                        # Audit G3: forward Phase-2B engagement fields so
                        # the response shape carries delivery / open /
                        # click / bounce data without a second query.
                        delivered_at=row.get('delivered_at'),
                        first_opened_at=row.get('first_opened_at'),
                        open_count=row.get('open_count') or 0,
                        first_clicked_at=row.get('first_clicked_at'),
                        click_count=row.get('click_count') or 0,
                        bounced_at=row.get('bounced_at'),
                    ))
                except (ValueError, TypeError, KeyError) as e:
                    # TD1-2: Avoid blind exception handling; record parsing errors should be explicit.
                    logger.warning(
                        "PARSE_EMAIL_RECORD_ERROR",
                        extra={"error": str(e), "row_id": row.get('id')}
                    )

            return records

        except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; email listing can fail for expected transport/DB issues.
            logger.error(
                "GET_SENT_EMAILS_ERROR",
                extra={"error": str(e), "user_id": user_id}
            )
            return []


# Singleton instance for shared use
email_service = EmailService()
