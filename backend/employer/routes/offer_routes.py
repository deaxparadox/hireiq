"""Offer + Debrief + Interview Intelligence Routes — Sprint 5 S5-08/S5-10/S5-12."""
import logging
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from employer.services.offer_service import create_offer, update_offer, record_event, get_offer_events
from employer.services.debrief_service import create_debrief, get_debrief, add_comment, record_decision
from employer.services.interview_intelligence_service import generate_pack
from employer.services.org_service import OrgService
from employer.services.role_service import RoleService
from middleware.auth import AuthenticatedUser, require_employer

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/employer", tags=["offers-debriefs"])


async def _verify_role(role_id: str, user_id: str):
    org = await OrgService().get_org_for_user(user_id)
    if not org:
        raise HTTPException(status_code=400, detail="No org found")
    role = await RoleService().get_role(role_id)
    if not role or role.org_id != org.id:
        raise HTTPException(status_code=404, detail="Role not found")
    return org, role


# ── Offers ────────────────────────────────────────────────────────────────

class CreateOfferRequest(BaseModel):
    role_id: str
    candidate_hash: str
    salary_offered: Optional[float] = None
    equity: Optional[str] = None
    start_date: Optional[str] = None
    terms: Optional[str] = None


class OfferEventRequest(BaseModel):
    event_type: str
    details: str = ""


@router.post("/offers")
async def create_offer_endpoint(body: CreateOfferRequest, user: AuthenticatedUser = Depends(require_employer)):
    await _verify_role(body.role_id, user.id)
    return await create_offer(
        role_id=body.role_id, candidate_hash=body.candidate_hash,
        created_by=user.id, salary_offered=body.salary_offered,
        equity=body.equity, start_date=body.start_date, terms=body.terms,
    )


@router.post("/offers/{offer_id}/events")
async def add_offer_event(offer_id: str, body: OfferEventRequest, user: AuthenticatedUser = Depends(require_employer)):
    try:
        await record_event(offer_id, body.event_type, user.id, body.details)
        return {"ok": True}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/offers/{offer_id}/events")
async def list_offer_events(offer_id: str, user: AuthenticatedUser = Depends(require_employer)):
    return await get_offer_events(offer_id)


# ── Debriefs ──────────────────────────────────────────────────────────────

class CreateDebriefRequest(BaseModel):
    role_id: str
    candidate_hash: str
    participants: list[str] = []


class AddCommentRequest(BaseModel):
    comment: str


class DecisionRequest(BaseModel):
    decision: str
    reasoning: str


@router.post("/debriefs")
async def create_debrief_endpoint(body: CreateDebriefRequest, user: AuthenticatedUser = Depends(require_employer)):
    await _verify_role(body.role_id, user.id)
    return await create_debrief(body.role_id, body.candidate_hash, body.participants)


@router.get("/debriefs/{debrief_id}")
async def get_debrief_endpoint(debrief_id: str, user: AuthenticatedUser = Depends(require_employer)):
    return await get_debrief(debrief_id)


@router.post("/debriefs/{debrief_id}/comments")
async def add_comment_endpoint(debrief_id: str, body: AddCommentRequest, user: AuthenticatedUser = Depends(require_employer)):
    return await add_comment(debrief_id, user.id, body.comment)


@router.post("/debriefs/{debrief_id}/decide")
async def decide_debrief(debrief_id: str, body: DecisionRequest, user: AuthenticatedUser = Depends(require_employer)):
    try:
        await record_decision(debrief_id, body.decision, body.reasoning, user.id)
        return {"ok": True}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


# ── Interview Intelligence Pack ───────────────────────────────────────────

@router.get("/interviews/{round_id}/prep-pack")
async def get_prep_pack(round_id: str, user: AuthenticatedUser = Depends(require_employer)):
    """S5-12: Auto-generated interview prep pack for the assigned interviewer."""
    try:
        return await generate_pack(round_id)
    except Exception as e:
        logger.error("prep_pack failed round=%s: %s", round_id[:8], e)
        raise HTTPException(status_code=500, detail="Failed to generate prep pack")
