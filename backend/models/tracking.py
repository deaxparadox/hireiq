# backend/models/tracking.py
"""
Pydantic models for application tracking: activities and reminders.

These models provide type safety and validation for the tracking system
that logs all user actions and manages follow-up reminders.

Following CODING_STANDARDS.md:
- Use Enums for fixed values
- Use Pydantic models for typed data
- Separate request/response models
"""

from pydantic import BaseModel, Field, validator
from typing import Dict, List, Optional, Any
from datetime import datetime
from enum import Enum


# ============================================
# ENUMS FOR TYPE SAFETY
# ============================================

class ActivityType(str, Enum):
    """Types of trackable activities in the system."""
    # Company actions
    COMPANY_SAVED = "company_saved"
    COMPANY_STATUS_CHANGED = "company_status_changed"
    COMPANY_REMOVED = "company_removed"

    # Contact actions
    CONTACT_ADDED = "contact_added"
    CONTACT_REMOVED = "contact_removed"

    # Email actions (Phase 2)
    EMAIL_DRAFTED = "email_drafted"
    EMAIL_SENT = "email_sent"
    EMAIL_OPENED = "email_opened"
    EMAIL_CLICKED = "email_clicked"
    EMAIL_REPLIED = "email_replied"
    EMAIL_BOUNCED = "email_bounced"

    # Application actions
    APPLIED = "applied"
    INTERVIEW_SCHEDULED = "interview_scheduled"
    OFFER_RECEIVED = "offer_received"
    REJECTED = "rejected"
    WITHDRAWN = "withdrawn"
    ACCEPTED = "accepted"

    # Reminder actions
    REMINDER_SET = "reminder_set"
    REMINDER_COMPLETED = "reminder_completed"
    REMINDER_SNOOZED = "reminder_snoozed"

    # Notes
    NOTE_ADDED = "note_added"


class ReminderType(str, Enum):
    """Types of reminders."""
    FOLLOW_UP = "follow_up"
    FOLLOW_UP_EMAIL = "follow_up_email"
    INTERVIEW = "interview"
    APPLICATION_DEADLINE = "application_deadline"
    THANK_YOU = "thank_you"
    CHECK_STATUS = "check_status"
    CUSTOM = "custom"


class ReminderStatus(str, Enum):
    """Status of a reminder."""
    PENDING = "pending"
    COMPLETED = "completed"
    SNOOZED = "snoozed"
    CANCELLED = "cancelled"


class CompanyStatus(str, Enum):
    """Application status for saved companies."""
    INTERESTED = "interested"
    CONTACTED = "contacted"  # TD1-9: Align with frontend type + companies_routes.py allowed_statuses
    APPLIED = "applied"
    INTERVIEWING = "interviewing"
    OFFER = "offer"
    REJECTED = "rejected"
    WITHDRAWN = "withdrawn"
    ACCEPTED = "accepted"


# ============================================
# REQUEST MODELS (Frontend → Backend)
# ============================================

class CreateActivityRequest(BaseModel):
    """Request model for logging an activity."""
    activity_type: ActivityType = Field(..., description="Type of activity being logged")
    company_id: Optional[str] = Field(None, description="Related saved company ID")
    contact_id: Optional[str] = Field(None, description="Related contact ID")
    job_id: Optional[str] = Field(None, description="Related job ID")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Additional activity-specific data")

    @validator('metadata')
    def validate_metadata(cls, v):
        """Ensure metadata is serializable."""
        if v is None:
            return {}
        return v

    class Config:
        extra = "forbid"
        schema_extra = {
            "example": {
                "activity_type": "company_status_changed",
                "company_id": "uuid-123",
                "metadata": {
                    "old_status": "interested",
                    "new_status": "applied",
                    "job_title": "Senior Engineer"
                }
            }
        }


class CreateReminderRequest(BaseModel):
    """Request model for creating a reminder."""
    reminder_type: ReminderType = Field(..., description="Type of reminder")
    title: str = Field(..., min_length=1, max_length=255, description="Reminder title")
    note: Optional[str] = Field(None, max_length=1000, description="Additional notes")
    due_at: datetime = Field(..., description="When the reminder is due")
    company_id: Optional[str] = Field(None, description="Related saved company ID")
    contact_id: Optional[str] = Field(None, description="Related contact ID")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Additional reminder-specific data")

    @validator('title')
    def validate_title(cls, v):
        """Clean and validate title."""
        if v:
            return v.strip()
        return v

    class Config:
        extra = "forbid"
        schema_extra = {
            "example": {
                "reminder_type": "follow_up",
                "title": "Follow up with recruiter",
                "note": "They said to check back in a week",
                "due_at": "2024-01-30T10:00:00Z",
                "company_id": "uuid-123"
            }
        }


class UpdateReminderRequest(BaseModel):
    """Request model for updating a reminder."""
    title: Optional[str] = Field(None, max_length=255, description="Updated title")
    note: Optional[str] = Field(None, max_length=1000, description="Updated notes")
    due_at: Optional[datetime] = Field(None, description="Updated due date")
    status: Optional[ReminderStatus] = Field(None, description="Updated status")

    class Config:
        extra = "forbid"


class SnoozeReminderRequest(BaseModel):
    """Request model for snoozing a reminder."""
    snooze_until: datetime = Field(..., description="New due date after snooze")

    class Config:
        extra = "forbid"


# ============================================
# RESPONSE MODELS (Backend → Frontend)
# ============================================

class ActivityResponse(BaseModel):
    """Response model for a single activity."""
    id: str = Field(..., description="Unique activity ID")
    user_id: str = Field(..., description="User who performed the activity")
    activity_type: ActivityType = Field(..., description="Type of activity")
    company_id: Optional[str] = Field(None, description="Related company ID")
    contact_id: Optional[str] = Field(None, description="Related contact ID")
    job_id: Optional[str] = Field(None, description="Related job ID")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Activity metadata")
    created_at: datetime = Field(..., description="When the activity occurred")

    # Denormalized fields for display (joined from related tables)
    company_name: Optional[str] = Field(None, description="Company name for display")
    contact_name: Optional[str] = Field(None, description="Contact name for display")

    class Config:
        extra = "allow"
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }


class ReminderResponse(BaseModel):
    """Response model for a single reminder."""
    id: str = Field(..., description="Unique reminder ID")
    user_id: str = Field(..., description="User who created the reminder")
    reminder_type: ReminderType = Field(..., description="Type of reminder")
    title: str = Field(..., description="Reminder title")
    note: Optional[str] = Field(None, description="Additional notes")
    due_at: datetime = Field(..., description="When the reminder is due")
    status: ReminderStatus = Field(..., description="Current status")
    company_id: Optional[str] = Field(None, description="Related company ID")
    contact_id: Optional[str] = Field(None, description="Related contact ID")
    completed_at: Optional[datetime] = Field(None, description="When completed")
    snoozed_until: Optional[datetime] = Field(None, description="Snooze target time")
    created_at: datetime = Field(..., description="When created")

    # Denormalized fields for display
    company_name: Optional[str] = Field(None, description="Company name for display")
    contact_name: Optional[str] = Field(None, description="Contact name for display")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Reminder-specific metadata")

    # Computed fields
    is_overdue: bool = Field(default=False, description="Whether reminder is past due")

    class Config:
        extra = "allow"
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }


# ============================================
# LIST RESPONSE MODELS
# ============================================

class ActivityListResponse(BaseModel):
    """Response model for listing activities."""
    activities: List[ActivityResponse] = Field(default_factory=list, description="List of activities")
    total_count: int = Field(..., description="Total number of activities")
    page: int = Field(default=1, description="Current page")
    per_page: int = Field(default=50, description="Items per page")
    has_more: bool = Field(default=False, description="Whether more pages exist")

    class Config:
        extra = "allow"


class ReminderListResponse(BaseModel):
    """Response model for listing reminders."""
    reminders: List[ReminderResponse] = Field(default_factory=list, description="List of reminders")
    total_count: int = Field(..., description="Total number of reminders")
    pending_count: int = Field(default=0, description="Number of pending reminders")
    overdue_count: int = Field(default=0, description="Number of overdue reminders")

    class Config:
        extra = "allow"


# ============================================
# TRACKING SUMMARY MODELS
# ============================================

class TrackingSummary(BaseModel):
    """Summary of user's tracking activity."""
    total_companies_saved: int = Field(default=0, description="Total saved companies")
    companies_by_status: Dict[str, int] = Field(default_factory=dict, description="Companies per status")
    total_activities: int = Field(default=0, description="Total activities logged")
    recent_activities: List[ActivityResponse] = Field(default_factory=list, description="Most recent activities")
    pending_reminders: int = Field(default=0, description="Pending reminders count")
    overdue_reminders: int = Field(default=0, description="Overdue reminders count")
    upcoming_reminders: List[ReminderResponse] = Field(default_factory=list, description="Next 5 reminders")

    # Activity breakdown
    activities_this_week: int = Field(default=0, description="Activities in last 7 days")
    emails_sent: int = Field(default=0, description="Total emails sent")
    applications_submitted: int = Field(default=0, description="Total applications")
    companies_contacted: int = Field(default=0, description="Companies with 'contacted' status")
    emails_opened: int = Field(default=0, description="Total emails opened by recipients")
    email_open_rate: Optional[float] = Field(None, description="Email open rate (0.0–1.0), None when no emails sent")

    class Config:
        extra = "allow"


# ============================================
# DATABASE MODELS (Internal use)
# ============================================

class ActivityDB(BaseModel):
    """Database model for activities (matches DB schema)."""
    id: str
    user_id: str
    activity_type: ActivityType
    company_id: Optional[str] = None
    contact_id: Optional[str] = None
    job_id: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)
    created_at: datetime

    class Config:
        extra = "allow"
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }


class ReminderDB(BaseModel):
    """Database model for reminders (matches DB schema)."""
    id: str
    user_id: str
    reminder_type: ReminderType
    title: str
    note: Optional[str] = None
    due_at: datetime
    status: ReminderStatus = ReminderStatus.PENDING
    company_id: Optional[str] = None
    contact_id: Optional[str] = None
    completed_at: Optional[datetime] = None
    snoozed_until: Optional[datetime] = None
    created_at: datetime

    class Config:
        extra = "allow"
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }
