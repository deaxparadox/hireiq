# Backend Refactor Analysis: Original → Current Structure

This document explains the backend architecture refactor from the original 16-node monolithic structure to the current domain-oriented design with thin orchestration nodes.

---

## 1. High-Level Refactor Summary

### Before: Feature-Specific Node Directories

The original architecture placed all logic in feature-specific subdirectories under `backend/graph/nodes/`:

```
graph/nodes/
├── extraction/          # LLM-based entity extraction (8+ files, ~8000 lines)
├── normalization/       # Ontology-based field normalization (8 files, ~2400 lines)
├── search/              # Multi-strategy search cascade (14+ files, ~150K lines)
├── response/            # Response generation
├── context_memory/      # Conversation context management
├── context_filter/      # Result filtering for refinements
├── clarification/       # Clarification question generation
├── turn_utils/          # Turn classification logic
├── user_check/          # User identity/session handling
├── hybrid_routing/      # Multi-factor routing decisions
├── semantic_parser/     # Semantic pattern analysis
├── action_inference/    # Trajectory-based action prediction
├── reference_resolver/  # Company reference resolution
├── enrichment/          # Result enrichment
├── feedback/            # Telemetry and feedback processing
└── state_lifecycle/     # Turn-scoped state management
```

**Problems with this approach:**
- Each node directory mixed orchestration logic with business logic
- Cross-cutting concerns (routing thresholds, search context) were scattered
- 16 workflow nodes created complex routing graphs
- No clear separation between "what to call" and "how to do it"

### After: Domain-Oriented Architecture

The refactored architecture separates concerns into three layers:

```
backend/
├── core/                 # Cross-cutting infrastructure
│   ├── llm.py            # LLM configuration (Gemini)
│   ├── ontology_cache.py # Cached ontology lookups
│   ├── metrics.py        # Telemetry collection
│   ├── routing_config.py # Centralized routing thresholds
│   ├── search_context.py # Single source of truth for search params
│   └── embeddings.py     # Embedding utilities
│
├── domains/              # Business logic grouped by concern
│   ├── conversation/     # Turn understanding + routing (FULL IMPLEMENTATIONS)
│   ├── response/         # Response generation + telemetry (FULL IMPLEMENTATIONS)
│   ├── nlu/              # NLU extraction/normalization (FACADE - not moved)
│   └── search/           # Search orchestration (FACADE - not moved)
│
└── graph/
    ├── nodes_v3/         # 7 thin orchestration nodes
    └── nodes/            # Legacy (shims + non-moved implementations)
```

**Key improvements:**
- 16 nodes → 7 composite nodes (reduced routing complexity)
- Business logic in `domains/` with clear ownership
- Infrastructure in `core/` for shared concerns
- Thin wrappers in `nodes_v3/` that only orchestrate, don't implement

---

## 2. Directory-Level "Before vs After"

| Concern / Feature | Before (graph/nodes/) | After (Primary Location) | Status |
|-------------------|----------------------|--------------------------|--------|
| **Turn classification** | `turn_utils/turn_utils.py` | `domains/conversation/turn_classification.py` | ✅ Moved |
| **Routing / hybrid routing** | `hybrid_routing/hybrid_routing.py` | `domains/conversation/routing.py` + `core/routing_config.py` | ✅ Moved |
| **Clarification** | `clarification/clarification.py` | `domains/response/clarification.py` | ✅ Moved |
| **Context memory** | `context_memory/context_memory.py` | `domains/conversation/context_memory.py` | ✅ Moved |
| **Response generation** | `response/response.py` | `domains/response/response.py` | ✅ Moved |
| **Feedback/telemetry** | `feedback/feedback.py` | `domains/response/feedback.py` | ✅ Moved |
| **State lifecycle** | `state_lifecycle/state_lifecycle.py` | `domains/conversation/state_lifecycle.py` | ✅ Moved |
| **User identity** | `user_check/user_check.py` | `domains/conversation/user_identity.py` | ✅ Moved |
| **Semantic parser** | `semantic_parser/*.py` | `domains/conversation/semantic_analysis.py` | ✅ Moved |
| **Action inference** | `action_inference/*.py` | `domains/conversation/action_inference.py` | ✅ Moved |
| **Reference resolver** | `reference_resolver/*.py` | `domains/conversation/reference_resolution.py` | ✅ Moved |
| **Context filter** | `context_filter/context_filter.py` | `domains/conversation/context_filter.py` | ✅ Moved |
| **Enrichment** | `enrichment/enrichment.py` | `domains/response/enrichment.py` | ✅ Moved |
| **Extraction** | `extraction/*.py` (8+ files) | `domains/nlu/` (FACADE) → Still in `graph/nodes/extraction/` | ⚠️ Facade only |
| **Normalization** | `normalization/*.py` (8 files) | `domains/nlu/` (FACADE) → Still in `graph/nodes/normalization/` | ⚠️ Facade only |
| **Search orchestration** | `search/*.py` (14+ files, 154K+ lines) | `domains/search/` (FACADE) → Still in `graph/nodes/search/` | ⚠️ Facade only |

### Legacy Shim Pattern

For modules that were **physically moved** to `domains/`, the original `graph/nodes/*/` directories now contain **shims** that re-export from domains:

```python
# graph/nodes/turn_utils/__init__.py
"""
SHIM: This module re-exports from domains/conversation.
Implementation moved to: backend/domains/conversation/turn_classification.py
"""
from domains.conversation import (
    classify_turn_structural,
    classify_turn_with_fallback,
    is_refinement,
    is_new_search,
    # ... etc
)
```

This pattern ensures backward compatibility—any code importing from `graph.nodes.turn_utils` continues to work.

---

## 3. New nodes_v3 Responsibilities

The `graph/nodes_v3/` directory contains 7 **thin orchestration nodes** that replaced the original 16 nodes. Each node:
- Contains minimal logic (orchestration only)
- Delegates to domain functions for actual work
- Handles error recovery and metrics
- Documents which old modules it replaces

### 3.1 `ingest_and_prepare.py`

**Purpose:** Entry point—user identification and state initialization.

**Replaces:**
- `graph/nodes/user_check/` → User identity checking
- `graph/nodes/state_lifecycle/` → Turn-scoped state clearing

**Delegates to:**
- `domains/conversation.check_user_status()` - Check if returning user, load profile
- `domains/conversation.clear_turn_state()` - Clear turn-scoped fields

**LLM calls:** None

---

### 3.2 `extract_and_normalize.py`

**Purpose:** Extract intent/entities from user message, normalize via ontology, update search context.

**Replaces:**
- `graph/nodes/extraction/` → LLM-based entity extraction
- `graph/nodes/normalization/` → Ontology-based normalization
- `graph/nodes/context_memory/` → Context updates

**Delegates to:**
- `domains/nlu.extract_with_gemini()` - LLM extraction (FACADE → `graph/nodes/extraction/`)
- `domains/nlu.normalize_fields()` - Ontology normalization (FACADE → `graph/nodes/normalization/`)
- `domains/conversation.update_context_memory()` - Context management

**LLM calls:** Gemini Flash (for extraction)

---

### 3.3 `decide_route.py`

**Purpose:** Determine next action based on turn classification and conversation context.

**Replaces:**
- `graph/nodes/semantic_parser/` → Semantic pattern analysis
- `graph/nodes/action_inference/` → Trajectory-based action prediction
- `graph/nodes/reference_resolver/` → Company reference resolution
- `graph/nodes/hybrid_routing/` → Multi-factor routing decision

**Delegates to:**
- `domains/conversation.analyze_semantic_context()` - Pattern matching (no LLM)
- `domains/conversation.infer_action_from_trajectory()` - History-based inference
- `domains/conversation.resolve_references()` - "the second one" resolution
- `domains/conversation.hybrid_intelligent_routing()` - Final routing decision

**LLM calls:** Optional Gemini Flash fallback (~5% of cases for ambiguous turns)

---

### 3.4 `execute_search.py`

**Purpose:** Execute multi-strategy search cascade and update shown companies.

**Replaces:**
- `graph/nodes/search/` → Full search subsystem
- `graph/nodes/search/post_context.py` → Post-search context updates

**Delegates to:**
- `domains/search.search_companies_supabase()` - Multi-strategy search (FACADE → `graph/nodes/search/`)
- `domains/search.update_search_context_after_search()` - Context updates

**LLM calls:** Gemini Flash (grounded search fallback)

**Note:** Search is the largest subsystem and is NOT physically moved. `domains/search/` is a thin facade.

---

### 3.5 `filter_context.py`

**Purpose:** Filter existing shown_companies for refinement turns (e.g., "only remote ones").

**Replaces:**
- `graph/nodes/context_filter/` → Result filtering

**Delegates to:**
- `domains/conversation.filter_shown_companies()` - Apply filters to existing results

**LLM calls:** None

---

### 3.6 `clarify_user.py`

**Purpose:** Generate clarification questions when intent is unclear.

**Replaces:**
- `graph/nodes/clarification/` → Clarification generation

**Delegates to:**
- `domains/response.generate_clarification()` - Generate clarification message

**LLM calls:** Gemini Flash

---

### 3.7 `generate_response.py`

**Purpose:** Generate natural language response, panel data, and collect telemetry.

**Replaces:**
- `graph/nodes/enrichment/` → Result enrichment with match reasons
- `graph/nodes/response/` → Response text generation
- `graph/nodes/feedback/` → Telemetry collection

**Delegates to:**
- `domains/response.enrich_results()` - Add match reasons to companies
- `domains/response.generate_contextual_response()` - Generate response text
- `domains/response.process_feedback()` - Collect metrics

**LLM calls:** Gemini Flash (for response generation)

---

## 4. Why domains/search and domains/nlu Are Empty

### 4.1 domains/search/ — Facade Only

**Current state:** Contains only `__init__.py` (851 bytes)

**Contents of `domains/search/__init__.py`:**
```python
"""
Search Domain - FACADE ONLY

This is a thin facade that re-exports search entrypoints from their existing location.
The search implementation is NOT moved in this refactor per the plan.

Search is the largest and highest-risk subsystem. Moving it would create
compounding risk with the node/domain restructure.

Future work (separate project):
- Physically move search implementation here
- Put legacy.py behind interface and feature flag
"""

from graph.nodes.search import search_companies_supabase
from graph.nodes.search.post_context import update_search_context_after_search

__all__ = ["search_companies_supabase", "update_search_context_after_search"]
```

**Where search logic actually lives:**
```
graph/nodes/search/
├── __init__.py       (12KB - orchestrator)
├── legacy.py         (154KB - main search implementation)
├── companies.py      (6KB - company data handling)
├── config.py         (6KB - search configuration)
├── events.py         (6KB - event handling)
├── post_context.py   (3KB - post-search context updates)
├── scoring.py        (11KB - relevance scoring)
├── utils.py          (11KB - search utilities)
├── processing/       (result processing)
├── ranking/          (result ranking)
└── strategies/       (search strategies: exact, fuzzy, semantic, grounded)
```

**Why not moved:**
- Search is ~200KB+ of code across 14+ files
- Highest-risk subsystem (core functionality)
- Moving would create compounding risk with the node/domain restructure
- Planned as a separate future project with feature flags

---

### 4.2 domains/nlu/ — Facade Only

**Current state:** Contains only `__init__.py` (803 bytes)

**Contents of `domains/nlu/__init__.py`:**
```python
"""
NLU Domain - Natural Language Understanding

FACADE: Re-exports from graph/nodes/* (implementations not moved).

Like the Search domain, NLU stays in place due to complexity.
The extraction and normalization modules have deep internal
dependencies that make physical migration risky.

Contains:
- Extraction (graph/nodes/extraction/)
- Normalization (graph/nodes/normalization/)
"""

from graph.nodes.extraction import extract_with_gemini
from graph.nodes.normalization import normalize_fields

__all__ = ["extract_with_gemini", "normalize_fields"]
```

**Where NLU logic actually lives:**
```
graph/nodes/extraction/           (~8000 lines total)
├── __init__.py
├── extraction.py                 (main orchestrator)
├── extraction_predetect.py       (acronym/ontology pre-detection)
├── extraction_context.py         (context management)
├── extraction_llm.py             (LLM interaction)
├── extraction_validate.py        (validation)
├── extraction_postprocess.py     (post-processing)
├── extraction_dimensions.py      (10-dimension analysis)
├── sanitize.py                   (field sanitization)
└── types.py                      (type definitions)

graph/nodes/normalization/        (~2400 lines total)
├── __init__.py
├── normalization.py              (main orchestrator)
├── normalization_types.py        (constants)
├── normalization_cached.py       (cached lookups)
├── normalization_strategies.py   (strategy application)
├── normalization_llm.py          (LLM-assisted normalization)
├── normalization_enrichment.py   (cross-industry enrichment)
└── normalization_completion.py   (phase 2 completion)
```

**Why not moved:**
- Deep internal dependencies between extraction/normalization files
- Complex LLM prompt engineering that shouldn't be disrupted
- Physical migration is risky without comprehensive test coverage
- Facade pattern provides the interface abstraction now; physical move can happen later

---

### 4.3 Transitional State Summary

The project is in a **deliberate transitional state**:

| Domain | Status | Implementation Location |
|--------|--------|------------------------|
| `domains/conversation/` | ✅ Full implementations | Files moved from `graph/nodes/` |
| `domains/response/` | ✅ Full implementations | Files moved from `graph/nodes/` |
| `domains/nlu/` | ⚠️ Facade only | Still in `graph/nodes/extraction/` and `graph/nodes/normalization/` |
| `domains/search/` | ⚠️ Facade only | Still in `graph/nodes/search/` |

The facade pattern was chosen to:
1. Provide a clean import interface (`from domains.nlu import extract_with_gemini`)
2. Allow incremental migration without breaking changes
3. Reduce risk by not moving the largest subsystems during the node consolidation

---

## 5. Practical Impact for Future Changes

### Turn Classification

**Where to edit:** `domains/conversation/turn_classification.py`

- Change turn type detection logic
- Modify refinement vs new search classification
- Add new turn types

```python
from domains.conversation import classify_turn_structural, is_refinement
```

---

### Routing Thresholds

**Where to edit:** `core/routing_config.py`

- Change clarification confidence minimum (`CLARIFICATION_CONFIDENCE_MIN`)
- Adjust search intent confidence threshold
- Modify routing score multipliers

```python
from core.routing_config import (
    CLARIFICATION_CONFIDENCE_MIN,  # Default: 0.4
    SEARCH_INTENT_CONFIDENCE_THRESHOLD,  # Default: 0.5
)
```

---

### Routing Logic

**Where to edit:** `domains/conversation/routing.py`

- Change how multiple factors are combined
- Modify routing decision tree
- Add new routing paths

```python
from domains.conversation import hybrid_intelligent_routing
```

---

### Clarification Wording

**Where to edit:** `domains/response/clarification.py`

- Change clarification message templates
- Modify when clarification is triggered
- Add new clarification scenarios

```python
from domains.response import generate_clarification, should_request_clarification
```

---

### Response Generation

**Where to edit:** `domains/response/response.py`

- Change response templates and formatting
- Modify how context influences responses
- Add new response types

```python
from domains.response import generate_contextual_response
```

---

### Search Scoring

**Where to edit:** `graph/nodes/search/scoring.py` (legacy location)

- Modify relevance scoring algorithms
- Change how results are ranked
- Adjust match thresholds

```python
# Import via facade
from domains.search import search_companies_supabase

# Or directly from legacy (not recommended for new code)
from graph.nodes.search.scoring import calculate_relevance_score
```

---

### Extraction Logic

**Where to edit:** `graph/nodes/extraction/` (legacy location)

- Change entity extraction prompts
- Modify intent classification
- Add new extraction fields

```python
# Import via facade (recommended)
from domains.nlu import extract_with_gemini

# Or directly from legacy
from graph.nodes.extraction.extraction import extract_with_gemini
```

---

### Search Context Management

**Where to edit:** `core/search_context.py`

- Change how search parameters are stored
- Modify context persistence logic
- Add new context fields

```python
from core.search_context import SearchContext, get_search_context, set_search_context
```

---

## 6. Import Boundary Rules

The refactor establishes clear import boundaries enforced by `tests/invariants/test_import_boundaries.py`:

### nodes_v3 Can Import From:
- `domains.*` - Business logic
- `core.*` - Infrastructure
- `services.*` - External services
- `graph.state` - State definitions
- `models.*` - Data models
- `middleware.*` - Error handling
- `langchain_core.*` - LangChain types
- Standard library

### nodes_v3 Cannot Import From:
- `graph.nodes.*` - Must go through domains
- Relative imports (could bypass boundaries)

### domains Cannot Import From:
- `graph.nodes_v3.*` - Would create circular dependency

---

## 7. File Size Reference

### Largest Domain Files (Fully Migrated):
```
domains/conversation/
├── turn_classification.py    66,273 bytes
├── context_memory.py         61,136 bytes
├── routing.py                46,270 bytes
├── semantic_analysis.py      42,495 bytes
├── action_inference.py       28,064 bytes
├── reference_resolution.py   19,686 bytes
├── context_filter.py         12,669 bytes
├── user_identity.py           6,847 bytes
└── state_lifecycle.py         3,845 bytes

domains/response/
├── response.py               67,824 bytes
├── enrichment.py             41,121 bytes
├── clarification.py          13,596 bytes
└── feedback.py               12,926 bytes
```

### Largest Legacy Files (Not Moved):
```
graph/nodes/search/legacy.py     154,266 bytes
graph/nodes/extraction/*.py      ~8,000 lines
graph/nodes/normalization/*.py   ~2,400 lines
```

---

## 8. Summary

The refactor achieved:

1. **Node reduction:** 16 nodes → 7 composite nodes
2. **Clear separation:** Orchestration (nodes_v3) vs Business logic (domains) vs Infrastructure (core)
3. **Backward compatibility:** Legacy import paths still work via shims
4. **Risk management:** Largest subsystems (search, NLU) use facade pattern, not physical move
5. **Import boundaries:** Enforced via invariant tests

The project is in a **transitional state** where:
- `domains/conversation/` and `domains/response/` have full implementations
- `domains/nlu/` and `domains/search/` are facades pointing to legacy code
- Future work will physically migrate NLU and search when resources allow
