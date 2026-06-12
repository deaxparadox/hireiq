"""
Role Alignment Review Routes — Plan 2a Sprint 3 S3-08 (Enterprise Pack).

All handlers verify role ownership before any DB mutation.
"""

import logging
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from employer.services.alignment_review_service import (
    approve_review,
    flag_concern,
    get_alignment_reviews,
    override_alignment,
    send_alignment_review,
)
from employer.services.org_service import OrgService
from employer.services.role_service import RoleService
from middleware.auth import AuthenticatedUser, require_employer

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/employer", tags=["alignment-review"])


async def _assert_role_ownership(role_id: str, user_id: str):
    org = await OrgService().get_org_for_user(user_id)
    if org is None:
        raise HTTPException(status_code=400, detail="No org found")
    role = await RoleService().get_role(role_id)
    if role is None or role.org_id != org.id:
        raise HTTPException(status_code=404, detail="Role not found")
    return org, role


class SendAlignmentReviewRequest(BaseModel):
    reviewer_emails: List[str]
    role_title: str


class RespondToAlignmentRequest(BaseModel):
    action: str  # "approve" | "flag"
    concern_field: Optional[str] = None
    concern_text: Optional[str] = None
    suggestion: Optional[str] = None


class OverrideAlignmentRequest(BaseModel):
    override_reason: str


@router.post("/roles/{role_id}/alignment-review")
async def create_alignment_review(
    role_id: str,
    body: SendAlignmentReviewRequest,
    user: AuthenticatedUser = Depends(require_employer),
):
    """S3-08: Send hiring scope review to stakeholders (Enterprise Pack)."""
    org, role = await _assert_role_ownership(role_id, user.id)
    await send_alignment_review(
        role_id=role_id,
        reviewer_emails=body.reviewer_emails,
        role_title=role.title,  # use DB title, not user-supplied
        invited_by_user_id=user.id,
    )
    return {"ok": True}


@router.patch("/roles/{role_id}/alignment-review/{review_id}")
async def respond_to_alignment(
    role_id: str,
    review_id: str,
    body: RespondToAlignmentRequest,
    user: AuthenticatedUser = Depends(require_employer),
):
    """S3-08: Stakeholder approves or flags a concern."""
    await _assert_role_ownership(role_id, user.id)

    # Verify the review belongs to this role
    reviews = await get_alignment_reviews(role_id)
    if not any(r["id"] == review_id for r in reviews):
        raise HTTPException(status_code=404, detail="Review not found")

    if body.action == "approve":
        await approve_review(review_id)
    elif body.action == "flag":
        if not body.concern_text:
            raise HTTPException(status_code=400, detail="concern_text required when flagging")
        await flag_concern(review_id, body.concern_field or "", body.concern_text, body.suggestion or "")
    else:
        raise HTTPException(status_code=400, detail="action must be 'approve' or 'flag'")
    return {"ok": True, "action": body.action}


@router.post("/roles/{role_id}/alignment-override")
async def override_alignment_concerns(
    role_id: str,
    body: OverrideAlignmentRequest,
    user: AuthenticatedUser = Depends(require_employer),
):
    """S3-08: Manager overrides flagged concerns with written justification."""
    await _assert_role_ownership(role_id, user.id)
    if not body.override_reason.strip():
        raise HTTPException(status_code=400, detail="override_reason required")
    await override_alignment(role_id, user.id, body.override_reason)
    return {"ok": True, "status": "active"}


@router.get("/roles/{role_id}/alignment-review")
async def list_alignment_reviews(
    role_id: str,
    user: AuthenticatedUser = Depends(require_employer),
):
    """S3-08: Get all alignment review responses for a role."""
    await _assert_role_ownership(role_id, user.id)
    return await get_alignment_reviews(role_id)
