# Manual Test Scenarios - User Testing Guide

**Date**: 2025-01-24
**Purpose**: Validate fixes for 3 critical issues found during user testing

---

## 🧪 Test Scenario 1: Frontend Caching Bug (Issue #1)

**What Was Fixed**: Frontend no longer displays cached companies from previous searches

### Test Steps:

1. **Clear browser cache first** (IMPORTANT):
   - Open DevTools → Application → Storage → Clear site data
   - Or: Hard refresh (Cmd+Shift+R on Mac, Ctrl+Shift+R on Windows)

2. **Test sequence**:
   ```
   Step 1: Search "fintech companies in netherlands"
   Expected: See Adyen, Mollie, Bunq, etc.

   Step 2: Search "semiconductor companies in netherlands"
   Expected: See Bitfury, Signify, LUMICKS, etc.
   ❌ Should NOT see: Adyen, Mollie (from previous search)

   Step 3: Refresh the page (F5)
   Expected: Conversation history shows, but NO company cards displayed
   ✅ Success if: No stale companies from Step 1 or Step 2
   ```

### Pass Criteria:
- ✅ Step 2 shows ONLY semiconductor companies
- ✅ Step 2 does NOT show any fintech companies
- ✅ Step 3 doesn't resurrect old company cards

---

## 🧪 Test Scenario 2: Sticky Location Context (Issue #3)

**What Was Fixed**: Location context persists across different industry searches

### Test Sequence A: Location Persistence

```
Turn 1: "Show me semiconductor companies in Utrecht, netherlands"
Expected Result:
  - Shows companies in Utrecht/Netherlands region
  - Companies like: TNO, Qorvo, Chroma ATE, Engineering Spirit
  ✅ Check: All companies should be in Netherlands

Turn 2: "Show me more"
Expected Result:
  - Shows MORE semiconductor companies in Utrecht
  ✅ Check: Still Netherlands companies

Turn 3: "Tell me more about Qorvo"
Expected Result:
  - Info response about Qorvo
  - No new search triggered
  ✅ Check: Informational response

Turn 4: "What about finding a role in Computer science"
Expected Result (THE KEY TEST):
  - Shows Computer Science companies in UTRECHT/NETHERLANDS
  - Should see: Microsoft Amsterdam, Google Amsterdam, etc.
  ❌ Should NOT see: NVIDIA California, Microsoft Redmond (US companies)
  ✅ Success if: Location stayed in Netherlands/Utrecht!
```

### Test Sequence B: Location Override

```
Turn 1: "Show me fintech companies in Amsterdam"
Expected:
  - Companies in Amsterdam (Adyen, Mollie, etc.)

Turn 2: "AI startups" (NO location mentioned)
Expected:
  - AI startups in Amsterdam (inherited location)
  ✅ Success if: Still showing Amsterdam/Netherlands companies

Turn 3: "Show me companies in San Francisco"
Expected:
  - Companies in San Francisco (explicit override)
  - Location context now updated to San Francisco
  ✅ Success if: Shows SF companies

Turn 4: "Healthcare companies" (NO location)
Expected:
  - Healthcare companies in San Francisco (inherited from Turn 3)
  ✅ Success if: Still in San Francisco
```

### Pass Criteria:
- ✅ Location persists when not explicitly changed
- ✅ Location updates when user specifies new location
- ✅ Works across different industries

---

## 🧪 Test Scenario 3: Continuation Response Text (Issue #2)

**What Needs Testing**: "Show me more" response text accuracy

### Test Sequence:

```
Turn 1: "Show me semiconductor companies in Utrecht"
Expected:
  - Shows 2-6 companies
  - Note the exact count (e.g., "6 companies")

Turn 2: "Show me more"
Expected Response Text:
  ✅ GOOD: "I found 3 additional companies" or "That brings us to 9 total"
  ❌ BAD: "I found 1 company that aligns with your interests"

Check:
  - Does the text mention "additional" or reference previous results?
  - Does it acknowledge this is a continuation, not new search?
```

### Pass Criteria:
- ✅ Response text mentions "additional" or "more" companies
- ✅ Response acknowledges context of previous search
- ❌ FAIL if: Says generic "1 company" without context

---

## 🧪 Test Scenario 4: Combined Stress Test

**Purpose**: Test all fixes together in realistic conversation

### Complete Conversation:

```
Turn 1: "Show me fintech companies in Berlin"
Expected: Fintech companies in Berlin
Check: Note company names for cache test

Turn 2: "Show me more"
Expected: More fintech companies in Berlin
Check: Response text mentions "additional"?

Turn 3: "What about AI startups?" (NO location)
Expected: AI startups in BERLIN (sticky location)
❌ Should NOT show: US companies
✅ Check: Still in Berlin/Germany

Turn 4: "Refresh page" (F5)
Expected: Conversation history loads
❌ Should NOT show: Cached companies from Turn 1-3
✅ Check: No stale company cards

Turn 5 (After refresh): "Show me healthcare companies"
Expected: Healthcare companies in BERLIN (location preserved across refresh)
✅ Check: Location context survived page refresh

Turn 6: "Actually, show me companies in London"
Expected: Healthcare companies in LONDON (explicit override)
✅ Check: Location changed to London

Turn 7: "E-commerce companies" (NO location)
Expected: E-commerce in LONDON (inherited from Turn 6)
✅ Check: Still in London
```

### Pass Criteria:
- ✅ All 3 fixes working together
- ✅ Location persists across searches
- ✅ No cached companies on refresh
- ✅ Continuation responses make sense

---

## 🧪 Test Scenario 5: Edge Cases

### A. Explicit Location Override

```
Turn 1: "Semiconductor in Utrecht"
Turn 2: "Computer science in Boston" (explicit location change)
Expected: Boston companies, NOT Utrecht
✅ Check: User can override sticky location
```

### B. Multiple Location Changes

```
Turn 1: "AI in San Francisco"
Turn 2: "Fintech in London"
Turn 3: "Healthcare" (no location)
Expected: Healthcare in LONDON (last explicit location)
✅ Check: Inherits most recent location
```

### C. Info Query Doesn't Search

```
Turn 1: "Fintech in Amsterdam"
Turn 2: "What is Series B funding?"
Expected: Info response, no search
✅ Check: Doesn't trigger new search
Turn 3: "Show me more"
Expected: More fintech in Amsterdam
✅ Check: Continues original search, ignores info query
```

---

## 📋 Test Checklist

### Before Testing:
- [ ] Backend server running (`cd backend && source venv/bin/activate && python main.py`)
- [ ] Frontend running (`cd frontend && npm run dev`)
- [ ] Browser cache cleared
- [ ] Fresh browser session (or incognito)

### During Testing:
- [ ] Keep DevTools console open (check for errors)
- [ ] Note exact company names returned
- [ ] Check company locations in results
- [ ] Watch for "🗑️ Removing stale panel_data" logs (if checking browser console)

### After Each Scenario:
- [ ] Did location persist correctly?
- [ ] Were results accurate (correct industry/location)?
- [ ] No cached companies displayed?
- [ ] Response text made sense?

---

## 🎯 Success Criteria

### Issue #1 - Caching (MUST PASS)
- ✅ NO cached companies from previous searches
- ✅ Page refresh doesn't show stale companies
- ✅ Each search shows only fresh results

### Issue #3 - Location Context (MUST PASS)
- ✅ Location persists across industry changes
- ✅ User can explicitly override location
- ✅ Context survives info queries

### Issue #2 - Response Text (SHOULD PASS)
- ✅ Continuation responses mention "additional"
- ✅ Response acknowledges previous results
- ⚠️  If fails: Minor issue, can be improved later

---

## 📝 How to Report Issues

If you find problems, please note:

1. **Which test scenario** failed
2. **Which turn** in the conversation
3. **What you expected** vs **what you saw**
4. **Exact query** you typed
5. **Companies returned** (names and locations)

Example:
```
Scenario: Test 2A - Location Persistence
Turn: Turn 4
Query: "What about finding a role in Computer science"
Expected: Utrecht/Netherlands companies
Got: NVIDIA (California), Microsoft (Washington)
Issue: Location context lost, showed US companies
```

---

## 🚀 Quick Test (5 minutes)

If time is limited, test this minimal scenario:

```
1. Clear cache
2. Search: "fintech in Amsterdam"
3. Search: "semiconductor in Amsterdam"
   ❌ Should NOT see fintech companies
4. Search: "AI startups" (no location)
   ✅ Should see Amsterdam companies
5. Refresh page
   ✅ Should NOT see cached companies
```

---

**Status**: Ready for manual testing
**Estimated Time**: 15-20 minutes for all scenarios
**Priority**: Test Scenarios 1, 2, and 4 first
