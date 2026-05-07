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


async def _generate_response_text(
    companies: List[Dict[str, Any]],
    message: str,
    search_context: Dict[str, Any],
) -> str:
    """Generate a 1-sentence conversational summary of the search results."""
    count = len(companies)
    role = search_context.get("target_role")
    industry = search_context.get("target_industry")
    location = search_context.get("target_location")

    context_parts = []
    if industry:
        context_parts.append(f"industry: {industry}")
    if role:
        context_parts.append(f"role: {role}")
    if location:
        context_parts.append(f"location: {location}")

    top_names = [c.get("name", "") for c in companies[:3] if c.get("name")]

    role_hint = ""
    if not role and industry:
        role_hint = (
            f"\n\nAfter the summary sentence, add this EXACT follow-up on a new line:\n"
            f"\"Right now I'm showing all {count} {industry} companies. "
            f"The more you tell me, the better I can match — your target role, key skills, "
            f"visa sponsorship needs, preferred company size, work arrangement (remote/hybrid), "
            f"or language preferences. Even just a role or a few skills will help me show "
            f"which companies have matching open positions for you.\""
        )

    prompt = (
        f"User asked: \"{message}\"\n"
        f"Search criteria: {', '.join(context_parts) if context_parts else 'broad search'}\n"
        f"Found {count} companies. Top results: {', '.join(top_names)}.\n\n"
        "Write ONE short sentence (max 20 words) acknowledging the results. "
        f"Be specific — mention the industry/role/count. No bullet points. No markdown.{role_hint}"
    )

    try:
        result = await llm.ainvoke(prompt)
        raw = getattr(result, "content", None) or str(result)
        # Gemini may return content as list of parts — extract plain text
        if isinstance(raw, list):
            text = "".join(
                p.get("text", "") if isinstance(p, dict)
                else (str(p.text) if hasattr(p, "text") else str(p))
                for p in raw
            ).strip()
        else:
            text = str(raw).strip()
        if text:
            return text
    except Exception as e:
        logger.warning(f"Response text generation failed: {e}")

    descriptor = industry or role or "matching"
    return f"Found {count} {descriptor} companies in {location or 'the Netherlands'}."
