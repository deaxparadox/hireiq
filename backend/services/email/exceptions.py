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
