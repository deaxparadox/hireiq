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


class ActivityType(str, Enum):
    """Activity types related to email."""
    EMAIL_SENT = "email_sent"
    EMAIL_OPENED = "email_opened"
    EMAIL_CLICKED = "email_clicked"
    EMAIL_BOUNCED = "email_bounced"


# Default configuration
DEFAULT_FROM_DOMAIN = "resend.dev"  # Resend test domain (no verification needed)

# Email constraints
MAX_SUBJECT_LENGTH = 60
MAX_BODY_LENGTH = 50000  # ~50KB

# Resend headers
CUSTOM_HEADER_EMAIL_ID = "X-InterestInk-ID"
