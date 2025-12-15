# Architecture Status and Test Strategy

**Version:** 1.0
**Last Updated:** 2024-12-15
**Architecture Version:** v3.1 (Hexagonal Architecture - Domain Separation)

This document tracks the current state of architectural guarantees, test coverage, and known gaps.

---

## Current Architecture Summary

```
┌─────────────────────────────────────────────────────────────────┐
│  WORKFLOW LAYER: graph/workflow_v3.py                           │
│  (LangGraph StateGraph, 7 composite nodes)                      │
└───────────────────────────────┬─────────────────────────────────┘
                                │
┌───────────────────────────────▼─────────────────────────────────┐
│  ORCHESTRATION LAYER: graph/nodes_v3/                           │
│  (7 thin wrappers: read state → call domain → write state)     │
└───────────────────────────────┬─────────────────────────────────┘
                                │
┌───────────────────────────────▼─────────────────────────────────┐
│  DOMAIN LAYER: domains/                                          │
│  (Pure business logic, framework-agnostic)                       │
│  • conversation/ - context, turn classification, routing        │
│  • response/ - generation, feedback, enrichment, clarification  │
│  • nlu/ - extraction, normalization (facade)                    │
│  • search/ - search strategies (facade)                         │
└───────────────────────────────┬─────────────────────────────────┘
                                │
┌───────────────────────────────▼─────────────────────────────────┐
│  CORE LAYER: core/                                               │
│  (Shared data structures, configuration, infrastructure)        │
│  • search_context.py - SearchContext dataclass                  │
│  • routing_config.py - Routing thresholds                       │
│  • ontology_cache.py - Domain ontology                          │
│  • llm.py - Gemini client                                       │
└─────────────────────────────────────────────────────────────────┘
```

---

## Current Guarantees vs Gaps

### What We Are Safe On (Tested)

| Guarantee | Test File | What It Protects |
|-----------|-----------|------------------|
| **State JSON Safety** | `test_state_json_safety.py` | All ConversationState values are JSON-serializable; no Enums or custom objects |
| **State Schema Shape** | `test_state_schema_contract.py` | All state fields declared in graph/state.py; no hidden fields |
| **Turn Classification Stability** | `test_turn_classification_regression.py` | Deterministic classification for known patterns (new_search, refinement, etc.) |
| **Multi-Turn Context Preservation** | `test_multiturn_regression.py` | SearchContext preserved across turns; refinements don't lose context |
| **Routing Helper Signatures** | `test_routing_helpers_signatures.py` | Public routing functions maintain stable signatures |
| **Clarification Boundary** | `test_clarification_boundary.py` | Threshold-based routing between clarify vs search |
| **Import Boundaries** | `test_import_boundaries.py` | nodes_v3 imports only from allowed modules; domains don't import graph |

### What We Are NOT Yet Safe On (Gaps)

| Gap | Risk Level | Impact | Mitigation Path |
|-----|------------|--------|-----------------|
| **Full Search Parameter Space** | Medium | Rare filters (salary edge cases, niche locations) may behave unexpectedly | Add parameterized tests for edge cases |
| **LLM Wording Variations** | Low | Gemini updates may change extraction/response quality | Monitor outputs, add regression tests when issues found |
| **Search Scoring Nuances** | Medium | `graph/nodes/search/scoring.py` complexity not fully tested | Add unit tests for scoring edge cases |
| **Profile vs SearchContext Conflicts** | Medium | Industry in profile vs industry in search_context may conflict | Add invariant test for conflict detection |
| **Long Conversation Context** | Low | Very long conversations (10+ turns) not regression tested | Add golden smoke test with 10-turn flow |
| **Concurrent Request Handling** | Low | Race conditions in shared state not tested | Add concurrent access tests |
| **Error Recovery Paths** | Medium | Workflow error handling not fully covered | Add tests for error scenarios |

---

## Test Strategy by Layer

### Layer 1: Invariant Tests (Must Pass)

**Location:** `backend/tests/invariants/`

**Purpose:** Guard architectural contracts. These tests MUST pass on every commit.

| Test | Rule Enforced | Failure Impact |
|------|---------------|----------------|
| `test_state_json_safety.py` | Rule 3 | Checkpoint corruption |
| `test_state_schema_contract.py` | Rule 2 | State drift, hidden fields |
| `test_turn_classification_regression.py` | Rule 1 | Wrong routing decisions |
| `test_multiturn_regression.py` | Rule 4 | Context loss in conversations |
| `test_routing_helpers_signatures.py` | Rule 5 | Runtime errors in routing |
| `test_clarification_boundary.py` | Rules 1, 5 | Wrong clarify vs search decisions |
| `test_import_boundaries.py` | Rule 6 | Architecture re-coupling |

### Layer 2: Unit Tests

**Location:** `backend/tests/unit/`

**Purpose:** Test individual functions in isolation.

| Module | Coverage Status | Priority |
|--------|-----------------|----------|
| `services/career_intelligence_service.py` | ✅ 21 tests passing | High |
| `services/company_display_service.py` | Partial | Medium |
| `domains/conversation/turn_classification.py` | Via invariant tests | High |
| `domains/response/clarification.py` | Minimal | Medium |
| `core/ontology_cache.py` | Partial | Low |

### Layer 3: E2E Golden Smoke Tests

**Location:** `backend/tests/e2e/test_golden_smoke_flows_v3.py` (to be created)

**Purpose:** Validate real user flows through the complete system.

**Planned Flows:**

1. **Fintech Europe → Refinement → Clarification → Drill-down**
   - Validates: new_search, refinement (filter_context path), clarification trigger

2. **Fintech Utrecht → Visa + Salary → Enrichment**
   - Validates: SearchContext accumulation, preference handling, enrichment

3. **Ambiguous → Clarification → Specific Search → Filter**
   - Validates: Ambiguity detection, clarification flow, subsequent search

4. **Topic Switch: AI → Climate Tech**
   - Validates: Topic switch detection, SearchContext reset

---

## Invariant Test to Rule Mapping

| Invariant Test | Rules Enforced | Implementation Locations |
|----------------|----------------|-------------------------|
| `test_state_json_safety.py` | Rule 3 | `graph/state.py` |
| `test_state_schema_contract.py` | Rule 2 | `graph/state.py` |
| `test_turn_classification_regression.py` | Rule 1 | `domains/conversation/turn_classification.py` |
| `test_multiturn_regression.py` | Rule 4 | `core/search_context.py`, `domains/conversation/context_memory.py` |
| `test_routing_helpers_signatures.py` | Rule 5 | `domains/conversation/routing.py` |
| `test_clarification_boundary.py` | Rules 1, 5 | `domains/conversation/turn_classification.py`, `core/routing_config.py` |
| `test_import_boundaries.py` | Rule 6 | `graph/nodes_v3/`, `domains/` |

---

## Maintainability Change Examples

### Example A: Tighten Clarify vs Search Condition

**Change:** Adjust when ambiguous queries go to clarify_user instead of execute_search.

**Files to Touch:**
1. `domains/conversation/turn_classification.py` - Tweak ambiguity thresholds
2. `core/routing_config.py` - Adjust constants (e.g., `CLARIFICATION_CONFIDENCE_MIN`)
3. `domains/conversation/routing.py` - Update route decision logic

**Tests That Will Catch Regressions:**
- `test_turn_classification_regression.py` - Will fail if classification changes unexpectedly
- `test_clarification_boundary.py` - Will catch boundary shifts
- `test_multiturn_regression.py` - Will catch mis-routes in known flows

**Pain Level:** ~3-4 files, all in domains + core; workflow_v3 and nodes_v3 stay untouched.

### Example B: Change Clarification Wording

**Change:** Update the phrasing of clarification messages.

**Files to Touch:**
1. `domains/response/clarification.py` - Only this file

**Tests:**
- Rely on structural assertions, not exact strings
- Golden smoke tests assert "response type is clarification" not full text

**Pain Level:** 1 file, very local change.

---

## Running Tests

```bash
# Activate virtual environment
cd backend
source venv/bin/activate

# Run all invariant tests (MUST pass)
pytest tests/invariants/ -v

# Run unit tests
pytest tests/unit/ -v

# Run with coverage
pytest tests/ -v --cov=. --cov-report=html

# Run specific test file
pytest tests/invariants/test_turn_classification_regression.py -v
```

---

## Adding New Tests

When adding new functionality:

1. **Identify which rules apply** (see `docs/CODE_INTEGRITY_RULES.md`)
2. **Add invariant test if rule is affected**
3. **Update test docstring** to reference the rule
4. **Add to this document** under "Current Guarantees"

When finding a bug:

1. **Write a failing test first** that reproduces the bug
2. **Fix the bug**
3. **Verify test passes**
4. **Consider if it should be an invariant test**

---

## References

- `docs/CODE_INTEGRITY_RULES.md` - The 6 architectural rules
- `docs/SYSTEM_OVERVIEW.md` - Architecture overview with layer diagrams
- `docs/MAINTAINABILITY_SPOTCHECK.md` - Complexity analysis report
- `ARCHITECTURE.md` - Detailed architecture documentation

---

*Last updated: 2024-12-15*
