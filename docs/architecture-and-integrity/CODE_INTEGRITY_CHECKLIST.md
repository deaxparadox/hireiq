# Code Integrity Checklist

> **Cadence:** Run this checklist every ~20 commits or before tagging a release.

---

## Backend Checks

### 1. Invariant Tests (MUST PASS)
```bash
cd backend && source venv/bin/activate
pytest tests/invariants/ -v
```
- [ ] `test_clarification_boundary.py` - all green
- [ ] `test_turn_utils_contract.py` - all green
- [ ] `test_turn_utils_ambiguity.py` - all green
- [ ] `test_state_json_safety.py` - all green

### 2. Unit Tests (SHOULD PASS)
```bash
pytest tests/unit/ -v --tb=short
```
- [ ] Core tests pass (turn_utils, industry_change)
- [ ] Note any new failures vs known tech-debt (LLM mocks, career_intelligence fixtures)

### 3. Quick Complexity Scan
```bash
# Check largest backend files haven't grown out of control
wc -l graph/nodes/search/*.py graph/nodes/turn_utils/*.py | sort -n | tail -10
```
- [ ] No single file > 800 lines (split if exceeded)
- [ ] No new god-functions > 100 lines

### 4. Backend Golden Flows (Manual or Script)
Run these via the API or UI:

**Flow A: Multi-Turn Search**
```
→ "Show me fintech companies in Amsterdam"
→ "Only the remote ones"
→ "Which ones sponsor visas?"
→ "Tell me more about the first one"
```
- [ ] Turn 1 returns companies
- [ ] Turns 2-3 filter correctly (not new search)
- [ ] Turn 4 returns enriched company detail

**Flow B: Topic Switch**
```
→ "Show me AI startups in Amsterdam"
→ "What about climate tech in Rotterdam?"
```
- [ ] Turn 2 triggers new search (different SearchContext)

**Flow C: Memory Persistence**
```
→ Save a company, close session
→ Reopen, check saved companies endpoint
```
- [ ] Saved data persists in database

---

## Frontend Checks

### 1. TypeScript Build (MUST PASS)
```bash
cd frontend && npm run build
```
- [ ] Build completes with no errors
- [ ] No new type warnings in build output

### 2. Unit + E2E Smoke Tests
```bash
# If configured:
npm test
npm run e2e
```
- [ ] Core tests pass (or note if test suite not yet configured)

### 3. Quick Component Scan
```bash
# Check largest components haven't grown out of control
wc -l components/**/*.tsx | sort -n | tail -10
```
- [ ] No single component > 500 lines (decompose if exceeded)
- [ ] SavedCompaniesKanban.tsx stays under 900 lines (currently ~855)

### 4. Frontend UI Flows (Manual)

**Flow A: Chat + Companies Panel**
- [ ] Send a search query → companies appear in panel
- [ ] Refinement query → panel updates (not full refresh)
- [ ] Company cards show match reasons, positioning advice

**Flow B: Saved Dashboard + Kanban**
- [ ] Open Saved Companies dashboard
- [ ] All 4 columns render (Interested, Jobs, Shortlist, Connect & Engage)
- [ ] "View Jobs" populates Jobs panel
- [ ] "Shortlist" moves job to Shortlist column
- [ ] "Generate Networking Guidance" populates Connect & Engage
- [ ] Filters work (apply, clear, counts update)

**Flow C: Profile + Settings**
- [ ] Profile modal opens and saves
- [ ] Discover modal filters work
- [ ] No console errors throughout

---

## Summary Checklist

| Area | Check | Status |
|------|-------|--------|
| Backend Invariants | All green | [ ] |
| Backend Unit Tests | Core passing | [ ] |
| Backend Complexity | No bloat | [ ] |
| Backend Flows | A, B, C pass | [ ] |
| Frontend Build | No errors | [ ] |
| Frontend Tests | Core passing | [ ] |
| Frontend Complexity | No bloat | [ ] |
| Frontend Flows | A, B, C pass | [ ] |

**If all boxes checked:** Safe to tag release or continue development.

**If any failures:** Fix before proceeding or document as known issue.

---

## When to Run

- Every ~20 commits
- Before tagging any release (v1.x, v2.x, etc.)
- After major refactors (workflow changes, state schema changes, large component rewrites)
- When onboarding a new contributor (run together to verify setup)
