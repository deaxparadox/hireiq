# Plan: Remove Recruiter Display from Career Advisor Bot

## Overview
Remove all recruiter display functionality from the frontend and backend while maintaining companies-only search and display. This is a clean removal with no replacement features - simply eliminate the recruiter functionality entirely.

## Scope
Based on the comprehensive audit, recruiter functionality exists in:
- **Frontend**: 5 core files + type definitions (minimal integration, easy removal)
- **Backend**: 2 dedicated modules + integration in 3 workflow nodes (moderate removal)
- **Database**: Supabase `recruiters` table will remain untouched (no schema changes)

---

## Implementation Plan

### PHASE 1: Frontend Cleanup (Low Risk, ~100 lines affected)

#### Step 1.1: Delete Dedicated Recruiter Component
**File**: `/frontend/components/chat/InlineRecruiterCard.tsx`
- **Action**: DELETE entire file (30 lines)
- **Reason**: Only used for recruiter rendering, no reuse for companies

#### Step 1.2: Remove Recruiter Rendering from MessageBubble
**File**: `/frontend/components/chat/MessageBubble.tsx`
- **Lines 26-40**: DELETE local `Recruiter` interface (duplicates types.ts)
- **Lines 42-49**: MODIFY `PanelData` interface - remove `recruiters?: Recruiter[]` field
- **Lines 271-285**: DELETE recruiter card rendering section:
  ```tsx
  {/* Recruiters section */}
  {message.panel_data?.recruiters && message.panel_data.recruiters.length > 0 && (
    <div className="space-y-2">
      <h4 className="text-sm font-semibold text-gray-700">
        Recruiters in your industry
      </h4>
      {message.panel_data.recruiters.slice(0, 3).map((recruiter, index) => (
        <InlineRecruiterCard key={index} recruiter={recruiter} />
      ))}
    </div>
  )}
  ```
- **Impact**: Recruiters will no longer appear in chat messages

#### Step 1.3: Simplify Type Definitions
**File**: `/frontend/components/opportunities/types.ts`
- **Line 3**: MODIFY `OpportunityType = 'company' | 'recruiter'` → `OpportunityType = 'company'`
- **Lines 60-71**: DELETE `Recruiter` interface entirely
- **Line 72**: MODIFY `Opportunity = Company | Recruiter` → `Opportunity = Company`
- **Impact**: Removes recruiter type from frontend domain model

#### Step 1.4: Simplify Opportunity Components (Remove Conditional Logic)
These components currently handle both companies AND recruiters via `isCompany` checks. Simplify to companies-only:

**A. OpportunityCard.tsx**
- **Line 22**: DELETE `const isCompany = 'industry' in opportunity;` (no longer needed)
- **Line 23**: CHANGE `accentColor = isCompany ? 'indigo' : 'emerald'` → `accentColor = 'indigo'` (always indigo for companies)
- **Impact**: No type detection needed, always treat as company

**B. OpportunityCardHeader.tsx**
- **Line 16**: DELETE `const isCompany = 'industry' in opportunity;`
- **Lines 17-18**: DELETE type casting for recruiters
- **Lines 61-75**: DELETE recruiter-specific industry badges rendering
- **Lines 164-180**: DELETE recruiter meta display (Users icon, city)
- **Impact**: Only render company header layout

**C. OpportunityDetailsSection.tsx**
- **Line 14**: DELETE `const isCompany = 'industry' in opportunity;`
- **Lines 15-16**: DELETE recruiter type casting
- **Lines 157-236**: DELETE recruiter-specific content section:
  - "About the recruiter"
  - "Industries served"
  - "Contact information" (email, phone, LinkedIn buttons)
- **Impact**: Only render company details

**D. OpportunityValueSection.tsx**
- **Lines 19-26**: SIMPLIFY color logic - remove emerald (recruiter) colors
- **Change**: Always use indigo color scheme for companies
- **Impact**: Consistent styling for companies-only

---

### PHASE 2: Backend Cleanup (Moderate Risk, ~600 lines affected)

#### Step 2.1: Delete Dedicated Recruiter Search Module
**File**: `/backend/graph/nodes/search/recruiters.py`
- **Action**: DELETE entire file (356 lines)
- **Functions removed**:
  - `search_recruiters()`
  - `search_recruiters_by_criteria()`
  - `extract_industries_for_recruiter_search()`
  - `_normalize_recruiter_data()`
  - `_is_company_recruiter()`

#### Step 2.2: Remove Recruiter Integration from Main Search Node
**File**: `/backend/graph/nodes/search/__init__.py`
- **Lines 40-42**: DELETE recruiter imports:
  ```python
  from .recruiters import (
      search_recruiters_by_criteria,
      extract_industries_for_recruiter_search
  )
  ```
- **Lines 114-116**: DELETE recruiter flag from `_determine_search_flags()`
- **Lines 186-192**: DELETE logic to skip recruiter search
- **Lines 213-240**: DELETE `_execute_recruiter_search()` async function
- **Lines 288-318**: SIMPLIFY parallel search - remove recruiter task from `asyncio.gather()`
  - BEFORE: `await asyncio.gather(search_task, recruiter_task)`
  - AFTER: `search_result = await search_task` (no parallel execution needed)
- **Lines 356-362**: DELETE pagination tracking for `shown_recruiter_ids`
- **Impact**: Search node only executes company search

#### Step 2.3: Remove Recruiter Logic from Legacy Search
**File**: `/backend/graph/nodes/search/legacy.py`
- **Lines 3457-3475**: DELETE state updates for recruiters
- **Lines 3548-3623**: DELETE duplicate `_extract_industries_for_recruiter_search()`
- **Lines 3753-3795**: SIMPLIFY parallel search - remove recruiter execution
- **Lines 3840-3886**: DELETE duplicate `search_recruiters()` function
- **Impact**: Legacy search node also companies-only

#### Step 2.4: Clean Up Response Generation
**File**: `/backend/graph/nodes/response/response.py`
- **Lines 404-417**: DELETE recruiter extraction from query_results:
  ```python
  recruiters = query_results.get("recruiters", [])
  panel_data["recruiters"] = recruiters
  ```
- **Lines 515-516**: DELETE `recruiter_count` and `recruiters` from panel_data
- **Lines 712-813**: REMOVE `recruiter_count` from response generation context
  - Update prompt templates to not mention recruiters
  - Example: "I found {company_count} companies and {recruiter_count} recruiters" → "I found {company_count} companies"
- **Line 1055**: UPDATE template responses - remove recruiter mentions
- **Impact**: API responses only include companies in panel_data

#### Step 2.5: Remove State Field
**File**: `/backend/graph/state.py`
- **Line 221**: DELETE `shown_recruiter_ids: Optional[List[str]]` field
- **Impact**: State no longer tracks recruiter pagination

---

### PHASE 3: Test & Documentation Cleanup (Low Priority)

#### Step 3.1: Delete Debug Script
**File**: `/backend/check_recruiters.py`
- **Action**: DELETE entire file (27 lines)

#### Step 3.2: Update Test Files (Optional - Can Skip)
The following test files reference recruiters but can remain as-is (tests will still pass without recruiter functionality):
- `/backend/test_golden_journeys.py`
- `/backend/tests/workflow/test_golden_conversations.py`
- `/backend/tests/api/test_chat_contracts.py`
- `/backend/tests/unit/test_turn_utils_ambiguity.py`
- `/backend/seed_test_data.py`

**Recommendation**: Leave these files unchanged unless specific tests fail. Most tests are mocked and won't be affected.

#### Step 3.3: Update Marketing/Landing Pages (Optional)
The following frontend files mention recruiters in marketing copy:
- `/frontend/components/landing/Navbar.tsx`
- `/frontend/components/landing/SocialProofSection.tsx`
- `/frontend/components/landing/WhyBetterSection.tsx`
- `/frontend/components/landing/HowItWorksSection.tsx`
- `/frontend/components/settings/DiscoverModal.tsx`
- `/frontend/components/settings/UpgradePlanModal.tsx`
- `/frontend/components/settings/SettingsModal.tsx`
- `/frontend/components/dashboard/SavedCompaniesKanban.tsx`

**Recommendation**: Update marketing copy to remove recruiter mentions, but this is LOW PRIORITY (doesn't affect functionality).

---

## Execution Order (Sequential)

1. **Frontend First** (PHASE 1) - Safe to do first, won't break backend
2. **Backend Second** (PHASE 2) - Clean up after frontend is done
3. **Tests & Docs** (PHASE 3) - Optional cleanup

**Rationale**: Frontend removal is low-risk and isolated. Backend can continue returning recruiter data harmlessly until backend cleanup is complete.

---

## Risk Assessment

### Low Risk Changes:
- Deleting `InlineRecruiterCard.tsx` (unused after MessageBubble changes)
- Removing recruiter rendering from `MessageBubble.tsx`
- Deleting `recruiters.py` module
- Removing `shown_recruiter_ids` state field

### Medium Risk Changes:
- Simplifying opportunity component conditional logic (thorough testing needed)
- Modifying search node parallel execution (ensure no race conditions)
- Updating response generation templates (verify prompts don't break)

### No Risk (No Changes Needed):
- Supabase `recruiters` table remains (no schema migration)
- Existing test files (most are mocked, won't be affected)

---

## Testing Checklist

After implementation, verify:

### Frontend:
- [ ] Company cards render correctly (no visual regressions)
- [ ] No console errors about missing `Recruiter` type
- [ ] Chat messages only show companies section
- [ ] Opportunity cards use indigo accent color consistently
- [ ] Details section only shows company-specific fields

### Backend:
- [ ] `/chat` endpoint returns panel_data without `recruiters` field
- [ ] Search only executes company search (no recruiter queries)
- [ ] Response generation messages don't mention recruiters
- [ ] No errors about missing `shown_recruiter_ids` in state
- [ ] Test query: "Show me companies in fintech" → only companies returned

### Integration:
- [ ] End-to-end test: "I'm a product manager in tech, show me opportunities"
  - Should return ONLY companies
  - Chat should display ONLY company cards
  - No recruiter mentions in response

---

## Rollback Plan

If issues arise during removal:

1. **Frontend rollback**: Restore deleted files from git
   ```bash
   git checkout HEAD -- frontend/components/chat/InlineRecruiterCard.tsx
   git checkout HEAD -- frontend/components/chat/MessageBubble.tsx
   git checkout HEAD -- frontend/components/opportunities/types.ts
   ```

2. **Backend rollback**: Restore deleted modules
   ```bash
   git checkout HEAD -- backend/graph/nodes/search/recruiters.py
   git checkout HEAD -- backend/graph/nodes/search/__init__.py
   ```

3. **Complete rollback**: Reset to commit before removal
   ```bash
   git reset --hard <commit-before-removal>
   ```

---

## Files Summary

### Files to DELETE (2):
1. `/frontend/components/chat/InlineRecruiterCard.tsx`
2. `/backend/graph/nodes/search/recruiters.py`

### Files to MODIFY (11):
1. `/frontend/components/chat/MessageBubble.tsx`
2. `/frontend/components/opportunities/types.ts`
3. `/frontend/components/opportunities/OpportunityCard.tsx`
4. `/frontend/components/opportunities/OpportunityCardHeader.tsx`
5. `/frontend/components/opportunities/OpportunityDetailsSection.tsx`
6. `/frontend/components/opportunities/OpportunityValueSection.tsx`
7. `/backend/graph/nodes/search/__init__.py`
8. `/backend/graph/nodes/search/legacy.py`
9. `/backend/graph/nodes/response/response.py`
10. `/backend/graph/state.py`
11. `/backend/check_recruiters.py` (optional - can delete)

### Optional Updates (8 marketing pages):
- Navbar, SocialProof, WhyBetter, HowItWorks sections
- Settings modals
- Discover modal
- Kanban dashboard

---

## Estimated Impact

- **Lines Removed**: ~600-700 lines total
  - Frontend: ~100 lines
  - Backend: ~500-600 lines
- **Files Deleted**: 2
- **Files Modified**: 11 core files
- **Complexity**: Medium (requires careful testing of conditional logic removal)
- **Breaking Changes**: None (only removes feature, doesn't change existing functionality)

---

## Re-Addition Guide

If you need to restore recruiter functionality in the future, use this document as a reverse guide:

### Step 1: Restore Backend Modules
1. Restore `/backend/graph/nodes/search/recruiters.py` with all search functions
2. Re-import recruiter functions in `/backend/graph/nodes/search/__init__.py`
3. Add back recruiter parallel search execution with `asyncio.gather()`
4. Restore `shown_recruiter_ids` state field in `/backend/graph/state.py`
5. Add recruiter extraction back to response generation in `/backend/graph/nodes/response/response.py`

### Step 2: Restore Frontend Types and Components
1. Restore `Recruiter` interface in `/frontend/components/opportunities/types.ts`
2. Add back `OpportunityType = 'company' | 'recruiter'`
3. Restore `/frontend/components/chat/InlineRecruiterCard.tsx` component
4. Add recruiter rendering back to `MessageBubble.tsx`

### Step 3: Restore Conditional Logic
1. Add back `isCompany` checks in opportunity components
2. Restore recruiter-specific rendering in `OpportunityCardHeader.tsx`
3. Add recruiter details section back to `OpportunityDetailsSection.tsx`
4. Restore emerald color scheme for recruiters in `OpportunityValueSection.tsx`

### Step 4: Test Thoroughly
- Test recruiter search queries
- Verify recruiter cards render correctly
- Check recruiter-specific fields display properly
- Validate parallel search execution works
- Test pagination with shown_recruiter_ids
