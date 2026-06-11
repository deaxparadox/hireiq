"""
Post-session role narrative extraction — runs in handle_session_end() after
Arika employer voice session ends, before GDPR transcript cleanup.

Reads the conversation and extracts 6 structured fields about the role:
systems, scale, context, stakeholders, success_metrics, business_problems.

Uses gpt-4o-mini with response_format=json_object.
Falls back gracefully — narrative is nice-to-have, not critical path.
"""

import json
import logging

logger = logging.getLogger(__name__)

_EXTRACTION_PROMPT = """
Given this hiring manager voice interview transcript, extract the following about the role.
Only include information the hiring manager explicitly stated — do not infer or guess.

1. systems: list of tools, platforms, technologies this person will work with
2. scale: list of scope indicators (team size, user base, revenue, volume)
3. context: one sentence describing the operating environment (regulated, startup, enterprise, etc.)
4. stakeholders: list of people/teams this person will work with beyond their direct team
5. success_metrics: list of what success looks like in the first 6-12 months
6. business_problems: list of specific problems this hire is expected to solve
   (e.g. "rebuild merchant onboarding for EU expansion", "reduce churn in mid-market",
   "migrate from monolith to microservices")

Return JSON with exactly these 6 keys. Use empty lists/strings for anything not mentioned.

Transcript:
{transcript}
"""


async def extract_role_narrative(
    role_id: str,
    messages: list[dict],
    session_id: str,
    model: str = "gpt-4o-mini",
) -> bool:
    """
    Extract structured narrative from hiring manager voice session.

    Input: state.messages (list of {role, content} dicts from ArikaConversationState).
    Called in handle_session_end() before GDPR transcript cleanup.
    Returns True on success, False on failure or skip.
    """
    if not messages:
        logger.info("ROLE_NARRATIVE_EXTRACTOR: skipping — no messages (role=%s)", role_id[:8])
        return False

    transcript_lines = [
        f"{m.get('role', 'unknown').upper()}: {m.get('content', '')}"
        for m in messages
        if m.get("content", "").strip()
    ]
    transcript = "\n".join(transcript_lines)

    if len(transcript.strip()) < 100:
        logger.info("ROLE_NARRATIVE_EXTRACTOR: skipping — transcript too short (role=%s)", role_id[:8])
        return False

    try:
        import openai as openai_lib
        from agents.database import _get_supabase_client
        from models.narrative import RoleNarrative

        client = openai_lib.AsyncOpenAI()

        response = await client.chat.completions.create(
            model=model,
            messages=[
                {
                    "role": "system",
                    "content": "Extract structured role narrative data from the hiring manager transcript. Return valid JSON only.",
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

        narrative = RoleNarrative(
            role_id=role_id,
            session_id=session_id,
            systems=[s for s in (result.get("systems") or []) if isinstance(s, str) and s.strip()],
            scale=[s for s in (result.get("scale") or []) if isinstance(s, str) and s.strip()],
            context=str(result.get("context") or "").strip(),
            stakeholders=[s for s in (result.get("stakeholders") or []) if isinstance(s, str) and s.strip()],
            success_metrics=[s for s in (result.get("success_metrics") or []) if isinstance(s, str) and s.strip()],
            business_problems=[s for s in (result.get("business_problems") or []) if isinstance(s, str) and s.strip()],
        )

        supabase_client = await _get_supabase_client()
        await supabase_client.table("role_narratives").insert(
            narrative.dict()
        ).execute()

        logger.info(
            "ROLE_NARRATIVE_EXTRACTOR: completed role=%s systems=%d problems=%d",
            role_id[:8],
            len(narrative.systems),
            len(narrative.business_problems),
        )
        return True

    except Exception as e:
        logger.warning("ROLE_NARRATIVE_EXTRACTOR: failed for role=%s: %s", role_id[:8], e)
        return False
