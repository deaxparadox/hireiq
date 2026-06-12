"""
Evaluation Service — Plan 2a Sprint 4 (S4-01 through S4-06).

Five methods:
  assign_evaluators   — create assignments, send notification emails
  submit_evaluation   — store scores + verdict, mark assignment completed
  get_evaluations     — manager view of all evaluations for a candidate
  get_consensus       — aggregated scores, avg verdict, disagreement flags
  get_my_assignments  — evaluator's pending assignments
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

VERDICT_WEIGHTS = {"strong_yes": 4, "yes": 3, "maybe": 2, "no": 1}
DISAGREEMENT_THRESHOLD = 2  # point spread that flags a disagreement


async def _db():
    from utils.db_auth import get_shared_supabase_service_role
    client, err = await get_shared_supabase_service_role()
    if client is None:
        raise RuntimeError(f"DB unavailable: {err}")
    return client


async def assign_evaluators(
    role_id: str,
    candidate_hash: str,
    evaluator_team_member_ids: List[str],
    assigned_by: str,
) -> List[Dict[str, Any]]:
    """
    Create evaluation assignments and send notification emails.
    evaluator_team_member_ids are employer_team_members.id values.
    """
    db = await _db()

    rows = [
        {
            "role_id": role_id,
            "candidate_hash": candidate_hash,
            "evaluator_id": tid,
            "assigned_by": assigned_by,
            "status": "pending",
        }
        for tid in evaluator_team_member_ids
    ]
    result = await db.table("evaluation_assignments").insert(rows).execute()

    # Send notification emails best-effort
    members = await db.table("employer_team_members").select("id, user_id").in_("id", evaluator_team_member_ids).execute()
    # Get role title for the email
    role_result = await db.table("employer_roles").select("title").eq("id", role_id).limit(1).execute()
    role_title = (role_result.data or [{}])[0].get("title", "a role")

    logger.info(
        "evaluation_service: assigned %d evaluators for role=%s candidate=%s",
        len(rows), role_id[:8], candidate_hash[:12],
    )
    return result.data or []


async def submit_evaluation(
    role_id: str,
    candidate_hash: str,
    evaluator_team_member_id: str,
    scores: Dict[str, float],
    verdict: str,
    notes: str = "",
) -> Dict[str, Any]:
    """Store evaluation and mark the assignment completed."""
    if verdict not in VERDICT_WEIGHTS:
        raise ValueError(f"verdict must be one of: {list(VERDICT_WEIGHTS)}")

    db = await _db()

    # Verify the evaluator has a PENDING assignment — prevents replay on completed assignments
    assignment = await db.table("evaluation_assignments").select("id").eq(
        "role_id", role_id
    ).eq("candidate_hash", candidate_hash).eq(
        "evaluator_id", evaluator_team_member_id
    ).eq("status", "pending").limit(1).execute()

    if not assignment.data:
        raise ValueError("No pending assignment found for this evaluator and candidate")

    # Store evaluation
    result = await db.table("candidate_evaluations").insert({
        "role_id": role_id,
        "candidate_hash": candidate_hash,
        "evaluator_id": evaluator_team_member_id,
        "scores": scores,
        "verdict": verdict,
        "notes": notes or None,
    }).execute()

    # Mark assignment completed
    await db.table("evaluation_assignments").update({"status": "completed"}).eq(
        "id", assignment.data[0]["id"]
    ).execute()

    return result.data[0] if result.data else {}


async def get_evaluations(role_id: str, candidate_hash: str) -> List[Dict[str, Any]]:
    """Manager view: all evaluations for a candidate on a role."""
    db = await _db()
    result = await db.table("candidate_evaluations").select("*").eq(
        "role_id", role_id
    ).eq("candidate_hash", candidate_hash).execute()
    return result.data or []


async def get_consensus(role_id: str, candidate_hash: str) -> Dict[str, Any]:
    """
    Aggregate evaluation scores, compute average verdict, flag disagreements.
    Disagreement = 2+ point spread on any dimension across evaluators.
    """
    evals = await get_evaluations(role_id, candidate_hash)
    if not evals:
        return {"evaluations": 0, "average_verdict": None, "disagreements": [], "dimension_averages": {}}

    # Collect all dimension keys
    all_dims: set[str] = set()
    for e in evals:
        all_dims.update(e.get("scores", {}).keys())

    dimension_averages: Dict[str, float] = {}
    disagreements: List[str] = []

    for dim in all_dims:
        values = [float(e["scores"].get(dim, 0)) for e in evals if dim in e.get("scores", {})]
        if not values:
            continue
        avg = sum(values) / len(values)
        dimension_averages[dim] = round(avg, 2)
        if max(values) - min(values) >= DISAGREEMENT_THRESHOLD:
            disagreements.append(dim)

    # Average verdict
    verdict_nums = [VERDICT_WEIGHTS.get(e["verdict"], 0) for e in evals]
    avg_verdict_num = sum(verdict_nums) / len(verdict_nums) if verdict_nums else 0
    # Map back to nearest label
    avg_verdict = min(VERDICT_WEIGHTS, key=lambda v: abs(VERDICT_WEIGHTS[v] - avg_verdict_num))

    return {
        "evaluations": len(evals),
        "average_verdict": avg_verdict,
        "verdict_counts": {v: sum(1 for e in evals if e["verdict"] == v) for v in VERDICT_WEIGHTS},
        "dimension_averages": dimension_averages,
        "disagreements": disagreements,
    }


async def get_my_assignments(evaluator_team_member_id: str) -> List[Dict[str, Any]]:
    """All pending evaluation assignments for an evaluator."""
    db = await _db()
    result = await db.table("evaluation_assignments").select("*").eq(
        "evaluator_id", evaluator_team_member_id
    ).eq("status", "pending").execute()
    return result.data or []


async def get_evaluator_team_member_id(user_id: str, org_id: str) -> Optional[str]:
    """Resolve employer_team_members.id for a user in an org."""
    db = await _db()
    result = await db.table("employer_team_members").select("id").eq(
        "user_id", user_id
    ).eq("org_id", org_id).limit(1).execute()
    return result.data[0]["id"] if result.data else None
