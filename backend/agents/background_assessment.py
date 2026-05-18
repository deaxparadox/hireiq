"""
Background assessment scoring — runs on a cheap text model after voice session ends. (M0d VC-4)

Replaces the assess_candidate_performance Realtime function_tool.
Saves ~15-20 seconds of Realtime audio cost per session (~$0.01-0.02).

Called sequentially from voice_agent.py after session disconnect:
    await run_background_assessment(user_id, transcript)

If the disconnect path becomes latency-sensitive, prefer
`safe_create_task(run_background_assessment(...), name="background_assessment")`
over `asyncio.create_task(...)` so failures surface in logs instead of
being silently GC'd (audit CR-1 + utils/background_tasks.py).

Falls back gracefully — assessment is nice-to-have, not critical path.
"""

import json
import logging

logger = logging.getLogger(__name__)

ASSESSMENT_DIMENSIONS = [
    "communication_clarity",
    "technical_depth",
    "domain_expertise",
    "problem_solving_rigor",
    "ownership_accountability",
    "experience_consistency",
    "impact_evidence",
    "overall_credibility",
]

ASSESSMENT_PROMPT = """
Based on this voice onboarding conversation transcript, score the candidate
on 8 dimensions (0.0 to 1.0). For EACH score, cite the specific evidence from
the conversation that supports your rating. If there is no evidence for a
dimension, score it 0.5 (neutral) and note "No evidence — not discussed."

Transcript:
{transcript}

IMPORTANT: Score based on the CONTENT of what was said, not HOW it was said.
Do not penalise for informal language, short answers, non-native English phrasing,
or indirect communication style. Only score based on the substance and evidence provided.

Score each dimension:
1. communication_clarity — Did they explain their experience, skills, and goals in a structured, complete way? Score based on WHAT they communicated (completeness, relevance, logical structure), NOT on language fluency, accent, speaking style, or emotional expression.
2. technical_depth — How deep was their technical knowledge?
3. domain_expertise — How strong is their industry knowledge?
4. problem_solving_rigor — How did they approach problems?
5. ownership_accountability — Did they demonstrate initiative and ownership?
6. experience_consistency — Were their claims consistent with their CV?
7. impact_evidence — Did they provide quantified outcomes?
8. overall_credibility — Based on the 7 dimensions above, how credible is this candidate's professional profile? Do not add subjective impression — average the evidence from other scores.

Respond with JSON only:
{{
  "scores": {{
    "communication_clarity": 0.0,
    "technical_depth": 0.0,
    "domain_expertise": 0.0,
    "problem_solving_rigor": 0.0,
    "ownership_accountability": 0.0,
    "experience_consistency": 0.0,
    "impact_evidence": 0.0,
    "overall_credibility": 0.0
  }},
  "evidence": {{
    "communication_clarity": "specific evidence or 'No evidence — not discussed'",
    "technical_depth": "...",
    "domain_expertise": "...",
    "problem_solving_rigor": "...",
    "ownership_accountability": "...",
    "experience_consistency": "...",
    "impact_evidence": "...",
    "overall_credibility": "..."
  }},
  "confidence": "high|medium|low",
  "assessment_summary": "2-3 sentence overall candidate assessment"
}}
"""


async def run_background_assessment(
    user_id: str,
    transcript: str,
    resume_email: str = "",
    model: str = "gpt-4o-mini",
) -> bool:
    """
    Score candidate on 8 dimensions using a cheap text model.

    Called as fire-and-forget after Realtime session ends.
    Returns True on success, False on failure or skip.
    On failure: logs warning and returns False — does not propagate exceptions.
    """
    if not transcript or len(transcript.strip()) < 100:
        logger.info("BACKGROUND_ASSESSMENT: skipping — transcript too short (user=%s)", user_id[:8])
        return False

    try:
        import openai as openai_lib
        client = openai_lib.AsyncOpenAI()

        response = await client.chat.completions.create(
            model=model,
            messages=[
                {
                    "role": "system",
                    "content": "You are an assessment system that evaluates the substantive content of candidate responses. Score based on information provided, not communication style. Respond with valid JSON only.",
                },
                {
                    "role": "user",
                    "content": ASSESSMENT_PROMPT.format(transcript=transcript[:8000]),
                },
            ],
            response_format={"type": "json_object"},
            temperature=0.3,
        )

        raw = response.choices[0].message.content or "{}"
        result = json.loads(raw)
        scores = result.get("scores", {})
        evidence = result.get("evidence", {})
        confidence = result.get("confidence", "medium")
        assessment_summary = result.get("assessment_summary", "")

        # Validate all scores in [0.0, 1.0]
        validated_scores: dict = {}
        for dim in ASSESSMENT_DIMENSIONS:
            val = scores.get(dim, 0.5)
            validated_scores[dim] = round(max(0.0, min(1.0, float(val))), 4)

        # P1.5: confidence and evidence columns now exist in user_assessments
        # (added via 20260412_add_assessment_confidence_evidence.sql).
        payload: dict = {
            "user_id": user_id,
            **validated_scores,
            "confidence": confidence,
            "evidence": evidence if isinstance(evidence, dict) else {},
        }
        if resume_email:
            payload["resume_email"] = resume_email

        from agents.database import _get_supabase_client
        supabase_client = await _get_supabase_client()

        # CA.9: Atomic upsert on user_id. Previous SELECT-then-INSERT had a
        # race if two post-session tasks fired concurrently -- both would
        # see "no row" and both insert. The old comment claimed user_id
        # had no unique constraint, but tests and migrations confirm it
        # does (see test_background_assessment.py which asserts
        # `.upsert(payload, on_conflict="user_id")`).
        await supabase_client.table("user_assessments").upsert(
            payload,
            on_conflict="user_id",
        ).execute()

        logger.info(
            "BACKGROUND_ASSESSMENT: completed user=%s confidence=%s summary_len=%d",
            user_id[:8], confidence, len(assessment_summary),
        )
        return True

    except Exception as e:
        logger.warning("BACKGROUND_ASSESSMENT: failed for user=%s: %s", user_id[:8], e)
        return False
