"""
Formats company search results into panel_data for the frontend,
and generates a conversational response text via Gemini.
"""
import logging
from typing import Any, Dict, List

from core.llm import llm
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
            "response": "I couldn't find any matching companies for that search. Try different criteria — a different industry, location, or role.",
            "panel_data": {"action": "clear"},
        }

    frontend_companies = [transform_company_for_frontend(c) for c in companies]

    search_summary = {
        "role": search_context.get("target_role"),
        "industry": search_context.get("target_industry"),
        "location": search_context.get("target_location"),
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


def _build_response_prompt(
    companies: List[Dict[str, Any]],
    message: str,
    search_context: Dict[str, Any],
) -> str:
    role = search_context.get("target_role")
    industry = search_context.get("target_industry")
    location = search_context.get("target_location")

    # Build company context for the LLM
    company_summaries = []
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

    return (
        f"User asked: \"{message}\"\n"
        f"Search criteria: {', '.join(context_parts) if context_parts else 'broad search'}\n"
        f"Found {len(companies)} companies. Top results: {', '.join(top_names)}.\n\n"
        "Write ONE short sentence (max 20 words) acknowledging the results. "
        "Be specific — mention the industry/role/count. No bullet points. No markdown."
    )


def _fallback_response(
    companies: List[Dict[str, Any]],
    search_context: Dict[str, Any],
) -> str:
    industry = search_context.get("target_industry")
    role = search_context.get("target_role")
    location = search_context.get("target_location")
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
    """Generate a 1-sentence conversational summary of the search results."""
    if not companies:
        return ""
    prompt = _build_response_prompt(companies, message, search_context)
    try:
        result = await llm.ainvoke(prompt)
        raw = getattr(result, "content", None) or str(result)
        text = _extract_chunk_text(raw).strip()
        if text:
            return text
    except Exception as e:
        logger.warning(f"Response text generation failed: {e}")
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
        "location": search_context.get("target_location"),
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
):
    """Async generator yielding text chunks of the conversational wrapper.

    On streaming failure (network blip, malformed chunk, etc.) falls back to
    a single deterministic sentence so the user still sees something.
    """
    if not companies:
        yield "I couldn't find any matching companies for that search. Try different criteria — a different industry, location, or role."
        return

    prompt = _build_response_prompt(companies, message, search_context)
    streamed_any = False
    try:
        # Bypass _LLMProxy for streaming; the SSE layer enforces its own deadline.
        async for chunk in llm._get_instance().astream(prompt):
            text = _extract_chunk_text(getattr(chunk, "content", ""))
            if text:
                streamed_any = True
                yield text
    except Exception as e:
        logger.warning(f"Response text streaming failed: {e}")

    if not streamed_any:
        yield _fallback_response(companies, search_context)
