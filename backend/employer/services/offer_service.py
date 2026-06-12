"""Offer Service — Plan 2a Sprint 5 S5-08."""
from __future__ import annotations
import logging
from typing import Any, Dict, Optional
logger = logging.getLogger(__name__)

OFFER_STATUSES = ("draft", "sent", "negotiating", "accepted", "declined")
EVENT_TYPES = ("created", "revised", "approved", "sent", "countered", "accepted", "declined")


async def _db():
    from utils.db_auth import get_shared_supabase_service_role
    c, e = await get_shared_supabase_service_role()
    if c is None:
        raise RuntimeError(f"DB unavailable: {e}")
    return c


async def create_offer(role_id: str, candidate_hash: str, created_by: str, **fields) -> Dict[str, Any]:
    db = await _db()
    row = {"role_id": role_id, "candidate_hash": candidate_hash, "created_by": created_by, "status": "draft", **fields}
    result = await db.table("offers").insert(row).execute()
    offer = result.data[0] if result.data else {}
    if offer.get("id"):
        await db.table("offer_events").insert({"offer_id": offer["id"], "event_type": "created", "created_by": created_by}).execute()
    return offer


async def update_offer(offer_id: str, updated_by: str, **fields) -> Dict[str, Any]:
    db = await _db()
    result = await db.table("offers").update(fields).eq("id", offer_id).execute()
    await db.table("offer_events").insert({"offer_id": offer_id, "event_type": "revised", "created_by": updated_by}).execute()
    return result.data[0] if result.data else {}


async def record_event(offer_id: str, event_type: str, created_by: str, details: str = "") -> None:
    if event_type not in EVENT_TYPES:
        raise ValueError(f"event_type must be one of {EVENT_TYPES}")
    db = await _db()
    await db.table("offer_events").insert({"offer_id": offer_id, "event_type": event_type, "details": details or None, "created_by": created_by}).execute()
    if event_type == "accepted":
        await db.table("offers").update({"status": "accepted"}).eq("id", offer_id).execute()
    elif event_type == "declined":
        await db.table("offers").update({"status": "declined"}).eq("id", offer_id).execute()


async def get_offer_events(offer_id: str):
    db = await _db()
    r = await db.table("offer_events").select("*").eq("offer_id", offer_id).order("created_at").execute()
    return r.data or []
