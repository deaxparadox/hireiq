# Fix JSON Safety Issues in State

**Date:** 2025-12-18
**Priority:** Medium (pre-existing issues, not blocking ontology work)
**Status:** Pending implementation

## Overview

Two JSON safety violations were detected in `test_state_json_safety.py` tests:
- 2 failed tests: `test_state_json_safe_after_search` and `test_state_json_safe_after_refinement`

These are **pre-existing issues** unrelated to the ontology expansion work.

## Root Causes

### Issue 1: Sets in state_diff (6 violations)

**Location:** `domains/conversation/turn_classification.py`
**Function:** `compute_search_field_diff()` (lines 550-562)

**Problem:** The function returns Python `set()` objects which are not JSON-serializable:
```python
result = {
    "preserved_fields": preserved,      # Set[str] - NOT JSON safe
    "added_fields": added,              # Set[str] - NOT JSON safe
    "changed_fields": changed,          # Set[str] - NOT JSON safe
    "removed_fields": removed,          # Set[str] - NOT JSON safe
    "core_changed": changed & CORE_FIELDS,      # Set[str] - NOT JSON safe
    "additive_added": added & ADDITIVE_FIELDS,  # Set[str] - NOT JSON safe
    ...
}
```

**Fix:** Convert sets to sorted lists before returning:
```python
result = {
    "preserved_fields": sorted(list(preserved)),
    "added_fields": sorted(list(added)),
    "changed_fields": sorted(list(changed)),
    "removed_fields": sorted(list(removed)),
    "core_changed": sorted(list(changed & CORE_FIELDS)),
    "additive_added": sorted(list(added & ADDITIVE_FIELDS)),
    ...
}
```

### Issue 2: SearchContext object in state (1 violation)

**Location:** `core/search_context.py`
**Function:** `save_search_context()` (line 242)

**Problem:** The SearchContext dataclass object is stored directly instead of as a dict:
```python
state["search_context"] = ctx  # SearchContext object, NOT JSON safe
```

**Fix:** Add a `to_json_safe_dict()` method to SearchContext and use it:

```python
# In SearchContext class, add new method:
def to_json_safe_dict(self) -> Dict[str, Any]:
    """
    Convert to JSON-serializable dict including metadata.
    Used for state storage to ensure LangGraph checkpointing works.
    """
    return {
        "industry": self.industry,
        "location": self.location,
        "role": self.role,
        "company_type": self.company_type,
        "company_name": self.company_name,
        "remote_friendly": self.remote_friendly,
        "skills": self.skills,
        "visa_sponsorship": self.visa_sponsorship,
        "min_salary": self.min_salary,
        "working_language": self.working_language,
        "user_priorities": self.user_priorities,
        "turn_number": self.turn_number,
        "source": self.source,
    }

# In save_search_context(), change line 242:
state["search_context"] = ctx.to_json_safe_dict()  # Was: ctx
```

**Note:** `get_search_context()` already handles reconstruction from dict (lines 159-160):
```python
if isinstance(ctx, dict):
    return SearchContext(**ctx)
```

## Implementation Steps

1. **Fix sets in state_diff:**
   - File: `domains/conversation/turn_classification.py`
   - Change lines 550-562 to convert sets to sorted lists
   - This is safe as the sets are only used for set operations within the function

2. **Fix SearchContext storage:**
   - File: `core/search_context.py`
   - Add `to_json_safe_dict()` method after `to_dict()` method
   - Update `save_search_context()` to use the new method

3. **Run tests:**
   ```bash
   source venv/bin/activate && python -m pytest tests/invariants/test_state_json_safety.py -v
   ```

## Risk Assessment

**Low risk** - Both fixes are straightforward serialization changes:
- Sets converted to lists preserve all data
- SearchContext already has reconstruction logic for dict input
- No behavioral changes to search logic

## Test Verification

After implementing fixes, these tests should pass:
- `test_state_json_safe_after_search`
- `test_state_json_safe_after_refinement`
- `test_action_inference_field_is_json_safe` (should already pass)







Minimum Fixes Required (5):

  1. Define authoritative source - Add a DESIGN.md declaring whether mapping files must reference taxonomy keys OR are self-contained. Currently ambiguous.
  2. Fix skill ID references - 67% of skill IDs in skill_profession_mappings.json (500+ IDs) don't exist in skills.json. Either add the missing skills OR change to name-based lookup (names have 95%+ coverage).
  3. Add 173 missing profession keys - The remaining orphaned profession keys in mapping files (content_creators, affiliate_marketers, etc.) need to be added to professions.json OR removed from mappings.
  4. Normalize industry_to_professions.json - This file uses profession names (e.g., "Software & Applications Developers") while other files use keys (e.g., software_developers). Standardize to keys.
  5. Add integrity check to CI - Run ontology_integrity_validator.py in CI to prevent future drift. Target: 0 issues for graph-walk safety.
