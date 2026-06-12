"""
Role Alignment Review Routes — Plan 2a Sprint 3 S3-08 (Enterprise Pack).

Endpoints hidden from orgs with < 50 employees (require_role_approval = false).

POST /api/employer/roles/{role_id}/alignment-review          — send to stakeholders
PATCH /api/employer/roles/{role_id}/alignment-review/{id}   — approve or flag
POST /api/employer/roles/{role_id}/alignment-override        — manager overrides
GET  /api/employer/roles/{role_id}/alignment-review          — get all responses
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
from middleware.auth import AuthenticatedUser, require_employer

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/employer", tags=["alignment-review"])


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
    await send_alignment_review(
        role_id=role_id,
        reviewer_emails=body.reviewer_emails,
        role_title=body.role_title,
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
    return await get_alignment_reviews(role_id)
