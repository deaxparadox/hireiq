# Multi-Turn Context Fix Plan

## Problem Summary

User reported 3 bugs that indicate **multi-turn context is not being preserved**:

1. **Frontend caching bug**: "travel sector in netherlands" → "startup only please" showed fintech companies (Adyen, Mollie) instead of travel startups
2. **"Show me more" response text**: Response text not mentioning continuation
3. **Location context lost**: "utrecht" → "computer science" showed US companies instead of Utrecht companies

## Root Cause Analysis

After auditing the codebase, I've identified **WHY the recent fixes didn't work**:

### The Data Flow Problem

```
extraction → normalization → context_memory → search
     ↓              ↓              ↓           ↓
  raw fields   sticky_context   current_search  builds filters
```

**The issue**: Search node uses `current_search` from `conversation_context` as primary source (lines 2089-2105, 2138-2154 in search.py), but:

1. **`sticky_context` is updated in normalization** (normalization.py:525-564) but...
2. **Search never reads `sticky_context`** - it only reads `current_search` and `normalized_fields`
3. **`current_search` is updated in `context_memory`** but the update logic has gaps

### Specific Gaps Found

1. **normalization.py Phase 3** correctly sets `sticky_context.location` and `sticky_context.industry`
2. **But `_build_search_context()` in search.py** (line 2063-2231) doesn't read from `sticky_context`
3. **When "startup only please" is sent**:
   - Extraction extracts: `{company_type: "startup"}` (no industry/location)
   - Normalization Phase 3: Has `sticky_context.industry="travel"`, `sticky_context.location="netherlands"` but **only inherits if normalized_fields is empty**
   - Search: `current_search` may have stale data or be empty, `normalized_fields` has only `company_type`
   - Result: Search runs with only `company_type=startup`, no industry/location filter → returns random startups

### The Missing Link

**`sticky_context` → `search filters` connection is broken**

The fix in normalization.py Phase 3 (lines 549-560) only inherits sticky context into `normalization_results` if:
```python
if not normalization_results.get("location") and sticky_context.get("location"):
    normalization_results["location"] = sticky_context["location"]
```

But this happens **after** normalization, and search.py's `_build_search_filters()` (line 2251+) prioritizes `current_search` over `normalized_fields`.

---

## Fix Plan (Step-by-Step)

### Phase 1: Fix Immediate Multi-Turn Bugs (Critical)

#### Step 1.1: Make search.py read sticky_context directly

**File**: `backend/graph/nodes/search.py`
**Function**: `_build_search_filters()` (around line 2251)

**Change**: Add sticky_context as highest priority fallback for location/industry

```python
# Current (broken):
filters["location"] = current_search.get("location") or context["location"]

# Fixed:
active_context = state.get("active_context", {})
sticky = active_context.get("sticky_context", {})
filters["location"] = (
    current_search.get("location") or
    context.get("location") or
    sticky.get("location")  # NEW: Fallback to sticky
)
```

#### Step 1.2: Ensure current_search gets updated with sticky context

**File**: `backend/graph/nodes/context_memory.py`
**Function**: `_update_current_search()` or similar

**Change**: When updating `current_search`, merge sticky_context values for missing fields

#### Step 1.3: Fix normalization Phase 3 to always output inherited values

**File**: `backend/graph/nodes/normalization.py`
**Function**: Phase 3 block (lines 515-568)

**Change**: Ensure `normalized_fields` dict returned to state **always** includes inherited values, not just when normalization_results is empty

---

### Phase 2: Add Explicit Turn Classification (From Audit)

#### Step 2.1: Add turn_classification to extraction_metadata

**File**: `backend/graph/nodes/extraction.py`

**Add to extraction output**:
```python
extraction_metadata["turn_classification"] = classify_turn(
    message,
    pending_clarifications,
    current_search,
    extracted_fields
)
# Returns: "new_search" | "refinement" | "clarification_answer" | "profile_share" | "other"
```

#### Step 2.2: Use turn_classification in routing/search

**File**: `backend/graph/nodes/search.py`

**Change**: Read `turn_classification` to decide whether to preserve context:
```python
turn_type = state.get("extraction_metadata", {}).get("turn_classification", "other")
preserve_context = turn_type in ["refinement", "clarification_answer", "continuation"]
```

---

### Phase 3: Improve Clarification Answer Binding (From Audit)

#### Step 3.1: Enhance short-answer detection for pending clarifications

**File**: `backend/graph/nodes/extraction.py`
**Function**: `_check_pending_clarifications()` (line 3912)

**Change**: When message is short (<10 words) and there's an open clarification, bind the entire message to `asked_field`:
```python
if len(message.split()) < 10 and pending_clarifications:
    latest = [c for c in pending_clarifications if c.get("status") == "open"]
    if latest:
        asked_field = latest[-1]["asked_field"]
        extracted_fields[asked_field] = message.strip()
        latest[-1]["status"] = "answered"
```

---

### Phase 4: Add Debug Logging for Context Flow

#### Step 4.1: Add context tracing logs

**Files**: All graph nodes

**Add**: At entry/exit of each node, log the key context values:
```python
logger.info(f"[{thread_id}] NODE_ENTRY sticky_context={state.get('active_context',{}).get('sticky_context',{})}")
logger.info(f"[{thread_id}] NODE_ENTRY current_search={state.get('conversation_context',{}).get('current_search',{})}")
```

---

## Implementation Order

| Step | Priority | Effort | Impact |
|------|----------|--------|--------|
| 1.1 | CRITICAL | Low | Fixes bug 1 & 3 immediately |
| 1.2 | CRITICAL | Medium | Ensures context persists across turns |
| 1.3 | CRITICAL | Low | Ensures normalized output is complete |
| 2.1 | HIGH | Medium | Enables explicit turn handling |
| 2.2 | HIGH | Low | Search respects turn classification |
| 3.1 | MEDIUM | Low | Fixes short clarification answers |
| 4.1 | LOW | Low | Debug visibility |

---

## Test Scenarios

After each step, test these scenarios:

### Scenario 1: Industry + Company Type Refinement
```
User: "travel sector in netherlands"
Bot: [shows travel companies in NL]
User: "startup only please"
Expected: Travel startups in Netherlands
Actual before fix: Random startups (fintech)
```

### Scenario 2: Location Persistence
```
User: "utrecht"
Bot: [shows companies in Utrecht]
User: "computer science"
Expected: CS companies in Utrecht
Actual before fix: US companies
```

### Scenario 3: Show More Continuation
```
User: "semiconductor companies"
Bot: [shows 8 semiconductor companies]
User: "show me more"
Expected: More semiconductor companies + continuation message
Actual before fix: Unrelated companies
```

---

## Files to Modify

1. `backend/graph/nodes/search.py` - Steps 1.1, 2.2
2. `backend/graph/nodes/context_memory.py` - Step 1.2
3. `backend/graph/nodes/normalization.py` - Step 1.3
4. `backend/graph/nodes/extraction.py` - Steps 2.1, 3.1

---

## Current Status

### ✅ Step 1.1 COMPLETED (search.py reads sticky_context)

**Changes made to `backend/graph/nodes/search.py`:**

1. Added `sticky_context` extraction at top of `_build_search_parameters()`:
   ```python
   active_context = state.get("active_context", {})
   sticky_context = active_context.get("sticky_context", {})
   ```

2. Added sticky_context fallback for **industry** in 3 code paths:
   - `current_search and not force_fresh_search` block
   - `force_fresh_search` block
   - `else` block (no current_search)

3. Added sticky_context fallback for **location** in same 3 code paths

4. Added sticky_context fallback for `get_more_results` intent

**Key log messages added:**
```
🔄 STICKY_CONTEXT [{thread_id}]: Using sticky industry: '{value}' (preserved from previous search)
🔄 STICKY_CONTEXT [{thread_id}]: Using sticky location: '{value}' (preserved from previous search)
```

### ✅ Step 1.2 COMPLETED (current_search merges sticky context)

**Changes made to `backend/graph/nodes/context_memory.py`:**

1. Updated `_manage_search_context()` signature to accept `state` parameter
2. Added sticky_context extraction at start of function:
   ```python
   sticky_context = {}
   if state:
       active_context = state.get("active_context", {})
       sticky_context = active_context.get("sticky_context", {})
   ```
3. Updated `_create_search_context()` to accept `sticky_context` parameter
4. Added sticky fallback in `_create_search_context()`:
   - If no industry in normalized/extracted → use `sticky.get("industry")`
   - If no location in normalized/extracted → use `sticky.get("location")`
5. Updated all 3 calls to `_create_search_context()` to pass `sticky_context`

**Result**: `current_search` now automatically includes sticky values when extraction is sparse.

### ✅ Step 1.3 COMPLETED (normalization Phase 3 broadened)

**Changes made to `backend/graph/nodes/normalization.py`:**

1. Broadened intent check from just `"search_companies"` to include:
   - `search_companies`, `get_more_results`, `refine_search`, `share_info`, `new_search`

2. Added refinement pattern detection:
   ```python
   has_refinement_without_industry = (
       normalization_results.get("target_company_type") and
       not normalization_results.get("target_industry")
   )
   ```
   This catches "startup only please" scenarios where company_type is extracted but industry isn't.

3. Added logging for inheritance decisions

**Result**: Normalization now inherits sticky context for ALL search-related scenarios.

---

## 🎉 PHASE 1 COMPLETE

All three critical fixes for multi-turn context are now in place:

| Step | File | Change |
|------|------|--------|
| 1.1 | search.py | Reads `sticky_context` as fallback for industry/location filters |
| 1.2 | context_memory.py | `current_search` merges sticky values when extraction is sparse |
| 1.3 | normalization.py | Phase 3 inherits sticky for all search intents + refinement patterns |

**Data flow now:**
```
Turn 1: "travel in netherlands"
  → extraction: {industry: "travel", location: "netherlands"}
  → normalization: sets sticky_context = {industry: "travel", location: "netherlands"}
  → search: filters = {industry: "travel", location: "netherlands"}

Turn 2: "startup only please"
  → extraction: {company_type: "startup"} (no industry/location)
  → normalization: inherits sticky → {company_type: "startup", industry: "travel", location: "netherlands"}
  → context_memory: current_search gets sticky values
  → search: filters = {company_type: "startup", industry: "travel", location: "netherlands"} ✅
```

### 🔄 Next: Test Phase 1 or continue to Phase 2
