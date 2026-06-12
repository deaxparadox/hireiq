"""
Candidate Comparison Service — Plan 2a Sprint 4 S4-09.

Aggregates match scores, experience, skills, team eval consensus, and
concerns for 2-5 candidates side-by-side.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List

logger = logging.getLogger(__name__)


async def get_comparison(
    role_id: str,
    org_id: str,
    candidate_hashes: List[str],
) -> Dict[str, Any]:
    """
    Return structured comparison data for 2-5 candidates.
    Each candidate gets: match data, experience, skills, team eval, concerns.
    """
    from utils.db_auth import get_shared_supabase_service_role
    from employer.services.evaluation_service import get_consensus
    from employer.services.anonymization_service import _make_candidate_hash

    if len(candidate_hashes) < 2 or len(candidate_hashes) > 5:
        raise ValueError("Comparison requires 2-5 candidates")

    db, err = await get_shared_supabase_service_role()
    if not db:
        raise RuntimeError(f"DB unavailable: {err}")

    # Resolve user_ids from candidate hashes
    lookup = await db.table("candidate_hash_lookup").select("candidate_hash, user_id").in_(
        "candidate_hash", candidate_hashes
    ).eq("org_id", org_id).execute()
    hash_to_uid = {r["candidate_hash"]: r["user_id"] for r in (lookup.data or [])}

    user_ids = list(hash_to_uid.values())
    profiles: Dict[str, Dict[str, Any]] = {}
    if user_ids:
        result = await db.table("user_profiles").select(
            "user_id, target_role, resume_skills, years_experience, experience_level, "
            "target_location, remote_preference, target_salary, availability_to_start"
        ).in_("user_id", user_ids).execute()
        for p in (result.data or []):
            profiles[p["user_id"]] = p

    # Get signals (saved/interested) for score info
    signals_result = await db.table("employer_candidate_signals").select(
        "candidate_hash, score_components"
    ).eq("role_id", role_id).eq("org_id", org_id).in_("candidate_hash", candidate_hashes).execute()
    signal_map = {s["candidate_hash"]: s.get("score_components") or {} for s in (signals_result.data or [])}

    # Build comparison rows
    rows = []
    for hash_ in candidate_hashes:
        uid = hash_to_uid.get(hash_)
        profile = profiles.get(uid, {}) if uid else {}
        score_data = signal_map.get(hash_, {})
        consensus = await get_consensus(role_id, hash_)

        rows.append({
            "candidate_hash": hash_,
            "experience_years": profile.get("years_experience"),
            "seniority": profile.get("experience_level"),
            "location": profile.get("target_location"),
            "remote_preference": profile.get("remote_preference"),
            "skills": (profile.get("resume_skills") or [])[:6],
            "target_salary": profile.get("target_salary"),
            "availability": profile.get("availability_to_start"),
            "match_score": score_data.get("total"),
            "skill_score": score_data.get("skill_match"),
            "team_eval_avg": (
                sum(consensus["dimension_averages"].values()) / len(consensus["dimension_averages"])
                if consensus.get("dimension_averages") else None
            ),
            "team_verdict": consensus.get("average_verdict"),
            "eval_count": consensus.get("evaluations", 0),
            "disagreements": consensus.get("disagreements", []),
        })

    return {"candidates": rows, "role_id": role_id}
