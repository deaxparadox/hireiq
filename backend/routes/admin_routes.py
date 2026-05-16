# backend/routes/admin_routes.py
"""
Administrative endpoints for user management, audit logs, system monitoring,
metrics, and debug. Extracted from main.py for better separation of concerns.
"""

from collections import defaultdict
from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from typing import Any, Dict, Optional
import json
import logging
import os

import httpx
from postgrest.exceptions import APIError as PostgrestAPIError

from config.settings import settings
from middleware.auth import get_current_user, AuthenticatedUser
from models.api_response import ApiListResponse
from utils.db_auth import is_database_available
from utils.audit_log import log_audit_event, get_audit_events

logger = logging.getLogger(__name__)

# Create router with admin prefix
router = APIRouter(tags=["admin"])


class AdminResult(BaseModel):
    """Generic envelope for /admin/* endpoints.

    Admin responses are consumed by ops humans + the future ops UI, not
    by a hot-path typed client. Rather than ship 11 nearly-identical
    Pydantic shapes for the same `{success, data, ...}` pattern, one
    permissive envelope documents the contract surface (success/message
    are conventional) and `extra='allow'` keeps each endpoint's
    additional fields visible in the OpenAPI doc.

    Per-endpoint shape lives in each handler's docstring + `return {…}`.
    """

    class Config:
        extra = "allow"

    success: Optional[bool] = None
    message: Optional[str] = None
    data: Optional[Any] = None


async def _get_current_user_role(request: Request) -> tuple:
    """Returns (current_user, role). Raises HTTPException if not authenticated."""
    current_user = get_current_user(request)
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")
    try:
        # TD1-4: Reuse shared service-role Supabase client (avoid per-request AsyncClient).
        from utils.db_auth import get_shared_supabase_service_role
        admin_client, err = await get_shared_supabase_service_role()
        if not admin_client:
            raise HTTPException(status_code=500, detail=err or "Service key not configured")
        user_data = await admin_client.auth.admin.get_user_by_id(current_user.id)
        role = (user_data.user.app_metadata or {}).get("role", "user") if user_data.user else "user"
        return current_user, role
    except HTTPException:
        raise
    except Exception as e:
        # gotrue raises AuthApiError("User not found") for orphan JWTs (sub
        # UUID present in token but no row in auth.users), and various other
        # transport / shape errors can bubble up from the SDK. None of those
        # should leak as 500 — they're "this user has no proven admin role"
        # which the caller must treat as plain `user`. require_admin then
        # returns 403, not 500. The catch is broad on purpose: failing
        # closed (returning role="user") is the safe default.
        logger.warning("Failed to resolve role for user=%s: %s", current_user.id[:8], e)
        return current_user, "user"


async def require_admin(request: Request) -> AuthenticatedUser:
    """Require authenticated admin. Raises 401/403 if not. Returns current_user.

    Previously bypassed the role check when settings.debug was true — every
    user got admin in dev. Removed: even in DEBUG, you must have role=admin
    on your account (set it via SQL once during local setup). Auto-grant in
    DEBUG is too easy to leak to prod where the JWT bypass is also active.
    """
    current_user, role = await _get_current_user_role(request)
    if role != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    return current_user


# ============================================
# REQUEST MODELS
# ============================================

class SetRoleRequest(BaseModel):
    """Request model for setting user role"""
    target_user_id: str = Field(..., description="User ID to update")
    role: str = Field(..., description="Role to set (user or admin)")


# ============================================
# ADMINISTRATIVE AND DEBUG ENDPOINTS
# ============================================

@router.get("/admin/migration-status", response_model=AdminResult)
async def get_migration_status(
    request: Request,
    _admin: AuthenticatedUser = Depends(require_admin),
):
    """Get database migration status (admin + debug mode only)"""
    if not settings.debug:
        raise HTTPException(status_code=404, detail="Not found")

    try:
        logger.info(f"🔧 MIGRATION_STATUS: Debug query")

        from utils.db_auth import db_auth_manager
        status = await db_auth_manager.get_migration_status()

        return {
            "migration_status": status,
            "database_available": is_database_available(),
            "debug_mode": True
        }

    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; migration status can fail for expected transport/DB issues.
        logger.exception("MIGRATION_STATUS FAILED")
        raise HTTPException(status_code=500, detail="Failed to get status")


@router.get("/admin/deprecation-report", response_model=AdminResult)
async def get_deprecation_report_endpoint(
    request: Request,
    _admin: AuthenticatedUser = Depends(require_admin),
):
    """
    Get report of deprecated state access patterns (admin + debug mode only).

    This endpoint exposes the deprecation tracker from core/search_context.py,
    showing which files are still using legacy state access patterns and need
    migration to the new SearchContext API.

    Use this to:
    - Identify files that need migration
    - Track migration progress
    - Prioritize refactoring work based on access frequency

    Returns:
        - started_at: When tracking began
        - total_accesses: Total deprecated access count
        - unique_locations: Number of unique code locations
        - by_location: Counts per file:line:type
        - files_needing_migration: List of files to update
    """
    if not settings.debug:
        raise HTTPException(status_code=404, detail="Not found")

    try:
        from core.search_context import get_deprecation_report
        report = get_deprecation_report()

        logger.info(f"📊 DEPRECATION_REPORT: {report['total_accesses']} total accesses, "
                   f"{report['unique_locations']} unique locations")

        return {
            "deprecation_report": report,
            "migration_status": "phase_1_monitoring",
            "debug_mode": True
        }
    except (ImportError, AttributeError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; deprecation report is best-effort and can fail for expected dependency/shape issues.
        logger.exception("DEPRECATION_REPORT FAILED")
        raise HTTPException(status_code=500, detail="Failed to get report")


@router.post("/admin/set-role", response_model=AdminResult)
async def set_user_role(role_request: SetRoleRequest, request: Request):
    """
    Set a user's role in app_metadata (admin only)
    This uses Supabase Admin API with service role key
    """
    current_user = await require_admin(request)
    try:
        # TD1-4: Reuse shared service-role Supabase client (avoid per-request AsyncClient).
        from utils.db_auth import get_shared_supabase_service_role
        admin_client, err = await get_shared_supabase_service_role()
        if not admin_client:
            raise HTTPException(status_code=500, detail=err or "Service key not configured")
        if role_request.role not in ["user", "admin"]:
            raise HTTPException(status_code=400, detail="Role must be 'user' or 'admin'")
        logger.info("🔐 ADMIN: Setting role '%s' for user %s", role_request.role, role_request.target_user_id)
        result = await admin_client.auth.admin.update_user_by_id(
            role_request.target_user_id,
            {"app_metadata": {"role": role_request.role}}
        )
        if result.user:
            log_audit_event(
                action="SET_USER_ROLE",
                actor_id=current_user.id,
                actor_email=current_user.email,
                target_type="user",
                target_id=role_request.target_user_id,
                details={"new_role": role_request.role},
                ip_address=request.client.host if request.client else None,
            )
            return {
                "success": True,
                "user_id": role_request.target_user_id,
                "role": role_request.role,
                "message": f"Role set to '{role_request.role}' successfully"
            }
        raise HTTPException(status_code=500, detail="Failed to update user role")
    except HTTPException:
        raise
    except (ImportError, AttributeError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; role updates can fail for expected dependency/transport issues.
        logger.error("❌ ADMIN SET_ROLE FAILED: %s", str(e))
        raise HTTPException(status_code=500, detail="Failed to set role")


# ============================================
# ADMIN USER MANAGEMENT ENDPOINTS
# ============================================

@router.get("/admin/users", response_model=AdminResult)
async def get_all_users(
    request: Request,
    page: int = Query(1, ge=1, description="1-based page number for pagination."),
    per_page: int = Query(50, ge=1, le=200, description="Rows per page (1-200)."),
):
    """
    Get all users with their roles (admin only).
    Returns user list with email, role, last sign in, etc.

    Audit E4: paginated. The Supabase admin SDK takes 1-based page + per_page,
    so we expose those directly. The response `count` is the size of the
    returned page (not the global total — gotrue does not return a total in
    the SDK response); clients page forward until they get less than per_page.
    """
    current_user = await require_admin(request)
    try:
        # TD1-4: Reuse shared service-role Supabase client (avoid per-request AsyncClient).
        from utils.db_auth import get_shared_supabase_service_role
        admin_client, err = await get_shared_supabase_service_role()
        if not admin_client:
            raise HTTPException(status_code=500, detail=err or "Service key not configured")
        users_response = await admin_client.auth.admin.list_users(page=page, per_page=per_page)

        users = []
        for user in users_response:
            users.append({
                "id": user.id,
                "email": user.email,
                "role": user.app_metadata.get('role', 'user') if user.app_metadata else 'user',
                "created_at": user.created_at,
                "last_sign_in_at": user.last_sign_in_at,
                "email_confirmed_at": user.email_confirmed_at,
                "is_current_user": user.id == current_user.id
            })

        logger.info(
            "ADMIN: Listed users page=%d per_page=%d returned=%d",
            page, per_page, len(users),
        )
        # TD1-7: Standardize list endpoints to {data, count}.
        return ApiListResponse(data=users, count=len(users))

    except HTTPException:
        raise
    except (ImportError, AttributeError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; user listing can fail for expected dependency/transport issues.
        logger.exception("ADMIN GET_USERS FAILED")
        raise HTTPException(status_code=500, detail="Failed to get users")


# ============================================
# AUDIT LOGS ENDPOINTS
# ============================================

@router.get("/admin/audit-logs", response_model=AdminResult)
async def get_audit_logs(
    request: Request,
    limit: int = 50,
    offset: int = 0,
    action_filter: str = None,
    actor_filter: str = None
):
    """
    Get audit logs (admin only)
    Returns recent admin actions with filtering support
    """
    await require_admin(request)
    try:
        result = await get_audit_events(
            limit=limit,
            offset=offset,
            action_filter=action_filter,
            actor_filter=actor_filter,
        )
        # TD1-7: Standardize list endpoints to {data, count}.
        return ApiListResponse(data=result["logs"], count=int(result["total"]))
    except (RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; audit log queries can fail for expected runtime/shape issues.
        logger.error("❌ ADMIN GET_AUDIT_LOGS FAILED: %s", str(e))
        raise HTTPException(status_code=500, detail="Failed to get audit logs")


@router.get("/admin/analytics", response_model=AdminResult)
async def get_admin_analytics(request: Request):
    """
    Get platform analytics (admin only)
    Returns user statistics, activity metrics, etc.
    """
    await require_admin(request)
    try:
        from datetime import datetime, timedelta, timezone

        # TD1-4: Reuse shared service-role Supabase client (avoid per-request AsyncClient).
        from utils.db_auth import get_shared_supabase_service_role
        admin_client, err = await get_shared_supabase_service_role()
        if not admin_client:
            raise HTTPException(status_code=500, detail=err or "Service key not configured")
        users = await admin_client.auth.admin.list_users()

        # Calculate analytics
        total_users = len(users)
        seven_days_ago = datetime.now(timezone.utc) - timedelta(days=7)

        # Count admins
        admin_count = sum(
            1 for u in users
            if u.app_metadata and u.app_metadata.get('role') == 'admin'
        )

        # Count active users (last_sign_in_at is already a datetime object)
        active_users = sum(
            1 for u in users
            if u.last_sign_in_at and u.last_sign_in_at > seven_days_ago
        )

        # Count new users (created_at is already a datetime object)
        new_users = sum(
            1 for u in users
            if u.created_at and u.created_at > seven_days_ago
        )

        audit_summary = await get_audit_events(limit=5)
        logger.info("✅ ADMIN: Analytics generated")
        return {
            "success": True,
            "analytics": {
                "users": {
                    "total": total_users,
                    "admins": admin_count,
                    "regular_users": total_users - admin_count,
                    "active_last_7_days": active_users,
                    "new_last_7_days": new_users
                },
                "audit_logs": {
                    "total_events": audit_summary["total"],
                    "recent_actions": audit_summary["logs"]
                },
                "system": {
                    "debug_mode": settings.debug,
                    "database_configured": bool(settings.supabase_url and settings.supabase_key)
                }
            },
            "generated_at": datetime.now(timezone.utc).isoformat()
        }

    except HTTPException:
        raise
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; analytics can fail for expected transport/DB issues.
        logger.exception("ADMIN GET_ANALYTICS FAILED")
        raise HTTPException(status_code=500, detail="Failed to get analytics")


# ============================================
# PIPELINE FUNNEL
# ============================================

@router.get("/admin/pipeline-funnel", response_model=AdminResult)
async def get_pipeline_funnel(request: Request):
    """
    Aggregate saved_companies by status + email send/open counts.
    Single-table queries only — no joins.
    """
    await require_admin(request)

    from utils.db_auth import db_auth_manager
    if not db_auth_manager.is_available():
        raise HTTPException(status_code=503, detail="Database unavailable")

    db = db_auth_manager.supabase

    try:
        # Funnel: fetch all statuses, count in Python
        status_result = await db.table("saved_companies").select("status").execute()
        status_counts: dict = defaultdict(int)
        for row in status_result.data or []:
            s = row.get("status")
            if s:
                status_counts[s] += 1

        funnel_keys = ["saved", "interested", "contacted", "applied", "interviewing", "offer", "accepted", "rejected", "withdrawn"]
        funnel = {k: status_counts.get(k, 0) for k in funnel_keys if status_counts.get(k, 0) > 0 or k in ("saved", "contacted", "applied", "interviewing", "offer")}

        # Email metrics: sent count (outreach only)
        sent_result = await db.table("sent_emails").select("id", count="exact").neq("email_type", "digest").execute()
        sent_count = sent_result.count if sent_result.count is not None else len(sent_result.data or [])

        # Open count from email_events
        opened_result = await db.table("email_events").select("id", count="exact").eq("event_type", "opened").execute()
        opened_count = opened_result.count if opened_result.count is not None else len(opened_result.data or [])

        open_rate = round(opened_count / sent_count, 4) if sent_count > 0 else 0.0

    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError) as e:
        logger.exception("ADMIN PIPELINE_FUNNEL FAILED")
        raise HTTPException(status_code=500, detail="Failed to query funnel data")

    return {
        "funnel": funnel,
        "emails": {
            "sent": sent_count,
            "opened": opened_count,
            "open_rate": open_rate,
        },
    }


# ============================================
# ADMIN FEEDBACK ANALYTICS
# ============================================

@router.get("/admin/feedback/analytics", response_model=AdminResult)
async def get_admin_feedback_analytics(request: Request):
    """
    Platform-wide feedback analytics (admin only).
    Same logic as /api/feedback/analytics but without user_id filter.
    """
    await require_admin(request)

    from utils.db_auth import db_auth_manager
    if not db_auth_manager.is_available():
        raise HTTPException(status_code=503, detail="Database unavailable")

    try:
        result = await db_auth_manager.supabase.table("user_feedback").select("feedback_type, feedback_value").execute()
        rows = result.data or []

        total = len(rows)
        thumbs_up = sum(1 for r in rows if r.get("feedback_type") == "thumbs_up" and r.get("feedback_value"))
        thumbs_down = sum(1 for r in rows if r.get("feedback_type") == "thumbs_down" and not r.get("feedback_value"))
        positive = sum(1 for r in rows if r.get("feedback_value"))
        satisfaction_rate = round(positive / total * 100, 1) if total > 0 else 0.0

    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError) as e:
        logger.exception("ADMIN FEEDBACK_ANALYTICS FAILED")
        raise HTTPException(status_code=500, detail="Failed to retrieve feedback analytics")

    return {
        "total_feedback": total,
        "thumbs_up": thumbs_up,
        "thumbs_down": thumbs_down,
        "satisfaction_rate": satisfaction_rate,
    }


# ============================================
# GROWTH — DAILY SIGNUPS (LAST 30 DAYS)
# ============================================

@router.get("/admin/growth", response_model=AdminResult)
async def get_admin_growth(request: Request):
    """
    Daily new signup counts for the last 30 days.
    Reuses the list_users() service-role call; buckets created_at by date in Python.
    """
    await require_admin(request)

    try:
        from utils.db_auth import get_shared_supabase_service_role
        admin_client, err = await get_shared_supabase_service_role()
        if not admin_client:
            raise HTTPException(status_code=500, detail=err or "Service key not configured")

        users = await admin_client.auth.admin.list_users()
    except HTTPException:
        raise
    except (ImportError, AttributeError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        logger.exception("ADMIN GROWTH list_users FAILED")
        raise HTTPException(status_code=500, detail="Failed to fetch users")

    cutoff = datetime.now(timezone.utc) - timedelta(days=30)
    daily: dict = defaultdict(int)

    for user in users:
        created = user.created_at
        if created and created > cutoff:
            day = created.strftime("%Y-%m-%d")
            daily[day] += 1

    # Fill all 30 days, even zeros, so frontend can render a complete chart
    all_days = []
    for offset in range(30):
        day = (cutoff + timedelta(days=offset + 1)).strftime("%Y-%m-%d")
        all_days.append({"date": day, "count": daily.get(day, 0)})

    total_last_30 = sum(d["count"] for d in all_days)

    return {
        "daily_signups": all_days,
        "total_last_30_days": total_last_30,
    }


# ============================================
# TEST/DEBUG ENDPOINTS
# ============================================

@router.get("/test/db-connection", response_model=AdminResult)
async def test_db_connection(request: Request):
    """Test database connection and operations. Debug mode only."""
    # SEC-6: Restrict to debug mode and require admin auth
    if not settings.debug:
        raise HTTPException(status_code=404, detail="Debug endpoints disabled")
    await require_admin(request)

    try:
        logger.info(f"🧪 DB_CONNECTION_TEST: Starting comprehensive test")

        from utils.db_auth import db_auth_manager

        # Test basic availability
        if not db_auth_manager.is_available():
            return {
                "status": "failed",
                "error": "Database not available",
                "configuration": {
                    "supabase_configured": bool(settings.supabase_url and settings.supabase_key),
                    "supabase_url_preview": settings.supabase_url[:30] + "..." if settings.supabase_url else None
                }
            }

        # Test migration status query
        status = await db_auth_manager.get_migration_status()

        return {
            "status": "success",
            "database_available": True,
            "configuration": {
                "supabase_url_preview": settings.supabase_url[:30] + "..." if settings.supabase_url else None,
                "supabase_configured": bool(settings.supabase_url and settings.supabase_key)
            },
            "migration_status": status,
            "test_results": {
                "client_initialized": True,
                "migration_query_successful": bool(status),
                "tables_detected": len([k for k in status.keys() if not k.startswith('error')]) if isinstance(status, dict) else 0
            }
        }

    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; DB connection tests can fail for expected transport/DB issues.
        # SEC-6: Remove traceback from response (security - no stack traces to clients)
        logger.error(f"❌ DB_CONNECTION_TEST FAILED: {str(e)}")
        return {
            "status": "failed",
            "error": "Database connection test failed",  # Generic message
            "database_available": False,
        }


# ============================================
# METRICS & DEBUG (moved from main.py for slimmer main)
# ============================================

@router.get("/debug/context/{thread_id}", response_model=AdminResult)
async def debug_get_context(
    thread_id: str,
    _admin: AuthenticatedUser = Depends(require_admin),
):
    """Debug endpoint to get conversation context. Admin + debug mode only.

    Conversation state can include extracted profile fields and chat history;
    require_admin enforces role=admin so a leaked DEBUG=true doesn't expose
    every user's chat history to every authenticated user.
    """
    if not settings.debug:
        raise HTTPException(status_code=404, detail="Debug endpoints disabled")
    try:
        from graph.workflow.graph import get_enhanced_workflow
        workflow = await get_enhanced_workflow()
        checkpointer = workflow.checkpointer
        if checkpointer:
            config = {"configurable": {"thread_id": thread_id}}
            state_snapshot = await checkpointer.aget(config)
            if state_snapshot and state_snapshot.values:
                state = state_snapshot.values
                return {
                    "thread_id": thread_id,
                    "conversation_context": state.get("conversation_context", {}),
                    "active_context": state.get("active_context", {}),
                    "current_search": state.get("conversation_context", {}).get("current_search", {}),
                    "shown_companies": state.get("conversation_context", {}).get("shown_companies", []),
                    "turn_count": state.get("conversation_context", {}).get("turn_count", 0),
                    "timestamp": datetime.now(timezone.utc).isoformat()
                }
        return {
            "thread_id": thread_id,
            "conversation_context": {},
            "active_context": {},
            "current_search": {},
            "shown_companies": [],
            "turn_count": 0,
            "error": "No conversation state found for this thread",
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
    except (httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; debug context fetch can fail for expected transport/state issues.
        return {
            "thread_id": thread_id,
            "error": "Failed to retrieve context",
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
