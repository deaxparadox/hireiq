# Maintainability Spot-Check Report

**Generated**: 2025-12-15
**Scope**: Simulate two small, realistic changes to assess maintainability

---

## Simulated Change A: Tighten Clarification vs Search Decision

**Requirement**: Make the system choose "search" more aggressively for ambiguous queries instead of asking clarification questions.

### Files That Would Need Edits

| File | Lines | Changes Required | Risk |
|------|-------|------------------|------|
| `graph/nodes/hybrid_routing/hybrid_routing.py` | ~25 | Adjust `route_preferences["clarification"]` scoring thresholds at lines 316, 325, 331, 379, 445, 534, 545 | Medium |
| `graph/nodes/extraction/extraction_llm.py` | ~10 | Lower `needs_clarification` threshold in `_analyze_intent_context()` | Medium |
| `graph/nodes/extraction/extraction.py` | ~5 | Adjust confidence threshold at line 1128 | Low |
| `graph/nodes/clarification/clarification.py` | 0 | No changes (logic is downstream) | - |

### Specific Code Locations

**Primary change site: `hybrid_routing.py:316-331`**
```python
# Current (line 316):
route_preferences["clarification"] = confidence * 0.2 if confidence < 0.5 else 0.0

# Change to tighten (example):
route_preferences["clarification"] = confidence * 0.1 if confidence < 0.3 else 0.0
```

**Secondary change site: `hybrid_routing.py:534`**
```python
# Current:
route_preferences["clarification"] = 0.5

# Change to tighten:
route_preferences["clarification"] = 0.3
```

### Test Coverage Assessment

| Test | Would Catch Regression? |
|------|------------------------|
| `test_turn_classification_regression.py` | NO - Tests turn classification, not routing thresholds |
| `test_multiturn_regression.py` | PARTIAL - Tests routing outcomes but not clarification boundary |
| `test_golden_smoke_flows.py::TestGoldenFlow3` | YES - Tests clarification flow explicitly |
| `test_routing_helpers_signatures.py` | NO - Tests signatures only |

**Gap Identified**: No unit test specifically validates the clarification vs search threshold boundary. A new test `test_clarification_threshold.py` would be valuable.

### Estimated Effort

- **Research**: 20 min (trace routing logic)
- **Implementation**: 30 min (adjust thresholds)
- **Testing**: 1 hour (manual verification + new test)
- **Total**: ~2 hours

### Pain Points

1. **Scattered thresholds**: Clarification score is computed in 7+ locations in `hybrid_routing.py`
2. **No central config**: Thresholds are hardcoded, not in a config file
3. **Coupling**: Extraction and routing both contribute to clarification decision

### Recommendation

Before making this change:
1. Create `test_clarification_boundary.py` to lock current behavior
2. Consider extracting thresholds to `config/routing_thresholds.py`

---

## Simulated Change B: Modify Clarification Question Phrasing

**Requirement**: Change how clarification questions are worded to be more conversational.

### Files That Would Need Edits

| File | Lines | Changes Required | Risk |
|------|-------|------------------|------|
| `graph/nodes/clarification/clarification.py` | ~50 | Modify prompt strings in functions: `_generate_new_search_prompt()`, `_generate_general_clarification()`, `generate_contextual_clarification()` | Low |
| `graph/nodes/clarification/clarification.py` | ~10 | Modify `_create_pending_clarifications()` question text | Low |

### Specific Code Locations

**Primary change site: `clarification.py:98-135`**
```python
# Current (line 98):
clarification = f"""I see you're interested in {location}. Would you like to:

1. See **{industry} companies** specifically in {location}
2. See **all types of companies** in {location} (new search)

Just let me know which you prefer, or tell me more about what you're looking for!"""

# Example change (more conversational):
clarification = f"""Got it - {location} sounds interesting! Quick question:

Do you want to focus on {industry} there, or are you open to exploring different industries in {location}?"""
```

**Secondary change site: `clarification.py:262-268`**
```python
# Current general clarifications (array of 3 options)
clarifications = [
    "I'd love to help you find the perfect career opportunity!...",
    "Great! I'm here to help you discover amazing companies...",
    "I'm excited to help you find your next career move!..."
]
```

### Test Coverage Assessment

| Test | Would Catch Regression? |
|------|------------------------|
| `test_turn_classification_regression.py` | NO - Doesn't test response text |
| `test_multiturn_regression.py` | NO - Checks routing, not message content |
| `test_golden_smoke_flows.py` | PARTIAL - Would fail if clarification isn't generated, but doesn't validate text |

**Gap Identified**: No tests validate clarification question content. This is acceptable since:
- Exact wording is not a contract
- Tests should verify behavior, not prose

### Estimated Effort

- **Research**: 10 min (clarification.py is well-structured)
- **Implementation**: 20 min (update strings)
- **Testing**: 15 min (manual verification)
- **Total**: ~45 minutes

### Pain Points

1. **None significant**: All clarification text is in one file (`clarification.py`)
2. **Good separation**: Text generation is separate from routing logic
3. **Clear structure**: Different clarification types have dedicated functions

### Recommendation

This change is straightforward. No pre-work needed.

---

## Summary: Maintainability Assessment

| Metric | Score | Notes |
|--------|-------|-------|
| **Change A: Clarification Threshold** | 6/10 | Scattered thresholds, no boundary tests |
| **Change B: Clarification Phrasing** | 9/10 | Well-isolated, single file |
| **Overall Maintainability** | 7/10 | Good for text changes, harder for routing logic |

### Key Findings

1. **Routing logic is complex** but well-traced
2. **Text/prompts are well-isolated** in dedicated files
3. **Missing boundary tests** for clarification vs search threshold
4. **Hardcoded thresholds** could benefit from configuration file

### Recommended Small Fixes (from this analysis)

| Priority | Fix | Effort |
|----------|-----|--------|
| High | Add `test_clarification_boundary.py` to lock threshold behavior | 1 hour |
| Medium | Extract routing thresholds to config file | 2 hours |
| Low | Add clarification text smoke test | 30 min |

---

*This spot-check confirms the system is maintainable for typical changes. Routing logic is the most complex area to modify.*
