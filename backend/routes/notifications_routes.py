"""
Notifications + saved-searches routes. Audit D4.

Authenticated endpoints (user-scoped):
  GET   /notifications              — list user's notifications (paginated)
  PATCH /notifications/{id}/read    — mark one read
  POST  /notifications/read-all     — mark every unread row read

  GET   /saved-searches             — list user's saved searches
  POST  /saved-searches             — create one
  PATCH /saved-searches/{id}        — toggle is_active / rename
  DELETE /saved-searches/{id}       — delete

Cron endpoint (X-Cron-Key auth, no user session):
  POST  /cron/diff-saved-searches   — enqueue a diff_saved_search job for
                                      every is_active saved_search whose
                                      last_run_at is older than the SLA.

All endpoints assume migration 037_job_alerts.sql has been applied.
"""

from __future__ import annotations

import hmac
import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import httpx
from fastapi import APIRouter, Header, HTTPException, Query, Request
from postgrest.exceptions import APIError as PostgrestAPIError
from pydantic import BaseModel, Field

from config.settings import settings
from middleware.auth import get_current_user
from utils.db_auth import db_auth_manager, get_shared_supabase_service_role

logger = logging.getLogger(__name__)

router = APIRouter(tags=["notifications"])


# ── request models ──────────────────────────────────────────────────────────

class SavedSearchCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    query_text: str = Field(..., min_length=1, max_length=500)
    filters: Dict[str, Any] = Field(default_factory=dict)


class SavedSearchUpdateRequest(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=120)
    is_active: Optional[bool] = None


# ── response models ────────────────────────────────────────────────────────

class NotificationListResult(BaseModel):
    """Paginated notifications list. `count` is the total matching rows
    (used by the frontend for `X unread`), not the page size."""

    class Config:
        extra = "allow"

    data: List[Dict[str, Any]] = Field(default_factory=list)
    count: int = 0
    limit: int = 50
    offset: int = 0


class MarkOneReadResult(BaseModel):
    updated: bool


class MarkAllReadResult(BaseModel):
    updated: int = Field(..., ge=0, description="Number of rows flipped to read")


class SavedSearchListResult(BaseModel):
    data: List[Dict[str, Any]] = Field(default_factory=list)
    count: int = 0


class SavedSearchEnvelope(BaseModel):
    """Single saved-search row returned by POST + PATCH /saved-searches.

    `data` is optional because PATCH returns `{"updated": False}` when
    the body had no fields to update — no row to echo back."""

    class Config:
        extra = "allow"

    data: Optional[Dict[str, Any]] = None
    updated: Optional[bool] = None


class SavedSearchDeleteResult(BaseModel):
    deleted: bool


class CronDiffResult(BaseModel):
    """Summary returned by /cron/diff-saved-searches."""

    queued: int = 0
    candidates_scanned: int = 0


# ── helpers ─────────────────────────────────────────────────────────────────

def _verify_cron_key(x_cron_key: Optional[str]) -> None:
    """Constant-time compare against settings.secret_key. Same pattern as digest."""
    if not settings.secret_key or not hmac.compare_digest(
        (x_cron_key or "").encode("utf-8"),
        settings.secret_key.encode("utf-8"),
    ):
        raise HTTPException(status_code=403, detail="Invalid cron key")


def _user_or_401(request: Request):
    user = get_current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Authentication required")
    return user


# ── /notifications ──────────────────────────────────────────────────────────

@router.get("/notifications", response_model=NotificationListResult)
async def list_notifications(
    request: Request,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    unread_only: bool = Query(False),
):
    """Return the user's notifications, newest first.

    Audit D4: replaces the stub on /app/notifications. `count` is the
    user's total notifications matching the unread_only filter (not the
    page size), so the frontend can show "X unread".
    """
    user = _user_or_401(request)
    try:
        query = (
            db_auth_manager.supabase.table("notifications")
            .select("*", count="exact")
            .eq("user_id", user.id)
        )
        if unread_only:
            query = query.is_("read_at", "null")
        result = await (
            query.order("created_at", desc=True)
            .range(offset, offset + limit - 1)
            .execute()
        )
        total = result.count if result.count is not None else len(result.data or [])
        return {
            "data": result.data or [],
            "count": total,
            "limit": limit,
            "offset": offset,
        }
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError):
        logger.exception("NOTIFICATIONS_LIST_ERROR user=%s", user.id[:8])
        raise HTTPException(status_code=500, detail="Failed to load notifications")


@router.patch("/notifications/{notification_id}/read", response_model=MarkOneReadResult)
async def mark_notification_read(notification_id: str, request: Request):
    user = _user_or_401(request)
    try:
        result = await (
            db_auth_manager.supabase.table("notifications")
            .update({"read_at": datetime.now(timezone.utc).isoformat()})
            .eq("id", notification_id)
            .eq("user_id", user.id)
            .is_("read_at", "null")  # idempotent
            .execute()
        )
        return {"updated": bool(result.data)}
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError):
        logger.exception("NOTIFICATION_MARK_READ_ERROR user=%s id=%s", user.id[:8], notification_id)
        raise HTTPException(status_code=500, detail="Failed to mark notification read")


@router.post("/notifications/read-all", response_model=MarkAllReadResult)
async def mark_all_notifications_read(request: Request):
    user = _user_or_401(request)
    try:
        result = await (
            db_auth_manager.supabase.table("notifications")
            .update({"read_at": datetime.now(timezone.utc).isoformat()})
            .eq("user_id", user.id)
            .is_("read_at", "null")
            .execute()
        )
        return {"updated": len(result.data or [])}
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError):
        logger.exception("NOTIFICATIONS_MARK_ALL_READ_ERROR user=%s", user.id[:8])
        raise HTTPException(status_code=500, detail="Failed to mark notifications read")


# ── /saved-searches ─────────────────────────────────────────────────────────

@router.get("/saved-searches", response_model=SavedSearchListResult)
async def list_saved_searches(request: Request):
    user = _user_or_401(request)
    try:
        result = await (
            db_auth_manager.supabase.table("saved_searches")
            .select("id, name, query_text, filters, is_active, last_run_at, created_at")
            .eq("user_id", user.id)
            .order("created_at", desc=True)
            .execute()
        )
        return {"data": result.data or [], "count": len(result.data or [])}
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError):
        logger.exception("SAVED_SEARCHES_LIST_ERROR user=%s", user.id[:8])
        raise HTTPException(status_code=500, detail="Failed to load saved searches")


@router.post("/saved-searches", status_code=201, response_model=SavedSearchEnvelope)
async def create_saved_search(body: SavedSearchCreateRequest, request: Request):
    user = _user_or_401(request)
    try:
        result = await (
            db_auth_manager.supabase.table("saved_searches")
            .insert({
                "user_id": user.id,
                "name": body.name,
                "query_text": body.query_text,
                "filters": body.filters,
            })
            .execute()
        )
        if not result.data:
            raise HTTPException(status_code=500, detail="Failed to create saved search")
        return {"data": result.data[0]}
    except HTTPException:
        raise
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError):
        logger.exception("SAVED_SEARCH_CREATE_ERROR user=%s", user.id[:8])
        raise HTTPException(status_code=500, detail="Failed to create saved search")


@router.patch("/saved-searches/{saved_search_id}", response_model=SavedSearchEnvelope)
async def update_saved_search(
    saved_search_id: str, body: SavedSearchUpdateRequest, request: Request
):
    user = _user_or_401(request)
    patch: Dict[str, Any] = {}
    if body.name is not None:
        patch["name"] = body.name
    if body.is_active is not None:
        patch["is_active"] = body.is_active
    if not patch:
        return {"updated": False}
    try:
        result = await (
            db_auth_manager.supabase.table("saved_searches")
            .update(patch)
            .eq("id", saved_search_id)
            .eq("user_id", user.id)
            .execute()
        )
        if not result.data:
            raise HTTPException(status_code=404, detail="Saved search not found")
        return {"data": result.data[0], "updated": True}
    except HTTPException:
        raise
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError):
        logger.exception("SAVED_SEARCH_UPDATE_ERROR user=%s id=%s", user.id[:8], saved_search_id)
        raise HTTPException(status_code=500, detail="Failed to update saved search")


@router.delete("/saved-searches/{saved_search_id}", response_model=SavedSearchDeleteResult)
async def delete_saved_search(saved_search_id: str, request: Request):
    user = _user_or_401(request)
    try:
        result = await (
            db_auth_manager.supabase.table("saved_searches")
            .delete()
            .eq("id", saved_search_id)
            .eq("user_id", user.id)
            .execute()
        )
        return {"deleted": bool(result.data)}
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError):
        logger.exception("SAVED_SEARCH_DELETE_ERROR user=%s id=%s", user.id[:8], saved_search_id)
        raise HTTPException(status_code=500, detail="Failed to delete saved search")


# ── /cron/diff-saved-searches  (X-Cron-Key, called by GitHub Actions) ───────

@router.post("/cron/diff-saved-searches", status_code=202, response_model=CronDiffResult)
async def cron_diff_saved_searches(
    request: Request,
    x_cron_key: Optional[str] = Header(None, alias="X-Cron-Key"),
    stale_after_hours: int = Query(20, ge=1, le=168),
):
    """Enqueue a diff_saved_search job for every active saved_search whose
    last_run_at is older than stale_after_hours (default 20h — close enough
    to daily that drift from cron timing won't cause back-to-back runs).

    Auth: X-Cron-Key header must match settings.secret_key (constant-time
    compare). Same pattern as /digest/run.
    """
    _verify_cron_key(x_cron_key)

    client, err = await get_shared_supabase_service_role()
    if client is None:
        logger.error("CRON_DIFF_SAVED_SEARCHES_NO_SERVICE_CLIENT err=%s", err)
        raise HTTPException(status_code=500, detail="Service-role client unavailable")

    # Pull active rows that haven't run recently (NULL last_run_at sorts
    # first via the partial index). We don't filter in SQL because we want
    # NULL last_run_at to count as "stale" and Supabase's filter syntax
    # doesn't make that ergonomic; the explicit filter loop below handles it.
    select = await (
        client.table("saved_searches")
        .select("id, user_id, last_run_at")
        .eq("is_active", True)
        .order("last_run_at", desc=False, nullsfirst=True)
        .limit(500)
        .execute()
    )

    cutoff = datetime.now(timezone.utc).timestamp() - (stale_after_hours * 3600)
    candidates: List[Dict[str, Any]] = []
    for row in select.data or []:
        last = row.get("last_run_at")
        if last is None:
            candidates.append(row)
            continue
        try:
            last_dt = datetime.fromisoformat(last.replace("Z", "+00:00"))
            if last_dt.timestamp() <= cutoff:
                candidates.append(row)
        except (ValueError, TypeError):
            candidates.append(row)  # malformed timestamp → treat as stale

    if not candidates:
        return {"queued": 0, "candidates_scanned": len(select.data or [])}

    from services.job_queue import enqueue

    queued = 0
    for row in candidates:
        enq = await enqueue(
            "diff_saved_search",
            {"saved_search_id": row["id"]},
            user_id=row.get("user_id"),
            # One enqueue per (saved_search, hour) so a stuck worker doesn't
            # let the cron re-enqueue duplicates on every run.
            idempotency_key=f"diff:{row['id']}:{datetime.now(timezone.utc).strftime('%Y%m%d%H')}",
            max_attempts=3,
        )
        if enq is not None:
            queued += 1

    logger.info(
        "CRON_DIFF_SAVED_SEARCHES_QUEUED queued=%d candidates=%d total_active=%d",
        queued, len(candidates), len(select.data or []),
    )
    return {"queued": queued, "candidates_scanned": len(select.data or [])}


# ── /cron/sync-predictleads-jobs  (X-Cron-Key, Railway cron every 2 days) ────

class PredictLeadsSyncResult(BaseModel):
    companies_processed: int
    jobs_upserted: int
    errors: int


@router.post("/cron/sync-predictleads-jobs", status_code=202, response_model=PredictLeadsSyncResult)
async def cron_sync_predictleads_jobs(
    x_cron_key: Optional[str] = Header(None, alias="X-Cron-Key"),
    max_companies: int = Query(1000, ge=1, le=5000),
    skip_window_days: int = Query(7, ge=1, le=30),
    job_limit: int = Query(50, ge=1, le=50),
):
    """Delta sync PredictLeads job openings for companies not synced in
    skip_window_days (default 7). Called by Railway cron every 2 days.

    Auth: X-Cron-Key header must match settings.secret_key.
    Returns 202 and runs sync synchronously (Railway cron waits for response).
    """
    _verify_cron_key(x_cron_key)

    if not settings.predictleads_api_key:
        logger.error("CRON_SYNC_PL: PREDICTLEADS_API_KEY not set — skipping")
        raise HTTPException(status_code=503, detail="PredictLeads API key not configured")

    from services.sync.predictleads_sync import run_delta_sync

    logger.info(
        "CRON_SYNC_PL_START max_companies=%d skip_window_days=%d",
        max_companies, skip_window_days,
    )

    result = await run_delta_sync(
        max_companies=max_companies,
        skip_window_days=skip_window_days,
        job_limit=job_limit,
    )

    logger.info(
        "CRON_SYNC_PL_DONE companies=%d jobs=%d errors=%d",
        result["companies_processed"], result["jobs_upserted"], result["errors"],
    )
    return result
