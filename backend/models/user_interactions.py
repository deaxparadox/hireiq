# backend/models/user_interactions.py
"""
Pydantic models for user interactions: feedback, bookmarks, and reports
These models provide type safety and validation for user interaction data
"""

from pydantic import BaseModel, Field, validator
from typing import Dict, List, Optional, Any, Literal
from datetime import datetime
from enum import Enum

# ============================================
# ENUMS FOR TYPE SAFETY
# ============================================

class FeedbackType(str, Enum):
    """Types of user feedback"""
    THUMBS_UP = "thumbs_up"
    THUMBS_DOWN = "thumbs_down"

class MessageType(str, Enum):
    """Types of messages that can be bookmarked"""
    USER = "user"
    BOT = "bot"

class ReportType(str, Enum):
    """Types of content reports"""
    INAPPROPRIATE_CONTENT = "inappropriate_content"
    INCORRECT_INFORMATION = "incorrect_information"
    HARMFUL_ADVICE = "harmful_advice"
    BIAS_DISCRIMINATION = "bias_discrimination"
    SPAM = "spam"
    TECHNICAL_ERROR = "technical_error"
    OTHER = "other"

class ReportSeverity(str, Enum):
    """Severity levels for reports"""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"

class ReportStatus(str, Enum):
    """Status of report processing"""
    PENDING = "pending"
    UNDER_REVIEW = "under_review"
    RESOLVED = "resolved"
    DISMISSED = "dismissed"

class ContentType(str, Enum):
    """Type of content being reported"""
    USER_MESSAGE = "user_message"
    BOT_RESPONSE = "bot_response"

# ============================================
# REQUEST MODELS (Frontend → Backend)
# ============================================

class FeedbackRequest(BaseModel):
    """Request model for submitting user feedback"""
    message_id: int = Field(..., description="ID of the message being rated", ge=1)
    feedback_type: FeedbackType = Field(..., description="Type of feedback (thumbs_up/thumbs_down)")
    feedback_value: bool = Field(..., description="True for positive, False for negative")
    thread_id: str = Field(..., min_length=1, description="Conversation thread ID")
    message_content: Optional[str] = Field(None, max_length=10000, description="Content of the message (for analytics)")
    user_intent: Optional[str] = Field(None, max_length=100, description="User's intent when giving feedback")
    
    class Config:
        extra = "forbid"
        schema_extra = {
            "example": {
                "message_id": 123,
                "feedback_type": "thumbs_up",
                "feedback_value": True,
                "thread_id": "conv-456",
                "message_content": "Here are some fintech companies...",
                "user_intent": "search_companies"
            }
        }

class BookmarkRequest(BaseModel):
    """Request model for creating bookmarks"""
    message_id: int = Field(..., description="ID of the message to bookmark", ge=1)
    thread_id: str = Field(..., min_length=1, description="Conversation thread ID")
    message_content: str = Field(..., min_length=1, max_length=50000, description="Content to bookmark")
    message_type: MessageType = Field(..., description="Type of message (user/bot)")
    bookmark_title: Optional[str] = Field(None, max_length=255, description="Custom title for bookmark")
    user_notes: Optional[str] = Field(None, max_length=1000, description="User's personal notes")
    tags: List[str] = Field(default_factory=list, description="User-defined tags")
    category: Optional[str] = Field(None, max_length=100, description="Bookmark category")
    
    @validator('tags')
    def validate_tags(cls, v):
        """Clean and validate tags"""
        if not v:
            return []
        # Remove empty tags, strip whitespace, convert to lowercase, remove duplicates
        clean_tags = []
        for tag in v:
            if isinstance(tag, str) and tag.strip():
                clean_tag = tag.strip().lower()
                if clean_tag not in clean_tags and len(clean_tag) <= 50:
                    clean_tags.append(clean_tag)
        return clean_tags[:10]  # Limit to 10 tags
    
    @validator('bookmark_title')
    def validate_title(cls, v):
        """Clean bookmark title"""
        if v:
            return v.strip()
        return v
    
    class Config:
        extra = "forbid"
        schema_extra = {
            "example": {
                "message_id": 123,
                "thread_id": "conv-456",
                "message_content": "Here are some fintech companies in San Francisco...",
                "message_type": "bot",
                "bookmark_title": "SF Fintech Companies",
                "user_notes": "These look promising for my job search",
                "tags": ["fintech", "san-francisco", "job-search"],
                "category": "companies"
            }
        }

class ReportRequest(BaseModel):
    """Request model for submitting content reports"""
    message_id: int = Field(..., description="ID of the message being reported", ge=1)
    thread_id: str = Field(..., min_length=1, description="Conversation thread ID")
    report_type: ReportType = Field(..., description="Type of issue being reported")
    report_reason: str = Field(..., min_length=10, max_length=1000, description="Detailed explanation of the issue")
    reported_content: str = Field(..., min_length=1, max_length=50000, description="Content being reported")
    content_type: ContentType = Field(default=ContentType.BOT_RESPONSE, description="Type of content being reported")
    severity: ReportSeverity = Field(default=ReportSeverity.MEDIUM, description="Perceived severity of the issue")
    
    @validator('report_reason')
    def validate_reason(cls, v):
        """Ensure report reason is meaningful"""
        if not v.strip():
            raise ValueError("Report reason cannot be empty")
        return v.strip()
    
    class Config:
        extra = "forbid"
        schema_extra = {
            "example": {
                "message_id": 123,
                "thread_id": "conv-456",
                "report_type": "incorrect_information",
                "report_reason": "The salary information provided seems inaccurate for this role and location",
                "reported_content": "Software engineers in this area typically earn $50k-60k",
                "content_type": "bot_response",
                "severity": "medium"
            }
        }

# ============================================
# UPDATE MODELS
# ============================================

class BookmarkUpdateRequest(BaseModel):
    """Request model for updating existing bookmarks"""
    bookmark_title: Optional[str] = Field(None, max_length=255, description="Updated title")
    user_notes: Optional[str] = Field(None, max_length=1000, description="Updated notes")
    tags: Optional[List[str]] = Field(None, description="Updated tags")
    category: Optional[str] = Field(None, max_length=100, description="Updated category")
    
    @validator('tags')
    def validate_tags(cls, v):
        """Clean and validate tags if provided"""
        if v is None:
            return v
        return BookmarkRequest.validate_tags(v)
    
    class Config:
        extra = "forbid"

# ============================================
# RESPONSE MODELS (Backend → Frontend)
# ============================================

class FeedbackResponse(BaseModel):
    """Response model for feedback submission"""
    id: str = Field(..., description="Unique feedback ID")
    message_id: int = Field(..., description="Message ID that was rated")
    feedback_type: FeedbackType = Field(..., description="Type of feedback given")
    feedback_value: bool = Field(..., description="Feedback value")
    created_at: datetime = Field(..., description="When feedback was created")
    updated_at: Optional[datetime] = Field(None, description="When feedback was last updated")
    
    class Config:
        extra = "allow"
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }

class BookmarkResponse(BaseModel):
    """Response model for bookmark operations"""
    id: str = Field(..., description="Unique bookmark ID")
    message_id: int = Field(..., description="Bookmarked message ID")
    message_type: MessageType = Field(..., description="Type of bookmarked message")
    bookmark_title: Optional[str] = Field(None, description="Bookmark title")
    user_notes: Optional[str] = Field(None, description="User notes")
    tags: List[str] = Field(default_factory=list, description="Bookmark tags")
    category: Optional[str] = Field(None, description="Bookmark category")
    created_at: datetime = Field(..., description="When bookmark was created")
    updated_at: Optional[datetime] = Field(None, description="When bookmark was last updated")
    
    class Config:
        extra = "allow"
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }

class ReportResponse(BaseModel):
    """Response model for report submission"""
    id: str = Field(..., description="Unique report ID")
    message_id: int = Field(..., description="Reported message ID")
    report_type: ReportType = Field(..., description="Type of report")
    status: ReportStatus = Field(..., description="Current status of the report")
    severity: ReportSeverity = Field(..., description="Report severity")
    created_at: datetime = Field(..., description="When report was created")
    estimated_review_time: Optional[str] = Field(None, description="Estimated time for review")
    
    class Config:
        extra = "allow"
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }

# ============================================
# LIST RESPONSE MODELS
# ============================================

class BookmarkListResponse(BaseModel):
    """Response model for listing user bookmarks"""
    bookmarks: List[BookmarkResponse] = Field(default_factory=list, description="List of user bookmarks")
    total_count: int = Field(..., description="Total number of bookmarks")
    page: int = Field(default=1, description="Current page number")
    per_page: int = Field(default=20, description="Items per page")
    total_pages: int = Field(..., description="Total number of pages")
    
    class Config:
        extra = "allow"

class FeedbackHistoryResponse(BaseModel):
    """Response model for user's feedback history"""
    feedback_history: List[FeedbackResponse] = Field(default_factory=list, description="List of user feedback")
    total_count: int = Field(..., description="Total feedback count")
    positive_count: int = Field(default=0, description="Positive feedback count")
    negative_count: int = Field(default=0, description="Negative feedback count")
    satisfaction_rate: float = Field(default=0.0, description="Overall satisfaction rate (0-1)")
    
    class Config:
        extra = "allow"

# ============================================
# DATABASE MODELS (Internal use)
# ============================================

class UserFeedbackDB(BaseModel):
    """Database model for user feedback (matches DB schema)"""
    id: str
    user_id: Optional[str] = None
    thread_id: str
    message_id: int
    feedback_type: FeedbackType
    feedback_value: bool
    previous_value: Optional[bool] = None
    message_content: Optional[str] = None
    response_context: Optional[Dict[str, Any]] = None
    user_intent: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    
    class Config:
        extra = "allow"
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }

class UserBookmarkDB(BaseModel):
    """Database model for user bookmarks (matches DB schema)"""
    id: str
    user_id: Optional[str] = None
    thread_id: str
    message_id: int
    message_content: str
    message_type: MessageType
    bookmark_title: Optional[str] = None
    user_notes: Optional[str] = None
    tags: List[str] = Field(default_factory=list)
    category: Optional[str] = None
    conversation_context: Optional[Dict[str, Any]] = None
    companies_shown: int = Field(default=0)
    created_at: datetime
    updated_at: datetime
    is_deleted: bool = Field(default=False)
    
    class Config:
        extra = "allow"
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }

class UserReportDB(BaseModel):
    """Database model for user reports (matches DB schema)"""
    id: str
    user_id: Optional[str] = None
    thread_id: str
    message_id: int
    report_type: ReportType
    report_reason: str
    severity: ReportSeverity
    reported_content: str
    content_type: ContentType
    status: ReportStatus = Field(default=ReportStatus.PENDING)
    admin_user_id: Optional[str] = None
    admin_notes: Optional[str] = None
    resolution_action: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    resolved_at: Optional[datetime] = None
    review_priority: int = Field(default=3, ge=1, le=5)
    auto_flagged: bool = Field(default=False)
    
    class Config:
        extra = "allow"
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }

# ============================================
# ANALYTICS MODELS
# ============================================

class InteractionAnalytics(BaseModel):
    """Analytics model for user interaction patterns"""
    user_id: str
    total_feedback: int = 0
    positive_feedback: int = 0
    negative_feedback: int = 0
    total_bookmarks: int = 0
    total_reports: int = 0
    satisfaction_rate: float = 0.0
    engagement_score: float = 0.0
    last_interaction: Optional[datetime] = None
    most_used_categories: List[str] = Field(default_factory=list)
    favorite_topics: List[str] = Field(default_factory=list)
    
    class Config:
        extra = "allow"
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }

# ============================================
# COMMON RESPONSE MODELS
# ============================================

class SuccessResponse(BaseModel):
    """Generic success response"""
    success: bool = Field(default=True, description="Operation success status")
    message: str = Field(..., description="Success message")
    data: Optional[Dict[str, Any]] = Field(None, description="Additional response data")
    
    class Config:
        extra = "allow"

class ErrorResponse(BaseModel):
    """Generic error response"""
    success: bool = Field(default=False, description="Operation success status")
    error: str = Field(..., description="Error message")
    error_code: Optional[str] = Field(None, description="Error code for client handling")
    details: Optional[Dict[str, Any]] = Field(None, description="Additional error details")
    
    class Config:
        extra = "allow"