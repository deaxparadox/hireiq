"""
Arika Candidate Chat routes — Story 13.

POST /api/employer/arika/ask              Ask Arika about a candidate
GET  /api/employer/arika/history/{hash}   Fetch conversation history
"""

import logging
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from employer.services.arika_candidate_chat_service import get_arika_candidate_chat_service
from employer.services.org_service import OrgService
from employer.services.role_service import RoleService
from middleware.auth import AuthenticatedUser, require_employer
from utils.db_auth import db_auth_manager

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/employer/arika", tags=["employer-arika"])

_MAX_HISTORY = 20  # cap stored turns per (org, candidate) conversation


class AskRequest(BaseModel):
    role_id: str
    candidate_hash: str
    question: str
    match_score: float = 0.0
    matched_skills: List[str] = []
    missing_must_haves: List[str] = []
    candidate_data: Dict[str, Any] = {}


class AskResponse(BaseModel):
    answer: str
    role_id: str
    candidate_hash: str


@router.post("/ask", response_model=AskResponse)
async def ask_arika(
    body: AskRequest,
    user: AuthenticatedUser = Depends(require_employer),
):
    """Ask Arika a question about an anonymous candidate."""
    org = await OrgService().get_org_for_user(user.id)
    if org is None:
        raise HTTPException(status_code=400, detail="No org found")

    role = await RoleService().get_role(body.role_id)
    if role is None or role.org_id != org.id:
        raise HTTPException(status_code=404, detail="Role not found")

    if not body.question.strip():
        raise HTTPException(status_code=400, detail="Question cannot be empty")

    if role.enriched_jd is None:
        raise HTTPException(status_code=400, detail="Role has no enriched JD")

    enriched_jd = role.enriched_jd.model_dump()

    # Fetch conversation history — scoped to (org, role, candidate)
    history = await _fetch_history(org.id, body.role_id, body.candidate_hash)

    # Get answer from Arika
    svc = get_arika_candidate_chat_service()
    answer = await svc.ask(
        question=body.question,
        enriched_jd=enriched_jd,
        candidate_data=body.candidate_data,
        match_score=body.match_score,
        matched_skills=body.matched_skills,
        missing_must_haves=body.missing_must_haves,
        history=history,
    )

    # Persist turn
    await _save_turn(
        org_id=org.id,
        candidate_hash=body.candidate_hash,
        role_id=body.role_id,
        question=body.question,
        answer=answer,
    )

    return AskResponse(
        answer=answer,
        role_id=body.role_id,
        candidate_hash=body.candidate_hash,
    )


@router.get("/history/{candidate_hash}")
async def get_history(
    candidate_hash: str,
    role_id: str,
    user: AuthenticatedUser = Depends(require_employer),
):
    """Fetch conversation history for a candidate scoped to a specific role."""
    org = await OrgService().get_org_for_user(user.id)
    if org is None:
        raise HTTPException(status_code=400, detail="No org found")

    history = await _fetch_history(org.id, role_id, candidate_hash)
    return {"candidate_hash": candidate_hash, "role_id": role_id, "history": history}


# ── Storage helpers (simple JSON in employer_arika_sessions or interaction_logs) ──

async def _fetch_history(org_id: str, role_id: str, candidate_hash: str) -> List[Dict[str, str]]:
    """Return prior conversation turns for this (org, role, candidate) triple."""
    try:
        result = await (
            db_auth_manager.supabase
            .table("interaction_logs")
            .select("metadata")
            .eq("session_id", f"arika-{org_id}-{role_id}-{candidate_hash}")
            .order("created_at", desc=False)
            .limit(_MAX_HISTORY)
            .execute()
        )
        turns: List[Dict[str, str]] = []
        for row in (result.data or []):
            meta = row.get("metadata") or {}
            if isinstance(meta, dict):
                q = meta.get("question")
                a = meta.get("answer")
                if q:
                    turns.append({"role": "user", "content": q})
                if a:
                    turns.append({"role": "assistant", "content": a})
        return turns
    except Exception as e:
        logger.warning("_fetch_history failed: %s", e)
        return []


async def _save_turn(
    org_id: str,
    candidate_hash: str,
    role_id: str,
    question: str,
    answer: str,
) -> None:
    """Persist one Q&A turn to interaction_logs."""
    try:
        await (
            db_auth_manager.supabase
            .table("interaction_logs")
            .insert({
                "session_id": f"arika-{org_id}-{role_id}-{candidate_hash}",
                "interaction_type": "employer_arika_chat",
                "metadata": {
                    "org_id": org_id,
                    "candidate_hash": candidate_hash,
                    "role_id": role_id,
                    "question": question,
                    "answer": answer,
                },
            })
            .execute()
        )
    except Exception as e:
        logger.warning("_save_turn failed (non-critical): %s", e)
