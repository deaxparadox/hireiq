# Technical Debt & Refactoring Plan

> **Last updated:** 2025-11-29
> **Status:** Migrated to MASTER_PLAN.md

---

## Migration Notice

This document has been consolidated into **`MASTER_PLAN.md`** which now contains:
- All technical debt items
- Architecture refactor status (Phases 1-5)
- LangGraph best practices gaps (2024-2025 audit)
- Data pipeline normalization strategy
- Implementation priority matrix

**Please refer to `MASTER_PLAN.md` for the current state of all engineering work.**

---

## Task Summary (Quick Reference)

| Task | Description | Status |
|------|-------------|--------|
| Task 1 | Fix Ontology Synonyms Flow | ✅ COMPLETED |
| Task 2 | Break Up search.py | ✅ COMPLETED (2025-11-29) |
| Task 3 | Ontology Term Matching | ⚠️ PARTIAL → See MASTER_PLAN.md §6.1 |
| Task 4 | Architecture Audit | ⚠️ PARTIAL → See MASTER_PLAN.md §3.2 |

---

## Task 1: Fix Ontology Synonyms Flow - ✅ COMPLETED

### Problem
Recruiter/company search returns 0 results due to ontology term mismatch:
- User: "fintech" → normalized to "Financial Technology"
- Database has "Fintech" (raw term) → no match

### Root Cause Analysis

**Three issues found and fixed:**

1. **Wrong import in normalization.py (FIXED)**
   - Line 524: `from backend.graph.state import initialize_active_context`
   - Changed to: `from graph.state import initialize_active_context`
   - This caused `ModuleNotFoundError` which made normalization fail

2. **Missing TypedDict field in state.py (FIXED)**
   - `normalization_metadata` was being set in normalization.py but NOT declared in `ConversationState` TypedDict
   - LangGraph does not persist fields not declared in the TypedDict
   - Added `normalization_metadata: Dict[str, Any]` to state.py line 118

3. **List index out of range in _fast_industry_lookup (FIXED)**
   - Lines 194-195 had fragile code:
     ```python
     # BROKEN: Fails when naics_codes is empty list []
     "naics_code": industry_data.get('naics_codes', [None])[0],
     ```
   - Fixed to safely check list before indexing:
     ```python
     naics_codes = industry_data.get('naics_codes', [])
     "naics_code": naics_codes[0] if naics_codes else None,
     ```

### Verification
After all fixes:
- Query: "find me fintech recruiters"
- Result: Companies: 4, Recruiters: 2
- Synonyms flowing correctly: `['fintech', 'financial technology', 'payments', 'digital banking', 'banking tech', 'banking technology']`

---

## Task 2: Break Up search.py - ✅ COMPLETED (2025-11-29)

**See:** `MASTER_PLAN.md` §3.1

### Completed Structure
```
backend/graph/nodes/
├── search.py                 # Main orchestrator (imports from modules)
├── search_config.py          # Configuration
├── search_recruiters.py      # Recruiter search logic (~200 lines)
├── search_scoring.py         # Scoring functions (~650 lines)
└── search_utils.py           # Shared utilities (~300 lines)
```

### Test Results (2025-11-29)
- 8/12 search tests passed
- 53 companies found, 22 recruiters found across all test queries
- Modular structure maintained while preserving backward compatibility

---

## Task 3: Ontology Term Matching - ⚠️ PARTIAL

**See:** `MASTER_PLAN.md` §6.1 and `company-enrichment-tool/docs/ENTITY_NORMALIZATION.md`

### The Problem
User says "fintech" but database has "Fintech" or "Financial Technology" - mismatch.

### Industry Standard: Use BOTH approaches

**Option A: Index-Time Normalization**
- Normalize data when ingesting into database
- E.g., store both "Fintech" AND "Financial Technology" in recruiters table
- **Where**: company-enrichment-tool (during data pipeline)
- **Status**: ⏳ PENDING - See `company-enrichment-tool/docs/ENTITY_NORMALIZATION.md`

**Option B: Query-Time Expansion**
- Expand search queries with synonyms at search time
- E.g., search for ["Financial Technology", "Fintech", "Payments", ...]
- **Where**: normalization.py (flow synonyms) + search.py (use them)
- **Status**: ✅ COMPLETED (Task 1 fixes)

---

## Task 4: Architecture Audit - ⚠️ PARTIAL

**See:** `MASTER_PLAN.md` §3.2

### Issues Status

| Issue | Description | Status |
|-------|-------------|--------|
| 4.1 | State Fields Used But Not Declared | ✅ DONE |
| 4.2 | Fragile List/Dict Access Patterns | ✅ DONE (2025-11-29) |
| 4.3 | Pre-Normalization in Extraction Node | ✅ DONE (Phase 3 refactor) |
| 4.4 | Complex Data Flow Documentation | ⏳ PENDING |
| 4.5 | Silent Error Handling | ⚠️ PARTIAL |

---

## New Items (from LangGraph Audit)

These items were identified during the 2024-11-29 LangGraph best practices audit:

| Item | Priority | Status |
|------|----------|--------|
| Fix normalization_metadata structure mismatch | P0 | ⏳ PENDING |
| Add message summarization | P0 | ⏳ PENDING |
| Implement LangGraph Store for long-term memory | P1 | ✅ DONE (2025-11-29) |
| Separate memory types (semantic/episodic/procedural) | P2 | ✅ DONE (2025-11-29) |

**See:** `MASTER_PLAN.md` for full details on these items.

---

## Files Reference

| File | Purpose | Status |
|------|---------|--------|
| `MASTER_PLAN.md` | Consolidated engineering plan | ✅ Active |
| `backend/ARCHITECTURE_REFACTOR_PLAN.md` | Phase 1-5 refactor details | ✅ Complete |
| `company-enrichment-tool/docs/ENTITY_NORMALIZATION.md` | Data pipeline normalization | ⏳ Implementation needed |
