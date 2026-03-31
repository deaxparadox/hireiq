# backend/services/saved_companies_refresh.py
"""
Re-run canonical tiering for a user's saved companies after profile changes (Sprint 3 Story 15).

Persists updated tier, scores, and job-match metadata into `saved_companies.company_data`
so the CRM / kanban reflects the richer resume-backed profile.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional, Tuple

import httpx
from postgrest.exceptions import APIError as PostgrestAPIError

logger = logging.getLogger(__name__)

MAX_SAVED_TO_REFRESH = 200


def _row_to_tiering_company(row: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Build a company dict suitable for `compute_company_tiers` from a saved row."""
    cd = row.get("company_data")
    if not isinstance(cd, dict) or not cd.get("name"):
        return None
    out = dict(cd)
    cid = row.get("company_id")
    if cid:
        sc = str(cid)
        out["id"] = sc
        out["company_id"] = sc
        src = row.get("source") or out.get("source") or "db"
        out["source"] = src if src in ("db", "llm") else "db"
    else:
        out["source"] = "llm"
    return out


def _merge_tier_into_saved_card(existing: Dict[str, Any], tiered: Dict[str, Any]) -> Dict[str, Any]:
    """Overlay tiering outputs onto the stored card; preserve marketing copy and static fields."""
    merged = dict(existing)
    for k in (
        "tier",
        "composite_score",
        "agent_action",
        "tier_reason",
        "is_verified",
        "has_matching_jobs",
        "matching_job_count",
        "has_open_jobs",
        "role_match_job_count",
        "skills_match_job_count",
        "jobs_by_class",
        "overall_score",
        "relevance_score",
        "opportunity_score",
        "opportunity_label",
    ):
        if k in tiered and tiered[k] is not None:
            merged[k] = tiered[k]
    mj = tiered.get("matching_jobs")
    if isinstance(mj, list):
        merged["matching_jobs"] = mj[:25]
    elif mj is None and "matching_jobs" in tiered:
        merged["matching_jobs"] = tiered.get("matching_jobs")
    return merged


def _matching_context(full_profile: Dict[str, Any]) -> Dict[str, Any]:
    from models.profile import get_candidate_and_brief_from_profile

    brief = get_candidate_and_brief_from_profile(full_profile)
    q = full_profile.get("target_industry") or full_profile.get("target_role") or "profile"
    return {
        "origin": "matches",
        "query": str(q),
        "intent": "saved_companies_refresh",
        "user_profile": brief,
        "filters": {
            "target_industry": full_profile.get("target_industry"),
            "target_role": full_profile.get("target_role"),
            "target_location": full_profile.get("target_location"),
            "skills": full_profile.get("resume_skills"),
        },
    }


async def refresh_saved_companies_after_profile_update(user_id: str) -> None:
    """
    Load saved rows, re-tier with current profile, write merged `company_data` back.

    Only DB-backed saves (`company_id` set) get job-based tier updates; LLM-only cards are unchanged.
    """
    from utils.db_auth import db_auth_manager, get_user_profile
    from services.tiering.company_tiering_service import compute_company_tiers

    if not db_auth_manager.is_available():
        return

    profile = await get_user_profile(user_id)
    if not profile:
        return

    try:
        res = (
            db_auth_manager.supabase.table("saved_companies")
            .select("id, company_id, source, company_data")
            .eq("user_id", user_id)
            .limit(MAX_SAVED_TO_REFRESH)
            .execute()
        )
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Refresh is best-effort; suppress expected DB/transport/shape failures.
        logger.warning("saved_companies_refresh: select failed: %s", e)
        return

    rows: List[Dict[str, Any]] = res.data or []
    if not rows:
        return

    triples: List[Tuple[str, Dict[str, Any], Dict[str, Any]]] = []
    for row in rows:
        cd = row.get("company_data")
        if not isinstance(cd, dict):
            continue
        c = _row_to_tiering_company(row)
        if c:
            triples.append((str(row["id"]), dict(cd), c))

    if not triples:
        return

    companies = [t[2] for t in triples]
    ctx = _matching_context(profile)

    try:
        tiered_list = await compute_company_tiers(
            companies,
            ctx,  # MatchingContext
            explicit_fields=set(),
            max_companies=max(len(companies), 1),
        )
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Refresh is best-effort; suppress expected DB/transport/shape failures.
        logger.warning("saved_companies_refresh: compute_company_tiers failed: %s", e)
        return

    tiered_by_id: Dict[str, Dict[str, Any]] = {}
    for tc in tiered_list:
        cid = str(tc.get("company_id") or tc.get("id") or "")
        if cid:
            tiered_by_id[cid] = tc

    updated = 0
    for saved_id, original_cd, company in triples:
        cid = company.get("company_id") or company.get("id")
        if not cid:
            continue
        tc = tiered_by_id.get(str(cid))
        if not tc:
            continue
        new_cd = _merge_tier_into_saved_card(original_cd, tc)
        try:
            db_auth_manager.supabase.table("saved_companies").update({"company_data": new_cd}).eq(
                "id", saved_id
            ).eq("user_id", user_id).execute()
            updated += 1
        except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Refresh is best-effort; suppress expected DB/transport/shape failures.
            logger.debug("saved_companies_refresh: update id=%s failed: %s", saved_id, e)

    if updated:
        logger.info("saved_companies_refresh: user=%s updated=%s rows", user_id, updated)
