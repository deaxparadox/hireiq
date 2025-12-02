# Architecture Audit Report
## Career Advisor Bot Backend - Full Codebase Analysis
**Date:** 2024-12-02
**Auditor:** Claude (Senior Software Engineer Review)

---

## Executive Summary

The codebase has **significant architectural debt** that causes intermittent context loss bugs. The root issues are:

1. **No single source of truth** for search context
2. **Inconsistent key naming** across modules (`industry` vs `target_industry`)
3. **67 places** checking continuation/refinement logic (duplicated decision-making)
4. **3,579-line legacy.py** file doing too many things
5. **Defensive fallback chains** that mask bugs instead of fixing root causes

---

## CRITICAL FINDINGS (Cause Bugs)

### C1. Key Naming Chaos
**Impact:** Context loss on "show me more" queries

| Storage Location | Industry Key | Company Key | Location Key |
|-----------------|--------------|-------------|--------------|
| `extracted_fields` | `target_industry` | `company` | `location` |
| `normalized_fields` | `target_industry` | `company` | `location` |
| `current_search` (context_memory) | `industry` | `company_name` | `location` |
| `sticky_context` | `industry` | - | `location` |
| `search_context` (legacy.py) | `target_industry` | `company` | `location` |
| Company database | `industry` | `name` | `location` |

**Evidence:**
- `context_memory.py:824-829` - Converts `target_industry` → `industry` when storing
- `legacy.py:2311` - Must use `.get("industry") or .get("target_industry")` to read

**Root Cause:** No canonical field schema. Each module invented its own naming.

---

### C2. Context Stored in 6+ Different Places
**Impact:** Race conditions, stale data, inconsistent state

```
State Field                  Written By           Read By
─────────────────────────────────────────────────────────────────
state["extracted_fields"]    extraction           normalization, search, response
state["normalized_fields"]   normalization        context_memory, search, response
state["conversation_context"]["current_search"]  context_memory    search, response
state["active_context"]["sticky_context"]        normalization     search
state["active_context"]["shown_companies"]       search, reference_resolver
state["profile"]             manual/profile endpoint  everywhere
```

**Evidence:**
- `context_memory.py:512` - Writes to `context["current_search"]`
- `normalization.py:396` - Writes to `state["active_context"]["sticky_context"]`
- `legacy.py:2274` - Reads from `conversation_context.get("current_search")`
- `legacy.py:2495` - Also reads from `active_context.get("sticky_context")`

**Root Cause:** No clear ownership of context. Multiple nodes can write, leading to data conflicts.

---

### C3. 67 Places Checking Continuation/Refinement
**Impact:** Inconsistent behavior, unmaintainable code

```bash
grep -rn "is_continuation\|is_refinement" graph/nodes --include="*.py" | wc -l
# Output: 67
```

**Evidence locations:**
- `context_memory.py:488-489` - `is_search_refinement = is_refinement_turn(turn_classification)`
- `legacy.py:2287` - `is_continuation = intent == "get_more_results"`
- `legacy.py:2296-2299` - Overrides based on `turn_type`
- `turn_utils.py:834` - Another continuation check

**Root Cause:** No centralized "turn type" service. Every module implements its own logic.

---

### C4. `_create_search_context()` Key Transformation Hidden
**Impact:** Silent context loss

```python
# context_memory.py:824-829
if field == "target_industry":
    search_context["industry"] = value   # <-- TRANSFORMS KEY!
elif field == "target_company_type":
    search_context["company_type"] = value  # <-- TRANSFORMS KEY!
elif field == "company":
    search_context["company_name"] = value  # <-- TRANSFORMS KEY!
```

**Root Cause:** Ad-hoc key transformation without explicit mapping table.

---

## MAJOR FINDINGS (Architectural Issues)

### M1. legacy.py is 3,579 Lines
**Impact:** Unmaintainable, high coupling, difficult to test

```
File                                 Lines
────────────────────────────────────────────
graph/nodes/search/legacy.py         3,579  <-- TOO BIG
graph/nodes/context_memory.py        1,276
graph/nodes/extraction.py            1,220
graph/nodes/extraction_dimensions.py 1,062
```

This single file contains:
- Search context building (lines 2270-2470)
- Filter construction (lines 2478-2700)
- Multiple search strategies
- Company deduplication
- Recruiter search
- Industry matching
- Ranking

**Evidence:** `wc -l graph/nodes/search/legacy.py` → 3579

---

### M2. Fallback Chains Instead of Guaranteed Data Flow
**Impact:** Masks bugs, creates false positives in tests

```python
# legacy.py:2558-2561
fallback_industry = (
    sticky_context.get("industry") or
    context.get("target_industry") or
    context.get("industry")
)
```

This 3-level fallback exists because data might be missing from any source. A proper architecture would guarantee the data exists.

---

### M3. State Schema Not Enforced
**Impact:** Fields can be added/removed without compile-time errors

```python
# state.py - TypedDict, but no runtime validation
class ConversationState(TypedDict):
    # 40+ fields declared
    # But any node can write arbitrary keys
```

**Evidence:** `state.py:131-282` - Massive TypedDict with optional fields

---

### M4. No Clear Data Flow Direction
**Current flow (messy):**
```
extraction → normalization → context_memory → search
     ↑              ↓               ↓           ↓
     └──────────────┴───────────────┴───────────┘
                    (all read each other)
```

**Ideal flow (clean):**
```
extraction → normalization → search_context_builder → search
                                      ↓
                                 (one output)
```

---

### M5. Duplicate Search Context Building
**Impact:** Divergent logic, inconsistent behavior

| Function | File | Lines |
|----------|------|-------|
| `_create_search_context()` | context_memory.py | 798-849 |
| `_build_search_context()` | legacy.py | 2268-2472 |

Both do similar things but with different key names and logic.

---

## MINOR FINDINGS (Code Quality)

### m1. Excessive Logging
```python
# legacy.py has 200+ logger calls
logger.error(f"🔍 [{thread_id}] PREVIOUS_SEARCH at start: {previous_search}")
logger.error(f"🔍 [{thread_id}] FULL CONTEXT KEYS: {list(context.keys())}")
```

Many `logger.error()` calls are actually debug statements.

### m2. Unused Files
- `graph/nodes/search/strategies/` - 6 strategy files that may be unused
- `graph/nodes/extraction/extraction_validate.py` - 315 lines, unclear if used

### m3. Inconsistent Error Handling
Some nodes return partial results, others raise exceptions, others return default values.

---

## DATA FLOW DIAGRAM (Current State)

```
USER INPUT
    │
    ▼
┌─────────────┐
│ extraction  │ → extracted_fields["target_industry"]
└─────────────┘
    │
    ▼
┌──────────────────┐
│ normalization    │ → normalized_fields["target_industry"]
│                  │ → active_context["sticky_context"]["industry"]  # KEY CHANGE!
└──────────────────┘
    │
    ▼
┌─────────────────────┐
│ context_memory      │ → conversation_context["current_search"]["industry"]  # KEY CHANGE!
└─────────────────────┘
    │
    ▼
┌─────────────────────┐
│ search (legacy.py)  │ → READS: current_search.get("industry") or
│                     │          current_search.get("target_industry") or
│                     │          sticky_context.get("industry") or
│                     │          context.get("target_industry")
│                     │          ... fallback chain continues ...
└─────────────────────┘
```

**Problem:** Every arrow is a potential point of context loss.

---

## REFACTORING PLAN

### Phase 1: Establish Single Source of Truth (HIGH PRIORITY)

**Step 1.1: Create Canonical SearchContext Model**
```python
# NEW FILE: core/models/search_context.py
from pydantic import BaseModel
from typing import Optional, List

class SearchContext(BaseModel):
    """SINGLE source of truth for search parameters"""
    industry: Optional[str] = None  # Canonical name
    location: Optional[str] = None
    company_type: Optional[str] = None
    company_name: Optional[str] = None
    skills: Optional[List[str]] = None

    # Metadata
    created_at_turn: int
    last_updated_turn: int
    source: str  # "extraction", "refinement", "continuation"

    class Config:
        # Prevent arbitrary fields
        extra = "forbid"
```

**Step 1.2: Create SearchContextManager Service**
```python
# NEW FILE: services/search_context_manager.py
class SearchContextManager:
    """
    ONLY place that reads/writes search context.
    All other code MUST go through this manager.
    """

    def __init__(self, state: ConversationState):
        self.state = state

    def get_current_context(self) -> SearchContext:
        """Get current search context (NEVER returns None)"""
        pass

    def update_context(self, updates: Dict, turn: int, source: str) -> SearchContext:
        """Update context with new values"""
        pass

    def start_new_search(self, params: Dict, turn: int) -> SearchContext:
        """Clear and start fresh search"""
        pass

    def continue_search(self, turn: int) -> SearchContext:
        """Continue existing search (for 'show me more')"""
        pass

    def refine_search(self, refinements: Dict, turn: int) -> SearchContext:
        """Apply refinements to existing search"""
        pass
```

**Step 1.3: Migrate All Context Access**
- Replace all `conversation_context.get("current_search")` with `search_context_manager.get_current_context()`
- Remove fallback chains - manager guarantees data exists

---

### Phase 2: Standardize Key Names (MEDIUM PRIORITY)

**Step 2.1: Define Canonical Field Names**
```python
# NEW FILE: core/constants/field_names.py
class FieldNames:
    """Canonical field names used everywhere"""
    INDUSTRY = "industry"
    LOCATION = "location"
    COMPANY_TYPE = "company_type"
    COMPANY_NAME = "company_name"
    SKILLS = "skills"
    CURRENT_ROLE = "current_role"
    EDUCATION = "education"
```

**Step 2.2: Create Translation Layer**
```python
# For backwards compatibility during migration
FIELD_ALIASES = {
    "target_industry": FieldNames.INDUSTRY,
    "target_company_type": FieldNames.COMPANY_TYPE,
    "company": FieldNames.COMPANY_NAME,
}

def normalize_field_name(name: str) -> str:
    return FIELD_ALIASES.get(name, name)
```

**Step 2.3: Gradually Migrate**
- Update extraction to output canonical names
- Update normalization to use canonical names
- Update search to read canonical names
- Remove aliases after full migration

---

### Phase 3: Break Up legacy.py (MEDIUM PRIORITY)

**Proposed structure:**
```
graph/nodes/search/
├── __init__.py
├── context_builder.py      # Extract from legacy.py lines 2268-2472
├── filter_builder.py       # Extract from legacy.py lines 2478-2700
├── company_search.py       # Core search logic
├── recruiter_search.py     # Already exists, expand
├── ranking.py             # Already exists as scoring.py
├── deduplication.py       # Extract dedup logic
└── legacy.py              # DEPRECATED - only for backwards compat
```

**Migration approach:**
1. Extract functions one at a time
2. Import into legacy.py for backwards compat
3. Update callers to use new modules
4. Eventually delete legacy.py

---

### Phase 4: Centralize Turn Classification (LOW PRIORITY)

**Step 4.1: Create TurnClassifier Service**
```python
# NEW FILE: services/turn_classifier.py
class TurnClassifier:
    """
    SINGLE place that determines turn type.
    Eliminates 67 scattered checks.
    """

    def classify(self, state: ConversationState) -> TurnClassification:
        """
        Returns:
            TurnClassification with:
            - turn_type: "new_search" | "continuation" | "refinement" | "other"
            - preserve_context: bool
            - preserve_shown: bool
        """
        pass
```

**Step 4.2: Migrate All Checks**
- Replace all `is_continuation` checks with `turn_classifier.classify().is_continuation`
- Remove duplicate pattern matching in context_memory.py, legacy.py, turn_utils.py

---

### Phase 5: State Schema Enforcement (LOW PRIORITY)

**Step 5.1: Add Runtime Validation**
```python
# In workflow_refactored.py, after each node
def validated_node_wrapper(node_func):
    async def wrapper(state):
        result = await node_func(state)
        validate_state(result)  # Raises if invalid
        return result
    return wrapper
```

**Step 5.2: Reduce State Fields**
Many state fields are unused or redundant. After Phase 1-4, audit and remove.

---

## IMPLEMENTATION ORDER

| Phase | Priority | Risk | Effort | Dependencies |
|-------|----------|------|--------|--------------|
| 1.1 SearchContext Model | HIGH | LOW | 2h | None |
| 1.2 SearchContextManager | HIGH | MEDIUM | 4h | 1.1 |
| 1.3 Migrate Access | HIGH | HIGH | 8h | 1.2 |
| 2.1-2.3 Key Names | MEDIUM | LOW | 4h | 1.3 |
| 3 Break Up legacy.py | MEDIUM | MEDIUM | 8h | 2 |
| 4 TurnClassifier | LOW | LOW | 4h | 3 |
| 5 State Validation | LOW | LOW | 2h | 4 |

**Total estimated effort:** 32 hours

---

## SUCCESS METRICS

After refactoring, these tests should NEVER fail:
1. "Show me fintech companies in Amsterdam" → "show me more" → Still returns fintech
2. "I'm a Quality Engineer in Medical Device" → "show me more" → Still returns Medical Device
3. "fintech in Amsterdam" → "only remote" → Still has fintech + Amsterdam context
4. Session isolation - Session 2 never sees Session 1's context

---

## APPENDIX: File References

| Finding | File:Line |
|---------|-----------|
| Key transformation | context_memory.py:824-829 |
| Fallback chain | legacy.py:2558-2561 |
| 67 continuation checks | Multiple (grep result) |
| _create_search_context | context_memory.py:798-849 |
| _build_search_context | legacy.py:2268-2472 |
| State schema | state.py:131-282 |
| sticky_context write | normalization.py:358-361 |
| sticky_context read | legacy.py:2495 |
