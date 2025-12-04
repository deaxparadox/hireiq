# Implementation Issues Found - Profile-Based Search

## Critical Issues Discovered

### Issue #1: New Fields Not Added to search_context Dictionary ❌

**Location:** `backend/graph/nodes/search/legacy.py:2344-2375` (_gather_search_context function)

**Problem:**
The `_gather_search_context()` function explicitly lists which fields to include in the `search_context` dictionary that gets passed to `_build_search_parameters()`. Our new fields (visa_sponsorship, min_salary, working_language, priorities) are NOT being added to this dictionary.

**Current Code (Lines 2344-2375):**
```python
search_context = {
    "intent": intent,
    "confidence": metadata.get("confidence", 0.5),
    "target_industry": current_search.get("industry") or current_search.get("target_industry"),
    "location": current_search.get("location"),
    "company_type": current_search.get("company_type"),
    "company": current_search.get("company_name") or current_search.get("company"),
    "skills": current_search.get("skills"),
    "education": current_search.get("education"),
    "current_role": normalized.get("current_role") or extracted.get("current_role"),
    "target_role": normalized.get("target_role") or extracted.get("target_role"),
    # ... other fields
    # MISSING: visa_sponsorship, min_salary, working_language, priorities
}
```

**What Needs to be Added:**
```python
search_context = {
    # ... existing fields ...

    # NEW PREFERENCE FIELDS
    "visa_sponsorship": normalized.get("visa_sponsorship") or extracted.get("visa_sponsorship"),
    "min_salary": normalized.get("min_salary") or extracted.get("min_salary"),
    "working_language": normalized.get("working_language") or extracted.get("working_language"),
    "culture_priority": normalized.get("culture_priority") or extracted.get("culture_priority"),
    "diversity_priority": normalized.get("diversity_priority") or extracted.get("diversity_priority"),
    "work_life_priority": normalized.get("work_life_priority") or extracted.get("work_life_priority"),
}
```

**Impact:**
Without this, the new fields won't be available in `_build_search_parameters()` where we added the profile fallback logic. The profile fallback code at lines 2853-2882 will NEVER trigger because `context.get("visa_sponsorship")` will always be None!

---

### Issue #2: search_context Also Has "else" Branch ❌

**Location:** `backend/graph/nodes/search/legacy.py:2392-2550`

**Problem:**
There's ANOTHER branch (lines 2392-2550) for non-continuation queries that ALSO builds a search_context dictionary, and it also doesn't include our new fields!

**Current Code (Lines 2445-2530):**
```python
else:
    # Fresh search or refinement
    search_context = {
        "intent": intent,
        "confidence": metadata.get("confidence", 0.5),
        "target_industry": normalized.get("target_industry") or extracted.get("target_industry"),
        "location": normalized.get("location") or extracted.get("location"),
        # ... other fields
        # MISSING: visa_sponsorship, min_salary, working_language, priorities
    }
```

**Impact:**
Same as Issue #1 - new fields won't be available for fresh searches either.

---

###Issue #3: State Fields Not Actually Needed ⚠️

**Location:** `backend/graph/state.py:197-201`

**Problem:**
We added `extracted_preferences` and `priority_context` to state, but:
- Extraction node doesn't write to `extracted_preferences` (writes to `extracted_fields`)
- Search node doesn't read from `extracted_preferences` (reads from `search_context`)
- `priority_context` is built in search node and used immediately, not read from state

**Current Implementation:**
- Extraction → writes to `state["extracted_fields"]` (includes new fields)
- _gather_search_context → reads `state["extracted_fields"]` → builds `search_context` dict
- _build_search_parameters → receives `search_context` as parameter

**Verdict:**
The state fields we added are UNUSED. However, they're not harmful - just extra declarations. We could either:
1. Remove them (cleaner)
2. Keep them for future use (future-proofing)

---

### Issue #4: SearchContext Dataclass Not Used in _gather_search_context ⚠️

**Location:** Multiple

**Problem:**
We updated the `SearchContext` dataclass in `backend/core/search_context.py` to include new fields, BUT:
- `_gather_search_context()` returns a plain dict, NOT a SearchContext instance
- The SearchContext dataclass IS used in other parts (line 2631: `search_ctx = get_search_context(state)`)

**Impact:**
The SearchContext dataclass fields we added will work in some code paths (get_more_results) but NOT in the main search path.

**Two Code Paths:**
1. **get_more_results intent** (line 2631): Uses `get_search_context(state)` → returns SearchContext instance → WILL have new fields
2. **search_companies intent** (line 3648): Uses `_gather_search_context(state)` → returns plain dict → WON'T have new fields

---

## Summary of What Works vs. What Doesn't

### ✅ What DOES Work:
1. Extraction schema updated - LLM CAN extract visa, salary, language, priorities
2. Extracted values ARE written to `state["extracted_fields"]`
3. Profile fallback logic in `_build_search_parameters` is correctly implemented
4. Priority mapping functions (is_high_priority, build_priority_context) are correct
5. SearchContext dataclass updated correctly

### ❌ What DOESN'T Work:
1. New fields NOT added to search_context dict in `_gather_search_context()` (2 places)
2. Profile fallback will NEVER trigger because `context.get("visa_sponsorship")` is always None
3. The whole flow is broken - extraction extracts, but search never sees the values

---

## Fix Required

### Must Fix:
1. **Add new fields to search_context dict in `_gather_search_context()`** - TWO locations:
   - Lines 2344-2375 (continuation branch)
   - Lines 2445-2530 (fresh search branch)

### Optional/Nice to Have:
2. Remove unused state fields (`extracted_preferences`, `priority_context`) - cleaner but not critical
3. Unify SearchContext usage - either always use dataclass OR always use dict

---

## Data Flow (Corrected)

**Current (Broken) Flow:**
```
User query
  → Extraction node
    → Writes to state["extracted_fields"] (includes visa, salary, language) ✅
  → Search node
    → _gather_search_context(state)
      → Reads state["extracted_fields"] ✅
      → Builds search_context dict WITHOUT new fields ❌
    → _build_search_parameters(search_context)
      → context.get("visa_sponsorship") → None (not in dict) ❌
      → Profile fallback NEVER triggers ❌
```

**Fixed Flow (What We Need):**
```
User query
  → Extraction node
    → Writes to state["extracted_fields"] (includes visa, salary, language) ✅
  → Search node
    → _gather_search_context(state)
      → Reads state["extracted_fields"] ✅
      → Builds search_context dict WITH new fields ✅
    → _build_search_parameters(search_context)
      → context.get("visa_sponsorship") → gets extracted value or None ✅
      → If None, profile fallback triggers ✅
```

---

## Files That Need Changes

### Critical:
1. `backend/graph/nodes/search/legacy.py` - Add new fields to search_context dict (2 locations)

### Optional Cleanup:
2. `backend/graph/state.py` - Remove unused extracted_preferences, priority_context fields
3. `backend/core/search_context.py` - Consider if SearchContext dataclass should be used everywhere

---

## Testing Checklist

After fixing:
- [ ] User doesn't mention visa → should use profile value
- [ ] User mentions visa → should use query value (override profile)
- [ ] User doesn't mention salary → should use profile value
- [ ] User mentions salary → should use query value
- [ ] User doesn't mention language → should use profile value
- [ ] Priority context is built and passed to params
- [ ] All existing tests still pass
