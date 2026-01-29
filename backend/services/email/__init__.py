# backend/services/email/__init__.py
"""
Email sending service module for Phase 2A.

This module handles:
- Sending emails via Resend API
- Storing sent email records
- Auto-updating company status to 'contacted'
- Logging email_sent activities

Design decisions (from GPT5.2 review):
- status is DELIVERY-ONLY: sent | failed | delivered | bounced
- "opened" is derived from counters, not stored as status
- body_hash stored instead of full body (privacy)
"""

from .email_service import EmailService, email_service
from .models import EmailResult, SentEmailRecord, SendEmailParams
from .constants import EmailStatus, ActivityType
from .exceptions import (
    EmailServiceError,
    EmailNotConfiguredError,
    EmailSendError,
    EmailStorageError,
)

__all__ = [
    # Service
    'EmailService',
    'email_service',
    # Models
    'EmailResult',
    'SentEmailRecord',
    'SendEmailParams',
    # Enums
    'EmailStatus',
    'ActivityType',
    # Exceptions
    'EmailServiceError',
    'EmailNotConfiguredError',
    'EmailSendError',
    'EmailStorageError',
]
