"""
Data retention + age verification routes. Audit B3.

Endpoints:
  POST /cron/purge-old-data    — X-Cron-Key auth, deletes rows older than
                                  the retention window from logs tables.
  POST /user/confirm-age       — authenticated user confirms age 16+ (EU)
                                  / parental consent for under-16.
"""

from __future__ import annotations

import hmac
import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

import httpx
from fastapi import APIRouter, Header, HTTPException, Request
from postgrest.exceptions import APIError as PostgrestAPIError
from pydantic import BaseModel, Field

from config.settings import settings
from middleware.auth import get_current_user
from utils.db_auth import db_auth_manager, get_shared_supabase_service_role

logger = logging.getLogger(__name__)

router = APIRouter(tags=["retention"])

# Audit B3: privacy policy promises 12-month retention for conversation
# logs. The cron purges this many days back. Tunable via env if/when the
# policy text changes; default matches the published number.
DEFAULT_RETENTION_DAYS = 365

# Tables purged by the cron. Each entry maps a table name to the
# timestamp column we filter on. Only logs / telemetry tables are
# purged — never user-facing records like saved_companies, sent_emails,
# user_profiles, etc.
_RETENTION_TABLES = (
    ("conversation_sessions", "created_at"),
    ("interaction_logs", "timestamp"),  # this table uses 'timestamp' not 'created_at'
    ("text_llm_calls", "created_at"),
)


# Jobs go stale after this many days without a PredictLeads update.
_JOB_STALE_DAYS = int(
    __import__("os").getenv("JOB_STALE_DAYS", "30")
)


# ---- Response models ---- #

class MarkStaleJobsResult(BaseModel):
    """Summary from the stale-jobs cron."""
    stale_cutoff: str
    jobs_marked_stale: int
    companies_affected: int
    stale_days: int


class PurgeOldDataResult(BaseModel):
    """Per-table delete summary from the retention cron."""

    class Config:
        extra = "allow"

    cutoff: str
    tables: Dict[str, Any] = Field(default_factory=dict)
    total_deleted: int = 0
    retention_days: int


class ConfirmAgeResult(BaseModel):
    """Echo of which timestamps got server-stamped."""

    class Config:
        extra = "allow"

    success: bool
    age_verified_at: Optional[str] = None
    parental_consent_given_at: Optional[str] = None
    date_of_birth: Optional[str] = None


def _verify_cron_key(x_cron_key: Optional[str]) -> None:
    if not settings.secret_key or not hmac.compare_digest(
        (x_cron_key or "").encode("utf-8"),
        settings.secret_key.encode("utf-8"),
    ):
        raise HTTPException(status_code=403, detail="Invalid cron key")


@router.post("/cron/purge-old-data", status_code=200, response_model=PurgeOldDataResult)
async def purge_old_data(
    request: Request,
    x_cron_key: Optional[str] = Header(None, alias="X-Cron-Key"),
    retention_days: int = DEFAULT_RETENTION_DAYS,
) -> Dict[str, Any]:
    """Delete rows older than `retention_days` from the logs tables.

    Authentication: X-Cron-Key matched against settings.secret_key
    (constant-time). Same pattern as digest + saved-search crons.

    Caps retention_days to [30, 3650] to prevent accidental near-future
    or pre-epoch cutoffs.

    Returns per-table delete counts so the GHA workflow summary can
    surface "purged N rows from X" without parsing logs.
    """
    _verify_cron_key(x_cron_key)

    if retention_days < 30 or retention_days > 3650:
        raise HTTPException(
            status_code=400,
            detail=f"retention_days must be in [30, 3650] — got {retention_days}",
        )

    client, err = await get_shared_supabase_service_role()
    if client is None:
        logger.error("PURGE_NO_SERVICE_CLIENT err=%s", err)
        raise HTTPException(status_code=500, detail="Service-role client unavailable")

    cutoff = (datetime.now(timezone.utc) - timedelta(days=retention_days)).isoformat()
    results: Dict[str, Any] = {"cutoff": cutoff, "tables": {}}

    for table_name, ts_column in _RETENTION_TABLES:
        try:
            # PostgREST .delete() requires a filter; .lt() on the timestamp
            # column does the heavy lifting. Returns the deleted rows so we
            # can count them (subject to PostgREST `count` semantics).
            resp = await (
                client.table(table_name)
                .delete()
                .lt(ts_column, cutoff)
                .execute()
            )
            count = len(resp.data or [])
            results["tables"][table_name] = {"deleted": count}
            logger.info(
                "RETENTION_PURGE_OK table=%s deleted=%d cutoff=%s",
                table_name, count, cutoff,
            )
        except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
            # Don't bubble — one table's failure shouldn't prevent the others
            # from purging. The GHA summary highlights any failures so they
            # get fixed before the next run.
            logger.exception("RETENTION_PURGE_FAILED table=%s", table_name)
            results["tables"][table_name] = {"error": str(e)[:200]}

    total_deleted = sum(
        (v.get("deleted") or 0)
        for v in results["tables"].values()
        if isinstance(v, dict)
    )
    results["total_deleted"] = total_deleted
    results["retention_days"] = retention_days
    return results


# ── Age verification ────────────────────────────────────────────────────────

class ConfirmAgeRequest(BaseModel):
    is_16_or_older: bool = Field(
        ..., description="User confirms they are 16+ (EU GDPR Art 8 threshold)."
    )
    date_of_birth: Optional[str] = Field(
        None, description="ISO date (YYYY-MM-DD). Optional — user may decline to share."
    )
    parental_consent_given: bool = Field(
        default=False,
        description="For under-16 users: parent/guardian has provided consent.",
    )


@router.post("/user/confirm-age", status_code=200, response_model=ConfirmAgeResult)
async def confirm_age(body: ConfirmAgeRequest, request: Request) -> Dict[str, Any]:
    """Record the user's age confirmation. Audit B3.

    Server-stamps the timestamps so a client can't backdate consent.
    Either age_verified_at OR parental_consent_given_at is set
    (mutually exclusive in practice — an over-16 user doesn't need
    parental consent).

    Under-16 users MUST submit parental_consent_given=true to use the
    service per GDPR Art 8 (the same threshold applies for COPPA-13 in
    the US — we use 16 globally to be safe). If they submit
    parental_consent_given=false the request is rejected so the
    frontend can route them to a parental-consent flow.
    """
    user = get_current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Authentication required")

    if not body.is_16_or_older and not body.parental_consent_given:
        raise HTTPException(
            status_code=400,
            detail=(
                "Under-16 users need parental consent before using the service. "
                "Set parental_consent_given=true after a parent has confirmed."
            ),
        )

    now_iso = datetime.now(timezone.utc).isoformat()
    update: Dict[str, Any] = {}
    if body.is_16_or_older:
        update["age_verified_at"] = now_iso
    else:
        update["parental_consent_given_at"] = now_iso
    if body.date_of_birth:
        # Pydantic doesn't strict-parse YYYY-MM-DD here; cheap validation:
        try:
            datetime.strptime(body.date_of_birth, "%Y-%m-%d")
            update["date_of_birth"] = body.date_of_birth
        except ValueError:
            raise HTTPException(
                status_code=400,
                detail="date_of_birth must be ISO YYYY-MM-DD",
            )

    try:
        # Use upsert in case the user_profiles row doesn't exist yet.
        result = await (
            db_auth_manager.supabase.table("user_profiles")
            .update(update)
            .eq("user_id", user.id)
            .execute()
        )
        if not result.data:
            # No existing profile — insert minimal row.
            await db_auth_manager.supabase.table("user_profiles").insert({
                "user_id": user.id,
                **update,
            }).execute()
        logger.info(
            "AGE_CONFIRMED user=%s over16=%s parental_consent=%s",
            user.id[:8], body.is_16_or_older, body.parental_consent_given,
        )
        return {"success": True, **update}
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError):
        logger.exception("AGE_CONFIRM_ERROR user=%s", user.id[:8])
        raise HTTPException(status_code=500, detail="Failed to record age confirmation")


# ── Job staleness ────────────────────────────────────────────────────────────

@router.post("/cron/mark-stale-jobs", status_code=200, response_model=MarkStaleJobsResult)
async def mark_stale_jobs(
    request: Request,
    x_cron_key: Optional[str] = Header(None, alias="X-Cron-Key"),
    stale_days: int = _JOB_STALE_DAYS,
) -> Dict[str, Any]:
    """Mark jobs not seen by PredictLeads in `stale_days` as 'stale'.

    Stale jobs are excluded from company search results (the retriever
    already filters by last_seen_at cutoff, but this update keeps
    open_job_count accurate and gives the data team a clean status field).

    Authentication: X-Cron-Key header (same pattern as purge-old-data).
    Run daily or every 3 days — aligns with the PredictLeads ingestion cadence.

    Returns summary counts for cron run logging.
    """
    _verify_cron_key(x_cron_key)

    if stale_days < 7 or stale_days > 365:
        raise HTTPException(
            status_code=400,
            detail=f"stale_days must be in [7, 365] — got {stale_days}",
        )

    client, err = await get_shared_supabase_service_role()
    if client is None:
        logger.error("MARK_STALE_JOBS_NO_CLIENT err=%s", err)
        raise HTTPException(status_code=500, detail="Service-role client unavailable")

    cutoff = (datetime.now(timezone.utc) - timedelta(days=stale_days)).isoformat()

    try:
        # Find open jobs not seen since the cutoff.
        stale_result = await (
            client.table("jobs")
            .select("id, company_id")
            .eq("status", "open")
            .lt("last_seen_at", cutoff)
            .execute()
        )
        stale_jobs = stale_result.data or []

        if not stale_jobs:
            logger.info("MARK_STALE_JOBS: no stale jobs found (cutoff=%s)", cutoff)
            return {
                "stale_cutoff": cutoff,
                "jobs_marked_stale": 0,
                "companies_affected": 0,
                "stale_days": stale_days,
            }

        stale_ids = [j["id"] for j in stale_jobs]
        affected_company_ids = list({j["company_id"] for j in stale_jobs})

        # Mark them stale in one batch.
        await client.table("jobs").update({"status": "stale"}).in_("id", stale_ids).execute()

        logger.info(
            "MARK_STALE_JOBS: marked %d jobs stale across %d companies (cutoff=%s)",
            len(stale_ids), len(affected_company_ids), cutoff,
        )
        return {
            "stale_cutoff": cutoff,
            "jobs_marked_stale": len(stale_ids),
            "companies_affected": len(affected_company_ids),
            "stale_days": stale_days,
        }

    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        logger.exception("MARK_STALE_JOBS_ERROR")
        raise HTTPException(status_code=500, detail=f"Failed to mark stale jobs: {e!r}")

