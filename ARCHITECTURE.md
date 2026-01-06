# Career Advisor Bot - System Architecture

**Version:** 6.3 (Explicit vs Profile Filter Contract)
**Last Updated:** 2025-01-07
**Status:** Production-Ready ✅ Fully Audited

> **Architecture Update (2025-01-07):** Explicit vs Profile filter contract: query/UI fields → hard filters, profile fields → soft preferences (scoring only). Prevents profile from collapsing results. Routes extracted to 6 files in `routes/`.
>
> **Previous (2025-01-06):** Directory restructure: `graph/nodes/` → `graph/components/`, `graph/nodes_v3/` → `graph/workflow/nodes/`. Services reorganized by domain. Unified search pipeline (`core_search_service.py`) with three-tier classification (A/B/C).

---

## Quick Visual Summary

```
    USER TYPES: "Show me fintech companies in Amsterdam"
                              │
                              ▼
    ┌─────────────────────────────────────────────────────────────────┐
    │                      FRONTEND (Next.js)                         │
    │  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐             │
    │  │   Chat UI   │  │  Company    │  │  Profile    │             │
    │  │  messages   │  │   Cards     │  │   Modal     │             │
    │  └──────┬──────┘  └─────────────┘  └─────────────┘             │
    └─────────┼───────────────────────────────────────────────────────┘
              │ HTTP POST /chat
              ▼
    ┌─────────────────────────────────────────────────────────────────┐
    │                      BACKEND (FastAPI)                          │
    │                                                                 │
    │   ┌─────────────────────────────────────────────────────────┐  │
    │   │              LANGGRAPH WORKFLOW ENGINE                   │  │
    │   │                                                          │  │
    │   │   Message → [7 Processing Nodes] → Response + Companies  │  │
    │   │                                                          │  │
    │   │   ┌──────────┐  ┌──────────┐  ┌──────────┐              │  │
    │   │   │ EXTRACT  │→ │NORMALIZE │→ │  SEARCH  │→ RESPOND     │  │
    │   │   │ (Gemini) │  │(Ontology)│  │(Supabase)│              │  │
    │   │   └──────────┘  └──────────┘  └──────────┘              │  │
    │   └─────────────────────────────────────────────────────────┘  │
    │                                                                 │
    └─────────────────────────────────────────────────────────────────┘
              │
              ▼
    ┌─────────────────────────────────────────────────────────────────┐
    │                      DATABASES                                  │
    │                                                                 │
    │   ┌─────────────────┐  ┌─────────────────┐  ┌───────────────┐  │
    │   │    SUPABASE     │  │     SQLITE      │  │   JSON FILES  │  │
    │   │   (PostgreSQL)  │  │  (Checkpoints)  │  │  (Ontologies) │  │
    │   │                 │  │                 │  │               │  │
    │   │  • Companies    │  │ • Conversation  │  │ • Industries  │  │
    │   │    (29 cols)    │  │   State         │  │ • Skills      │  │
    │   │  • Profiles     │  │ • Short-term    │  │ • Professions │  │
    │   │                 │  │   Memory        │  │               │  │
    │   └─────────────────┘  └─────────────────┘  └───────────────┘  │
    │                                                                 │
    └─────────────────────────────────────────────────────────────────┘
```

---

## Table of Contents

1. [What Does This System Do?](#1-what-does-this-system-do)
2. [Technology Stack](#2-technology-stack)
3. [System Architecture](#3-system-architecture)
4. [Cross-Surface Contracts](#4-cross-surface-contracts)
   - 4.1 Tiered Company Classification
   - 4.2 Company Identity Contract
   - 4.3 Search & Tiering Policy (Matches vs Chat)
   - 4.4 Explicit vs Profile Filter Contract (v6.3)
5. [LangGraph Workflow](#5-langgraph-workflow)
   - 5.4 Domain Layer Architecture
   - 5.9 Intent Precedence Layer (v4.0)
   - 5.10 Data-Aware Filtering (v5.0)
6. [Memory Architecture](#6-memory-architecture)
7. [Ontology System](#7-ontology-system)
8. [Data Flow Example](#8-data-flow-example)
9. [User Profile & GTM Workflow](#9-user-profile--gtm-workflow)
10. [Services Architecture](#10-services-architecture)
    - 10.1 Services Inventory
    - 10.2 Service Dependency Graph
    - 10.3 Utilities Layer
11. [File Structure](#11-file-structure)
12. [API Reference](#12-api-reference)
13. [Quick Start Guide](#13-quick-start-guide)
14. [Architecture Evolution](#14-architecture-evolution)
15. [Deprecated Code](#15-deprecated-code)
16. [Major Entry Points by File](#16-major-entry-points-by-file)
17. [Frontend Architecture](#17-frontend-architecture)
18. [Related Documentation](#18-related-documentation)

---

## 1. What Does This System Do?

The Career Advisor Bot is an AI-powered career guidance platform that helps users:

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         USER JOURNEY                                         │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│    1. USER CHATS                2. AI UNDERSTANDS            3. RESULTS     │
│    ────────────                 ────────────────             ───────────    │
│                                                                              │
│    "I'm a Python               Intent: search_companies      ┌────────────┐ │
│     developer looking    →     Industry: Technology      →   │ Company A  │ │
│     for fintech jobs           Location: Amsterdam           │ Match: 94% │ │
│     in Amsterdam"              Role: Developer               ├────────────┤ │
│                                Skills: Python                │ Company B  │ │
│                                                               │ Match: 91% │ │
│                                                               └────────────┘ │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

**Key Features:**
- Multi-turn conversations (remembers context across messages)
- Smart entity extraction (understands industries, locations, skills)
- Company matching with relevance scoring and conditional enrichment
- Profile building from conversation
- **Career Intelligence** (skill gap analysis, career path projection, industry fit scoring)

---

## 2. Technology Stack

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         TECHNOLOGY STACK                                     │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  LAYER              TECHNOLOGY              PURPOSE                          │
│  ─────              ──────────              ───────                          │
│                                                                              │
│  Frontend           Next.js 15              Web application                  │
│                     React 19                UI components                    │
│                     TypeScript              Type safety                      │
│                     Tailwind CSS            Styling                          │
│                                                                              │
│  Backend            FastAPI                 REST API server                  │
│                     Python 3.9+             Programming language             │
│                     LangGraph               AI workflow orchestration        │
│                     Google Gemini           LLM for understanding            │
│                                                                              │
│  Database           Supabase                Companies, profiles (cloud)      │
│                     SQLite                  Conversation state (local)       │
│                     JSON Files              Ontology definitions             │
│                                                                              │
│  Auth               Supabase Auth           User authentication              │
│                     JWT Tokens              Session management               │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 3. System Architecture

### 3.1 The Three-Layer Architecture (Summary)

See **Quick Visual Summary** above for the canonical architecture diagram.

| Layer | Technology | Purpose |
|-------|------------|---------|
| **Presentation** | Next.js 15, React 19, TypeScript, Tailwind CSS | Chat UI, Results Panel, Profile Modal |
| **Business Logic** | Python, FastAPI, LangGraph, Google Gemini | 7 composite workflow nodes (extract → normalize → route → search/filter/clarify → respond) |
| **Data** | Supabase (PostgreSQL), SQLite (checkpoints), JSON ontologies | Companies, profiles, jobs, saved items, conversation state, taxonomy definitions |

### 3.2 Companies Database Schema (29 columns)

**Cleaned December 2024:** Removed 19 phantom columns that were never populated.

| Category | Columns |
|----------|---------|
| **Identity** | `id`, `name`, `description`, `website`, `logo_url` |
| **Classification** | `industries`, `company_type`, `employee_count`, `founded` |
| **Location & Work** | `location`, `work_env_type`, `working_language` |
| **Hiring** | `visa_sponsorship`, `required_skills`, `tech_stack`, `active_job_count`, `career_page_urls` |
| **Compensation** | `salary_ranges`, `perks`, `revenue_band` |
| **Culture** | `culture_keywords`, `diversity_inclusion` |
| **Financial** | `funding_status`, `recent_layoffs` |
| **Reviews** | `review_scores` |
| **Metadata** | `created_at`, `updated_at`, `confidence_scores`, `data_sources` |

---

## 4. Cross-Surface Contracts

This contract applies across all user-facing surfaces.

### 4.1 Tiered Company Classification (As-Built)

```
Tier computation:
  Companies + Jobs (DB)
          |
          v
  Tiering Orchestration Layer
          |
          v
  TieredCompany { tier, has_open_jobs }
```

Tiers:
  A = verified company with matching jobs
  B = verified company without matching jobs
      - B(open): has_open_jobs = true
      - B(closed): has_open_jobs = false
  C = unverified company

Consumption:
  - Matches / Browse: ordering + filtering
  - Chat (Explore): ordering + labeling
  - Saved / Kanban: labeling + grouping
  - View Jobs: verified-only gate (404 otherwise)

Ordering invariant (backend-authoritative):
  A → B(open) → B(closed) → C

Contract enforcement:
  - `assert_tier_contract()` validates tier field invariants
  - Dev (DEBUG=true): raises AssertionError on violation
  - Prod (DEBUG=false): logs error only, does not mutate
  - Called on: save company, browse results

View Jobs gating:
  - Tier C companies return 404 (no company_id in DB)
  - Frontend disables "View Jobs" button preemptively

### 4.2 Company Identity Contract (2024-12-25)

**Purpose:** Guarantee that DB companies preserve their identity through the entire pipeline.

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                     COMPANY IDENTITY INVARIANTS                              │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  IF company has company_id (from DB):                                        │
│    • source MUST be "db" (never "llm")                                      │
│    • tier MUST be "A" or "B" (never "C")                                    │
│    • company_id MUST be preserved through all transforms                    │
│                                                                              │
│  IF company has NO company_id (LLM-generated):                              │
│    • source MUST be "llm"                                                    │
│    • tier MUST be "C"                                                        │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

#### Source Normalization

**Problem Solved:** `legacy.py` set `source="database"` but tiering checked `source=="db"`,
causing all DB companies to be misclassified as Tier C.

**Solution:** Normalize all source variants to canonical values:

| Input Source | Normalized To | Notes |
|--------------|---------------|-------|
| `"db"` | `"db"` | Already canonical |
| `"database"` | `"db"` | Legacy value |
| `"grounded_search"` | `"db"` | Grounded search results |
| `"supabase"` | `"db"` | Direct DB queries |
| `"llm"` | `"llm"` | Already canonical |
| `"llm_generated"` | `"llm"` | Legacy value |
| `None` + `company_id` | `"db"` | Trust the ID |
| `None` + no ID | `"llm"` | Assume LLM-generated |
| `unknown` + `company_id` | `"db"` | Trust the ID |

**Implementation:** `_normalize_source()` in `services/tiering/company_tiering_service.py:27-56`

#### Enrichment Merge Contract

**Problem Solved:** Name-based merge could lose DB identity fields when enrichment
data overwrote original company data.

**Solution:** Stable join key pattern with explicit field preservation:

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                      ENRICHMENT MERGE RULES                                  │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  1. JOIN KEY PRIORITY:                                                       │
│     • Primary: company_id or id (for DB companies)                          │
│     • Fallback: normalized name (for LLM-only companies)                    │
│                                                                              │
│  2. MERGE DIRECTION:                                                         │
│     Start with DB company dict → Overlay enrichment fields only             │
│     NEVER replace DB dict with enriched dict                                │
│                                                                              │
│  3. FIELD CATEGORIES:                                                        │
│     IDENTITY (never overwrite):                                              │
│       id, company_id, source, name, website, location, industries,          │
│       description, company_type, size, employee_count, founded              │
│                                                                              │
│     ENRICHMENT (can overlay):                                                │
│       match_reasons, positioning_advice, career_intelligence,               │
│       skill_match_score, industry_fit_score, key_insights                   │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

**Implementation:** `_check_and_add_panel_data()` in `graph/components/response/response.py:251-350`

#### Runtime Assertions

Three assertion points enforce the contract:

| Location | Assertion | Fires When |
|----------|-----------|------------|
| **Post-merge** (response.py) | `company_id` preserved after enrichment merge | `company_id` lost during merge |
| **Post-tiering** (execute_search.py) | DB company cannot have `source="llm"` | Normalization failed |
| **Post-tiering** (execute_search.py) | DB company cannot have `tier="C"` | Classification failed |

**Behavior:**
- **Dev (DEBUG=true):** `AssertionError` raised immediately
- **Prod (DEBUG=false):** Error logged, assertion skipped

#### Key Files

| File | Purpose |
|------|---------|
| `services/tiering/company_tiering_service.py:27-56` | `_normalize_source()` function |
| `services/tiering/company_tiering_service.py:185-195` | Tiering classification using normalized source |
| `graph/components/response/response.py:251-350` | Stable join key merge pattern |
| `graph/workflow/nodes/execute_search.py:87-111` | Post-tiering invariant assertions |
| `graph/components/search/legacy.py:1449,2351,2529` | Canonical source values at producer |
| `tests/invariants/test_tiering_source_contract.py` | 17 regression tests |

#### Verification

```bash
# Run invariant tests
cd backend && source venv/bin/activate
pytest tests/invariants/test_tiering_source_contract.py -v

# Manual verification: search should show DB companies as Tier A/B
# curl POST /chat with "fintech companies in amsterdam"
# Response panel_data.companies should have tier="A"|"B", source="db", company_id=<uuid>
```

### 4.3 Search & Tiering Policy (As Implemented 2024-12-26)

**Purpose:** Document the DB-first policy for both user-facing surfaces (Matches and Chat).

#### Surface Comparison Table

| Aspect | Matches (`/api/companies/matches`) | Chat (`/chat`) |
|--------|-----------------------------------|----------------|
| **Trigger** | Profile-driven (user profile fields) | Query-driven (user message) |
| **Authentication** | Required (401 if unauthenticated) | Optional |
| **Industry Mode** | `strict_industry=True` (no expansion) | Standard expansion allowed |
| **DB-First** | Tier A/B only; Tier C **only** if DB empty | Tier A/B first; Tier C supplements if `<10` results |
| **Enrichment** | Always applied | Always applied |
| **Save/Heart** | Enabled (all have `company_id`) | Enabled only if `company_id` exists |
| **Code Location** | `main.py:1664-1870` | `graph/workflow/nodes/execute_search.py:168-213` |

#### A) Matches Surface (`/api/companies/matches`)

**Endpoint:** `GET /api/companies/matches` (`backend/main.py:1664-1870`)

**Behavior:**
1. **Auth Guard** (lines 1688-1691): Returns 401 if not authenticated
2. **Profile Validation** (lines 1704-1710): Returns 400 if `target_industry` missing
3. **Strict Industry** (line 1750): `search_context["strict_industry"] = True`
4. **Canonical Search** (line 1762): Calls `search_companies()` from DB pipeline
5. **Tiering** (lines 1767-1793): `compute_company_tiers()` → Tier A/B only; Tier C fallback only if DB empty
6. **DB-First Assertion** (lines 1798-1805): In DEBUG mode, asserts all Tier A/B have `company_id`

**Invariants:**
- All companies have `company_id` (DB-backed)
- `strict_industry=True` prevents semantic expansion
- Tier C only appears when DB has zero matches

**Code Pointers:**
| Behavior | File | Lines |
|----------|------|-------|
| Auth guard | `main.py` | 1688-1691 |
| strict_industry=True | `main.py` | 1750 |
| DB-first assertion | `main.py` | 1798-1805 |
| Tiering call | `main.py` | 1776-1780 |

#### B) Chat Surface (`/chat`)

**Endpoint:** `POST /chat` → workflow → `execute_search_node` (`backend/graph/workflow/nodes/execute_search.py:134-245`)

**Behavior:**
1. **Search Execution** (line 162): Calls `search_companies_supabase()` (multi-strategy)
2. **Tiering** (line 174): `_apply_tiering()` → Tier A/B/C classification
3. **DB-First Selection** (lines 176-212):
   ```
   MIN_RESULTS = 10
   IF tier_ab exists:
       final = tier_ab[:10]
       IF len(final) < 10 AND tier_c exists:
           final.extend(tier_c[:needed])  # Supplement only
   ELIF tier_c exists:
       final = tier_c[:10]  # DB empty fallback
   ```
4. **Post-Tiering Invariant** (lines 93-116): Asserts DB companies never have `source="llm"` or `tier="C"`

**Invariants:**
- Tier A/B always appear before Tier C in results
- Once Tier C starts at index `k`, no A/B appears at index `>k`
- DB companies (`company_id` present) never have `tier="C"` or `source="llm"`
- Tier C companies never have `company_id`

**Code Pointers:**
| Behavior | File | Lines |
|----------|------|-------|
| DB-first selection | `execute_search.py` | 176-212 |
| MIN_RESULTS constant | `execute_search.py` | 179 |
| Post-tiering invariant | `execute_search.py` | 93-116 |
| Tiering call | `execute_search.py` | 174 |

#### C) Save Button Capability

**File:** `frontend/components/opportunities/OpportunityCardHeader.tsx:206-254`

**Rule:** Save button is **gated by `company_id` presence**, not tier label.

```typescript
// Line 209
const canSave = Boolean(company?.company_id);

if (!canSave) {
    // Show disabled heart with tooltip (lines 211-228)
}
```

**Rationale:** `company_id` is the hard capability flag. Tier C companies have no `company_id` and cannot be saved. This ensures only verified (DB-backed) companies can enter the saved/kanban workflow.

#### D) Contracts & Invariant Tests

| Contract | Test File | Invariants Covered |
|----------|-----------|-------------------|
| Chat DB-First | `tests/invariants/test_chat_db_first_contract.py` | 5 invariants: session_id, company_id→tier A/B, Tier C→no company_id, ordering, fallback |
| Matches Profile-Driven | `tests/invariants/test_matches_profile_driven_contract.py` | 8 invariants: auth, profile, strict_industry, DB-backed, tier, request_id, enriched |
| Tiering Source | `tests/invariants/test_tiering_source_contract.py` | 17 tests: source normalization, identity preservation |
| Industry Strictness | `tests/invariants/test_industry_strictness_contract.py` | strict_industry skips expansion |

**Run All Contract Tests:**
```bash
cd backend && source venv/bin/activate
pytest tests/invariants/ -v
```

### 4.4 Explicit vs Profile Filter Contract (v6.3)

**Purpose:** Distinguish between hard requirements (explicit) and soft preferences (profile) to prevent profile fields from collapsing results to zero.

```
┌─────────────────────────────────────────────────────────────┐
│              FILTER STRATEGY (v6.3)                          │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  SOURCE          FILTER TYPE      BEHAVIOR                   │
│  ──────          ───────────      ────────                   │
│  Query/UI        HARD             Exclude non-matches        │
│  Profile         SOFT             Boost score, never exclude │
│                                                              │
├─────────────────────────────────────────────────────────────┤
│  /chat:   hard_filter_fields = [explicit query fields only]  │
│  /browse: hard_filter_fields = [industry, location]          │
│           soft_preferences   = [company_type, visa, etc.]    │
└─────────────────────────────────────────────────────────────┘
```

**Invariants:**
- Profile preference fields never appear in `hard_filter_fields`
- `retrieval_metadata.hard_filter_fields` exposed for debugging
- `retrieval_metadata.soft_preferences` contains profile-derived fields

**Test:** `tests/invariants/test_unified_search_contract.py` (5 tests)

---

## 5. LangGraph Workflow

### 5.1 The Node Pipeline (How Messages Get Processed)

> **Note:** The implementation uses **7 composite LangGraph nodes**. See Section 5.2 for the runtime node table.

```
ingest_and_prepare → extract_and_normalize → decide_route
                                                    │
                    ┌───────────────────────────────┼───────────────────┐
                    ▼                               ▼                   ▼
              execute_search              filter_context          clarify_user
                    │                               │                   │
                    └───────────────────────────────┴───────────────────┘
                                                    │
                                                    ▼
                                          generate_response → END
```

**Routing Logic:** `decide_route` selects one of four paths:
- **SEARCH**: New search with criteria → `execute_search`
- **FILTER**: Refine existing results → `filter_context`
- **CLARIFY**: Missing required info → `clarify_user`
- **RESPOND**: Info query or greeting → `generate_response`

### 5.2 Node Quick Reference (v3.0)

**Workflow v3.0:** 7 composite nodes (refactored from 16).

| # | Composite Node | Original Nodes Merged | What It Does | LLM Usage |
|---|----------------|----------------------|--------------|-----------|
| 1 | `ingest_and_prepare` | check_user + clear_turn_state | Entry point, user ID, state init | None |
| 2 | `extract_and_normalize` | extraction + normalization + context_memory | Extract raw tokens → canonicalize with keys → update context | Gemini Flash |
| 3 | `decide_route` | semantic_parser + action_inference + reference_resolver + hybrid_routing | Determine next action | None (95%), Gemini (5%) |
| 4 | `execute_search` | search + post_search_context | Multi-strategy search cascade | Gemini (grounded) |
| 5 | `filter_context` | context_filter | Filter shown companies for refinements | None |
| 6 | `clarify_user` | clarification | Generate clarification questions | Gemini Flash |
| 7 | `generate_response` | enrichment + response_generation + feedback | Enrich, respond, log telemetry | Gemini Flash |

**Node 2 Detail (`extract_and_normalize`):**
- **Extraction**: Preserves raw tokens in `raw_extractions` (e.g., "fintech")
- **Normalization**: Canonicalizes to `normalized_fields` + returns `normalized_keys` for graph joins
- **Context Memory**: Updates search context for multi-turn refinement

**v3.0 Benefits:**
- **56% fewer nodes** (7 vs 16) with clearer execution paths
- **Semantically coherent nodes** - each does one conceptual task
- **Zero breaking changes** to API or state management

**Legacy Node Mapping:** For detailed mapping of original 16 nodes to 7 composite nodes, see `docs/NODE_REDUCTION_IMPLEMENTATION.md`

### 5.3 State Contract (ConversationState)

**Canonical Schema:** `backend/graph/state.py`

**Key Fields by Node:**
- **Extraction**: `raw_extractions` (surface forms), `extraction_metadata` (intent, confidence)
- **Normalization**: `normalized_fields` (canonical display names), `normalized_keys` (ontology join keys—never computed from names)
- **Search**: `query_results`, `enriched_results`, `shown_companies` (UI state)
- **Response**: `response`, `panel_data`, `response_metadata`
- **Cross-Node**: `conversation_context` (multi-turn), `active_context` (sticky filters), `profile`

**Key Invariant:** `normalized_keys` contains ontology dictionary keys (e.g., `"finance_insurance"`), never computed from canonical names. This guarantees graph join correctness.

### 5.4 Services-First Architecture (v6.2)

The codebase uses a **Services-First Architecture** where all business logic lives in `services/` organized by domain (stateless, typed results), and workflow orchestration lives in `graph/workflow/nodes/`.

> **✅ Architecture Update (2025-01-06):** Directory restructure for semantic clarity. Services now organized by domain (`services/{search,tiering,intelligence,...}/`). Graph layer renamed: `nodes/` → `components/`, `nodes_v3/` → `workflow/nodes/`.

#### Current Architecture (As-Built)

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         WORKFLOW LAYER                                       │
│                    graph/workflow/graph.py                                   │
│         (LangGraph StateGraph definition, routing, edges)                    │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                      ORCHESTRATION LAYER (7 files)                           │
│                       graph/workflow/nodes/                                  │
│                                                                              │
│   ┌──────────────┐ ┌──────────────┐ ┌──────────────┐ ┌──────────────┐      │
│   │ingest_and_   │ │extract_and_  │ │decide_route  │ │execute_search│      │
│   │prepare.py    │ │normalize.py  │ │.py           │ │.py           │      │
│   └──────┬───────┘ └──────┬───────┘ └──────┬───────┘ └──────┬───────┘      │
│          │                │                │                │               │
│   Thin wrappers: read state → call service → write state → log telemetry   │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                     SERVICES LAYER (~15,000 LOC)                             │
│                   services/{domain}/ (7 domains)                             │
│                    SINGLE SOURCE OF TRUTH                                    │
│                                                                              │
│   ┌─────────────────────────────────────────────────────────────────────┐   │
│   │  services/conversation/  (Conversation Handling)                     │   │
│   │  ├── routing_service.py, response_service.py                         │   │
│   │  ├── context_memory_service.py, action_inference_service.py          │   │
│   │  ├── semantic_analysis_service.py, reference_resolution_service.py   │   │
│   │  └── filter_service.py                                               │   │
│   └─────────────────────────────────────────────────────────────────────┘   │
│                                                                              │
│   ┌─────────────────────────────────────────────────────────────────────┐   │
│   │  services/search/  (Search & Matching)                               │   │
│   │  ├── core_search_service.py   (unified /chat + /browse)              │   │
│   │  ├── job_matching_service.py                                          │   │
│   │  └── filter_service.py                                               │   │
│   └─────────────────────────────────────────────────────────────────────┘   │
│                                                                              │
│   ┌─────────────────────────────────────────────────────────────────────┐   │
│   │  Other Domains:                                                      │   │
│   │  ├── services/tiering/        (company_tiering, validation)          │   │
│   │  ├── services/intelligence/   (career_intelligence, career_graph)    │   │
│   │  ├── services/enrichment/     (company_enrichment, explainability)   │   │
│   │  ├── services/extraction/     (extraction, normalization)            │   │
│   │  └── services/user/           (user, browse, portfolio)              │   │
│   └─────────────────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                    graph/components/ (Reusable Building Blocks)              │
│                                                                              │
│   Modular logic units (extraction, normalization, search strategies):        │
│   1. Called by services layer                                                │
│   2. Pure functions with explicit inputs                                     │
│   3. No state mutation                                                       │
│                                                                              │
│   18 subdirectories: extraction/, normalization/, search/, enrichment/...    │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                         CORE + UTILS                                         │
│                                                                              │
│   core/                          utils/                                      │
│   ├── llm.py                     ├── db_auth.py                             │
│   ├── ontology_cache.py          ├── behavioral_analysis.py                 │
│   ├── metrics.py                 ├── state_validation.py                    │
│   └── ...                        └── ...                                     │
└─────────────────────────────────────────────────────────────────────────────┘
```

#### Service Pattern

All services follow the same pattern:

```python
@dataclass
class ServiceResult:
    success: bool
    # ... typed fields

class SomeService:
    async def some_method(
        self,
        explicit_input_1: Type1,
        explicit_input_2: Type2,
        thread_id: str = "unknown"
    ) -> ServiceResult:
        # Stateless logic, returns typed result
```

**Key Principles:**
- Services are **stateless** - no `ConversationState` coupling
- Services take **explicit inputs** - easy to test
- Services return **typed dataclasses** - predictable output
- State mutation happens in **nodes/wrappers only**

#### Import Rules

| Layer | Can Import From | Cannot Import From |
|-------|-----------------|-------------------|
| `graph/workflow/graph.py` | `workflow/nodes/`, `core/`, `graph/state.py` | `services/` directly |
| `graph/workflow/nodes/` | `services/`, `core/`, `graph/state.py` | `graph/components/` |
| `graph/components/` | `services/`, `core/`, `graph/state.py` | Each other |
| `services/{domain}/` | `core/`, `utils/`, `graph/components/` | `graph/workflow/` (no LangGraph) |

### 5.5 Response Generation Architecture

**Evolution:** Enhanced from 2-sentence responses to structured 5-8 sentence format.

**Structured Response Format:**
- **Opening** (1-2 sentences): Acknowledge user's background and state results
- **Standout Companies** (2-3 sentences): Highlight specific companies with concrete reasons and hiring signals
- **Positioning Tips** (1 sentence, optional): Actionable advice from enrichment pipeline
- **Next Steps** (1-2 sentences): Suggest concrete actions and exploration paths

**Data Sources:** Leverages existing enrichment pipeline with zero new dependencies:
- `match_reasons` - Why companies align with user background
- `positioning_advice` - How to stand out in applications
- `active_job_count`, `featured_job` - Hiring signals and specific roles

**Approach:** Pure prompt engineering enhancement maintaining backward compatibility.

### 5.6 Turn Classification System

**File:** `backend/services/conversation/turn_classification_service.py` (SINGLE SOURCE OF TRUTH; `graph/components/turn_utils/` re-exports)

The turn classification system provides a **SINGLE SOURCE OF TRUTH** for multi-turn conversation handling with a **HYBRID ARCHITECTURE** (95% deterministic, 5% LLM fallback).

**Hybrid Architecture:**
```
Coverage Breakdown:
  70% → State Diff (PRIMARY, deterministic)
  10% → Positional Resolver ("the second one" → index)
  15% → Pattern Matching ("which ones", "those in")
   5% → LLM Fallback (only for truly ambiguous cases)

Why Hybrid?
  • Determinism where possible (predictable, debuggable)
  • LLM reasoning only when needed (cost + latency optimization)
  • Lower cost than full LLM classification (~5% LLM calls)
```

**Classification Pipeline:**
```
User Message → classify_turn_with_fallback()
                │
                ▼
        STEP 1: Deterministic Classification
                (positional → clarification → greeting → continuation → search)
                │
                ▼
        STEP 2: Ambiguity Detection
                (search intent + prior context + no patterns + >3 words?)
                │
        ┌───────┴───────┐
        │               │
   NOT AMBIGUOUS   AMBIGUOUS
        │               │
        │               ▼
        │          STEP 3: LLM Fallback
        │               │
        └───────┬───────┘
                ▼
        Write turn_classification to extraction_metadata
```

**Turn Types:**

| Type | Description | preserve_context | preserve_shown |
|------|-------------|------------------|----------------|
| `new_search` | Fresh search with new criteria | False | False |
| `refinement` | Adding/removing constraints | True | True |
| `continuation` | More of same results | True | True |
| `clarification_answer` | Answering bot's question | True | True |
| `profile_share` | Sharing personal info | True | True |
| `greeting` | Social interaction | True | True |

**Architectural Guardrails:**
1. **SINGLE SOURCE OF TRUTH:** turn_utils.py is the ONLY place where turn logic lives
2. **CONTRACT TESTS ENFORCE BOUNDARIES:** test_turn_utils_contract.py verifies no pattern imports in other nodes
3. **TELEMETRY FOR OBSERVABILITY:** Monitor LLM fallback rate < 5%
4. **PER-TURN LLM BUDGET:** MAX_LLM_CALLS_PER_TURN prevents runaway costs

**Documentation:** See `backend/graph/components/TURN_CLASSIFICATION.md` for full details.

### 5.7 State Management Architecture

See **Section 5.3** for the state contract (ConversationState field ownership).

**Architectural Principles:**
1. **Single Source of Truth:** Each piece of state has exactly one canonical location
2. **Clear Ownership:** Each node writes to specific state fields (documented in `state.py`)
3. **Turn Classification Drives Routing:** `extraction_metadata["turn_classification"]` is authoritative

### 5.8 Search & Jobs Architecture (DB-First)

**Two-Stage Architecture:**
- **Stage 1 (Chat/Browse/Matches):** Query Supabase `companies` with normalized criteria (industry, location, preferences)
- **Stage 2 (View Jobs):** Query Supabase `jobs` by `company_id`, `status=open`, `last_seen_at < 60 days`

**Key Design (2024-12-24):** Jobs sourced from database, not web search (reliability, performance, accuracy).

**DB-First Company Policy (2024-12-26):** See **Section 4.3** for the complete Matches vs Chat tiering policy. Summary:
- **Matches:** Tier A/B only; Tier C only if DB empty
- **Chat:** Tier A/B first; Tier C supplements if `<10` results

**6-Factor Scoring (real DB fields only):**

| Factor | Weight | Data Source |
|--------|--------|-------------|
| Industry match | +0.25 | `company.industry` vs `profile.target_industry` |
| Location match | +0.15 | `company.location` vs `profile.preferred_location` |
| Tech stack overlap | +0.15 | `company.tech_stack` vs `profile.skills` |
| Review scores | +0.10 | `company.review_scores.overall` |
| Work environment | +0.10 | `company.work_env_type` vs `profile.work_preference` |
| Company maturity | +0.05 | `company.founded` (age-based) |
| Base score | 0.20 | Always applied |

**Match Thresholds:** Excellent ≥0.85 | Good ≥0.70 | Decent ≥0.55 | Poor ≥0.40

### 5.8.1 Unified Search Pipeline (v6.1)

Both `/chat` and `/browse` endpoints now use the same core search pipeline:

```
UNIFIED SEARCH PIPELINE (core_search_service.py)
════════════════════════════════════════════════

/chat endpoint ──┐
                 │
                 ├──► execute_core_search()
                 │         │
/browse endpoint─┘         ▼
                    ┌──────────────────┐
                    │ Input Shaping    │
                    │ • Extract fields │
                    │ • Merge profile  │
                    │ • Set explicit[] │
                    └────────┬─────────┘
                             │
                             ▼
                    ┌──────────────────┐
                    │ retrieve_        │
                    │ companies()      │
                    │ (max 150 results)│
                    └────────┬─────────┘
                             │
                             ▼
                    ┌──────────────────┐
                    │ apply_hard_      │
                    │ filters()        │
                    │ • visa_required  │
                    │ • career_level   │
                    │ • work_arrange   │
                    └────────┬─────────┘
                             │
                             ▼
                    ┌──────────────────┐
                    │ score_and_rank() │
                    │ job_matching_    │
                    │ service.py       │
                    └────────┬─────────┘
                             │
                             ▼
                    ┌──────────────────┐
                    │ tier_classifica- │
                    │ tion()           │
                    │ ┌──────────────┐ │
                    │ │ Tier A: Role │ │
                    │ │ match + jobs │ │
                    │ ├──────────────┤ │
                    │ │ Tier B: Jobs │ │
                    │ │ but no match │ │
                    │ ├──────────────┤ │
                    │ │ Tier C: No   │ │
                    │ │ active jobs  │ │
                    │ └──────────────┘ │
                    └────────┬─────────┘
                             │
                             ▼
                      Tiered Results
```

**Three-Tier Classification Contract:**
- **Tier A**: Explicit filters + matching jobs for role criteria
- **Tier B**: Explicit filters + jobs but NO role match
- **Tier C**: Explicit filters + NO active jobs

**Explicit Fields Pattern:**
- `/chat`: `extraction_metadata.explicit_fields + sticky_context.explicit_when_set`
- `/browse`: UI-selected filters are explicit, profile-derived are not

**Key Files:**
- `backend/services/search/core_search_service.py` - Unified entry point
- `backend/services/search/job_matching_service.py` - Role matching and scoring
- `backend/services/tiering/company_tiering_service.py` - Tier classification

**Field-Weighted Text Scoring (v5.0):**

For text-based matches (companies found via description search rather than exact field matches), the system applies field-weighted relevance scoring based on WHERE the term appears:

| Match Location | Weight | Example |
|----------------|--------|---------|
| Company name | 100% | "AI" in "OpenAI" |
| Industries array | 80% | "AI" in `["Artificial Intelligence"]` |
| Description + producer signals | 60% | "develops AI models" (producer) |
| Description only | 30% | "uses AI tools" (consumer) |

**Producer vs Consumer Detection:** Companies that BUILD a technology (producer signals: "develops", "builds", "pioneers") rank higher than companies that merely USE it (consumer signals: "uses", "powered by", "leverages").

**Search Strategies (v5.0):**

| Strategy | Status | Purpose |
|----------|--------|---------|
| `text_search` | PRIMARY | Ontology-powered text matching in description/name/industries |
| `exact_match` | Active | Key-based retrieval using normalized `industry_key` |
| `fuzzy_match` | Active | LLM-generated industry variations for broader matching |

**Two-Path Industry Filtering (v6.1):** When `target_industry` is explicit:
- **Path 1:** If `industry_key` has data in DB → apply hard filter (like `location_key`)
- **Path 2:** If `industry_key` returns 0 → fallback to synonym expansion + log DATA QUALITY warning

This ensures precision when data exists while maintaining recall for sparse industry mappings.

**Key Files:** `backend/graph/components/search/strategies/text_search.py`, `scoring.py`, `config.py`

*Note: `semantic_search` and `broad_search` strategies were removed in v5.0 cleanup (redundant with `text_search`).*

### 5.9 Intent Precedence Layer (v4.0)

**File:** `backend/graph/components/normalization/normalization.py:129-175, 337-373`

**Purpose:** Consolidate industry anchor protection into a single decision point that computes intent BEFORE any state mutation.

**Core Invariant:** Industry changes require explicit user intent.

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                     INTENT PRECEDENCE DECISION FLOW                          │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│   User Message + Previous Anchor                                             │
│              │                                                               │
│              ▼                                                               │
│   ┌─────────────────────────────────────────────────────────┐               │
│   │           compute_intent_precedence()                    │               │
│   │                                                          │               │
│   │   IF no previous anchor:                                 │               │
│   │       intent = "new_search"                              │               │
│   │       anchor_locked = False                              │               │
│   │                                                          │               │
│   │   ELIF explicit switch signal detected:                  │               │
│   │       intent = "switch_industry"                         │               │
│   │       anchor_locked = False                              │               │
│   │                                                          │               │
│   │   ELSE:                                                  │               │
│   │       intent = "refine_search"                           │               │
│   │       anchor_locked = True  ←── BLOCKS industry change   │               │
│   │                                                          │               │
│   └─────────────────────────────────────────────────────────┘               │
│              │                                                               │
│              ▼                                                               │
│   IF anchor_locked AND target_industry in extracted:                         │
│       • Remove target_industry from extraction                               │
│       • Route to refinement_keywords (for scoring only)                      │
│       • Preserve previous anchor                                             │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

**Strict Switch Detection Patterns (5 patterns only):**

| Pattern | Example |
|---------|---------|
| `switch to` | "switch to healthcare" |
| `change to` | "change to biotech" |
| `change industry to` | "change industry to fintech" |
| `instead` | "show me SaaS instead" |
| `different industry` | "try a different industry" |

**Why This Architecture?**

| Problem (Before) | Solution (After) |
|------------------|------------------|
| Two separate gates (explicit-only + Phase 4b) | Single intent precedence decision point |
| Broad patterns caused false switches ("not", "but", "actually") | Strict 5-pattern detection |
| Decision made after state mutations began | Decision made BEFORE any state mutation |
| Industry extracted, then blocked, then re-routed | Industry blocked at extraction if anchor locked |

**Metadata Output:**
```python
normalization_metadata["intent_decision"] = {
    "intent": "new_search" | "refine_search" | "switch_industry",
    "anchor_locked": bool,
    "blocked_industry_candidate": str | None,
    "previous_anchor": str | None
}
```

**Key Files:**

| File | Lines | Purpose |
|------|-------|---------|
| `normalization.py` | 47-53 | `INDUSTRY_SWITCH_PATTERNS` (5 strict patterns) |
| `normalization.py` | 56-63 | `has_explicit_industry_switch()` regex matcher |
| `normalization.py` | 129-175 | `compute_intent_precedence()` function |
| `normalization.py` | 337-373 | Intent precedence application in normalize_fields() |
| `normalization.py` | 771-797 | Phase 4b (simplified to GUARD 1 only) |

### 5.10 Constraint Classification System (v4.0)

**File:** `backend/graph/components/normalization/normalization.py` (constraint detection integrated)

**Purpose:** Distinguish between hard requirements ("must") and soft preferences ("prefer") in user queries.

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                     CONSTRAINT MODIFIER DETECTION                            │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│   User: "I need remote only, preferably in fintech"                          │
│                     │                  │                                     │
│                     ▼                  ▼                                     │
│              work_env: remote     industry: fintech                          │
│              modifier: MUST       modifier: PREFER                           │
│                                                                              │
│   ┌──────────────────────────────────────────────────────────────────────┐  │
│   │                    MODIFIER PATTERNS                                  │  │
│   ├──────────────────────────────────────────────────────────────────────┤  │
│   │  MUST (P0 - hard filter):                                            │  │
│   │    • "only", "must", "need", "require", "has to be"                  │  │
│   │    • "remote only", "must be in Europe"                              │  │
│   │                                                                       │  │
│   │  PREFER (boost, not filter):                                          │  │
│   │    • "preferably", "preferred", "ideally", "would be nice"           │  │
│   │    • "preferably fintech", "ideally remote"                          │  │
│   │                                                                       │  │
│   │  DEFAULT (no modifier):                                               │  │
│   │    • Treated as PREFER (soft constraint)                             │  │
│   └──────────────────────────────────────────────────────────────────────┘  │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

**Search Impact:**

| Modifier | Search Behavior | Scoring Impact |
|----------|-----------------|----------------|
| `MUST` | Hard filter (excluded if not matched) | Base match required |
| `PREFER` | Soft boost (included, ranked higher if matched) | +0.15 bonus |
| None | Same as PREFER | +0.10 bonus |

**State Output:**
```python
normalized_fields["constraint_modifiers"] = {
    "work_env_type": "must",      # Hard requirement
    "target_industry": "prefer",   # Soft preference
    "location": None               # No explicit modifier
}
```

---

## 6. Memory Architecture

### 6.1 Two Types of Memory

| Type | Storage | Scope | Contains |
|------|---------|-------|----------|
| **Short-term** (Checkpointer) | SQLite | One conversation | Messages, shown companies, search context |
| **Long-term** (Store) | InMemory/Postgres | Forever | User preferences, past searches, profile |

### 6.2 Long-Term Memory Namespaces

Per-user namespace structure:
- **SEMANTIC**: Skills, preferences, profile (facts about the user)
- **EPISODIC**: Past searches, liked companies, interaction history
- **PROCEDURAL**: Learned behaviors (preferred company size, search patterns)

### 6.3 Cross-Session Memory Flow

- **Session Start**: Short-term empty; long-term loads user profile and preferences
- **During Session**: Checkpointer stores conversation state per thread
- **Session End**: Long-term store updates with new preferences/episodes
- **Returning User**: "Show me similar companies" → retrieves prior fintech+Amsterdam context

---

## 7. Ontology System

**Files:** `backend/ontologies/` (15 JSON files: 7 taxonomies + 5 mappings + 3 audit)
**Cache:** `backend/core/ontology_cache.py`

### 7.1 Ontology Files

**Primary Taxonomies (7 files):**

| Ontology | Records | Standards | Purpose |
|----------|---------|-----------|---------|
| **industries.json** | 847 industries | NAICS 2022, NACE Rev.2.1 | Industry classification |
| **professions.json** | 550 roles | ISCO-08, O*NET 30.0 | Job roles with career levels |
| **education.json** | 380 fields | ISCED-F 2013 | Educational pathways |
| **skills.json** | 1267 skills | Custom taxonomy | Technical/soft skills |
| **languages.json** | 39 languages | ISO 639 | Language proficiency |
| **locations.json** | 500+ locations | ISO 3166 | Geographic coverage |
| **career_levels.json** | 12 levels | Custom hierarchy | IC (6) + Management (6) |

**Cross-Domain Mappings (5 files):**

| Mapping File | Purpose |
|--------------|---------|
| **profession_to_industries.json** | P→I graph edges (what industries hire this profession) |
| **industry_to_professions.json** | I→P graph edges (what professions work in this industry) |
| **education_to_professions.json** | E→P edges (what careers follow this education) |
| **education_to_industries.json** | E→I edges (what industries value this education) |
| **skill_profession_mappings.json** | S→P edges (what professions use this skill) |

**Quality Control (3 files):**

| Audit File | Purpose |
|------------|---------|
| **coverage_baseline.json** | Baseline coverage metrics for comparison |
| **coverage_report.json** | Current coverage metrics vs baseline |
| **audit_report.json** | Audit findings and recommendations |

### 7.2 Ontology Structure

**Entry Format:** Each ontology entry contains:
- `key` (stable join key, e.g., `"software_developers"`)
- `canonical_name` (display name, e.g., `"Software Developers"`)
- `synonyms` (alternative terms for lookup)
- `external_ids` (NAICS, NACE, ISCO codes where applicable)
- `subcategories` (nested specializations)

*Full JSON examples: See Appendix D.*

### 7.3 Ontology Cache

**File:** `backend/core/ontology_cache.py` (88KB, ~2,500 lines)

**Startup Process:**
1. **JSON Files Loading:** Core taxonomies, skills, languages, career data, cross-mappings
2. **Hierarchical Flattening:** Transforms nested JSON into flat dictionaries with parent references for O(1) lookups
3. **Synonym Indexing:** Total: 9,204 synonym entries across industries, professions, skills, and locations

**Match Methods (in priority order):**
1. `fast_*_key_hit` - Direct ontology key match (highest confidence: 0.98)
2. `fast_*_exact` - Canonical name exact match (confidence: 0.95)
3. `fast_*_synonym` - Synonym match (confidence: 0.90)
4. `fast_*_fallback` - No match found (success: False, key: None)

**Key Invariant:** `normalized_key` comes from ontology dictionary key, never computed from canonical name. This guarantees graph join correctness.

#### Workflow Usage

1. **Extraction** node: Extracts raw user term `"fintech"` → `raw_extractions`
2. **Normalization** node:
   - Preprocesses input: splits multi-values, strips noise suffixes
   - Looks up in cache: `"fintech"` → `"Financial Technology"` (canonical)
   - Returns `normalized_key`: `"finance_insurance"` (ontology node key, not computed)
   - Retrieves metadata: NAICS codes, synonyms, relationships
   - Writes to state: `normalized_fields` + `normalized_keys`
3. **Search** node (Phase 1A/1B key-first lookup):
   - Phase 1A: If `target_industry` key exists → `get_db_label_terms(key)` for canonical names
   - Phase 1B: If profession key exists but no industry → P→I graph walk via `CareerGraphService`
   - Searches DB with canonical names from ontology
   - Falls back to string-based search if no key available
4. **Context Filter** node (Phase 2 key-first location):
   - If `location` key exists → `get_db_label_terms(key, "location")` for `database_locations`
   - Filters shown companies using exact DB label matching
   - Falls back to substring matching if no key available
5. **Routing** node (Phase 3A key confidence):
   - If `normalized_fields[X]` exists but `normalized_keys[X]` is None → key lookup failed
   - Routes to clarification for unmapped terms (e.g., misspelled "clean energee")
   - Guardrails: Don't penalize missing fields, don't override high-confidence intent
6. **Enrichment** node (Phase 3B profession skill context):
   - If `current_role` or `target_role` key exists → `get_skills_for_profession(key)`
   - Uses profession skills to enrich match explanations when user skills sparse
   - Falls back gracefully (empty list) if mapping not found
7. **Graph Service**: Uses `normalized_keys` for guaranteed P→I→P traversals

### 7.4 Cross-Mapping System

**Profession → Industry Mapping** (`profession_to_industries.json`):
```json
{
  "software_developers": {
    "industry_distribution": {
      "primary_industries": [
        {"industry": "Information Technology", "employment_share": 0.35},
        {"industry": "Financial Technology", "employment_share": 0.15}
      ]
    }
  }
}
```

**Multi-Hop Graph Walks:**

| Walk | Path | Use Case | Service Method |
|------|------|----------|----------------|
| **P→I** | Profession → Industries | "Which industries hire this role?" | `get_industries()` |
| **I→P** | Industry → Professions | "What roles exist in this industry?" | - |
| **P→I→P** | Profession → Industry → Profession | "What other roles work alongside mine?" | `get_adjacent_roles()` |
| **P→I→Company** | Profession → Industry → Company | "Rank companies by industry fit" | `rank_companies()` |

**Service:** `backend/services/intelligence/career_graph_service.py`
**Response Contract:** `backend/models/career_graph_response.py`

### 7.5 Extraction → Normalization Contract (2024-12)

Two-phase architecture following the EDC (Extract–Define–Canonicalize) pattern:

```
┌────────────────────────────────────────────────────────────────────────┐
│                   EXTRACTION → NORMALIZATION PIPELINE                   │
├────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│  User Input: "Show me fintech companies"                                │
│       │                                                                 │
│       ▼                                                                 │
│  ┌─────────────────────────────────────────────────────────────────┐   │
│  │  EXTRACTION (preserves surface forms)                           │   │
│  │  ─────────────────────────────────────────────────────────────  │   │
│  │  raw_extractions: {"target_industry": "fintech"}                │   │
│  │  _raw_target_industry_token: "fintech" (for LLM hints)          │   │
│  └─────────────────────────────────────────────────────────────────┘   │
│       │                                                                 │
│       ▼                                                                 │
│  ┌─────────────────────────────────────────────────────────────────┐   │
│  │  NORMALIZATION (canonicalizes with preprocessing)               │   │
│  │  ─────────────────────────────────────────────────────────────  │   │
│  │  1. Preprocess: "fintech companies" → ["fintech"]               │   │
│  │     - Splits on: comma, and, or, slash                          │   │
│  │     - Strips: "companies", "industry", "sector" suffixes        │   │
│  │     - Max 5 candidates (performance guard)                      │   │
│  │                                                                 │   │
│  │  2. Lookup: Try candidates until first match                    │   │
│  │     ontology_cache.lookup_term("fintech", "industry")           │   │
│  │                                                                 │   │
│  │  3. Output:                                                     │   │
│  │     normalized_fields: {"target_industry": "Finance & Insurance"}│   │
│  │     normalized_keys: {"target_industry": "finance_insurance"}   │   │
│  └─────────────────────────────────────────────────────────────────┘   │
│       │                                                                 │
│       ▼                                                                 │
│  Graph Service uses normalized_keys for joins (not string matching)    │
│                                                                         │
└────────────────────────────────────────────────────────────────────────┘
```

**Key Principles:**
- **Extraction preserves raw tokens** - no canonicalization at extraction time
- **Normalization returns `normalized_key`** - from ontology node key, never computed from canonical name
- **Keys enable guaranteed graph joins** - `P→I→P` traversals use keys, not string matching
- **Preprocessing handles noise** - "fintech companies" → "fintech" before lookup
- **First valid match wins** - multi-value inputs resolved left-to-right

### 7.6 Ontology Design Contract v2.0 (Multi-Hop Ready)

**Design Document:** `backend/ontologies/DESIGN.md`
**Quick Reference:** `backend/ontologies/ONTOLOGY.md`

#### Holistic Invariants

Two invariants enforced across ALL ontology files:

```
INVARIANT 1: NODE STANDARD (Taxonomy Files)
┌─────────────────────────────────────────┐
│  key: "software_developers"             │  ← stable join key
│  canonical_name: "Software Developers"  │  ← display name
│  synonyms?: [...]                       │
│  external_ids?: {isco: "2512"}          │
└─────────────────────────────────────────┘

INVARIANT 2: EDGE STANDARD (Mapping Files)
┌─────────────────────────────────────────┐
│  to_key: "information"                  │  ← REQUIRED (join)
│  to_name?: "Information Technology"     │  ← optional (display)
│  weight: 0.35                           │  ← REQUIRED (nullable)
└─────────────────────────────────────────┘
```

**Weight Rule:**
- `weight` field REQUIRED on every edge (can be `null`)
- If numeric → UI shows "35% of X work in Y"
- If null → UI shows "commonly linked"

#### Authority Model

```
MAPPING FILES (Authoritative)              TAXONOMY FILES (Descriptive)
├── profession_to_industries.json          ├── professions.json
├── industry_to_professions.json    →→→    ├── industries.json
├── skill_profession_mappings.json         ├── skills.json
└── education_to_professions.json          └── education.json
       │                                          │
       │ Define system behavior                   │ Provide UI metadata
       │ (relationships, traversals)              │ (names, synonyms, codes)
       ▼                                          ▼
```

**Key Principle:** Mapping files define what relationships exist. Taxonomy files provide rich metadata for display.

#### Two-Tier Support Model

| Tier | Purpose | Requirement |
|------|---------|-------------|
| **TRAVERSABLE** | Graph-walk logic | Keys exist in mapping files and join cleanly |
| **EXPLAINABLE** | UI/explanations | TRAVERSABLE + resolves in taxonomy files |

**Critical Rule:**
```
Graph-walk code must use TRAVERSABLE only.
UI/explanations may require EXPLAINABLE.
```

This separation maximizes graph coverage while flagging metadata gaps.

#### Current Coverage Metrics (v2.0 - December 2024)

| Metric | Count |
|--------|-------|
| Professions in P→I | 431 |
| Industries in I→P | 57 |
| Professions in P→S | 256 |
| Skill references | 3,002 (82% resolved) |

| Hop | Traversable | Explainable |
|-----|-------------|-------------|
| P→I | 100% | 60.3% |
| I→P | 100% | 100% |
| P→S | 100% | 81.6% |
| Multi-hop P→I→P | 100% | 60.3% |

#### CI Validation Pipeline

```yaml
# .github/workflows/ontology-ci.yml
- validate_ontology_edges.py      # Edge integrity (to_key exists)
- validate_ontology_invariants.py # Holistic invariants (to_key + weight)
- graph_walk_harness.py           # Walk correctness
```

**Baseline:** `backend/ontologies/coverage_baseline.json`

#### Orphaned Keys Policy

Keys in mapping files that don't exist in taxonomy are **acceptable**:
- They are TRAVERSABLE (participate in graph-walks)
- They are NOT EXPLAINABLE (limited UI metadata)
- They are NOT removed (mapping files are authoritative)

Future taxonomy backfill improves explainability without breaking traversal.

### 7.7 Quality Control Pipeline

**Extraction Validation:**
- Multi-strategy validation prevents false rejections while maintaining quality
- **Literal matching** → **Stem matching** → **Synonym matching** → **Ontology lookup**
- Stem matching handles morphological variations (bank→banking, tech→technology)

**LLM Output Quality Controls:**
- **Positioning Advice**: Plain-text enforcement, regex-based cleanup, deduplication
- **Match Reasons**: Banned buzzword list (50+ corporate clichés), specificity requirements with concrete details
- **Response Grammar**: Enforced formatting rules, eliminated filler phrases
- **Intent Filtering**: Applied to both database and LLM-generated results for consistency

**Result Filtering:**
- Quality-based filtering ensures relevance across all result sources
- Intent alignment validation catches irrelevant LLM hallucinations
- Unified quality standards for database queries and LLM-generated companies

### 7.8 Graph Enrich Integration

Implemented in enrichment/services. See **Section 10.3** for pipeline and frontend display rules.

---

## 8. Data Flow Example

### Complete Request/Response Flow

```
┌─────────────────────────────────────────────────────────────────────────────┐
│              USER: "Show me fintech companies in Amsterdam"                  │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│  STEP 1: Frontend sends HTTP request                                         │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  POST http://localhost:8000/chat                                            │
│  {                                                                           │
│    "session_id": "abc-123",                                                  │
│    "content": "Show me fintech companies in Amsterdam"                       │
│  }                                                                           │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│  STEP 2: Extraction Node (Gemini AI)                                         │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  raw_extractions = {                                                         │
│    "target_industry": "fintech",     ← Raw term preserved                   │
│    "location": "Amsterdam"                                                   │
│  }                                                                           │
│  extraction_metadata = {                                                     │
│    "intent": "search_companies",                                             │
│    "confidence": 0.92                                                        │
│  }                                                                           │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│  STEP 3: Normalization Node (Ontology)                                       │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  "fintech" → Ontology lookup                                                │
│                                                                              │
│  normalized_fields = {                                                       │
│    "target_industry": "Finance & Insurance"    ← Canonical display name    │
│  }                                                                           │
│  normalized_keys = {                                                         │
│    "target_industry": "finance_insurance"      ← Ontology key for joins    │
│  }                                                                           │
│  synonyms_for_search = ["fintech", "fin-tech", "financial services"]        │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│  STEP 4: Search Node (Supabase)                                              │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  SQL Query:                                                                  │
│  SELECT * FROM companies                                                     │
│  WHERE industry IN ('Financial Technology', 'fintech', 'fin-tech')          │
│    AND (location ILIKE '%Amsterdam%' OR country = 'Netherlands')            │
│  LIMIT 10                                                                    │
│                                                                              │
│  Results:                                                                    │
│  - 5 companies found with enrichment data                                   │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│  STEP 5: Response Node (Gemini AI)                                           │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  Generates natural language response:                                        │
│                                                                              │
│  "I found 5 fintech companies in Amsterdam that match your criteria:        │
│                                                                              │
│   1. Adyen - Payment processing platform (Match: 94%)                        │
│      Why you'd fit: Your Python skills align with their backend stack       │
│                                                                              │
│   2. Mollie - Payment service provider (Match: 91%)                          │
│      Why you'd fit: They're actively hiring developers                       │
│                                                                              │
│   3. Bunq - Mobile bank (Match: 88%)                                         │
│   ..."                                                                       │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│  STEP 6: Response sent back to Frontend                                      │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  {                                                                           │
│    "message": "I found 5 fintech companies...",                              │
│    "panel_data": {                                                           │
│      "companies": [                                                          │
│        {                                                                     │
│          "name": "Adyen",                                                    │
│          "industry": "Financial Technology",                                 │
│          "location": "Amsterdam",                                            │
│          "match_score": 0.94,                                                │
│          "match_reasons": ["Python skills align with backend stack"],       │
│          "positioning_advice": ["Highlight fintech experience"],            │
│          "career_intelligence": {...}                                        │
│        },                                                                    │
│        ...                                                                   │
│      ]                                                                       │
│    }                                                                         │
│  }                                                                           │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 9. User Profile & GTM Workflow

### 9.1 User Profile Structure

**Model:** `backend/models/profile.py` (27 fields across 4 sections)

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           USER PROFILE STRUCTURE                             │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  ESSENTIAL INFO (10 fields)                                                  │
│  ─────────────────────────                                                   │
│  target_role, target_industry, target_company_type, target_location         │
│  min_salary_fulltime, min_salary_parttime, availability_to_start            │
│  preferred_hours_per_week, visa_sponsorship_required, working_language_pref │
│                                                                              │
│  CAREER PRIORITIES (6 fields, 1-5 scale)                                     │
│  ───────────────────────────────────────                                     │
│  purpose_culture_priority, diversity_inclusion_priority                      │
│  career_growth_priority, work_life_balance_priority                          │
│  tech_stack_priority, location_flexibility_priority                          │
│                                                                              │
│  SOFT SKILLS (4 fields)                                                      │
│  ─────────────────────                                                       │
│  communication_style, teamwork_leadership                                    │
│  adaptability_creativity, personality_type                                   │
│                                                                              │
│  RESUME DATA (7 fields, JSONB)                                               │
│  ─────────────────────────────                                               │
│  current_role, resume_full_name, resume_email                                │
│  resume_education[], resume_work_experience[]                                │
│  resume_skills[], resume_certifications[]                                    │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 9.2 GTM (Go-To-Market) Workflow

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                     SAVED SECTION - KANBAN UI FLOW                           │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  COLUMN 1              COLUMN 2              COLUMN 3                        │
│  ┌──────────────┐      ┌──────────────┐      ┌───────────────────┐          │
│  │  INTERESTED  │      │  SHORTLIST   │      │ CONNECT & ENGAGE  │          │
│  │  (Companies) │      │    (Jobs)    │      │   (Networking)    │          │
│  └──────────────┘      └──────────────┘      └───────────────────┘          │
│        │                     │                      │                        │
│        │ Click               │ Click                │ Shows:                 │
│        │ "View Jobs"         │ "Add to             │                        │
│        │                     │  Shortlist"          │ • People at company    │
│        ▼                     ▼                      │ • External recruiters  │
│  ┌──────────────┐      ┌──────────────┐            │ • Industry events      │
│  │ Jobs panel   │ ───▶ │ Shortlisted  │ ──────────▶│ • Connection tips      │
│  │ expands with │      │ jobs appear  │            │                        │
│  │ real listings│      │ here         │ Click      └───────────────────────┘│
│  └──────────────┘      └──────────────┘ "Connect"                            │
│                                                                              │
│  UI BEHAVIOR:                                                                │
│  • Click company card → Jobs panel slides in from right                     │
│  • Click job's "+" → Job moves to Shortlist column                         │
│  • Click "Connect" on shortlisted job → Networking column populates         │
│  • All columns visible simultaneously (kanban board layout)                  │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 9.3 Complete User Journey

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           USER JOURNEY                                       │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  1. DISCOVER                                                                 │
│     User: "Show me fintech companies in Amsterdam"                           │
│     System: Returns companies with match scores                              │
│                                                                              │
│  2. SAVE                                                                     │
│     User: Clicks "Save" on company card                                      │
│     System: Stores in saved_companies (status: interested)                   │
│                                                                              │
│  3. EXPLORE JOBS                                                             │
│     User: Opens Saved → clicks "View Jobs" on company                        │
│     System: Queries jobs table (status=open, last 60 days)                   │
│     Result: Real job listings from database                                  │
│                                                                              │
│  4. SHORTLIST                                                                │
│     User: Clicks "Add to Shortlist" on job                                   │
│     System: Stores in shortlisted_jobs with full data                        │
│                                                                              │
│  5. CONNECT & ENGAGE                                                         │
│     User: Clicks "Generate Networking Guidance"                              │
│     System: Returns per-job:                                                 │
│       • Target connections (specific people at company)                      │
│       • Industry recruiters/headhunters                                      │
│       • Connection strategies (LinkedIn, email)                              │
│       • Industry events and conferences                                      │
│                                                                              │
│  6. TRACK PROGRESS                                                           │
│     User: Updates company status as they apply                               │
│     System: Tracks: interested → applied → interviewing → offer              │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 9.4 Database Schema

**Tables** (with Row-Level Security):

| Table | Purpose | Key Fields |
|-------|---------|------------|
| `saved_companies` | Companies user is interested in | user_id, company_id, company_data, status, search_context |
| `shortlisted_jobs` | Jobs user wants to apply to | user_id, job_id, job_data, company_name, source |
| `user_profiles` | Extended profile fields | 27 fields from profile model |

**Company Status Flow:** `interested → applied → interviewing → offer/rejected`

### 9.5 API Endpoints

See **Section 12.2** for the complete as-built endpoint list (50 total) and router mounts.

### 9.5 Frontend Components

```
frontend/components/
├── sidebar/
│   └── Sidebar.tsx                    # Navigation with Saved button
│
├── dashboard/
│   ├── SavedCompaniesKanban.tsx       # Three-column kanban orchestrator
│   ├── KanbanCompanyList.tsx          # Interested companies column
│   ├── KanbanJobsPanel.tsx            # Jobs discovery panel
│   ├── KanbanShortlistPanel.tsx       # Shortlisted jobs column
│   └── KanbanNetworkingPanel.tsx      # Connect & Engage column
│
└── profile/
    └── ProfileModal.tsx               # Profile editing modal
```

### 9.6 Key Architectural Decisions

| Decision | Rationale |
|----------|-----------|
| **Row-Level Security (RLS)** | User data isolation without app-level filtering |
| **JSONB for company_data** | Preserves full card data for offline access |
| **search_context tracking** | Links saved items to original conversation |
| **source field (db/llm)** | Distinguishes database vs AI-generated results |
| **DB-first job fetching** | Real listings from `jobs` table, not web search |
| **60-day freshness window** | Only show recent, active job postings |

---

## 10. Services Architecture

The `/backend/services/` directory contains **24 service files** (~15,000 lines of code) providing core business logic.

### 10.1 Services Inventory (Complete)

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                        SERVICES LAYER OVERVIEW                               │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  ┌─────────────────────────────────────────────────────────────────────┐    │
│  │  TIERING & MATCHING (1,610 lines, NO LLM)                           │    │
│  │                                                                      │    │
│  │  job_matching_service.py (846 lines)                                │    │
│  │  ├── compute_tier_with_job_matching()  → Tier A job filtering       │    │
│  │  ├── filter_jobs_by_tier_constraints() → Constraint-based filtering │    │
│  │  └── compute_job_relevance_reason()    → Why this job matches       │    │
│  │                                                                      │    │
│  │  company_tiering_service.py (764 lines)                             │    │
│  │  ├── compute_company_tiers()      → Unified A/B/C classification   │    │
│  │  ├── _normalize_source()          → "database" → "db" fix          │    │
│  │  └── assert_tier_contract()       → Runtime validation             │    │
│  └─────────────────────────────────────────────────────────────────────┘    │
│                                                                              │
│  ┌─────────────────────────────────────────────────────────────────────┐    │
│  │  CAREER INTELLIGENCE (1,745 lines, NO LLM - Pure Ontology)          │    │
│  │                                                                      │    │
│  │  career_intelligence_service.py (1,416 lines)                       │    │
│  │  ├── compute_skill_gap()           → Missing/required skills        │    │
│  │  ├── compute_career_path()         → Level progression projection   │    │
│  │  ├── compute_industry_fit()        → Industry compatibility score  │    │
│  │  ├── compute_career_transitions()  → "Career GPS" feature          │    │
│  │  └── compute_full_intelligence()   → All-in-one entry point        │    │
│  │                                                                      │    │
│  │  career_graph_service.py (329 lines)                                │    │
│  │  ├── get_industries()       → P→I graph walk                       │    │
│  │  ├── get_adjacent_roles()   → P→I→P walk (similar roles)           │    │
│  │  └── rank_companies()       → P→I→Company ranking                  │    │
│  └─────────────────────────────────────────────────────────────────────┘    │
│                                                                              │
│  ┌─────────────────────────────────────────────────────────────────────┐    │
│  │  ENRICHMENT & DISPLAY (1,206 lines)                                 │    │
│  │                                                                      │    │
│  │  company_enrichment_service.py (212 lines) - LLM Indirect           │    │
│  │  ├── enrich_companies_for_browse()  → Parallel enrichment           │    │
│  │  └── Orchestrates: match_reasons + positioning + intelligence       │    │
│  │                                                                      │    │
│  │  positioning_advice_service.py (454 lines) - LLM                    │    │
│  │  ├── generate_positioning_advice()  → Company-specific tips         │    │
│  │  └── HOW to position yourself (vs WHY you match)                    │    │
│  │                                                                      │    │
│  │  company_display_service.py (540 lines) - NO LLM                    │    │
│  │  ├── format_companies()      → Conversational/structured/minimal    │    │
│  │  └── format_company_details() → Detailed single company view        │    │
│  └─────────────────────────────────────────────────────────────────────┘    │
│                                                                              │
│  ┌─────────────────────────────────────────────────────────────────────┐    │
│  │  EXPLANATION & PORTFOLIO (2,066 lines)                              │    │
│  │                                                                      │    │
│  │  explainability_service.py (1,109 lines) - NO LLM                   │    │
│  │  ├── TemplateGenerator       → Dimension-based explanations         │    │
│  │  ├── ConflictResolver        → Priority profile conflicts           │    │
│  │  └── ComparativeAnalyzer     → Company vs company analysis          │    │
│  │                                                                      │    │
│  │  portfolio_service.py (957 lines) - HEAVY LLM                       │    │
│  │  ├── generate_portfolio()    → Full portfolio from profile          │    │
│  │  ├── _detect_persona()       → Engineer/Designer/Manager detection  │    │
│  │  └── 5 strategic sections with LLM generation                       │    │
│  └─────────────────────────────────────────────────────────────────────┘    │
│                                                                              │
│  ┌─────────────────────────────────────────────────────────────────────┐    │
│  │  VALIDATION (256 lines)                                              │    │
│  │                                                                      │    │
│  │  company_validation_service.py (256 lines) - NO LLM                 │    │
│  │  ├── validate_companies()    → Website accessibility checks         │    │
│  │  └── Filters fake domains (example.com, company.com)                │    │
│  └─────────────────────────────────────────────────────────────────────┘    │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

#### Services Summary Table

| Service | Lines | LLM | Primary Purpose |
|---------|-------|-----|-----------------|
| `job_matching_service.py` | 846 | No | Tier A job matching, constraint filtering |
| `company_tiering_service.py` | 764 | No | Unified A/B/C tier assignment |
| `career_intelligence_service.py` | 1,416 | No | Skill gaps, career paths, industry fit |
| `explainability_service.py` | 1,109 | No | Match explanations, conflict resolution |
| `portfolio_service.py` | 957 | **Heavy** | Portfolio generation (5 LLM sections) |
| `company_display_service.py` | 540 | No | Format companies for display |
| `positioning_advice_service.py` | 454 | Yes | Company-specific positioning tips |
| `career_graph_service.py` | 329 | No | P→I→P graph traversals |
| `company_validation_service.py` | 256 | No | Website validation |
| `company_enrichment_service.py` | 212 | Indirect | Parallel enrichment orchestration |

### 10.2 Service Dependency Graph

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                    SERVICE DEPENDENCY GRAPH                                  │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│   company_enrichment_service                                                 │
│           │                                                                  │
│           ├──→ graph/components/enrichment (_generate_match_reasons)        │
│           ├──→ positioning_advice_service                                    │
│           ├──→ career_intelligence_service                                   │
│           └──→ utils/enrichment_cache                                        │
│                                                                              │
│   company_tiering_service                                                    │
│           │                                                                  │
│           ├──→ job_matching_service                                          │
│           └──→ utils/company_size                                            │
│                                                                              │
│   career_intelligence_service                                                │
│           │                                                                  │
│           └──→ core/ontology_cache                                           │
│                                                                              │
│   career_graph_service                                                       │
│           │                                                                  │
│           └──→ ontologies/*.json (direct file access)                        │
│                                                                              │
│   portfolio_service                                                          │
│           │                                                                  │
│           ├──→ core/llm                                                      │
│           └──→ utils/db_auth                                                 │
│                                                                              │
│   positioning_advice_service ──→ core/llm                                    │
│   explainability_service     ──→ (no external deps)                         │
│   company_display_service    ──→ (no external deps)                         │
│   company_validation_service ──→ config/settings, aiohttp                   │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 10.3 Utilities Layer (`backend/utils/`)

The utils layer provides **10 utility files** (~2,960 lines) for cross-cutting concerns.

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                        UTILITIES INVENTORY                                   │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  DATABASE & AUTH                                                             │
│  ────────────────                                                            │
│  db_auth.py (914 lines)                                                      │
│  ├── DatabaseAuthManager class      → Supabase operations                   │
│  ├── migrate_session_to_user()      → Anonymous → authenticated migration  │
│  ├── sync_profile_to_database()     → Profile persistence                   │
│  ├── calculate_profile_completion() → 27-field completion %                 │
│  └── get_user_search_patterns()     → Behavioral analytics                  │
│                                                                              │
│  BEHAVIORAL ANALYSIS                                                         │
│  ───────────────────                                                         │
│  behavioral_analysis.py (503 lines)                                          │
│  ├── UserBehaviorAnalyzer class     → Cross-session analysis                │
│  ├── analyze_search_behavior()      → Refiner/explorer/focused              │
│  ├── analyze_career_signals()       → Transition/advancement detection      │
│  └── _infer_career_stage()          → Transitioning/advancing/stable        │
│                                                                              │
│  STATE VALIDATION                                                            │
│  ────────────────                                                            │
│  state_validation.py (408 lines)                                             │
│  ├── StateValidator class           → Corruption detection                  │
│  ├── validate_conversation_state()  → Multi-level validation                │
│  └── get_corruption_report()        → Pattern analysis                      │
│                                                                              │
│  CACHING                                                                     │
│  ───────                                                                     │
│  enrichment_cache.py (173 lines)                                             │
│  ├── EnrichmentCache class          → 24h TTL cache                         │
│  ├── Cache key: user_id:company_id:profile_hash                             │
│  └── <10ms hit vs 500-800ms miss                                            │
│                                                                              │
│  MONITORING                                                                  │
│  ──────────                                                                  │
│  workflow_monitor.py (221 lines)                                             │
│  ├── WorkflowMonitor class          → SSE progress streaming                │
│  ├── subscribe()/unsubscribe()      → Pub/sub for threads                   │
│  └── NODE_DISPLAY_NAMES             → Human-readable step names             │
│                                                                              │
│  flight_recorder.py (253 lines)                                              │
│  ├── DeepFlightRecorder class       → JSONL trace logging                   │
│  ├── NoOpFlightRecorder class       → Production (zero overhead)            │
│  └── TRACE_LEVEL=deep to enable                                             │
│                                                                              │
│  HELPERS                                                                     │
│  ───────                                                                     │
│  profile_sanitizer.py (105 lines)   → Remove internal fields for frontend   │
│  company_size.py (45 lines)         → Employee count → size category        │
│  schema_management_cli.py (337 lines) → CLI for ontology management         │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 10.4 Flow-Specific Service Usage

```
┌─────────────────────────────────────────────────┐
│           SHARED SERVICES                       │
│  (Both Chat and Browse use these)               │
│                                                  │
│  • positioning_advice_service.py                │
│  • career_intelligence_service.py               │
│  • _generate_match_reasons() from enrichment.py │
└─────────────────────────────────────────────────┘
              ↙                    ↘
    ┌──────────────┐         ┌──────────────────┐
    │ CHAT FLOW    │         │ BROWSE FLOW      │
    │              │         │                  │
    │ Uses:        │         │ Uses:            │
    │ • enrichment │         │ • company_       │
    │   .py node   │         │   enrichment_    │
    │ • company_   │         │   service.py     │
    │   display_   │         │   (with cache)   │
    │   service.py │         │                  │
    └──────────────┘         └──────────────────┘
```

**Chat ONLY:**
- `company_display_service.py` - Converts enriched data to natural language text

**Browse ONLY:**
- `company_enrichment_service.py` - Orchestrates parallel enrichment with caching

### 10.2 Enrichment Cache Architecture

```
┌─────────────────────────────────────────────────────────────┐
│ EnrichmentCache (utils/enrichment_cache.py)                 │
│                                                              │
│ Cache Key: user_id:company_id:profile_hash                  │
│ Profile Hash: MD5(skills, current_role, target_role, ...)   │
│                                                              │
│ TTL: 24 hours                                                │
│ Auto-invalidation: Profile hash changes when user updates   │
│                                                              │
│ Performance:                                                 │
│ • Cache hit: <10ms                                           │
│ • Cache miss: 500-800ms (LLM call)                           │
│ • Expected hit rate: >60% after 24h, >75% after 30 days     │
└─────────────────────────────────────────────────────────────┘
```

### 10.3 Graph Enrich Integration

**Purpose:** Enhance company cards with statistical career intelligence from P→I and P→I→P graph walks.

```
┌─────────────────────────────────────────────────────────────────────────┐
│                     GRAPH ENRICH PIPELINE                                │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│  Enrichment Node (after compute_full_intelligence)                       │
│       │                                                                  │
│       ▼                                                                  │
│  ┌─────────────────────────────────────────────────────────────────┐    │
│  │  1. GET PROFESSION KEY                                          │    │
│  │     normalized_keys.current_role OR profile.target_role         │    │
│  └─────────────────────────────────────────────────────────────────┘    │
│       │                                                                  │
│       ▼                                                                  │
│  ┌─────────────────────────────────────────────────────────────────┐    │
│  │  2. GET INDUSTRY KEY (with per-batch caching)                   │    │
│  │     company.industry → ontology_cache.lookup_term()             │    │
│  └─────────────────────────────────────────────────────────────────┘    │
│       │                                                                  │
│       ▼                                                                  │
│  ┌─────────────────────────────────────────────────────────────────┐    │
│  │  3. P→I EMPLOYMENT SHARE                                        │    │
│  │     CareerGraphService.get_industries(profession_key)           │    │
│  │     If weight > 0:                                              │    │
│  │       career_intelligence.industry_fit.employment_share = weight│    │
│  │       "35% of Software Developers work in Information Technology"│   │
│  └─────────────────────────────────────────────────────────────────┘    │
│       │                                                                  │
│       ▼                                                                  │
│  ┌─────────────────────────────────────────────────────────────────┐    │
│  │  4. P→I→P ADJACENT ROLES (only if career_paths empty)           │    │
│  │     CareerGraphService.get_adjacent_roles(profession_key)       │    │
│  │     career_intelligence.career_paths = [role.to_name, ...]      │    │
│  └─────────────────────────────────────────────────────────────────┘    │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## 11. File Structure

### 11.1 Backend Organization

```
backend/
├── main.py                          # FastAPI app entry point
├── config/settings.py               # Environment configuration
├── core/
│   ├── llm.py                       # Gemini LLM setup (NEVER duplicate!)
│   ├── ontology_cache.py            # Taxonomy O(1) lookups (10,800+ synonyms)
│   ├── ontology_adapter.py          # Clean adapter for ontology access
│   ├── metrics.py                   # Performance tracking
│   ├── embeddings.py                # Sentence-transformers for semantic matching
│   ├── routing_config.py            # Routing weights and configuration
│   ├── search_context.py            # SearchContext dataclass (SSOT)
│   └── field_coverage.py            # Data-aware filtering (v5.0)
├── graph/
│   ├── state.py                     # Conversation state schema
│   ├── memory.py                    # Checkpointer (short-term)
│   ├── store.py                     # LangGraph Store (long-term)
│   ├── workflow/                    # WORKFLOW LAYER (v6.2)
│   │   ├── graph.py                 # Main workflow (7 composite nodes)
│   │   ├── __init__.py              # Package exports
│   │   └── nodes/                   # ORCHESTRATION LAYER
│   │       ├── __init__.py          # Exports 7 composite node functions
│   │       ├── ingest_and_prepare.py
│   │       ├── extract_and_normalize.py
│   │       ├── decide_route.py
│   │       ├── execute_search.py
│   │       ├── filter_context.py
│   │       ├── clarify_user.py
│   │       └── generate_response.py
│   └── components/                  # REUSABLE BUILDING BLOCKS (18 modules)
│       ├── extraction/              # Entity extraction logic
│       ├── normalization/           # Field normalization logic
│       ├── search/                  # Search strategies, scoring, ranking
│       ├── enrichment/              # Result enrichment logic
│       ├── response/                # Response generation logic
│       └── ... (13 more modules)    # clarification, context_filter, etc.
├── services/                        # BUSINESS LOGIC BY DOMAIN (~15K LOC)
│   ├── search/                      # Search domain
│   │   ├── core_search_service.py   # ★ Unified /chat + /browse pipeline
│   │   ├── job_matching_service.py  # Job-to-profile matching
│   │   └── filter_service.py        # Result filtering
│   ├── tiering/                     # Tiering domain
│   │   ├── company_tiering_service.py   # Tier A/B/C classification
│   │   └── company_validation_service.py
│   ├── intelligence/                # Career intelligence domain
│   │   ├── career_intelligence_service.py  # Skill gaps, career paths
│   │   ├── career_graph_service.py  # P→I, I→P graph traversals
│   │   └── positioning_advice_service.py
│   ├── enrichment/                  # Result enrichment domain
│   │   ├── company_enrichment_service.py  # LLM enrichment with caching
│   │   ├── company_display_service.py     # Format for display
│   │   └── explainability_service.py
│   ├── conversation/                # Conversation handling domain
│   │   ├── routing_service.py       # Hybrid routing decisions
│   │   ├── response_service.py      # Response orchestration
│   │   ├── context_memory_service.py
│   │   ├── turn_classification_service.py
│   │   ├── action_inference_service.py
│   │   ├── semantic_analysis_service.py
│   │   └── reference_resolution_service.py
│   ├── extraction/                  # Extraction domain
│   │   ├── extraction_service.py    # Entity extraction (Gemini)
│   │   └── normalization_service.py # Field normalization (ontology)
│   └── user/                        # User domain
│       ├── user_service.py          # User management
│       ├── browse_service.py        # Browse endpoint logic
│       └── portfolio_service.py     # Portfolio generation
├── utils/
│   ├── db_auth.py                   # Supabase operations (914 lines)
│   ├── behavioral_analysis.py       # Cross-session behavior analysis
│   ├── state_validation.py          # State corruption detection
│   ├── enrichment_cache.py          # 24h TTL cache for enrichment
│   ├── workflow_monitor.py          # SSE progress streaming
│   ├── flight_recorder.py           # JSONL trace logging (optional)
│   ├── profile_sanitizer.py         # Frontend data sanitization
│   ├── company_size.py              # Employee count → size category
│   └── schema_management_cli.py     # Ontology management CLI
├── models/
│   ├── profile.py                   # UserProfile (27 fields)
│   ├── portfolio_schemas.py         # Portfolio templates and sections
│   ├── career_graph_response.py     # Graph walk response contract
│   └── user_interactions.py         # Feedback, bookmarks, reports (380 lines)
├── routes/                          # API route handlers (6 files)
│   ├── admin_routes.py              # /admin/* endpoints
│   ├── chat_routes.py               # /chat/* endpoints
│   ├── companies_routes.py          # /api/companies/* endpoints
│   ├── jobs_routes.py               # /api/jobs/* endpoints
│   ├── portfolio_routes.py          # /portfolio/* endpoints
│   └── user_interactions_routes.py  # /api/feedback, /api/bookmarks, etc.
├── middleware/
│   ├── auth.py                      # JWT authentication
│   └── error_handler.py             # Global error handling
└── ontologies/                      # Taxonomy JSON files (15 files)
    ├── industries.json              # 847 industries (NAICS, NACE)
    ├── professions.json             # 550 roles (ISCO, O*NET)
    ├── skills.json                  # 1,267 skills
    ├── locations.json               # 500+ locations (ISO 3166)
    ├── languages.json               # 39 languages (ISO 639)
    ├── career_levels.json           # 12 levels (IC + Management)
    ├── education.json               # 380 fields (ISCED-F)
    ├── profession_to_industries.json # P→I mapping (431 professions)
    ├── industry_to_professions.json  # I→P mapping (57 industries)
    └── ... (6 more mapping/audit files)
```

### 11.2 Frontend Organization

```
frontend/
├── app/                             # Next.js App Router
│   ├── page.tsx
│   ├── layout.tsx
│   └── auth/
├── components/
│   ├── chat/
│   │   ├── ChatInterface.tsx
│   │   ├── ChatInput.tsx
│   │   └── MessageBubble.tsx
│   ├── companies/
│   │   └── CompaniesPanel.tsx
│   ├── dashboard/
│   │   ├── SavedCompaniesKanban.tsx       # Three-column kanban orchestrator
│   │   ├── KanbanCompanyList.tsx          # Interested companies column
│   │   ├── KanbanJobsPanel.tsx            # Jobs discovery panel
│   │   ├── KanbanShortlistPanel.tsx       # Shortlisted jobs column
│   │   └── KanbanNetworkingPanel.tsx      # Connect & Engage column
│   └── profile/
│       └── ProfileModal.tsx
└── lib/supabase.ts
```

---

## 12. API Reference

### 12.1 Core Endpoints

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           API ENDPOINTS                                      │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  CHAT                                                                        │
│  ────                                                                        │
│  POST /chat/initialize         Start or resume conversation                  │
│       Body: { session_id?: string }                                          │
│       Returns: { session_id, is_returning_user, profile }                   │
│                                                                              │
│  POST /chat                    Send a message                                │
│       Body: { session_id, content }                                          │
│       Returns: { message, panel_data: { companies } }                       │
│                                                                              │
│  ───────────────────────────────────────────────────────────────────────    │
│                                                                              │
│  USER                                                                        │
│  ────                                                                        │
│  GET  /user/profile            Get your profile                              │
│  PUT  /user/profile            Update your profile                           │
│  GET  /user/conversations      Get conversation history                      │
│  DELETE /user/delete-all-data  Delete all your data (GDPR)                  │
│                                                                              │
│  ───────────────────────────────────────────────────────────────────────    │
│                                                                              │
│  DISCOVERY                                                                   │
│  ─────────                                                                   │
│  GET  /api/companies/browse    Browse companies with conditional enrichment │
│       Params: limit=10, sort=best_match, industry?, search?, enrich=true    │
│       Returns: { companies: [...], enriched: bool } (8-10 best matches)     │
│       - Authenticated: Personalized match_reasons + positioning_advice       │
│       - Anonymous: Fast basic cards (<1s, no enrichment)                    │
│       - Cache: <500ms warm, 5-8s cold (24h TTL, profile-aware)              │
│                                                                              │
│  ───────────────────────────────────────────────────────────────────────    │
│                                                                              │
│  SYSTEM                                                                      │
│  ──────                                                                      │
│  GET  /health                  Check if system is healthy                    │
│  GET  /                        API info and version                          │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 12.2 Full Endpoint Listing (50+ Total)

**Router Mounts** (main.py):
| Router File | Prefix | Purpose |
|-------------|--------|---------|
| `routes/admin_routes.py` | `/admin` | Admin dashboard, health |
| `routes/chat_routes.py` | `/chat` | Chat workflow, initialize |
| `routes/companies_routes.py` | `/api/companies` | Browse, matches, save |
| `routes/jobs_routes.py` | `/api/jobs` | View jobs, job details |
| `routes/portfolio_routes.py` | `/portfolio` | Portfolio generation |
| `routes/user_interactions_routes.py` | `/api` | Feedback, bookmarks, reports |

```
MAIN ROUTES (32 endpoints in main.py)
═════════════════════════════════════

CHAT
────
POST   /chat/initialize                       Start or resume conversation
POST   /chat                                  Send message through workflow
GET    /chat/progress/{session_id}            SSE progress stream

COMPANIES
─────────
POST   /api/companies/save                    Save company from chat
GET    /api/companies/saved                   Get all saved companies
GET    /api/companies/browse                  Browse with conditional enrichment
PATCH  /api/companies/saved/{id}/status       Update company status
DELETE /api/companies/saved/remove            Remove saved company

JOBS DISCOVERY & SHORTLISTING
─────────────────────────────
POST   /api/companies/{name}/jobs             Get jobs from DB (60-day window)
POST   /api/jobs/shortlist                    Add job to shortlist
GET    /api/jobs/shortlist                    Get shortlisted jobs
DELETE /api/jobs/shortlist/{id}               Remove from shortlist
DELETE /api/jobs/shortlist                    Clear all shortlisted jobs

NETWORKING INTELLIGENCE
───────────────────────
POST   /api/jobs/connect-engage               Generate networking guidance

SCHEMA
──────
GET    /api/schema/industries                 List normalized industries
POST   /api/schema/normalize                  Normalize an industry term

USER
────
GET    /user/profile                          Get authenticated user profile
PUT    /user/profile                          Update user profile
GET    /user/conversations                    Get conversation history
GET    /user/data-summary                     Preview data before deletion
DELETE /user/delete-all-data                  Delete all user data (GDPR)
GET    /user/role                             Get current user role

CONVERSATION
────────────
GET    /conversation/{thread_id}              Get conversation history
DELETE /conversation/{thread_id}              Clear conversation history

ADMIN
─────
GET    /admin/migration-status                Database migration status
POST   /admin/set-role                        Set user role
GET    /admin/users                           List users
GET    /admin/audit-logs                      Get audit logs
GET    /admin/analytics                       System analytics

SYSTEM
──────
GET    /                                      API info and version
GET    /health                                System health check
GET    /debug/context/{thread_id}             Inspect conversation context
GET    /test/db-connection                    Test database connectivity

───────────────────────────────────────────────────────────────────────

PORTFOLIO ROUTES (5 endpoints, prefix: /portfolio)
══════════════════════════════════════════════════
POST   /portfolio/generate                    Generate portfolio from profile
POST   /portfolio/regenerate                  Regenerate with new template
GET    /portfolio/templates                   List available templates
GET    /portfolio/field-mappings              Get field mapping config
GET    /portfolio/preview/{user_id}           Preview portfolio

───────────────────────────────────────────────────────────────────────

USER INTERACTIONS ROUTES (13 endpoints, prefix: /api)
═════════════════════════════════════════════════════

FEEDBACK
────────
POST   /api/feedback                          Submit feedback
GET    /api/feedback/history                  Get feedback history
GET    /api/feedback/analytics                Feedback analytics

BOOKMARKS
─────────
POST   /api/bookmarks                         Create bookmark
GET    /api/bookmarks                         Get all bookmarks
PUT    /api/bookmarks/{id}                    Update bookmark
DELETE /api/bookmarks/{id}                    Delete bookmark

REPORTS
───────
POST   /api/reports                           Generate report
GET    /api/reports/{id}/status               Check report status
GET    /api/reports                           List all reports

SESSION & HEALTH
────────────────
POST   /api/session/validate                  Validate session
GET    /api/interactions/analytics            Interaction analytics
GET    /api/interactions/health               Interactions health check
```

### 12.3 API Examples

**Chat Request:**
```bash
# Initialize conversation
curl -X POST http://localhost:8000/chat/initialize \
  -H "Content-Type: application/json" \
  -d '{"session_id": "my-session"}'

# Send message
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"session_id": "my-session", "content": "Show me AI companies in Berlin"}'
```

**Browse Companies:**
```bash
# Browse companies (returns 8-10 best matches based on user profile)
curl -X GET "http://localhost:8000/api/companies/browse?limit=10&sort=best_match" \
  -H "Authorization: Bearer YOUR_TOKEN"
```

---

## 13. Quick Start Guide

### 13.1 Starting the Application

```bash
# BACKEND (Terminal 1)
cd backend
source venv/bin/activate  # REQUIRED!
python main.py
# Server: http://localhost:8000
# API docs: http://localhost:8000/docs

# FRONTEND (Terminal 2)
cd frontend
npm run dev
# App: http://localhost:3000
```

### 13.2 Environment Variables

Create `backend/.env`:
```env
# Required
GOOGLE_API_KEY=your_gemini_api_key

# Supabase (for production)
SUPABASE_URL=your_supabase_url
SUPABASE_ANON_KEY=your_supabase_key

# Optional
DEBUG=true
LANGSMITH_API_KEY=your_langsmith_key  # For tracing
```

### 13.3 Quick Reference Card

```
START BACKEND:     cd backend && source venv/bin/activate && python main.py
START FRONTEND:    cd frontend && npm run dev

BACKEND URL:       http://localhost:8000
FRONTEND URL:      http://localhost:3000
API DOCS:          http://localhost:8000/docs

KEY FILES:
  Workflow:          backend/graph/workflow/graph.py (7 composite nodes)
  Orchestration:     backend/graph/workflow/nodes/ (thin wrappers, no business logic)
  Components:        backend/graph/components/ (18 reusable building blocks)
  Business Logic:    backend/services/{domain}/ (7 domains, ~15K LOC - SSOT)
  Unified Search:    backend/services/search/core_search_service.py (/chat + /browse)
  State Schema:      backend/graph/state.py
  Turn Classification: backend/services/conversation/turn_classification_service.py (SINGLE SOURCE!)
  LLM Config:        backend/core/llm.py (NEVER duplicate genai.configure!)
  Invariant Tests:   backend/tests/invariants/ (18 test files guard contracts)

IMPORTANT RULES:
  1. ALWAYS activate venv before running Python
  2. NEVER call genai.configure() in endpoints - use core/llm.py
  3. Check CLAUDE.md before making changes
```

---

## 14. Architecture Evolution

### 14.1 Major Refactors

| Refactor | Date | Impact |
|----------|------|--------|
| **SearchContext SSOT** | 2024-12-02 | Eliminated context loss, unified state location |
| **Filter Priority Hierarchy** | 2024-12-02 | Industry > Role > Company Type precedence |
| **Dual-Term Search** | 2024-12-02 | Raw terms for DB, canonical for LLM |
| **v3.0 Node Reduction** | 2024-12-14 | 16 → 7 nodes (56% reduction) |
| **v3.1 Hexagonal** | 2024-12-15 | Clean separation: workflow → orchestration → domains |
| **Scoring Simplification** | 2024-12-14 | 14-dim → 6-factor, 1200 lines deleted |
| **Key-Based Normalization** | 2024-12-19 | `normalized_keys` for guaranteed graph joins |
| **Ontology Expansion** | 2024-12-19 | 431 P→I mappings, 57 I→P industries, balanced coverage |
| **Key-First Search (Phase 1A)** | 2024-12-20 | Search uses `get_db_label_terms(key)` for consistent lookups |
| **P→I Graph Walk (Phase 1B)** | 2024-12-20 | Profession-based industry expansion via `CareerGraphService` |
| **Context Filter Keys (Phase 2)** | 2024-12-20 | Location filtering uses `database_locations` from ontology |
| **Routing Key Confidence (Phase 3A)** | 2024-12-20 | Route to clarification when key lookup fails (unmapped terms) |
| **Enrichment Skill Context (Phase 3B)** | 2024-12-20 | Profession key → core skills for richer match explanations |
| **Graph Enrich Integration** | 2024-12-20 | P→I employment share + P→I→P adjacent roles in enrichment |
| **DB-First Jobs** | 2024-12-24 | Jobs from `jobs` table, removed Serper/Gemini web search |
| **DB-First Chat + Matches** | 2024-12-26 | Chat prioritizes Tier A/B, supplements with Tier C; Matches strict DB-only |
| **State Consolidation** | 2024-12-27 | Unified tiering paths, removed flight recorder from prod |
| **Constraint System (v4.0)** | 2024-12-28 | Must/prefer classification for hard vs soft constraints |
| **Intent Precedence (v4.0)** | 2024-12-29 | Single decision point for industry anchor protection, strict 5-pattern detection |
| **Data-Aware Filtering (v5.0)** | 2024-12-30 | Replaced constraint_strength with field coverage-based filtering |
| **Full Architecture Audit (v5.0)** | 2024-12-30 | Complete codebase audit, updated domains/services/utils/frontend docs |
| **Field-Weighted Text Scoring** | 2024-12-31 | Elasticsearch BM25F-style scoring: name=100%, industries=80%, desc+producer=60%, desc=30% |
| **Search Dead Code Removal** | 2024-12-31 | Removed ~2,500 lines: orphaned strategies/ folder, disabled semantic/broad_search |
| **Services-First Architecture (v6.0)** | 2025-01-05 | Eliminated `domains/`, consolidated logic in `services/` (~15,000 LOC), stateless typed results |
| **Unified Search Pipeline (v6.1)** | 2025-01-06 | `core_search_service.py` unifies /chat and /browse; explicit field tracking; three-tier classification (A/B/C) |
| **Directory Restructure (v6.2)** | 2025-01-06 | Semantic naming: `nodes/`→`components/`, `nodes_v3/`→`workflow/nodes/`, `services/` by domain (7 domains) |

### 14.2 Key Bug Fixes

| Issue | Solution |
|-------|----------|
| Context loss on refinements | SearchContext dataclass as SSOT |
| Multi-turn constraint loss | ADDITIVE_FIELDS merge in context_memory |
| Location type mismatch | Pydantic Union types with coercion |
| Intent filter over-removal | LLM-as-a-Judge for validated results |

### 14.3 Feature Additions

| Feature | Description |
|---------|-------------|
| **Career Intelligence** | Skill gaps, career paths, industry fit (pure ontology, <10ms) |
| **Preference Filtering** | Visa, salary, language across all search systems |
| **Quality Filtering** | 8-10 best matches, not 20 |
| **Profile Alignment** | 27-field profile with priorities |
| **Graph Enrich UI** | Industry fit badge, explanation line, similar roles in company cards |

---

## 15. Deprecated Code

```
backend/_deprecated/
├── README.md                      # Deprecation notes
└── services/
    ├── serper_service.py          # Web search via Serper API (replaced by DB)
    ├── grounded_job_service.py    # Gemini grounded search (replaced by DB)
    ├── live_job_checker.py        # Career page scraper (replaced by DB)
    └── job_extraction/            # ATS extraction utilities (unused)
```

**Deprecation context:**
- All job data now comes from `jobs` table (60-day freshness)
- Web search/scraping replaced by verified DB companies
- Code preserved for reference, not imported anywhere

---

## 16. Major Entry Points by File

### Backend API (`backend/main.py`)

#### Request Models
- **`InitializeRequest`** - Model for conversation initialization

#### API Endpoints
- **`@app.on_event("startup")`** - Initialize async components, validate configuration
- **`@app.get("/")`** - Root endpoint returning API status and capabilities
- **`@app.get("/health")`** - Health check endpoint with system configuration status
- **`@app.post("/chat/initialize")`** - Initialize or resume conversation, handles returning users
- **`@app.post("/chat")`** - Main chat endpoint processing messages through workflow
- **`@app.get("/conversation/{thread_id}")`** - Get conversation history with access control
- **`@app.delete("/conversation/{thread_id}")`** - Clear conversation history
- **`@app.get("/user/profile")`** - Get authenticated user's profile
- **`@app.put("/user/profile")`** - Update user profile in database
- **`@app.get("/user/conversations")`** - Get user's recent conversations
- **`@app.delete("/user/delete-all-data")`** - GDPR-compliant data deletion
- **`@app.get("/user/data-summary")`** - Show user data before deletion
- **`@app.get("/admin/migration-status")`** - Database migration status (debug only)
- **`@app.get("/test/db-connection")`** - Test database connectivity
- **`@app.get("/api/schema/industries")`** - List all normalized industries
- **`@app.post("/api/schema/normalize")`** - Normalize an industry term

### Workflow Engine (`backend/graph/workflow/graph.py`)

#### Core Functions
- **`create_workflow_v3()`** (line 231) - Build the StateGraph workflow
- **`get_workflow_v3()`** (line 327) - Get compiled workflow with checkpointer
- **`create_test_workflow_v3()`** (line 362) - Create workflow for testing
- **`workflow_health_check()`** (line 387) - Perform workflow health validation
- **`log_integration_status()`** (line 423) - Log workflow integration status

#### Workflow v3 Node Functions (lines 118-194)
- **`ingest_and_prepare_node()`** - Check user status and prepare turn state
- **`extract_and_normalize_node()`** - Extract intent/entities with Gemini, normalize to canonical forms
- **`decide_route_node()`** - Multi-factor routing decision (semantic, action inference, reference resolution)
- **`execute_search_node()`** - Execute company search with multiple strategies
- **`filter_context_node()`** - Apply filters to existing results
- **`clarify_user_node()`** - Generate clarification requests for missing info
- **`generate_response_node()`** - Enrich results and generate contextual response

#### Routing Functions (lines 195-229)
- **`route_after_ingest()`** - Route to extraction or direct response
- **`route_after_decide()`** - Route to search/filter/clarify/response based on intent

### Frontend Entry Points (High Level)

- **Next.js App Router:** `frontend/app/` (pages, layouts, auth)
- **Primary Surfaces:** Chat interface, Results/Companies panel, Profile modal, Saved/Kanban view, Portfolio preview

### Backend Services

#### CompanyDisplayService (`services/enrichment/company_display_service.py`)
- **`prepare_companies_for_display()`** - Format company data for frontend display
- **`group_companies_by_relevance()`** - Group companies by relevance scores
- **`calculate_match_score()`** - Calculate user-company compatibility scores
- **`generate_panel_data()`** - Create structured data for company panel
- **`prepare_profile_for_frontend()`** - Sanitize profile data for frontend
- **`prepare_extracted_for_profile()`** - Format extracted data for profile use

#### PortfolioGeneratorService (`services/user/portfolio_service.py`)
- **`generate_portfolio()`** - Generate complete user portfolio
- **`generate_section()`** - Generate individual portfolio sections
- **`format_for_template()`** - Format portfolio data for specific templates

### Database Layer (`utils/db_auth.py`)

#### DatabaseAuthManager Class
- **`is_available()`** - Check if database connection is available
- **`get_migration_status()`** - Get current database migration status
- **`test_connection()`** - Test database connectivity and operations

#### Standalone Functions
- **`migrate_session_to_user()`** - Migrate anonymous session to authenticated user
- **`create_user_session()`** - Create new authenticated user session
- **`sync_profile_to_database()`** - Save user profile data to database
- **`get_user_profile()`** - Retrieve user profile from database
- **`log_user_interaction()`** - Log detailed interaction data for analytics
- **`calculate_profile_completion()`** - Calculate profile completeness percentage
- **`get_user_interaction_history()`** - Get user's interaction history
- **`get_user_search_patterns()`** - Analyze user search behavior patterns
- **`is_database_available()`** - Global function to check database availability

### Node Implementation Layer (`backend/graph/workflow/nodes/`)

Each composite node delegates to services (stateless, typed results):

| Node File | Main Export | Delegates To (services/{domain}/) |
|-----------|-------------|-----------------------------------|
| `ingest_and_prepare.py` | `ingest_and_prepare()` | `user/user_service.py` |
| `extract_and_normalize.py` | `extract_and_normalize()` | `extraction/extraction_service.py`, `extraction/normalization_service.py` |
| `decide_route.py` | `decide_route()` | `conversation/routing_service.py`, `conversation/turn_classification_service.py` |
| `execute_search.py` | `execute_search()` | `search/core_search_service.py`, `tiering/company_tiering_service.py` |
| `filter_context.py` | `filter_context()` | `search/filter_service.py` |
| `clarify_user.py` | `clarify_user()` | `conversation/response_service.py` |
| `generate_response.py` | `generate_response()` | `conversation/response_service.py`, `enrichment/company_display_service.py` |

### Services Business Logic (`backend/services/{domain}/`)

All business logic consolidated in 7 domain directories (v6.2):

**services/conversation/** - Conversation Handling:
- **`turn_classification_service.py`** - Classify turn type (1,100+ LOC)
- **`routing_service.py`** - Hybrid routing decisions
- **`context_memory_service.py`** - Context and conversation memory
- **`reference_resolution_service.py`** - Resolve "these", "those" references
- **`action_inference_service.py`** - Infer user intent from message
- **`semantic_analysis_service.py`** - Semantic parsing of user input
- **`response_service.py`** - Response orchestration

**services/search/** - Search & Matching:
- **`core_search_service.py`** - Unified /chat + /browse pipeline
- **`job_matching_service.py`** - Job-to-profile matching
- **`filter_service.py`** - Filter existing results by new criteria

**services/tiering/** - Tier Classification:
- **`company_tiering_service.py`** - A/B/C tier classification
- **`company_validation_service.py`** - Validation logic

**services/enrichment/** - Result Enrichment:
- **`company_display_service.py`** - Format companies for display
- **`company_enrichment_service.py`** - LLM enrichment with caching
- **`explainability_service.py`** - Match reason generation

**services/intelligence/** - Career Intelligence:
- **`career_intelligence_service.py`** - Skill gaps, career paths
- **`career_graph_service.py`** - P→I, I→P graph traversals
- **`positioning_advice_service.py`** - Positioning recommendations

**services/extraction/** - Entity Extraction:
- **`extraction_service.py`** - Entity extraction (Gemini)
- **`normalization_service.py`** - Field normalization (ontology)

**services/user/** - User Domain:
- **`user_service.py`** - User management
- **`browse_service.py`** - Browse endpoint logic
- **`portfolio_service.py`** - Portfolio generation

### Configuration & Middleware

#### Settings (`config/settings.py`)
- **`Settings`** - Pydantic-based configuration management with environment variables

#### Authentication (`middleware/auth.py`)
- **`AuthenticationMiddleware`** - FastAPI middleware for JWT token validation
- **`get_current_user()`** - Extract current authenticated user from request
- **`is_authenticated()`** - Check if request has valid authentication

#### Error Handler (`middleware/error_handler.py`)
- **`ErrorHandlerMiddleware`** - Global error handling with structured logging
- **`GlobalErrorHandler.capture_error()`** - Capture and log errors with context

---

## 17. Frontend Architecture

The frontend is a **Next.js 15** application with **React 19**, **TypeScript**, and **Tailwind CSS v4**.

### 17.1 Component Architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                    FRONTEND COMPONENT HIERARCHY                              │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  app/layout.tsx                                                              │
│  └── Providers: SettingsProvider, ToastProvider                              │
│       │                                                                      │
│       └── app/page.tsx                                                       │
│            └── MainLayout.tsx (orchestrator)                                 │
│                 │                                                            │
│                 ├── Sidebar.tsx (fixed, 80px)                               │
│                 │   ├── Navigation icons (Matches, Explore, Saved, Profile)│
│                 │   ├── Profile completion indicator                         │
│                 │   └── Account dropdown (admin/user actions)               │
│                 │                                                            │
│                 └── ChatInterface.tsx (main content area)                   │
│                      ├── Landing state (Perplexity-style search)            │
│                      ├── MessageBubble.tsx (user/bot messages)              │
│                      │   └── InlineCompanyCard.tsx (embedded results)       │
│                      ├── ChatInput.tsx (auto-resize textarea)               │
│                      └── TypingIndicator.tsx (SSE progress)                 │
│                                                                              │
│  MODAL COMPONENTS                                                            │
│  ────────────────                                                            │
│  ProfileModal.tsx      → Full-screen profile management (5 tabs)             │
│  PortfolioRenderer.tsx → Portfolio generation with template selection        │
│  SavedCompaniesKanban.tsx → 3-column Kanban board                           │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 17.2 Key Components

| Component | Lines | Purpose |
|-----------|-------|---------|
| `ChatInterface.tsx` | ~600 | Main chat UI, company saving, progress display |
| `ProfileModal.tsx` | ~700 | 5-tab profile editor (Goal, Priorities, Resume, Skills, Persona) |
| `SavedCompaniesKanban.tsx` | ~800 | Kanban: Interested → Shortlist → Connect & Engage |
| `Sidebar.tsx` | ~500 | Navigation, profile indicator, account dropdown |
| `PortfolioRenderer.tsx` | ~400 | Portfolio generation with caching |
| `MessageBubble.tsx` | ~300 | User/bot messages with inline company cards |

### 17.3 State Management

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                    STATE MANAGEMENT APPROACH                                 │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  NO REDUX/ZUSTAND - Uses React hooks and context only                        │
│                                                                              │
│  CONTEXTS                                                                    │
│  ────────                                                                    │
│  SettingsContext.tsx                                                         │
│  ├── theme, language, notifications, privacy settings                        │
│  └── LocalStorage persistence                                                │
│                                                                              │
│  HOOKS                                                                       │
│  ─────                                                                       │
│  useAuth.ts (88 lines)                                                       │
│  ├── user, session, loading, error state                                     │
│  ├── signUp(), signIn(), signOut()                                           │
│  └── Wraps Supabase Auth                                                     │
│                                                                              │
│  useChat.ts (~400 lines)                                                     │
│  ├── messages, isLoading, sessionId state                                    │
│  ├── SSE progress stream connection                                          │
│  ├── Session persistence (sessionStorage)                                    │
│  └── sendMessage() with auth headers                                         │
│                                                                              │
│  SESSION PERSISTENCE                                                         │
│  ───────────────────                                                         │
│  • Chat state: sessionStorage (per-tab)                                      │
│  • Settings: localStorage (cross-tab)                                        │
│  • Auth: Supabase JWT (HttpOnly cookie)                                     │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 17.4 Backend API Integration

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                    FRONTEND → BACKEND API CALLS                              │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  CHAT (useChat.ts)                                                           │
│  ────                                                                        │
│  POST /chat/initialize    → Initialize conversation                          │
│  POST /chat               → Send message                                     │
│  GET  /chat/progress/{id} → SSE progress stream                             │
│                                                                              │
│  USER (Sidebar.tsx, ProfileModal.tsx)                                        │
│  ────                                                                        │
│  GET  /user/profile       → Fetch profile                                    │
│  PUT  /user/profile       → Save profile (27 fields)                         │
│  GET  /user/role          → Check admin status                               │
│  DELETE /user/delete-all-data → GDPR deletion                               │
│                                                                              │
│  COMPANIES (ChatInterface.tsx, SavedCompaniesKanban.tsx)                     │
│  ─────────                                                                   │
│  POST   /api/companies/save           → Save from chat                       │
│  GET    /api/companies/saved          → List saved                           │
│  DELETE /api/companies/saved/remove   → Remove saved                         │
│  PATCH  /api/companies/saved/{id}/status → Update Kanban status             │
│                                                                              │
│  JOBS (SavedCompaniesKanban.tsx)                                             │
│  ────                                                                        │
│  POST   /api/companies/{name}/jobs    → Fetch company jobs                   │
│  POST   /api/jobs/shortlist           → Add to shortlist                     │
│  GET    /api/jobs/shortlist           → List shortlisted                     │
│  DELETE /api/jobs/shortlist/{id}      → Remove from shortlist                │
│  POST   /api/jobs/connect-engage      → Generate networking guidance         │
│                                                                              │
│  PORTFOLIO (PortfolioRenderer.tsx)                                           │
│  ─────────                                                                   │
│  POST /portfolio/generate             → Generate portfolio                   │
│                                                                              │
│  INTERACTIONS (userInteractionsApi.ts)                                       │
│  ────────────                                                                │
│  POST /api/feedback                   → Submit thumbs up/down                │
│  CRUD /api/bookmarks                  → Bookmark management                  │
│  POST /api/reports                    → Report content                       │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 17.5 Real-Time Progress (SSE)

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                    SSE WORKFLOW PROGRESS FLOW                                │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  Frontend (useChat.ts)          Backend (workflow_monitor.py)               │
│  ─────────────────────          ─────────────────────────────               │
│                                                                              │
│  1. User clicks "Send"                                                       │
│         │                                                                    │
│         ├──→ Connect to GET /chat/progress/{sessionId}                      │
│         │         │                                                          │
│         │         └──→ WorkflowMonitor.subscribe(sessionId)                 │
│         │                      │                                             │
│         └──→ POST /chat        │                                            │
│               │                │                                             │
│               ▼                ▼                                             │
│  2. Workflow executes    Events broadcast via asyncio.Queue                  │
│         │                                                                    │
│         │    ←──── { type: "progress", step: "Extracting..." }              │
│         │    ←──── { type: "progress", step: "Searching..." }               │
│         │    ←──── { type: "progress", step: "Generating..." }              │
│         │    ←──── { type: "complete" }                                     │
│         │                                                                    │
│  3. TypingIndicator.tsx shows step names                                     │
│                                                                              │
│  NODE_DISPLAY_NAMES (user-visible):                                          │
│  • "Analyzing your request..."                                               │
│  • "Finding companies..."                                                    │
│  • "Enriching results..."                                                    │
│  • "Generating response..."                                                  │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 17.6 File Structure

```
frontend/
├── app/                              # Next.js App Router
│   ├── page.tsx                      # Home → MainLayout
│   ├── layout.tsx                    # Root providers
│   ├── globals.css                   # Tailwind v4 imports
│   ├── auth/
│   │   ├── login/page.tsx            # Login form
│   │   └── signup/page.tsx           # Signup form
│   ├── admin/
│   │   ├── page.tsx                  # Admin dashboard
│   │   ├── users/page.tsx            # User management
│   │   └── audit-logs/page.tsx       # Audit logs
│   └── landing/page.tsx              # Marketing landing
│
├── components/
│   ├── layout/
│   │   └── MainLayout.tsx            # Main orchestrator
│   ├── chat/
│   │   ├── ChatInterface.tsx         # Primary chat UI
│   │   ├── ChatInput.tsx             # Message input
│   │   ├── MessageBubble.tsx         # Message rendering
│   │   ├── TypingIndicator.tsx       # Progress display
│   │   └── InlineCompanyCard.tsx     # Embedded company cards
│   ├── sidebar/
│   │   └── Sidebar.tsx               # Navigation sidebar
│   ├── profile/
│   │   └── ProfileModal.tsx          # Profile editor
│   ├── dashboard/
│   │   ├── SavedCompaniesKanban.tsx  # Kanban board
│   │   ├── KanbanCompanyList.tsx     # Interested column
│   │   ├── KanbanJobsPanel.tsx       # Jobs panel
│   │   ├── KanbanShortlistPanel.tsx  # Shortlist column
│   │   └── KanbanNetworkingPanel.tsx # Connect column
│   ├── portfolio/
│   │   └── PortfolioRenderer.tsx     # Portfolio generation
│   ├── opportunities/
│   │   ├── OpportunityCard.tsx       # Company card
│   │   └── types.ts                  # Shared types
│   └── ui/
│       ├── Toast.tsx                 # Toast notifications
│       └── LoadingSpinner.tsx        # Loading states
│
├── hooks/
│   ├── useAuth.ts                    # Auth state management
│   └── useChat.ts                    # Chat state + SSE
│
├── contexts/
│   └── SettingsContext.tsx           # Global settings
│
├── lib/
│   ├── supabase.ts                   # Supabase client
│   └── userInteractionsApi.ts        # API client class
│
└── types/
    └── index.ts                      # TypeScript interfaces
```

---

## 18. Related Documentation

| Document | Purpose |
|----------|---------|
| `CLAUDE.md` | Development guide |
| `CHANGELOG.md` | Version history |
| `backend/graph/CLAUDE.md` | Workflow details |
| `backend/services/CLAUDE.md` | Services architecture |
| `backend/ontologies/DESIGN.md` | Ontology design contract |
| `backend/_deprecated/README.md` | Deprecated code (Serper, grounded job search) |
| `docs/` | Detailed implementation docs |

**Full Details:** See `docs/` folder for implementation specifics

---

## Grounding Guardrail

**Purpose:** This section ensures the architecture documentation reflects actual production code.

**Rules for future updates:**
1. **Evidence Required:** Every architectural claim must cite a source file (e.g., `company_tiering_service.py:156`)
2. **No Speculation:** Document only as-built behavior, not planned or aspirational features
3. **Verify Before Documenting:** Run grep/find to confirm code exists before adding to this document
4. **Cross-Surface Contracts:** Any invariant that spans multiple surfaces (chat, browse, kanban) belongs in Section 4

**Validation Commands:**
```bash
# Verify tiering tiers exist
rg "tier.*[ABC]" backend/services/tiering/company_tiering_service.py

# Verify services exist (by domain)
find backend/services -name "*.py" -type f | wc -l

# Verify workflow nodes
rg "def (ingest|extract|decide|execute|filter|clarify|generate)" backend/graph/workflow/nodes/

# Check deprecated folder structure
ls -la backend/_deprecated/
```

**Last Audit:** 2024-12-30 (Full codebase audit: all services, utils, domains, frontend verified)

---

## Appendix (Reference / Detailed Design)

This appendix contains detailed implementation content moved from the main body to keep the architecture document readable.

### Appendix A: Full Conceptual 12-Step Workflow Diagram

*Historical/explanatory diagram of message processing flow. See Section 5.1 for runtime-accurate 7-node view.*

### Appendix B: ConversationState Field Ownership Chart

*Detailed field-by-field ownership table. See Section 5.3 for summary.*

### Appendix C: Search Pipeline Details

Detailed search architecture including:
- Multi-strategy cascade: TEXT_SEARCH → EXACT → FUZZY → LLM FALLBACK (if <2 DB results)
- Module structure: `backend/graph/components/search/` with processing/, ranking/
- Field-weighted text scoring: BM25F-style relevance (name > industries > description)
- Producer vs Consumer detection: Companies that BUILD a technology rank higher than users
- Intent-filter pipeline: Producer vs User distinction (e.g., Intel vs Dell for "semiconductor")
- Preference filtering: Two-tier (Database WHERE + LLM prompt constraints)

*Note: `semantic_search` and `broad_search` removed in v5.1 (redundant with `text_search`).*

### Appendix D: Ontology Examples

**Industry Entry Example** (`industries.json`):
```json
{
  "financial_technology": {
    "canonical_name": "Financial Technology",
    "naics_codes": ["5239", "5221"],
    "synonyms": ["fintech", "fin-tech"]
  }
}
```

**Profession Entry Example** (`professions.json`):
```json
{
  "software_developers": {
    "canonical_name": "Software Developers",
    "isco_major_group": "2",
    "synonyms": ["developer", "software engineer"]
  }
}
```

### Appendix E: Historical Notes / Deprecated Pipeline Details

See `backend/_deprecated/README.md` for deprecated code including:
- Serper web search service
- Grounded job search service
- Live job checker (career page scraper)
