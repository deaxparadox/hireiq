# backend/services/email/exceptions.py
"""
Domain exceptions for email service.

Following CODING_STANDARDS.md:
- Define domain-specific exceptions
- Clear error messages
"""


class EmailServiceError(Exception):
    """Base exception for email service domain."""
    pass


class EmailNotConfiguredError(EmailServiceError):
    """Email service is not configured (missing API key)."""

    def __init__(self, message: str = "Email service not configured. Set RESEND_API_KEY."):
        super().__init__(message)


class EmailSendError(EmailServiceError):
    """Failed to send email via provider."""

    def __init__(self, message: str, provider_error: str = None):
        self.provider_error = provider_error
        super().__init__(message)


class EmailValidationError(EmailServiceError):
    """Email data validation failed."""
    pass


class EmailStorageError(EmailServiceError):
    """Failed to store email record in database."""
    pass


# ============================================
# Phase 2B: Webhook Exceptions
# ============================================

class WebhookError(EmailServiceError):
    """Base exception for webhook processing errors."""
    pass


class WebhookSignatureError(WebhookError):
    """Webhook signature verification failed."""

    def __init__(self, message: str = "Invalid webhook signature"):
        super().__init__(message)


class WebhookPayloadError(WebhookError):
    """Webhook payload is invalid or malformed."""

    def __init__(self, message: str = "Invalid webhook payload"):
        super().__init__(message)


class WebhookEventTypeError(WebhookError):
    """Unknown or unsupported webhook event type."""

    def __init__(self, event_type: str):
        self.event_type = event_type
        super().__init__(f"Unknown webhook event type: {event_type}")


class EmailNotFoundError(WebhookError):
    """Email referenced in webhook was not found in database."""

    def __init__(self, external_id: str):
        self.external_id = external_id
        super().__init__(f"Email not found for external_id: {external_id}")
