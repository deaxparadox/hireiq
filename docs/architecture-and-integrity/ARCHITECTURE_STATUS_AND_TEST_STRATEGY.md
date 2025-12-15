# Architecture Status and Test Strategy

> Last updated: 2024-12-15

This document is the canonical reference for the current system architecture and the test strategy that must be followed for all future changes.

---

## 1. Current Architecture Status

### Backend

The backend is a Python FastAPI application with a LangGraph-based workflow engine:

- **7-node LangGraph workflow** (`workflow_v3.py`) with consolidated nodes: `ingest_and_prepare`, `extract_and_normalize`, `decide_route`, `execute_search`, `filter_context`, `clarify_user`, `generate_response`
- **SearchContext** as the single source of truth for search parameters (industry, location, preferences, constraints)
- **Turn classification** handled exclusively by `graph/nodes/turn_utils/turn_utils.py` using a hybrid approach: deterministic pattern matching (~95%) + small LLM fallback (~5% ambiguous cases)
- **Multi-strategy search** with database-first cascade and grounded search fallback
- **Two-stage company→job search** for saved companies dashboard
- **Memory architecture**: Short-term (SQLite checkpointer) for conversation state, long-term (Postgres/Supabase) for user profiles and saved data

### Frontend

The frontend is a Next.js 15 application with React 19 and TypeScript:

- **Centralized shared types** in `frontend/types/index.ts` (`Company`, `Message`, `PanelData`, `ProfileData`, etc.)
- **SavedCompaniesKanban** decomposed into focused child components: `KanbanCompanyList`, `KanbanJobsPanel`, `KanbanShortlistPanel`, `KanbanNetworkingPanel`
- **Existing E2E smoke tests** in `frontend/e2e/smoke.spec.ts` cover core chat and navigation flows
- **Build**: TypeScript strict mode, all types verified at build time

---

## 2. Test Strategy Going Forward

### Rule 1: Automated Gate (Must Pass Before Merge)

All invariant tests must be green before merging any PR:

| Test File | Guards |
|-----------|--------|
| `test_clarification_boundary.py` | Clarification routing thresholds, intent scoring |
| `test_turn_utils_contract.py` | Turn classification API contract, helper function signatures |
| `test_turn_utils_ambiguity.py` | Ambiguity detection, refinement vs new search signals |
| `test_state_json_safety.py` | State serialization, JSON-safe field values |

**Run with:**
```bash
cd backend && source venv/bin/activate
pytest tests/invariants/ -v
```

These tests guard: state shape, JSON safety, turn classification, routing decisions, and multi-turn context preservation.

### Rule 2: Manual Smoke Tests (Must Run Before Major Releases)

Run these three canonical flows in the real UI before any major release:

#### Flow A: Multi-Turn Search
```
1. "Show me fintech companies in Amsterdam"
2. "Only the remote ones"
3. "Which ones sponsor visas?"
4. "Tell me more about the first one"
```
**Verify:** Results appear after turn 1, filtered correctly by turns 2-3, turn 4 shows enriched company detail.

#### Flow B: Topic Switch + Memory
```
1. "Show me AI startups in Amsterdam"
2. "Show me more like these"
3. "What about climate tech in Rotterdam?"
4. (New session) "Show me similar companies"
```
**Verify:** Turn 3 triggers a new search (not refinement), turn 4 uses long-term memory preferences.

#### Flow C: Saved Dashboard + Kanban
```
1. Save 2-3 companies from chat
2. Open Saved Companies Dashboard
3. Click "View Jobs" on a company
4. Shortlist a job
5. Click "Generate Networking Guidance"
6. Apply and clear industry filter
```
**Verify:** All 4 Kanban columns render correctly, data persists on refresh, no console errors, counts update on filter changes.

**If any of these flows regress, treat it as a release blocker.**

### Rule 3: Tech-Debt Backlog (Not Blocking)

These issues should be fixed when working in related areas, but are not required for day-to-day development:

| Issue | Location | Notes |
|-------|----------|-------|
| LLM mock flakiness | `test_turn_utils_fallback.py` | 3 tests fail due to mock setup |
| Fixture mocking issues | `test_career_intelligence_service.py` | `get_ontology_cache` patch target incorrect |

Fix when convenient. Not blocking as long as invariants + core unit tests are green.

---

## 3. Change Policy

Any change to workflow nodes, routing, or state must follow these rules:

- **Run invariant tests** (`pytest tests/invariants/`) before committing
- **Run the 3 manual flows** if it's a major change to routing, search, or UI
- **Do not add new state fields** without updating `graph/state.py` and relevant tests
- **Do not change `turn_utils` semantics** without updating its regression tests in `tests/unit/test_turn_utils_*.py`
- **Do not modify SearchContext** without verifying multi-turn refinement still works
- **Frontend type changes** must update `frontend/types/index.ts` and ensure `npm run build` passes

---

## Quick Reference: Test Commands

```bash
# Backend invariant tests (MUST pass)
cd backend && source venv/bin/activate
pytest tests/invariants/ -v

# Backend unit tests (should pass)
pytest tests/unit/ -v

# Frontend build check (MUST pass)
cd frontend && npm run build

# Start for manual testing
# Terminal 1: cd backend && source venv/bin/activate && python main.py
# Terminal 2: cd frontend && npm run dev
```
