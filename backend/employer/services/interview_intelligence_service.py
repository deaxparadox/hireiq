"""Interview Intelligence Pack — Plan 2a Sprint 5 S5-12."""
from __future__ import annotations
import logging
from typing import Any, Dict
logger = logging.getLogger(__name__)


async def _db():
    from utils.db_auth import get_shared_supabase_service_role
    c, e = await get_shared_supabase_service_role()
    if c is None:
        raise RuntimeError(f"DB unavailable: {e}")
    return c


async def generate_pack(round_id: str) -> Dict[str, Any]:
    """
    Assemble interview intelligence pack from existing platform data.
    Cached — regenerated only if data changes.
    """
    db = await _db()

    # Check cache
    cached = await db.table("interview_intelligence_packs").select("content, generated_at").eq(
        "interview_round_id", round_id).limit(1).execute()
    if cached.data:
        return cached.data[0]["content"]

    # Load round
    r = await db.table("interview_rounds").select("*").eq("id", round_id).limit(1).execute()
    if not r.data:
        return {}
    round_ = r.data[0]
    role_id = round_["role_id"]
    candidate_hash = round_["candidate_hash"]
    round_number = round_["round_number"]

    # Load role
    role_r = await db.table("employer_roles").select("title, enriched_jd").eq("id", role_id).limit(1).execute()
    role_data = (role_r.data or [{}])[0]

    # Load prior round feedback
    prior_rounds = await db.table("interview_rounds").select("round_number, round_type, status").eq(
        "role_id", role_id).eq("candidate_hash", candidate_hash).lt("round_number", round_number).execute()
    prior_feedback = []
    for pr in (prior_rounds.data or []):
        fb = await db.table("interview_feedback").select("recommendation, notes, scores").eq(
            "interview_round_id", pr["id"]).limit(1).execute() if pr.get("id") else None
        prior_feedback.append({"round": pr["round_number"], "type": pr["round_type"],
                                "feedback": fb.data[0] if fb and fb.data else None})

    # Generate suggested questions via LLM (best-effort)
    questions = await _generate_questions(role_data, round_["round_type"])

    content = {
        "role_title": role_data.get("title", ""),
        "round_number": round_number,
        "round_type": round_["round_type"],
        "areas_to_validate": round_.get("flagged_gaps") or [],
        "suggested_questions": questions,
        "prior_rounds": prior_feedback,
    }

    # Cache result
    try:
        await db.table("interview_intelligence_packs").insert({
            "interview_round_id": round_id,
            "content": content,
        }).execute()
    except Exception as e:
        logger.warning("iip cache failed: %s", e)

    return content


async def _generate_questions(role_data: Dict[str, Any], round_type: str) -> list[str]:
    try:
        from core.llm import structured_llm
        import json
        enriched_jd = role_data.get("enriched_jd") or {}
        skills = ", ".join((enriched_jd.get("required_skills") or [])[:5])
        prompt = (
            f"Generate 3 targeted interview questions for a {round_type} interview for the role: "
            f"{role_data.get('title', '')}. Key skills required: {skills}. "
            f"Return JSON: {{\"questions\": [\"Q1\", \"Q2\", \"Q3\"]}}"
        )
        resp = await structured_llm.ainvoke(prompt, called_from="interview_intelligence")
        raw = resp.content if hasattr(resp, "content") else str(resp)
        data = json.loads(raw.strip())
        return data.get("questions") or []
    except Exception as e:
        logger.warning("iip question generation failed: %s", e)
        return []
