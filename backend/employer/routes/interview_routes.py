"""Interview Routes — Plan 2a Sprint 5 (S5-02 through S5-06)."""
import logging
from typing import Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from employer.services.interview_service import (
    assign_interviewer, respond_to_assignment, submit_feedback,
    make_decision, get_rounds_for_role, get_rounds_for_candidate,
)
from employer.services.org_service import OrgService
from employer.services.role_service import RoleService
from middleware.auth import AuthenticatedUser, require_employer

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/employer", tags=["interviews"])


async def _verify_role(role_id: str, user_id: str):
    org = await OrgService().get_org_for_user(user_id)
    if not org:
        raise HTTPException(status_code=400, detail="No org found")
    role = await RoleService().get_role(role_id)
    if not role or role.org_id != org.id:
        raise HTTPException(status_code=404, detail="Role not found")
    return org, role


async def _assert_manager(org_id: str, user_id: str) -> None:
    from utils.db_auth import get_shared_supabase_service_role
    db, _ = await get_shared_supabase_service_role()
    if not db:
        raise HTTPException(status_code=503, detail="DB unavailable")
    r = await db.table("employer_team_members").select("role").eq("org_id", org_id).eq("user_id", user_id).limit(1).execute()
    if not r.data or r.data[0].get("role") not in ("owner", "admin"):
        raise HTTPException(status_code=403, detail="Only org owners and admins can perform this action")


async def _load_round_and_verify(round_id: str, user_id: str):
    """Load interview round and verify org ownership."""
    from utils.db_auth import get_shared_supabase_service_role
    db, _ = await get_shared_supabase_service_role()
    if not db:
        raise HTTPException(status_code=503, detail="DB unavailable")
    r = await db.table("interview_rounds").select("*").eq("id", round_id).limit(1).execute()
    if not r.data:
        raise HTTPException(status_code=404, detail="Interview round not found")
    round_ = r.data[0]
    org, _ = await _verify_role(round_["role_id"], user_id)
    return round_, org


class AssignInterviewerRequest(BaseModel):
    role_id: str
    candidate_hash: str
    round_type: str
    interviewer_team_member_id: str


class RespondRequest(BaseModel):
    response: str  # accepted | declined


class FeedbackRequest(BaseModel):
    scores: Dict[str, float]
    recommendation: str
    notes: str = ""


class DecisionRequest(BaseModel):
    role_id: str
    candidate_hash: str
    action: str  # advance | reject | hold | offer
    reason: str = ""


@router.post("/interviews/assign")
async def assign_interview(body: AssignInterviewerRequest, user: AuthenticatedUser = Depends(require_employer)):
    """S5-02: Manager assigns an interview round to a team member."""
    org, _ = await _verify_role(body.role_id, user.id)
    await _assert_manager(org.id, user.id)
    from utils.db_auth import get_shared_supabase_service_role
    db, _ = await get_shared_supabase_service_role()
    if db:
        m = await db.table("employer_team_members").select("id").eq(
            "id", body.interviewer_team_member_id).eq("org_id", org.id).limit(1).execute()
        if not m.data:
            raise HTTPException(status_code=400, detail="Interviewer not in your org")
    try:
        return await assign_interviewer(
            role_id=body.role_id, candidate_hash=body.candidate_hash,
            round_type=body.round_type,
            interviewer_team_member_id=body.interviewer_team_member_id,
            created_by=user.id,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.patch("/interviews/{round_id}/respond")
async def respond_to_interview(round_id: str, body: RespondRequest, user: AuthenticatedUser = Depends(require_employer)):
    """S5-02: Interviewer accepts or declines. Verifies org ownership."""
    round_, org = await _load_round_and_verify(round_id, user.id)
    try:
        await respond_to_assignment(round_id, body.response)
        return {"ok": True, "response": body.response}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/interviews/{round_id}/feedback")
async def post_feedback(round_id: str, body: FeedbackRequest, user: AuthenticatedUser = Depends(require_employer)):
    """S5-03: Interviewer submits feedback. Verifies org + assigned interviewer."""
    round_, org = await _load_round_and_verify(round_id, user.id)
    # Verify the caller is the assigned interviewer
    from utils.db_auth import get_shared_supabase_service_role
    db, _ = await get_shared_supabase_service_role()
    if db and round_.get("interviewer_id"):
        m = await db.table("employer_team_members").select("id").eq(
            "id", round_["interviewer_id"]).eq("user_id", user.id).limit(1).execute()
        if not m.data:
            # Allow managers/admins to submit feedback on behalf (e.g. proxy)
            await _assert_manager(org.id, user.id)
    try:
        return await submit_feedback(round_id, body.scores, body.recommendation, body.notes)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/interviews/decision")
async def interview_decision(body: DecisionRequest, user: AuthenticatedUser = Depends(require_employer)):
    """S5-04: Manager advances, rejects, holds, or offers. Restricted to owners/admins."""
    org, _ = await _verify_role(body.role_id, user.id)
    await _assert_manager(org.id, user.id)
    try:
        await make_decision(body.role_id, body.candidate_hash, body.action, user.id, body.reason)
        return {"ok": True, "action": body.action}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/interviews/{role_id}")
async def get_role_interviews(role_id: str, user: AuthenticatedUser = Depends(require_employer)):
    """S5-06: Interview dashboard — all candidates in interview process for a role."""
    await _verify_role(role_id, user.id)
    return await get_rounds_for_role(role_id)


@router.get("/interviews/{role_id}/{candidate_hash}/rounds")
async def get_candidate_rounds(role_id: str, candidate_hash: str, user: AuthenticatedUser = Depends(require_employer)):
    """S5-04: Full round history + feedback for a candidate."""
    await _verify_role(role_id, user.id)
    return await get_rounds_for_candidate(role_id, candidate_hash)


@router.get("/interviews/{round_id}/prep-pack")
async def get_prep_pack(round_id: str, user: AuthenticatedUser = Depends(require_employer)):
    """S5-12: Interview prep pack. Verifies org ownership of the round."""
    from employer.services.interview_intelligence_service import generate_pack
    await _load_round_and_verify(round_id, user.id)
    try:
        return await generate_pack(round_id)
    except Exception as e:
        logger.error("prep_pack failed round=%s: %s", round_id[:8], e)
        raise HTTPException(status_code=500, detail="Failed to generate prep pack")
