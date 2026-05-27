"""
Employer Pipeline routes — Story 14.

GET  /api/employer/pipeline/{role_id}    List pipeline for a role
PATCH /api/employer/pipeline/{id}/move   Move candidate to next stage
POST /api/employer/pipeline              Add candidate to pipeline
"""

import logging
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from employer.services.org_service import OrgService
from middleware.auth import AuthenticatedUser, require_employer
from utils.db_auth import db_auth_manager

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/employer/pipeline", tags=["employer-pipeline"])

STAGES = ["INTERESTED", "CANDIDATE_ACCEPTED", "INTERVIEWING", "OFFERED", "HIRED"]


class PipelineEntry(BaseModel):
    id: str
    org_id: str
    role_id: str
    candidate_hash: str
    candidate_id: Optional[str] = None
    stage: str
    moved_at: Optional[str] = None
    notes: Optional[str] = None


class MoveStageRequest(BaseModel):
    stage: str
    notes: Optional[str] = None


class AddToPipelineRequest(BaseModel):
    role_id: str
    candidate_hash: str
    candidate_id: Optional[str] = None
    stage: str = "INTERESTED"


@router.get("/{role_id}", response_model=List[PipelineEntry])
async def get_pipeline(
    role_id: str,
    user: AuthenticatedUser = Depends(require_employer),
):
    """List all candidates in pipeline for a role, ordered by stage."""
    org = await OrgService().get_org_for_user(user.id)
    if org is None:
        raise HTTPException(status_code=400, detail="No org found")

    result = await (
        db_auth_manager.supabase
        .table("employer_pipeline")
        .select("*")
        .eq("org_id", org.id)
        .eq("role_id", role_id)
        .order("moved_at", desc=False)
        .execute()
    )
    return result.data or []


@router.post("", response_model=PipelineEntry)
async def add_to_pipeline(
    body: AddToPipelineRequest,
    user: AuthenticatedUser = Depends(require_employer),
):
    """Add a candidate to the pipeline (called when employer consents received)."""
    org = await OrgService().get_org_for_user(user.id)
    if org is None:
        raise HTTPException(status_code=400, detail="No org found")

    if body.stage not in STAGES:
        raise HTTPException(status_code=400, detail=f"Invalid stage. Must be one of: {', '.join(STAGES)}")

    from datetime import datetime, timezone
    now = datetime.now(timezone.utc).isoformat()

    # Upsert — if already in pipeline, keep highest stage
    existing = await (
        db_auth_manager.supabase
        .table("employer_pipeline")
        .select("id, stage")
        .eq("org_id", org.id)
        .eq("role_id", body.role_id)
        .eq("candidate_hash", body.candidate_hash)
        .limit(1)
        .execute()
    )
    if existing.data:
        return existing.data[0]

    result = await (
        db_auth_manager.supabase
        .table("employer_pipeline")
        .insert({
            "org_id": org.id,
            "role_id": body.role_id,
            "candidate_hash": body.candidate_hash,
            "candidate_id": body.candidate_id,
            "stage": body.stage,
            "moved_by": user.id,
            "moved_at": now,
        })
        .execute()
    )
    if not result.data:
        raise HTTPException(status_code=500, detail="Failed to add to pipeline")

    logger.info("PIPELINE_ADD org=%s role=%s hash=%s stage=%s",
                org.id[:8], body.role_id[:8], body.candidate_hash[:12], body.stage)
    return result.data[0]


@router.patch("/{entry_id}/move", response_model=PipelineEntry)
async def move_stage(
    entry_id: str,
    body: MoveStageRequest,
    user: AuthenticatedUser = Depends(require_employer),
):
    """Move a candidate to a new pipeline stage."""
    org = await OrgService().get_org_for_user(user.id)
    if org is None:
        raise HTTPException(status_code=400, detail="No org found")

    if body.stage not in STAGES:
        raise HTTPException(status_code=400, detail=f"Invalid stage. Must be one of: {', '.join(STAGES)}")

    from datetime import datetime, timezone
    now = datetime.now(timezone.utc).isoformat()

    update = {"stage": body.stage, "moved_at": now, "moved_by": user.id}
    if body.notes:
        update["notes"] = body.notes

    result = await (
        db_auth_manager.supabase
        .table("employer_pipeline")
        .update(update)
        .eq("id", entry_id)
        .eq("org_id", org.id)
        .execute()
    )
    if not result.data:
        raise HTTPException(status_code=404, detail="Pipeline entry not found")

    logger.info("PIPELINE_MOVE entry=%s stage=%s", entry_id[:8], body.stage)
    return result.data[0]
