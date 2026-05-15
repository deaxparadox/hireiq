# backend/routes/user_interactions_routes.py
"""
API routes for user interactions: feedback, bookmarks, and reports
Handles thumbs up/down, bookmarking, and content reporting functionality
"""

from fastapi import APIRouter, HTTPException, Depends, Query, Request
from typing import Optional
from datetime import datetime, timezone
import uuid
import logging

import httpx
from postgrest.exceptions import APIError as PostgrestAPIError

# Import models
from models.user_interactions import (
    FeedbackRequest, FeedbackResponse, FeedbackHistoryResponse,
    BookmarkRequest, BookmarkResponse, BookmarkUpdateRequest, BookmarkListResponse,
    ReportRequest, ReportResponse,
    SuccessResponse, ReportStatus, ReportSeverity, InteractionAnalytics
)

# Import authentication and database utilities
from middleware.auth import get_current_user, AuthenticatedUser
from utils.db_auth import is_database_available

logger = logging.getLogger(__name__)

# Create router
router = APIRouter(prefix="", tags=["user-interactions"])

# ============================================
# SESSION VALIDATION INFRASTRUCTURE
# ============================================

async def validate_session(thread_id: str, user_id: Optional[str] = None):
    """
    Validate thread_id exists in both checkpointer and database
    
    Returns:
        tuple: (is_valid: bool, message: str)
    """
    try:
        # Import here to avoid circular imports
        from graph.workflow.graph import get_enhanced_workflow

        # Check LangGraph checkpointer first (most critical)
        workflow = await get_enhanced_workflow()
        config = {"configurable": {"thread_id": thread_id}}
        checkpointer_state = await workflow.aget_state(config)
        
        if not checkpointer_state or not checkpointer_state.values:
            logger.warning(f"Session validation failed: thread_id {thread_id} not found in checkpointer")
            return False, "Session not found in conversation state"
        
        # Check database session if user is authenticated
        if user_id:
            try:
                from utils.db_auth import db_auth_manager
                if db_auth_manager.is_available():
                    # Query conversation_sessions table for this user/thread combo
                    db = db_auth_manager.supabase
                    result = await db.table('conversation_sessions')\
                        .select('id, thread_id')\
                        .eq('thread_id', thread_id)\
                        .eq('user_id', user_id)\
                        .execute()
                    
                    if not result.data:
                        logger.warning(f"Session validation failed: thread_id {thread_id} not found in database for user {user_id}")
                        return False, "Session not found in database"
                        
            except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as db_error:
                # TD1-2: Avoid blind exception handling; DB session validation is best-effort.
                logger.warning(f"Database session validation failed, but checkpointer is valid: {db_error}")
                # Continue if database check fails but checkpointer is valid
        
        logger.debug(f"Session validation successful for thread_id: {thread_id}")
        return True, "Session valid"
        
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; session validation can fail for expected transport/state issues.
        logger.error(f"Session validation error for thread_id {thread_id}: {e}")
        return False, "Session validation error"


async def recover_or_create_session(thread_id: str, user_id: Optional[str]):
    """
    Attempt session recovery or create new session guidance
    
    Returns:
        tuple: (new_thread_id: str, status: str, message: str)
    """
    try:
        # Try to validate existing session
        is_valid, message = await validate_session(thread_id, user_id)
        
        if is_valid:
            return thread_id, "existing", "Session is valid"
        
        # For invalid sessions, we can't create new ones here since that requires
        # the full chat initialization flow. Instead, provide guidance.
        logger.info(f"Session recovery needed for thread_id: {thread_id}")
        
        return None, "requires_initialization", "Session expired, please refresh and start a new conversation"
        
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; session recovery can fail for expected transport/state issues.
        logger.error(f"Session recovery error: {e}")
        return None, "error", "Session recovery failed"


# ============================================
# DATABASE CONNECTION HELPER
# ============================================

def get_db_connection():
    """Get database connection with error handling"""
    try:
        from utils.db_auth import db_auth_manager
        if not db_auth_manager.is_available():
            raise HTTPException(
                status_code=503, 
                detail="Database service temporarily unavailable"
            )
        return db_auth_manager.supabase
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; DB connection can fail for expected transport/state issues.
        logger.error(f"Database connection failed: {e}")
        raise HTTPException(
            status_code=503,
            detail="Database connection failed"
        )

# ============================================
# FEEDBACK ENDPOINTS
# ============================================

@router.post("/feedback", response_model=SuccessResponse)
async def submit_feedback(
    feedback: FeedbackRequest,
    request: Request,
    user_info: Optional[AuthenticatedUser] = Depends(get_current_user)
):
    """
    Submit user feedback (thumbs up/down) for a bot response
    
    - **message_id**: ID of the message being rated
    - **feedback_type**: Type of feedback (thumbs_up/thumbs_down) 
    - **feedback_value**: True for positive, False for negative
    - **thread_id**: Conversation thread ID
    """
    try:
        # Validate session before processing feedback
        user_id = user_info.id if user_info else None
        session_valid, error_msg = await validate_session(feedback.thread_id, user_id)
        
        if not session_valid:
            logger.warning(f"Feedback submission failed: {error_msg} for thread_id {feedback.thread_id}")
            # Attempt session recovery
            new_thread_id, recovery_status, recovery_msg = await recover_or_create_session(feedback.thread_id, user_id)
            
            if recovery_status == "requires_initialization":
                raise HTTPException(
                    status_code=422,
                    detail={
                        "error": "session_invalid",
                        "message": "Session expired. Please refresh the page and start a new conversation.",
                        "requires_refresh": True
                    }
                )
            else:
                raise HTTPException(
                    status_code=422,
                    detail={
                        "error": "session_recovery_failed", 
                        "message": recovery_msg
                    }
                )
        
        db = get_db_connection()
        
        # Check if feedback already exists
        existing_feedback = db.table('user_feedback')\
            .select('id, feedback_value')\
            .eq('thread_id', feedback.thread_id)\
            .eq('message_id', feedback.message_id)\
            .eq('feedback_type', feedback.feedback_type.value)
        
        if user_id:
            existing_feedback = existing_feedback.eq('user_id', user_id)
        else:
            existing_feedback = existing_feedback.is_('user_id', 'null')
        
        existing_result = await existing_feedback.execute()
        
        feedback_id = str(uuid.uuid4())
        now = datetime.now(timezone.utc)
        
        # Prepare feedback data
        feedback_data = {
            'id': feedback_id,
            'user_id': user_id,
            'thread_id': feedback.thread_id,
            'message_id': feedback.message_id,
            'feedback_type': feedback.feedback_type.value,
            'feedback_value': feedback.feedback_value,
            'message_content': feedback.message_content,
            'user_intent': feedback.user_intent,
            'created_at': now.isoformat(),
            'updated_at': now.isoformat()
        }
        
        if existing_result.data:
            # Update existing feedback
            previous_value = existing_result.data[0]['feedback_value']
            feedback_data['previous_value'] = previous_value
            
            result = await db.table('user_feedback')\
                .update(feedback_data)\
                .eq('id', existing_result.data[0]['id'])\
                .execute()
            
            action = "updated"
        else:
            # Create new feedback
            result = await db.table('user_feedback')\
                .insert(feedback_data)\
                .execute()
            
            action = "created"
        
        if not result.data:
            raise HTTPException(status_code=500, detail="Failed to save feedback")
        
        # Update interaction logs
        try:
            from utils.db_auth import log_user_interaction
            await log_user_interaction(
                thread_id=feedback.thread_id,
                user_id=user_id,
                interaction_data={
                    'interaction_type': 'feedback',
                    'feedback_given': True,
                    'intent': feedback.user_intent or 'unknown',
                    'ui_interaction_data': {
                        'feedback_type': feedback.feedback_type.value,
                        'feedback_value': feedback.feedback_value,
                        'message_id': feedback.message_id
                    }
                }
            )
        except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; interaction logging is best-effort.
            logger.warning(f"Failed to log interaction: {e}")
        
        return SuccessResponse(
            message=f"Feedback {action} successfully",
            data={
                "feedback_id": feedback_id,
                "action": action,
                "feedback_type": feedback.feedback_type.value,
                "feedback_value": feedback.feedback_value
            }
        )
        
    except HTTPException:
        raise
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; feedback submission can fail for expected transport/DB issues.
        logger.error(f"Failed to submit feedback: {e}")
        raise HTTPException(status_code=500, detail="Failed to submit feedback")

@router.get("/feedback/history", response_model=FeedbackHistoryResponse)
async def get_feedback_history(
    request: Request,
    limit: int = Query(50, description="Maximum number of feedback items to return", ge=1, le=100),
    user_info: Optional[AuthenticatedUser] = Depends(get_current_user)
):
    """
    Get user's feedback history with analytics
    
    - **limit**: Maximum number of feedback items to return (1-100)
    """
    try:
        if not user_info:
            raise HTTPException(status_code=401, detail="Authentication required")
        
        db = get_db_connection()
        user_id = user_info.id
        
        # Get user's feedback history
        result = await db.table('user_feedback')\
            .select('*')\
            .eq('user_id', user_id)\
            .order('created_at', desc=True)\
            .limit(limit)\
            .execute()
        
        feedback_items = result.data or []
        
        # Calculate analytics
        total_count = len(feedback_items)
        positive_count = sum(1 for item in feedback_items if item['feedback_value'])
        negative_count = total_count - positive_count
        satisfaction_rate = positive_count / total_count if total_count > 0 else 0.0
        
        # Convert to response models
        feedback_responses = []
        for item in feedback_items:
            feedback_responses.append(FeedbackResponse(
                id=item['id'],
                message_id=item['message_id'],
                feedback_type=item['feedback_type'],
                feedback_value=item['feedback_value'],
                created_at=datetime.fromisoformat(item['created_at']),
                updated_at=datetime.fromisoformat(item['updated_at']) if item.get('updated_at') else None
            ))
        
        return FeedbackHistoryResponse(
            feedback_history=feedback_responses,
            total_count=total_count,
            positive_count=positive_count,
            negative_count=negative_count,
            satisfaction_rate=satisfaction_rate
        )
        
    except HTTPException:
        raise
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; feedback history can fail for expected transport/DB issues.
        logger.error(f"Failed to get feedback history: {e}")
        raise HTTPException(status_code=500, detail="Failed to retrieve feedback history")

@router.get("/feedback/analytics")
async def get_feedback_analytics(
    request: Request,
    user_info: Optional[AuthenticatedUser] = Depends(get_current_user)
):
    """
    Get feedback analytics for the user or global analytics
    """
    try:
        # SEC-09: Require auth — anonymous users must not see global feedback
        if not user_info:
            raise HTTPException(status_code=401, detail="Authentication required")

        db = get_db_connection()
        user_id = user_info.id

        query = db.table('user_feedback').select('*').eq('user_id', user_id)
        result = await query.execute()
        
        # Process analytics
        total_feedback = len(result.data)
        positive_feedback = sum(1 for item in result.data if item['feedback_value'])
        negative_feedback = total_feedback - positive_feedback
        
        thumbs_up = sum(1 for item in result.data if item['feedback_type'] == 'thumbs_up' and item['feedback_value'])
        thumbs_down = sum(1 for item in result.data if item['feedback_type'] == 'thumbs_down' and not item['feedback_value'])
        
        return {
            "feedback": result.data[:10] if user_id else [],  # Return recent feedback for authenticated users
            "analytics": {
                "total_feedback": total_feedback,
                "positive_feedback": positive_feedback,
                "negative_feedback": negative_feedback,
                "thumbs_up": thumbs_up,
                "thumbs_down": thumbs_down,
                "satisfaction_rate": (positive_feedback / total_feedback * 100) if total_feedback > 0 else 0
            }
        }
        
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; analytics can fail for expected transport/DB issues.
        logger.error(f"Failed to get feedback analytics: {e}")
        raise HTTPException(status_code=500, detail="Failed to retrieve feedback analytics")

# ============================================
# BOOKMARK ENDPOINTS
# ============================================

@router.post("/bookmarks", response_model=SuccessResponse)
async def create_bookmark(
    bookmark: BookmarkRequest,
    request: Request,
    user_info: Optional[AuthenticatedUser] = Depends(get_current_user)
):
    """
    Create a new bookmark for a message
    
    - **message_id**: ID of the message to bookmark
    - **thread_id**: Conversation thread ID
    - **message_content**: Content to bookmark
    - **message_type**: Type of message (user/bot)
    """
    try:
        # Validate session before creating bookmark
        user_id = user_info.id if user_info else None
        session_valid, error_msg = await validate_session(bookmark.thread_id, user_id)
        
        if not session_valid:
            logger.warning(f"Bookmark creation failed: {error_msg} for thread_id {bookmark.thread_id}")
            # Attempt session recovery
            new_thread_id, recovery_status, recovery_msg = await recover_or_create_session(bookmark.thread_id, user_id)
            
            if recovery_status == "requires_initialization":
                raise HTTPException(
                    status_code=422,
                    detail={
                        "error": "session_invalid",
                        "message": "Session expired. Please refresh the page and start a new conversation.",
                        "requires_refresh": True
                    }
                )
            else:
                raise HTTPException(
                    status_code=422,
                    detail={
                        "error": "session_recovery_failed",
                        "message": recovery_msg
                    }
                )
        
        db = get_db_connection()
        
        # Check if bookmark already exists
        existing_bookmark = db.table('user_bookmarks')\
            .select('id')\
            .eq('thread_id', bookmark.thread_id)\
            .eq('message_id', bookmark.message_id)\
            .eq('is_deleted', False)
        
        if user_id:
            existing_bookmark = existing_bookmark.eq('user_id', user_id)
        else:
            existing_bookmark = existing_bookmark.is_('user_id', 'null')
        
        existing_result = await existing_bookmark.execute()
        
        if existing_result.data:
            return SuccessResponse(
                message="Message is already bookmarked",
                data={"bookmark_id": existing_result.data[0]['id'], "action": "already_exists"}
            )
        
        # Create new bookmark
        bookmark_id = str(uuid.uuid4())
        now = datetime.now(timezone.utc)
        
        bookmark_data = {
            'id': bookmark_id,
            'user_id': user_id,
            'thread_id': bookmark.thread_id,
            'message_id': bookmark.message_id,
            'message_content': bookmark.message_content,
            'message_type': bookmark.message_type.value,
            'bookmark_title': bookmark.bookmark_title,
            'user_notes': bookmark.user_notes,
            'tags': bookmark.tags,
            'category': bookmark.category,
            'created_at': now.isoformat(),
            'updated_at': now.isoformat(),
            'is_deleted': False
        }
        
        result = await db.table('user_bookmarks')\
            .insert(bookmark_data)\
            .execute()
        
        if not result.data:
            raise HTTPException(status_code=500, detail="Failed to create bookmark")
        
        # Update interaction logs
        try:
            from utils.db_auth import log_user_interaction
            await log_user_interaction(
                thread_id=bookmark.thread_id,
                user_id=user_id,
                interaction_data={
                    'interaction_type': 'bookmark',
                    'bookmark_created': True,
                    'ui_interaction_data': {
                        'message_id': bookmark.message_id,
                        'message_type': bookmark.message_type.value,
                        'category': bookmark.category,
                        'tags_count': len(bookmark.tags)
                    }
                }
            )
        except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; interaction logging is best-effort.
            logger.warning(f"Failed to log interaction: {e}")
        
        return SuccessResponse(
            message="Bookmark created successfully",
            data={
                "bookmark_id": bookmark_id,
                "action": "created",
                "title": bookmark.bookmark_title,
                "category": bookmark.category
            }
        )
        
    except HTTPException:
        raise
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; bookmark creation can fail for expected transport/DB issues.
        logger.error(f"Failed to create bookmark: {e}")
        raise HTTPException(status_code=500, detail="Failed to create bookmark")

@router.get("/bookmarks", response_model=BookmarkListResponse)
async def get_bookmarks(
    request: Request,
    category: Optional[str] = Query(None, description="Filter by category"),
    tag: Optional[str] = Query(None, description="Filter by tag"),
    page: int = Query(1, description="Page number", ge=1),
    per_page: int = Query(20, description="Items per page", ge=1, le=100),
    user_info: Optional[AuthenticatedUser] = Depends(get_current_user)
):
    """
    Get user's bookmarks with filtering and pagination
    
    - **category**: Filter by bookmark category
    - **tag**: Filter by specific tag
    - **page**: Page number for pagination
    - **per_page**: Number of items per page (1-100)
    """
    try:
        if not user_info:
            raise HTTPException(status_code=401, detail="Authentication required")
        
        db = get_db_connection()
        user_id = user_info.id
        
        # Build query
        query = db.table('user_bookmarks')\
            .select('*')\
            .eq('user_id', user_id)\
            .eq('is_deleted', False)
        
        # Apply filters
        if category:
            query = query.eq('category', category)
        
        if tag:
            query = query.contains('tags', [tag])
        
        # Get total count for pagination
        count_result = await query.execute()
        total_count = len(count_result.data or [])

        # Apply pagination
        offset = (page - 1) * per_page
        result = await query.order('created_at', desc=True)\
            .range(offset, offset + per_page - 1)\
            .execute()
        
        bookmarks = result.data or []
        
        # Convert to response models
        bookmark_responses = []
        for item in bookmarks:
            bookmark_responses.append(BookmarkResponse(
                id=item['id'],
                message_id=item['message_id'],
                message_type=item['message_type'],
                bookmark_title=item.get('bookmark_title'),
                user_notes=item.get('user_notes'),
                tags=item.get('tags', []),
                category=item.get('category'),
                created_at=datetime.fromisoformat(item['created_at']),
                updated_at=datetime.fromisoformat(item['updated_at']) if item.get('updated_at') else None
            ))
        
        total_pages = (total_count + per_page - 1) // per_page
        
        return BookmarkListResponse(
            bookmarks=bookmark_responses,
            total_count=total_count,
            page=page,
            per_page=per_page,
            total_pages=total_pages
        )
        
    except HTTPException:
        raise
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; bookmark listing can fail for expected transport/DB issues.
        logger.error(f"Failed to get bookmarks: {e}")
        raise HTTPException(status_code=500, detail="Failed to retrieve bookmarks")

@router.put("/bookmarks/{bookmark_id}", response_model=SuccessResponse)
async def update_bookmark(
    bookmark_id: str,
    update_data: BookmarkUpdateRequest,
    request: Request,
    user_info: Optional[AuthenticatedUser] = Depends(get_current_user)
):
    """
    Update an existing bookmark
    
    - **bookmark_id**: ID of the bookmark to update
    - **bookmark_title**: Updated title (optional)
    - **user_notes**: Updated notes (optional)
    - **tags**: Updated tags (optional)
    - **category**: Updated category (optional)
    """
    try:
        if not user_info:
            raise HTTPException(status_code=401, detail="Authentication required")
        
        db = get_db_connection()
        user_id = user_info.id
        
        # Check if bookmark exists and belongs to user
        existing = await db.table('user_bookmarks')\
            .select('id')\
            .eq('id', bookmark_id)\
            .eq('user_id', user_id)\
            .eq('is_deleted', False)\
            .execute()

        if not existing.data:
            raise HTTPException(status_code=404, detail="Bookmark not found")

        # Prepare update data (only include non-None fields)
        update_fields = {}
        if update_data.bookmark_title is not None:
            update_fields['bookmark_title'] = update_data.bookmark_title
        if update_data.user_notes is not None:
            update_fields['user_notes'] = update_data.user_notes
        if update_data.tags is not None:
            update_fields['tags'] = update_data.tags
        if update_data.category is not None:
            update_fields['category'] = update_data.category
        
        if update_fields:
            update_fields['updated_at'] = datetime.now(timezone.utc).isoformat()
            
            result = await db.table('user_bookmarks')\
                .update(update_fields)\
                .eq('id', bookmark_id)\
                .execute()
            
            if not result.data:
                raise HTTPException(status_code=500, detail="Failed to update bookmark")
        
        return SuccessResponse(
            message="Bookmark updated successfully",
            data={"bookmark_id": bookmark_id, "updated_fields": list(update_fields.keys())}
        )
        
    except HTTPException:
        raise
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; bookmark updates can fail for expected transport/DB issues.
        logger.error(f"Failed to update bookmark: {e}")
        raise HTTPException(status_code=500, detail="Failed to update bookmark")

@router.delete("/bookmarks/{bookmark_id}", response_model=SuccessResponse)
async def delete_bookmark(
    bookmark_id: str,
    request: Request,
    user_info: Optional[AuthenticatedUser] = Depends(get_current_user)
):
    """
    Delete a bookmark (soft delete)
    
    - **bookmark_id**: ID of the bookmark to delete
    """
    try:
        if not user_info:
            raise HTTPException(status_code=401, detail="Authentication required")
        
        db = get_db_connection()
        user_id = user_info.id
        
        # Check if bookmark exists and belongs to user
        existing = await db.table('user_bookmarks')\
            .select('id')\
            .eq('id', bookmark_id)\
            .eq('user_id', user_id)\
            .eq('is_deleted', False)\
            .execute()

        if not existing.data:
            raise HTTPException(status_code=404, detail="Bookmark not found")

        # Soft delete
        result = await db.table('user_bookmarks')\
            .update({\
                'is_deleted': True,\
                'updated_at': datetime.now(timezone.utc).isoformat()\
            })\
            .eq('id', bookmark_id)\
            .execute()
        
        if not result.data:
            raise HTTPException(status_code=500, detail="Failed to delete bookmark")
        
        return SuccessResponse(
            message="Bookmark deleted successfully",
            data={"bookmark_id": bookmark_id}
        )
        
    except HTTPException:
        raise
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; bookmark deletes can fail for expected transport/DB issues.
        logger.error(f"Failed to delete bookmark: {e}")
        raise HTTPException(status_code=500, detail="Failed to delete bookmark")

# ============================================
# REPORT ENDPOINTS
# ============================================

@router.post("/reports", response_model=SuccessResponse)
async def submit_report(
    report: ReportRequest,
    request: Request,
    user_info: Optional[AuthenticatedUser] = Depends(get_current_user)
):
    """
    Submit a content report for inappropriate or incorrect content
    
    - **message_id**: ID of the message being reported
    - **thread_id**: Conversation thread ID
    - **report_type**: Type of issue being reported
    - **report_reason**: Detailed explanation of the issue
    - **reported_content**: Content being reported
    """
    try:
        # Validate session before submitting report
        user_id = user_info.id if user_info else None
        session_valid, error_msg = await validate_session(report.thread_id, user_id)
        
        if not session_valid:
            logger.warning(f"Report submission failed: {error_msg} for thread_id {report.thread_id}")
            # Attempt session recovery
            new_thread_id, recovery_status, recovery_msg = await recover_or_create_session(report.thread_id, user_id)
            
            if recovery_status == "requires_initialization":
                raise HTTPException(
                    status_code=422,
                    detail={
                        "error": "session_invalid",
                        "message": "Session expired. Please refresh the page and start a new conversation.",
                        "requires_refresh": True
                    }
                )
            else:
                raise HTTPException(
                    status_code=422,
                    detail={
                        "error": "session_recovery_failed",
                        "message": recovery_msg
                    }
                )
        
        db = get_db_connection()
        
        # Create report
        report_id = str(uuid.uuid4())
        now = datetime.now(timezone.utc)
        
        # Calculate review priority based on severity and report type
        priority_map = {
            ReportSeverity.CRITICAL: 1,
            ReportSeverity.HIGH: 2,
            ReportSeverity.MEDIUM: 3,
            ReportSeverity.LOW: 4
        }
        review_priority = priority_map.get(report.severity, 3)
        
        report_data = {
            'id': report_id,
            'user_id': user_id,
            'thread_id': report.thread_id,
            'message_id': report.message_id,
            'report_type': report.report_type.value,
            'report_reason': report.report_reason,
            'severity': report.severity.value,
            'reported_content': report.reported_content,
            'content_type': report.content_type.value,
            'status': ReportStatus.PENDING.value,
            'review_priority': review_priority,
            'created_at': now.isoformat(),
            'updated_at': now.isoformat()
        }
        
        result = await db.table('user_reports')\
            .insert(report_data)\
            .execute()
        
        if not result.data:
            raise HTTPException(status_code=500, detail="Failed to submit report")
        
        # Update interaction logs
        try:
            from utils.db_auth import log_user_interaction
            await log_user_interaction(
                thread_id=report.thread_id,
                user_id=user_id,
                interaction_data={
                    'interaction_type': 'report',
                    'report_submitted': True,
                    'ui_interaction_data': {
                        'report_type': report.report_type.value,
                        'severity': report.severity.value,
                        'message_id': report.message_id
                    }
                }
            )
        except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; interaction logging is best-effort.
            logger.warning(f"Failed to log interaction: {e}")
        
        # Estimate review time based on priority
        estimated_times = {
            1: "24 hours",      # Critical
            2: "2-3 days",      # High
            3: "3-5 days",      # Medium
            4: "5-7 days"       # Low
        }
        
        return SuccessResponse(
            message="Report submitted successfully. Thank you for helping us improve!",
            data={
                "report_id": report_id,
                "status": ReportStatus.PENDING.value,
                "estimated_review_time": estimated_times[review_priority],
                "severity": report.severity.value
            }
        )
        
    except HTTPException:
        raise
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; report submission can fail for expected transport/DB issues.
        logger.error(f"Failed to submit report: {e}")
        raise HTTPException(status_code=500, detail="Failed to submit report")

@router.get("/reports/{report_id}/status", response_model=ReportResponse)
async def get_report_status(
    report_id: str,
    request: Request,
    user_info: Optional[AuthenticatedUser] = Depends(get_current_user)
):
    """
    Get the status of a submitted report
    
    - **report_id**: ID of the report to check
    """
    try:
        if not user_info:
            raise HTTPException(status_code=401, detail="Authentication required")
        
        db = get_db_connection()
        user_id = user_info.id
        
        # Get report (ensure it belongs to the user)
        result = await db.table('user_reports')\
            .select('*')\
            .eq('id', report_id)\
            .eq('user_id', user_id)\
            .execute()
        
        if not result.data:
            raise HTTPException(status_code=404, detail="Report not found")
        
        report_data = result.data[0]
        
        # Estimate review time based on priority
        estimated_times = {
            1: "24 hours",
            2: "2-3 days", 
            3: "3-5 days",
            4: "5-7 days"
        }
        
        return ReportResponse(
            id=report_data['id'],
            message_id=report_data['message_id'],
            report_type=report_data['report_type'],
            status=report_data['status'],
            severity=report_data['severity'],
            created_at=datetime.fromisoformat(report_data['created_at']),
            estimated_review_time=estimated_times.get(report_data.get('review_priority', 3), "3-5 days")
        )
        
    except HTTPException:
        raise
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; report status can fail for expected transport/DB issues.
        logger.error(f"Failed to get report status: {e}")
        raise HTTPException(status_code=500, detail="Failed to retrieve report status")

@router.get("/reports")
async def get_user_reports(
    request: Request,
    page: int = Query(1, ge=1, description="Page number"),
    per_page: int = Query(10, ge=1, le=50, description="Items per page"),
    status_filter: Optional[str] = Query(None, description="Filter by status"),
    user_info: Optional[AuthenticatedUser] = Depends(get_current_user)
):
    """
    Get user's submitted reports
    
    - **page**: Page number for pagination
    - **per_page**: Number of reports per page
    - **status_filter**: Filter by report status (optional)
    """
    try:
        if not user_info:
            raise HTTPException(status_code=401, detail="Authentication required")
        
        db = get_db_connection()
        user_id = user_info.id
        
        # Build query
        query = db.table('user_reports')\
            .select('*')\
            .eq('user_id', user_id)
        
        # Apply status filter if provided
        if status_filter:
            query = query.eq('status', status_filter)
        
        # Get total count for pagination
        count_result = await query.execute()
        total_count = len(count_result.data)

        # Apply pagination
        offset = (page - 1) * per_page
        result = await query.order('created_at', desc=True)\
            .range(offset, offset + per_page - 1)\
            .execute()
        
        # Format response
        reports = []
        for report_data in result.data:
            reports.append({
                "id": report_data['id'],
                "message_id": report_data['message_id'],
                "thread_id": report_data['thread_id'],
                "report_type": report_data['report_type'],
                "report_reason": report_data['report_reason'],
                "severity": report_data['severity'],
                "status": report_data['status'],
                "created_at": report_data['created_at']
            })
        
        total_pages = (total_count + per_page - 1) // per_page
        
        return {
            "reports": reports,
            "total_count": total_count,
            "page": page,
            "per_page": per_page,
            "total_pages": total_pages
        }
        
    except HTTPException:
        raise
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; report listing can fail for expected transport/DB issues.
        logger.error(f"Failed to get user reports: {e}")
        raise HTTPException(status_code=500, detail="Failed to retrieve reports")

# ============================================
# ANALYTICS ENDPOINTS
# ============================================

@router.get("/interactions/analytics", response_model=InteractionAnalytics)
async def get_interaction_analytics(
    request: Request,
    user_info: Optional[AuthenticatedUser] = Depends(get_current_user)
):
    """
    Get user's interaction analytics and patterns
    """
    try:
        if not user_info:
            raise HTTPException(status_code=401, detail="Authentication required")
        
        db = get_db_connection()
        user_id = user_info.id
        
        # Get interaction summary using the database function
        result = await db.rpc('get_user_interaction_summary', {'target_user_id': user_id}).execute()
        
        if not result.data:
            # Return empty analytics if no data
            return InteractionAnalytics(user_id=user_id)
        
        summary = result.data[0] if result.data else {}
        
        # Extract data with fallbacks
        feedback_data = summary.get('feedback', {})
        bookmarks_data = summary.get('bookmarks', {})
        reports_data = summary.get('reports', {})
        
        total_feedback = feedback_data.get('total', 0)
        positive_feedback = feedback_data.get('positive', 0)
        satisfaction_rate = positive_feedback / total_feedback if total_feedback > 0 else 0.0
        
        # Calculate engagement score (simple formula)
        engagement_score = min(100.0, (
            total_feedback * 2 +
            bookmarks_data.get('total', 0) * 3 +
            reports_data.get('total', 0) * 1
        ) / 10.0)
        
        return InteractionAnalytics(
            user_id=user_id,
            total_feedback=total_feedback,
            positive_feedback=positive_feedback,
            negative_feedback=feedback_data.get('negative', 0),
            total_bookmarks=bookmarks_data.get('total', 0),
            total_reports=reports_data.get('total', 0),
            satisfaction_rate=satisfaction_rate,
            engagement_score=engagement_score,
            last_interaction=datetime.fromisoformat(summary['last_activity']) if summary.get('last_activity') else None,
            most_used_categories=bookmarks_data.get('categories', []),
            favorite_topics=[]  # Could be calculated from bookmark tags
        )
        
    except HTTPException:
        raise
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; analytics can fail for expected transport/DB issues.
        logger.error(f"Failed to get interaction analytics: {e}")
        raise HTTPException(status_code=500, detail="Failed to retrieve analytics")

# ============================================
# SESSION VALIDATION ENDPOINT
# ============================================

@router.post("/session/validate")
async def validate_session_endpoint(
    request: Request,
    validation_request: dict,
    user_info: Optional[AuthenticatedUser] = Depends(get_current_user)
):
    """
    Validate if a thread_id exists and is accessible
    
    - **thread_id**: Session thread ID to validate
    """
    try:
        thread_id = validation_request.get("thread_id")
        if not thread_id:
            raise HTTPException(status_code=400, detail="thread_id is required")
        
        user_id = user_info.id if user_info else None
        session_valid, error_msg = await validate_session(thread_id, user_id)
        
        logger.info(f"Session validation request: thread_id={thread_id}, user_id={user_id}, valid={session_valid}")
        
        if session_valid:
            return {
                "valid": True,
                "message": "Session is valid",
                "thread_id": thread_id
            }
        else:
            return {
                "valid": False,
                "message": error_msg,
                "thread_id": thread_id,
                "requires_refresh": True
            }
            
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; validation can fail for expected transport/state issues.
        logger.error(f"Session validation endpoint error: {e}")
        return {
            "valid": False,
            "message": "Validation error",
            "requires_refresh": True
        }

# ============================================
# HEALTH CHECK
# ============================================

@router.get("/interactions/health")
async def interactions_health_check():
    """Health check for user interactions service"""
    try:
        db_available = is_database_available()
        
        status = "healthy" if db_available else "degraded"
        
        return {
            "status": status,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "services": {
                "database": "available" if db_available else "unavailable",
                "feedback": "operational",
                "bookmarks": "operational", 
                "reports": "operational"
            }
        }
    except (RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; health check should only degrade on expected runtime/shape errors.
        logger.error(f"Health check failed: {e}")
        return {
            "status": "unhealthy",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "error": "Service unavailable"
        }