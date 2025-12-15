# Code Integrity Rules

**Version**: 1.0
**Last Updated**: 2025-12-15

These rules are the architectural contracts that maintain system integrity.
Violations of these rules have historically caused production bugs.

---

## Rule 1: Single Source of Truth for Turn Classification

**turn_utils.py is the ONLY authoritative source for turn classification.**

```
Location: backend/graph/nodes/turn_utils/turn_utils.py
Function: classify_turn_structural()
```

### What This Means:
- Routing nodes (hybrid_routing, semantic_parser, action_inference) CONSUME turn classification
- They do NOT re-implement classification logic
- They read from `extraction_metadata["turn_classification"]`

### Enforced By:
- `tests/invariants/test_turn_classification_regression.py`
- `tests/invariants/test_routing_helpers_signatures.py`

### Historical Bug:
- Routing code that duplicated classification logic caused inconsistent behavior
- Fix: All routing reads from turn_utils output

---

## Rule 2: All State Fields Must Be Declared

**Every state field MUST be declared in graph/state.py ConversationState TypedDict.**

```
Location: backend/graph/state.py
Class: ConversationState
```

### What This Means:
- No "hidden" state fields
- No `state["undeclared_field"] = value` in any node
- All fields are typed and documented

### Enforced By:
- `tests/invariants/test_state_schema_contract.py`
- LangGraph strict mode validates declared fields only

### Historical Bug:
- Undeclared `search_context` field was silently dropped by checkpointer
- Fix: Added field to ConversationState

---

## Rule 3: State Must Remain JSON-Safe

**All state values MUST be JSON-serializable. No Enums, no custom objects.**

```
# BAD - Enum in state
state["action"] = ActionType.SEARCH

# GOOD - String in state
state["action"] = ActionType.SEARCH.value  # "search"
```

### What This Means:
- Dict keys must be strings
- Values must be: str, int, float, bool, None, list, dict
- Enums must be converted to `.value` before storing
- Datetime must be converted to ISO strings

### Enforced By:
- `tests/invariants/test_state_json_safety.py`
- LangGraph checkpointing will fail on non-JSON values

### Historical Bug:
- `ActionType` enum in state caused: `TypeError: keys must be str, not ActionType`
- Fix: Convert enums to strings before storing

---

## Rule 4: Workflow Changes Require Tests

**Any change to workflow_v3.py MUST be accompanied by at least one invariant or regression test.**

### What This Means:
- Adding a node → add test for node's state writes
- Changing routing → add test for routing decision
- Modifying state flow → add test for state preservation

### Test Locations:
- Invariants: `tests/invariants/`
- Regressions: `tests/invariants/test_multiturn_regression.py`
- E2E: `tests/e2e/test_golden_smoke_flows.py`

### Historical Bug:
- Workflow change broke positional reference resolution
- No test caught it until production

---

## Rule 5: SearchContext Is Canonical

**SearchContext (in conversation_context) is the ONLY source for search parameters.**

```
Location: state["conversation_context"]["current_search"]
Also: backend/core/search_context.py (dataclass definition)
```

### What This Means:
- Search node reads from SearchContext, not raw extracted_fields
- Context accumulates across refinement turns
- Context clears on new_search

### Writers:
- `context_memory` node (primary)
- `post_search_context` (updates after search)

### Enforced By:
- `tests/invariants/test_multiturn_regression.py` - accumulation tests

---

## Rule 6: shown_companies Single Source

**`conversation_context["shown_companies"]` is the ONLY source for displayed companies.**

```
Location: state["conversation_context"]["shown_companies"]
```

### What This Means:
- Positional resolution ("the first one") reads from shown_companies
- Refinement filtering operates on shown_companies
- Response generation uses shown_companies for context

### Writers:
- `post_search_context` node (after search)
- `context_filter` node (after filtering)

### Enforced By:
- `tests/invariants/test_multiturn_regression.py` - filtering tests

---

## Rule 7: No Implicit State Capture

**Routing helper functions MUST have explicit `state` parameter. No closure capture.**

```python
# BAD - Implicit capture
def helper():
    return state["field"]  # Where does 'state' come from?

# GOOD - Explicit parameter
def helper(state: ConversationState):
    return state["field"]
```

### Enforced By:
- `tests/invariants/test_routing_helpers_signatures.py`

### Historical Bug:
- `NameError: name 'state' is not defined` in routing helpers
- Fix: Add explicit state parameter to all helpers

---

## Rule 8: Field Ownership

**Each state field has ONE authoritative writer node.**

| Field | Writer Node(s) |
|-------|---------------|
| `raw_extractions` | extraction |
| `extracted_fields` | extraction |
| `extraction_metadata` | extraction |
| `normalized_fields` | normalization |
| `shown_companies` | search, context_filter |
| `routing_decision` | decide_route |
| `response` | response |

### What This Means:
- Don't write to a field from the wrong node
- If multiple nodes need to update, coordinate via documented pattern

---

## Rule 9: Preserve Flags Are Sacred

**Turn classification preserve flags MUST be respected.**

| Turn Type | preserve_context | preserve_shown |
|-----------|-----------------|----------------|
| new_search | FALSE | FALSE |
| refinement | TRUE | TRUE |
| continuation | TRUE | TRUE |

### What This Means:
- `preserve_context=False` → Clear SearchContext
- `preserve_shown=False` → Clear shown_companies
- Nodes that handle state MUST check these flags

### Enforced By:
- `tests/invariants/test_turn_classification_regression.py` - flag assertions

---

## Rule 10: Test References Rules

**Test docstrings MUST reference which rule(s) they enforce.**

```python
def test_state_json_safe():
    """
    Enforces: Rule 3 (State Must Remain JSON-Safe)

    Verifies all state values are JSON-serializable.
    """
```

### Current Test-Rule Mapping:

| Test File | Enforces |
|-----------|----------|
| `test_state_json_safety.py` | Rule 3 |
| `test_state_schema_contract.py` | Rule 2, Rule 8 |
| `test_routing_helpers_signatures.py` | Rule 7 |
| `test_turn_classification_regression.py` | Rule 1, Rule 9 |
| `test_multiturn_regression.py` | Rule 5, Rule 6 |

---

## Quick Reference Card

```
┌────────────────────────────────────────────────────────────────┐
│  CODE INTEGRITY QUICK CHECKS                                   │
├────────────────────────────────────────────────────────────────┤
│  ✓ Is turn classification from turn_utils.py?          Rule 1 │
│  ✓ Is state field declared in ConversationState?       Rule 2 │
│  ✓ Is value JSON-safe? (no Enums, no objects)          Rule 3 │
│  ✓ Do workflow changes have tests?                     Rule 4 │
│  ✓ Are search params from SearchContext?               Rule 5 │
│  ✓ Are companies from shown_companies?                 Rule 6 │
│  ✓ Does helper have explicit state param?              Rule 7 │
│  ✓ Is field written by correct node?                   Rule 8 │
│  ✓ Are preserve flags respected?                       Rule 9 │
│  ✓ Does test reference rules it enforces?              Rule 10│
└────────────────────────────────────────────────────────────────┘
```

---

## Adding New Rules

When adding a new rule:
1. Document the rule in this file
2. Create/update test to enforce it
3. Add test docstring referencing the rule
4. Update Quick Reference Card

---

*These rules are the result of production bugs. Respect them.*
