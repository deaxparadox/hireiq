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
    stage: str
    moved_at: Optional[str] = None
    notes: Optional[str] = None
    # PII — only populated for consented stages (CANDIDATE_ACCEPTED+)
    candidate_name: Optional[str] = None
    candidate_email: Optional[str] = None
    candidate_phone: Optional[str] = None
    candidate_linkedin: Optional[str] = None


CONSENTED_STAGES = {"CANDIDATE_ACCEPTED", "INTERVIEWING", "OFFERED", "HIRED"}


class MoveStageRequest(BaseModel):
    stage: str
    notes: Optional[str] = None


class AddToPipelineRequest(BaseModel):
    role_id: str
    candidate_hash: str
    stage: str = "INTERESTED"


@router.get("/{role_id}", response_model=List[PipelineEntry])
async def get_pipeline(
    role_id: str,
    user: AuthenticatedUser = Depends(require_employer),
):
    """List all candidates in pipeline for a role, ordered by stage.
    Consented candidates (CANDIDATE_ACCEPTED+) include real identity fields.
    """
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
    rows: list[dict] = result.data or []

    # Enrich consented entries with real identity — batch queries, no N+1
    consented_rows = [r for r in rows if r.get("stage") in CONSENTED_STAGES]
    if consented_rows:
        hashes = [r["candidate_hash"] for r in consented_rows]

        lookup = await (
            db_auth_manager.supabase
            .table("candidate_hash_lookup")
            .select("candidate_hash, user_id")
            .eq("org_id", org.id)
            .in_("candidate_hash", hashes)
            .execute()
        )
        hash_to_uid = {r["candidate_hash"]: r["user_id"] for r in (lookup.data or [])}

        uid_list = list(hash_to_uid.values())
        if uid_list:
            profiles_result = await (
                db_auth_manager.supabase
                .table("user_profiles")
                .select("user_id, resume_full_name, resume_email, phone, linkedin_url")
                .in_("user_id", uid_list)
                .execute()
            )
            uid_to_profile = {p["user_id"]: p for p in (profiles_result.data or [])}
        else:
            uid_to_profile = {}

        for row in rows:
            if row.get("stage") in CONSENTED_STAGES:
                uid = hash_to_uid.get(row["candidate_hash"])
                profile = uid_to_profile.get(uid) if uid else None
                if profile:
                    row["candidate_name"]     = profile.get("resume_full_name")
                    row["candidate_email"]    = profile.get("resume_email")
                    row["candidate_phone"]    = profile.get("phone")
                    row["candidate_linkedin"] = profile.get("linkedin_url")

    return rows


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
