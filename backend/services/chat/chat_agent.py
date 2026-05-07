# backend/services/chat/chat_agent.py
"""
Chat agent using Gemini tool calling.

One LLM call decides intent + extracts fields + calls tools.
Shares the same search pipeline as /browse (execute_core_search).
"""
import asyncio
import logging
from typing import Any, Dict, List, Optional

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage

from core.llm import llm
from services.chat.tools import CHAT_TOOLS
from services.search.core_search_service import CoreSearchInput, execute_core_search

logger = logging.getLogger(__name__)


def _extract_text(content: Any) -> str:
    """Extract plain string from Gemini content (may be string, list of parts, or content block)."""
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for part in content:
            if isinstance(part, str):
                parts.append(part)
            elif isinstance(part, dict):
                parts.append(part.get("text", ""))
            elif hasattr(part, "text"):
                parts.append(str(part.text))
        return "".join(parts)
    if isinstance(content, dict):
        return content.get("text", str(content))
    if hasattr(content, "text"):
        return str(content.text)
    return str(content)


_SYSTEM_PROMPT_TEMPLATE = """\
You are Akira, a career search assistant for the Netherlands job market.

TOOLS:
- search_companies: Use when user wants to find companies/jobs. Extract role, industry, location from their message.
- get_company_details: Use when user asks about a specific company by name.
- clarify: Use ONLY when the message has no role, no industry, AND no location to search with.

RULES:
- Job titles (Software Engineer, Data Scientist, Product Manager) go in target_role
- Business sectors (Healthcare, Fintech, Manufacturing, Staffing, Logistics, Retail) go in target_industry
- "staffing", "staffing agencies", "staffing companies" → target_industry = "Staffing"
- NEVER put a job title in target_industry
- Extract ONLY from the user's current message
- Profile below is background — only use it when user says "for me", "my skills", "my background"
- When user says "what about X?" or "how about X?", they're switching — search with X
- When user says "show me more", call search_companies with exclude_ids set to already-shown IDs

USER PROFILE (background only):
{profile_summary}
"""


def _build_profile_summary(profile: Dict[str, Any]) -> str:
    if not profile:
        return "No profile available."
    parts = []
    if profile.get("target_role"):
        parts.append(f"Role: {profile['target_role']}")
    if profile.get("target_industry"):
        parts.append(f"Industry: {profile['target_industry']}")
    if profile.get("target_location"):
        parts.append(f"Location: {profile['target_location']}")
    if profile.get("resume_skills"):
        skills = profile["resume_skills"]
        if isinstance(skills, list):
            parts.append(f"Skills: {', '.join(skills[:8])}")
    if profile.get("years_experience"):
        parts.append(f"Experience: {profile['years_experience']} years")
    return "\n".join(parts) if parts else "No profile details."


def _format_history(history: List[Dict[str, Any]]) -> list:
    """Convert history dicts to LangChain messages, keep last 10."""
    messages = []
    for item in history[-10:]:
        role = item.get("role", "user")
        content = item.get("content", "")
        if not content:
            continue
        if role == "user":
            messages.append(HumanMessage(content=content))
        else:
            messages.append(AIMessage(content=content))
    return messages


async def _search_companies_tool(
    tool_args: Dict[str, Any],
    profile: Dict[str, Any],
    shown_company_ids: List[str],
    thread_id: str,
) -> Dict[str, Any]:
    """Dispatch search_companies tool call to execute_core_search."""
    raw_fields: Dict[str, Any] = {}
    explicit_fields = set()

    if tool_args.get("target_role"):
        raw_fields["target_role"] = tool_args["target_role"]
        explicit_fields.add("target_role")
    if tool_args.get("target_industry"):
        raw_fields["target_industry"] = tool_args["target_industry"]
        explicit_fields.add("target_industry")
    if tool_args.get("location"):
        raw_fields["target_location"] = tool_args["location"]
        explicit_fields.add("target_location")
    if tool_args.get("skills"):
        raw_fields["skills"] = tool_args["skills"]
        explicit_fields.add("skills")

    exclude_from_tool = set(tool_args.get("exclude_ids") or [])
    exclude_ids = set(shown_company_ids) | exclude_from_tool

    search_input = CoreSearchInput(
        raw_fields=raw_fields,
        explicit_fields=explicit_fields,
    )

    profile_for_search = {
        "id": profile.get("id"),
        "skills": profile.get("skills", profile.get("resume_skills", [])),
        "languages": profile.get("languages", []),
        "career_level": profile.get("career_level"),
        "target_location": profile.get("target_location"),
    }

    result = await execute_core_search(
        search_input=search_input,
        mode="chat",
        user_profile=profile_for_search,
        limit=10,
        thread_id=thread_id,
        exclude_ids=exclude_ids if exclude_ids else None,
    )

    return {
        "companies": result.companies if result.success else [],
        "normalized_fields": result.normalized_fields,
        "search_context": raw_fields,
    }


async def _get_company_details(company_name: str) -> Dict[str, Any]:
    """Query Supabase companies table by name."""
    try:
        from utils.db_auth import get_shared_supabase
        client, error = get_shared_supabase()
        if error or client is None:
            logger.warning(f"get_company_details: Supabase unavailable — {error}")
            return {"company": None}
        response = await asyncio.to_thread(
            lambda: client.table("companies")
            .select("name, industry, location, description, website, open_job_count")
            .ilike("name", f"%{company_name}%")
            .limit(1)
            .execute()
        )
        if response.data:
            return {"company": response.data[0]}
    except Exception as e:
        logger.warning(f"get_company_details failed for {company_name}: {e}")
    return {"company": None}


async def handle_chat_message(
    message: str,
    history: List[Dict[str, Any]],
    profile: Dict[str, Any],
    thread_id: str,
    shown_company_ids: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """
    Main chat handler using Gemini tool calling.

    Returns:
        {"response": str, "panel_data": dict, "companies": list, "search_context": dict}
    """
    if shown_company_ids is None:
        shown_company_ids = []

    system_prompt = _SYSTEM_PROMPT_TEMPLATE.format(
        profile_summary=_build_profile_summary(profile)
    )
    history_msgs = _format_history(history)
    all_messages = [SystemMessage(content=system_prompt)] + history_msgs + [HumanMessage(content=message)]

    # NOTE: _get_instance().bind_tools() bypasses the _LLMProxy retry/semaphore wrapper.
    # bind_tools returns a new runnable that the proxy cannot intercept, so we call
    # _get_instance() directly here. Acceptable for MVP; revisit if retry semantics
    # are needed for tool-calling paths.
    llm_with_tools = llm._get_instance().bind_tools(CHAT_TOOLS)
    ai_response = await llm_with_tools.ainvoke(all_messages)

    tool_calls = getattr(ai_response, "tool_calls", []) or []

    if not tool_calls:
        return {
            "response": _extract_text(ai_response.content),
            "panel_data": {"action": "clear"},
            "companies": [],
            "search_context": {},
        }

    tool_call = tool_calls[0]
    tool_name = tool_call["name"]
    tool_args = tool_call.get("args", {})
    logger.info(f"TOOL CALL: {tool_name} args={tool_args}")

    if tool_name == "clarify":
        return {
            "response": tool_args.get("question", "Could you tell me more about the role or industry you're looking for?"),
            "panel_data": {"action": "clear"},
            "companies": [],
            "search_context": {},
        }

    if tool_name == "get_company_details":
        details = await _get_company_details(tool_args.get("company_name", ""))
        company = details.get("company")
        if company:
            response_text = (
                f"Here's what I found about {company.get('name', tool_args.get('company_name', ''))}:\n"
                f"Industry: {company.get('industry', 'N/A')}\n"
                f"Location: {company.get('location', 'N/A')}\n"
                f"Open jobs: {company.get('open_job_count', 0)}\n"
                f"{company.get('description', '')}"
            )
        else:
            response_text = f"I couldn't find details for {tool_args.get('company_name', 'that company')} in our database."
        return {
            "response": response_text,
            "panel_data": {"action": "clear"},
            "companies": [],
            "search_context": {},
        }

    if tool_name == "search_companies":
        search_result = await _search_companies_tool(tool_args, profile, shown_company_ids, thread_id)
        companies = search_result["companies"]
        search_context = search_result["search_context"]

        from services.chat.response_builder import build_chat_response
        response_data = await build_chat_response(
            companies=companies,
            message=message,
            profile=profile,
            search_context=search_context,
        )

        return {
            "response": response_data["response"],
            "panel_data": response_data["panel_data"],
            "companies": companies,
            "search_context": search_context,
        }

    logger.warning(f"Unknown tool call: {tool_name}")
    return {
        "response": "I'm not sure how to help with that. Could you rephrase?",
        "panel_data": {"action": "clear"},
        "companies": [],
        "search_context": {},
    }
