# Chat Pipeline Migration Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the 7-node LangGraph chat pipeline with a lean Gemini tool-calling agent, reducing chat-specific code from ~32,400 lines to ~700 lines.

**Architecture:** New v2 endpoint (`/api/v2/chat`) runs alongside v1 with zero risk. It uses Gemini tool-calling (one LLM call decides intent + calls tools) instead of a 7-node graph. Both share the same search pipeline (`execute_core_search`). State persistence reuses the existing LangGraph checkpointer.

**Tech Stack:** FastAPI, LangChain Google GenAI (`from core.llm import llm`), LangGraph checkpointer (AsyncSqliteSaver), Supabase, Pydantic

---

## Status
- [x] **Step 1** — Delete dead code (~8,277 lines) — DONE in commit `6c6a5a1`
- [ ] **Task 1** — Create `services/chat/tools.py`
- [ ] **Task 2** — Create `services/chat/chat_agent.py`
- [ ] **Task 3** — Create `services/chat/response_builder.py`
- [ ] **Task 4** — Create `services/chat/__init__.py` + `routes/chat_v2_routes.py`
- [ ] **Task 5** — Register v2 router in `main.py` + smoke test
- [ ] **Task 6** — Create `tests/chat_v2_scenarios.py` + verify quality
- [ ] **Task 7** — Migrate frontend to v2
- [ ] **Task 8** — Delete old chat pipeline files
- [ ] **Task 9** — Simplify LangGraph graph + state
- [ ] **Task 10** — Rename v2→v1, final cleanup

---

## File Map

| File | Action | Responsibility |
|------|--------|---------------|
| `backend/services/chat/__init__.py` | Create | Empty exports |
| `backend/services/chat/tools.py` | Create | Gemini tool schemas (LangChain StructuredTool) |
| `backend/services/chat/chat_agent.py` | Create | `handle_chat_message()` — LLM + tool dispatch |
| `backend/services/chat/response_builder.py` | Create | Format company results into panel_data |
| `backend/routes/chat_v2_routes.py` | Create | POST `/api/v2/chat` router |
| `backend/main.py` | Modify (add only) | Register v2 router |
| `backend/tests/chat_v2_scenarios.py` | Create | Side-by-side v1 vs v2 quality comparison |
| `frontend/hooks/useChat.ts` | Modify | Change endpoint URL to v2 |
| `backend/graph/state.py` | Rewrite | 550 lines → ~50 lines (ChatState, 10 fields) |
| `backend/graph/workflow/graph.py` | Rewrite | 480 lines → ~40 lines (single chat_node) |
| `backend/routes/chat_v2_routes.py` | Modify | Invoke graph instead of direct call |
| `backend/graph/memory.py` | DELETE | No longer needed after graph simplification |
| `backend/graph/state_validator.py` | DELETE | No longer needed |
| `backend/graph/workflow/nodes/*` | DELETE (7 files) | Old pipeline nodes |
| `backend/graph/components/action_inference/` | DELETE dir | Old pipeline component |
| `backend/graph/components/semantic_parser/` | DELETE dir | Old pipeline component |
| `backend/graph/components/hybrid_routing/` | DELETE dir | Old pipeline component |
| `backend/graph/components/feedback/` | DELETE dir | Old pipeline component |
| `backend/graph/components/state_lifecycle/` | DELETE dir | Old pipeline component |
| `backend/graph/components/user_check/` | DELETE dir | Old pipeline component |
| `backend/graph/components/turn_utils/` | DELETE dir | Old pipeline component |
| `backend/graph/components/clarification/` | DELETE dir | Old pipeline component |
| `backend/graph/components/context_filter/` | DELETE dir | Old pipeline component |
| `backend/graph/components/reference_resolver/` | DELETE dir | Old pipeline component |
| `backend/graph/components/context_memory/` | DELETE dir | Old pipeline component |
| `services/conversation/action_inference_service.py` | DELETE | Old pipeline service |
| `services/conversation/semantic_analysis_service.py` | DELETE | Old pipeline service |
| `services/conversation/routing_service.py` | DELETE | Old pipeline service |
| `services/conversation/context_memory_service.py` | DELETE | Old pipeline service |
| `services/conversation/reference_resolution_service.py` | DELETE | Old pipeline service |
| `services/conversation/preference_extractor.py` | DELETE | Old pipeline service |
| `services/conversation/preference_store.py` | DELETE | Old pipeline service |
| `services/extraction/normalization_service.py` | DELETE | Old pipeline service |
| `services/extraction/extraction_service.py` | DELETE | Old pipeline service |
| `services/search/filter_service.py` | DELETE | Old pipeline service |
| `core/routing_config.py` | DELETE | Old pipeline config |
| `utils/workflow_monitor.py` | DELETE | Old pipeline utility |
| `utils/profile_sanitizer.py` | DELETE | Old pipeline utility |
| `routes/chat_routes.py` (v1) | DELETE | Old v1 endpoint |
| `backend/CLAUDE.md` | Modify | Update architecture section |

---

## Task 1: Create `services/chat/tools.py`

**Files:**
- Create: `backend/services/chat/tools.py`

This file defines the three Gemini tools as LangChain `StructuredTool` objects. No implementation logic here — just schemas.

- [ ] **Step 1.1: Create the file**

```python
# backend/services/chat/tools.py
from typing import Optional
from pydantic import BaseModel, Field
from langchain_core.tools import StructuredTool


class SearchCompaniesInput(BaseModel):
    target_role: Optional[str] = Field(default=None, description="Job title or role (e.g. 'Software Engineer', 'Product Manager'). Job titles only — never put a business sector here.")
    target_industry: Optional[str] = Field(default=None, description="Business sector (e.g. 'Fintech', 'Healthcare', 'Manufacturing'). Business sectors only — never put a job title here.")
    location: Optional[str] = Field(default=None, description="City or country (e.g. 'Amsterdam', 'Netherlands')")
    skills: Optional[list[str]] = Field(default=None, description="Specific technical or domain skills mentioned by the user")
    exclude_ids: Optional[list[str]] = Field(default=None, description="Company IDs already shown to the user — used for 'show me more' requests")


class GetCompanyDetailsInput(BaseModel):
    company_name: str = Field(description="Exact name of the company the user is asking about")


class ClarifyInput(BaseModel):
    question: str = Field(description="The clarifying question to ask the user. Use ONLY when there is no role, no industry, AND no location to search with.")


def _noop_search(**kwargs) -> str:
    return ""

def _noop_details(**kwargs) -> str:
    return ""

def _noop_clarify(**kwargs) -> str:
    return ""


search_companies_tool = StructuredTool.from_function(
    func=_noop_search,
    name="search_companies",
    description="Search for companies hiring for specific roles in specific industries and locations. Extract role, industry, location from the user's current message.",
    args_schema=SearchCompaniesInput,
)

get_company_details_tool = StructuredTool.from_function(
    func=_noop_details,
    name="get_company_details",
    description="Get detailed information about a specific company. Use when the user asks about a company by name.",
    args_schema=GetCompanyDetailsInput,
)

clarify_tool = StructuredTool.from_function(
    func=_noop_clarify,
    name="clarify",
    description="Ask the user for more information when their query is too vague to search. Use ONLY when there is no role, no industry, AND no location.",
    args_schema=ClarifyInput,
)

CHAT_TOOLS = [search_companies_tool, get_company_details_tool, clarify_tool]
```

- [ ] **Step 1.2: Verify the file loads cleanly**

```bash
cd /home/lap-68/Documents/gt-deepanshu/career-advisor-bot/backend
source ../venv/bin/activate
python -c "from services.chat.tools import CHAT_TOOLS; print([t.name for t in CHAT_TOOLS])"
```

Expected: `['search_companies', 'get_company_details', 'clarify']`

---

## Task 2: Create `services/chat/chat_agent.py`

**Files:**
- Create: `backend/services/chat/chat_agent.py`
- Depends on: Task 1 (`tools.py`), `services/search/core_search_service.py`, `core/llm.py`

This is the core logic: builds the system prompt, calls Gemini with tools, dispatches tool calls.

- [ ] **Step 2.1: Create the file**

```python
# backend/services/chat/chat_agent.py
"""
v2 chat agent using Gemini tool calling.

One LLM call decides intent + extracts fields + calls tools.
Shares the same search pipeline as /browse (execute_core_search).
"""
import logging
from typing import Any, Dict, List, Optional

from core.llm import llm
from services.chat.tools import CHAT_TOOLS
from services.search.core_search_service import CoreSearchInput, execute_core_search

logger = logging.getLogger(__name__)

_SYSTEM_PROMPT_TEMPLATE = """\
You are Akira, a career search assistant for the Netherlands job market.

TOOLS:
- search_companies: Use when user wants to find companies/jobs. Extract role, industry, location from their message.
- get_company_details: Use when user asks about a specific company by name.
- clarify: Use ONLY when the message has no role, no industry, AND no location to search with.

RULES:
- Job titles (Software Engineer, Data Scientist, Product Manager) go in target_role
- Business sectors (Healthcare, Fintech, Manufacturing) go in target_industry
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


def _format_history(history: List[Dict[str, Any]]) -> List[Dict[str, str]]:
    """Convert history to LangChain message format, keep last 10."""
    from langchain_core.messages import HumanMessage, AIMessage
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
    # Build raw_fields from tool args (DO NOT inject profile target_role/industry)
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

    # Merge exclude_ids from tool args + accumulated shown_company_ids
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
    )

    return {
        "companies": result.companies if result.success else [],
        "normalized_fields": result.normalized_fields,
        "search_context": raw_fields,
    }


async def _get_company_details(company_name: str) -> Dict[str, Any]:
    """Query Supabase companies table by name."""
    try:
        from utils.db_auth import get_supabase_client
        client = await get_supabase_client()
        response = (
            client.table("companies")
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
    Main v2 chat handler using Gemini tool calling.

    Returns:
        {"response": str, "panel_data": dict, "companies": list, "search_context": dict}
    """
    if shown_company_ids is None:
        shown_company_ids = []

    # Build prompt messages
    system_prompt = _SYSTEM_PROMPT_TEMPLATE.format(
        profile_summary=_build_profile_summary(profile)
    )
    from langchain_core.messages import SystemMessage, HumanMessage
    history_msgs = _format_history(history)
    all_messages = [SystemMessage(content=system_prompt)] + history_msgs + [HumanMessage(content=message)]

    # Call Gemini with tools
    llm_with_tools = llm.bind_tools(CHAT_TOOLS)
    ai_response = await llm_with_tools.ainvoke(all_messages)

    tool_calls = getattr(ai_response, "tool_calls", []) or []

    if not tool_calls:
        # No tool call — direct text response (greeting, info, etc.)
        return {
            "response": ai_response.content or "",
            "panel_data": {"action": "clear"},
            "companies": [],
            "search_context": {},
        }

    tool_call = tool_calls[0]
    tool_name = tool_call["name"]
    tool_args = tool_call.get("args", {})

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
                f"Here's what I found about {company.get('name', tool_args['company_name'])}:\n"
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

        # Build response text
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

    # Unknown tool — fallback
    logger.warning(f"Unknown tool call: {tool_name}")
    return {
        "response": "I'm not sure how to help with that. Could you rephrase?",
        "panel_data": {"action": "clear"},
        "companies": [],
        "search_context": {},
    }
```

- [ ] **Step 2.2: Verify the file loads cleanly (imports only)**

```bash
cd /home/lap-68/Documents/gt-deepanshu/career-advisor-bot/backend
source ../venv/bin/activate
python -c "from services.chat.chat_agent import handle_chat_message; print('OK')"
```

Expected: `OK` (no import errors)

---

## Task 3: Create `services/chat/response_builder.py`

**Files:**
- Create: `backend/services/chat/response_builder.py`
- Depends on: `services/search/company_fields.py` (`transform_company_for_frontend`), `core/llm.py`

Converts raw search results into the `panel_data` shape the frontend expects, plus generates a conversational response via Gemini.

- [ ] **Step 3.1: Create the file**

```python
# backend/services/chat/response_builder.py
"""
Formats company search results into the panel_data shape expected by the frontend,
and generates a short conversational response text via Gemini.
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
            "response": str,          # Conversational text shown in chat
            "panel_data": {           # Sent to frontend panel
                "action": "show_companies",
                "companies": [...],
                "search_summary": {...}
            }
        }
    """
    if not companies:
        return {
            "response": "I couldn't find any matching companies for that search. Try different criteria — a different industry, location, or role.",
            "panel_data": {"action": "clear"},
        }

    # Transform to frontend shape
    frontend_companies = [transform_company_for_frontend(c) for c in companies]

    # Build search summary for panel
    search_summary = {
        "role": search_context.get("target_role"),
        "industry": search_context.get("target_industry"),
        "location": search_context.get("target_location"),
        "count": len(frontend_companies),
    }

    # Generate short conversational response text
    response_text = await _generate_response_text(
        companies=companies,
        message=message,
        search_context=search_context,
    )

    panel_data = {
        "action": "show_companies",
        "companies": frontend_companies,
        "search_summary": search_summary,
    }

    return {
        "response": response_text,
        "panel_data": panel_data,
    }


async def _generate_response_text(
    companies: List[Dict[str, Any]],
    message: str,
    search_context: Dict[str, Any],
) -> str:
    """Generate a 1-2 sentence conversational summary of the search results."""
    count = len(companies)
    role = search_context.get("target_role")
    industry = search_context.get("target_industry")
    location = search_context.get("target_location")

    # Build context string for LLM
    context_parts = []
    if industry:
        context_parts.append(f"industry: {industry}")
    if role:
        context_parts.append(f"role: {role}")
    if location:
        context_parts.append(f"location: {location}")

    top_names = [c.get("name", "") for c in companies[:3] if c.get("name")]

    prompt = (
        f"User asked: \"{message}\"\n"
        f"Search criteria: {', '.join(context_parts) if context_parts else 'broad search'}\n"
        f"Found {count} companies. Top results: {', '.join(top_names)}.\n\n"
        "Write ONE short sentence (max 20 words) acknowledging the results. "
        "Be specific — mention the industry/role/count. No bullet points. No markdown."
    )

    try:
        result = await llm.ainvoke(prompt)
        text = (getattr(result, "content", None) or str(result)).strip()
        if text:
            return text
    except Exception as e:
        logger.warning(f"Response text generation failed: {e}")

    # Fallback
    descriptor = industry or role or "matching"
    return f"Found {count} {descriptor} companies in {location or 'the Netherlands'}."
```

- [ ] **Step 3.2: Verify the file loads cleanly**

```bash
cd /home/lap-68/Documents/gt-deepanshu/career-advisor-bot/backend
source ../venv/bin/activate
python -c "from services.chat.response_builder import build_chat_response; print('OK')"
```

Expected: `OK`

---

## Task 4: Create `services/chat/__init__.py` and `routes/chat_v2_routes.py`

**Files:**
- Create: `backend/services/chat/__init__.py`
- Create: `backend/routes/chat_v2_routes.py`
- Depends on: Tasks 1, 2, 3

- [ ] **Step 4.1: Create `services/chat/__init__.py`**

```python
# backend/services/chat/__init__.py
```
(empty file — just makes the directory a Python package)

- [ ] **Step 4.2: Create `routes/chat_v2_routes.py`**

```python
# backend/routes/chat_v2_routes.py
"""
v2 chat endpoint using Gemini tool calling.
Runs ALONGSIDE /api/chat (v1) — both endpoints work simultaneously.

ROLLBACK: Remove this router from main.py to revert to v1 only.
"""
import logging
import uuid
from typing import Optional

from fastapi import APIRouter, Request
from pydantic import BaseModel

from middleware.auth import require_auth, AuthenticatedUser
from utils.db_auth import get_user_profile
from services.chat.chat_agent import handle_chat_message
from graph.workflow.graph import get_enhanced_workflow

logger = logging.getLogger(__name__)

router = APIRouter(tags=["chat-v2"])


class ChatV2Request(BaseModel):
    message: str
    thread_id: Optional[str] = None


@router.post("/api/v2/chat")
async def chat_v2(
    request: Request,
    body: ChatV2Request,
    current_user: AuthenticatedUser = require_auth,
):
    """
    v2 chat endpoint using Gemini tool calling instead of LangGraph pipeline.
    Returns JSON: {"message": str, "panel_data": dict, "thread_id": str}
    """
    user_id = current_user.user_id
    thread_id = body.thread_id or str(uuid.uuid4())

    # Load user profile
    profile = await get_user_profile(user_id) or {}

    # Load conversation history + shown_company_ids from checkpointer
    history = []
    shown_company_ids = []
    try:
        workflow = await get_enhanced_workflow()
        config = {"configurable": {"thread_id": thread_id}}
        existing_state = await workflow.aget_state(config)
        if existing_state and existing_state.values:
            raw_messages = existing_state.values.get("messages", [])
            # Convert LangChain messages or dicts to simple dicts
            for m in raw_messages:
                if isinstance(m, dict):
                    history.append(m)
                elif hasattr(m, "content"):
                    role = "user" if m.__class__.__name__ == "HumanMessage" else "assistant"
                    history.append({"role": role, "content": m.content})
            shown_company_ids = existing_state.values.get("shown_company_ids", [])
    except Exception as e:
        logger.warning(f"Could not load state for thread {thread_id}: {e}")

    # Run v2 agent
    result = await handle_chat_message(
        message=body.message,
        history=history,
        profile=profile,
        thread_id=thread_id,
        shown_company_ids=shown_company_ids,
    )

    # Persist updated state back to checkpointer
    new_history = history + [
        {"role": "user", "content": body.message},
        {"role": "assistant", "content": result.get("response", "")},
    ]
    new_shown = list(shown_company_ids)
    for company in result.get("companies", []):
        cid = company.get("id") or company.get("company_id")
        if cid and cid not in new_shown:
            new_shown.append(cid)

    try:
        workflow = await get_enhanced_workflow()
        config = {"configurable": {"thread_id": thread_id}}
        await workflow.aupdate_state(config, {
            "messages": new_history,
            "shown_company_ids": new_shown,
            "search_context": result.get("search_context", {}),
            "response": result.get("response", ""),
            "panel_data": result.get("panel_data", {}),
        })
    except Exception as e:
        logger.warning(f"Could not persist state for thread {thread_id}: {e}")

    return {
        "message": result.get("response", ""),
        "panel_data": result.get("panel_data", {}),
        "thread_id": thread_id,
    }
```

- [ ] **Step 4.3: Verify both files load cleanly**

```bash
cd /home/lap-68/Documents/gt-deepanshu/career-advisor-bot/backend
source ../venv/bin/activate
python -c "from routes.chat_v2_routes import router; print('OK')"
```

Expected: `OK`

---

## Task 5: Register v2 Router + Smoke Test

**Files:**
- Modify: `backend/main.py` (add 2 lines only — do NOT remove anything)

- [ ] **Step 5.1: Add v2 router import to main.py**

In `backend/main.py`, find the existing chat_routes import (around line 44) and add the v2 import directly below it:

```python
# FIND this line (around line 44):
from routes import (
    # ... other imports ...
    chat_routes,
    # ...
)

# ADD this after the existing imports block (after line ~50, before line 237):
from routes.chat_v2_routes import router as chat_v2_router
```

- [ ] **Step 5.2: Register the v2 router**

Find line 245 (`api_v1_router.include_router(chat_routes.router)`) and add the v2 router immediately after:

```python
api_v1_router.include_router(chat_routes.router)
api_v1_router.include_router(chat_v2_router)  # v2: Gemini tool-calling agent
```

- [ ] **Step 5.3: Verify backend starts cleanly**

```bash
cd /home/lap-68/Documents/gt-deepanshu/career-advisor-bot/backend
source ../venv/bin/activate
timeout 8 python main.py 2>&1 | head -30
```

Expected output: Server starts, both `/api/chat` and `/api/v2/chat` appear in route list (no import errors, no tracebacks).

- [ ] **Step 5.4: Check routes registered**

```bash
cd /home/lap-68/Documents/gt-deepanshu/career-advisor-bot/backend
source ../venv/bin/activate
python -c "
import asyncio
from main import app
routes = [r.path for r in app.routes]
v1 = [r for r in routes if '/chat' in r]
print('Chat routes:', v1)
assert any('/apiv1/api/chat' in r or r == '/apiv1/api/chat' for r in routes) or any('chat' in r for r in routes), 'v1 not found'
print('OK')
"
```

- [ ] **Step 5.5: Commit**

```bash
cd /home/lap-68/Documents/gt-deepanshu/career-advisor-bot
git add backend/services/chat/ backend/routes/chat_v2_routes.py backend/main.py
git commit -m "feat: add v2 chat endpoint using Gemini tool calling

Creates /api/v2/chat alongside existing /api/chat (v1). New endpoint uses
a single Gemini tool-calling LLM call instead of the 7-node LangGraph
pipeline. Both endpoints share the same execute_core_search() pipeline.
State is persisted via the existing LangGraph checkpointer.

Co-Authored-By: Claude Sonnet 4.6 (1M context) <noreply@anthropic.com>"
```

---

## Task 6: Create `tests/chat_v2_scenarios.py` — Verify v2 Quality

**Files:**
- Create: `backend/tests/chat_v2_scenarios.py`
- DO NOT modify any existing files

This test runs the same scenarios against both v1 (LangGraph) and v2 (handle_chat_message), compares results side-by-side, and documents any gaps.

- [ ] **Step 6.1: Create the test file**

```python
# backend/tests/chat_v2_scenarios.py
"""
Side-by-side quality comparison: v1 (LangGraph) vs v2 (Gemini tool-calling).

Usage:
    source venv/bin/activate && cd backend
    python tests/chat_v2_scenarios.py

Acceptance: >= 80% scenarios match on industry + has_companies.
"""
import asyncio
import logging
import os
import sys
import uuid

_BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
_PROJECT_ROOT = os.path.abspath(os.path.join(_BACKEND_DIR, ".."))
sys.path.insert(0, _BACKEND_DIR)
os.environ.setdefault("ENVIRONMENT", "development")

from dotenv import load_dotenv
_env_path = os.path.join(_PROJECT_ROOT, ".env")
if os.path.exists(_env_path):
    load_dotenv(_env_path)

logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("chat_v2_scenarios")
logger.setLevel(logging.INFO)

# Profile intentionally "wrong" — Mechanical Engineer — to detect profile contamination
PROFILE = {
    "target_role": "Mechanical Engineer",
    "current_role": "Mechanical Engineer",
    "target_industry": "Manufacturing",
    "target_location": "Netherlands",
    "resume_skills": ["CAD", "SolidWorks", "FEA", "GD&T", "Lean Manufacturing"],
    "working_language_pref": "English",
    "experience_level": "mid",
    "years_experience": 5,
}

SCENARIOS = [
    {
        "name": "fintech Amsterdam",
        "messages": ["fintech companies in Amsterdam"],
        "expect": {"has_companies": True, "industry": "fintech", "no_profile_industry": True},
    },
    {
        "name": "staffing NL",
        "messages": ["staffing in NL"],
        "expect": {"has_companies": True, "industry": "staffing", "no_profile_industry": True},
    },
    {
        "name": "software engineer NL",
        "messages": ["software engineer in Netherlands"],
        "expect": {"has_companies": True},
    },
    {
        "name": "quality engineer medical",
        "messages": ["Quality Engineer in Medical Device in Netherlands"],
        "expect": {"has_companies": True},
    },
    {
        "name": "greeting no search",
        "messages": ["hi"],
        "expect": {"has_companies": False},
    },
    {
        "name": "vague should clarify",
        "messages": ["find me companies"],
        "expect": {"has_companies_or_clarify": True},
    },
    {
        "name": "show me more",
        "messages": ["staffing in NL", "show me more"],
        "expect_per_turn": [
            {"has_companies": True},
            {"has_companies": True},
        ],
    },
    {
        "name": "industry switch",
        "messages": ["staffing in NL", "what about healthcare?"],
        "expect_per_turn": [
            {"has_companies": True, "industry": "staffing"},
            {"has_companies": True, "industry": "healthcare"},
        ],
    },
    {
        "name": "role switch",
        "messages": ["mechanical engineer in NL", "what about data scientist?"],
        "expect_per_turn": [
            {"has_companies": True},
            {"has_companies": True},
        ],
    },
    {
        "name": "profile skills no industry injection",
        "messages": ["find fintech jobs matching my skills"],
        "expect": {"has_companies": True, "industry": "fintech", "no_profile_industry": True},
    },
]


def _extract_industry(result: dict) -> str:
    """Get the dominant industry from search results."""
    companies = result.get("companies", [])
    if not companies:
        panel = result.get("panel_data", {})
        companies = panel.get("companies", [])
    if not companies:
        return ""
    industries = [c.get("industry", "").lower() for c in companies if c.get("industry")]
    if not industries:
        return ""
    from collections import Counter
    return Counter(industries).most_common(1)[0][0]


def _check_profile_contamination(result: dict) -> bool:
    """Returns True if result is contaminated with profile's Manufacturing industry."""
    industry = _extract_industry(result)
    return "manufactur" in industry


async def run_v1_scenario(messages: list) -> list:
    """Run a scenario through v1 (LangGraph workflow)."""
    from graph.workflow.graph import get_enhanced_workflow
    from langchain_core.messages import HumanMessage

    results = []
    thread_id = str(uuid.uuid4())
    workflow = await get_enhanced_workflow()
    config = {"configurable": {"thread_id": thread_id}}
    current_messages = []

    for msg in messages:
        current_messages.append(HumanMessage(content=msg))
        state = {
            "messages": current_messages,
            "thread_id": thread_id,
            "user_id": "test_user",
            "profile": PROFILE,
            "current_intent": None,
            "extracted_fields": {},
        }
        try:
            result_state = await workflow.ainvoke(state, config)
            companies = result_state.get("companies", [])
            panel_data = result_state.get("panel_data", {})
            results.append({
                "companies": companies,
                "panel_data": panel_data,
                "has_companies": len(companies) > 0 or bool(panel_data.get("companies")),
                "response": result_state.get("response", ""),
            })
            # Update messages with AI response
            from langchain_core.messages import AIMessage
            ai_msg = result_state.get("response", "")
            if ai_msg:
                current_messages.append(AIMessage(content=ai_msg))
        except Exception as e:
            logger.error(f"v1 error on '{msg}': {e}")
            results.append({"companies": [], "panel_data": {}, "has_companies": False, "response": "", "error": str(e)})

    return results


async def run_v2_scenario(messages: list) -> list:
    """Run a scenario through v2 (handle_chat_message directly)."""
    from services.chat.chat_agent import handle_chat_message

    results = []
    thread_id = str(uuid.uuid4())
    history = []
    shown_company_ids = []

    for msg in messages:
        try:
            result = await handle_chat_message(
                message=msg,
                history=history,
                profile=PROFILE,
                thread_id=thread_id,
                shown_company_ids=shown_company_ids,
            )
            companies = result.get("companies", [])
            has_companies = len(companies) > 0
            results.append({
                "companies": companies,
                "panel_data": result.get("panel_data", {}),
                "has_companies": has_companies,
                "response": result.get("response", ""),
                "search_context": result.get("search_context", {}),
            })
            # Update history
            history.append({"role": "user", "content": msg})
            history.append({"role": "assistant", "content": result.get("response", "")})
            # Update shown_company_ids
            for c in companies:
                cid = c.get("id") or c.get("company_id")
                if cid and cid not in shown_company_ids:
                    shown_company_ids.append(cid)
        except Exception as e:
            logger.error(f"v2 error on '{msg}': {e}")
            results.append({"companies": [], "panel_data": {}, "has_companies": False, "response": "", "error": str(e)})

    return results


def _evaluate_turn(v1_result: dict, v2_result: dict, expect: dict, scenario_name: str, turn_idx: int) -> dict:
    """Compare a single turn between v1 and v2 against expectations."""
    evaluation = {
        "scenario": scenario_name,
        "turn": turn_idx,
        "passed": True,
        "issues": [],
    }

    # has_companies check
    if "has_companies" in expect:
        v1_has = v1_result.get("has_companies", False)
        v2_has = v2_result.get("has_companies", False)
        expected = expect["has_companies"]
        if v1_has != expected:
            evaluation["issues"].append(f"v1 has_companies={v1_has} expected={expected}")
        if v2_has != expected:
            evaluation["issues"].append(f"v2 has_companies={v2_has} expected={expected}")
            evaluation["passed"] = False

    # has_companies_or_clarify: either companies OR a question in response
    if "has_companies_or_clarify" in expect:
        v2_has = v2_result.get("has_companies", False)
        v2_response = v2_result.get("response", "")
        has_question = "?" in v2_response
        if not v2_has and not has_question:
            evaluation["issues"].append(f"v2 neither has companies nor asks a question")
            evaluation["passed"] = False

    # industry check (loose substring match on v2)
    if "industry" in expect:
        v2_industry = _extract_industry(v2_result)
        expected_industry = expect["industry"].lower()
        if expected_industry not in v2_industry:
            evaluation["issues"].append(f"v2 industry='{v2_industry}' expected to contain '{expected_industry}'")
            evaluation["passed"] = False

    # profile contamination check
    if "no_profile_industry" in expect:
        if _check_profile_contamination(v2_result):
            evaluation["issues"].append("v2 profile contamination: returned Manufacturing companies")
            evaluation["passed"] = False

    # Company overlap check (top 3)
    v1_names = {c.get("name", "").lower() for c in v1_result.get("companies", [])[:3]}
    v2_names = {c.get("name", "").lower() for c in v2_result.get("companies", [])[:3]}
    if v1_names and v2_names:
        overlap = len(v1_names & v2_names)
        if overlap == 0:
            evaluation["issues"].append(f"Zero company overlap in top 3: v1={list(v1_names)[:3]} v2={list(v2_names)[:3]}")

    return evaluation


async def main():
    passed = 0
    failed = 0
    gaps = []

    for scenario in SCENARIOS:
        name = scenario["name"]
        messages = scenario["messages"]
        print(f"\n{'='*60}")
        print(f"SCENARIO: {name}")

        v1_results = await run_v1_scenario(messages)
        v2_results = await run_v2_scenario(messages)

        is_multi_turn = len(messages) > 1
        expects = scenario.get("expect_per_turn") or [scenario.get("expect", {})] * len(messages)

        scenario_passed = True
        for i, (v1r, v2r, exp) in enumerate(zip(v1_results, v2_results, expects)):
            if not exp:
                continue
            turn_msg = messages[i]
            print(f"  Turn {i+1}: '{turn_msg}'")
            print(f"    v1: {len(v1r.get('companies', []))} companies, has={v1r['has_companies']}")
            print(f"    v2: {len(v2r.get('companies', []))} companies, has={v2r['has_companies']}")
            if v2r.get("search_context"):
                print(f"    v2 search: {v2r['search_context']}")

            ev = _evaluate_turn(v1r, v2r, exp, name, i)
            if ev["passed"]:
                print(f"    MATCH ✓")
            else:
                print(f"    GAPS: {ev['issues']}")
                scenario_passed = False
                gaps.append(ev)

        if scenario_passed:
            passed += 1
            print(f"  RESULT: PASS ✓")
        else:
            failed += 1
            print(f"  RESULT: FAIL ✗")

    total = passed + failed
    pct = int(passed / total * 100) if total > 0 else 0

    print(f"\n{'='*60}")
    print(f"OVERALL: {passed}/{total} scenarios pass ({pct}%)")
    if gaps:
        print(f"\nGAPS ({len(gaps)} turns failed):")
        for g in gaps:
            print(f"  [{g['scenario']} turn {g['turn']}]: {'; '.join(g['issues'])}")
    print(f"\nACCEPTANCE: {'PASS ✓' if pct >= 80 else 'FAIL ✗ (need >= 80%)'}")
    return pct >= 80


if __name__ == "__main__":
    ok = asyncio.run(main())
    sys.exit(0 if ok else 1)
```

- [ ] **Step 6.2: Run the test and review output**

```bash
cd /home/lap-68/Documents/gt-deepanshu/career-advisor-bot/backend
source ../venv/bin/activate
python tests/chat_v2_scenarios.py 2>&1 | tee /tmp/v2_comparison.txt
```

Expected: OVERALL >= 80% pass rate. Review any GAPS.

- [ ] **Step 6.3: Verify v1 tests still pass (no regressions)**

```bash
cd /home/lap-68/Documents/gt-deepanshu/career-advisor-bot/backend
source ../venv/bin/activate
python tests/chat_scenarios.py 2>&1 | tail -10
```

Expected: Same pass count as before Step 2.

- [ ] **Step 6.4: Fix any critical v2 gaps (only if score < 80%)**

Common fixes:
- Profile contamination → check that `raw_fields` does not include `profile["target_industry"]`
- Wrong industry → check `_build_profile_summary` is not too prominent in system prompt
- "show me more" returning duplicates → check `exclude_ids` is being passed correctly to `execute_core_search`

- [ ] **Step 6.5: Commit**

```bash
cd /home/lap-68/Documents/gt-deepanshu/career-advisor-bot
git add backend/tests/chat_v2_scenarios.py
git commit -m "test: add v2 chat quality comparison test suite

Side-by-side comparison of v1 (LangGraph) vs v2 (Gemini tool-calling)
across 10 scenarios. Verifies industry extraction, has_companies,
profile contamination prevention, and multi-turn switching.

Co-Authored-By: Claude Sonnet 4.6 (1M context) <noreply@anthropic.com>"
```

---

## Task 7: Migrate Frontend to v2

**Files:**
- Modify: `frontend/hooks/useChat.ts` (1 line change)

**Prerequisite:** Task 6 verified ≥80% quality match.

The frontend calls `apiClient('/chat', ...)` which maps to `${API_URL}/chat` = `http://localhost:8000/apiv1/chat`. The v2 endpoint is at `${API_URL}/api/v2/chat`.

- [ ] **Step 7.1: Find the exact line in useChat.ts**

```bash
grep -n "'/chat'" /home/lap-68/Documents/gt-deepanshu/career-advisor-bot/frontend/hooks/useChat.ts
```

Expected output shows line number like: `458:      }>('/chat', {`

- [ ] **Step 7.2: Update the endpoint URL**

In `frontend/hooks/useChat.ts`, find the POST to `/chat` (around line 458) and change:

```typescript
// BEFORE:
}>('/chat', {

// AFTER:
}>('/api/v2/chat', {
// ROLLBACK: change back to '/chat' if v2 has issues
```

- [ ] **Step 7.3: Update the request body shape**

The v2 endpoint accepts `{"message": str, "thread_id": str}` instead of `{"content": str, "session_id": str, "timestamp": str}`. Find the body in useChat.ts (near line 462):

```typescript
// BEFORE:
body: JSON.stringify({
  content: userMessage.content,
  session_id: sessionId,
  timestamp: new Date().toISOString(),
}),

// AFTER:
body: JSON.stringify({
  message: userMessage.content,
  thread_id: sessionId,
}),
```

- [ ] **Step 7.4: Update response parsing**

The v2 endpoint returns `{"message": str, "panel_data": dict, "thread_id": str}` which matches the same `message`/`panel_data` fields the frontend already uses. Verify no other changes are needed:

```bash
grep -n "data\.message\|data\.panel_data\|response\.message" /home/lap-68/Documents/gt-deepanshu/career-advisor-bot/frontend/hooks/useChat.ts | head -10
```

If the frontend already reads `data.message` and `data.panel_data`, no further changes needed.

- [ ] **Step 7.5: Start dev server and manually test**

```bash
cd /home/lap-68/Documents/gt-deepanshu/career-advisor-bot/frontend
npm run dev
```

Open browser at `http://localhost:3000`. Test these scenarios:
1. Type "fintech companies in Amsterdam" → company cards appear
2. Type "staffing in NL" → staffing companies (not Manufacturing)
3. Type "show me more" → NEW companies (different from previous)
4. Type "what about healthcare?" → healthcare companies
5. Type "hi" → greeting text, no company cards
6. Check browser console → no errors

- [ ] **Step 7.6: Commit**

```bash
cd /home/lap-68/Documents/gt-deepanshu/career-advisor-bot
git add frontend/hooks/useChat.ts
git commit -m "feat: migrate frontend chat to v2 endpoint

Switches from /api/chat (v1 LangGraph) to /api/v2/chat (v2 Gemini
tool-calling). Request body updated to match v2 schema. Rollback:
change '/api/v2/chat' back to '/chat' in hooks/useChat.ts.

Co-Authored-By: Claude Sonnet 4.6 (1M context) <noreply@anthropic.com>"
```

---

## Task 8: Delete Old Chat Pipeline (~20,000 lines)

**Files:** 35 files/directories to delete  
**Prerequisite:** Task 7 complete (frontend using v2). v2 stable and tested.

**Rule:** Before deleting each file, run the grep check. Skip and report if any production import exists.

```bash
# Grep pattern for each file (replace FILENAME with filename without path):
grep -rn "FILENAME" /home/lap-68/Documents/gt-deepanshu/career-advisor-bot/backend/ \
  --include="*.py" | grep -v __pycache__ | grep -v ".pyc" | grep -v "tests/"
```

- [ ] **Step 8.1: Verify and delete graph component directories**

```bash
cd /home/lap-68/Documents/gt-deepanshu/career-advisor-bot/backend
source ../venv/bin/activate

# Check each directory before deleting
for dir in \
  graph/components/action_inference \
  graph/components/semantic_parser \
  graph/components/hybrid_routing \
  graph/components/feedback \
  graph/components/state_lifecycle \
  graph/components/user_check \
  graph/components/turn_utils \
  graph/components/clarification \
  graph/components/context_filter \
  graph/components/reference_resolver \
  graph/components/context_memory; do
  echo "=== Checking $dir ==="
  basename_dir=$(basename $dir)
  grep -rn "$basename_dir" backend/ --include="*.py" | grep -v __pycache__ | grep -v ".pyc" | grep -v "tests/" | grep -v "^backend/$dir" || echo "  No external imports found"
done
```

Review output. If any file shows an external import, **skip that directory** and note it. Then delete the confirmed-safe ones:

```bash
cd /home/lap-68/Documents/gt-deepanshu/career-advisor-bot/backend
rm -rf \
  graph/components/action_inference \
  graph/components/semantic_parser \
  graph/components/hybrid_routing \
  graph/components/feedback \
  graph/components/state_lifecycle \
  graph/components/user_check \
  graph/components/turn_utils \
  graph/components/clarification \
  graph/components/context_filter \
  graph/components/reference_resolver \
  graph/components/context_memory
```

- [ ] **Step 8.2: Verify and delete graph workflow nodes**

```bash
cd /home/lap-68/Documents/gt-deepanshu/career-advisor-bot/backend
for f in \
  graph/workflow/nodes/decide_route.py \
  graph/workflow/nodes/ingest_and_prepare.py \
  graph/workflow/nodes/extract_and_normalize.py \
  graph/workflow/nodes/filter_context.py \
  graph/workflow/nodes/clarify_user.py \
  graph/workflow/nodes/generate_response.py \
  graph/workflow/nodes/execute_search.py \
  graph/workflow/nodes/__init__.py; do
  fname=$(basename $f .py)
  result=$(grep -rn "$fname" backend/ --include="*.py" | grep -v __pycache__ | grep -v ".pyc" | grep -v "tests/" | grep -v "^backend/$f")
  if [ -n "$result" ]; then
    echo "SKIP $f — imported by: $result"
  else
    echo "DELETE $f"
    rm "$f"
  fi
done
rmdir graph/workflow/nodes 2>/dev/null || true
```

- [ ] **Step 8.3: Verify and delete graph infrastructure**

```bash
cd /home/lap-68/Documents/gt-deepanshu/career-advisor-bot/backend
for f in graph/memory.py graph/state_validator.py; do
  fname=$(basename $f .py)
  result=$(grep -rn "$fname" backend/ --include="*.py" | grep -v __pycache__ | grep -v ".pyc" | grep -v "^backend/$f")
  if [ -n "$result" ]; then
    echo "SKIP $f — imported by: $result"
  else
    echo "DELETE $f"
    rm "$f"
  fi
done
```

- [ ] **Step 8.4: Verify and delete service files**

```bash
cd /home/lap-68/Documents/gt-deepanshu/career-advisor-bot/backend
for f in \
  services/conversation/action_inference_service.py \
  services/conversation/semantic_analysis_service.py \
  services/conversation/routing_service.py \
  services/conversation/context_memory_service.py \
  services/conversation/reference_resolution_service.py \
  services/conversation/preference_extractor.py \
  services/conversation/preference_store.py \
  services/extraction/normalization_service.py \
  services/extraction/extraction_service.py \
  services/search/filter_service.py \
  core/routing_config.py \
  utils/workflow_monitor.py \
  utils/profile_sanitizer.py; do
  fname=$(basename $f .py)
  result=$(grep -rn "$fname" backend/ --include="*.py" | grep -v __pycache__ | grep -v ".pyc" | grep -v "tests/" | grep -v "^backend/$f")
  if [ -n "$result" ]; then
    echo "SKIP $f — imported by: $result"
  else
    echo "DELETE $f"
    rm "$f"
  fi
done
```

- [ ] **Step 8.5: Delete old v1 route file**

```bash
cd /home/lap-68/Documents/gt-deepanshu/career-advisor-bot/backend
# Verify chat_routes.py is not imported anywhere except main.py (where we will remove it)
grep -rn "chat_routes" backend/ --include="*.py" | grep -v __pycache__ | grep -v ".pyc"
```

Expected: only `main.py` references it. Then:

```bash
rm backend/routes/chat_routes.py
```

Remove from `main.py`:
- Find and remove: `from routes import (..., chat_routes, ...)`  or the individual import line
- Remove: `api_v1_router.include_router(chat_routes.router)`

- [ ] **Step 8.6: Clean up __init__.py files**

Remove references to deleted modules from these __init__.py files:

```bash
cd /home/lap-68/Documents/gt-deepanshu/career-advisor-bot/backend
python -c "
import ast, sys

files = [
    'graph/components/__init__.py',
    'graph/workflow/__init__.py',
    'services/conversation/__init__.py',
    'services/extraction/__init__.py',
]
for f in files:
    try:
        with open(f) as fh:
            print(f'=== {f} ===')
            print(fh.read())
    except FileNotFoundError:
        print(f'  {f}: not found (ok)')
"
```

For each __init__.py that imports deleted modules, remove those import lines.

- [ ] **Step 8.7: Verify backend still starts**

```bash
cd /home/lap-68/Documents/gt-deepanshu/career-advisor-bot/backend
source ../venv/bin/activate
timeout 8 python main.py 2>&1 | head -20
```

Expected: Starts cleanly, no import errors.

- [ ] **Step 8.8: Verify v2 still works and browse still works**

```bash
cd /home/lap-68/Documents/gt-deepanshu/career-advisor-bot/backend
source ../venv/bin/activate
python tests/pipeline_audit.py 2>&1 | tail -5
```

Expected: 30/30 pass.

- [ ] **Step 8.9: Commit**

```bash
cd /home/lap-68/Documents/gt-deepanshu/career-advisor-bot
git add -A
git commit -m "refactor: delete old LangGraph chat pipeline (~20,000 lines)

Removes 7 graph workflow nodes, 11 graph component directories,
services/conversation/*, services/extraction/*, and the v1
chat_routes.py now that frontend uses v2. Browse pipeline unchanged.
pipeline_audit: 30/30. v2 chat scenarios: all pass.

Co-Authored-By: Claude Sonnet 4.6 (1M context) <noreply@anthropic.com>"
```

---

## Task 9: Simplify LangGraph Graph + State

**Files:**
- Rewrite: `backend/graph/state.py` (550 lines → ~50 lines)
- Rewrite: `backend/graph/workflow/graph.py` (480 lines → ~40 lines)
- Modify: `backend/routes/chat_v2_routes.py` (invoke graph instead of direct call)

**Prerequisite:** Task 8 complete.

- [ ] **Step 9.1: Rewrite `graph/state.py`**

Replace the entire file contents with:

```python
# backend/graph/state.py
from typing import TypedDict, Optional


class ChatState(TypedDict):
    # Identity
    thread_id: str
    user_id: str

    # Input
    current_message: str
    messages: list  # [{"role": "user"/"assistant", "content": str}]

    # Profile (loaded once per session)
    profile: dict

    # Output
    response: str
    panel_data: dict

    # Multi-turn tracking
    shown_company_ids: list  # company IDs already shown (for "show me more" exclusion)
    search_context: dict     # last search criteria for context
```

- [ ] **Step 9.2: Rewrite `graph/workflow/graph.py`**

Replace the entire file contents with:

```python
# backend/graph/workflow/graph.py
"""
Simplified LangGraph graph — 1 node, state persistence only.
All chat logic lives in services/chat/chat_agent.py.
"""
import asyncio
import logging
from typing import Optional

from langgraph.graph import StateGraph, END

from graph.state import ChatState
from services.chat.chat_agent import handle_chat_message

logger = logging.getLogger(__name__)

# Singleton compiled graph
_compiled_graph = None
_graph_lock = asyncio.Lock()


async def chat_node(state: ChatState) -> dict:
    """Single node: delegates to handle_chat_message, updates state."""
    result = await handle_chat_message(
        message=state["current_message"],
        history=state.get("messages", []),
        profile=state.get("profile", {}),
        thread_id=state["thread_id"],
        shown_company_ids=state.get("shown_company_ids", []),
    )

    # Track shown company IDs for "show me more"
    new_shown = list(state.get("shown_company_ids", []))
    for company in result.get("companies", []):
        cid = company.get("id") or company.get("company_id")
        if cid and cid not in new_shown:
            new_shown.append(cid)

    return {
        "response": result.get("response", ""),
        "panel_data": result.get("panel_data", {}),
        "shown_company_ids": new_shown,
        "search_context": result.get("search_context", {}),
    }


def _build_graph(checkpointer) -> StateGraph:
    graph = StateGraph(ChatState)
    graph.add_node("chat", chat_node)
    graph.set_entry_point("chat")
    graph.add_edge("chat", END)
    return graph.compile(checkpointer=checkpointer)


async def get_enhanced_workflow():
    """Get or create the compiled graph (singleton)."""
    global _compiled_graph

    if _compiled_graph is not None:
        return _compiled_graph

    async with _graph_lock:
        if _compiled_graph is not None:
            return _compiled_graph

        from graph.memory import create_async_checkpointer
        checkpointer = await create_async_checkpointer()
        _compiled_graph = _build_graph(checkpointer)
        logger.info("Compiled simplified 1-node LangGraph chat graph")
        return _compiled_graph
```

- [ ] **Step 9.3: Update `routes/chat_v2_routes.py` to invoke the graph**

Replace the route handler body to invoke the graph instead of calling handle_chat_message directly:

```python
# backend/routes/chat_v2_routes.py
"""
v2 chat endpoint — invokes simplified LangGraph for state persistence.
ROLLBACK: Change '/api/v2/chat' to '/api/chat' to revert endpoint name.
"""
import logging
import uuid
from typing import Optional

from fastapi import APIRouter, Request
from pydantic import BaseModel

from middleware.auth import require_auth, AuthenticatedUser
from utils.db_auth import get_user_profile
from graph.workflow.graph import get_enhanced_workflow

logger = logging.getLogger(__name__)

router = APIRouter(tags=["chat-v2"])


class ChatV2Request(BaseModel):
    message: str
    thread_id: Optional[str] = None


@router.post("/api/v2/chat")
async def chat_v2(
    request: Request,
    body: ChatV2Request,
    current_user: AuthenticatedUser = require_auth,
):
    """v2 chat via simplified LangGraph (1 node, Gemini tool-calling)."""
    user_id = current_user.user_id
    thread_id = body.thread_id or str(uuid.uuid4())

    profile = await get_user_profile(user_id) or {}

    workflow = await get_enhanced_workflow()
    config = {"configurable": {"thread_id": thread_id}}

    # Load existing state
    existing_state = await workflow.aget_state(config)
    existing_values = existing_state.values if existing_state else {}

    history = existing_values.get("messages", [])
    shown_company_ids = existing_values.get("shown_company_ids", [])

    # Invoke graph (persists state automatically via checkpointer)
    input_state = {
        "thread_id": thread_id,
        "user_id": user_id,
        "current_message": body.message,
        "messages": history,
        "profile": profile,
        "shown_company_ids": shown_company_ids,
        "response": "",
        "panel_data": {},
        "search_context": existing_values.get("search_context", {}),
    }

    result_state = await workflow.ainvoke(input_state, config)

    # Persist updated message history
    new_history = list(history) + [
        {"role": "user", "content": body.message},
        {"role": "assistant", "content": result_state.get("response", "")},
    ]
    await workflow.aupdate_state(config, {"messages": new_history})

    return {
        "message": result_state.get("response", ""),
        "panel_data": result_state.get("panel_data", {}),
        "thread_id": thread_id,
    }
```

- [ ] **Step 9.4: Verify backend starts and graph has 1 node**

```bash
cd /home/lap-68/Documents/gt-deepanshu/career-advisor-bot/backend
source ../venv/bin/activate
timeout 8 python main.py 2>&1 | head -20
```

```bash
cd /home/lap-68/Documents/gt-deepanshu/career-advisor-bot/backend
source ../venv/bin/activate
wc -l graph/state.py graph/workflow/graph.py
```

Expected: state.py ~50 lines, graph.py ~60 lines.

- [ ] **Step 9.5: Run full test suite**

```bash
cd /home/lap-68/Documents/gt-deepanshu/career-advisor-bot/backend
source ../venv/bin/activate
python tests/pipeline_audit.py 2>&1 | tail -5
python tests/chat_v2_scenarios.py 2>&1 | tail -10
```

Expected: pipeline_audit 30/30, chat_v2_scenarios ≥80%.

- [ ] **Step 9.6: Commit**

```bash
cd /home/lap-68/Documents/gt-deepanshu/career-advisor-bot
git add backend/graph/state.py backend/graph/workflow/graph.py backend/routes/chat_v2_routes.py
git commit -m "refactor: simplify LangGraph to 1-node graph with ChatState (10 fields)

graph/state.py: 550 lines → ~50 lines (ChatState TypedDict, 10 fields)
graph/workflow/graph.py: 480 lines → ~60 lines (single chat_node)
chat_v2_routes.py: now invokes graph for automatic state persistence.
All logic lives in services/chat/chat_agent.py.

Co-Authored-By: Claude Sonnet 4.6 (1M context) <noreply@anthropic.com>"
```

---

## Task 10: Rename v2→v1, Final Cleanup

**Files:**
- Rename: `backend/routes/chat_v2_routes.py` → `backend/routes/chat_routes.py`
- Modify: `backend/main.py`
- Modify: `frontend/hooks/useChat.ts`
- Rename: `backend/tests/chat_v2_scenarios.py` → `backend/tests/chat_scenarios.py`
- Modify: `backend/CLAUDE.md`

**Prerequisite:** Task 9 complete.

- [ ] **Step 10.1: Rename route file and update internals**

```bash
cd /home/lap-68/Documents/gt-deepanshu/career-advisor-bot/backend
mv routes/chat_v2_routes.py routes/chat_routes.py
```

In `routes/chat_routes.py`, update:
- `router = APIRouter(tags=["chat-v2"])` → `router = APIRouter(tags=["chat"])`
- `@router.post("/api/v2/chat")` → `@router.post("/api/chat")`
- Remove the ROLLBACK comment

- [ ] **Step 10.2: Update main.py imports**

In `backend/main.py`, update:
```python
# REMOVE:
from routes.chat_v2_routes import router as chat_v2_router

# ADD:
from routes.chat_routes import router as chat_router

# REMOVE the v2 registration line:
api_v1_router.include_router(chat_v2_router)

# ADD:
api_v1_router.include_router(chat_router)
```

- [ ] **Step 10.3: Update frontend URL**

In `frontend/hooks/useChat.ts`, change:
```typescript
// BEFORE:
}>('/api/v2/chat', {
// ROLLBACK: change back to '/chat' if v2 has issues

// AFTER:
}>('/chat', {
```

Also revert the request body back to the same keys (if needed — verify what the frontend originally used vs what we changed in Task 7). The v2 endpoint we just renamed now accepts `message` + `thread_id`, and the frontend currently sends those. Keep the frontend as-is since `/chat` now IS the v2 logic.

Wait — actually the existing frontend was sending `content` + `session_id`. In Task 7.3 we changed to `message` + `thread_id`. Since we're now the only endpoint, we just need the URL change from `/api/v2/chat` to `/chat`. The body fields (`message` + `thread_id`) stay.

- [ ] **Step 10.4: Rename test file**

```bash
cd /home/lap-68/Documents/gt-deepanshu/career-advisor-bot/backend
mv tests/chat_v2_scenarios.py tests/chat_scenarios.py
```

In `tests/chat_scenarios.py`, the test already calls `handle_chat_message` directly — no URL to update.

- [ ] **Step 10.5: Check for any remaining "v2" references**

```bash
grep -rn "v2" /home/lap-68/Documents/gt-deepanshu/career-advisor-bot/backend/ \
  --include="*.py" | grep -v __pycache__ | grep -v ".pyc" | grep -i "chat"
```

Expected: zero hits. Fix any that appear.

- [ ] **Step 10.6: Update backend/CLAUDE.md**

Find the "Workflow v3 (LangGraph)" section and the "Architecture" section. Update:

```markdown
## Chat Pipeline (v2 — Gemini tool calling)

- User message → Gemini tool calling → search/clarify/respond
- Tools: search_companies, get_company_details, clarify
- Search uses shared pipeline: L1 normalize → L2 retrieve → L3 rank
- State: 10 fields in ChatState (LangGraph checkpointed via SQLite)
- Files:
  - services/chat/chat_agent.py — handle_chat_message(), tool dispatch
  - services/chat/tools.py — Gemini tool schemas (CHAT_TOOLS)
  - services/chat/response_builder.py — panel_data formatting
  - routes/chat_routes.py — POST /api/chat endpoint
  - graph/workflow/graph.py — 1-node LangGraph (state persistence)
  - graph/state.py — ChatState TypedDict (10 fields)
```

Remove references to the 7-node pipeline (`ingest_and_prepare`, `extract_and_normalize`, `decide_route`, etc.) from the Architecture and Workflow sections.

- [ ] **Step 10.7: Run final verification**

```bash
cd /home/lap-68/Documents/gt-deepanshu/career-advisor-bot/backend
source ../venv/bin/activate
timeout 8 python main.py 2>&1 | head -20
```

```bash
cd /home/lap-68/Documents/gt-deepanshu/career-advisor-bot/backend
source ../venv/bin/activate
python tests/pipeline_audit.py 2>&1 | tail -5
python tests/chat_scenarios.py 2>&1 | tail -10
```

Expected: Backend starts, pipeline_audit 30/30, chat_scenarios ≥80%.

```bash
# Final line count
wc -l \
  /home/lap-68/Documents/gt-deepanshu/career-advisor-bot/backend/services/chat/chat_agent.py \
  /home/lap-68/Documents/gt-deepanshu/career-advisor-bot/backend/services/chat/tools.py \
  /home/lap-68/Documents/gt-deepanshu/career-advisor-bot/backend/services/chat/response_builder.py \
  /home/lap-68/Documents/gt-deepanshu/career-advisor-bot/backend/routes/chat_routes.py \
  /home/lap-68/Documents/gt-deepanshu/career-advisor-bot/backend/graph/state.py \
  /home/lap-68/Documents/gt-deepanshu/career-advisor-bot/backend/graph/workflow/graph.py
```

Expected total: ~600-800 lines.

- [ ] **Step 10.8: Final commit**

```bash
cd /home/lap-68/Documents/gt-deepanshu/career-advisor-bot
git add -A
git commit -m "feat: rename v2 to v1 — chat migration complete

/api/v2/chat → /api/chat. Frontend updated. All v2 references removed.
CLAUDE.md updated with new architecture. Final state:
- Chat-specific code: ~700 lines (was 32,400 — 97% reduction)
- Shared search pipeline: ~2,300 lines (unchanged)
- Browse: unchanged, pipeline_audit 30/30

Co-Authored-By: Claude Sonnet 4.6 (1M context) <noreply@anthropic.com>"
```

---

## Acceptance Criteria (Full Migration)

- [ ] `/api/chat` works end-to-end
- [ ] `/api/v2/chat` returns 404
- [ ] Frontend chat works in browser (company cards, topic switching, show more)
- [ ] `python tests/chat_scenarios.py` → ≥80% pass
- [ ] `python tests/pipeline_audit.py` → 30/30
- [ ] `grep -rn "v2" backend/ --include="*.py" | grep chat` → 0 hits
- [ ] `wc -l services/chat/*.py routes/chat_routes.py graph/state.py graph/workflow/graph.py` → ~700 lines
- [ ] CLAUDE.md updated
