"""
Evaluation Routes — Plan 2a Sprint 4 (S4-02 through S4-06).

POST /api/employer/evaluations/assign
POST /api/employer/evaluations/submit
GET  /api/employer/evaluations/{role_id}/{candidate_hash}
GET  /api/employer/evaluations/my-assignments
GET  /api/employer/evaluations/{role_id}/{candidate_hash}/consensus
"""

import logging
from typing import Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from employer.services.evaluation_service import (
    assign_evaluators,
    get_consensus,
    get_evaluations,
    get_evaluator_team_member_id,
    get_my_assignments,
    submit_evaluation,
)
from employer.services.org_service import OrgService
from employer.services.role_service import RoleService
from middleware.auth import AuthenticatedUser, require_employer

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/employer", tags=["evaluations"])


async def _get_org_and_verify_role(role_id: str, user_id: str):
    org = await OrgService().get_org_for_user(user_id)
    if org is None:
        raise HTTPException(status_code=400, detail="No org found")
    role = await RoleService().get_role(role_id)
    if role is None or role.org_id != org.id:
        raise HTTPException(status_code=404, detail="Role not found")
    return org, role


async def _assert_manager_role(org_id: str, user_id: str) -> None:
    """Restrict action to org owners/admins. Members and pure evaluators are rejected."""
    from utils.db_auth import get_shared_supabase_service_role
    db, _ = await get_shared_supabase_service_role()
    if not db:
        raise HTTPException(status_code=503, detail="DB unavailable")
    result = await db.table("employer_team_members").select("role").eq(
        "org_id", org_id
    ).eq("user_id", user_id).limit(1).execute()
    member_role = (result.data or [{}])[0].get("role", "")
    if member_role not in ("owner", "admin"):
        raise HTTPException(status_code=403, detail="Only org owners and admins can perform this action")


class AssignEvaluatorsRequest(BaseModel):
    role_id: str
    candidate_hash: str
    evaluator_ids: List[str]  # employer_team_members.id values


class SubmitEvaluationRequest(BaseModel):
    role_id: str
    candidate_hash: str
    scores: Dict[str, float]
    verdict: str  # strong_yes | yes | maybe | no
    notes: str = ""


@router.post("/evaluations/assign")
async def assign_evaluators_endpoint(
    body: AssignEvaluatorsRequest,
    user: AuthenticatedUser = Depends(require_employer),
):
    """S4-02: Assign team members to evaluate a candidate. Auth: role owner or org admin."""
    org, role = await _get_org_and_verify_role(body.role_id, user.id)
    await _assert_manager_role(org.id, user.id)

    # Verify all evaluator_ids belong to the caller's org (prevent cross-tenant assignment)
    from utils.db_auth import get_shared_supabase_service_role
    db, _ = await get_shared_supabase_service_role()
    if db:
        valid_result = await db.table("employer_team_members").select("id").in_(
            "id", body.evaluator_ids
        ).eq("org_id", org.id).execute()
        valid_ids = {m["id"] for m in (valid_result.data or [])}
        invalid = [eid for eid in body.evaluator_ids if eid not in valid_ids]
        if invalid:
            raise HTTPException(status_code=400, detail="evaluator_ids must belong to your org")

    try:
        result = await assign_evaluators(
            role_id=body.role_id,
            candidate_hash=body.candidate_hash,
            evaluator_team_member_ids=body.evaluator_ids,
            assigned_by=user.id,
        )
        return {"ok": True, "assignments": result}
    except Exception as e:
        logger.error("assign_evaluators failed: %s", e)
        raise HTTPException(status_code=500, detail="Failed to assign evaluators")


@router.post("/evaluations/submit")
async def submit_evaluation_endpoint(
    body: SubmitEvaluationRequest,
    user: AuthenticatedUser = Depends(require_employer),
):
    """S4-05: Evaluator submits scores and verdict. Auth: must have an assignment."""
    org, _ = await _get_org_and_verify_role(body.role_id, user.id)
    team_member_id = await get_evaluator_team_member_id(user.id, org.id)
    if not team_member_id:
        raise HTTPException(status_code=403, detail="Not a team member of this org")
    try:
        result = await submit_evaluation(
            role_id=body.role_id,
            candidate_hash=body.candidate_hash,
            evaluator_team_member_id=team_member_id,
            scores=body.scores,
            verdict=body.verdict,
            notes=body.notes,
        )
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/evaluations/{role_id}/{candidate_hash}")
async def get_evaluations_endpoint(
    role_id: str,
    candidate_hash: str,
    user: AuthenticatedUser = Depends(require_employer),
):
    """S4-06: Manager/admin view of all evaluations. Evaluators cannot see each other's scores."""
    org, _ = await _get_org_and_verify_role(role_id, user.id)
    await _assert_manager_role(org.id, user.id)
    return await get_evaluations(role_id, candidate_hash)


@router.get("/evaluations/my-assignments")
async def get_my_assignments_endpoint(
    user: AuthenticatedUser = Depends(require_employer),
):
    """S4-07: Evaluator's pending assignments across all roles."""
    org = await OrgService().get_org_for_user(user.id)
    if org is None:
        raise HTTPException(status_code=400, detail="No org found")
    team_member_id = await get_evaluator_team_member_id(user.id, org.id)
    if not team_member_id:
        return []
    return await get_my_assignments(team_member_id)


@router.get("/evaluations/{role_id}/{candidate_hash}/consensus")
async def get_consensus_endpoint(
    role_id: str,
    candidate_hash: str,
    user: AuthenticatedUser = Depends(require_employer),
):
    """S4-06: Aggregated scores, average verdict, disagreement flags. Restricted to managers."""
    org, _ = await _get_org_and_verify_role(role_id, user.id)
    await _assert_manager_role(org.id, user.id)
    return await get_consensus(role_id, candidate_hash)
