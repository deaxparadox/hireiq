# backend/routes/admin_routes.py
"""
Administrative endpoints for user management, audit logs, and system monitoring.
Extracted from main.py for better separation of concerns.
"""

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field
from typing import Optional
import logging

from config.settings import settings
from middleware.auth import get_current_user
from utils.db_auth import is_database_available

logger = logging.getLogger(__name__)

# Create router with admin prefix
router = APIRouter(tags=["admin"])

# ============================================
# AUDIT LOGS SYSTEM
# ============================================

# In-memory audit log storage (in production, use database)
audit_logs = []

def log_audit_event(
    action: str,
    actor_id: str,
    actor_email: str,
    target_type: str,
    target_id: str = None,
    details: dict = None,
    ip_address: str = None
):
    """Log an audit event"""
    from datetime import datetime

    event = {
        "id": str(len(audit_logs) + 1),
        "timestamp": datetime.utcnow().isoformat(),
        "action": action,
        "actor": {
            "id": actor_id,
            "email": actor_email
        },
        "target": {
            "type": target_type,
            "id": target_id
        },
        "details": details or {},
        "ip_address": ip_address
    }

    audit_logs.insert(0, event)  # Insert at beginning (newest first)

    # Keep only last 1000 events in memory
    if len(audit_logs) > 1000:
        audit_logs.pop()

    logger.info(f"📋 AUDIT: {action} by {actor_email} on {target_type}")
    return event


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

@router.get("/admin/migration-status")
async def get_migration_status(request: Request):
    """Get database migration status (debug mode only)"""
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

    except Exception as e:
        logger.error(f"❌ MIGRATION_STATUS FAILED: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to get status: {str(e)}")


@router.get("/admin/deprecation-report")
async def get_deprecation_report_endpoint(request: Request):
    """
    Get report of deprecated state access patterns (debug mode only).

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
    except Exception as e:
        logger.error(f"❌ DEPRECATION_REPORT FAILED: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to get report: {str(e)}")


@router.post("/admin/set-role")
async def set_user_role(role_request: SetRoleRequest, request: Request):
    """
    Set a user's role in app_metadata (admin only)
    This uses Supabase Admin API with service role key
    """
    # Only allow in debug mode or when called by an admin
    current_user = get_current_user(request)

    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")

    # Check if current user is admin (using service key to verify)
    try:
        from supabase import create_client

        if not settings.supabase_service_key:
            raise HTTPException(status_code=500, detail="Service key not configured")

        # Create admin client with service role key
        admin_client = create_client(settings.supabase_url, settings.supabase_service_key)

        # Get current user's role from app_metadata
        current_user_data = admin_client.auth.admin.get_user_by_id(current_user.id)
        current_user_role = current_user_data.user.app_metadata.get('role', 'user') if current_user_data.user else 'user'

        # Only admins can set roles (or first user in debug mode)
        if current_user_role != 'admin' and not settings.debug:
            raise HTTPException(status_code=403, detail="Only admins can set user roles")

        # Validate role
        if role_request.role not in ['user', 'admin']:
            raise HTTPException(status_code=400, detail="Role must be 'user' or 'admin'")

        # Update target user's app_metadata with role
        logger.info(f"🔐 ADMIN: Setting role '{role_request.role}' for user {role_request.target_user_id}")

        result = admin_client.auth.admin.update_user_by_id(
            role_request.target_user_id,
            {"app_metadata": {"role": role_request.role}}
        )

        if result.user:
            logger.info(f"✅ ADMIN: Role updated successfully")

            # Log audit event for role change
            log_audit_event(
                action="SET_USER_ROLE",
                actor_id=current_user.id,
                actor_email=current_user.email,
                target_type="user",
                target_id=role_request.target_user_id,
                details={"new_role": role_request.role},
                ip_address=request.client.host if request.client else None
            )

            return {
                "success": True,
                "user_id": role_request.target_user_id,
                "role": role_request.role,
                "message": f"Role set to '{role_request.role}' successfully"
            }
        else:
            raise HTTPException(status_code=500, detail="Failed to update user role")

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ ADMIN SET_ROLE FAILED: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to set role: {str(e)}")


# ============================================
# ADMIN USER MANAGEMENT ENDPOINTS
# ============================================

@router.get("/admin/users")
async def get_all_users(request: Request):
    """
    Get all users with their roles (admin only)
    Returns user list with email, role, last sign in, etc.
    """
    current_user = get_current_user(request)

    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")

    try:
        from supabase import create_client

        if not settings.supabase_service_key:
            raise HTTPException(status_code=500, detail="Service key not configured")

        # Create admin client with service role key
        admin_client = create_client(settings.supabase_url, settings.supabase_service_key)

        # Verify current user is admin
        current_user_data = admin_client.auth.admin.get_user_by_id(current_user.id)
        current_user_role = current_user_data.user.app_metadata.get('role', 'user') if current_user_data.user else 'user'

        if current_user_role != 'admin' and not settings.debug:
            raise HTTPException(status_code=403, detail="Admin access required")

        # Get all users using Supabase Admin API
        users_response = admin_client.auth.admin.list_users()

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

        logger.info(f"✅ ADMIN: Listed {len(users)} users")
        return {
            "success": True,
            "users": users,
            "total": len(users)
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ ADMIN GET_USERS FAILED: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to get users: {str(e)}")


# ============================================
# AUDIT LOGS ENDPOINTS
# ============================================

@router.get("/admin/audit-logs")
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
    current_user = get_current_user(request)

    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")

    try:
        from supabase import create_client

        if not settings.supabase_service_key:
            raise HTTPException(status_code=500, detail="Service key not configured")

        # Create admin client with service role key
        admin_client = create_client(settings.supabase_url, settings.supabase_service_key)

        # Verify current user is admin
        current_user_data = admin_client.auth.admin.get_user_by_id(current_user.id)
        current_user_role = current_user_data.user.app_metadata.get('role', 'user') if current_user_data.user else 'user'

        if current_user_role != 'admin' and not settings.debug:
            raise HTTPException(status_code=403, detail="Admin access required")

        # Filter logs
        filtered_logs = audit_logs.copy()

        if action_filter:
            filtered_logs = [log for log in filtered_logs if action_filter.lower() in log['action'].lower()]

        if actor_filter:
            filtered_logs = [log for log in filtered_logs if actor_filter.lower() in log['actor']['email'].lower()]

        # Paginate
        total = len(filtered_logs)
        paginated_logs = filtered_logs[offset:offset + limit]

        return {
            "success": True,
            "logs": paginated_logs,
            "total": total,
            "limit": limit,
            "offset": offset
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ ADMIN GET_AUDIT_LOGS FAILED: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to get audit logs: {str(e)}")


@router.get("/admin/analytics")
async def get_admin_analytics(request: Request):
    """
    Get platform analytics (admin only)
    Returns user statistics, activity metrics, etc.
    """
    current_user = get_current_user(request)

    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")

    try:
        from supabase import create_client
        from datetime import datetime, timedelta, timezone

        if not settings.supabase_service_key:
            raise HTTPException(status_code=500, detail="Service key not configured")

        # Create admin client with service role key
        admin_client = create_client(settings.supabase_url, settings.supabase_service_key)

        # Verify current user is admin
        current_user_data = admin_client.auth.admin.get_user_by_id(current_user.id)
        current_user_role = current_user_data.user.app_metadata.get('role', 'user') if current_user_data.user else 'user'

        if current_user_role != 'admin' and not settings.debug:
            raise HTTPException(status_code=403, detail="Admin access required")

        # Get all users for analytics (returns list of gotrue.types.User objects)
        users = admin_client.auth.admin.list_users()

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

        logger.info(f"✅ ADMIN: Analytics generated")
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
                    "total_events": len(audit_logs),
                    "recent_actions": audit_logs[:5] if audit_logs else []
                },
                "system": {
                    "debug_mode": settings.debug,
                    "database_configured": bool(settings.supabase_url and settings.supabase_key)
                }
            },
            "generated_at": datetime.utcnow().isoformat()
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ ADMIN GET_ANALYTICS FAILED: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to get analytics: {str(e)}")


# ============================================
# TEST/DEBUG ENDPOINTS
# ============================================

@router.get("/test/db-connection")
async def test_db_connection():
    """Test database connection and operations"""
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

    except Exception as e:
        logger.error(f"❌ DB_CONNECTION_TEST FAILED: {str(e)}")
        import traceback
        return {
            "status": "failed",
            "error": str(e),
            "database_available": False,
            "traceback": traceback.format_exc()
        }
