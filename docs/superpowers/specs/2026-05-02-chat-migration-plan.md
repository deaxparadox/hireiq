# Chat Pipeline Migration Plan
**Date:** 2026-05-02  
**Source:** client PDF "Chat Pipeline Migration — 7 Claude Code Prompts"  
**Goal:** Replace the 7-node LangGraph chat pipeline with a lean Gemini tool-calling agent. Total reduction: ~29,000 lines (~32,400 → ~700 chat-specific lines).

---

## Current State (as of 2026-05-02)

| Step | Action | Status |
|------|--------|--------|
| 1 | Delete dead code (~7,900 lines) | ✅ DONE — commit `6c6a5a1` |
| 2 | Create v2 chat endpoint | ⏳ TODO |
| 3 | Verify v2 matches v1 quality | ⏳ TODO |
| 4 | Migrate frontend to v2 | ⏳ TODO |
| 5 | Delete old chat pipeline (~20,000 lines) | ⏳ TODO |
| 6 | Simplify LangGraph graph | ⏳ TODO |
| 7 | Rename v2→v1, final cleanup | ⏳ TODO |

---

## Step 1 — Delete Confirmed Dead Code ✅ COMPLETE

**Commit:** `6c6a5a1` — "refactor: delete 30 legacy chat pipeline files (8,277 lines)"

30 files deleted including: search orchestrator/config/scoring/filters/fallback/metrics/processing/ranking, enrichment, session_summarizer, turn_classification_service, profession_suggestions, labor_market_research, resume_refresh, saved_companies_refresh, company_validation, state_validation, schema_management_cli, diagnostics (4 files).

---

## Step 2 — Create v2 Chat Endpoint (New Files Only)

**Constraint:** DO NOT modify any existing files except `main.py`. Both `/api/chat` (v1) and `/api/v2/chat` (v2) run simultaneously.

### Files to Create

**`backend/services/chat/__init__.py`** (~5 lines)
- Empty or minimal exports

**`backend/services/chat/tools.py`** (~120 lines)
- Gemini function-calling tool schemas:
  - `search_companies(target_role, target_industry, location, skills, exclude_ids)` — all params optional
  - `get_company_details(company_name)` — query Supabase companies table by name
  - `clarify(question)` — only when no role, no industry AND no location

**`backend/services/chat/chat_agent.py`** (~250 lines)
- `async def handle_chat_message(message, history, profile, thread_id, shown_company_ids=None)`
- System prompt (~30 lines): Akira persona, Netherlands job market, tool rules (job titles → target_role, business sectors → target_industry, NEVER put job title in target_industry)
- Formats last 10 messages of history
- Calls Gemini with tools from tools.py
- Tool dispatch:
  - `search_companies` → calls `execute_core_search()` from `services.search.core_search_service` with `CoreSearchInput` (raw_fields path; `explicit_fields` = non-None tool args; DO NOT inject profile target_role/industry into raw_fields; profile passed as user_profile for scoring fallback only)
  - `get_company_details` → Supabase query on companies table by name
  - `clarify` → returns question as response text
- No tool call → returns Gemini text directly (greetings, info)
- Returns `{"response": str, "panel_data": dict, "companies": list}`

**`backend/services/chat/response_builder.py`** (~150 lines)
- `async def build_chat_response(companies, message, profile, search_context)`
- Uses company data from search results
- Calls Gemini to generate conversational response text
- Builds panel_data using `transform_company_for_frontend()` from `services/search/company_fields.py`
- Returns formatted response with panel_data

**`backend/routes/chat_v2_routes.py`** (~100 lines)
- Router tag: `"chat-v2"`, POST `/api/v2/chat`
- Accepts: `{"message": str, "thread_id": str}`
- Auth: `require_auth` / `get_current_user()` from `middleware/auth.py`
- Loads profile via `get_user_profile(user_id)` from `utils/db_auth.py`
- Loads conversation history from LangGraph checkpointer (`graph/store.py`)
- Tracks `shown_company_ids` across turns (stored in checkpointer state)
- Calls `handle_chat_message()`
- MVP: returns JSON response (SSE streaming added later)

**`backend/main.py`** — ADD ONLY:
```python
from routes.chat_v2_routes import router as chat_v2_router
api_v1_router.include_router(chat_v2_router)
```

### Acceptance Criteria
- Backend starts with both `/api/chat` and `/api/v2/chat` registered
- `curl -X POST http://localhost:8024/apiv1/api/v2/chat -H "Authorization: Bearer <token>" -d '{"message": "fintech companies in Amsterdam", "thread_id": "test-1"}'` → returns companies
- "staffing in NL" → staffing companies (NOT manufacturing from profile)
- "hi" → greeting (no search)
- "find me companies" → clarification question
- Existing `/api/chat` still works unchanged

---

## Step 3 — Verify v2 Matches v1 Quality

**Constraint:** Create test file only. DO NOT modify any existing files.

### File to Create

**`backend/tests/chat_v2_scenarios.py`** (~300 lines)
- Uses same SCENARIOS list as `tests/chat_scenarios.py`
- For each scenario: run against both v1 (LangGraph invoke) and v2 (`handle_chat_message` directly)
- Compare: `has_companies` match, count within ±3, top 3 company name overlap (≥2/3), industry extracted correctly, role extracted correctly, profile contamination check
- Multi-turn: send turn 1 to both, send turn 2 with same thread_id, verify both switch industry/role correctly
- Output format: scenario-by-scenario comparison table, OVERALL pass rate, GAPS list with root cause

### Scenarios (minimum)
- "fintech companies in Amsterdam" → both return fintech companies
- "staffing in NL" → both return staffing, NOT manufacturing
- "software engineer in Netherlands" → both return software companies
- "Quality Engineer in Medical Device in Netherlands" → both return QE companies
- "hi" → both do NOT search
- "find me companies" → both clarify or return broad results
- "show me more" → both return NEW companies
- "staffing in NL" → "what about healthcare?" → both switch to healthcare
- "mechanical engineer in NL" → "what about data scientist?" → both switch role
- Long profile message (Quality Engineer paragraph) → both search, not clarify
- "fintech jobs matching my skills" → v2 uses profile skills but NOT profile industry

### Acceptance Criteria
- ≥80% scenarios produce matching results
- Any gaps documented with root cause
- v1 `chat_scenarios.py` still passes (no regressions)

---

## Step 4 — Migrate Frontend to v2

**Constraint:** Minimal change — URL and response parsing only. Keep rollback comment.

### Files to Modify

**`frontend/hooks/useChat.ts`**
- Change API URL from `'/apiv1/api/chat'` → `'/apiv1/api/v2/chat'`
- If v2 returns JSON (not SSE): update response parsing to parse JSON
- Add rollback comment: `// ROLLBACK: change back to '/apiv1/api/chat' if v2 has issues`

**`frontend/components/chat/ChatInterface.tsx`** (if panel_data structure differs)
- Update panel_data mapping if v2 shape differs from v1
- Update OpportunityCard props mapping if company fields differ
- Likely NO changes needed if v2 returns the same panel_data shape

**`frontend/lib/apiClient.ts`** (if needed)
- Ensure v2 endpoint accessible at same base URL

### Acceptance Criteria
- Frontend loads, chat works
- "fintech companies in Amsterdam" → company cards shown
- "staffing in NL" → staffing companies (no profile contamination)
- "show me more" → new companies returned
- "what about healthcare?" → switches to healthcare
- Company cards show: name, industry, location, tier badge, WHY YOU MATCH, description
- No console errors in browser dev tools

---

## Step 5 — Delete Old Chat Pipeline (~20,000 lines)

**Prerequisite:** Step 4 complete (frontend using v2). Step 3 verified quality.  
**Constraint:** Verify each file has zero PRODUCTION imports before deleting (grep check). DO NOT modify `services/search/*, core/ontology_cache.py`, or browse-related files.

### Files to Delete

**Graph component directories (entire):**
1. `graph/components/action_inference/` (938 lines)
2. `graph/components/semantic_parser/` (1,215 lines)
3. `graph/components/hybrid_routing/` (1,464 lines)
4. `graph/components/feedback/` (495 lines)
5. `graph/components/state_lifecycle/` (218 lines)
6. `graph/components/user_check/` (248 lines)
7. `graph/components/turn_utils/` (1,924 lines)
8. `graph/components/clarification/` (500 lines)
9. `graph/components/context_filter/` (540 lines)
10. `graph/components/reference_resolver/` (738 lines)
11. `graph/components/context_memory/` (1,607 lines)

**Graph workflow files:**
12. `graph/workflow/nodes/decide_route.py` (233 lines)
13. `graph/workflow/nodes/ingest_and_prepare.py` (175 lines)
14. `graph/workflow/nodes/extract_and_normalize.py` (282 lines)
15. `graph/workflow/nodes/filter_context.py` (115 lines)
16. `graph/workflow/nodes/clarify_user.py` (104 lines)
17. `graph/workflow/nodes/generate_response.py` (230 lines)
18. `graph/workflow/nodes/execute_search.py` (287 lines)
19. `graph/workflow/nodes/__init__.py` (39 lines)

**Graph infrastructure:**
20. `graph/memory.py` (192 lines)
21. `graph/state_validator.py` (268 lines)

**Service files:**
22. `services/conversation/action_inference_service.py` (799 lines)
23. `services/conversation/semantic_analysis_service.py` (650 lines)
24. `services/conversation/routing_service.py` (985 lines)
25. `services/conversation/context_memory_service.py` (250 lines) — WAIT: check if v2 imports this
26. `services/conversation/reference_resolution_service.py` (469 lines)
27. `services/conversation/preference_extractor.py` (121 lines)
28. `services/conversation/preference_store.py` (98 lines)
29. `services/extraction/normalization_service.py` (225 lines)
30. `services/extraction/extraction_service.py` (191 lines) — WAIT: check if v2 imports this
31. `services/search/filter_service.py` (346 lines)

**Utility files:**
32. `core/routing_config.py` (108 lines)
33. `utils/workflow_monitor.py` (271 lines)
34. `utils/profile_sanitizer.py` (104 lines)

**Route files:**
35. `routes/chat_routes.py` (1,005 lines) — the old v1 endpoint

### Files to KEEP
- `graph/workflow/graph.py` — simplified in Step 6
- `graph/state.py` — simplified in Step 6
- `graph/store.py` — LangGraph checkpointing, used by v2
- `graph/components/extraction/*` — check if v2 uses any extraction utilities
- `graph/components/normalization/*` — shared with browse
- `graph/components/response/response.py` — check if v2's response_builder uses this
- `graph/components/search/post_context.py` — check if v2 uses this
- `graph/components/search/utils.py` — shared Supabase client helper
- `graph/components/search/strategies/*` — shared with browse
- `services/conversation/response_service.py` — check if v2 uses response formatting utilities
- `services/extraction/query_rewrite_service.py` — check if v2 uses this for multi-turn
- `services/filtering/*` — check if v2 uses fact filtering

### After Deletion
- Clean up `__init__.py` files: `graph/components/__init__.py`, `graph/workflow/__init__.py`, `services/conversation/__init__.py`, `services/extraction/__init__.py`
- Remove from main.py: old v1 chat router import + `api_v1_router.include_router(chat_router)`

### Acceptance Criteria
- Backend starts cleanly
- `/api/v2/chat` still works
- `/api/chat` returns 404 (removed)
- Browse still works: `python tests/pipeline_audit.py` (30/30)
- v2 chat scenarios pass

---

## Step 6 — Simplify LangGraph Graph

**Prerequisite:** Step 5 complete. v2 is the only chat endpoint.  
**LangGraph role after migration:** State persistence + thread management only (not logic).

### Files to Rewrite

**`graph/state.py`** (550 lines → ~50 lines)
```python
from typing import TypedDict, Optional

class ChatState(TypedDict):
    # Identity
    thread_id: str
    user_id: str
    # Input
    current_message: str
    messages: list  # [{role, content}]
    # Profile (loaded once per session)
    profile: dict
    # Output
    response: str
    panel_data: dict
    # Multi-turn tracking
    shown_company_ids: list  # for "show me more" exclusion
    search_context: dict     # last search criteria for context
```
Delete all other field definitions (that's 10 fields total).

**`graph/workflow/graph.py`** (480 lines → ~40 lines)
```python
from langgraph.graph import StateGraph, END
from graph.state import ChatState
from services.chat.chat_agent import handle_chat_message

async def chat_node(state: ChatState) -> dict:
    result = await handle_chat_message(
        message=state["current_message"],
        history=state.get("messages", []),
        profile=state.get("profile", {}),
        thread_id=state["thread_id"],
        shown_company_ids=state.get("shown_company_ids", []),
    )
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

def build_graph():
    graph = StateGraph(ChatState)
    graph.add_node("chat", chat_node)
    graph.set_entry_point("chat")
    graph.add_edge("chat", END)
    return graph.compile(checkpointer=...)  # use existing store.py checkpointer
```

**`routes/chat_v2_routes.py`** — Update to invoke the graph instead of calling `handle_chat_message` directly (ensures LangGraph checkpointing persists state across turns).

### Acceptance Criteria
- `graph/state.py` is ~50 lines with 10 fields
- `graph/workflow/graph.py` is ~40 lines with 1 node
- Backend starts cleanly
- Multi-turn chat works: turn 1 → staffing companies, turn 2 ("show me more") → NEW companies, turn 3 ("what about healthcare?") → healthcare companies
- LangGraph checkpointer persists state between requests (same thread_id)
- `python tests/chat_v2_scenarios.py` all pass
- `python tests/pipeline_audit.py` 30/30

---

## Step 7 — Rename v2 to v1, Final Cleanup

**Prerequisite:** Step 6 complete.

### Files to Modify

1. **`routes/chat_v2_routes.py`** → rename to `routes/chat_routes.py`
   - Change router tag: `"chat-v2"` → `"chat"`
   - Change endpoint: `/api/v2/chat` → `/api/chat`

2. **`main.py`**
   - Update import: `from routes.chat_routes import router as chat_router`
   - Ensure registered without v2 prefix

3. **`frontend/hooks/useChat.ts`**
   - Change: `'/apiv1/api/v2/chat'` → `'/apiv1/api/chat'`
   - Remove the ROLLBACK comment

4. **`tests/chat_v2_scenarios.py`** → rename to `tests/chat_scenarios.py`
   - Update endpoint URL to `/api/chat`

5. **Clean up "v2" references:**
   ```bash
   grep -rn "v2" backend/ --include="*.py" | grep -v __pycache__ | grep -v ".pyc" | grep chat
   ```

6. **Update `backend/CLAUDE.md`:**
   - Remove old pipeline architecture section
   - Replace "Chat Pipeline" section with:
     ```
     Chat Pipeline:
     - User message → Gemini tool calling → search/clarify/respond
     - Tools: search_companies, get_company_details, clarify
     - Search uses shared pipeline: L1 normalize → L2 retrieve → L3 rank
     - State: 10 fields in ChatState (LangGraph checkpointed)
     - Files: services/chat/chat_agent.py, services/chat/tools.py, services/chat/response_builder.py
     ```

7. **Update `docs/CHAT_SIMPLIFICATION_PLAN.md`** (if exists):
   - Add COMPLETED section at top with all 7 steps and dates

### Final Line Count Target
```bash
wc -l services/chat/*.py routes/chat_routes.py graph/state.py graph/workflow/graph.py
# Should be ~600-800 lines total

wc -l services/search/normalizer.py services/search/retriever.py services/search/ranker.py services/search/core_search_service.py
# Should be ~2,300 lines (unchanged)
```

### Acceptance Criteria
- `/api/chat` works (v2 logic under v1 URL)
- `/api/v2/chat` returns 404
- Frontend works without changes (URL is back to `/api/chat`)
- All tests pass: `chat_scenarios.py`, `pipeline_audit.py`
- No "v2" references in production code
- CLAUDE.md updated
- Total chat-specific code: <1,000 lines (down from 32,400)

---

## Summary

| Step | Action | Lines Removed | Risk | Est. Time |
|------|--------|--------------|------|-----------|
| 1 | Delete dead code | ~8,277 ✅ done | Low | — |
| 2 | Create v2 alongside v1 | +~620 | Zero | 3h |
| 3 | Verify v2 quality | +~300 | Low | 2h |
| 4 | Switch frontend to v2 | ~5 modified | Medium | 1h |
| 5 | Delete old pipeline | ~20,000 | Medium | 2h |
| 6 | Simplify LangGraph | ~1,000 | Low | 1h |
| 7 | Rename + cleanup | ~100 | Low | 1h |
| **Total** | | **~29,000** | | **~12h** |

**End state:**
- Chat-specific code: ~700 lines (was 32,400)
- Shared pipeline: ~2,300 lines (unchanged)
- Browse: unchanged
- All tests passing

---

## Key Constraints (Do Not Violate)

1. **Never call `genai.configure()`** — always use `from core.llm import llm`
2. **Never touch `services/search/*`** (shared with browse pipeline)
3. **search_companies tool**: use raw_fields path, explicit_fields = set of non-None tool args, DO NOT inject profile target_role/industry into raw_fields
4. **Profile is background only** — only inject when user says "for me", "my skills", "my background"
5. Each step has its own commit before moving to the next
