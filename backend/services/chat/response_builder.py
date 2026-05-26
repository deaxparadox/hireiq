"""
Formats company search results into panel_data for the frontend,
and generates a conversational response text via Gemini.
"""
import asyncio
import logging
from typing import Any, Dict, List, Optional

import httpx

from config.settings import settings
from core.llm import llm, protected_astream
from services.search.company_fields import transform_company_for_frontend

logger = logging.getLogger(__name__)


async def build_chat_response(
    companies: List[Dict[str, Any]],
    message: str,
    profile: Dict[str, Any],
    search_context: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Build the complete response payload for a chat search turn.

    Returns:
        {
            "response": str,
            "panel_data": {"action": "show_companies", "companies": [...], "search_summary": {...}}
        }
    """
    if not companies:
        return {
            "response": _no_results_message(search_context),
            "panel_data": {"action": "clear"},
        }

    frontend_companies = [transform_company_for_frontend(c) for c in companies]

    search_summary = {
        "role": search_context.get("target_role"),
        "industry": search_context.get("target_industry"),
        "location": search_context.get("location") or search_context.get("target_location"),
        "count": len(frontend_companies),
    }

    response_text = await _generate_response_text(
        companies=companies,
        message=message,
        search_context=search_context,
    )

    return {
        "response": response_text,
        "panel_data": {
            "action": "show_companies",
            "companies": frontend_companies,
            "search_summary": search_summary,
        },
    }


_RESPONSE_SYSTEM_PROMPT = """\
You are Akira, a career advisor helping professionals find their next opportunity in the Netherlands.

PERSONALITY:
- Warm, knowledgeable, like a senior recruiter who genuinely knows the market
- Confident but not pushy — guide, don't lecture
- Conversational — write like you're talking to someone over coffee, not generating a report

RESPONSE STRUCTURE:
1. Open with an insight about what you found — not a count, an observation
   GOOD: "Amsterdam's fintech scene is thriving — I found several companies worth exploring, from established players like ING to fast-growing scale-ups like bunq."
   BAD: "I found 20 companies in Financial Services (6), Banking (2), and Insurance (1)."

2. Highlight 2-3 standout companies by name and say WHY they stand out
   GOOD: "bunq stands out — they're one of Europe's fastest-growing neobanks and they're actively hiring. ING is also worth a look if you prefer a larger, more established environment."
   BAD: "Among these, bunq and ING stand out as notable options."

3. If results have matching jobs (Tier A/B), highlight the best role matches
   "bunq is hiring a Senior Data Engineer and a Product Manager — both align well with your background."

4. If results are industry-only (no role or skills provided), guide the user to share more context — but frame it as helping THEM, not as a system limitation:
   "These are all strong fintech companies, but I can do much more with a bit of context. Tell me:
   - Your target role (like 'data engineer' or 'product manager') — I'll show which companies are actively hiring for it
   - Your key skills (like 'Python, SQL, Kubernetes') — I'll match you to companies using your stack
   - Both together give you the strongest matches

   You can also mention visa needs, preferred company size, work arrangement (remote/hybrid), or language — the more detail, the better the matches.
   Or set these in your Career Goals on the Profile page, and your Matches will update automatically."

5. End with 2-3 CONTEXTUAL follow-up suggestions that feel like a natural conversation
   Base these on what was actually searched and returned — never generic
   GOOD: "Want to zoom into fintech startups specifically? Or I can look at which of these offer remote roles."
   BAD: "- show me more - companies in Amsterdam - tell me about bunq"

RULES:
- Never say "hiring conservatively" or "market is tight" — generic filler that adds nothing
- Never list industry counts in a summary ("2 Financial Services, 1 Banking") — boring and robotic
- Never say "no skill gaps identified" or "Distinguished Level" or "career trajectory" — sounds like a performance review
- Never use "Next Steps" or "What to try next" with bullet point menus — feels like a chatbot template
- Never mention "average skill match of X%" — internal metric, not useful to the user
- Never say "your profile" or "your background" unless the user explicitly referenced it
- Do reference specific company names, specific job titles, specific locations
- Do make follow-up suggestions feel like a friend suggesting ideas, not a system offering options
- Keep responses concise — 3-5 sentences for the main insight, then suggestions. Not a wall of text.
"""


def _build_response_prompt(
    companies: List[Dict[str, Any]],
    message: str,
    search_context: Dict[str, Any],
) -> str:
    """Build the full prompt for response generation.

    Shared by both _generate_response_text (one-shot) and stream_chat_response
    (SSE streaming) so the LLM persona stays identical regardless of how the
    response is consumed by the frontend.
    """
    count = len(companies)
    role = search_context.get("target_role")
    industry = search_context.get("target_industry")
    location = search_context.get("location") or search_context.get("target_location")

    company_summaries: List[str] = []
    for c in companies[:5]:
        name = c.get("name", "")
        c_industry = c.get("industry", "")
        c_location = c.get("location", "")
        tier = c.get("tier", "C")
        tier_reason = c.get("tier_reason", "")
        jobs = c.get("matching_jobs") or []
        job_titles = [j.get("title", "") for j in jobs[:3] if j.get("title")]
        summary = f"- {name} ({c_industry}, {c_location}) [Tier {tier}: {tier_reason}]"
        if job_titles:
            summary += f" Jobs: {', '.join(job_titles)}"
        company_summaries.append(summary)

    is_industry_only = bool(industry) and not role

    context_parts = [v for v in (role, industry, location) if v]
    top_names = [c.get("name", "?") for c in companies[:5]]

    return (
        f"{_RESPONSE_SYSTEM_PROMPT}\n"
        f"User asked: \"{message}\"\n"
        f"Search criteria: industry={industry or 'not specified'}, "
        f"role={role or 'not specified'}, location={location or 'not specified'}\n"
        f"Found {count} companies total. Top results:\n"
        f"{chr(10).join(company_summaries)}\n\n"
        f"Is this an industry-only query (no role/skills provided)? {'YES' if is_industry_only else 'NO'}\n\n"
        f"Generate your response following the structure and rules above."
    )


def _no_results_message(search_context: Dict[str, Any]) -> str:
    """Build an informative message when search returns 0 results.
    Tells the user what was searched and suggests concrete alternatives.
    """
    role = search_context.get("target_role", "")
    industry = search_context.get("target_industry", "")
    location = search_context.get("location") or search_context.get("location") or search_context.get("target_location") or "Netherlands"

    if role and industry:
        return (
            f"I searched for {role} roles in {industry} in {location}, "
            f"but didn't find matches in the current database. "
            f"The database has stronger coverage for tech and engineering roles. "
            f"Try a related title like 'Supply Chain Manager' or 'Operations Manager', "
            f"or search by industry only to see what's actively hiring."
        )
    if role:
        return (
            f"I searched for {role} roles in {location} but didn't find matches. "
            f"Try a different job title or search by industry instead — "
            f"for example, 'Software Engineer', 'Data Analyst', or 'Product Manager'."
        )
    if industry:
        return (
            f"I searched for companies in {industry} in {location} but didn't find matches. "
            f"Try a different industry or add a role title to narrow the search."
        )
    return (
        f"I couldn't find matches for that search in {location}. "
        f"Try specifying a role title or industry — for example, "
        f"'Software Engineer in Amsterdam' or 'Fintech companies'."
    )


def _fallback_response(
    companies: List[Dict[str, Any]],
    search_context: Dict[str, Any],
) -> str:
    industry = search_context.get("target_industry")
    role = search_context.get("target_role")
    location = search_context.get("location") or search_context.get("target_location")
    descriptor = industry or role or "matching"
    return f"Found {len(companies)} {descriptor} companies in {location or 'the Netherlands'}."


def _extract_chunk_text(content: Any) -> str:
    """Pull plain text out of a Gemini stream chunk's content (str/list/None)."""
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for p in content:
            if isinstance(p, str):
                parts.append(p)
            elif isinstance(p, dict):
                parts.append(p.get("text", ""))
            elif hasattr(p, "text"):
                parts.append(str(p.text))
        return "".join(parts)
    return str(content)


async def _generate_response_text(
    companies: List[Dict[str, Any]],
    message: str,
    search_context: Dict[str, Any],
) -> str:
    """Generate a conversational response about the search results (one-shot)."""
    if not companies:
        return ""
    prompt = _build_response_prompt(companies, message, search_context)
    try:
        result = await llm.ainvoke(prompt, called_from="response_builder")
        raw = getattr(result, "content", None) or str(result)
        text = _extract_chunk_text(raw).strip()
        if text:
            return text
    except (
        asyncio.TimeoutError,
        httpx.HTTPError,
        ConnectionError,
        RuntimeError,
        ValueError,
        TypeError,
    ) as e:
        # CR-3: narrow from blanket Exception. LLM transports + JSON
        # parsing are the realistic failure modes here; anything else
        # (a coding bug) should surface, not be hidden by a warning.
        logger.warning("Response text generation failed: %s", e)
    return _fallback_response(companies, search_context)


def build_panel_data(
    companies: List[Dict[str, Any]],
    search_context: Dict[str, Any],
) -> Dict[str, Any]:
    """Build the panel_data payload from search results (sync, no LLM)."""
    if not companies:
        return {"action": "clear"}
    frontend_companies = [transform_company_for_frontend(c) for c in companies]
    search_summary = {
        "role": search_context.get("target_role"),
        "industry": search_context.get("target_industry"),
        "location": search_context.get("location") or search_context.get("target_location"),
        "count": len(frontend_companies),
    }
    return {
        "action": "show_companies",
        "companies": frontend_companies,
        "search_summary": search_summary,
    }


async def stream_chat_response(
    companies: List[Dict[str, Any]],
    message: str,
    search_context: Dict[str, Any],
    user_id: Optional[str] = None,
):
    """Async generator yielding text chunks of the conversational wrapper.

    On streaming failure (network blip, malformed chunk, etc.) falls back to
    a single deterministic sentence so the user still sees something.
    """
    if not companies:
        yield _no_results_message(search_context)
        return

    prompt = _build_response_prompt(companies, message, search_context)
    streamed_any = False
    try:
        async for chunk in protected_astream(
            llm._get_instance(),
            prompt,
            model_name=settings.llm_model,
            user_id=user_id,
            called_from="response_stream",
        ):
            text = _extract_chunk_text(getattr(chunk, "content", ""))
            if text:
                streamed_any = True
                yield text
    except (
        asyncio.TimeoutError,
        httpx.HTTPError,
        ConnectionError,
        RuntimeError,
        ValueError,
        TypeError,
    ) as e:
        # CR-3: streaming failure modes are transport + chunk-parse. A
        # coding bug should NOT be swallowed here — let it surface.
        logger.warning("Response text streaming failed: %s", e)

    if not streamed_any:
        yield _fallback_response(companies, search_context)
