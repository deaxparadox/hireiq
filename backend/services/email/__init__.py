# backend/services/email/__init__.py
"""
Email service module for Phase 2A + 2B.

Phase 2A:
- Sending emails via Resend API
- Storing sent email records
- Auto-updating company status to 'contacted'
- Logging email_sent activities

Phase 2B:
- Processing Resend webhooks
- Tracking delivery status (delivered/bounced)
- Tracking engagement (opens/clicks via counters)
- Logging engagement activities

Design decisions (from GPT5.2 review):
- status is DELIVERY-ONLY: sent | failed | delivered | bounced
- "opened" is derived from counters, not stored as status
- body_hash stored instead of full body (privacy)
"""

from .email_service import EmailService, email_service
from .webhook_service import WebhookService, webhook_service
from .models import (
    EmailResult,
    SentEmailRecord,
    SendEmailParams,
    # Phase 2B models
    EmailEventRecord,
    ResendWebhookPayload,
    WebhookProcessResult,
    EmailEngagementUpdate,
)
from .constants import EmailStatus, ActivityType, WebhookEventType
from .exceptions import (
    EmailServiceError,
    EmailNotConfiguredError,
    EmailSendError,
    EmailStorageError,
    # Phase 2B exceptions
    WebhookError,
    WebhookSignatureError,
    WebhookPayloadError,
    WebhookEventTypeError,
    EmailNotFoundError,
)

__all__ = [
    # Services
    'EmailService',
    'email_service',
    'WebhookService',
    'webhook_service',
    # Models
    'EmailResult',
    'SentEmailRecord',
    'SendEmailParams',
    'EmailEventRecord',
    'ResendWebhookPayload',
    'WebhookProcessResult',
    'EmailEngagementUpdate',
    # Enums
    'EmailStatus',
    'ActivityType',
    'WebhookEventType',
    # Exceptions
    'EmailServiceError',
    'EmailNotConfiguredError',
    'EmailSendError',
    'EmailStorageError',
    'WebhookError',
    'WebhookSignatureError',
    'WebhookPayloadError',
    'WebhookEventTypeError',
    'EmailNotFoundError',
]
