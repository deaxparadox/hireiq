"""Debrief Service — Plan 2a Sprint 5 S5-10."""
from __future__ import annotations
import logging
from typing import Any, Dict, List, Optional
logger = logging.getLogger(__name__)


async def _db():
    from utils.db_auth import get_shared_supabase_service_role
    c, e = await get_shared_supabase_service_role()
    if c is None:
        raise RuntimeError(f"DB unavailable: {e}")
    return c


async def create_debrief(role_id: str, candidate_hash: str, participants: List[str]) -> Dict[str, Any]:
    db = await _db()
    result = await db.table("debriefs").insert({"role_id": role_id, "candidate_hash": candidate_hash}).execute()
    debrief = result.data[0] if result.data else {}
    if debrief.get("id") and participants:
        await db.table("debrief_participants").insert([{"debrief_id": debrief["id"], "user_id": uid} for uid in participants]).execute()
    return debrief


async def get_debrief(debrief_id: str) -> Dict[str, Any]:
    db = await _db()
    r = await db.table("debriefs").select("*").eq("id", debrief_id).limit(1).execute()
    if not r.data:
        return {}
    debrief = r.data[0]
    comments = await db.table("debrief_comments").select("*").eq("debrief_id", debrief_id).order("created_at").execute()
    debrief["comments"] = comments.data or []
    return debrief


async def add_comment(debrief_id: str, author_id: str, comment: str) -> Dict[str, Any]:
    db = await _db()
    result = await db.table("debrief_comments").insert({"debrief_id": debrief_id, "author_id": author_id, "comment": comment}).execute()
    return result.data[0] if result.data else {}


async def record_decision(debrief_id: str, decision: str, reasoning: str, decided_by: str) -> None:
    if decision not in ("advance", "reject", "hold"):
        raise ValueError("decision must be advance | reject | hold")
    from datetime import datetime, timezone
    db = await _db()
    await db.table("debriefs").update({
        "status": "decided",
        "decision": decision,
        "decision_reasoning": reasoning,
        "decided_by": decided_by,
        "decided_at": datetime.now(timezone.utc).isoformat(),
    }).eq("id", debrief_id).execute()
