# State Consolidation Plan
## Date: 2025-12-14
## Status: COMPLETE

---

## Executive Summary

This refactoring eliminates state fragmentation by establishing clear single sources of truth, following [LangGraph 2025 best practices](https://sparkco.ai/blog/mastering-langgraph-state-management-in-2025).

### Current Problems

1. **shown_companies fragmentation**: Declared at `state["shown_companies"]` but used at `conversation_context["shown_companies"]`
2. **Dual turn classification**: Both `SearchContext.source` and `extraction_metadata["turn_classification"]` track turn type
3. **Routing workarounds**: Band-aid code added to compensate for missing context_filter

---

## Phase 1: shown_companies Consolidation

### Current State (FRAGMENTED)
```
state["shown_companies"]                    # DECLARED but UNUSED
state["conversation_context"]["shown_companies"]  # ACTUALLY USED
state["active_context"]["shown_companies"]        # FALLBACK (sometimes used)
```

### Target State (SINGLE SOURCE OF TRUTH)
```
state["conversation_context"]["shown_companies"]  # CANONICAL LOCATION
```

### Decision: Keep in conversation_context

**Rationale:**
- `conversation_context` accumulates across turns (correct behavior)
- Moving to state root would require adding a reducer for accumulation
- All existing code already uses conversation_context
- The state root declaration is dead code

### Changes Required

| File | Action |
|------|--------|
| `state.py:220` | REMOVE unused `shown_companies` declaration |
| `response.py:424-427` | REMOVE fallback, use direct read |
| `context_filter.py:56-58` | REMOVE active_context fallback |
| `reference_resolver.py:98-100` | REMOVE active_context fallback |
| `hybrid_routing.py:253` | VERIFY reading from correct location |

---

## Phase 2: Turn Classification Consolidation

### Current State (DUAL SOURCES)
```
SearchContext.source = "search_companies" | "refine_search" | etc (INTENT)
extraction_metadata["turn_classification"]["turn_type"] = "new_search" | "refinement" | "continuation"
```

### Problem
- `SearchContext.source` stores the INTENT, not the turn type
- My routing fix checks `SearchContext.source == "refinement"` which NEVER matches
- It only works because of fallback to `extraction_metadata`

### Target State (SINGLE SOURCE OF TRUTH)
```
extraction_metadata["turn_classification"]["turn_type"]  # CANONICAL
SearchContext.source  # Keep as intent identifier (different purpose)
```

### Changes Required

| File | Action |
|------|--------|
| `hybrid_routing.py:646-665` | Use ONLY extraction_metadata, remove SearchContext.source check |
| `search_context.py` | UPDATE docstring to clarify source = intent, not turn_type |

---

## Phase 3: Remove Routing Workarounds

### Current Workarounds

1. **hybrid_routing.py:646-665**: 20-line override block checking for refinements
2. **response.py:424-427**: Fallback for shown_companies location

### Root Cause Analysis

These workarounds exist because:
1. `context_filter` was incorrectly removed in August 2025
2. `ACTION_ROUTE_MAP` didn't route FILTER/REFINE to context_filter

### Already Fixed
- context_filter re-enabled in workflow
- ACTION_ROUTE_MAP updated to route FILTER/REFINE to context_filter

### Can Now Remove
- The refinement override block in hybrid_routing (context_filter handles this)
- The shown_companies fallback in response.py (direct read works)

---

## Implementation Order

1. **Phase 1a**: Remove state root shown_companies declaration
2. **Phase 1b**: Remove fallbacks in response.py, context_filter.py, reference_resolver.py
3. **Phase 2**: Fix turn classification check in hybrid_routing.py
4. **Phase 3**: Remove the refinement override block (test if routing works without it first)
5. **Phase 4**: Comprehensive test

---

## Test Plan

After each phase, run:
```bash
cd backend && source venv/bin/activate
python -c "
import requests
BASE = 'http://localhost:8000'

# Initialize
r = requests.post(f'{BASE}/chat/initialize', json={})
sid = r.json()['session_id']

# Turn 1: Search
r = requests.post(f'{BASE}/chat', json={'content': 'fintech in Europe', 'session_id': sid})
assert r.status_code == 200
assert len(r.json().get('panel_data', {}).get('companies', [])) > 0

# Turn 2: Refinement (should route to context_filter)
r = requests.post(f'{BASE}/chat', json={'content': 'which ones in London?', 'session_id': sid})
assert r.status_code == 200

# Turn 3: Tell me more
r = requests.post(f'{BASE}/chat', json={'content': 'tell me more about the first one', 'session_id': sid})
assert r.status_code == 200
assert len(r.json().get('message', '')) > 100

print('ALL TESTS PASSED')
"
```

---

## Rollback Plan

If issues occur:
1. `git stash` all changes
2. `git checkout HEAD -- backend/`
3. Re-run tests to confirm rollback

---

## Appendix: Files to Modify

### Phase 1
- `backend/graph/state.py`
- `backend/graph/nodes/response/response.py`
- `backend/graph/nodes/context_filter/context_filter.py`
- `backend/graph/nodes/reference_resolver/reference_resolver.py`

### Phase 2
- `backend/graph/nodes/hybrid_routing/hybrid_routing.py`
- `backend/core/search_context.py` (docstring only)

### Phase 3
- `backend/graph/nodes/hybrid_routing/hybrid_routing.py`
