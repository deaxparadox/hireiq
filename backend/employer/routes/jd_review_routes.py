"""
JD Review Routes — Plan 2a Sprint 3 (S3-04 through S3-07).

POST /api/employer/roles/{role_id}/share-for-review   — invite reviewers
POST /api/employer/roles/{role_id}/suggestions         — create suggestion
GET  /api/employer/roles/{role_id}/suggestions         — list suggestions
PATCH /api/employer/roles/{role_id}/suggestions/{id}  — accept or reject
GET  /api/employer/roles/{role_id}/change-log          — change history
POST /api/employer/roles/{role_id}/finalize            — pending_review → active
"""

import logging
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from employer.services.jd_review_service import (
    accept_suggestion,
    create_suggestion,
    finalize_jd,
    reject_suggestion,
    share_for_review,
)
from employer.services.org_service import OrgService
from employer.services.role_service import RoleService
from middleware.auth import AuthenticatedUser, require_employer

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/employer", tags=["jd-review"])


async def _assert_role_ownership(role_id: str, user_id: str):
    """Verify the authenticated employer owns this role. Raises 404 on mismatch."""
    org = await OrgService().get_org_for_user(user_id)
    if org is None:
        raise HTTPException(status_code=400, detail="No org found")
    role = await RoleService().get_role(role_id)
    if role is None or role.org_id != org.id:
        raise HTTPException(status_code=404, detail="Role not found")
    return org, role


class ShareForReviewRequest(BaseModel):
    reviewer_emails: List[str]
    role_title: str


class CreateSuggestionRequest(BaseModel):
    field_name: str
    suggested_value: str
    note: str = ""


class ResolveSuggestionRequest(BaseModel):
    action: str  # "accept" | "reject"


@router.post("/roles/{role_id}/share-for-review")
async def share_jd_for_review(
    role_id: str,
    body: ShareForReviewRequest,
    user: AuthenticatedUser = Depends(require_employer),
):
    """S3-04: Invite reviewers and transition role to pending_review."""
    import re
    if not body.reviewer_emails:
        raise HTTPException(status_code=400, detail="At least one reviewer email required")
    if len(body.reviewer_emails) > 10:
        raise HTTPException(status_code=400, detail="Maximum 10 reviewer emails per request")
    email_re = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    invalid = [e for e in body.reviewer_emails if not email_re.match(e.strip())]
    if invalid:
        raise HTTPException(status_code=400, detail=f"Invalid email addresses: {invalid[:3]}")
    org, role = await _assert_role_ownership(role_id, user.id)
    try:
        await share_for_review(
            role_id=role_id,
            reviewer_emails=body.reviewer_emails,
            invited_by_user_id=user.id,
            invited_by_email=user.email or "",
            role_title=role.title,  # use DB title, not user-supplied
        )
        return {"ok": True, "status": "pending_review"}
    except Exception as e:
        logger.error("share_for_review failed role=%s: %s", role_id[:8], e)
        raise HTTPException(status_code=500, detail="Failed to share for review")


@router.post("/roles/{role_id}/suggestions")
async def create_jd_suggestion(
    role_id: str,
    body: CreateSuggestionRequest,
    user: AuthenticatedUser = Depends(require_employer),
):
    """S3-05: Reviewer proposes a change to an enriched_jd field."""
    await _assert_role_ownership(role_id, user.id)
    row = await create_suggestion(
        role_id=role_id,
        field_name=body.field_name,
        suggested_value=body.suggested_value,
        note=body.note,
        suggested_by_email=user.email or "",
        suggested_by=user.id,
    )
    return row


@router.get("/roles/{role_id}/suggestions")
async def list_jd_suggestions(
    role_id: str,
    user: AuthenticatedUser = Depends(require_employer),
):
    """S3-05: List all suggestions for a role."""
    await _assert_role_ownership(role_id, user.id)
    from utils.db_auth import get_shared_supabase_service_role
    db, err = await get_shared_supabase_service_role()
    if not db:
        raise HTTPException(status_code=503, detail="DB unavailable")
    result = await db.table("jd_suggestions").select("*").eq("role_id", role_id).order("created_at", desc=False).execute()
    return result.data or []


@router.patch("/roles/{role_id}/suggestions/{suggestion_id}")
async def resolve_jd_suggestion(
    role_id: str,
    suggestion_id: str,
    body: ResolveSuggestionRequest,
    user: AuthenticatedUser = Depends(require_employer),
):
    """S3-05: Manager accepts or rejects a suggestion."""
    await _assert_role_ownership(role_id, user.id)

    # Also verify the suggestion belongs to this role (prevents cross-role IDOR)
    from utils.db_auth import get_shared_supabase_service_role
    db, _ = await get_shared_supabase_service_role()
    if db:
        s_result = await db.table("jd_suggestions").select("role_id").eq("id", suggestion_id).limit(1).execute()
        if not s_result.data or s_result.data[0]["role_id"] != role_id:
            raise HTTPException(status_code=404, detail="Suggestion not found")

    if body.action == "accept":
        try:
            await accept_suggestion(suggestion_id, user.id, role_id)
        except ValueError as e:
            raise HTTPException(status_code=404, detail=str(e))
    elif body.action == "reject":
        await reject_suggestion(suggestion_id, user.id, role_id)
    else:
        raise HTTPException(status_code=400, detail="action must be 'accept' or 'reject'")
    return {"ok": True, "action": body.action}


@router.get("/roles/{role_id}/change-log")
async def get_jd_change_log(
    role_id: str,
    user: AuthenticatedUser = Depends(require_employer),
):
    """S3-06: Return chronological JD change history for a role."""
    await _assert_role_ownership(role_id, user.id)
    from utils.db_auth import get_shared_supabase_service_role
    db, err = await get_shared_supabase_service_role()
    if not db:
        raise HTTPException(status_code=503, detail="DB unavailable")
    result = await db.table("jd_change_log").select("*").eq("role_id", role_id).order("created_at", desc=False).execute()
    return result.data or []


@router.post("/roles/{role_id}/finalize")
async def finalize_role_jd(
    role_id: str,
    user: AuthenticatedUser = Depends(require_employer),
):
    """S3-07: Manager finalizes the JD — pending_review → active. Notifies reviewers."""
    await _assert_role_ownership(role_id, user.id)
    try:
        await finalize_jd(role_id, user.id)
        return {"ok": True, "status": "active"}
    except Exception as e:
        logger.error("finalize_jd failed role=%s: %s", role_id[:8], e)
        raise HTTPException(status_code=500, detail="Failed to finalize JD")
