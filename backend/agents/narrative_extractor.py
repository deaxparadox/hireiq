"""
Post-session narrative extraction — runs after voice session ends, parallel
with background_assessment.

Reads the transcript and extracts 6 structured fields about the candidate:
systems, scale, context, stakeholders, outcomes, problems_solved.

Uses gpt-4o-mini with response_format=json_object. 12s timeout.
Falls back gracefully — narrative is nice-to-have, not critical path.
"""

import json
import logging

logger = logging.getLogger(__name__)

_EXTRACTION_PROMPT = """
Given this voice interview transcript, extract the following about the candidate.
Only include information the candidate explicitly stated — do not infer or guess.

1. systems: list of tools, platforms, technologies they mentioned working with
2. scale: list of scope indicators (team size, user count, revenue, transaction volume, etc.)
3. context: one sentence describing their operating environment (regulated, startup, enterprise, multi-geo, etc.)
4. stakeholders: list of people/teams they mentioned working with beyond their direct team
5. outcomes: list of measurable business results they mentioned
6. problems_solved: list of problems they described solving or being hired to solve
   (e.g. "reduce onboarding abandonment", "migrate legacy billing", "fix compliance gaps").
   Focus on the WHY behind their work, not the WHAT.

Return JSON with exactly these 6 keys. Use empty lists/strings for anything not mentioned.

Transcript:
{transcript}
"""


async def extract_candidate_narrative(
    user_id: str,
    transcript: str,
    session_id: str,
    model: str = "gpt-4o-mini",
) -> bool:
    """
    Extract structured narrative from voice session transcript.

    Mirrors background_assessment.run_background_assessment() pattern.
    Called in parallel with assessment inside _run_post_session_tasks().
    Returns True on success, False on failure or skip.
    """
    if not transcript or len(transcript.strip()) < 100:
        logger.info("NARRATIVE_EXTRACTOR: skipping — transcript too short (user=%s)", user_id[:8])
        return False

    try:
        import openai as openai_lib
        from agents.database import _get_supabase_client
        from models.narrative import CandidateNarrative

        client = openai_lib.AsyncOpenAI()

        response = await client.chat.completions.create(
            model=model,
            messages=[
                {
                    "role": "system",
                    "content": "Extract structured career narrative data from the transcript. Return valid JSON only.",
                },
                {
                    "role": "user",
                    "content": _EXTRACTION_PROMPT.format(transcript=transcript[:8000]),
                },
            ],
            response_format={"type": "json_object"},
            temperature=0.1,
        )

        raw = response.choices[0].message.content or "{}"
        result = json.loads(raw)

        narrative = CandidateNarrative(
            user_id=user_id,
            session_id=session_id,
            systems=[s for s in (result.get("systems") or []) if isinstance(s, str) and s.strip()],
            scale=[s for s in (result.get("scale") or []) if isinstance(s, str) and s.strip()],
            context=str(result.get("context") or "").strip(),
            stakeholders=[s for s in (result.get("stakeholders") or []) if isinstance(s, str) and s.strip()],
            outcomes=[s for s in (result.get("outcomes") or []) if isinstance(s, str) and s.strip()],
            problems_solved=[s for s in (result.get("problems_solved") or []) if isinstance(s, str) and s.strip()],
        )

        supabase_client = await _get_supabase_client()
        await supabase_client.table("candidate_narratives").insert(
            narrative.dict()
        ).execute()

        logger.info(
            "NARRATIVE_EXTRACTOR: completed user=%s systems=%d outcomes=%d problems=%d",
            user_id[:8],
            len(narrative.systems),
            len(narrative.outcomes),
            len(narrative.problems_solved),
        )
        return True

    except Exception as e:
        logger.warning("NARRATIVE_EXTRACTOR: failed for user=%s: %s", user_id[:8], e)
        return False
