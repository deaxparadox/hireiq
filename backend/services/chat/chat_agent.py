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

from config.settings import settings
from core.llm import llm, protected_ainvoke, protected_astream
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
- clarify: Use when the message has no role AND no industry (location alone is not enough to search).

RULES:
- Job titles (Software Engineer, Data Scientist, Product Manager) go in target_role
- Business sectors (Healthcare, Fintech, Manufacturing, Staffing, Logistics, Retail) go in target_industry
- "staffing", "staffing agencies", "staffing companies" → target_industry = "Staffing"
- NEVER put a job title in target_industry
- Extract ONLY from the user's current message
- Profile below is background — only use it when user says "for me", "my skills", "my background"
- When user says "what about X?" or "how about X?", they're switching — search with X
- When user says "show me more", call search_companies with exclude_ids set to already-shown IDs
- After returning industry-only results (no role or skills specified), suggest the user share their target role, key skills, or both — the more detail, the better the matches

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


# ~4 chars/token is a safe rule-of-thumb across Gemini/OpenAI tokenizers.
# 8000 token budget = ~32000 chars of recent history, keeps total prompt size
# bounded even when individual messages are very long.
_HISTORY_MAX_MESSAGES = 10
_HISTORY_MAX_CHARS = 32_000


def _format_history(history: List[Dict[str, Any]]) -> list:
    """Convert history dicts to LangChain messages with count + char-budget caps.

    The prior implementation capped on message count only. A user could send
    10 long messages (50k+ chars each) and bloat the prompt to ~500k tokens,
    pushing latency and cost. We walk from newest -> oldest, accumulating a
    char budget, and stop once either the message cap or char cap is reached.
    """
    messages: list = []
    char_budget = _HISTORY_MAX_CHARS
    for item in reversed(history[-_HISTORY_MAX_MESSAGES:]):
        role = item.get("role", "user")
        content = item.get("content", "")
        if not content:
            continue
        if len(content) > char_budget:
            # Truncating mid-message preserves recency over completeness.
            content = content[-char_budget:]
            char_budget = 0
        else:
            char_budget -= len(content)
        if role == "user":
            messages.append(HumanMessage(content=content))
        else:
            messages.append(AIMessage(content=content))
        if char_budget <= 0:
            break
    messages.reverse()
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
        raw_fields["location"] = tool_args["location"]
        explicit_fields.add("location")
    if tool_args.get("skills"):
        raw_fields["skills"] = tool_args["skills"]
        explicit_fields.add("skills")

    exclude_from_tool = set(tool_args.get("exclude_ids") or [])
    exclude_ids = set(shown_company_ids) | exclude_from_tool

    search_input = CoreSearchInput(
        raw_fields=raw_fields,
        explicit_fields=explicit_fields,
    )

    result = await execute_core_search(
        search_input=search_input,
        mode="chat",
        user_profile=profile,
        limit=10,
        thread_id=thread_id,
        exclude_ids=exclude_ids if exclude_ids else None,
        use_profile_fallback=False,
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
        from utils.sql import escape_ilike
        client, error = get_shared_supabase()
        if error or client is None:
            logger.warning(f"get_company_details: Supabase unavailable — {error}")
            return {"company": None}
        # Escape ILIKE wildcards in user input so e.g. "%" doesn't match every
        # company. PostgREST parameterizes the value so this isn't SQLi —
        # purely a result-set-explosion / timing guard.
        safe_name = escape_ilike(company_name)
        if not safe_name:
            return {"company": None}
        response = await asyncio.to_thread(
            lambda: client.table("companies")
            .select("name, industry, location, description, website, open_job_count")
            .ilike("name", f"%{safe_name}%")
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

    # bind_tools returns a new runnable that the proxy cannot intercept directly,
    # so we route the call through `protected_ainvoke` (core/llm.py) to re-apply
    # the proxy's semaphore / retry / timeout / cost-logging semantics. Audit B5.
    llm_with_tools = llm._get_instance().bind_tools(CHAT_TOOLS)
    ai_response = await protected_ainvoke(
        llm_with_tools, all_messages, model_name=settings.llm_model
    )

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


async def handle_chat_message_stream(
    message: str,
    history: List[Dict[str, Any]],
    profile: Dict[str, Any],
    thread_id: str,
    shown_company_ids: Optional[List[str]] = None,
):
    """
    Streaming variant of handle_chat_message. Yields events:

      {"type": "text",       "chunk": str}    — incremental text token(s)
      {"type": "panel_data", "data": dict, "companies": list, "search_context": dict}
      {"type": "final",      "response": str} — full accumulated response text

    Caller is responsible for SSE encoding / persistence. Always emits exactly
    one "final" event at the end so callers know the stream is done and can
    update state.
    """
    if shown_company_ids is None:
        shown_company_ids = []

    system_prompt = _SYSTEM_PROMPT_TEMPLATE.format(
        profile_summary=_build_profile_summary(profile)
    )
    history_msgs = _format_history(history)
    all_messages = [SystemMessage(content=system_prompt)] + history_msgs + [HumanMessage(content=message)]

    # bind_tools wrapped via `protected_astream` so the stream is bounded by the
    # proxy's semaphore + wall-clock timeout, with end-of-stream cost logging.
    # Audit B5 — no retry on streams (a partial stream cannot be safely retried
    # without duplicating output), so on failure we fall back to protected_ainvoke.
    llm_with_tools = llm._get_instance().bind_tools(CHAT_TOOLS)

    # Stream the tool-decision call. With Gemini, when a tool is going to be
    # called the streamed chunks usually carry no content (tool args arrive
    # at end-of-stream). When no tool is called, content tokens stream in
    # the normal way and we forward them to the caller as they arrive.
    streamed_text_parts: List[str] = []
    aggregated = None
    try:
        async for chunk in protected_astream(
            llm_with_tools, all_messages, model_name=settings.llm_model
        ):
            aggregated = chunk if aggregated is None else aggregated + chunk
            # Forward content tokens only if no tool call has materialized yet.
            current_tool_calls = getattr(aggregated, "tool_calls", None) or []
            if not current_tool_calls:
                text = _extract_text(getattr(chunk, "content", ""))
                if text:
                    streamed_text_parts.append(text)
                    yield {"type": "text", "chunk": text}
    except Exception as e:
        # Stream failure: fall through to non-streaming path below so the
        # user still gets *some* response. protected_ainvoke re-applies retry.
        logger.warning("chat stream failed mid-tool-decision (%s); falling back", e)
        aggregated = await protected_ainvoke(
            llm_with_tools, all_messages, model_name=settings.llm_model
        )

    tool_calls = getattr(aggregated, "tool_calls", []) or []

    # No tool call: text was already streamed; emit empty panel + final.
    if not tool_calls:
        full_text = "".join(streamed_text_parts) or _extract_text(getattr(aggregated, "content", ""))
        yield {
            "type": "panel_data",
            "data": {"action": "clear"},
            "companies": [],
            "search_context": {},
        }
        yield {"type": "final", "response": full_text}
        return

    # Tool path: any text we accidentally streamed should be discarded by
    # the client. Emit a reset chunk so the frontend can clear the partial
    # message before tool-result text arrives.
    if streamed_text_parts:
        yield {"type": "text_reset"}
        streamed_text_parts.clear()

    tool_call = tool_calls[0]
    tool_name = tool_call["name"]
    tool_args = tool_call.get("args", {})

    # clarify and get_company_details produce static text — no LLM stream.
    if tool_name == "clarify":
        text = tool_args.get("question") or "Could you tell me more about the role or industry you're looking for?"
        yield {"type": "text", "chunk": text}
        yield {"type": "panel_data", "data": {"action": "clear"}, "companies": [], "search_context": {}}
        yield {"type": "final", "response": text}
        return

    if tool_name == "get_company_details":
        details = await _get_company_details(tool_args.get("company_name", ""))
        company = details.get("company")
        if company:
            text = (
                f"Here's what I found about {company.get('name', tool_args.get('company_name', ''))}:\n"
                f"Industry: {company.get('industry', 'N/A')}\n"
                f"Location: {company.get('location', 'N/A')}\n"
                f"Open jobs: {company.get('open_job_count', 0)}\n"
                f"{company.get('description', '')}"
            )
        else:
            text = f"I couldn't find details for {tool_args.get('company_name', 'that company')} in our database."
        yield {"type": "text", "chunk": text}
        yield {"type": "panel_data", "data": {"action": "clear"}, "companies": [], "search_context": {}}
        yield {"type": "final", "response": text}
        return

    if tool_name == "search_companies":
        search_result = await _search_companies_tool(tool_args, profile, shown_company_ids, thread_id)
        companies = search_result["companies"]
        search_context = search_result["search_context"]

        # Send panel_data first so cards render while the wrapper text streams.
        from services.chat.response_builder import (
            stream_chat_response,
            build_panel_data,
        )

        panel_data = build_panel_data(companies, search_context)
        yield {
            "type": "panel_data",
            "data": panel_data,
            "companies": companies,
            "search_context": search_context,
        }

        # Stream the conversational wrapper sentence.
        wrapper_parts: List[str] = []
        async for chunk in stream_chat_response(
            companies=companies,
            message=message,
            search_context=search_context,
        ):
            wrapper_parts.append(chunk)
            yield {"type": "text", "chunk": chunk}

        yield {"type": "final", "response": "".join(wrapper_parts)}
        return

    logger.warning(f"Unknown tool call: {tool_name}")
    fallback = "I'm not sure how to help with that. Could you rephrase?"
    yield {"type": "text", "chunk": fallback}
    yield {"type": "panel_data", "data": {"action": "clear"}, "companies": [], "search_context": {}}
    yield {"type": "final", "response": fallback}
