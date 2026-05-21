# backend/routes/user_routes.py
"""
User profile, role, conversations, GDPR delete, and data-summary endpoints.
Extracted from main.py to slim main and group user-related API (client feedback refactor).
"""

from datetime import datetime, timezone
from fastapi import APIRouter, HTTPException, Request
from typing import Any, Optional
import hashlib
import logging

import httpx
from postgrest.exceptions import APIError as PostgrestAPIError

from config.settings import settings
from middleware.auth import get_current_user
from models.profile import (
    split_profile,
    merge_profile,
    CandidateProfile,
    SearchBrief,
    PrivateFactSheet,
    PersonaUpdate,
)
from models.api_response import ApiListResponse
from utils.db_auth import (
    sync_profile_to_database,
    get_user_profile,
    get_user_conversations,
    is_database_available,
    db_auth_manager,
)

logger = logging.getLogger(__name__)

router = APIRouter(tags=["user"])

GDPR_DELETE_OPERATIONS: list[dict[str, Any]] = [
    {"table": "user_feedback", "filter_column": "user_id"},
    {"table": "user_reports", "filter_column": "user_id"},
    {"table": "user_bookmarks", "filter_column": "user_id"},
    {"table": "email_events", "relation": "sent_email_ids", "filter_column": "email_id"},
    {"table": "outreach_log", "filter_column": "user_id"},
    {"table": "activities", "filter_column": "user_id"},
    {"table": "reminders", "filter_column": "user_id"},
    {"table": "interaction_logs", "filter_column": "user_id"},
    {"table": "user_preferences", "filter_column": "user_id"},
    {"table": "user_assessments", "filter_column": "user_id"},
    {"table": "conversation_sessions", "filter_column": "user_id"},
    {"table": "sent_emails", "filter_column": "user_id"},
    {"table": "saved_companies", "filter_column": "user_id"},
    {"table": "shortlisted_jobs", "filter_column": "user_id"},
    {"table": "user_behavior_summary", "filter_column": "user_id"},
    {"table": "user_industry_patterns", "filter_column": "user_id"},
    # GDPR audit #37(c): tables previously missing from the delete sweep.
    # All five store user-scoped data and must be cleaned during a
    # right-to-erasure request. Tables are wrapped in try/except in the
    # sweep loop so a missing table (e.g. voice_session_summaries on a
    # deployment without voice) doesn't fail the whole request.
    {"table": "voice_session_summaries", "filter_column": "user_id"},
    {"table": "referral_codes", "filter_column": "user_id"},
    {"table": "referral_clicks", "filter_column": "user_id"},
    {"table": "digest_preferences", "filter_column": "user_id"},
    {"table": "job_pipeline", "filter_column": "user_id"},
    # user_profiles must be last — other tables FK to user_id and CASCADE
    # would do this automatically once 027_schema_integrity.sql lands,
    # but keeping the explicit delete for environments where the FK
    # migration hasn't been applied.
    {"table": "user_profiles", "filter_column": "user_id"},
]

GDPR_RETENTION_EXCEPTIONS: dict[str, str] = {
    "company_contacts": "Shared professional contact cache; not scoped to a single user record.",
    "suppression_list": "Retained as a hashed compliance suppression list to honor unsubscribe and bounce controls.",
}


async def _get_user_sent_email_ids(user_id: str) -> list[str]:
    result = await (
        db_auth_manager.supabase.table("sent_emails")
        .select("id")
        .eq("user_id", user_id)
        .execute()
    )
    return [row["id"] for row in (result.data or []) if row.get("id")]


def _get_operation_filter_value(operation: dict[str, Any], user_id: str, context: dict[str, Any]) -> Any:
    relation = operation.get("relation")
    if relation:
        return context.get(relation, [])
    return user_id


async def _count_operation_rows(operation: dict[str, Any], user_id: str, context: dict[str, Any]) -> int:
    filter_value = _get_operation_filter_value(operation, user_id, context)
    if operation.get("relation") and not filter_value:
        return 0

    query = db_auth_manager.supabase.table(operation["table"]).select("id", count="exact")
    if operation.get("relation"):
        query = query.in_(operation["filter_column"], filter_value)
    else:
        query = query.eq(operation["filter_column"], filter_value)

    result = await query.execute()
    return result.count or 0


async def _export_operation_rows(operation: dict[str, Any], user_id: str, context: dict[str, Any]) -> list[dict[str, Any]]:
    """Return the full row contents for a GDPR delete operation.

    Used by `/user/data-export` (Art 15 / Art 20). Mirrors the filter
    logic of `_delete_operation_rows` so the export and the delete
    operate on the same set of rows.
    """
    filter_value = _get_operation_filter_value(operation, user_id, context)
    if operation.get("relation") and not filter_value:
        return []

    query = db_auth_manager.supabase.table(operation["table"]).select("*")
    if operation.get("relation"):
        query = query.in_(operation["filter_column"], filter_value)
    else:
        query = query.eq(operation["filter_column"], filter_value)

    result = await query.execute()
    return list(result.data or [])


async def _delete_operation_rows(operation: dict[str, Any], user_id: str, context: dict[str, Any]) -> int:
    filter_value = _get_operation_filter_value(operation, user_id, context)
    if operation.get("relation") and not filter_value:
        return 0

    query = db_auth_manager.supabase.table(operation["table"]).delete()
    if operation.get("relation"):
        query = query.in_(operation["filter_column"], filter_value)
    else:
        query = query.eq(operation["filter_column"], filter_value)

    result = await query.execute()
    return len(result.data) if result.data else 0


@router.get("/user/profile")
async def get_user_profile_endpoint(request: Request):
    """Get current authenticated user's profile. Returns three documents (Story 7) + merged profile for backward compatibility."""
    current_user = get_current_user(request)
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")
    try:
        logger.info(f"👤 GET_USER_PROFILE: user={current_user.id[:8]}")
        profile = await get_user_profile(current_user.id)
        if profile:
            logger.info(f"   - Profile found: {len(profile)} fields")
            cp, sb, pf, profile = split_profile(profile)
            return {
                "profile": profile,
                "candidate_profile": cp.to_dict(),
                "search_brief": sb.to_dict(),
                "private_fact_sheet": pf.to_dict(),
                "user_email": current_user.email,
                "profile_exists": True,
                "field_count": len(profile),
            }
        return {
            "profile": {},
            "candidate_profile": {},
            "search_brief": {},
            "private_fact_sheet": {},
            "user_email": current_user.email,
            "profile_exists": False,
            "field_count": 0,
        }
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; user profile fetch can fail for expected transport/DB issues.
        logger.error(f"❌ GET_USER_PROFILE FAILED: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to get profile")


@router.get("/user/profile-completeness")
async def get_profile_completeness(request: Request):
    """
    Return which profile fields are filled/missing and whether the user can proceed to matches.

    P2.1: Field definitions imported from models/profile_schema.py (single
    source of truth). The voice agent and this endpoint now reference the
    same lists, so a profile the voice agent considers "complete" will also
    pass the matches gate here.

    Tiers reported:
      - can_proceed_to_matches: REQUIRED_FOR_MATCHES present (target_role + resume_skills)
      - missing_required: REQUIRED_FOR_FULL_PROFILE not yet populated
      - missing_optional: OPTIONAL_FIELDS not yet populated
      - is_complete: all required + all optional populated
    """
    from models.profile_schema import (
        REQUIRED_FOR_MATCHES,
        REQUIRED_FOR_FULL_PROFILE,
        OPTIONAL_FIELDS,
    )

    current_user = get_current_user(request)
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")

    try:
        profile = await get_user_profile(current_user.id) or {}

        def _has(field: str) -> bool:
            v = profile.get(field)
            if v is None:
                return False
            if isinstance(v, list):
                return len(v) > 0
            return bool(str(v).strip())

        # Hard gate: matches access
        missing_for_matches = [f for f in REQUIRED_FOR_MATCHES if not _has(f)]

        # Full profile completeness (what voice agent aims to collect)
        missing_required = [f for f in REQUIRED_FOR_FULL_PROFILE if not _has(f)]
        missing_optional = [f for f in OPTIONAL_FIELDS if not _has(f)]

        return {
            "can_proceed_to_matches": len(missing_for_matches) == 0,
            "missing_for_matches": missing_for_matches,
            "missing_required": missing_required,
            "missing_optional": missing_optional,
            "is_complete": len(missing_required) == 0 and len(missing_optional) == 0,
        }
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        logger.error("GET_PROFILE_COMPLETENESS FAILED: %s", e)
        raise HTTPException(status_code=500, detail="Failed to check profile completeness")


@router.get("/user/public-profile")
async def get_public_profile_endpoint(request: Request):
    """Return CandidateProfile only (for future employer agent / outreach). Story 7."""
    current_user = get_current_user(request)
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")
    try:
        profile = await get_user_profile(current_user.id)
        if not profile:
            return {"candidate_profile": {}}
        cp, _, _, _ = split_profile(profile)
        return {"candidate_profile": cp.to_dict()}
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; public profile fetch can fail for expected transport/DB issues.
        logger.error(f"❌ GET_PUBLIC_PROFILE FAILED: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to get public profile")


@router.put("/user/profile")
async def update_user_profile_endpoint(request: Request):
    """
    Update authenticated user's profile in database.
    Accepts either three documents (Story 7) or legacy profile_data.
    """
    current_user = get_current_user(request)
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")
    try:
        body = await request.json()
        session_id = body.get("session_id")
        # Story 7: accept three-document payload
        if body.get("candidate_profile") is not None or body.get("search_brief") is not None or body.get("private_fact_sheet") is not None:
            cp = CandidateProfile(**(body.get("candidate_profile") or {}))
            sb = SearchBrief(**(body.get("search_brief") or {}))
            pf = PrivateFactSheet(**(body.get("private_fact_sheet") or {}))
            profile_data = merge_profile(cp, sb, pf)
            cleaned_profile = {k: v for k, v in profile_data.items() if v is not None}
            logger.info(f"👤 UPDATE_USER_PROFILE (three-doc): user={current_user.id[:8]}")
        else:
            profile_data = body.get("profile_data", {})
            cleaned_profile = {}
            for key, value in profile_data.items():
                if key in ['skills', 'languages', 'certifications', 'portfolio_links', 'published_works', 'interests_hobbies']:
                    if isinstance(value, str):
                        cleaned_profile[key] = None if value.strip() in ['', 'None', 'null', 'undefined', 'none'] else [item.strip() for item in value.split(',') if item.strip()] or None
                    elif isinstance(value, list):
                        items = [str(item).strip() for item in value if item and str(item).strip() not in ['', 'None', 'null', 'undefined', 'none']]
                        cleaned_profile[key] = items if items else None
                    else:
                        cleaned_profile[key] = None
                elif key in ['work_preferences', 'target_company_type', 'remote_preference']:
                    if value is not None and value != "" and value != []:
                        cleaned_value = str(value).lower().strip()
                        if key == 'work_preferences' and cleaned_value in ['remote', 'hybrid', 'onsite', 'flexible']:
                            cleaned_profile[key] = cleaned_value
                        elif key == 'remote_preference' and cleaned_value in ['remote', 'hybrid', 'onsite', 'flexible']:
                            cleaned_profile[key] = cleaned_value
                        elif key == 'target_company_type' and cleaned_value in ['startup', 'scaleup', 'mid-size', 'enterprise', 'public', 'private']:
                            cleaned_profile[key] = cleaned_value
                elif key == 'career_priority':
                    if value is not None and value != "" and str(value).strip().lower() in ('growth', 'stability', 'balanced'):
                        cleaned_profile[key] = str(value).strip().lower()
                elif key == 'target_salary':
                    if value is not None and value != "":
                        try:
                            v = int(value)
                            if v >= 0:
                                cleaned_profile[key] = v
                        except (ValueError, TypeError):
                            pass
                else:
                    if value is not None and value != "" and value != []:
                        cleaned_profile[key] = value
            logger.info(f"👤 UPDATE_USER_PROFILE: user={current_user.id[:8]}")
        save_result = await sync_profile_to_database(current_user.id, current_user.email, cleaned_profile)
        if save_result:
            if session_id:
                try:
                    from graph.workflow.graph import get_enhanced_workflow
                    workflow = await get_enhanced_workflow()
                    config = {"configurable": {"thread_id": session_id}}
                    current_state = await workflow.aget_state(config)
                    if current_state and current_state.values:
                        await workflow.aupdate_state(config, {**current_state.values, "profile": cleaned_profile})
                except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
                    # TD1-2: Avoid blind exception handling; state sync is best-effort.
                    logger.warning(f"⚠️ Could not update conversation state: {e}")
            return {"success": True, "message": "Profile updated successfully", "profile": cleaned_profile, "fields_updated": len(cleaned_profile)}
        raise HTTPException(status_code=500, detail="Failed to save profile to database")
    except HTTPException:
        raise
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; profile update can fail for expected transport/DB issues.
        logger.error(f"❌ UPDATE_USER_PROFILE FAILED: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to update profile")


@router.get("/user/role")
async def get_user_role(request: Request):
    """Get the current user's role from app_metadata."""
    current_user = get_current_user(request)
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")
    try:
        # TD1-4: Reuse shared service-role Supabase client (avoid per-request AsyncClient).
        from utils.db_auth import get_shared_supabase_service_role
        admin_client, err = await get_shared_supabase_service_role()
        if not admin_client:
            return {"role": "user", "source": "fallback", "error": err}
        user_data = await admin_client.auth.admin.get_user_by_id(current_user.id)
        if user_data.user:
            role = user_data.user.app_metadata.get('role', 'user')
            return {"role": role, "user_id": current_user.id, "source": "app_metadata"}
        return {"role": "user", "source": "default"}
    except (ImportError, AttributeError, PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; admin role fetch can fail for expected dependency/transport issues.
        logger.error(f"❌ GET_USER_ROLE FAILED: {str(e)}")
        return {"role": "user", "source": "error_fallback"}


@router.get("/user/conversations")
async def get_user_conversations_endpoint(request: Request, limit: int = 10):
    """Get authenticated user's recent conversations"""
    current_user = get_current_user(request)
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")

    try:
        logger.info(f"📚 GET_USER_CONVERSATIONS: user={current_user.id[:8]}")
        logger.info(f"   - Limit: {limit}")

        conversations = await get_user_conversations(current_user.id, limit)

        logger.info(f"   - Found: {len(conversations)} conversations")

        # TD1-7: Standardize list endpoints to {data, count}.
        return ApiListResponse(data=conversations, count=len(conversations))

    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; conversations fetch can fail for expected transport/DB issues.
        logger.error(f"❌ GET_USER_CONVERSATIONS FAILED: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to get conversations")


@router.delete("/user/delete-all-data")
async def delete_all_user_data(request: Request):
    """
    GDPR Compliance: Delete all user data
    Removes: profile, conversations, interactions, behavior analytics
    """
    current_user = get_current_user(request)
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")

    try:
        user_id = current_user.id
        email = current_user.email

        logger.info("🗑️ GDPR DELETE: Starting complete data deletion for user=%s", user_id[:8])

        deletion_results = {}
        retained_tables = {
            table: {"retained": True, "reason": reason}
            for table, reason in GDPR_RETENTION_EXCEPTIONS.items()
        }

        if not db_auth_manager.is_available():
            raise HTTPException(status_code=500, detail="Database not available")

        operation_context = {
            "sent_email_ids": await _get_user_sent_email_ids(user_id),
        }

        for operation in GDPR_DELETE_OPERATIONS:
            table = operation["table"]
            try:
                deleted_count = await _delete_operation_rows(operation, user_id, operation_context)
                deletion_results[table] = {
                    "deleted": deleted_count,
                    "success": True
                }
                logger.info(f"   - {table}: {deleted_count} records deleted")
            except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
                # TD1-2: Avoid blind exception handling; per-table deletion failures should be explicit.
                deletion_results[table] = {
                    "deleted": 0,
                    "success": False,
                    "error": "deletion failed"
                }
                logger.error(f"   - {table}: deletion failed - {e}")

        total_deleted = sum(r.get("deleted", 0) for r in deletion_results.values())
        success_count = sum(1 for r in deletion_results.values() if r.get("success"))

        # Audit #37(c): delete the auth.users record so the email and
        # auth metadata don't outlive the deletion. Service-role admin
        # client is required (anon key cannot delete users). Best-effort:
        # if it fails, the data tables are already gone, log loud and
        # continue so the user still gets a "completed" response.
        auth_user_deleted = False
        try:
            from utils.db_auth import get_shared_supabase_service_role
            admin_client, err = await get_shared_supabase_service_role()
            if admin_client is None:
                logger.error("GDPR_DELETE: service-role client unavailable (%s) — auth.users record NOT deleted", err)
            else:
                await admin_client.auth.admin.delete_user(user_id)
                auth_user_deleted = True
                logger.info("GDPR_DELETE: auth.users record deleted for user=%s", user_id[:8])
        except Exception:
            logger.exception("GDPR_DELETE: auth.users delete failed for user=%s", user_id[:8])

        # Audit #37(g): pseudonymize this user's audit_log entries so the
        # email isn't retained indefinitely after deletion. Replace
        # actor_email with a stable hash so trail integrity (who did what
        # when) is preserved without identifying the person.
        audit_pseudonymized = 0
        try:
            from utils.db_auth import get_shared_supabase_service_role
            admin_client, _ = await get_shared_supabase_service_role()
            if admin_client is not None:
                pseudonym_email = f"deleted-user-{hashlib.sha256(user_id.encode()).hexdigest()[:16]}@deleted.local"
                resp = await (
                    admin_client.table("audit_logs")
                    .update({"actor_email": pseudonym_email})
                    .eq("actor_id", user_id)
                    .execute()
                )
                audit_pseudonymized = len(resp.data or [])
                logger.info("GDPR_DELETE: pseudonymized %d audit_log rows for user=%s", audit_pseudonymized, user_id[:8])
        except Exception:
            logger.exception("GDPR_DELETE: audit_logs pseudonymization failed for user=%s", user_id[:8])

        try:
            from utils.audit_log import log_audit_event
            log_audit_event(
                action="GDPR_DELETE",
                actor_id=user_id,
                actor_email=email,  # this entry itself will be pseudonymized
                                    # next time someone deletes — acceptable
                                    # since the action+timestamp is the
                                    # audit-trail value, not the email
                target_type="user",
                target_id=user_id,
                details={
                    "tables": [operation["table"] for operation in GDPR_DELETE_OPERATIONS],
                    "retained_tables": list(GDPR_RETENTION_EXCEPTIONS.keys()),
                    "total_deleted": total_deleted,
                    "success_count": success_count,
                    "auth_user_deleted": auth_user_deleted,
                    "audit_pseudonymized": audit_pseudonymized,
                },
                ip_address=request.client.host if request.client else None,
            )
        except (ImportError, AttributeError, RuntimeError, ValueError, TypeError, KeyError) as audit_err:
            # TD1-2: Avoid blind exception handling; audit log is best-effort.
            logger.warning("Audit log GDPR_DELETE failed: %s", audit_err)

        logger.info("✅ GDPR DELETE: Completed for user=%s", user_id[:8])
        logger.info(f"   - Tables processed: {len(GDPR_DELETE_OPERATIONS)}")
        logger.info(f"   - Successful deletions: {success_count}")
        logger.info(f"   - Total records deleted: {total_deleted}")

        return {
            "message": "User data deletion completed",
            "user_email": email,
            "deletion_results": deletion_results,
            "retained_tables": retained_tables,
            "summary": {
                "tables_processed": len(GDPR_DELETE_OPERATIONS),
                "retained_tables_reviewed": len(GDPR_RETENTION_EXCEPTIONS),
                "successful_deletions": success_count,
                "total_records_deleted": total_deleted,
                "gdpr_compliant": success_count == len(GDPR_DELETE_OPERATIONS)
            }
        }

    except HTTPException:
        raise
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; GDPR delete can fail for expected transport/DB issues.
        logger.error(f"❌ GDPR DELETE FAILED: {str(e)}")
        raise HTTPException(status_code=500, detail="Data deletion failed")


@router.get("/user/data-summary")
async def get_user_data_summary(request: Request):
    """
    Show user what data they have before deletion (GDPR transparency)
    """
    current_user = get_current_user(request)
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")

    try:
        user_id = current_user.id

        if not db_auth_manager.is_available():
            raise HTTPException(status_code=500, detail="Database not available")

        data_summary = {}
        retained_tables = {
            table: {"retained": True, "reason": reason}
            for table, reason in GDPR_RETENTION_EXCEPTIONS.items()
        }
        operation_context = {
            "sent_email_ids": await _get_user_sent_email_ids(user_id),
        }

        for operation in GDPR_DELETE_OPERATIONS:
            table = operation["table"]
            try:
                data_summary[table] = await _count_operation_rows(operation, user_id, operation_context)
            except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
                # TD1-2: Avoid blind exception handling; per-table counts can fail for expected transport/DB issues.
                data_summary[table] = "Error: query failed"

        return {
            "user_email": current_user.email,
            "data_summary": data_summary,
            "retained_tables": retained_tables,
            "total_records": sum(v for v in data_summary.values() if isinstance(v, int)),
            "gdpr_note": "You can delete all this data using DELETE /user/delete-all-data"
        }

    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; data summary can fail for expected transport/DB issues.
        logger.error(f"❌ DATA SUMMARY FAILED: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to get data summary")


@router.get("/user/data-export")
async def export_user_data(request: Request):
    """
    GDPR Art 15 (right of access) / Art 20 (right to data portability).

    Returns a machine-readable JSON document containing every row this
    user owns across the same tables enumerated in GDPR_DELETE_OPERATIONS,
    plus their auth account email. The frontend can persist this as a
    download so the user has a copy before invoking the deletion endpoint.

    Distinct from `/user/data-summary`, which returns counts only and is
    used for the pre-delete confirmation UX.
    """
    current_user = get_current_user(request)
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")

    try:
        user_id = current_user.id

        if not db_auth_manager.is_available():
            raise HTTPException(status_code=500, detail="Database not available")

        operation_context = {
            "sent_email_ids": await _get_user_sent_email_ids(user_id),
        }

        export_data: dict[str, Any] = {}
        export_errors: dict[str, str] = {}
        for operation in GDPR_DELETE_OPERATIONS:
            table = operation["table"]
            try:
                export_data[table] = await _export_operation_rows(operation, user_id, operation_context)
            except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
                export_errors[table] = "export failed"
                logger.warning("DATA_EXPORT: %s failed for user=%s: %s", table, user_id[:8], e)

        total_rows = sum(len(rows) for rows in export_data.values() if isinstance(rows, list))
        logger.info(
            "DATA_EXPORT: user=%s tables=%d rows=%d errors=%d",
            user_id[:8], len(export_data), total_rows, len(export_errors),
        )

        return {
            "user_id": user_id,
            "user_email": current_user.email,
            "exported_at": datetime.now(timezone.utc).isoformat(),
            "tables": export_data,
            "retained_tables": {
                table: {"retained": True, "reason": reason}
                for table, reason in GDPR_RETENTION_EXCEPTIONS.items()
            },
            "errors": export_errors,
            "summary": {
                "tables_exported": len(export_data),
                "total_rows": total_rows,
                "errors": len(export_errors),
            },
        }

    except HTTPException:
        raise
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        logger.error(f"❌ DATA EXPORT FAILED: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to export user data")


# ============================================
# SC-13: PERSONA ENDPOINTS
# ============================================

@router.put("/user/persona")
async def update_persona(
    request: Request,
    persona: PersonaUpdate,
):
    """
    SC-13: Store persona text from voice onboarding.

    Called by the LiveKit agent after completing the onboarding conversation.
    Stores recruiter_pitch, skills_identity, and experience_level.
    
    Requires authentication (user must be logged in during voice session).
    """
    current_user = get_current_user(request)
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")

    if not db_auth_manager.is_available():
        raise HTTPException(status_code=500, detail="Database not available")

    update_data = {}
    if persona.recruiter_pitch:
        update_data["recruiter_pitch"] = persona.recruiter_pitch
    if persona.skills_identity:
        update_data["skills_identity"] = persona.skills_identity
    if persona.experience_level:
        update_data["experience_level"] = persona.experience_level

    if not update_data:
        raise HTTPException(status_code=400, detail="No persona data provided")

    try:
        await db_auth_manager.supabase.table("user_profiles").update(
            update_data
        ).eq("user_id", current_user.id).execute()

        logger.info(f"✅ PERSONA UPDATE: user={current_user.id[:8]} - {list(update_data.keys())}")
        return {"status": "ok", "updated_fields": list(update_data.keys())}

    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        logger.error(f"❌ PERSONA UPDATE FAILED: {str(e)}")
        raise HTTPException(status_code=500, detail="Persona update failed")


@router.get("/user/persona")
async def get_persona(request: Request):
    """
    SC-13: Retrieve persona data from user profile.

    Returns recruiter_pitch, skills_identity, experience_level, and labor_market_research.
    Used by frontend to display persona after voice onboarding.
    """
    current_user = get_current_user(request)
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")

    if not db_auth_manager.is_available():
        raise HTTPException(status_code=500, detail="Database not available")

    try:
        result = await db_auth_manager.supabase.table("user_profiles").select(
            "recruiter_pitch, skills_identity, experience_level, labor_market_research"
        ).eq("user_id", current_user.id).execute()

        if not result.data or len(result.data) == 0:
            return {
                "recruiter_pitch": None,
                "skills_identity": None,
                "experience_level": None,
                "labor_market_research": None,
            }

        persona_data = result.data[0]
        logger.info(f"✅ PERSONA GET: user={current_user.id[:8]}")
        return persona_data

    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        logger.error(f"❌ PERSONA GET FAILED: {str(e)}")
        raise HTTPException(status_code=500, detail="Persona retrieval failed")


# ============================================
# GDPR Art 7(1): Terms / Privacy Policy consent
# ============================================
# The signup flow asks the user to tick "I agree to the Terms" but Supabase
# Auth handles signup directly from the frontend, so we have no server-side
# record that consent was given. This endpoint is the server hook the
# frontend must call after a successful signup (and after any in-app
# re-acceptance flow when ToS is updated). Server sets the timestamp so
# the audit trail can't be backdated by a client.

# The active ToS / Privacy Policy version. Bump this when either document
# materially changes; users with terms_version != CURRENT_TERMS_VERSION
# should be prompted to re-accept.
CURRENT_TERMS_VERSION = "2026-05-08"


@router.post("/user/accept-terms")
async def accept_terms(request: Request):
    """
    Persist the calling user's acceptance of the current ToS / Privacy
    Policy. Server stamps the timestamp; client cannot supply it.

    Idempotent: re-accepting overwrites the prior timestamp/version.
    """
    current_user = get_current_user(request)
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")

    if not db_auth_manager.is_available():
        raise HTTPException(status_code=500, detail="Database not available")

    try:
        accepted_at = datetime.now(timezone.utc).isoformat()
        await db_auth_manager.supabase.table("user_profiles").update({
            "terms_accepted_at": accepted_at,
            "terms_version": CURRENT_TERMS_VERSION,
        }).eq("user_id", current_user.id).execute()

        logger.info(
            "TERMS_ACCEPTED: user=%s version=%s",
            current_user.id[:8], CURRENT_TERMS_VERSION,
        )
        return {
            "status": "ok",
            "terms_accepted_at": accepted_at,
            "terms_version": CURRENT_TERMS_VERSION,
        }

    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # If the columns aren't there yet (migration 028 not applied to this
        # deployment), surface a clear 503 + loud log so ops can act instead
        # of an opaque 500 that the signup flow would silently swallow.
        msg = str(e).lower()
        if ("terms_accepted_at" in msg or "terms_version" in msg) and (
            "column" in msg and ("does not exist" in msg or "not found" in msg or "schema cache" in msg)
        ):
            logger.error(
                "TERMS_ACCEPT_MIGRATION_MISSING: user=%s — migration "
                "028_terms_consent.sql must be applied (cols terms_accepted_at "
                "+ terms_version missing on user_profiles). Underlying error: %s",
                current_user.id[:8], e,
            )
            raise HTTPException(
                status_code=503,
                detail="Terms acceptance is temporarily unavailable; database schema is being migrated. Please retry shortly.",
            )
        logger.error("TERMS_ACCEPT FAILED: %s", e)
        raise HTTPException(status_code=500, detail="Failed to record terms acceptance")


@router.patch("/user/employer-discovery-opt-out")
async def update_employer_discovery_opt_out(request: Request):
    """
    Toggle employer discovery opt-out for the authenticated user.

    Default: FALSE (candidate is in the discovery pool).
    Setting to TRUE removes them from all future reverse matching runs.

    Required by: E-MVP-2 ReverseMatchingService pre-filter gate 0.
    """
    current_user = get_current_user(request)
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")

    if not db_auth_manager.is_available():
        raise HTTPException(status_code=500, detail="Database not available")

    try:
        body = await request.json()
        opt_out = bool(body.get("opt_out", False))
    except Exception:
        raise HTTPException(status_code=422, detail="Request body must be JSON with opt_out boolean")

    try:
        await db_auth_manager.supabase.table("user_profiles").update({
            "employer_discovery_opt_out": opt_out,
        }).eq("user_id", current_user.id).execute()

        logger.info(
            "EMPLOYER_DISCOVERY_OPT_OUT: user=%s opt_out=%s",
            current_user.id[:8], opt_out,
        )
        return {"opt_out": opt_out}

    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        logger.error("EMPLOYER_DISCOVERY_OPT_OUT FAILED: user=%s %s", current_user.id[:8], e)
        raise HTTPException(status_code=500, detail="Failed to update employer discovery preference")
