# backend/services/email/constants.py
"""
Constants and enums for email service.

Following CODING_STANDARDS.md:
- Enums for fixed values
- Named constants (no magic strings)
"""

from enum import Enum


class EmailStatus(str, Enum):
    """
    Delivery status for sent emails.

    IMPORTANT: This is DELIVERY-ONLY status (from GPT5.2 review).
    "opened" and "clicked" are NOT statuses - they are derived from counters.
    """
    SENT = "sent"           # Email dispatched to Resend
    DELIVERED = "delivered" # Resend confirmed delivery
    BOUNCED = "bounced"     # Email bounced (invalid address, etc.)
    FAILED = "failed"       # Failed to send (API error, etc.)


class WebhookEventType(str, Enum):
    """
    Webhook event types from Resend.

    Resend sends events as "email.delivered", "email.opened", etc.
    We strip the "email." prefix and store just the event type.
    """
    DELIVERED = "delivered"
    OPENED = "opened"
    CLICKED = "clicked"
    BOUNCED = "bounced"
    COMPLAINED = "complained"

    @classmethod
    def from_resend_type(cls, resend_type: str) -> "WebhookEventType":
        """
        Convert Resend event type to our enum.

        Args:
            resend_type: Resend event type (e.g., "email.delivered")

        Returns:
            WebhookEventType enum value

        Raises:
            ValueError: If event type is unknown
        """
        # Strip "email." prefix if present
        event_name = resend_type.replace("email.", "")
        try:
            return cls(event_name)
        except ValueError:
            raise ValueError(f"Unknown webhook event type: {resend_type}")


class ActivityType(str, Enum):
    """Activity types related to email."""
    EMAIL_SENT = "email_sent"
    EMAIL_OPENED = "email_opened"
    EMAIL_CLICKED = "email_clicked"
    EMAIL_BOUNCED = "email_bounced"
    EMAIL_COMPLAINED = "email_complained"


# Default configuration.
#
# Audit fix: previously defaulted to "resend.dev" (Resend's sandbox domain),
# which is unverified — production emails sent from it fail SPF/DKIM and
# land in spam or are rejected outright. Default is now the production
# brand domain so a missing EMAIL_FROM_DOMAIN env var still produces a
# deliverable From: header. The env var should still be set explicitly
# in every deployment; email_service logs a WARN on startup if it falls
# back to this default so misconfig is visible.
DEFAULT_FROM_DOMAIN = "trajectry.com"

# Email constraints
MAX_SUBJECT_LENGTH = 60
MAX_BODY_LENGTH = 50000  # ~50KB

# Resend headers
CUSTOM_HEADER_EMAIL_ID = "X-InterestInk-ID"

# Webhook configuration
WEBHOOK_SIGNATURE_HEADER = "svix-signature"
WEBHOOK_TIMESTAMP_HEADER = "svix-timestamp"
WEBHOOK_ID_HEADER = "svix-id"


class WebhookDecision(str, Enum):
    """
    Categorized webhook processing decisions for operational visibility.

    Every webhook processing result includes a decision field that explains
    exactly what happened. This enables:
    - Clear logging and debugging
    - Metrics collection by decision type
    - Audit trails for all webhook events
    """
    PROCESSED = "processed"
    IGNORED_DUPLICATE = "ignored:duplicate"
    IGNORED_NOT_FOUND = "ignored:not_found"
    IGNORED_UNKNOWN_TYPE = "ignored:unknown_type"
    IGNORED_MISSING_ID = "ignored:missing_id"
    REJECTED_INVARIANT = "rejected:invariant_violation"
    ERROR = "error"


# Valid status transitions (status can never regress)
# This enforces the delivery lifecycle: sent → delivered → bounced (terminal)
VALID_STATUS_TRANSITIONS: dict[str, list[str]] = {
    'sent': ['delivered', 'bounced', 'failed'],
    'delivered': ['bounced'],  # delivered can only go to bounced (complaint)
    'bounced': [],  # Terminal state - no transitions allowed
    'failed': [],   # Terminal state - no transitions allowed
}
