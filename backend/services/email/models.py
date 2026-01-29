# backend/services/email/models.py
"""
Pydantic models for email service.

Following CODING_STANDARDS.md:
- Typed models instead of raw dicts
- Clear field documentation
"""

from datetime import datetime
from typing import Optional
from pydantic import BaseModel, EmailStr, Field

from .constants import EmailStatus


class SentEmailRecord(BaseModel):
    """
    Database record for a sent email.

    Used for both inserting and reading from sent_emails table.
    """
    id: str
    user_id: str
    contact_id: Optional[str] = None
    company_id: Optional[str] = None
    to_email: str
    subject: str
    body_hash: Optional[str] = None
    external_id: Optional[str] = None
    status: EmailStatus = EmailStatus.SENT
    sent_at: Optional[str] = None
    created_at: Optional[str] = None

    class Config:
        use_enum_values = True


class EmailActivityMetadata(BaseModel):
    """Metadata stored with email_sent activity."""
    subject: str
    to_email: str


class SendEmailParams(BaseModel):
    """
    Parameters for sending an email.

    Validates input before processing.
    """
    user_id: str
    user_name: str
    user_email: EmailStr
    to_email: EmailStr
    subject: str = Field(..., max_length=60)
    body_html: str
    contact_id: Optional[str] = None
    company_id: Optional[str] = None


class EmailResult(BaseModel):
    """
    Result of an email send operation.

    Replaces the dataclass version for consistency.
    """
    success: bool
    email_id: Optional[str] = None
    external_id: Optional[str] = None
    error: Optional[str] = None
