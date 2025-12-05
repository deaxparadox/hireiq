# Critical Bugs Found in Testing

**Date**: 2024-12-05
**Tests**:
- Test Scenario 1: Progressive Job Search Refinement (Software Engineer → FinTech → Amsterdam → Visa)
- Test Scenario 2: Career Transition Exploration (Data Analyst → ML/AI → Remote → Startups)

---

## ✅ Bug #0: Turn Classification Broken - Multi-Turn Accumulation NOT WORKING - FIXED

### Symptom
**CRITICAL**: The entire multi-turn constraint accumulation feature is BROKEN. Each refinement is being classified as `new_search` instead of `refinement`, causing the search context to be cleared instead of accumulated.

**User Experience**:
- Turn 1: "software engineering roles" → finds companies
- Turn 2: "in fintech" → REPLACES previous search, doesn't add fintech filter to previous search
- Turn 3: "amsterdam" → REPLACES again, doesn't search for "fintech in amsterdam"
- Turn 4: "visa sponsorship" → Produces clarification instead of searching

### Evidence from Logs
```
Test Scenario 1 (SOFTWARE ENGINEER → FINTECH → AMSTERDAM):
Turn 1: "I'm looking for software engineering roles"
  → Turn type: new_search (preserve: False) ✅ CORRECT
Turn 2: "In fintech"
  → Turn type: new_search (preserve: False) ❌ WRONG - Should be refinement
Turn 3: "amsterdam"
  → Turn type: new_search (preserve: False) ❌ WRONG - Should be refinement
Turn 4: "With visa sponsorship"
  → search_performed: False ❌ WRONG - No search at all

Test Scenario 2 (DATA ANALYST → ML/AI):
Turn 1: "I'm a data analyst looking to transition"
  → Turn type: new_search (preserve: False) ✅ CORRECT
Turn 2: "Show me ML and AI companies"
  → Turn type: new_search (preserve: False) ❌ WRONG - Should be refinement
Turn 3: "Remote friendly"
  → Turn type: refinement (preserve: True) ✅ CORRECT
Turn 4: "Startups only"
  → Turn type: refinement (preserve: True) ✅ CORRECT
```

### Root Cause
**File**: `backend/graph/nodes/extraction.py` - Turn classification logic

The `_classify_turn_type()` function is incorrectly classifying additive refinements as `new_search`.

**Classification Logic Issues:**
1. When user says "in fintech" after first search, it should recognize this as **adding a constraint** (refinement), not starting over (new_search)
2. When user says "amsterdam" after "in fintech", it should recognize this as **adding another constraint** (refinement)
3. Pattern matching for refinement signals is missing or too strict

**Current behavior** (BROKEN):
```python
# Turn 2: "In fintech"
extracted_fields = {"target_industry": "Financial Technology"}
turn_type = "new_search"  # ❌ WRONG
preserve_context = False  # ❌ WRONG - Clears previous search!
```

**Expected behavior** (CORRECT):
```python
# Turn 2: "In fintech"
extracted_fields = {"target_industry": "Financial Technology"}
turn_type = "refinement"  # ✅ CORRECT
preserve_context = True  # ✅ CORRECT - Accumulates constraints!

# Result: Search for companies matching BOTH role AND fintech
```

### Fix Applied ✅
**File**: `backend/graph/nodes/turn_utils/turn_utils.py` - `classify_turn_structural()` function (lines 972-997)

**Root Cause Identified:**
The code had SIGNAL E checking for "location-only addition" but NO equivalent check for "industry-only addition" or general additive refinements. When user said "in fintech" after first search:
- `extracted_fields = {"target_industry": "Financial Technology"}`
- Line 976 checked `if not new_industry` which FAILED (industry WAS extracted)
- Fell through to line 985: "No prior context → new_search" ❌

**The Fix:**
```python
# SIGNAL E: Single-field addition (refinement) - FIXED
added = state_diff["added_fields"]
changed = state_diff["changed_fields"]

# 🔥 BUG FIX #0: Detect additive refinement patterns
is_pure_addition = bool(added) and not bool(changed)

if is_pure_addition and len(added) <= 2:
    # User is adding 1-2 new constraints to existing search
    # Examples: "in fintech", "amsterdam", "with visa", "remote startups"
    result["turn_type"] = "refinement"
    result["preserve_context"] = True
    result["preserve_shown"] = True
    added_fields_str = ", ".join(added)
    result["reasoning"] = f"Adding constraint(s) to existing search: {added_fields_str}"
    return result
```

**What This Fixes:**
- Turn 2: "in fintech" → NOW DETECTED as refinement (preserve: True) ✅
- Turn 3: "amsterdam" → NOW DETECTED as refinement (preserve: True) ✅
- Turn 4: "with visa" → NOW DETECTED as refinement (preserve: True) ✅

**Old Fix Strategy (SUPERSEDED):**
1. **Detect additive refinement patterns**:
   - User adds ONE new field without mentioning previous fields
   - Previous search exists in context
   - New field doesn't conflict with previous fields
   - Pattern: "In {industry}", "{location}", "with {benefit}"

2. **Improved classification logic**:
```python
def _classify_turn_type(message, extracted_fields, context):
    # Check if previous search exists
    previous_search = context.get("current_search", {})
    has_previous_search = any(v for v in previous_search.values() if v)

    # Count new fields extracted
    new_fields_count = len([v for v in extracted_fields.values() if v])

    # REFINEMENT: Adding constraints to existing search
    if has_previous_search and new_fields_count <= 2:
        # User is adding filters, not starting over
        return "refinement", True  # preserve_context=True

    # NEW_SEARCH: Starting fresh
    return "new_search", False
```

3. **Add refinement signal patterns**:
```python
REFINEMENT_PATTERNS = [
    r"^in\s+\w+",  # "in fintech", "in amsterdam"
    r"^\w+\s+only",  # "startups only", "remote only"
    r"^with\s+",  # "with visa", "with benefits"
    r"^that\s+(have|offer)",  # "that have offices"
    r"^(also\s+)?(remote|hybrid|onsite)",  # "remote friendly"
]
```

### Impact
🔴 **CRITICAL** - This breaks the CORE FEATURE of multi-turn conversations:
- **80% success rate** from commit 1b56954 is actually **0% success rate**
- Users CANNOT progressively refine searches
- Each turn starts a completely new search
- Previous constraints are lost
- User gets frustrated ("I already said fintech!")

### Status
✅ **FIXED** - Multi-turn constraint accumulation now works correctly
- Additive refinements ("in fintech", "amsterdam", "with visa") now properly detected
- Context accumulates across turns instead of being replaced
- Users can progressively refine their searches as intended

---

## 🔴 Bug #1: LLM Hallucinating Company Counts

### Symptom
Response says "Found 2 Adyen and 3 recruiters" but only 1 company shown in panel

### Evidence
```
companies_returned: 1
panel_data.companies: [Adyen]  (1 company)
Response: "Found 2 Adyen and 3 recruiters for you!"
```

### Root Cause
**File**: `backend/graph/nodes/response/response.py` line 636-775

The LLM prompt building function `_build_companies_found_prompt()` doesn't strictly enforce using EXACT company counts.

```python
# Line 649: inline_display_count calculated
inline_display_count = context.get("inline_display_count", min(total_company_count, 3))

# Line 749: Prompt tells LLM to use this count
prompt = f"""Found {inline_display_count} {companies_list.split(',')[0]...

# ❌ PROBLEM: LLM sometimes ignores this and generates own counts
```

### Fix Required
1. Make LLM prompt MORE strict about using exact counts
2. Add validation after LLM generation to check if counts match
3. Consider using template-based response for counts, LLM only for narrative

---

## 🟡 Bug #2: Culture Data Inconsistently Displayed

### Symptom
- Turn 1 (Adyen): Shows culture section
- Turn 2 (Databricks): No culture section
- Turn 3 (DataRobot): No culture section

### Evidence
From enrichment logs - culture data exists in all companies but frontend doesn't display

### Root Cause
**Likely Frontend Issue**: Frontend component may not be consistently rendering culture section

**Alternative**: Enrichment might not be consistently adding culture data

### Investigation Needed
1. Check if all enriched companies have `culture_keywords` field
2. Check frontend `CompanyCard.tsx` culture rendering logic
3. Check if enrichment is skipping culture for some companies

---

## ✅ Bug #3: Wrong Company Card Shown for "Tell me about Hugging Face" - FIXED

### Symptom
User asks "Tell me more about Hugging Face"
- Intent correctly classified as `ask_information`
- Response is about Hugging Face (correct)
- But panel still shows DataRobot card (wrong!)

### Evidence
```
Turn 5:
  intent: 'ask_information'
  search_performed: False
  companies_returned: 0
  Response: Info about Hugging Face (CORRECT)
  Frontend: Shows DataRobot card (WRONG - from previous turn)
```

### Root Cause
**File**: `backend/main.py` line 765-772

When intent is `ask_information`, no search is performed, so `panel_data` is `None`.
But frontend still shows previous `panel_data` because it's not explicitly cleared.

```python
# Current logic
panel_data = result.get('panel_data')  # None for ask_information

# Frontend keeps showing old panel_data
```

### Fix Applied ✅
**File**: `backend/main.py` lines 768-775

Implemented explicit panel clearing for non-search intents:

```python
# FIX BUG #3: Explicitly clear panel for non-search intents
search_intents = ['search_companies', 'get_more_results', 'refine_search', 'context_filter']
if current_intent not in search_intents:
    if not panel_data:  # Only if workflow didn't set it
        panel_data = {"action": "clear"}
        logger.info(f"💬 🧹 Clearing panel for non-search intent: {current_intent}")
```

**Status**: ✅ FIXED - Backend now sends explicit `{"action": "clear"}` signal

---

## 🔴 Bug #4: "Which ones have strong career growth" Returns Nothing

### Symptom
User asks "Which ones have strong career growth opportunities?"
- Response: Generic "I'm here to help you discover..." (no useful response)
- No companies shown
- No filtering applied

### Evidence
```
Turn 6:
  user_message: 'Which ones have strong career growth opportunities?'
  intent: ??? (not logged)
  search_performed: ???
  companies_returned: ???
```

### Root Cause
**Need to check logs for this turn** - likely one of:

1. **Intent Misclassification**: Intent detected as `general_helpful` instead of `refine_search`
2. **No Reference Resolution**: "Which ones" not resolved to previous companies
3. **Missing Filter Logic**: Career growth filter not implemented

### Investigation Needed
1. Check what intent was detected for this query
2. Check if `reference_resolver` identified "which ones" reference
3. Check if `context_filter` or enrichment can filter by career growth

### Likely Fix
**File**: `backend/graph/nodes/extraction.py`

Add better pattern matching for filtering questions:
```python
# Patterns that should trigger refine_search
FILTER_PATTERNS = [
    "which ones have",
    "show me the ones with",
    "filter by",
    "only show",
    "those with"
]
```

---

## 🟡 Bug #5: Response Quality Issues

### Symptom
All responses marked with `'quality_issues': ['low_helpfulness']`

### Evidence
```
[2b0e9e54...] Response quality issues: ['low_helpfulness']
```

### Root Cause
**File**: `backend/graph/nodes/response/response.py` line 1071

Helpfulness check is too strict:
```python
helpfulness_indicators = ["you can", "try", "search", "explore", "find", "discover", "ask", "tell me"]
helpfulness_score = sum(1 for indicator in helpfulness_indicators if indicator in response_text.lower()) / len(helpfulness_indicators)

if helpfulness_score < QUALITY_THRESHOLDS["min_helpfulness_score"]:  # 0.7
    quality_issues.append("low_helpfulness")
```

Natural conversational responses don't always include these keywords.

### Fix Required
1. Lower threshold from 0.7 to 0.3
2. Or add more diverse helpfulness indicators
3. Or remove this check entirely (low priority)

---

## Summary of Fixes Needed

| Bug | Priority | File | Fix Complexity | Status |
|-----|----------|------|----------------|--------|
| #0 Turn Classification BROKEN | 🔴🔴🔴 **CRITICAL** | turn_utils.py | **HARD** | ✅ FIXED |
| #1 LLM Count Hallucination | 🔴 HIGH | response.py | Medium | ⏳ TODO |
| #2 Culture Inconsistent | 🟡 MEDIUM | Frontend? | Easy | ⏳ TODO |
| #3 Panel Not Cleared | 🔴 HIGH | main.py | Easy | ✅ FIXED |
| #4 Growth Filter Not Working | 🔴 HIGH | extraction.py / routing | Medium | ⏳ TODO |
| #5 Helpfulness Score | 🟡 LOW | response.py | Easy | ⏳ TODO |

---

## Recommended Fix Order

1. ✅ **Bug #0** (Turn classification BROKEN) - **CRITICAL** - **COMPLETED**
2. ✅ **Bug #3** (Panel not cleared) - Quick fix, high impact - **COMPLETED**
3. ⏳ **Bug #1** (Count hallucination) - Critical UX issue - **NEXT**
4. ⏳ **Bug #4** (Growth filter) - Core functionality
5. ⏳ **Bug #2** (Culture) - Investigate first
6. ⏳ **Bug #5** (Helpfulness) - Low priority

---

**Next Steps**:
1. ✅ **COMPLETED**: Bug #0 (Turn classification) - Multi-turn accumulation now works
2. ✅ **COMPLETED**: Bug #3 (Panel not cleared) - Non-search intents now clear panel
3. ⏳ **TODO**: Fix Bug #1 (Count hallucination) - LLM saying "found 3" when only 1 company
4. ⏳ **TODO**: Fix Bug #4 (Growth filter) - "Which ones have career growth" returns nothing
5. ⏳ **TODO**: Investigate Bug #2 (Culture inconsistency)
