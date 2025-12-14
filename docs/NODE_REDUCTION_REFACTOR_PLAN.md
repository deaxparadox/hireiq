# Career Advisor Bot - Node Reduction Refactor Plan

## Executive Summary

**Goal**: Reduce LangGraph workflow from ~15 nodes to 6-8 semantically meaningful nodes while preserving all v2.14 behaviors.

**Current State**: 15 nodes with significant overlap in semantic_parser, action_inference, and reference_resolver.

**Target State**: 7 consolidated nodes with clear LLM routing boundaries (small vs large model).

---

## 1. Current Architecture Analysis

### 1.1 Existing Node Inventory (15 nodes)

| Node | Purpose | LLM Usage | Merge Candidate |
|------|---------|-----------|-----------------|
| `check_user` | New vs returning user, profile load | None | Keep (entry point) |
| `clear_turn_state` | Reset per-turn state | None | Merge into check_user |
| `extraction` | Gemini entity extraction + intent | **Gemini (small)** | Keep (core) |
| `normalization` | Ontology-based term normalization | None | Merge into extraction |
| `context_memory` | Merge into SearchContext | None | Merge into extraction |
| `semantic_parser` | Pattern matching + dimension detection | None | Merge into decide_route |
| `action_inference` | Trajectory-based action inference | None | Merge into decide_route |
| `reference_resolver` | Resolve "the second one" to company | Optional embeddings | Merge into decide_route |
| `hybrid_routing` | Multi-factor routing decision | None | Merge into decide_route |
| `context_filter` | Filter shown_companies for refinements | None | Keep (branch target) |
| `search` | Multi-strategy search cascade | **Gemini (grounded)** | Keep (core) |
| `post_search_context` | Update context after search | None | Merge into search |
| `clarification` | Generate clarification questions | **Gemini (small)** | Keep (branch target) |
| `enrichment` | Match reasons, skill gaps | **Gemini (large)** | Keep (core) |
| `response_generation` | NL response + panel_data | **Gemini (large)** | Keep (core) |
| `feedback` | Telemetry and analytics | None | Merge into response |

### 1.2 Current Workflow Graph

```
START
  │
  ▼
check_user ──► clear_turn_state ──► extraction ──► normalization
                                                        │
                                                        ▼
                                                  context_memory
                                                        │
                                                        ▼
                                              semantic_parser
                                                        │
                                                        ▼
                                              action_inference
                                                        │
                                                        ▼
                                             reference_resolver
                                                        │
                                                        ▼
                                              hybrid_routing
                                                   │
                    ┌──────────────┬───────────────┼───────────────┬──────────────┐
                    ▼              ▼               ▼               ▼              ▼
                 search      context_filter   clarification   enrichment    response
                    │              │               │               │              │
                    ▼              │               │               │              │
            post_search_context    │               │               │              │
                    │              │               │               │              │
                    ▼              ▼               ▼               ▼              ▼
                    └──────────────┴───────────────┴───────────────┴──────────────┘
                                                        │
                                                        ▼
                                                    feedback
                                                        │
                                                        ▼
                                                       END
```

### 1.3 Key State Locations (v2.14 - Single Sources of Truth)

| Data | Canonical Location | Writer Node |
|------|-------------------|-------------|
| Turn classification | `extraction_metadata["turn_classification"]` | extraction |
| Search parameters | `SearchContext` dataclass | context_memory |
| Shown companies | `conversation_context["shown_companies"]` | post_search_context |
| Extracted fields | `extracted_fields` + `normalized_fields` | extraction, normalization |

---

## 2. Proposed Consolidated Architecture

### 2.1 Target Node Layout (7 nodes)

```
START
  │
  ▼
┌─────────────────────────────────────────────────────────────────┐
│  1. INGEST_AND_PREPARE                                          │
│     - check_user (returning vs new)                             │
│     - clear_turn_state                                          │
│     - validate message                                          │
│     LLM: None                                                   │
└─────────────────────────────────────────────────────────────────┘
  │
  ▼
┌─────────────────────────────────────────────────────────────────┐
│  2. EXTRACT_AND_NORMALIZE                                       │
│     - extraction (Gemini entity extraction)                     │
│     - normalization (ontology lookup)                           │
│     - context_memory (SearchContext update)                     │
│     - turn_classification (via turn_utils.py)                   │
│     LLM: Gemini Flash (small) - extraction only                 │
└─────────────────────────────────────────────────────────────────┘
  │
  ▼
┌─────────────────────────────────────────────────────────────────┐
│  3. DECIDE_ROUTE                                                │
│     - semantic_parser (pattern matching)                        │
│     - action_inference (trajectory analysis)                    │
│     - reference_resolver (positional resolution)                │
│     - hybrid_routing (weighted decision)                        │
│     LLM: None (deterministic) or Gemini Flash for ~5% fallback  │
└─────────────────────────────────────────────────────────────────┘
  │
  ├─────────────┬─────────────┬─────────────┬─────────────────────┐
  ▼             ▼             ▼             ▼                     ▼
┌───────┐  ┌─────────┐  ┌──────────┐  ┌───────────┐         ┌──────────┐
│SEARCH │  │CONTEXT  │  │CLARIFY   │  │DIRECT     │         │ENRICHMENT│
│       │  │FILTER   │  │          │  │RESPONSE   │         │(optional)│
└───┬───┘  └────┬────┘  └────┬─────┘  └─────┬─────┘         └────┬─────┘
    │           │            │              │                    │
    ▼           │            │              │                    │
┌─────────────────────────────────────────────────────────────────┐
│  7. GENERATE_RESPONSE                                           │
│     - response_generation (NL + panel_data)                     │
│     - feedback (telemetry)                                      │
│     - persist memory                                            │
│     LLM: Gemini Flash (large context for response)              │
└─────────────────────────────────────────────────────────────────┘
  │
  ▼
 END
```

### 2.2 Node Responsibilities

#### Node 1: `ingest_and_prepare`
**Merges**: check_user, clear_turn_state
**Purpose**: Entry point - user identification and state initialization
**LLM**: None
**Output**:
- `is_returning_user`, `user_profile` (if returning)
- Clean state for new turn

#### Node 2: `extract_and_normalize`
**Merges**: extraction, normalization, context_memory
**Purpose**: Extract intent/entities, normalize via ontology, update SearchContext
**LLM**: Gemini Flash (small) for extraction
**Output**:
- `extracted_fields`, `normalized_fields`
- `extraction_metadata["turn_classification"]` (via turn_utils)
- Updated `SearchContext`

#### Node 3: `decide_route`
**Merges**: semantic_parser, action_inference, reference_resolver, hybrid_routing
**Purpose**: Determine next action based on turn classification + context
**LLM**: None (95% deterministic), Gemini Flash fallback (5% ambiguous)
**Output**:
- `next_route`: search | context_filter | clarify | direct_response | enrichment
- `routing_confidence`
- `resolved_references` (if positional reference detected)

#### Node 4: `execute_search` (branch)
**Merges**: search, post_search_context
**Purpose**: Multi-strategy search cascade + context update
**LLM**: Gemini Flash (grounded search fallback)
**Output**:
- `conversation_context["shown_companies"]`
- Search metadata

#### Node 5: `filter_context` (branch)
**From**: context_filter (no merge)
**Purpose**: Filter existing shown_companies for refinement turns
**LLM**: None
**Output**:
- Filtered `shown_companies`

#### Node 6: `clarify_user` (branch)
**From**: clarification (no merge)
**Purpose**: Generate clarification questions
**LLM**: Gemini Flash (small)
**Output**:
- Clarification question + pending_clarifications

#### Node 7: `generate_response`
**Merges**: response_generation, feedback
**Purpose**: Generate NL response + panel_data + telemetry
**LLM**: Gemini Flash (larger context)
**Output**:
- `message`, `panel_data`, metrics logged

---

## 3. LLM Routing Boundaries

### 3.1 Model Abstraction Layer

```python
# backend/core/llm.py - Add model routing abstraction

class LLMRouter:
    """Route requests to appropriate model based on task complexity."""

    TASK_ROUTING = {
        # Small model tasks (fast, cheap)
        "extraction": "gemini-flash",
        "turn_classification": "gemini-flash",
        "clarification": "gemini-flash",
        "json_parsing": "gemini-flash",

        # Large model tasks (complex reasoning)
        "response_generation": "gemini-flash",  # Could upgrade to Pro
        "enrichment": "gemini-flash",           # Could upgrade to Pro
        "coaching_advice": "gemini-pro",        # Future

        # Grounded search (special capability)
        "grounded_search": "gemini-flash-grounded",
    }

    @classmethod
    def get_model(cls, task: str) -> BaseLLM:
        model_name = cls.TASK_ROUTING.get(task, "gemini-flash")
        return get_model_by_name(model_name)
```

### 3.2 Cost Guardrails (Preserved)

- `MAX_LLM_CALLS_PER_TURN = 3` (from turn_utils.py)
- LLM fallback for turn classification: ~5% of cases
- Grounded search: Only when database strategies fail

---

## 4. Node Mapping (Old → New)

| Old Node | New Node | Notes |
|----------|----------|-------|
| `check_user` | `ingest_and_prepare` | Core logic preserved |
| `clear_turn_state` | `ingest_and_prepare` | Merged |
| `extraction` | `extract_and_normalize` | Core logic preserved |
| `normalization` | `extract_and_normalize` | Called sequentially |
| `context_memory` | `extract_and_normalize` | Called after normalization |
| `semantic_parser` | `decide_route` | Pattern matching preserved |
| `action_inference` | `decide_route` | Trajectory logic preserved |
| `reference_resolver` | `decide_route` | Positional resolution preserved |
| `hybrid_routing` | `decide_route` | Final decision logic preserved |
| `search` | `execute_search` | Core logic preserved |
| `post_search_context` | `execute_search` | Called after search |
| `context_filter` | `filter_context` | Separate branch (unchanged) |
| `clarification` | `clarify_user` | Separate branch (unchanged) |
| `enrichment` | (called from response) | Shared service |
| `response_generation` | `generate_response` | Core logic preserved |
| `feedback` | `generate_response` | Merged at end |

---

## 5. State Schema Changes

### 5.1 No Breaking Changes Required

The v2.14 state schema is well-designed. We preserve:
- `SearchContext` as canonical search parameter store
- `conversation_context["shown_companies"]` as canonical company list
- `extraction_metadata["turn_classification"]` as authoritative turn type

### 5.2 Minor Additions

```python
# state.py additions (optional)

class ConversationState(TypedDict):
    # ... existing fields preserved ...

    # New: Unified routing decision (replaces scattered routing fields)
    routing_decision: Optional[Dict[str, Any]]  # {route, confidence, reasoning}

    # New: Node execution trace for debugging
    node_trace: List[str]  # ["ingest_and_prepare", "extract_and_normalize", ...]
```

---

## 6. Critical Files to Modify

### Primary Files (Core Changes)

1. **`backend/graph/workflow_refactored.py`**
   - Replace 15-node graph with 7-node graph
   - Update routing conditionals
   - ~300 lines changed

2. **`backend/graph/nodes/composite/ingest_and_prepare.py`** (NEW)
   - Merge check_user + clear_turn_state
   - ~100 lines

3. **`backend/graph/nodes/composite/extract_and_normalize.py`** (NEW)
   - Merge extraction + normalization + context_memory
   - Import existing functions, orchestrate sequentially
   - ~200 lines

4. **`backend/graph/nodes/composite/decide_route.py`** (NEW)
   - Merge semantic_parser + action_inference + reference_resolver + hybrid_routing
   - Single decision function using existing analyzers
   - ~300 lines

5. **`backend/graph/nodes/composite/execute_search.py`** (NEW)
   - Merge search + post_search_context
   - ~150 lines

6. **`backend/graph/nodes/composite/generate_response.py`** (NEW)
   - Merge response_generation + feedback
   - ~200 lines

### Secondary Files (Minor Updates)

7. **`backend/graph/state.py`**
   - Add `routing_decision` and `node_trace` fields
   - ~20 lines changed

8. **`backend/core/llm.py`**
   - Add `LLMRouter` abstraction class
   - ~50 lines added

### Preserved Files (No Changes)

- `backend/graph/nodes/turn_utils/turn_utils.py` - Single source of truth for turn classification
- `backend/core/search_context.py` - Canonical search parameters
- `backend/graph/nodes/context_filter/context_filter.py` - Kept as separate branch
- `backend/graph/nodes/clarification/clarification.py` - Kept as separate branch
- `backend/services/*` - All shared services unchanged

---

## 7. Migration Plan (Ordered Steps)

### Phase 1: Preparation (No Breaking Changes)
1. Create `backend/graph/nodes/composite/` directory
2. Add `LLMRouter` to `backend/core/llm.py`
3. Add new state fields to `state.py`
4. Run existing tests to confirm baseline

### Phase 2: Create Composite Nodes (Parallel Development)
5. Create `ingest_and_prepare.py` - wrap existing check_user + clear_turn_state
6. Create `extract_and_normalize.py` - wrap extraction + normalization + context_memory
7. Create `decide_route.py` - wrap semantic_parser + action_inference + reference_resolver + hybrid_routing
8. Create `execute_search.py` - wrap search + post_search_context
9. Create `generate_response.py` - wrap response_generation + feedback
10. Unit test each composite node in isolation

### Phase 3: Wire New Workflow
11. Create `workflow_v3.py` with new 7-node graph (parallel to existing)
12. Add feature flag to toggle between v2 and v3 workflows
13. Integration test v3 workflow

### Phase 4: Validation
14. Run full test suite against v3
15. Run E2E tests:
    - new search → refinement → company exploration
    - preference filtering (visa, salary, language)
    - PRODUCER vs USER technology intent
    - multi-turn memory preservation
16. Performance benchmark (latency, LLM calls)

### Phase 5: Cutover
17. Make v3 the default workflow
18. Deprecate old nodes (don't delete yet)
19. Monitor production metrics for 1 week
20. Remove deprecated nodes and v2 workflow

---

## 8. Verification Checklist

### Functional Tests (Must Pass)

- [ ] Turn 1: "Show me fintech in Europe" → Returns companies
- [ ] Turn 2: "Which ones are in London?" → Routes to context_filter, filters shown
- [ ] Turn 3: "Tell me more about the first one" → Resolves positional reference
- [ ] Turn 4: "What about AI companies in Berlin?" → Routes to search (new topic)
- [ ] Turn 5: "Only the remote ones" → Routes to context_filter (refinement)

### State Preservation Tests

- [ ] `SearchContext` accumulates constraints across turns
- [ ] `shown_companies` preserved during refinement
- [ ] `turn_classification` correctly identifies new_search vs refinement
- [ ] Profile data persists across session

### Performance Tests

- [ ] Response latency p95 < 3s
- [ ] LLM calls per turn ≤ 3
- [ ] Turn classification LLM fallback rate < 10%

### Regression Tests

- [ ] All 70+ existing tests pass
- [ ] No new test failures introduced

---

## 9. Risks and Mitigations

| Risk | Probability | Impact | Mitigation |
|------|-------------|--------|------------|
| Merge introduces subtle bugs | Medium | High | Feature flag for rollback, extensive testing |
| Performance regression | Low | Medium | Benchmark before/after, parallel execution |
| State management issues | Medium | High | Preserve v2.14 single-source-of-truth pattern |
| LLM routing complexity | Low | Low | Simple task→model mapping, easy to adjust |

---

## 10. Implementation Decision Points

Before proceeding with implementation, the following decisions should be made:

1. **Feature Flag Approach**: Implement a feature flag to toggle between v2 (current) and v3 (refactored) workflows for safe rollout?

2. **Composite Node Location**: Composite nodes in `backend/graph/nodes/composite/` (new directory) or modify existing node files in place?

3. **LLM Router Priority**: Implement the `LLMRouter` abstraction now, or defer it as a future enhancement?

4. **Test Coverage**: Create new test files for composite nodes, or extend existing test files?

---

## Summary

This refactor reduces node count from **15 → 7** while:
- Preserving all v2.14 state semantics
- Maintaining multi-turn, constraint-aware search behavior
- Establishing clear LLM routing boundaries
- Improving workflow readability and maintainability
- Enabling future model upgrades (Gemini Pro for complex tasks)

**Estimated effort**: 2-3 implementation sessions with careful testing.

---

*Last updated: December 14, 2025*
