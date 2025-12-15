# Code Integrity Rules

**Version:** 1.0
**Last Updated:** 2024-12-15
**Applies To:** Backend (graph/, domains/, core/, services/)

These rules encode the architectural contracts for the Career Advisor Bot backend. Violations should be caught by invariant tests in `backend/tests/invariants/`.

---

## Rule 1: Turn Classification Single Source of Truth

**Location:** `domains/conversation/turn_classification.py`

**Rule:** All turn classification logic lives in this single module. Routing and nodes must not implement their own ad-hoc turn classification.

**Rationale:** Turn classification determines whether a query is a new search, refinement, continuation, clarification, etc. Having multiple implementations leads to inconsistent behavior and bugs.

**What This Means:**
- `nodes_v3/` wrappers call turn classification functions, they don't implement classification logic
- `domains/conversation/routing.py` reads classification results, it doesn't re-classify
- No pattern matching for turn types in `workflow_v3.py` or other nodes

**Enforced By:** `tests/invariants/test_turn_classification_regression.py`

---

## Rule 2: State Schema Centralization

**Location:** `graph/state.py`

**Rule:** All conversation state fields must be defined in `ConversationState`. No node or domain may stash extra data in state that isn't declared there.

**Rationale:** Undeclared fields lead to:
- Silent data loss during checkpointing
- Debugging nightmares (where did this field come from?)
- State schema drift between nodes

**What This Means:**
- Adding a new state field requires updating `graph/state.py`
- Nodes cannot add ad-hoc keys to the state dict
- State fields have documented ownership (which node writes them)

**Enforced By:** `tests/invariants/test_state_schema_contract.py`

---

## Rule 3: JSON-Safe State

**Location:** `graph/state.py`

**Rule:** `ConversationState` must remain JSON-serializable using only builtin types. No Enums, custom objects, or non-serializable types.

**Rationale:** LangGraph's checkpointer serializes state to SQLite/Postgres. Non-JSON types cause:
- Checkpoint failures
- State corruption
- Difficult-to-debug runtime errors

**What This Means:**
- Use `str` instead of `Enum` for categorical values
- Use `dict` instead of custom dataclasses in state
- Use `list` instead of custom collection types
- `SearchContext` is a dataclass but is stored as dict in state

**Enforced By:** `tests/invariants/test_state_json_safety.py`

---

## Rule 4: SearchContext as Canonical Search Parameter Store

**Location:** `core/search_context.py`

**Rule:** All search-relevant filters must live in `SearchContext`. `nodes_v3` and `domains` must not keep parallel search parameter copies.

**Rationale:** Before this rule, search parameters were scattered across:
- `extracted_fields`
- `normalized_fields`
- `conversation_context`
- `profile`
- Various node-local dicts

This caused context loss bugs in multi-turn conversations.

**What This Means:**
- Search parameters flow: extraction → normalization → `SearchContext`
- Refinement queries update `SearchContext`, not create new parallel structures
- All search strategies read from `SearchContext`

**Enforced By:** `tests/invariants/test_multiturn_regression.py`

---

## Rule 5: Workflow Changes Require Tests

**Rule:** Any modification to `workflow_v3.py` or `nodes_v3/*` must add or update an invariant, regression, or e2e golden smoke test.

**Rationale:** The workflow is the critical path for all user interactions. Untested changes risk:
- Breaking multi-turn flows
- Introducing routing bugs
- Corrupting state

**What This Means:**
- New nodes require at least one test covering their execution path
- Routing changes require tests showing correct path selection
- State mutations require tests verifying correct field updates

**Enforced By:** Code review process (not automated)

---

## Rule 6: Import Boundaries

**Rule:** Strict layering of imports between architectural layers.

### Allowed Imports

| Layer | Can Import From |
|-------|-----------------|
| `workflow_v3.py` | `nodes_v3/`, `core/`, `graph/state.py` |
| `nodes_v3/` | `domains/`, `core/`, `services/`, `graph/state.py` |
| `domains/` | `core/`, `services/`, `utils/` |
| `core/` | Standard library, external packages only |

### Forbidden Imports

| Layer | Cannot Import From |
|-------|-------------------|
| `workflow_v3.py` | `domains/` directly, `graph/nodes/` (old structure) |
| `nodes_v3/` | `graph/nodes/` (old structure) |
| `domains/` | `graph/` anything, LangGraph |

**Rationale:** Clean architecture requires dependencies to point inward. Violations lead to:
- Circular dependencies
- Tight coupling to LangGraph framework
- Untestable domain logic

**What This Means:**
- New code should use `domains.nlu` and `domains.search` facades
- Legacy `graph/nodes/` imports are for backward compatibility only
- Domain functions must be framework-agnostic

**Enforced By:** `tests/invariants/test_import_boundaries.py`

---

## Quick Reference

| Rule | One-Liner | Test File |
|------|-----------|-----------|
| 1 | Turn classification only in `domains/conversation/turn_classification.py` | `test_turn_classification_regression.py` |
| 2 | All state fields declared in `graph/state.py` | `test_state_schema_contract.py` |
| 3 | State must be JSON-serializable | `test_state_json_safety.py` |
| 4 | Search params only in `SearchContext` | `test_multiturn_regression.py` |
| 5 | Workflow changes need tests | Code review |
| 6 | Strict import boundaries | `test_import_boundaries.py` |

---

## Adding New Rules

When adding a new architectural rule:

1. Document it in this file with:
   - Location (which files/modules it applies to)
   - Rule statement (what must/must not happen)
   - Rationale (why this rule exists)
   - What it means in practice
   - How it's enforced

2. Create or update an invariant test in `tests/invariants/`

3. Update the test's docstring to reference this rule:
   ```python
   """
   Enforces Rule X from CODE_INTEGRITY_RULES.md: [rule description]
   """
   ```

4. Link the rule from `CLAUDE.md` if it affects daily development

---

## Violation Handling

When an invariant test fails:

1. **Do not bypass the test** - The rule exists for a reason
2. **Understand why** - Read the rule's rationale
3. **Fix at the source** - Don't work around, fix the violation
4. **If the rule is wrong** - Discuss and update the rule + test together

---

*These rules are enforced by automated tests. See `backend/tests/invariants/` for implementations.*
