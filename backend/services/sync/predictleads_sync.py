"""
PredictLeads delta sync service.

Fetches fresh job openings for companies not synced in the last N days
and upserts them to the Supabase jobs table.

Called by POST /apiv1/cron/sync-predictleads-jobs (Railway cron, every 2 days).
"""

import asyncio
import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

import httpx

from config.settings import settings

logger = logging.getLogger(__name__)

_PREDICTLEADS_JOB_TIMEOUT = 30.0  # seconds per company API call


def _safe_int(value: Any) -> Optional[int]:
    if value is None:
        return None
    try:
        return int(value)
    except (ValueError, TypeError):
        return None


def _safe_text_list(value: Any) -> Optional[List[str]]:
    if not isinstance(value, list):
        return None
    out = [str(x).strip() for x in value if x is not None and str(x).strip()]
    return out or None


def _parse_iso(date_str: Optional[str]) -> Optional[str]:
    if not date_str:
        return None
    text = str(date_str).strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        return datetime.fromisoformat(text).isoformat()
    except ValueError:
        return None


def _pl_job_to_row(item: Dict[str, Any], company_id: str) -> Dict[str, Any]:
    """Map PredictLeads job opening to Supabase jobs row."""
    attrs = item.get("attributes") or {}
    salary = attrs.get("salary_data") or {}
    onet = attrs.get("onet_data") or {}
    recruiter = attrs.get("recruiter_data") or {}
    contract_types = attrs.get("contract_types")
    loc_data = attrs.get("location_data")

    employment_type = None
    if isinstance(contract_types, list) and contract_types:
        employment_type = ", ".join(str(x) for x in contract_types if x)

    return {
        "company_id": company_id,
        "title": (attrs.get("title") or "").strip() or "(No title)",
        "description": (attrs.get("description") or "").strip() or None,
        "location": (attrs.get("location") or "").strip() or None,
        "location_data": loc_data if isinstance(loc_data, list) else None,
        "seniority": (attrs.get("seniority") or "").strip() or None,
        "categories": attrs.get("categories"),
        "employment_type": employment_type,
        "salary_min": _safe_int(salary.get("salary_low")),
        "salary_max": _safe_int(salary.get("salary_high")),
        "salary_currency": (salary.get("salary_currency") or "").strip() or None,
        "salary_min_usd": _safe_int(salary.get("salary_low_usd")),
        "salary_max_usd": _safe_int(salary.get("salary_high_usd")),
        "salary_time_unit": (salary.get("salary_time_unit") or "").strip() or None,
        "language": (attrs.get("language") or "").strip() or None,
        "source_url": (attrs.get("url") or "").strip() or None,
        "first_seen_at": _parse_iso(attrs.get("first_seen_at")),
        "posted_at": _parse_iso(attrs.get("posted_at")),
        "last_seen_at": _parse_iso(attrs.get("last_seen_at")),
        "status": (attrs.get("status") or "").strip() or "open",
        "onet_code": onet.get("code"),
        "onet_family": onet.get("family"),
        "onet_occupation": onet.get("occupation_name"),
        "tags": _safe_text_list(attrs.get("tags")),
        "recruiter_name": (recruiter.get("name") or "").strip() or None,
        "recruiter_title": (recruiter.get("title") or "").strip() or None,
        "recruiter_contact": None,  # stripped for privacy
    }


async def _fetch_jobs_for_company(
    client: httpx.AsyncClient,
    pl_company_id: str,
    job_limit: int,
) -> List[Dict[str, Any]]:
    """Call PredictLeads job openings endpoint for one company."""
    url = f"{settings.predictleads_base_url}/companies/{pl_company_id}/job_openings"
    try:
        resp = await client.get(
            url,
            params={"limit": job_limit},
            timeout=_PREDICTLEADS_JOB_TIMEOUT,
        )
        resp.raise_for_status()
        data = resp.json()
        return data.get("data") or []
    except httpx.HTTPStatusError as e:
        if e.response.status_code == 404:
            return []  # company not found in PL — skip silently
        logger.warning("PL API error for company %s: %s", pl_company_id, e)
        return []
    except Exception as e:
        logger.warning("PL fetch failed for company %s: %s", pl_company_id, e)
        return []


async def run_delta_sync(
    max_companies: int = 1000,
    skip_window_days: int = 7,
    job_limit: int = 50,
    delay_seconds: float = 0.3,
) -> Dict[str, int]:
    """
    Delta sync: fetch fresh jobs for companies not synced in skip_window_days.
    Returns summary dict with companies_processed, jobs_upserted, errors.
    """
    from utils.db_auth import get_shared_supabase_service_role

    if not settings.predictleads_api_key:
        logger.error("PREDICTLEADS_API_KEY not configured — sync aborted")
        return {"companies_processed": 0, "jobs_upserted": 0, "errors": 1}

    client_supa, supa_err = await get_shared_supabase_service_role()
    if not client_supa:
        logger.error("Supabase service role unavailable for PredictLeads sync: %s", supa_err)
        return {"companies_processed": 0, "jobs_upserted": 0, "errors": 1}

    # Query stale companies
    cutoff = (datetime.now(timezone.utc) - timedelta(days=skip_window_days)).isoformat()
    result = await client_supa.table("companies").select(
        "id, company_id, name, has_active_jobs, last_job_sync_at"
    ).not_.is_("company_id", "null").or_(
        f"last_job_sync_at.is.null,last_job_sync_at.lt.{cutoff}"
    ).order("last_job_sync_at", desc=False, nullsfirst=True).limit(max_companies).execute()

    rows = result.data or []
    total = len(rows)
    logger.info("PL_SYNC_START: %d companies to sync (cutoff=%s)", total, cutoff[:10])

    companies_processed = 0
    jobs_upserted = 0
    errors = 0

    headers = {
        "X-Api-Key": settings.predictleads_api_key,
        "X-Api-Token": settings.predictleads_api_token,
        "Content-Type": "application/json",
    }

    async with httpx.AsyncClient(headers=headers) as http:
        for idx, company in enumerate(rows, 1):
            supabase_id = company.get("id")
            pl_id = company.get("company_id")
            name = company.get("name", "Unknown")

            if not pl_id:
                continue

            # Fetch jobs from PredictLeads
            pl_jobs = await _fetch_jobs_for_company(http, pl_id, job_limit)
            job_rows = [_pl_job_to_row(j, supabase_id) for j in pl_jobs]

            # Upsert jobs to Supabase
            upserted = 0
            if job_rows:
                try:
                    await client_supa.table("jobs").upsert(
                        job_rows,
                        on_conflict="company_id,source_url",
                    ).execute()
                    upserted = len(job_rows)
                    jobs_upserted += upserted
                except Exception as e:
                    logger.error("PL_SYNC_UPSERT_ERROR company=%s: %s", name, e)
                    errors += 1

            # Update company sync timestamp and has_active_jobs
            has_active = any(
                j.get("attributes", {}).get("status") == "open" for j in pl_jobs
            )
            try:
                await client_supa.table("companies").update({
                    "last_job_sync_at": datetime.now(timezone.utc).isoformat(),
                    "has_active_jobs": has_active,
                }).eq("id", supabase_id).execute()
            except Exception as e:
                logger.warning("PL_SYNC_TIMESTAMP_ERROR company=%s: %s", name, e)

            companies_processed += 1

            if idx % 100 == 0:
                logger.info(
                    "PL_SYNC_PROGRESS: %d/%d companies, %d jobs so far",
                    idx, total, jobs_upserted,
                )

            await asyncio.sleep(delay_seconds)

    logger.info(
        "PL_SYNC_COMPLETE: companies=%d jobs=%d errors=%d",
        companies_processed, jobs_upserted, errors,
    )
    return {
        "companies_processed": companies_processed,
        "jobs_upserted": jobs_upserted,
        "errors": errors,
    }
