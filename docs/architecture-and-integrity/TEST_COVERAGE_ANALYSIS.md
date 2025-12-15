# Test Coverage Analysis

**Generated**: 2025-12-15
**Scope**: `tests/invariants/`, `tests/unit/`

---

## 1. Invariant Tests Summary

### test_state_json_safety.py
**Purpose**: Ensures all state values are JSON-serializable for LangGraph checkpointing.

| What's Locked Down | Status |
|-------------------|--------|
| State after search is JSON-safe | ✅ SAFE |
| State after refinement is JSON-safe | ✅ SAFE |
| No Enum values in state | ✅ SAFE |
| No non-string dict keys | ✅ SAFE |
| ActionType converted to string | ✅ SAFE |
| ConversationPhase converted to string | ✅ SAFE |

**NOT Covered**:
- State after clarification flow
- State after profile share
- Deep nested objects in enriched_results

---

### test_state_schema_contract.py
**Purpose**: Ensures all state fields are declared in ConversationState TypedDict.

| What's Locked Down | Status |
|-------------------|--------|
| All v2.14 required fields declared | ✅ SAFE |
| workflow_v3.py only writes to declared fields | ✅ SAFE |
| extraction node field ownership | ✅ SAFE |
| action_inference node field ownership | ✅ SAFE |
| State field types are valid | ✅ SAFE |
| Single sources of truth documented | ✅ SAFE |

**NOT Covered**:
- All 15 implementation modules (only workflow_v3.py and 2 nodes checked)
- Dynamic field additions at runtime
- context_memory node field ownership
- search node field ownership

---

### test_routing_helpers_signatures.py
**Purpose**: Ensures routing helpers have explicit state parameters (no closure capture).

| What's Locked Down | Status |
|-------------------|--------|
| `_perform_hybrid_analysis` has state param | ✅ SAFE |
| `_perform_enhanced_analysis` has state param | ✅ SAFE |
| `_analyze_turn_classification_factor` has state param | ✅ SAFE |
| `_validate_decision` has state param | ✅ SAFE |
| `_apply_hybrid_decision` has state param | ✅ SAFE |
| No free variable 'state' capture | ✅ SAFE |
| Helpers run with minimal state | ✅ SAFE |

**NOT Covered**:
- Helpers in other routing modules (semantic_parser, action_inference)
- New helper functions added after test creation

---

### test_turn_classification_regression.py
**Purpose**: Ensures turn_utils.py correctly classifies turn types.

| What's Locked Down | Status |
|-------------------|--------|
| First search → `new_search` | ✅ SAFE |
| Industry change → `new_search` | ✅ SAFE |
| Topic change → `new_search` | ✅ SAFE |
| "Which ones in X" → `refinement` | ✅ SAFE |
| "Only the remote ones" → `refinement` | ✅ SAFE |
| "Just startups" → `refinement` | ✅ SAFE |
| "Filter to" → `refinement` | ✅ SAFE |
| "Out of these" → `refinement` with `preserve_shown=True` | ✅ SAFE |
| "Show me more" → `continuation` | ✅ SAFE |
| "Tell me more about first" → `continuation` | ✅ SAFE |
| Short answer to clarification → `clarification_answer` | ✅ SAFE |
| Sharing experience → `profile_share` | ✅ SAFE |
| "Hello/Hi/Thanks" → `greeting` | ✅ SAFE |
| Helper functions (is_refinement, etc.) | ✅ SAFE |

**Preserve Flag Invariants**:
| Rule | Status |
|------|--------|
| `new_search` → `preserve_context=False, preserve_shown=False` | ✅ ENFORCED |
| `refinement` → `preserve_context=True` | ✅ ENFORCED |
| `continuation` → `preserve_context=True, preserve_shown=True` | ✅ ENFORCED |

**NOT Covered**:
- Specific industries (healthcare, AI, climate tech)
- Specific locations (Berlin, London, Paris)
- Edge cases: "I changed my mind" patterns
- Multi-field refinements ("remote startups in Berlin")
- Ambiguous queries that could be either refinement or new_search
- LLM fallback path (only structural path tested)

---

### test_multiturn_regression.py
**Purpose**: End-to-end 5-turn golden path conversation validation.

| What's Locked Down | Status |
|-------------------|--------|
| Turn 1: Search → `new_search`, sets SearchContext | ✅ SAFE |
| Turn 2: Filter by location → `refinement`, subset IDs | ✅ SAFE |
| Turn 3: Positional reference → `continuation`, resolves to company | ✅ SAFE |
| Turn 4: Remote filter → `refinement`, preserves context | ✅ SAFE |
| Turn 5: New topic → `new_search`, doesn't preserve | ✅ SAFE |
| SearchContext accumulates on refinement | ✅ SAFE |
| shown_companies filtered (not replaced) on refinement | ✅ SAFE |
| Refinement routes to context_filter (not search) | ✅ SAFE |
| New search routes to search node | ✅ SAFE |
| "First one" resolves to shown_companies[0] | ✅ SAFE |

**NOT Covered**:
- 10+ turn conversations
- Clarification → answer → search flow
- Profile share mid-conversation
- Error recovery scenarios
- Empty search results handling
- Visa/salary preference refinements

---

## 2. Unit Tests Summary

### test_turn_utils_contract.py
- Tests turn_utils public API contract
- Tests helper function signatures

### test_turn_utils_ambiguity.py
- Tests ambiguous query detection
- Tests edge cases in classification

### test_turn_utils_fallback.py
- Tests LLM fallback behavior
- Tests timeout handling

### test_industry_change.py
- Tests specific industry change scenarios

---

## 3. Coverage Matrix

| Behavior | Invariant Test | Unit Test | E2E Test |
|----------|---------------|-----------|----------|
| JSON state safety | ✅ | - | - |
| Schema contract | ✅ | - | - |
| Routing signatures | ✅ | - | - |
| Turn classification | ✅ | ✅ | - |
| Multi-turn flow | ✅ | - | ✅ |
| Positional reference | ✅ | - | ✅ |
| Clarification flow | ❌ | ❌ | ❌ |
| Profile share flow | ❌ | ✅ partial | ❌ |
| Visa/salary refinement | ❌ | ❌ | ❌ |
| Error handling | ❌ | ❌ | ❌ |

---

## 4. What's Safe vs Not Safe

### ✅ WE ARE SAFE ON:
1. **State JSON safety** - Enums converted, keys are strings
2. **State schema contract** - All fields declared in TypedDict
3. **Routing helper signatures** - No closure capture bugs
4. **Turn classification logic** - 6 turn types correctly identified
5. **Preserve flag semantics** - new_search clears, refinement preserves
6. **5-turn golden path** - Core conversation flow works
7. **Positional resolution** - "first one" resolves correctly
8. **Routing decisions** - refinement → filter, new_search → search

### ❌ WE ARE NOT YET SAFE ON:
1. **Clarification flow** - No tests for bot question → user answer → search
2. **Visa/salary preferences** - No refinement tests for these filters
3. **Specific industries** - Tests use generic "fintech", not healthcare/AI/climate
4. **Specific locations** - Tests use generic "London", not Utrecht/Rotterdam
5. **Error recovery** - No tests for workflow errors
6. **Empty results** - No tests for "no companies found" handling
7. **10+ turn conversations** - Only 5 turns tested
8. **All node field ownership** - Only 2 of 15 nodes checked
9. **LLM fallback path** - Only structural classification tested
10. **Multi-field refinements** - "remote startups in Berlin" not tested

---

## 5. Recommended Test Additions

### High Priority (Address Gaps):
1. **test_clarification_flow.py** - Bot asks → user answers → search executes
2. **test_preference_refinements.py** - Visa sponsorship, salary ranges
3. **test_empty_results.py** - No matches handling

### Medium Priority:
4. **test_specific_industries.py** - Healthcare, AI, climate tech, semiconductor
5. **test_specific_locations.py** - Utrecht, Rotterdam, Berlin, Paris
6. **test_all_nodes_field_ownership.py** - Expand schema contract test

### Low Priority:
7. **test_long_conversations.py** - 10-15 turn flows
8. **test_error_recovery.py** - Workflow error handling

---

*This analysis identifies gaps for the golden smoke tests in Task 3.*
