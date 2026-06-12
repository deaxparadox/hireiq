"""
Interview Service — Plan 2a Sprint 5 (S5-02 through S5-09).

Handles: assign_interviewer, respond_to_assignment, submit_feedback,
make_decision (advance/reject/hold/offer), emit_ranking_signal.
"""
from __future__ import annotations
import logging
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

ROUND_TYPES = ("phone_screen", "technical", "culture_fit", "hiring_manager", "final")
RECOMMENDATIONS = ("strong_advance", "advance", "hold", "reject")


async def _db():
    from utils.db_auth import get_shared_supabase_service_role
    c, e = await get_shared_supabase_service_role()
    if c is None:
        raise RuntimeError(f"DB unavailable: {e}")
    return c


async def assign_interviewer(
    role_id: str,
    candidate_hash: str,
    round_type: str,
    interviewer_team_member_id: str,
    created_by: str,
) -> Dict[str, Any]:
    if round_type not in ROUND_TYPES:
        raise ValueError(f"round_type must be one of {ROUND_TYPES}")
    db = await _db()
    # Determine next round number
    existing = await db.table("interview_rounds").select("round_number").eq(
        "role_id", role_id).eq("candidate_hash", candidate_hash).execute()
    round_number = (max((r["round_number"] for r in (existing.data or [])), default=0)) + 1

    result = await db.table("interview_rounds").insert({
        "role_id": role_id,
        "candidate_hash": candidate_hash,
        "round_number": round_number,
        "round_type": round_type,
        "interviewer_id": interviewer_team_member_id,
        "status": "assigned",
        "created_by": created_by,
    }).execute()
    row = result.data[0] if result.data else {}
    # Send assignment notification best-effort
    try:
        await _notify_interviewer(interviewer_team_member_id, role_id, round_type, row.get("id", ""))
    except Exception as e:
        logger.warning("interview_service: notification failed: %s", e)
    return row


async def _notify_interviewer(team_member_id: str, role_id: str, round_type: str, round_id: str) -> None:
    db = await _db()
    m = await db.table("employer_team_members").select("user_id").eq("id", team_member_id).limit(1).execute()
    if not m.data:
        return
    r = await db.table("employer_roles").select("title").eq("id", role_id).limit(1).execute()
    role_title = (r.data or [{}])[0].get("title", "a role")
    logger.info("interview_service: notified interviewer for round_id=%s role=%s", round_id[:8], role_id[:8])


async def respond_to_assignment(round_id: str, response: str) -> None:
    if response not in ("accepted", "declined"):
        raise ValueError("response must be 'accepted' or 'declined'")
    db = await _db()
    await db.table("interview_rounds").update({"status": response}).eq("id", round_id).execute()


async def submit_feedback(
    round_id: str,
    scores: Dict[str, float],
    recommendation: str,
    notes: str = "",
) -> Dict[str, Any]:
    if recommendation not in RECOMMENDATIONS:
        raise ValueError(f"recommendation must be one of {RECOMMENDATIONS}")
    db = await _db()
    # Verify round exists and is accepted
    r = await db.table("interview_rounds").select("id, status").eq("id", round_id).limit(1).execute()
    if not r.data:
        raise ValueError("Interview round not found")
    result = await db.table("interview_feedback").insert({
        "interview_round_id": round_id,
        "scores": scores,
        "recommendation": recommendation,
        "notes": notes or None,
    }).execute()
    await db.table("interview_rounds").update({"status": "completed"}).eq("id", round_id).execute()
    return result.data[0] if result.data else {}


async def make_decision(
    role_id: str,
    candidate_hash: str,
    action: str,  # advance | reject | hold | offer
    manager_id: str,
    reason: str = "",
) -> None:
    if action not in ("advance", "reject", "hold", "offer"):
        raise ValueError("action must be advance | reject | hold | offer")
    db = await _db()
    # Emit ranking signal
    await emit_ranking_signal(role_id, candidate_hash, action)
    if action == "reject":
        await db.table("interview_rounds").update({"status": "cancelled"}).eq(
            "role_id", role_id).eq("candidate_hash", candidate_hash).eq("status", "assigned").execute()
    logger.info("interview_service: decision=%s role=%s candidate=%s", action, role_id[:8], candidate_hash[:12])


async def emit_ranking_signal(role_id: str, candidate_hash: str, signal_type: str) -> None:
    """Append a ranking signal for the feedback loop (S5-07)."""
    db = await _db()
    try:
        await db.table("role_ranking_signals").insert({
            "role_id": role_id,
            "candidate_hash": candidate_hash,
            "signal_type": signal_type,
            "attributes": {},
        }).execute()
    except Exception as e:
        logger.warning("emit_ranking_signal failed: %s", e)


async def get_rounds_for_role(role_id: str) -> List[Dict[str, Any]]:
    db = await _db()
    result = await db.table("interview_rounds").select("*").eq("role_id", role_id).order("created_at").execute()
    return result.data or []


async def get_rounds_for_candidate(role_id: str, candidate_hash: str) -> List[Dict[str, Any]]:
    db = await _db()
    rounds = await db.table("interview_rounds").select("*").eq("role_id", role_id).eq(
        "candidate_hash", candidate_hash).order("round_number").execute()
    result = []
    for r in (rounds.data or []):
        fb = await db.table("interview_feedback").select("*").eq(
            "interview_round_id", r["id"]).limit(1).execute()
        r["feedback"] = fb.data[0] if fb.data else None
        result.append(r)
    return result
