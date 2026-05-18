"""
Centralized audit logging for security events.
Writes to audit_logs table when DB is available; otherwise keeps in-memory buffer.
"""

import asyncio
import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import httpx
from postgrest.exceptions import APIError as PostgrestAPIError
logger = logging.getLogger(__name__)

# In-memory fallback when DB is unavailable (max 1000 events)
_memory_log: List[Dict[str, Any]] = []
_MEMORY_LOG_MAX = 1000


def log_audit_event(
    action: str,
    actor_id: str,
    actor_email: str,
    target_type: str,
    target_id: Optional[str] = None,
    details: Optional[Dict[str, Any]] = None,
    ip_address: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """
    Log an audit event. Tries DB (audit_logs table) first; falls back to in-memory.
    """
    event = {
        "id": None,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "action": action,
        "actor": {"id": actor_id, "email": actor_email},
        "target": {"type": target_type, "id": target_id},
        "details": details or {},
        "ip_address": ip_address,
    }
    # Try DB insert — fire-and-forget via asyncio task since the client is async.
    # Falls through to in-memory if no event loop is running (e.g. CLI/scripts).
    try:
        from utils.db_auth import db_auth_manager
        if db_auth_manager.supabase and db_auth_manager.is_available():
            row = {
                "action": action[:100],
                "actor_id": str(actor_id) if actor_id else None,
                "actor_email": (actor_email or "")[:255],
                "target_type": (target_type or "")[:50],
                "target_id": str(target_id)[:255] if target_id else None,
                "details": details or {},
                "ip_address": ip_address,
            }

            async def _insert():
                try:
                    r = await db_auth_manager.supabase.table("audit_logs").insert(row).execute()
                    if r.data and len(r.data) > 0:
                        logger.info("AUDIT: %s by user=%s on %s", action, (actor_id or "")[:8], target_type)
                except Exception:
                    pass  # Best-effort — never block caller on audit failure

            try:
                loop = asyncio.get_running_loop()
                loop.create_task(_insert())
                return event
            except RuntimeError:
                pass  # No running loop — fall through to in-memory
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        logger.debug("Audit DB insert failed, using memory: %s", e)
    # Fallback: in-memory
    event["id"] = str(len(_memory_log) + 1)
    _memory_log.insert(0, event)
    if len(_memory_log) > _MEMORY_LOG_MAX:
        _memory_log.pop()
    logger.info("AUDIT: %s by user=%s on %s", action, (actor_id or "")[:8], target_type)
    return event


async def get_audit_events(
    limit: int = 50,
    offset: int = 0,
    action_filter: Optional[str] = None,
    actor_filter: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Return audit events: from DB if available and table exists, else from memory.
    """
    try:
        from utils.db_auth import db_auth_manager
        from utils.sql import escape_ilike
        if db_auth_manager.supabase and db_auth_manager.is_available():
            q = db_auth_manager.supabase.table("audit_logs").select("*", count="exact").order("created_at", desc=True)
            if action_filter:
                # SEC: escape ILIKE wildcards in admin-supplied filters; an
                # action_filter="%" would return every audit row.
                q = q.ilike("action", f"%{escape_ilike(action_filter)}%")
            if actor_filter:
                q = q.ilike("actor_email", f"%{escape_ilike(actor_filter)}%")
            r = await q.range(offset, offset + limit - 1).execute()
            rows = r.data or []
            total = getattr(r, "count", None) if r else None
            if total is None:
                total = len(rows)
            # Normalize to same shape as in-memory (actor.email, etc.)
            logs = []
            for row in rows:
                logs.append({
                    "id": row.get("id"),
                    "timestamp": (row.get("created_at") or "").replace("Z", "+00:00"),
                    "action": row.get("action"),
                    "actor": {"id": row.get("actor_id"), "email": row.get("actor_email")},
                    "target": {"type": row.get("target_type"), "id": row.get("target_id")},
                    "details": row.get("details") or {},
                    "ip_address": row.get("ip_address"),
                })
            return {"logs": logs, "total": total or len(logs), "source": "database"}
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; audit reads should degrade on expected transport/DB issues.
        logger.debug("Audit DB read failed, using memory: %s", e)
    # In-memory
    filtered = list(_memory_log)
    if action_filter:
        filtered = [e for e in filtered if action_filter.lower() in (e.get("action") or "").lower()]
    if actor_filter:
        filtered = [e for e in filtered if actor_filter.lower() in (e.get("actor", {}).get("email") or "").lower()]
    total = len(filtered)
    paginated = filtered[offset : offset + limit]
    return {"logs": paginated, "total": total, "source": "memory"}
