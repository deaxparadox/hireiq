"""
Tracking routes - Activities and Reminders for application tracking.

Extracted as part of APPLICATION_TRACKING_PLAN Phase 1.
Contains endpoints for:
- GET /api/tracking/activities - List user's activities
- POST /api/tracking/activities - Log a new activity
- GET /api/tracking/reminders - List user's reminders
- POST /api/tracking/reminders - Create a reminder
- PATCH /api/tracking/reminders/{id} - Update a reminder
- DELETE /api/tracking/reminders/{id} - Delete a reminder
- POST /api/tracking/reminders/{id}/complete - Mark reminder complete
- POST /api/tracking/reminders/{id}/snooze - Snooze a reminder
- GET /api/tracking/summary - Get tracking summary/dashboard data

Following CODING_STANDARDS.md:
- Pure functions for business logic
- IO at edges only
- Typed inputs/outputs
- Structured logging
"""

import logging
from datetime import datetime, timedelta, timezone
from typing import Optional

import httpx
from postgrest.exceptions import APIError as PostgrestAPIError
from fastapi import APIRouter, HTTPException, Request, Query

from middleware.auth import get_current_user
from models.tracking import (
    ActivityType,
    ReminderType,
    ReminderStatus,
    CreateActivityRequest,
    CreateReminderRequest,
    UpdateReminderRequest,
    SnoozeReminderRequest,
    ActivityResponse,
    ReminderResponse,
    ActivityListResponse,
    ReminderListResponse,
    TrackingSummary,
)
from models.api_response import ApiListResponse

logger = logging.getLogger(__name__)

# Initialize router
router = APIRouter(prefix="/tracking", tags=["tracking"])


# ============================================
# HELPER FUNCTIONS (Pure, no IO)
# ============================================

def is_reminder_overdue(due_at: datetime, status: str) -> bool:
    """Check if a reminder is overdue. Pure function."""
    if status != "pending":
        return False
    return datetime.now(timezone.utc) > due_at


def format_activity_for_response(
    activity: dict,
    company_lookup: dict = None,
    contact_lookup: dict = None
) -> ActivityResponse:
    """Format a database activity record for API response. Pure function."""
    company_lookup = company_lookup or {}
    contact_lookup = contact_lookup or {}

    meta = activity.get("metadata") or {}

    # Priority: metadata.company_name (set by frontend) > saved_companies lookup > None
    company_name = (
        meta.get("company_name")
        or (company_lookup.get(str(activity.get("company_id") or ""), {}) or {}).get("name")
    ) or None

    contact_name = None
    if contact_lookup and activity.get("contact_id"):
        contact_name = contact_lookup.get(activity["contact_id"], {}).get("name")

    return ActivityResponse(
        id=activity["id"],
        user_id=activity["user_id"],
        activity_type=activity["activity_type"],
        company_id=activity.get("company_id"),
        contact_id=activity.get("contact_id"),
        job_id=activity.get("job_id"),
        metadata=activity.get("metadata", {}),
        created_at=activity["created_at"],
        company_name=company_name,
        contact_name=contact_name,
    )


def format_reminder_for_response(
    reminder: dict,
    company_lookup: dict = None,
    contact_lookup: dict = None
) -> ReminderResponse:
    """Format a database reminder record for API response. Pure function."""
    company_name = None
    contact_name = None

    if company_lookup and reminder.get("company_id"):
        company_data = company_lookup.get(reminder["company_id"], {})
        company_name = company_data.get("company_data", {}).get("name")

    if contact_lookup and reminder.get("contact_id"):
        contact_data = contact_lookup.get(reminder["contact_id"], {})
        contact_name = contact_data.get("name")

    # Parse due_at for overdue check
    due_at = reminder["due_at"]
    if isinstance(due_at, str):
        due_at = datetime.fromisoformat(due_at.replace("Z", "+00:00"))

    return ReminderResponse(
        id=reminder["id"],
        user_id=reminder["user_id"],
        reminder_type=reminder["reminder_type"],
        title=reminder["title"],
        note=reminder.get("note"),
        due_at=reminder["due_at"],
        status=reminder.get("status", "pending"),
        company_id=reminder.get("company_id"),
        contact_id=reminder.get("contact_id"),
        completed_at=reminder.get("completed_at"),
        snoozed_until=reminder.get("snoozed_until"),
        created_at=reminder["created_at"],
        company_name=company_name,
        contact_name=contact_name,
        metadata=reminder.get("metadata") or {},
        is_overdue=is_reminder_overdue(due_at, reminder.get("status", "pending")),
    )


# ============================================
# ACTIVITIES ENDPOINTS
# ============================================

@router.get("/activities", response_model=ApiListResponse[ActivityResponse])
async def list_activities(
    request: Request,
    company_id: Optional[str] = Query(None, description="Filter by company ID"),
    activity_type: Optional[ActivityType] = Query(None, description="Filter by activity type"),
    limit: int = Query(50, ge=1, le=200, description="Max items to return"),
    offset: int = Query(0, ge=0, description="Pagination offset"),
):
    """
    List user's activities with optional filtering.
    Returns activities in reverse chronological order.
    """
    try:
        current_user = get_current_user(request)
        if not current_user:
            raise HTTPException(status_code=401, detail="Authentication required")

        user_id = current_user.id
        logger.info(f"GET_ACTIVITIES: user={current_user.id[:8]}, company_id={company_id}, type={activity_type}")

        from utils.db_auth import db_auth_manager

        if not db_auth_manager.is_available():
            raise HTTPException(status_code=503, detail="Database unavailable")

        # Build query
        query = db_auth_manager.supabase.table("activities").select("*").eq("user_id", user_id)

        if company_id:
            query = query.eq("company_id", company_id)

        if activity_type:
            query = query.eq("activity_type", activity_type.value)

        # Get total count first
        count_result = await query.execute()
        total_count = len(count_result.data) if count_result.data else 0

        # Apply pagination and ordering
        query = db_auth_manager.supabase.table("activities").select("*").eq("user_id", user_id)

        if company_id:
            query = query.eq("company_id", company_id)

        if activity_type:
            query = query.eq("activity_type", activity_type.value)

        result = await query.order("created_at", desc=True).range(offset, offset + limit - 1).execute()
        activities = result.data or []

        logger.info(f"   - Found {len(activities)} activities (total: {total_count})")

        # Build company name lookup for rows that don't have it in metadata
        company_ids = list({
            str(a["company_id"])
            for a in activities
            if a.get("company_id") and not (a.get("metadata") or {}).get("company_name")
        })
        company_lookup = {}
        if company_ids:
            saved = await db_auth_manager.supabase.table("saved_companies") \
                .select("company_id, company_data") \
                .in_("company_id", company_ids) \
                .eq("user_id", user_id) \
                .execute()
            for row in (saved.data or []):
                cid = str(row.get("company_id") or "")
                name = (row.get("company_data") or {}).get("name", "")
                if cid and name:
                    company_lookup[cid] = {"name": name}

        # Format responses
        formatted = [format_activity_for_response(a, company_lookup) for a in activities]

        # TD1-7: Standardize list endpoints to {data, count}. Frontend can derive has_more via offset/limit.
        return ApiListResponse(data=formatted, count=total_count)

    except HTTPException:
        raise
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; tracking reads can fail for expected transport/DB issues.
        logger.error(f"GET_ACTIVITIES failed: {e}")
        raise HTTPException(status_code=500, detail="Failed to list activities")


@router.post("/activities", response_model=ActivityResponse)
async def create_activity(
    activity_request: CreateActivityRequest,
    request: Request,
):
    """
    Log a new activity. Activities are immutable once created.
    """
    try:
        current_user = get_current_user(request)
        if not current_user:
            raise HTTPException(status_code=401, detail="Authentication required")

        user_id = current_user.id
        logger.info(
            f"CREATE_ACTIVITY: user={current_user.id[:8]}, "
            f"type={activity_request.activity_type}, "
            f"company_id={activity_request.company_id}"
        )

        from utils.db_auth import db_auth_manager

        if not db_auth_manager.is_available():
            raise HTTPException(status_code=503, detail="Database unavailable")

        # Create activity record
        activity_data = {
            "user_id": user_id,
            "activity_type": activity_request.activity_type.value,
            "company_id": activity_request.company_id,
            "contact_id": activity_request.contact_id,
            "job_id": activity_request.job_id,
            "metadata": activity_request.metadata,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }

        result = await db_auth_manager.supabase.table("activities").insert(activity_data).execute()

        if not result.data:
            raise HTTPException(status_code=500, detail="Failed to create activity")

        created = result.data[0]
        logger.info(f"   - Activity created: {created['id']}")

        return format_activity_for_response(created)

    except HTTPException:
        raise
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; tracking writes can fail for expected transport/DB issues.
        logger.error(f"CREATE_ACTIVITY failed: {e}")
        raise HTTPException(status_code=500, detail="Failed to create activity")


# ============================================
# REMINDERS ENDPOINTS
# ============================================

@router.get("/reminders", response_model=ApiListResponse[ReminderResponse])
async def list_reminders(
    request: Request,
    status: Optional[ReminderStatus] = Query(None, description="Filter by status"),
    company_id: Optional[str] = Query(None, description="Filter by company ID"),
    include_completed: bool = Query(False, description="Include completed reminders"),
):
    """
    List user's reminders with optional filtering.
    By default, excludes completed reminders.
    """
    try:
        current_user = get_current_user(request)
        if not current_user:
            raise HTTPException(status_code=401, detail="Authentication required")

        user_id = current_user.id
        logger.info(f"GET_REMINDERS: user={current_user.id[:8]}, status={status}, company_id={company_id}")

        from utils.db_auth import db_auth_manager

        if not db_auth_manager.is_available():
            raise HTTPException(status_code=503, detail="Database unavailable")

        # Build query
        query = db_auth_manager.supabase.table("reminders").select("*").eq("user_id", user_id)

        if status:
            query = query.eq("status", status.value)
        elif not include_completed:
            # Exclude completed and cancelled by default
            query = query.in_("status", ["pending", "snoozed"])

        if company_id:
            query = query.eq("company_id", company_id)

        result = await query.order("due_at", desc=False).execute()
        reminders = result.data or []

        logger.info(f"   - Found {len(reminders)} reminders")

        # Format and compute stats
        formatted = [format_reminder_for_response(r) for r in reminders]
        pending_count = sum(1 for r in formatted if r.status == ReminderStatus.PENDING)
        overdue_count = sum(1 for r in formatted if r.is_overdue)

        # TD1-7: Standardize list endpoints to {data, count}. Summary stats are derived client-side.
        return ApiListResponse(data=formatted, count=len(formatted))

    except HTTPException:
        raise
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; tracking reads can fail for expected transport/DB issues.
        logger.error(f"GET_REMINDERS failed: {e}")
        raise HTTPException(status_code=500, detail="Failed to list reminders")


@router.post("/reminders", response_model=ReminderResponse)
async def create_reminder(
    reminder_request: CreateReminderRequest,
    request: Request,
):
    """
    Create a new reminder.
    """
    try:
        current_user = get_current_user(request)
        if not current_user:
            raise HTTPException(status_code=401, detail="Authentication required")

        user_id = current_user.id
        logger.info(
            f"CREATE_REMINDER: user={current_user.id[:8]}, "
            f"type={reminder_request.reminder_type}, "
            f"title={reminder_request.title[:50]}"
        )

        from utils.db_auth import db_auth_manager

        if not db_auth_manager.is_available():
            raise HTTPException(status_code=503, detail="Database unavailable")

        # Create reminder record
        reminder_data = {
            "user_id": user_id,
            "reminder_type": reminder_request.reminder_type.value,
            "title": reminder_request.title,
            "note": reminder_request.note,
            "due_at": reminder_request.due_at.isoformat(),
            "status": "pending",
            "company_id": reminder_request.company_id,
            "contact_id": reminder_request.contact_id,
            "metadata": reminder_request.metadata or {},
            "created_at": datetime.now(timezone.utc).isoformat(),
        }

        result = await db_auth_manager.supabase.table("reminders").insert(reminder_data).execute()

        if not result.data:
            raise HTTPException(status_code=500, detail="Failed to create reminder")

        created = result.data[0]
        logger.info(f"   - Reminder created: {created['id']}")

        # Log activity for reminder creation
        activity_data = {
            "user_id": user_id,
            "activity_type": "reminder_set",
            "company_id": reminder_request.company_id,
            "contact_id": reminder_request.contact_id,
            "metadata": {
                "reminder_id": created["id"],
                "reminder_type": reminder_request.reminder_type.value,
                "title": reminder_request.title,
            },
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        await db_auth_manager.supabase.table("activities").insert(activity_data).execute()

        return format_reminder_for_response(created)

    except HTTPException:
        raise
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; tracking writes can fail for expected transport/DB issues.
        logger.error(f"CREATE_REMINDER failed: {e}")
        raise HTTPException(status_code=500, detail="Failed to create reminder")


@router.patch("/reminders/{reminder_id}", response_model=ReminderResponse)
async def update_reminder(
    reminder_id: str,
    update_request: UpdateReminderRequest,
    request: Request,
):
    """
    Update an existing reminder.
    """
    try:
        current_user = get_current_user(request)
        if not current_user:
            raise HTTPException(status_code=401, detail="Authentication required")

        user_id = current_user.id
        logger.info(f"UPDATE_REMINDER: user={current_user.id[:8]}, reminder_id={reminder_id}")

        from utils.db_auth import db_auth_manager

        if not db_auth_manager.is_available():
            raise HTTPException(status_code=503, detail="Database unavailable")

        # Build update data (only include provided fields)
        update_data = {}
        if update_request.title is not None:
            update_data["title"] = update_request.title
        if update_request.note is not None:
            update_data["note"] = update_request.note
        if update_request.due_at is not None:
            update_data["due_at"] = update_request.due_at.isoformat()
        if update_request.status is not None:
            update_data["status"] = update_request.status.value
            if update_request.status == ReminderStatus.COMPLETED:
                update_data["completed_at"] = datetime.now(timezone.utc).isoformat()

        if not update_data:
            raise HTTPException(status_code=400, detail="No fields to update")

        # Update with ownership check
        result = await db_auth_manager.supabase.table("reminders").update(update_data).eq("id", reminder_id).eq("user_id", user_id).execute()

        if not result.data:
            raise HTTPException(status_code=404, detail="Reminder not found or access denied")

        updated = result.data[0]
        logger.info(f"   - Reminder updated")

        return format_reminder_for_response(updated)

    except HTTPException:
        raise
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; tracking updates can fail for expected transport/DB issues.
        logger.error(f"UPDATE_REMINDER failed: {e}")
        raise HTTPException(status_code=500, detail="Failed to update reminder")


@router.delete("/reminders/{reminder_id}")
async def delete_reminder(
    reminder_id: str,
    request: Request,
):
    """
    Delete a reminder.
    """
    try:
        current_user = get_current_user(request)
        if not current_user:
            raise HTTPException(status_code=401, detail="Authentication required")

        user_id = current_user.id
        logger.info(f"DELETE_REMINDER: user={current_user.id[:8]}, reminder_id={reminder_id}")

        from utils.db_auth import db_auth_manager

        if not db_auth_manager.is_available():
            raise HTTPException(status_code=503, detail="Database unavailable")

        result = await db_auth_manager.supabase.table("reminders").delete().eq("id", reminder_id).eq("user_id", user_id).execute()

        if not result.data:
            raise HTTPException(status_code=404, detail="Reminder not found or access denied")

        logger.info(f"   - Reminder deleted")

        return {"success": True, "message": "Reminder deleted", "id": reminder_id}

    except HTTPException:
        raise
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; tracking deletes can fail for expected transport/DB issues.
        logger.error(f"DELETE_REMINDER failed: {e}")
        raise HTTPException(status_code=500, detail="Failed to delete reminder")


@router.post("/reminders/{reminder_id}/complete", response_model=ReminderResponse)
async def complete_reminder(
    reminder_id: str,
    request: Request,
):
    """
    Mark a reminder as complete.
    """
    try:
        current_user = get_current_user(request)
        if not current_user:
            raise HTTPException(status_code=401, detail="Authentication required")

        user_id = current_user.id
        logger.info(f"COMPLETE_REMINDER: user={current_user.id[:8]}, reminder_id={reminder_id}")

        from utils.db_auth import db_auth_manager

        if not db_auth_manager.is_available():
            raise HTTPException(status_code=503, detail="Database unavailable")

        update_data = {
            "status": "completed",
            "completed_at": datetime.now(timezone.utc).isoformat(),
        }

        result = await db_auth_manager.supabase.table("reminders").update(update_data).eq("id", reminder_id).eq("user_id", user_id).execute()

        if not result.data:
            raise HTTPException(status_code=404, detail="Reminder not found or access denied")

        updated = result.data[0]
        logger.info(f"   - Reminder marked complete")

        # Log activity
        activity_data = {
            "user_id": user_id,
            "activity_type": "reminder_completed",
            "company_id": updated.get("company_id"),
            "contact_id": updated.get("contact_id"),
            "metadata": {
                "reminder_id": reminder_id,
                "title": updated.get("title"),
            },
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        await db_auth_manager.supabase.table("activities").insert(activity_data).execute()

        return format_reminder_for_response(updated)

    except HTTPException:
        raise
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; tracking updates can fail for expected transport/DB issues.
        logger.error(f"COMPLETE_REMINDER failed: {e}")
        raise HTTPException(status_code=500, detail="Failed to complete reminder")


@router.post("/reminders/{reminder_id}/snooze", response_model=ReminderResponse)
async def snooze_reminder(
    reminder_id: str,
    snooze_request: SnoozeReminderRequest,
    request: Request,
):
    """
    Snooze a reminder to a later time.
    """
    try:
        current_user = get_current_user(request)
        if not current_user:
            raise HTTPException(status_code=401, detail="Authentication required")

        user_id = current_user.id
        logger.info(f"SNOOZE_REMINDER: user={current_user.id[:8]}, reminder_id={reminder_id}")

        from utils.db_auth import db_auth_manager

        if not db_auth_manager.is_available():
            raise HTTPException(status_code=503, detail="Database unavailable")

        update_data = {
            "status": "snoozed",
            "due_at": snooze_request.snooze_until.isoformat(),
            "snoozed_until": snooze_request.snooze_until.isoformat(),
        }

        result = await db_auth_manager.supabase.table("reminders").update(update_data).eq("id", reminder_id).eq("user_id", user_id).execute()

        if not result.data:
            raise HTTPException(status_code=404, detail="Reminder not found or access denied")

        updated = result.data[0]
        logger.info(f"   - Reminder snoozed until {snooze_request.snooze_until}")

        # Log activity
        activity_data = {
            "user_id": user_id,
            "activity_type": "reminder_snoozed",
            "company_id": updated.get("company_id"),
            "contact_id": updated.get("contact_id"),
            "metadata": {
                "reminder_id": reminder_id,
                "title": updated.get("title"),
                "snoozed_until": snooze_request.snooze_until.isoformat(),
            },
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        await db_auth_manager.supabase.table("activities").insert(activity_data).execute()

        return format_reminder_for_response(updated)

    except HTTPException:
        raise
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; tracking updates can fail for expected transport/DB issues.
        logger.error(f"SNOOZE_REMINDER failed: {e}")
        raise HTTPException(status_code=500, detail="Failed to snooze reminder")


# ============================================
# SLIM APPLIED JOBS ENDPOINT
# ============================================

@router.get("/applied-jobs")
async def get_applied_job_ids(request: Request):
    """
    Return the list of job UUIDs the user has applied to.

    Sources (merged, deduped):
    1. saved_companies.applied_job_id  — reliable, written atomically with status PATCH
    2. activities.job_id where activity_type='applied' — may be incomplete if fire-and-forget failed

    Returns { "job_ids": ["uuid", ...] } — only the IDs needed for badge hydration.
    """
    from utils.db_auth import db_auth_manager
    from middleware.auth import get_current_user

    current_user = get_current_user(request)
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")

    user_id = current_user.id

    if not db_auth_manager.is_available():
        raise HTTPException(status_code=500, detail="Database not available")

    job_ids: set[str] = set()

    # Source 1: applied_job_id on saved_companies (reliable)
    try:
        sc_result = await db_auth_manager.supabase.table("saved_companies")\
            .select("applied_job_id")\
            .eq("user_id", user_id)\
            .eq("status", "applied")\
            .execute()
        for row in (sc_result.data or []):
            jid = row.get("applied_job_id")
            if jid:
                job_ids.add(str(jid))
    except Exception:
        logger.warning("applied-jobs: saved_companies query failed, falling back to activities only")

    # Source 2: activities table (catches any jobs applied before the column existed)
    try:
        act_result = await db_auth_manager.supabase.table("activities")\
            .select("job_id")\
            .eq("user_id", user_id)\
            .eq("activity_type", "applied")\
            .execute()
        for row in (act_result.data or []):
            jid = row.get("job_id")
            if jid:
                job_ids.add(str(jid))
    except Exception:
        logger.warning("applied-jobs: activities query failed")

    return {"job_ids": list(job_ids)}


# ============================================
# SUMMARY ENDPOINT
# ============================================

@router.get("/summary", response_model=TrackingSummary)
async def get_tracking_summary(request: Request):
    """
    Get a summary of user's tracking activity for the dashboard.
    Includes counts, recent activities, and upcoming reminders.
    """
    try:
        current_user = get_current_user(request)
        if not current_user:
            raise HTTPException(status_code=401, detail="Authentication required")

        user_id = current_user.id
        logger.info(f"GET_TRACKING_SUMMARY: user={current_user.id[:8]}")

        from utils.db_auth import db_auth_manager

        if not db_auth_manager.is_available():
            raise HTTPException(status_code=503, detail="Database unavailable")

        # Get saved companies count and status breakdown
        companies_result = await db_auth_manager.supabase.table("saved_companies").select("status").eq("user_id", user_id).execute()
        companies = companies_result.data or []

        companies_by_status = {}
        for c in companies:
            status = c.get("status", "interested")
            companies_by_status[status] = companies_by_status.get(status, 0) + 1

        # Get recent activities (last 10)
        activities_result = await db_auth_manager.supabase.table("activities").select("*").eq("user_id", user_id).order("created_at", desc=True).limit(10).execute()
        recent_rows = activities_result.data or []

        # Build company name lookup for rows that don't have it in metadata
        summary_company_ids = list({
            str(a["company_id"])
            for a in recent_rows
            if a.get("company_id") and not (a.get("metadata") or {}).get("company_name")
        })
        summary_company_lookup = {}
        if summary_company_ids:
            summary_saved = await db_auth_manager.supabase.table("saved_companies") \
                .select("company_id, company_data") \
                .in_("company_id", summary_company_ids) \
                .eq("user_id", user_id) \
                .execute()
            for row in (summary_saved.data or []):
                cid = str(row.get("company_id") or "")
                name = (row.get("company_data") or {}).get("name", "")
                if cid and name:
                    summary_company_lookup[cid] = {"name": name}

        recent_activities = [format_activity_for_response(a, summary_company_lookup) for a in recent_rows]

        # Get activity count for this week
        week_ago = (datetime.now(timezone.utc) - timedelta(days=7)).isoformat()
        week_activities_result = await db_auth_manager.supabase.table("activities").select("id").eq("user_id", user_id).gte("created_at", week_ago).execute()
        activities_this_week = len(week_activities_result.data) if week_activities_result.data else 0

        # Get total activities
        all_activities_result = await db_auth_manager.supabase.table("activities").select("id").eq("user_id", user_id).execute()
        total_activities = len(all_activities_result.data) if all_activities_result.data else 0

        # Get application count
        applications_result = await db_auth_manager.supabase.table("activities").select("id").eq("user_id", user_id).eq("activity_type", "applied").execute()
        applications_submitted = len(applications_result.data) if applications_result.data else 0

        # Get email sent / opened counts (from activities — source of truth for user-initiated emails)
        email_sent_result = await db_auth_manager.supabase.table("activities").select("id").eq("user_id", user_id).eq("activity_type", "email_sent").execute()
        emails_sent_count = len(email_sent_result.data) if email_sent_result.data else 0

        email_opened_result = await db_auth_manager.supabase.table("activities").select("id").eq("user_id", user_id).eq("activity_type", "email_opened").execute()
        emails_opened_count = len(email_opened_result.data) if email_opened_result.data else 0

        email_open_rate = (emails_opened_count / emails_sent_count) if emails_sent_count > 0 else None

        # Get pending reminders
        reminders_result = await db_auth_manager.supabase.table("reminders").select("*").eq("user_id", user_id).in_("status", ["pending", "snoozed"]).order("due_at", desc=False).limit(5).execute()
        upcoming_reminders = [format_reminder_for_response(r) for r in (reminders_result.data or [])]

        pending_count = sum(1 for r in upcoming_reminders if r.status == ReminderStatus.PENDING)
        overdue_count = sum(1 for r in upcoming_reminders if r.is_overdue)

        logger.info(
            f"   - Summary: {len(companies)} companies, {total_activities} activities, "
            f"{pending_count} pending reminders"
        )

        return TrackingSummary(
            total_companies_saved=len(companies),
            companies_by_status=companies_by_status,
            total_activities=total_activities,
            recent_activities=recent_activities,
            pending_reminders=pending_count,
            overdue_reminders=overdue_count,
            upcoming_reminders=upcoming_reminders,
            activities_this_week=activities_this_week,
            emails_sent=emails_sent_count,
            applications_submitted=applications_submitted,
            companies_contacted=companies_by_status.get("contacted", 0),
            emails_opened=emails_opened_count,
            email_open_rate=email_open_rate,
        )

    except HTTPException:
        raise
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; summary reads can fail for expected transport/DB issues.
        logger.error(f"GET_TRACKING_SUMMARY failed: {e}")
        raise HTTPException(status_code=500, detail="Failed to get tracking summary")
