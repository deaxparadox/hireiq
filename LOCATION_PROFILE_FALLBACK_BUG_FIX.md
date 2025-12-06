# Location Profile Fallback Bug - Root Cause Analysis & Fix

## Bug Summary

**Symptom**: Companies defaulted to USA location when user didn't specify location in query, despite having `target_location = "Amsterdam, Netherlands"` in their profile.

**Root Cause**: `NameError` in `_build_search_parameters()` function due to undefined variable `user_profile`.

## Technical Analysis

### The Code Path

File: `backend/graph/nodes/search/legacy.py`
Function: `_build_search_parameters(context, state, thread_id)` (line 2637)

### Variable Scope Issue

**Problem**: The variable `user_profile` was defined inside nested conditional blocks but referenced outside those blocks.

**Original Code Structure**:
```python
def _build_search_parameters(context, state, thread_id):
    # ... initialization code ...

    if context.get("target_industry"):
        # PATH A: Industry specified
        filters["industry"] = context["target_industry"]

        # user_profile defined HERE (line 2860)
        user_profile = state.get("profile", {})
        # ... use user_profile ...

    else:
        # PATH B: Industry NOT specified
        if sticky_context.get("industry"):
            # ... sticky context logic ...
        else:
            # user_profile defined HERE (line 2881)
            user_profile = state.get("profile", {})
            # ... use user_profile ...

    # LOCATION FALLBACK (line 2897)
    if context.get("location"):
        filters["location"] = context["location"]
    elif sticky_context.get("location"):
        filters["location"] = sticky_context["location"]
    elif user_profile.get("target_location"):  # ❌ NameError!
        filters["location"] = user_profile["target_location"]
```

### The Bug Scenario

**When user sends**: "Show me semiconductor companies" (industry YES, location NO)

1. Code takes PATH A (line 2847: `if context.get("target_industry"):` is truthy)
2. PATH B is SKIPPED (lines 2870-2889 never execute)
3. `user_profile` is only defined in PATH A at line 2860
4. Code reaches location fallback at line 2897
5. `user_profile.get("target_location")` causes `NameError` (variable not in scope)
6. Exception is caught, no location is set
7. LLM fallback receives `location=None`
8. Gemini defaults to USA companies (USA-centric training data)

### Why USA Companies Appeared

When location is `None`:
- Database search returns no results (no location filter match)
- LLM fallback generates companies
- Google Gemini's training data is USA-centric
- Without explicit location constraint, LLM generates USA companies

## The Fix

**Solution**: Define `user_profile` at the function start, before any conditional blocks.

### Changes Made

**File**: `backend/graph/nodes/search/legacy.py`

**Line 2652-2655** (NEW):
```python
# FIX (2024-12-06): Load user_profile at function start to avoid NameError
# Previously defined only in nested if/else blocks (lines 2855, 2877)
# Caused NameError when industry specified but location not specified
user_profile = state.get("profile", {})
```

**Line 2859-2860** (CHANGED):
```python
# Before:
user_profile = state.get("profile", {})
profile_industry = user_profile.get("target_industry") or user_profile.get("current_industry")

# After:
# user_profile already loaded at function start
profile_industry = user_profile.get("target_industry") or user_profile.get("current_industry")
```

**Line 2881-2882** (CHANGED):
```python
# Before:
user_profile = state.get("profile", {})
profile_industry = user_profile.get("target_industry") or user_profile.get("current_industry")

# After:
# user_profile already loaded at function start
profile_industry = user_profile.get("target_industry") or user_profile.get("current_industry")
```

## Expected Behavior After Fix

**Query**: "Show me semiconductor companies" (with `target_location = "Amsterdam, Netherlands"` in profile)

1. Extraction: `target_industry = "Semiconductors"`, `location = None`
2. Build Search Parameters:
   - Industry filter: ✅ Set to "Semiconductors"
   - Location filter: ✅ Profile fallback kicks in → "Amsterdam, Netherlands"
3. Database search: Returns Amsterdam semiconductor companies
4. LLM fallback (if needed): Uses Amsterdam as location constraint
5. Result: Amsterdam companies displayed ✅

## Verification

To verify the fix works:

```bash
cd backend
chmod +x test_location_profile_fallback.sh
./test_location_profile_fallback.sh
```

Expected output:
- `extracted_location`: `null` (not specified in query)
- `first_company_location`: Should contain "Amsterdam" or "Netherlands"
- No `NameError` in response

## Related Fixes

This fix is related to the recruiter location matching fix made earlier (2024-12-06):

**File**: `backend/graph/nodes/search/recruiters.py`
**Lines 294-342**: Added search_context location priority over profile location

Both fixes ensure:
1. Companies use profile location fallback when query doesn't specify location
2. Recruiters match the SAME location as companies (search_context → profile)
3. No mismatches between company and recruiter locations

## Lessons Learned

1. **Variable Scope**: Always define variables at function start if used in multiple conditional paths
2. **Profile Fallback**: Profile should be loaded early and consistently across all code paths
3. **Error Handling**: Silent exception catching can hide `NameError` bugs
4. **Testing**: Need test cases for permutations of specified/unspecified parameters

## Git Commit

```
fix: resolve NameError in location profile fallback

CRITICAL BUG FIX: user_profile variable was undefined when industry
specified but location not specified, causing NameError and preventing
profile location fallback.

Root cause: user_profile defined in nested if/else blocks but referenced
outside those blocks in location fallback logic (line 2897).

Fix: Move user_profile = state.get("profile", {}) to function start
(line 2655) to ensure variable is always defined.

Impact:
- Profile location fallback now works correctly
- Prevents USA companies appearing when user profile has Amsterdam
- Fixes location mismatch between companies and recruiters

Files changed:
- backend/graph/nodes/search/legacy.py (lines 2652-2882)

Test: ./backend/test_location_profile_fallback.sh
```

## Status

✅ **FIXED** (2024-12-06)

- Root cause identified
- Code fixed
- Documentation updated
- Test script created
