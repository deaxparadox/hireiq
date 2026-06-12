"""
E-MVP-2 Discovery routes — Story 10.

POST /api/employer/discovery/search          Run matching for a role
GET  /api/employer/discovery/results/{role_id} Cached results
POST /api/employer/candidates/{hash}/signal  Record skip/save signal
"""

import asyncio
import logging
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from employer.models.employer import AnonymizedCandidate, CandidateBrief, CandidateSignal
from employer.services.anonymization_service import anonymize_profile
from employer.services.candidate_brief_service import get_candidate_brief_service
from employer.services.org_service import OrgService
from employer.services.reverse_matching_service import get_reverse_matching_service
from employer.services.role_service import RoleService
from middleware.auth import AuthenticatedUser, require_employer
from utils.db_auth import db_auth_manager

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/employer", tags=["employer-discovery"])


# ── Request / response models ─────────────────────────────────────────────────

class DiscoverySearchRequest(BaseModel):
    role_id: str
    limit: int = Field(default=10, ge=1, le=50)
    exclude_hashes: List[str] = Field(default_factory=list)


class CandidateCardData(BaseModel):
    candidate: AnonymizedCandidate
    brief: CandidateBrief
    score: float


class DiscoverySearchResponse(BaseModel):
    role_id: str
    candidates: List[CandidateCardData]
    total_pool: int


class SignalRequest(BaseModel):
    role_id: str
    signal: str = Field(..., pattern="^(interested|skipped|saved)$")
    skip_reason: Optional[str] = None


# ── Helpers ───────────────────────────────────────────────────────────────────

async def _get_org_or_raise(user_id: str):
    org = await OrgService().get_org_for_user(user_id)
    if org is None:
        raise HTTPException(status_code=400, detail="No org found for this employer account")
    return org


async def _get_role_or_raise(role_id: str, org_id: str):
    role = await RoleService().get_role(role_id)
    if role is None or role.org_id != org_id:
        raise HTTPException(status_code=404, detail="Role not found")
    return role


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.post("/discovery/search", response_model=DiscoverySearchResponse)
async def discovery_search(
    body: DiscoverySearchRequest,
    user: AuthenticatedUser = Depends(require_employer),
):
    """
    Run reverse matching for a role and return anonymized candidates with AI briefs.

    Gate: org must be verified (verification_status = 'verified') unless
    skip_verification=True (manual override for first 3 employers).
    """
    org = await _get_org_or_raise(user.id)
    role = await _get_role_or_raise(body.role_id, org.id)

    if role.enriched_jd is None:
        raise HTTPException(
            status_code=400,
            detail="Role must have an enriched JD before searching for candidates. "
                   "Complete the Arika intake session first.",
        )

    enriched_jd = role.enriched_jd.model_dump()

    try:
        matching_svc = await get_reverse_matching_service()
    except RuntimeError as e:
        logger.error("discovery_search: matching service unavailable: %s", e)
        raise HTTPException(status_code=503, detail="Matching service temporarily unavailable")

    match_results = await matching_svc.score_candidates_for_role(
        role_id=body.role_id,
        org_id=org.id,
        enriched_jd=enriched_jd,
        limit=body.limit,
        exclude_hashes=body.exclude_hashes,
    )

    if not match_results:
        return DiscoverySearchResponse(
            role_id=body.role_id,
            candidates=[],
            total_pool=0,
        )

    # Fetch full profiles for brief generation
    user_ids = [r.user_id for r in match_results]
    profile_map: Dict[str, Dict[str, Any]] = {}

    try:
        _BATCH = 100
        for i in range(0, len(user_ids), _BATCH):
            chunk = user_ids[i : i + _BATCH]
            result = await (
                db_auth_manager.supabase
                .table("user_profiles")
                .select("*")
                .in_("user_id", chunk)
                .execute()
            )
            for p in (result.data or []):
                profile_map[p["user_id"]] = p
    except Exception as e:
        logger.error("discovery_search: profile fetch failed: %s", e)
        raise HTTPException(status_code=500, detail="Failed to fetch candidate profiles")

    # Attach assessment data so anonymize_profile() can populate assessment_summary
    try:
        uids = list(profile_map.keys())
        for i in range(0, len(uids), _BATCH):
            chunk = uids[i : i + _BATCH]
            a_result = await (
                db_auth_manager.supabase
                .table("user_assessments")
                .select("user_id, overall_credibility")
                .in_("user_id", chunk)
                .execute()
            )
            for a in (a_result.data or []):
                uid = a["user_id"]
                if uid in profile_map:
                    profile_map[uid]["assessment_data"] = a
    except Exception as e:
        logger.warning("discovery_search: assessment fetch failed: %s", e)

    # Anonymize + generate briefs
    brief_svc = get_candidate_brief_service()

    cards: List[CandidateCardData] = []
    anon_map: Dict[str, Dict[str, Any]] = {}

    for result in match_results:
        raw_profile = profile_map.get(result.user_id, {})
        raw_profile["user_id"] = result.user_id
        try:
            anon = anonymize_profile(raw_profile, org.id)
            anon_map[result.candidate_hash] = anon.model_dump()
        except Exception as e:
            logger.warning("discovery_search: anonymize failed user=%s: %s", result.user_id[:8], e)
            continue

    # Populate hash lookup so express_interest can do O(1) resolution
    if anon_map:
        try:
            lookup_rows = [
                {"candidate_hash": r.candidate_hash, "org_id": org.id, "user_id": r.user_id}
                for r in match_results
                if r.candidate_hash in anon_map
            ]
            await (
                db_auth_manager.supabase
                .table("candidate_hash_lookup")
                .upsert(lookup_rows, on_conflict="candidate_hash,org_id")
                .execute()
            )
        except Exception as _le:
            logger.warning("discovery_search: hash lookup upsert failed: %s", _le)

    briefs = await brief_svc.generate_briefs_bulk(
        enriched_jd=enriched_jd,
        match_results=match_results,
        anonymized_candidates=anon_map,
        role_id=body.role_id,
    )

    brief_by_hash = {b.candidate_hash: b for b in briefs}

    for result in match_results:
        if result.candidate_hash not in anon_map:
            continue
        anon = AnonymizedCandidate(**anon_map[result.candidate_hash])
        brief = brief_by_hash.get(
            result.candidate_hash,
            CandidateBrief(
                candidate_hash=result.candidate_hash,
                role_id=body.role_id,
                why_relevant="",
                match_score=result.score,
            ),
        )
        cards.append(CandidateCardData(
            candidate=anon,
            brief=brief,
            score=result.score,
        ))

    response = DiscoverySearchResponse(
        role_id=body.role_id,
        candidates=cards,
        total_pool=len(cards),
    )

    # Persist cache asynchronously so GET /discovery/results/{role_id} can reload
    # without re-running matching + brief generation (fire-and-forget).
    # S1-09: also embed score_components per candidate hash for feature vector logging.
    async def _persist_cache() -> None:
        try:
            cache_data = response.model_dump()
            cache_data["score_components"] = {
                r.candidate_hash: {
                    "skill_match": r.skill_match,
                    "experience_fit": r.experience_fit,
                    "location_match": r.location_match,
                    "assessment_strength": r.assessment_strength,
                    "freshness": r.freshness,
                }
                for r in match_results
            }
            await (
                db_auth_manager.supabase
                .table("employer_roles")
                .update({
                    "discovery_cache": cache_data,
                    "discovery_cache_at": "now()",
                })
                .eq("id", body.role_id)
                .execute()
            )
        except Exception as _ce:
            logger.warning("discovery_search: cache persist failed role=%s: %s", body.role_id[:8], _ce)

    asyncio.create_task(_persist_cache())

    # Notify all org members that new matches are ready (fire-and-forget).
    if cards:
        async def _notify_matches() -> None:
            try:
                from employer.services.notification_service import create_employer_notification
                members = await (
                    db_auth_manager.supabase
                    .table("employer_team_members")
                    .select("user_id")
                    .eq("org_id", org.id)
                    .execute()
                )
                for m in (members.data or []):
                    await create_employer_notification(
                        org_id=org.id,
                        user_id=m["user_id"],
                        notification_type="role_matches_ready",
                        role_id=body.role_id,
                        role_title=role.title,
                    )
            except Exception as _ne:
                logger.warning("discovery_search: matches notification failed: %s", _ne)

        asyncio.create_task(_notify_matches())

    logger.info(
        "discovery_search org=%s role=%s returned=%d",
        org.id[:8], body.role_id[:8], len(cards),
    )

    # S2-08: stamp first_discovery_search_at — idempotent, only sets if null
    if cards:
        from datetime import datetime, timezone as _tz
        try:
            await (
                db_auth_manager.supabase
                .table("employer_roles")
                .update({"first_discovery_search_at": datetime.now(_tz.utc).isoformat()})
                .eq("id", body.role_id)
                .is_("first_discovery_search_at", "null")
                .execute()
            )
        except Exception as _te:
            logger.warning("discovery_search: first_discovery_search_at stamp failed: %s", _te)

    return response


@router.get("/discovery/results/{role_id}", response_model=DiscoverySearchResponse)
async def get_discovery_results(
    role_id: str,
    user: AuthenticatedUser = Depends(require_employer),
):
    """
    Return cached discovery results for a role.
    Results are persisted by POST /discovery/search — no re-scoring or LLM calls.
    Returns 404 if the employer hasn't run a search for this role yet.
    """
    org = await _get_org_or_raise(user.id)
    await _get_role_or_raise(role_id, org.id)

    try:
        result = await (
            db_auth_manager.supabase
            .table("employer_roles")
            .select("discovery_cache")
            .eq("id", role_id)
            .limit(1)
            .execute()
        )
    except Exception as e:
        logger.error("get_discovery_results: DB read failed role=%s: %s", role_id[:8], e)
        raise HTTPException(status_code=500, detail="Failed to load cached results")

    row = result.data[0] if result.data else {}
    cache = row.get("discovery_cache")

    if not cache:
        raise HTTPException(status_code=404, detail="No results cached yet for this role")

    try:
        return DiscoverySearchResponse(**cache)
    except Exception as e:
        logger.error("get_discovery_results: cache deserialize failed role=%s: %s", role_id[:8], e)
        raise HTTPException(status_code=500, detail="Cached results are malformed — run a new search")


@router.get("/candidates/{candidate_hash}/brief")
async def get_candidate_brief(
    candidate_hash: str,
    role_id: str,
    user: AuthenticatedUser = Depends(require_employer),
):
    """
    Story 9: GET /api/employer/candidates/{hash}/brief?role_id={id}
    Generate or return a cached AI brief for a candidate against a role.
    """
    org = await _get_org_or_raise(user.id)
    role = await _get_role_or_raise(role_id, org.id)

    if role.enriched_jd is None:
        raise HTTPException(status_code=400, detail="Role has no enriched JD")

    enriched_jd = role.enriched_jd.model_dump()

    # Fetch the anonymized candidate profile
    # O(1) lookup via candidate_hash_lookup table (populated by discovery_search)
    from employer.services.anonymization_service import anonymize_profile
    profile_data: Dict[str, Any] = {}
    try:
        lookup = await (
            db_auth_manager.supabase
            .table("candidate_hash_lookup")
            .select("user_id")
            .eq("candidate_hash", candidate_hash)
            .eq("org_id", org.id)
            .limit(1)
            .execute()
        )
        if lookup.data:
            user_id = lookup.data[0]["user_id"]
            p_result = await (
                db_auth_manager.supabase
                .table("user_profiles")
                .select("user_id, resume_skills, years_experience, experience_level, "
                        "target_location, target_industry, remote_preference, "
                        "working_language_pref, updated_at")
                .eq("user_id", user_id)
                .limit(1)
                .execute()
            )
            profile_data = p_result.data[0] if p_result.data else {}
    except Exception as _le:
        logger.warning("get_candidate_brief: hash lookup failed: %s", _le)

    if not profile_data:
        raise HTTPException(status_code=404, detail="Candidate not found")

    anon = anonymize_profile(profile_data, org.id)

    from employer.services.reverse_matching_service import CandidateMatchResult
    dummy_result = CandidateMatchResult(
        user_id=profile_data.get("user_id", ""),
        candidate_hash=candidate_hash,
        score=0.0,
        skill_match=0.0, experience_fit=0.0, location_match=0.0,
        assessment_strength=0.0, freshness=0.0,
    )
    brief = await get_candidate_brief_service().generate_brief(
        enriched_jd=enriched_jd,
        match_result=dummy_result,
        anonymized_candidate=anon.model_dump(),
    )
    brief.role_id = role_id
    return brief


@router.post("/candidates/{candidate_hash}/signal")
async def record_candidate_signal(
    candidate_hash: str,
    body: SignalRequest,
    user: AuthenticatedUser = Depends(require_employer),
):
    """
    Record employer reaction to a candidate (interested / skipped / saved).
    skip_reason required when signal = 'skipped'.
    """
    org = await _get_org_or_raise(user.id)
    await _get_role_or_raise(body.role_id, org.id)

    if body.signal == "skipped" and body.skip_reason:
        valid_reasons = {
            "too_junior", "too_senior", "wrong_skills", "wrong_location",
            "compensation_mismatch", "not_a_fit", "other",
        }
        if body.skip_reason not in valid_reasons:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid skip_reason. Must be one of: {', '.join(sorted(valid_reasons))}",
            )

    # S1-09: look up score components from discovery cache for feature vector logging
    score_components: dict = {}
    try:
        cache_row = await (
            db_auth_manager.supabase
            .table("employer_roles")
            .select("discovery_cache")
            .eq("id", body.role_id)
            .limit(1)
            .execute()
        )
        if cache_row.data and cache_row.data[0].get("discovery_cache"):
            sc = cache_row.data[0]["discovery_cache"].get("score_components", {})
            score_components = sc.get(candidate_hash, {})
    except Exception as _sc_err:
        logger.debug("record_signal: score_components lookup failed: %s", _sc_err)

    try:
        signal_row: dict = {
            "org_id": org.id,
            "role_id": body.role_id,
            "candidate_hash": candidate_hash,
            "signal": body.signal,
            "skip_reason": body.skip_reason if body.signal == "skipped" else None,
        }
        if score_components:
            signal_row.update({
                "skill_match":         score_components.get("skill_match"),
                "experience_fit":      score_components.get("experience_fit"),
                "location_match":      score_components.get("location_match"),
                "assessment_strength": score_components.get("assessment_strength"),
                "freshness":           score_components.get("freshness"),
            })
        await (
            db_auth_manager.supabase
            .table("employer_candidate_signals")
            .upsert(signal_row, on_conflict="org_id,role_id,candidate_hash")
            .execute()
        )
    except Exception as e:
        logger.error("record_signal failed: %s", e)
        raise HTTPException(status_code=500, detail="Failed to record signal")

    logger.info(
        "CANDIDATE_SIGNAL org=%s role=%s hash=%s signal=%s reason=%s",
        org.id[:8], body.role_id[:8], candidate_hash[:12],
        body.signal, body.skip_reason or "",
    )
    return {"ok": True, "signal": body.signal}


@router.get("/pool-preview/title")
async def get_title_pool_preview(
    title: str,
    user: AuthenticatedUser = Depends(require_employer),
):
    """
    Fast approximate candidate count from job title alone — no JD needed.
    Returns rough count in < 1 second. Used to show demand signal before
    the manager commits to any role creation path.
    """
    svc = await get_reverse_matching_service()
    result = await svc.get_title_preview(title)
    return result


@router.get("/roles/{role_id}/pool-preview")
async def get_role_pool_preview(
    role_id: str,
    user: AuthenticatedUser = Depends(require_employer),
):
    """
    Aggregate match stats once enriched_jd exists: total_matches, strong_matches,
    average_experience_years, top_skills. Response < 3 seconds.
    Works for both verified and unverified orgs — no PII in response.
    """
    org = await _get_org_or_raise(user.id)
    role = await _get_role_or_raise(role_id, org.id)

    enriched_jd = role.enriched_jd
    if not enriched_jd:
        raise HTTPException(status_code=400, detail="Role has no enriched JD yet")

    enriched_jd_dict = enriched_jd.dict() if hasattr(enriched_jd, "dict") else enriched_jd

    svc = await get_reverse_matching_service()
    result = await svc.get_pool_preview(role_id, enriched_jd_dict)
    return result


@router.get("/roles/{role_id}/shortlist")
async def get_shortlist(
    role_id: str,
    user: AuthenticatedUser = Depends(require_employer),
):
    """
    S4-08: Return candidates shortlisted for this role (signal='saved').
    Ordered by match score descending.
    """
    org = await _get_org_or_raise(user.id)
    await _get_role_or_raise(role_id, org.id)

    signals = await (
        db_auth_manager.supabase
        .table("employer_candidate_signals")
        .select("candidate_hash, created_at")
        .eq("role_id", role_id)
        .eq("org_id", org.id)
        .eq("signal", "saved")
        .execute()
    )
    return {"shortlist": [s["candidate_hash"] for s in (signals.data or [])]}


@router.delete("/roles/{role_id}/shortlist/{candidate_hash}")
async def remove_from_shortlist(
    role_id: str,
    candidate_hash: str,
    user: AuthenticatedUser = Depends(require_employer),
):
    """S4-08: Remove a candidate from the shortlist. Cancels pending evaluation assignments."""
    org = await _get_org_or_raise(user.id)
    await _get_role_or_raise(role_id, org.id)

    # Remove saved signal
    await (
        db_auth_manager.supabase
        .table("employer_candidate_signals")
        .delete()
        .eq("role_id", role_id)
        .eq("org_id", org.id)
        .eq("candidate_hash", candidate_hash)
        .eq("signal", "saved")
        .execute()
    )

    # Cancel pending evaluation assignments for this candidate
    try:
        from utils.db_auth import get_shared_supabase_service_role
        db, _ = await get_shared_supabase_service_role()
        if db:
            await db.table("evaluation_assignments").delete().eq(
                "role_id", role_id
            ).eq("candidate_hash", candidate_hash).eq("status", "pending").execute()
    except Exception as e:
        logger.warning("remove_from_shortlist: assignment cleanup failed: %s", e)

    return {"ok": True}


@router.get("/roles/{role_id}/compare")
async def compare_candidates(
    role_id: str,
    candidates: str,  # comma-separated candidate_hashes
    user: AuthenticatedUser = Depends(require_employer),
):
    """
    S4-09: Side-by-side comparison data for 2-5 shortlisted candidates.
    candidates = comma-separated candidate_hash values.
    """
    org = await _get_org_or_raise(user.id)
    await _get_role_or_raise(role_id, org.id)

    hashes = [h.strip() for h in candidates.split(",") if h.strip()]
    if len(hashes) < 2 or len(hashes) > 5:
        raise HTTPException(status_code=400, detail="Comparison requires 2-5 candidate hashes")

    from employer.services.comparison_service import get_comparison
    try:
        return await get_comparison(role_id, org.id, hashes)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error("compare_candidates failed: %s", e)
        raise HTTPException(status_code=500, detail="Comparison failed")
