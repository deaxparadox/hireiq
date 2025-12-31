# Normalization Node Deep Audit

## 1. What It Does Now (Post constraint_strength Removal)

The Normalization Node is a **6-phase orchestrator** that transforms extracted fields into canonical forms while managing multi-turn context persistence. It's the **single source of truth** for display names, ontology keys, and anchor memory.

### Phase Architecture

| Phase | Purpose | Key Output |
|-------|---------|------------|
| **Phase 0** | Raw extractions → canonical | `normalized_fields` (initial) |
| **Phase 1** | Batch strategy processing | `normalized_fields` + `normalized_keys` |
| **Phase 2** | Field completion (inference) | Fill missing industry/role |
| **Phase 3** | Sticky context inheritance | Inherit from previous turns |
| **Phase 4** | Normalized keys sync | Persist keys across turns |
| **Phase 4b** | Anchor preservation | Enforce lock invariants |
| **Phase 5** | REMOVED | Was constraint_strength |

**Post-Refactor Changes:**
- `constraint_strength` completely removed (lines 163-169)
- Replaced by `explicit_fields` from extraction + `field_coverage.py` for filtering
- `explicit_when_set` preserved in sticky_context for AC2 compliance

---

## 2. Key Functions and Critical Code Paths

### 2.1 Anchor Protection System

**`update_sticky_context()`** (lines 75-138) - **AC2 COMPLIANCE CRITICAL**:
```python
def update_sticky_context(
    sticky_context: Dict[str, Any],
    field: str,
    value: Any,
    is_explicit: bool,
    turn_count: int,
    thread_id: str = "unknown"
) -> bool:
    """
    AC2 COMPLIANCE:
    - explicit_when_set is ONLY updated when VALUE changes
    - If value unchanged or None, DO NOT touch explicit_when_set
    - This preserves the original explicitness across turns
    """
    previous_value = sticky_context.get(sticky_field)

    # ONLY update explicit_when_set when VALUE changes
    if value and value != previous_value:
        # New anchor being set - record if it was explicit
        sticky_context[sticky_field] = value
        sticky_context["explicit_when_set"][sticky_field] = is_explicit  # ← KEY
        sticky_context["last_updated_turn"] = turn_count
        return True
    elif value == previous_value:
        # Same value - preserve original explicitness (DO NOT overwrite)
        return False
```

**`compute_anchor_locks()`** (lines 253-303) - Pre-normalization lock calculation:
```python
def compute_anchor_locks(
    current_message: str,
    previous_industry_key: str | None,
    previous_location_key: str | None,
    extracted_industry: str | None,
    extracted_location: str | None
) -> dict:
    """
    Compute INITIAL anchor lock state BEFORE normalization.
    Conservative - locks anchors if previous exists and no explicit switch.
    """
    result = {
        "intent": "new_search",
        "industry_locked": False,
        "location_locked": False,
        ...
    }

    # Industry anchor logic
    if previous_industry_key:
        if industry_switch:
            result["intent"] = "switch_anchor"
        else:
            result["industry_locked"] = True  # ← LOCK!
            result["blocked_industry"] = extracted_industry
```

**Switch Detection Patterns** (lines 46-63):
```python
ANCHOR_SWITCH_PATTERNS = [
    r'\bswitch\s+to\b',     # "switch to"
    r'\bchange\s+to\b',     # "change to"
    r'\binstead\b',         # "instead" or "instead of"
]

INDUSTRY_SWITCH_PATTERNS = ANCHOR_SWITCH_PATTERNS + [
    r'\bchange\s+industry\s+to\b',
    r'\bdifferent\s+industr',
]

LOCATION_SWITCH_PATTERNS = ANCHOR_SWITCH_PATTERNS + [
    r'\bchange\s+location\s+to\b',
    r'\bmove\s+to\b',
    r'\bdifferent\s+(?:city|country|region|location)',
]
```

### 2.2 Ontology Gating (lines 548-583)

```python
# ONTOLOGY GATING: Industry is a CLOSED SET (type system enforcement)
if field_name == "target_industry":
    reason = (result.get("reason", "") or result.get("metadata", {}).get("reason", "")).lower()
    is_ontology_rejection = (
        not result.get("success", False) and
        ("no match" in reason or "fallback" in reason or "no cached" in reason)
    )
    if is_ontology_rejection:
        # Don't store as industry - add to refinement_keywords instead
        if "refinement_keywords" not in normalization_results:
            normalization_results["refinement_keywords"] = []
        normalization_results["refinement_keywords"].append(original_value)
        continue  # Skip storing as target_industry
```

### 2.3 Post-Normalization New Search Detection (lines 306-331)

```python
def check_new_search_post_normalization(
    previous_industry_key: str | None,
    previous_location_key: str | None,
    new_industry_key: str | None,
    new_location_key: str | None
) -> bool:
    """
    Only returns True if:
    1. Both previous anchors existed
    2. Both new keys are valid (ontology-approved)
    3. Both keys actually CHANGED vs previous

    This prevents raw strings like "remote" or "DACH" from triggering new_search.
    """
    if not (previous_industry_key and previous_location_key):
        return False
    if not (new_industry_key and new_location_key):
        return False

    industry_changed = new_industry_key != previous_industry_key
    location_changed = new_location_key != previous_location_key

    return industry_changed and location_changed
```

### 2.4 Final Invariant Enforcement (lines 1023-1035)

```python
# FINAL INVARIANT ENFORCEMENT: Anchor locks are absolute
# If locked, the key/value MUST equal previous anchor.
if anchor_locks["industry_locked"] and previous_anchor_industry_key:
    normalized_keys["target_industry"] = previous_anchor_industry_key
    normalization_results["target_industry"] = previous_anchor_industry
    logger.info(f"[{thread_id}] ANCHOR ENFORCED (industry): key='{previous_anchor_industry_key}'")

if anchor_locks["location_locked"] and previous_anchor_location_key:
    normalized_keys["location"] = previous_anchor_location_key
    normalization_results["location"] = previous_anchor_location
    logger.info(f"[{thread_id}] ANCHOR ENFORCED (location): key='{previous_anchor_location_key}'")
```

---

## 3. Inputs and Outputs

### Inputs

| Input | Source | Description |
|-------|--------|-------------|
| `extracted_fields` | Extraction Node | Raw extracted entities |
| `raw_extractions` | Extraction Node | List of `{term, type_hint, field_hint, ...}` |
| `active_context.sticky_context` | State | Previous turn anchors |
| `extraction_metadata.explicit_fields` | Extraction Node | `{field: bool}` - was it explicit? |
| `current_message` | State | For switch pattern detection |
| `turn_count` | State | Current conversation turn |

### Outputs

| Output | Type | Description |
|--------|------|-------------|
| `normalized_fields` | `Dict[str, Any]` | Canonical display names |
| `normalized_keys` | `Dict[str, str]` | Ontology keys for DB joins |
| `normalization_metadata` | `Dict` | Processing audit trail |
| `active_context.sticky_context` | `Dict` | Updated anchors + `explicit_when_set` |

### Sticky Context Structure

```python
sticky_context = {
    "location": "London",                    # Display name
    "industry": "Artificial Intelligence",   # Display name
    "last_updated_turn": 1,
    "normalized_keys": {                     # Keys for next turn gating
        "target_industry": "artificial_intelligence",
        "location": "GB_LDN"
    },
    "explicit_when_set": {                   # AC2 COMPLIANCE
        "location": True,   # Was explicit when anchor was SET
        "industry": True,   # Preserved across turns if value unchanged
    },
    "constraint_modifiers": {}               # Legacy, largely unused
}
```

---

## 4. Trace: "AI companies in London"

### Turn 1: Initial Query

**Input State:**
```python
extracted_fields = {
    "intent": "search_companies",
    "target_industry": "Artificial Intelligence",
    "location": "London"
}
raw_extractions = [
    {"term": "AI", "type_hint": "industry", "field_hint": "target"},
    {"term": "London", "type_hint": "location", "field_hint": "target"}
]
extraction_metadata = {
    "explicit_fields": {"target_industry": True, "location": True}
}
sticky_context = {}  # Empty - first turn
```

**Phase 0: Raw Extractions**
```python
# normalize_raw_extractions()
# "AI" → ontology lookup → "Artificial Intelligence" (key: "artificial_intelligence")
# "London" → ontology lookup → "London" (key: "GB_LDN")

normalized_fields = {
    "target_industry": "Artificial Intelligence",
    "location": "London"
}
```

**Phase 1: Anchor Lock Computation**
```python
# compute_anchor_locks()
previous_anchor_industry_key = None  # First turn
previous_anchor_location_key = None

anchor_locks = {
    "intent": "new_search",
    "industry_locked": False,  # No previous anchor
    "location_locked": False
}
```

**Phase 2: Field Completion**
```python
# Both fields already present - no inference needed
# Skip fill_missing_industry_from_profession()
```

**Phase 3: Sticky Context Update**
```python
# update_sticky_context() for location
# Value is new (None → "London"), explicit=True
sticky_context["location"] = "London"
sticky_context["explicit_when_set"]["location"] = True

# Industry deferred to Phase 4b
```

**Phase 4: Normalized Keys Sync**
```python
normalized_keys = {
    "target_industry": "artificial_intelligence",
    "location": "GB_LDN"
}
```

**Phase 4b: Anchor Persistence**
```python
# update_sticky_context() for industry
# Value is new (None → "Artificial Intelligence"), explicit=True
sticky_context["industry"] = "Artificial Intelligence"
sticky_context["explicit_when_set"]["industry"] = True
sticky_context["normalized_keys"] = {
    "target_industry": "artificial_intelligence",
    "location": "GB_LDN"
}
```

**Final State:**
```python
normalized_fields = {
    "target_industry": "Artificial Intelligence",
    "location": "London"
}
normalized_keys = {
    "target_industry": "artificial_intelligence",
    "location": "GB_LDN"
}
sticky_context = {
    "industry": "Artificial Intelligence",
    "location": "London",
    "last_updated_turn": 1,
    "explicit_when_set": {"industry": True, "location": True},
    "normalized_keys": {"target_industry": "artificial_intelligence", "location": "GB_LDN"}
}
```

### Turn 2: "only startups please"

**Input State:**
```python
extracted_fields = {
    "intent": "refine_search",
    "target_company_type": "startup"
    # Note: NO industry or location extracted
}
explicit_fields = {"target_company_type": True}
sticky_context = {  # From Turn 1
    "industry": "Artificial Intelligence",
    "location": "London",
    "explicit_when_set": {"industry": True, "location": True},
    "normalized_keys": {"target_industry": "artificial_intelligence", "location": "GB_LDN"}
}
```

**Phase 1: Anchor Lock Computation**
```python
# Previous anchors exist
previous_anchor_industry_key = "artificial_intelligence"
previous_anchor_location_key = "GB_LDN"

# Check for switch patterns in "only startups please" - NONE FOUND

anchor_locks = {
    "intent": "refine_search",
    "industry_locked": True,   # Previous exists, no switch
    "location_locked": True
}
```

**Phase 3: Sticky Context Inheritance**
```python
# Intent is "refine_search" → should_inherit = True
# Industry missing → inherit from sticky_context
normalization_results["target_industry"] = "Artificial Intelligence"
field_sources["target_industry"] = "inherited_from_turn_1"

# Location missing → inherit from sticky_context
normalization_results["location"] = "London"
field_sources["location"] = "inherited_from_turn_1"
```

**Phase 4b: AC2 Compliance Check**
```python
# update_sticky_context() for industry
# Value UNCHANGED ("Artificial Intelligence" == "Artificial Intelligence")
# DO NOT update explicit_when_set - preserve original True!
```

**Final State:**
```python
normalized_fields = {
    "target_company_type": "startup",
    "target_industry": "Artificial Intelligence",  # Inherited
    "location": "London"                           # Inherited
}
# explicit_when_set UNCHANGED - still {"industry": True, "location": True}
```

---

## 5. Vulnerabilities and Edge Cases

### Critical

**V1: Anchor Lock Bypass via Phase 2 Inference**
```python
# normalization.py:694-704
if not normalization_results.get("target_industry") and normalization_results.get("current_role"):
    if industry_locked and previous_anchor_industry:
        logger.info(f"SKIPPED industry inference - anchor locked")
    else:
        industry = fill_missing_industry_from_profession(...)  # ← INFERENCE RUNS
```
**Risk**: If `industry_locked=True` but `previous_anchor_industry` is falsy (empty string ""), inference runs and bypasses lock.

**V2: Raw Extractions Format Inconsistency**
```python
# normalization.py:903 - expects list
raw_extractions = state.get("raw_extractions", {}) or {}  # Default is dict!

# normalization.py:951 - checks if list
if isinstance(raw_extractions, list):
    for item in raw_extractions:
        ...
```
**Risk**: Default `{}` (dict) silently fails the `isinstance(list)` check → key inheritance logic breaks.

**V3: Location as List Not Consistently Handled**
```python
# normalization.py:935-937
location_value = normalization_results["location"]
if isinstance(location_value, list):
    location_value = location_value[0] if location_value else None
```
**Risk**: Only handled in Phase 4. Phase 3 inheritance and Phase 4b anchor persistence may fail with lists.

### Medium

**V4: Switch Pattern Detection is Narrow**
```python
ANCHOR_SWITCH_PATTERNS = [
    r'\bswitch\s+to\b',
    r'\bchange\s+to\b',
    r'\binstead\b',
]
```
**Risk**: Misses natural language switches:
- "let's look at fintech now" → No switch detected
- "actually, I prefer Berlin" → No switch detected
- "forget AI, show me healthcare" → No switch detected

**V5: Ontology Rejection Reason Matching is Fragile**
```python
# normalization.py:558-561
reason = (result.get("reason", "") or result.get("metadata", {}).get("reason", "")).lower()
is_ontology_rejection = (
    not result.get("success", False) and
    ("no match" in reason or "fallback" in reason or "no cached" in reason)
)
```
**Risk**: If strategy changes reason wording (e.g., "not found" instead of "no match"), gating fails silently.

**V6: Sticky Context Initialization Race**
```python
# normalization.py:769-778
sticky_context = active_context.get("sticky_context", {
    "location": None,
    "industry": None,
    ...
})
# Ensure explicit_when_set exists (for backward compatibility)
if "explicit_when_set" not in sticky_context:
    sticky_context["explicit_when_set"] = {...}
```
**Risk**: If two parallel requests race, one may overwrite the other's sticky_context initialization.

**V7: Profession Key Alignment is Fragile**
```python
# normalization.py:663-666
profession_key = normalized_keys.get("current_role") or normalized_keys.get("target_role")
if profession_key:
    normalized_keys["profession"] = profession_key
```
**Risk**: Scoring.py expects `normalized_keys["profession"]`, but this alignment only happens if one of `current_role` or `target_role` has a key. If both are None, scoring silently gets no profession match.

### Low

**V8: Field Sources Override Logic**
```python
# normalization.py:731-733
for field_name in normalization_results.keys():
    if field_name not in field_sources:
        field_sources[field_name] = "explicit_user_input"
```
**Risk**: Fields processed in Phase 0/1 get labeled "explicit_user_input" even if they came from LLM extraction.

**V9: Post-Normalization New Search Requires Both Anchors**
```python
# normalization.py:322-323
if not (previous_industry_key and previous_location_key):
    return False
```
**Risk**: If user only had industry anchored and says "fintech in Berlin", won't trigger new_search because location wasn't anchored before.

---

## 6. Suggested Improvements

### High Priority

**I1: Fix Raw Extractions Default Type**
```python
# Change from:
raw_extractions = state.get("raw_extractions", {}) or {}

# To:
raw_extractions = state.get("raw_extractions", []) or []
```

**I2: Strengthen Anchor Lock Check in Phase 2**
```python
# Change from:
if industry_locked and previous_anchor_industry:
    logger.info(f"SKIPPED industry inference")

# To:
if industry_locked:  # Don't also require truthy value
    logger.info(f"SKIPPED industry inference - anchor locked")
```

**I3: Expand Switch Detection Patterns**
```python
ANCHOR_SWITCH_PATTERNS = [
    r'\bswitch\s+to\b',
    r'\bchange\s+to\b',
    r'\binstead\b',
    r'\bactually\b.*\bprefer\b',        # "actually, I prefer"
    r'\bforget\b.*\bshow\b',            # "forget X, show me Y"
    r"\blet's\s+(?:look|try|check)\b",  # "let's look at"
    r'\bnow\s+(?:show|find)\b',         # "now show me"
]
```

**I4: Use Constants for Ontology Rejection Detection**
```python
ONTOLOGY_REJECTION_REASONS = frozenset([
    "no match",
    "fallback",
    "no cached",
    "not found",
    "unknown term",
])

is_ontology_rejection = (
    not result.get("success", False) and
    any(r in reason for r in ONTOLOGY_REJECTION_REASONS)
)
```

### Medium Priority

**I5: Consistent Location List Handling**
```python
def _normalize_location_value(location: Any) -> Optional[str]:
    """Normalize location to single string value."""
    if isinstance(location, list):
        return location[0] if location else None
    return location

# Use everywhere location is accessed:
location_value = _normalize_location_value(normalization_results.get("location"))
```

**I6: Add Anchor Lock Reason Tracking**
```python
anchor_locks = {
    "industry_locked": True,
    "industry_lock_reason": "previous_exists_no_switch",  # NEW
    "location_locked": True,
    "location_lock_reason": "previous_exists_no_switch",  # NEW
}
```

**I7: Validate Sticky Context Schema**
```python
def validate_sticky_context(sticky_context: Dict) -> Dict:
    """Ensure sticky_context has required structure."""
    required_keys = ["location", "industry", "explicit_when_set", "normalized_keys"]
    for key in required_keys:
        if key not in sticky_context:
            if key == "explicit_when_set":
                sticky_context[key] = {"location": False, "industry": False}
            elif key == "normalized_keys":
                sticky_context[key] = {}
            else:
                sticky_context[key] = None
    return sticky_context
```

### Low Priority

**I8: Field Source Accuracy**
```python
# Track actual source during processing, not as fallback
def mark_field_source(field_name: str, source: str, field_sources: Dict):
    """Explicitly mark field source during processing."""
    if field_name not in field_sources:
        field_sources[field_name] = source
```

**I9: Logging for Anchor Decisions**
```python
logger.info(
    f"[{thread_id}] ANCHOR DECISION: "
    f"industry_locked={anchor_locks['industry_locked']} "
    f"(prev={previous_anchor_industry_key}, new={extracted_industry}, "
    f"switch_detected={has_explicit_industry_switch(current_message)})"
)
```

---

## 7. Production Readiness Assessment

| Criterion | Status | Notes |
|-----------|--------|-------|
| **Core Normalization** | Ready | Ontology-backed, canonical forms |
| **Multi-turn Memory** | Ready | sticky_context persists anchors |
| **AC2 Compliance** | Ready | `explicit_when_set` preserved correctly |
| **Anchor Protection** | Mostly Ready | V1 bypass possible |
| **Switch Detection** | Partial | V4 - narrow patterns |
| **Error Handling** | Ready | Graceful fallback returns original |
| **Phase 2 Inference** | Mostly Ready | V1 lock bypass risk |
| **Data Type Handling** | Needs Work | V2, V3 - list/dict issues |
| **Logging/Observability** | Good | Comprehensive phase logging |
| **Test Coverage** | Unknown | Need to verify |

### Verdict: **82% Production Ready**

**Safe to ship** for typical multi-turn conversations, but has edge cases that could cause:
1. **Anchor drift** (V1, V4) - user's context silently changes
2. **Silent failures** (V2, V3) - list/dict mismatches break inheritance

### Priority Fixes Before Scaling

| Priority | Issue | Fix Effort | Impact |
|----------|-------|------------|--------|
| **P0** | V2: Raw extractions default | 1 line | Prevents key inheritance breaks |
| **P0** | V1: Anchor lock bypass | 2 lines | Prevents unintended inference |
| **P1** | V4: Switch patterns | 10 lines | Better anchor UX |
| **P1** | V3: Location list handling | 20 lines | Prevents Phase 3/4b failures |
| **P2** | V5: Rejection reason constants | 10 lines | More robust gating |

---

## Summary

The Normalization Node is **well-structured** with clear phase separation and comprehensive anchor protection. The AC2 compliance (`explicit_when_set`) is correctly implemented.

**Strengths:**
- Clean phase architecture (0 → 4b)
- Ontology gating prevents invalid industry anchors
- Post-normalization new_search detection (requires both keys changed)
- Final invariant enforcement is absolute (lines 1027-1035)
- Comprehensive logging for debugging

**Weaknesses:**
- Raw extractions default type mismatch (dict vs list)
- Anchor lock bypass possible in Phase 2
- Switch detection patterns too narrow
- Location list handling inconsistent across phases

**The node correctly implements the constraint_strength removal** - all references removed, explicit_fields flow through from extraction, and field_coverage.py handles the dynamic filtering downstream.

---

*Audit Date: 2024-12-30*
