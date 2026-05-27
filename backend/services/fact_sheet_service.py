"""
backend/services/fact_sheet_service.py

VA-4 (M0e): Structured Fact Sheet per candidate.

A compact natural-language summary of who the candidate is, what they want,
and what matters to them. Generated/updated after each voice or chat session.

Used for:
- Cross-session voice agent context (replaces dumping raw history)
- Voice→Chat memory handoff (VA-5)
- Future Jill-side candidate pitch
"""

import logging
from typing import Any

logger = logging.getLogger(__name__)

_FACT_SHEET_PROMPT = """Based on this candidate's profile data and session context, generate a structured Fact Sheet. Keep it compact — it will be injected into a voice agent's context window (target: under 400 tokens).

Profile data:
{profile_json}

Recent session summaries:
{summaries}

Generate in this exact structure (fill what's known, write "Not discussed yet" for unknown):

CANDIDATE FACT SHEET
====================
Name: [name]
Current situation: [1 sentence — what they do now]
Target: [1 sentence — role + industry they want]
Must-haves: [bullet list of non-negotiable requirements]
Deal-breakers: [bullet list of hard stops, or "None mentioned"]
Compensation: [target + minimum, or "Not discussed yet"]
Location: [preference + remote/hybrid/onsite]
Timeline: [availability to start]
Key strengths: [2-3 standout qualities from CV/conversation]
Open questions: [what we still need to learn, or "None"]
"""


async def generate_fact_sheet(
    user_id: str,
    profile: dict[str, Any],
    session_summaries: list[str] | None = None,
) -> str:
    """Generate or update candidate fact sheet from profile + session context.

    Persists to user_profiles.fact_sheet and returns the generated text.
    Returns "" on failure (non-blocking).
    """
    import json
    from core.llm import llm

    profile_json = json.dumps(
        {k: v for k, v in profile.items() if v and k not in ("id", "created_at", "updated_at")},
        indent=2,
        default=str,
    )[:4000]

    summaries_text = "\n".join(f"- {s}" for s in (session_summaries or []))
    if not summaries_text:
        summaries_text = "No prior sessions."

    prompt = _FACT_SHEET_PROMPT.format(
        profile_json=profile_json,
        summaries=summaries_text[:2000],
    )

    try:
        response = await llm.ainvoke(prompt, called_from="fact_sheet", user_id=user_id)
        fact_sheet = response.content.strip()

        # Persist to user_profiles — use async client, not the dead module-level alias
        from agents.database import _get_supabase_client
        db = await _get_supabase_client()
        if db:
            await db.table("user_profiles").update(
                {"fact_sheet": fact_sheet}
            ).eq("user_id", user_id).execute()

        logger.info("Fact sheet generated for user=%s (%d chars)", user_id[:8], len(fact_sheet))
        return fact_sheet

    except Exception:
        logger.warning("Fact sheet generation failed for user=%s", user_id[:8], exc_info=True)
        return ""


async def get_fact_sheet(user_id: str) -> str | None:
    """Retrieve existing fact sheet for a user. Returns None on failure or missing."""
    try:
        from agents.database import _get_supabase_client
        db = await _get_supabase_client()
        if not db:
            return None
        result = await (
            db.table("user_profiles")
            .select("fact_sheet")
            .eq("user_id", user_id)
            .execute()
        )
        if result.data:
            return result.data[0].get("fact_sheet") or None
    except Exception:
        logger.warning("Fact sheet fetch failed for user=%s", user_id[:8], exc_info=True)
    return None
