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


async def _generate_response_text(
    companies: List[Dict[str, Any]],
    message: str,
    search_context: Dict[str, Any],
) -> str:
    """Generate a conversational response about search results."""
    count = len(companies)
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

    prompt = (
        f"{_RESPONSE_SYSTEM_PROMPT}\n"
        f"User asked: \"{message}\"\n"
        f"Search criteria: industry={industry or 'not specified'}, "
        f"role={role or 'not specified'}, location={location or 'not specified'}\n"
        f"Found {count} companies total. Top results:\n"
        f"{chr(10).join(company_summaries)}\n\n"
        f"Is this an industry-only query (no role/skills provided)? {'YES' if is_industry_only else 'NO'}\n\n"
        f"Generate your response following the structure and rules above."
    )

    try:
        result = await llm.ainvoke(prompt)
        raw = getattr(result, "content", None) or str(result)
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
