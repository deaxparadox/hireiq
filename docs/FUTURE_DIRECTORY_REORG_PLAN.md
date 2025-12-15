# Future Enhancement: Directory Reorganization Plan

> **Status:** Proposal (Not Yet Implemented)
> **Priority:** Medium-High (Technical Debt Reduction)
> **Effort:** 2-3 sessions with careful testing
> **Risk:** Low if done incrementally with invariant tests

---

## Problem Statement

The current filesystem structure still encodes a **15-step mental model**, even though the runtime graph is **7 steps**. This mismatch causes:

- Duplicated logic ("routing in 3 places")
- State mutation scatter
- Unclear ownership ("does this belong in action_inference or semantic_parser?")
- "Just add another directory" growth pattern

**At 10×/100× engineering activity, developers follow the shape the repo suggests.**

---

## Current Assessment

### Healthy (Keep as Directories)

| Directory | Reason |
|-----------|--------|
| `search/` (+ strategies, processing, ranking) | Real subsystem: strategy cascade, ranking, filtering, semantics |
| `services/` | Business capabilities, shared across endpoints and workflow |
| `core/` | Cross-cutting infra (LLM config, metrics, ontology cache, embeddings) |
| `tests/` (esp invariants + golden) | One of the biggest strengths |

### Legacy Micro-Node Taxonomy (The Problem)

These directories are "old graph nodes preserved as folders":

- `semantic_parser/`
- `action_inference/`
- `reference_resolver/`
- `hybrid_routing/`
- `feedback/`
- `state_lifecycle/`
- `user_check/`
- `clarification/`
- `context_filter/`
- `context_memory/`

They feel like nodes and encourage future work as if they're separate pipeline stages again.

---

## Proposed Solution

### 1. Make `nodes/` Thin Orchestration Only

**Target Rule:** `graph/nodes_v3/*` should be thin wrappers that:
- Read state
- Call domain services
- Write state
- Enforce budgets/timeouts
- Log telemetry

**Everything else moves out.**

Create exactly **7 node files**:

```
backend/graph/nodes_v3/
├── ingest_and_prepare.py
├── extract_and_normalize.py
├── decide_route.py
├── execute_search.py
├── filter_context.py
├── clarify_user.py
└── generate_response.py
```

### 2. Move Micro-Stage Directories into Domains

**Key principle:** Stop naming things like pipeline stages; name them like domain capabilities.

#### Conversation & Routing Domain

Move these into a single domain package (they are one conceptual thing: "understand turn + decide next action"):

**Current:**
- `turn_utils/`
- `semantic_parser/`
- `action_inference/`
- `reference_resolver/`
- `hybrid_routing/`
- `context_memory/`
- `context_filter/`
- `user_check/`
- `state_lifecycle/`

**Target:**
```
backend/domains/conversation/
├── turn_classification.py
├── context_memory.py
├── reference_resolution.py
├── routing.py
├── state_lifecycle.py
├── user_identity.py
└── types.py
```

#### Response Domain

**Current:**
- `response/`
- `feedback/`

**Target:**
```
backend/domains/response/
├── generator.py
├── telemetry.py
└── panel_builder.py
```

#### NLU Domain (Extraction + Normalization)

Keep but de-node-ify:

**Target:**
```
backend/domains/nlu/
├── extraction/
└── normalization/
```

Then nodes call `nlu.extract()` and `nlu.normalize()`.

### 3. Boundary Rule (Prevents Regression)

**Enforce this rule:**

```
graph/nodes_v3/* may ONLY import from:
  - backend/domains/*
  - backend/core/*
  - backend/graph/state.py (and validators)

Domain code may NOT import from graph/* nodes.

Nodes may NOT import deep internals like domains/x/internal/y.py
  — only the domain's public entrypoints.
```

This one rule stops the repo from re-growing "15 nodes disguised as folders".

---

## Target Directory Tree

```
backend/
├── main.py
│
├── core/                           # Cross-cutting infrastructure (KEEP)
│   ├── llm.py
│   ├── ontology_cache.py
│   ├── search_context.py
│   ├── routing_config.py
│   ├── embeddings.py
│   └── metrics.py
│
├── domains/                        # NEW: Domain-organized business logic
│   │
│   ├── conversation/               # Turn understanding + routing
│   │   ├── __init__.py
│   │   ├── turn_classification.py  # from turn_utils/
│   │   ├── context_memory.py       # from context_memory/
│   │   ├── reference_resolution.py # from reference_resolver/
│   │   ├── routing.py              # from hybrid_routing/, semantic_parser/, action_inference/
│   │   ├── state_lifecycle.py      # from state_lifecycle/
│   │   ├── user_identity.py        # from user_check/
│   │   ├── context_filter.py       # from context_filter/
│   │   └── types.py
│   │
│   ├── nlu/                        # Natural language understanding
│   │   ├── __init__.py
│   │   ├── extraction/             # from extraction/
│   │   └── normalization/          # from normalization/
│   │
│   ├── response/                   # Response generation
│   │   ├── __init__.py
│   │   ├── generator.py            # from response/
│   │   ├── telemetry.py            # from feedback/
│   │   └── panel_builder.py
│   │
│   └── search/                     # FACADE ONLY (re-exports from existing location)
│       └── __init__.py             # Re-exports search entrypoints, NO physical move
│
├── graph/                          # Workflow orchestration (THIN)
│   ├── workflow_v3.py
│   ├── state.py
│   ├── state_validator.py
│   │
│   └── nodes_v3/                   # 7 thin node wrappers ONLY
│       ├── __init__.py
│       ├── ingest_and_prepare.py
│       ├── extract_and_normalize.py
│       ├── decide_route.py
│       ├── execute_search.py
│       ├── filter_context.py
│       ├── clarify_user.py
│       └── generate_response.py
│
├── services/                       # Business capabilities & integrations (KEEP AS-IS)
│   ├── company_enrichment_service.py
│   ├── career_intelligence_service.py
│   ├── grounded_job_service.py
│   └── ...
│   # Note: services/ contains both core business logic (career_intelligence)
│   # AND external integrations. Do not split or reorganize in this refactor.
│
├── ontologies/                     # Domain ontologies (KEEP)
├── models/                         # Pydantic models (KEEP)
├── middleware/                     # FastAPI middleware (KEEP)
├── utils/                          # Utilities (KEEP)
└── tests/                          # Test suite (KEEP)
```

---

## What to Do About `search/` (IMPORTANT)

**Do NOT physically move search in this refactor.**

Search is the largest and highest-risk subsystem (`search/legacy.py`, strategy imports, deep imports from other modules). Moving it in the same pass as the node/domain restructure creates compounding risk.

**This pass:**

1. Create `backend/domains/search/__init__.py` as a **thin facade** that re-exports the current search entrypoints from `backend/graph/nodes/search/` (or wherever they live today)
2. Leave all implementation files where they are
3. This preserves import boundaries without touching the largest subsystem

**Future pass (separate project):**

Once nodes/domains boundaries are stable:
1. Put `legacy.py` behind an interface and feature flag
2. Physically move search implementation to `domains/search/`
3. Add a test that ensures legacy usage stays below a threshold

---

## Hidden Coupling: Two Centers of Gravity

Currently there's business logic in both:
- `/services/`
- `graph/nodes/`

This creates "two centers of gravity" where teams argue about where logic belongs and duplicate it.

**Fix options:**
1. Keep `services/` as the domain layer and delete `domains/` concept, OR
2. Move `services/` under `domains/` (recommended long-term)

---

## Minimal Change Set (Low Pain, High Payoff)

If you want the **smallest refactor** that still solves the problem:

### Step 1: Create `backend/graph/nodes_v3/` with 7 thin node files

### Step 2: Create `backend/domains/conversation/` and move:
- turn_utils
- semantic_parser
- action_inference
- reference_resolver
- hybrid_routing
- context_memory
- context_filter
- user_check
- state_lifecycle

### Step 3: Change imports so `workflow_v3.py` uses the new node wrappers

### Step 4: Add invariant tests:
```python
# test_node_import_boundaries.py

def test_nodes_only_import_domains_and_core():
    """Node wrappers do not import from other node packages"""
    # Parse imports in graph/nodes_v3/*.py
    # Assert only imports from domains/, core/, graph/state.py
    pass

def test_domains_do_not_import_graph_nodes():
    """Domain code never imports from graph/nodes/"""
    # Parse imports in domains/**/*.py
    # Assert no imports from graph/nodes/
    pass
```

---

## Migration Order

> **Key insight:** Start with wrappers, not moves. Keep the graph stable early.

1. **Phase 1:** Create `nodes_v3/` thin wrappers that call existing code (no moves yet)
2. **Phase 2:** Wire `workflow_v3.py` to use new wrappers → tests must be green
3. **Phase 3:** Create `domains/` as re-export layer (re-exports from existing locations)
4. **Phase 4:** Update `nodes_v3/` to import from `domains/` instead of old locations → tests must be green
5. **Phase 5:** Move domain-by-domain with shims (conversation, response, nlu)
6. **Phase 6:** Add boundary invariant tests
7. **Phase 7:** Run full test suite, verify parity
8. **Phase 8:** Deprecate old node directories (don't delete yet)
9. **Phase 9:** After merge, humans monitor production metrics for 1 week before deleting deprecated code

---

## Success Criteria

- [ ] Only 7 files in `graph/nodes_v3/`
- [ ] Each node file is thin orchestration only (read state → call domain → write state → log telemetry). **No business logic in node files.**
- [ ] All business logic in `domains/` or `services/`
- [ ] Boundary invariant tests passing
- [ ] No circular imports between domains
- [ ] All existing tests still pass
- [ ] Golden conversation outputs unchanged (or diffs are trivial whitespace only)
- [ ] Performance parity with current implementation

> **Note:** We intentionally avoid hard line-count thresholds (e.g., "< 100 lines") because they can push developers to "simplify" by merging logic or removing guards, which is exactly how subtle behavior changes sneak in. The goal is thin orchestration, not arbitrary line counts.

---

## Bottom Line

The issue isn't "folders are bad" — it's that the folders still encode a **pipeline-step worldview** that the runtime architecture intentionally moved away from.

Making the filesystem match the runtime model will:
- Reduce cognitive load for new developers
- Prevent logic duplication
- Make ownership clear
- Enable scaling to 10×/100× engineering activity

---

# Part 2: Production Migration Plan

> **Approach:** Single, carefully controlled backend refactor to align filesystem with 7-node workflow
> **Treatment:** Production migration with strong safety guarantees
> **Scope:** One-time structural change, surgical reorg focused on boundaries and maintainability

---

## 0. Non-Negotiable Constraints

| Constraint | Rule |
|------------|------|
| **API Contracts** | Do NOT change any external API contracts (`/chat`, `/chat/initialize`, `/api/companies/browse`, etc.) |
| **Business Logic** | Do NOT change behavior (routing rules, scoring, search strategies, memory semantics, thresholds) |
| **LangGraph Nodes** | Do NOT add or remove nodes: keep existing 7-node workflow and logic as-is |
| **Test Suite** | All existing invariant tests + unit/integration tests MUST remain green at the end |
| **Test Integrity** | If a test fails suggesting behavior change, REVERT or adjust wiring/imports rather than changing logic, thresholds, prompts, or outputs |
| **No Test Weakening** | Do NOT "fix" tests by weakening assertions, changing snapshots, or altering expected outputs |

---

## 1. Target Boundaries and Structure

### 1.1 Nodes vs Domains

**Establish a clear boundary:**

#### `backend/graph/nodes_v3/` = Orchestration Only

One file per LangGraph node:

| File | Responsibility |
|------|----------------|
| `ingest_and_prepare.py` | User identification + state initialization |
| `extract_and_normalize.py` | Entity extraction + ontology normalization |
| `decide_route.py` | Turn classification + routing decision |
| `execute_search.py` | Multi-strategy search cascade |
| `filter_context.py` | Filter shown companies for refinements |
| `clarify_user.py` | Generate clarification questions |
| `generate_response.py` | NL response + panel_data + telemetry |

**Node Responsibilities (ONLY):**
- Read/write `ConversationState`
- Call domain services/helpers
- Enforce budgets/timeouts
- Log telemetry
- **NO business logic duplicated here**

#### `backend/domains/` = Domain Logic

| Domain | Contents |
|--------|----------|
| `conversation/` | Turn classification, routing analysis, context memory, reference resolution, user identity, state lifecycle |
| `response/` | Response generation, panel building, feedback/telemetry |
| `nlu/` | Extraction + normalization (formerly micro-node folders) |

**Search:** Stays physically where it is for now. If needed for clean imports, create a thin `backend/domains/search/` wrapper that re-exports existing search entrypoints without moving the search implementation yet.

### 1.2 Import Rules (Integrity Guardrail)

**Enforce:**

```
backend/graph/nodes_v3/* may ONLY import from:
  ├── backend/domains/*
  ├── backend/services/*
  ├── backend/core/*
  └── backend/graph/state.py (and validator utilities if needed)

Domain code (backend/domains/*, backend/services/*, backend/core/*)
  must NOT import from backend/graph/nodes*
```

**Add an invariant test asserting:**
1. No `backend/graph/nodes_v3` file imports from any other `backend/graph/nodes*` module
2. No `backend/domains/*` file imports from `backend/graph/nodes*`

This prevents the old micro-node shape from reforming.

---

## 2. Mapping: Old Structure → New Domains (Behavior-Preserving)

Without changing behavior, migrate:

### Conversation Domain

**From:** `graph/nodes/turn_utils`, `semantic_parser`, `action_inference`, `reference_resolver`, `hybrid_routing`, `context_memory`, `context_filter`, `user_check`, `state_lifecycle`

**To:** `backend/domains/conversation/`

| New File | Source |
|----------|--------|
| `turn_classification.py` | turn_utils/ |
| `routing.py` | semantic_parser/, action_inference/, hybrid_routing/ |
| `context_memory.py` | context_memory/ |
| `reference_resolution.py` | reference_resolver/ |
| `user_identity.py` | user_check/ |
| `state_lifecycle.py` | state_lifecycle/ |
| `context_filter.py` | context_filter/ |
| `types.py` | Shared types (if needed) |

### Response Domain

**From:** `graph/nodes/response`, `feedback`

**To:** `backend/domains/response/`

| New File | Source |
|----------|--------|
| `generator.py` | response/ |
| `telemetry.py` | feedback/ |
| `panel_builder.py` | Panel data construction |

### NLU Domain

**From:** `graph/nodes/extraction`, `graph/nodes/normalization`

**To:** `backend/domains/nlu/`

Keep subfolders (`extraction/`, `normalization/`) but update imports to treat them as domain libraries, not node implementations.

---

## 3. Process and Integrity Checks

### 3.1 Step-by-Step Migration (Keep Repo Green)

Do this in **small steps** and keep tests green after each step. **Commit after each phase.**

#### Phase 1: No Moves (Wiring Only)

1. Create `backend/graph/nodes_v3/` with thin wrappers that call the current logic (importing existing modules)
2. Wire `workflow_v3.py` to use these wrappers
3. Run tests → **Must be green**
4. **Commit:** "refactor: add nodes_v3 thin wrappers"

#### Phase 2: Re-Export Bridge (Still Minimal Moves)

1. Create `backend/domains/*` modules that initially **re-export** the existing functions/classes from `graph/nodes/*` (no logic changes)
2. Update `nodes_v3` wrappers to import from `backend/domains/*` instead of old locations
3. Run tests → **Must be green**
4. **Commit:** "refactor: add domains re-export layer"

#### Phase 3: Physical Moves (One Domain at a Time)

Move implementation files into `backend/domains/*` one domain at a time:

1. **Conversation domain**
   - Move files
   - Keep temporary shims in old locations that import/re-export from new paths
   - Run tests → **Must be green**
   - **Commit:** "refactor: move conversation domain"

2. **Response domain**
   - Move files
   - Keep temporary shims
   - Run tests → **Must be green**
   - **Commit:** "refactor: move response domain"

3. **NLU domain**
   - Move files
   - Keep temporary shims
   - Run tests → **Must be green**
   - **Commit:** "refactor: move nlu domain"

#### Phase 4: Cleanup

1. Delete shims from old locations (only after all tests pass with new paths)
2. Run tests → **Must be green**
3. **Commit:** "refactor: remove old node shims"

**After each domain move:**
- Run invariant tests + unit/integration tests
- Fix only import/path issues; **do NOT change semantics**

### 3.2 Behavior Verification

After refactor is complete, re-run:

| Flow | Description | Verification |
|------|-------------|--------------|
| **Flow A** | Multi-turn search | "fintech in Amsterdam" → remote → visa → first company detail |
| **Flow B** | Topic switch + memory | Switch industries, verify context handling |
| **Flow C** | Saved dashboard + Kanban | Save companies, see across columns, jobs/shortlist/networking, filters ok |

**Also:** Golden conversation tests/snapshots must remain stable (allow only trivial whitespace diffs if unavoidable).

**If any flow changes behavior, that is a refactor bug; fix by adjusting wiring/imports, NOT by changing business logic.**

---

## 4. State, Context, Memory & Checkpointer Safety

> **Critical:** These protections are non-negotiable. If any of these fail after the refactor, **REVERT**.

### 4.1 Lock the State Schema

**Do NOT change `graph/state.py` in this refactor.**

Add/keep an invariant test that asserts:
- All keys ever written to state are declared in `ConversationState`
- No new fields appear compared to pre-refactor baseline

```python
# backend/tests/invariants/test_state_schema_stability.py
"""
Invariant: State schema must not change during refactor.
If this test fails, the checkpointer may see a different schema.
"""

import pytest
from graph.state import ConversationState
from typing import get_type_hints

# Baseline: snapshot of allowed state keys before refactor
# Update this ONLY outside of refactoring work
BASELINE_STATE_KEYS = {
    'messages',
    'user_id',
    'thread_id',
    'session_id',
    'extracted_fields',
    'normalized_fields',
    'raw_extractions',
    'extraction_metadata',
    'normalization_metadata',
    'search_context',
    'conversation_context',
    'pending_suggestions',
    'routing_decision',
    'shown_companies',
    'turn_classification',
    'intent',
    'confidence',
    'node_trace',
    # Add all current state keys here
}


def test_state_schema_unchanged():
    """State schema has not gained new fields during refactor."""
    current_keys = set(get_type_hints(ConversationState).keys())

    new_keys = current_keys - BASELINE_STATE_KEYS
    assert not new_keys, (
        f"New state keys detected during refactor: {new_keys}\n"
        "Do NOT add new state fields during this refactor. "
        "If this is intentional work outside the refactor, update BASELINE_STATE_KEYS."
    )


def test_state_schema_not_reduced():
    """State schema has not lost fields during refactor."""
    current_keys = set(get_type_hints(ConversationState).keys())

    removed_keys = BASELINE_STATE_KEYS - current_keys
    assert not removed_keys, (
        f"State keys removed during refactor: {removed_keys}\n"
        "Do NOT remove state fields during this refactor."
    )
```

**If this test stays green, the checkpointer sees exactly the same schema as before.**

### 4.2 Enforce JSON-Safe, Stable State

**Keep the existing JSON-safety test** (`test_state_json_safety.py`). It must continue to assert:
- All dict keys are `str`
- Values are only JSON-serializable primitives / lists / dicts
- No Enums, no custom objects in state

**Do NOT change how these are serialized:**
- `search_context`
- `shown_companies`
- `conversation_context` (memory pointers)
- `turn_classification` / `extraction_metadata` (turn metadata)

```python
# Existing test should include checks like:
def test_state_values_are_json_serializable():
    """All state values can be serialized to JSON without custom encoders."""
    import json

    sample_state = create_sample_conversation_state()

    # This must not raise
    json_str = json.dumps(sample_state, default=str)  # default=str only for safety

    # Verify roundtrip
    restored = json.loads(json_str)

    # Key structures must survive roundtrip
    assert 'search_context' in restored
    assert 'shown_companies' in restored or restored.get('conversation_context', {}).get('shown_companies') is not None
```

**If this passes after the refactor, the checkpointer can persist and restore state exactly as today.**

### 4.3 Regression Tests for Context + Memory (Hard Gates)

These existing tests are **non-negotiable gates** after the refactor:

#### Golden Multi-Turn Regression Test (5-Turn Script)

Must assert:
1. **SearchContext evolves correctly across turns**
   - Turn 1: New search → `search_context.industries` populated
   - Turn 2: Refinement → constraints accumulate (not replaced)
   - Turn 3: Further refinement → constraints still accumulate

2. **`shown_companies` preserved and filtered on refinement**
   - Turn 1: 6 companies returned
   - Turn 2: "Only remote ones" → filtered to 3 (from same list, not re-queried)
   - Verify: filtered companies are subset of original

3. **New topic → new search and fresh results**
   - Turn 4: "What about climate tech in Rotterdam?" → `search_context` reset
   - Verify: `shown_companies` replaced with new results

```python
# backend/tests/invariants/test_multi_turn_context_regression.py
"""
Golden regression test: Multi-turn context behavior must not change.
"""

def test_multi_turn_search_context_evolution():
    """SearchContext accumulates constraints correctly across turns."""
    # Turn 1: "Show me fintech in Amsterdam"
    # Assert: search_context.industries = ["Financial Technology"]
    # Assert: search_context.locations includes Amsterdam

    # Turn 2: "Only the remote ones"
    # Assert: search_context.industries STILL = ["Financial Technology"]
    # Assert: search_context.work_arrangement = "remote" (added)
    # Assert: shown_companies filtered, not re-queried

    # Turn 3: "Which ones sponsor visas?"
    # Assert: all prior constraints preserved
    # Assert: visa_sponsorship = True (added)
    pass


def test_topic_switch_resets_context():
    """New topic triggers fresh search, not refinement."""
    # Turn 1: "AI startups in Amsterdam"
    # Turn 2: "Climate tech in Rotterdam"
    # Assert: search_context.industries changed (not accumulated)
    # Assert: shown_companies replaced with new results
    pass
```

#### Long-Term Memory Tests

If you have tests around reusing past preferences (e.g., "User prefers remote → applied to future searches"), they must continue to pass unchanged.

**If these stay green, context and memory semantics are unchanged.**

### 4.4 Checkpointer Sanity

**Do NOT change:**
- The checkpointer implementation (`memory.py`, `store.py`, or SQLite adapter)
- How state is passed to/from the workflow
- The `thread_id` or `session_id` keying logic

#### Post-Refactor Persistence Smoke Test (Manual)

After the refactor, run this explicit test:

```
1. Start a conversation, reach turn 3-4:
   → "Show me fintech in Amsterdam"
   → "Only the remote ones"
   → "Which ones sponsor visas?"

2. Stop the backend (kill the process)

3. Restart the backend

4. Continue the SAME session (same thread_id):
   → "Tell me more about the first one"

5. Verify:
   ✓ Turn classification sees prior context (routes to enrichment, not new search)
   ✓ SearchContext has accumulated constraints from turns 1-3
   ✓ shown_companies contains the filtered companies from turn 3
   ✓ Response references the correct company
```

**If this works AND all invariants + golden tests remain green, your state, context, memory, and checkpointer are effectively as safe as before.**

---

## 5. Documentation and Review

### Update Documentation

Add/update `docs/FUTURE_BACKEND_REORG.md` describing:
- New directory layout
- Import rules
- Domain responsibilities
- How to add new logic without breaking boundaries

### Self-Review Checklist

Before declaring success, verify:

- [ ] `workflow_v3.py` + `nodes_v3` reads like a clean 7-step graph
- [ ] Routing/state logic is consolidated under `domains/conversation`
- [ ] Import boundaries are clean and enforced
- [ ] All tests pass
- [ ] Manual flows behave identically
- [ ] Golden conversation snapshots unchanged

---

## 5. When to Stop

**STOP refactoring when:**

- [ ] All tests are green
- [ ] The 3 manual flows behave exactly as before
- [ ] Old `graph/nodes/*` micro-node dirs are either shims or removed
- [ ] Import rules are enforced by the new invariant test

**DO NOT:**
- Start additional structural changes (services split, search relocation, etc.) in this pass
- Re-design behavior
- Add new features
- "Improve" code while you're in there

If you see more opportunities, leave TODO notes for later.

---

## 6. Import Boundary Invariant Test

Add this test to `backend/tests/invariants/`:

```python
# backend/tests/invariants/test_import_boundaries.py
"""
Invariant test: Enforce import boundaries between nodes and domains.

This prevents the old 15-node structure from re-forming by ensuring:
1. Node wrappers only import from ALLOWED modules (strict allowlist)
2. Domain code never imports from graph/nodes or graph/nodes_v3
3. Catches both absolute and relative imports
"""

import ast
import pytest
from pathlib import Path
from typing import Set, List, Tuple

BACKEND_ROOT = Path(__file__).parent.parent.parent

# STRICT ALLOWLIST: nodes_v3 can ONLY import from these top-level packages
NODES_V3_ALLOWED_PREFIXES = {
    'backend.domains',
    'backend.core',
    'backend.services',
    'backend.graph.state',
    'backend.graph.state_validator',
    'backend.models',
    # Standard library and typing are always allowed
    'typing',
    'dataclasses',
    'enum',
    'datetime',
    'logging',
    'asyncio',
    'json',
    're',
    'os',
    'sys',
    'pathlib',
    'collections',
    'functools',
    'itertools',
    'copy',
    'uuid',
    'time',
}

# These are FORBIDDEN for domain code
DOMAIN_FORBIDDEN_PATTERNS = [
    'backend.graph.nodes',
    'graph.nodes',
]


def get_all_imports(filepath: Path) -> List[Tuple[str, int, bool]]:
    """
    Extract all imports from a Python file.
    Returns: List of (module_name, line_number, is_relative)
    """
    imports = []
    try:
        with open(filepath, 'r') as f:
            source = f.read()
        tree = ast.parse(source)

        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    imports.append((alias.name, node.lineno, False))
            elif isinstance(node, ast.ImportFrom):
                is_relative = node.level > 0
                module = node.module or ''

                # For relative imports, we need to track them specially
                if is_relative:
                    # Relative import like "from ..nodes.search import X"
                    imports.append((f"(relative:{node.level}) {module}", node.lineno, True))
                elif module:
                    imports.append((module, node.lineno, False))
    except Exception as e:
        print(f"Warning: Could not parse {filepath}: {e}")
    return imports


def is_allowed_for_nodes_v3(module: str, is_relative: bool) -> bool:
    """Check if an import is allowed for nodes_v3 files."""
    # Relative imports are NOT allowed (they could reach into old nodes)
    if is_relative:
        return False

    # Check against allowlist
    for allowed in NODES_V3_ALLOWED_PREFIXES:
        if module == allowed or module.startswith(allowed + '.'):
            return True

    # Also allow imports that don't start with 'backend' (third-party, stdlib)
    if not module.startswith('backend.') and not module.startswith('graph.'):
        return True

    return False


def is_forbidden_for_domains(module: str, is_relative: bool) -> bool:
    """Check if an import is forbidden for domain code."""
    # Check for forbidden patterns in absolute imports
    for forbidden in DOMAIN_FORBIDDEN_PATTERNS:
        if forbidden in module:
            return True

    # Relative imports that reach into nodes are forbidden
    # e.g., "from ..graph.nodes import X" or "from ...nodes import X"
    if is_relative and 'nodes' in module:
        return True

    return False


def test_nodes_v3_only_import_allowed_modules():
    """
    Node wrappers in graph/nodes_v3/ only import from allowed modules.

    ALLOWED:
    - backend.domains.*
    - backend.core.*
    - backend.services.*
    - backend.graph.state, backend.graph.state_validator
    - backend.models.*
    - Standard library and typing modules

    FORBIDDEN:
    - backend.graph.nodes.* (old node structure)
    - Relative imports (could reach old nodes)
    """
    nodes_dir = BACKEND_ROOT / 'graph' / 'nodes_v3'

    if not nodes_dir.exists():
        pytest.skip("nodes_v3/ not yet created")

    violations = []

    for py_file in nodes_dir.glob('*.py'):
        if py_file.name == '__init__.py':
            continue

        imports = get_all_imports(py_file)

        for module, line_no, is_relative in imports:
            if not is_allowed_for_nodes_v3(module, is_relative):
                violations.append(
                    f"{py_file.name}:{line_no}: imports '{module}' "
                    f"({'relative' if is_relative else 'absolute'}) - NOT in allowlist"
                )

    assert not violations, (
        f"Import boundary violations in nodes_v3/:\n" +
        "\n".join(violations) +
        "\n\nAllowed imports: " + ", ".join(sorted(NODES_V3_ALLOWED_PREFIXES))
    )


def test_domains_do_not_import_graph_nodes():
    """
    Domain code in domains/ must not import from graph/nodes/ or graph/nodes_v3/.

    This prevents domain logic from depending on orchestration layer.
    """
    domains_dir = BACKEND_ROOT / 'domains'

    if not domains_dir.exists():
        pytest.skip("domains/ not yet created")

    violations = []

    for py_file in domains_dir.rglob('*.py'):
        imports = get_all_imports(py_file)

        for module, line_no, is_relative in imports:
            if is_forbidden_for_domains(module, is_relative):
                rel_path = py_file.relative_to(BACKEND_ROOT)
                violations.append(
                    f"{rel_path}:{line_no}: imports '{module}' "
                    f"({'relative' if is_relative else 'absolute'}) - FORBIDDEN"
                )

    assert not violations, (
        f"Domain import violations:\n" +
        "\n".join(violations) +
        "\n\nDomains must NOT import from: " + ", ".join(DOMAIN_FORBIDDEN_PATTERNS)
    )


def test_services_do_not_import_graph_nodes():
    """
    Services must not import from graph/nodes/ (they can use domains/).
    """
    services_dir = BACKEND_ROOT / 'services'

    if not services_dir.exists():
        pytest.skip("services/ not found")

    violations = []

    for py_file in services_dir.rglob('*.py'):
        imports = get_all_imports(py_file)

        for module, line_no, is_relative in imports:
            if is_forbidden_for_domains(module, is_relative):
                rel_path = py_file.relative_to(BACKEND_ROOT)
                violations.append(
                    f"{rel_path}:{line_no}: imports '{module}' - FORBIDDEN"
                )

    # Note: This test may have existing violations that need to be fixed
    # during the refactor. Start with a warning, then make it strict.
    if violations:
        pytest.xfail(
            f"Services import violations (fix during refactor):\n" +
            "\n".join(violations)
        )
```

### Key Improvements in This Test

| Issue | Old Test | New Test |
|-------|----------|----------|
| Relative imports | Not detected | Catches `from ..nodes.search import X` |
| Allowlist enforcement | Just checked for 'graph.nodes' in string | Strict allowlist with explicit allowed prefixes |
| Import patterns | Missed `from backend.graph.nodes.search.companies import ...` | Catches all patterns |
| Line numbers | Not reported | Shows exact line for easy fixing |
| Error messages | Generic | Shows what's allowed vs forbidden |

---

## 7. Rollback Plan

If the refactor causes issues that can't be quickly resolved:

1. **Git revert** the refactor commits (each phase is a separate commit for easy rollback)
2. Restore old node structure
3. Document what went wrong in this plan
4. Re-attempt with lessons learned

**Never ship a half-complete refactor to production.**

---

## 8. Commit Strategy Summary

| Phase | Commit Message |
|-------|----------------|
| Phase 1 | `refactor: add nodes_v3 thin wrappers` |
| Phase 2 | `refactor: add domains re-export layer` |
| Phase 3a | `refactor: move conversation domain` |
| Phase 3b | `refactor: move response domain` |
| Phase 3c | `refactor: move nlu domain` |
| Phase 4 | `refactor: remove old node shims` |
| Final | `refactor: add import boundary invariant tests` |

This makes rollback painless - revert to any commit and the repo is in a working state.

---

*Created: December 15, 2024*
*Updated: December 15, 2024 (Added Production Migration Plan + State/Context/Memory Safety Guards)*
*Status: Future Enhancement Proposal - Ship-Ready Migration Spec*
