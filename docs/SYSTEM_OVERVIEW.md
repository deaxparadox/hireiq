# System Overview

**Version:** 3.2 (Hexagonal Architecture - Domain Separation)

## What This System Is

An AI career advisor and company matcher that uses an **agentic RAG architecture** over Supabase to:

- Understand natural-language career queries
- Run multi-step, multi-turn company search and matching
- Enrich results with career intelligence (fit, skill gaps, positioning advice)

**It behaves more like a search/matching engine than a simple chatbot.**

---

## Architecture at a Glance

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              FRONTEND (Next.js 15)                          │
│                         React 19 + TypeScript + Tailwind                    │
└─────────────────────────────────────────────────────────────────────────────┘
                                      │
                                      ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                           BACKEND (FastAPI + Python)                        │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                 WORKFLOW LAYER: graph/workflow_v3.py                 │   │
│  │                 (LangGraph StateGraph, routing edges)                │   │
│  │                                                                      │   │
│  │   ┌───────────────────┐     ┌───────────────────────────┐           │   │
│  │   │ ingest_and_prepare│ ──▶ │ extract_and_normalize     │           │   │
│  │   └───────────────────┘     └─────────────┬─────────────┘           │   │
│  │                                           ▼                          │   │
│  │                             ┌───────────────────────────┐           │   │
│  │                             │      decide_route         │           │   │
│  │                             └───────────┬───────────────┘           │   │
│  │                    ┌────────┬───────────┼───────────┬────────┐      │   │
│  │                    ▼        ▼           ▼           ▼        ▼      │   │
│  │              execute_  filter_    clarify_    direct   generate_    │   │
│  │               search   context     user      response   response    │   │
│  │                    └────────┴───────────┴───────────┴────────┘      │   │
│  │                                         │                            │   │
│  │                                         ▼ END                        │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                      │                                      │
│                                      │ imports                              │
│                                      ▼                                      │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                ORCHESTRATION LAYER: graph/nodes_v3/                  │   │
│  │           (7 thin wrappers: read state → call domain → write state) │   │
│  │                        NO BUSINESS LOGIC HERE                        │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                      │                                      │
│                                      │ imports                              │
│                                      ▼                                      │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                    DOMAIN LAYER: domains/                            │   │
│  │            (Pure business logic, framework-agnostic)                 │   │
│  │                                                                      │   │
│  │   ┌────────────────┐ ┌────────────────┐ ┌────────────────┐          │   │
│  │   │ conversation/  │ │ response/      │ │ nlu/ (facade)  │          │   │
│  │   │ • context      │ │ • generation   │ │ • extraction   │          │   │
│  │   │ • turn_utils   │ │ • enrichment   │ │ • normalization│          │   │
│  │   │ • user_check   │ │ • feedback     │ │                │          │   │
│  │   └────────────────┘ └────────────────┘ └────────────────┘          │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
│  ┌──────────────────┐  ┌──────────────────┐  ┌──────────────────────────┐  │
│  │  Ontology Cache  │  │   Search Engine  │  │  Career Intelligence     │  │
│  │  ─────────────── │  │  ──────────────  │  │  ────────────────────    │  │
│  │  • Industries    │  │  • Multi-strategy│  │  • Skill gap analysis    │  │
│  │  • Professions   │  │  • 6-factor score│  │  • Industry fit scoring  │  │
│  │  • Skills        │  │  • Deduplication │  │  • Positioning advice    │  │
│  │  • Locations     │  │  • LLM fallback  │  │  • Career path mapping   │  │
│  └──────────────────┘  └──────────────────┘  └──────────────────────────┘  │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
                                      │
                    ┌─────────────────┼─────────────────┐
                    ▼                 ▼                 ▼
             ┌───────────┐    ┌─────────────┐    ┌───────────────┐
             │ Supabase  │    │   SQLite    │    │  Google       │
             │ Postgres  │    │ Checkpoints │    │  Gemini 2.5   │
             │           │    │             │    │  (Grounded)   │
             │ • Companies│    │ • Sessions  │    │               │
             │ • Profiles │    │ • Context   │    │ • Extraction  │
             │ • Jobs     │    │ • Memory    │    │ • Enrichment  │
             └───────────┘    └─────────────┘    └───────────────┘
```

---

## Tech Stack

| Layer | Technology | Purpose |
|-------|------------|---------|
| Frontend | Next.js 15, React 19, TypeScript | Server components, real-time UI |
| Frontend Types | Centralized in `frontend/types/index.ts` | Shared interfaces (Company, Message, PanelData, ProfileData) |
| Styling | Tailwind CSS v4 | Utility-first responsive design |
| Backend | FastAPI, Python 3.9+ | Async API with comprehensive middleware |
| Workflow | `graph/workflow_v3.py` | LangGraph StateGraph, routing edges, 7 composite nodes |
| Orchestration | `graph/nodes_v3/` | Thin wrappers (read state → call domain → write state) |
| Domain Logic | `domains/` | Pure business logic, framework-agnostic, testable |
| Routing Config | `core/routing_config.py` | Centralized thresholds for clarification/routing decisions |
| LLM | Google Gemini 2.5 Flash | Extraction, grounded search, enrichment |
| Database | Supabase PostgreSQL | Companies, profiles, analytics |
| Checkpoints | AsyncSQLite | Conversation state persistence |
| Ontology | JSON-based cache | 9,200+ synonym mappings, NAICS/ISCO codes |

---

## Request Flow: What Happens When a User Searches

```
User: "Find me fintech startups in Amsterdam with visa sponsorship"
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│ 1. EXTRACTION (Gemini LLM)                                                  │
│    Raw terms: fintech, startups, Amsterdam, visa sponsorship                │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│ 2. NORMALIZATION (Ontology Cache)                                           │
│    fintech → "Financial Technology" + synonyms ["fintech", "fin-tech"]      │
│    Amsterdam → location_id with country/region metadata                     │
│    startups → company_type: "startup" | funding_stage: "seed/series_a"      │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│ 3. CONTEXT MEMORY                                                           │
│    Merge with existing SearchContext (accumulated constraints from prior    │
│    turns). Profile fallback for missing preferences.                        │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│ 4. HYBRID ROUTING (Deterministic + LLM)                                     │
│    Intent: search_companies (not refinement, not clarification)             │
│    Confidence: 0.92                                                         │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│ 5. MULTI-STRATEGY SEARCH                                                    │
│    ┌─────────────┐ ┌─────────────┐ ┌─────────────┐ ┌─────────────────────┐  │
│    │ Exact Match │ │ Fuzzy Match │ │  Semantic   │ │ LLM Grounded Search │  │
│    │  (Supabase) │ │  (Supabase) │ │ (pgvector)  │ │ (Gemini + Web)      │  │
│    └──────┬──────┘ └──────┬──────┘ └──────┬──────┘ └──────────┬──────────┘  │
│           └───────────────┴───────────────┴──────────────────┘             │
│                                    │                                        │
│                                    ▼                                        │
│    Deduplicate → Intent Filter → 6-Factor Scoring → Rank                   │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│ 6. ENRICHMENT (Per Company)                                                 │
│    • Match reasons: "Your Python skills align with their stack"             │
│    • Positioning advice: "Emphasize your payments domain experience"        │
│    • Skill gap analysis: "Consider learning Kubernetes"                     │
│    • Career intelligence scores                                             │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│ 7. RESPONSE GENERATION                                                      │
│    Natural language summary + structured panel_data for UI                  │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## Why This Is Not "Just Another RAG Chatbot"

### 1. Multi-Turn, Constraint-Aware Search

Most RAG demos treat every message as a fresh query. This system:

- **Classifies each turn** as new search, refinement, continuation, clarification, etc. with a hybrid deterministic + LLM pipeline
- **Accumulates constraints across turns** (industry, location, salary, visa, language, etc.) so "fintech in Amsterdam → only startups → min 80k" remains consistent
- Uses **single sources of truth** for all state (see below), fixing typical context-loss bugs
- **Routes refinements to filter_context node** instead of re-querying the database, preserving context and improving response times

**State Management (v3.0 - unchanged from v2.14):**

| Data | Canonical Location | Purpose |
|------|-------------------|---------|
| Shown Companies | `conversation_context["shown_companies"]` | Full company objects for filtering/display |
| Turn Classification | `extraction_metadata["turn_classification"]` | Determines routing (new_search vs refinement) |
| Search Parameters | `SearchContext` dataclass | Accumulated search criteria |

**Refinement Flow Example (v3.0):**
```
User: "Show me fintech in Europe"      → execute_search → 6 companies
User: "Which ones are in London?"      → filter_context → 3 companies (no DB query)
User: "Tell me more about Wise"        → generate_response → Company details from shown_companies
```

### 2. Real Search Engine, Not a Single Vector Query

Instead of "embed → single pgvector query → answer", the system runs a **multi-strategy search cascade** over Supabase and external sources:

- **Exact, fuzzy, semantic, broad, and LLM-fallback strategies** run in parallel
- Post-processing includes deduplication, intent filtering (producer vs user of a technology), and **simple 6-factor relevance scoring**
- **Two-stage search:**
  - Stage 1: Company search on industry/location/preferences
  - Stage 2: Job search per company (role and skills), which dramatically improves coverage and accuracy

This is closer to **production search architecture** than a typical RAG toy.

### 3. Domain Ontology + Normalization Layer

- The system sits on a **structured ontology** for industries, professions, education, skills, locations, and career levels (NAICS, NACE, ISCO, ISCED-based)
- User terms like "fintech" normalize to canonical "Financial Technology" plus synonyms, with **dual-term logic** preserving both raw and canonical forms for different search stages
- Ontology-driven mappings power **career intelligence features**: industry fit, career paths, and skill-gap assessments without extra LLM calls

This gives **explainable, repeatable behavior** rather than opaque prompt hacks.

### 4. Preference and Profile-Aware Architecture

Preferences (visa sponsorship, minimum salary, working language, remote, etc.) are applied via a **three-tier pipeline:**

| Tier | Method | Description |
|------|--------|-------------|
| 1 | Database filters | Supabase with robust JSONB and NULL handling |
| 2 | Grounded LLM search | Explicit MUST constraints in prompts |
| 3 | Job verification | External job data with targeted keywords (visa, language, salary bands) |

**Profile-fallback logic** merges query preferences with stored user profile, so the system can personalize even short queries.

### 5. Memory and Analytics for Real Productization

The system has **short-term and long-term memory** plus observability:

| Memory Type | Storage | Purpose |
|-------------|---------|---------|
| Short-term | SQLite checkpoint | Current turns, search context, companies shown |
| Long-term | Postgres-backed | Semantic, episodic, and procedural memory (skills, preferences, past searches, learned behaviors) |

**Telemetry** across turn classification, LLM fallback, concept accuracy, and search behavior; **70+ tests** and end-to-end flows.

This is designed to be **debuggable, measurable, and iteratable** as a product, not just a demo.

---

## Key Design Decisions

| Decision | Rationale | Trade-off |
|----------|-----------|-----------|
| LangGraph over simple chains | Complex routing logic, need for checkpointing, multiple execution paths | Higher complexity, steeper learning curve |
| Ontology cache over pure LLM | Deterministic normalization, O(1) lookups, explainable mappings | Requires maintenance as domains evolve |
| Multi-strategy search | No single strategy covers all query types; cascade improves recall | Longer response times, more compute |
| Supabase over custom DB | Managed Postgres, built-in auth, real-time subscriptions | Vendor lock-in, less control |
| Gemini 2.5 Flash | Grounded search capability, cost-effective, fast | Less capable than GPT-4 for complex reasoning |

---

## Hexagonal Architecture (v3.1)

The backend follows a **Hexagonal Architecture** (Ports & Adapters) pattern, separating concerns into five distinct layers.

### High-Level: What Each Layer Does

```
┌──────────────────────────────────────────────────────────────┐
│                                                              │
│   CORE says:         "Here's WHAT things are"               │
│                      (data structures, config, tools)        │
│                                                              │
│   DOMAINS say:       "Here's HOW to do things"              │
│                      (business logic, rules, algorithms)     │
│                                                              │
│   ORCHESTRATION:     "Here's WHEN to do things"             │
│                      (sequence, coordination, state mgmt)    │
│                                                              │
│   WORKFLOW:          "Here's WHICH steps and their ORDER"   │
│                      (graph definition, node connections)    │
│                                                              │
│   FRAMEWORK:         "Here's WHERE requests come from"      │
│                      (HTTP, authentication, responses)       │
│                                                              │
└──────────────────────────────────────────────────────────────┘
```

**Simple rule:**
- **Core** = WHAT (nouns: data structures, configuration)
- **Domains** = HOW (verbs: extract, normalize, search)
- **Orchestration** = WHEN (sequence: first this, then that)
- **Workflow** = WHICH (map: these nodes, connected this way)
- **Framework** = WHERE (entry/exit: HTTP in, response out)

### Why core/ and domains/ Are Separate

**Core contains things multiple domains need:**

```python
# core/search_context.py - DATA STRUCTURE (a noun)
@dataclass
class SearchContext:
    industry: str = ""
    location: str = ""

# core/routing_config.py - CONFIGURATION (a setting)
CLARIFICATION_THRESHOLD = 0.7
```

**Domains contain what to DO with those things:**

```python
# domains/conversation/context_memory.py - BUSINESS LOGIC (a verb)
from core.search_context import SearchContext

def merge_search_context(existing: SearchContext, new_data: dict) -> SearchContext:
    """Business rule: How to merge constraints across turns"""
    return SearchContext(
        industry=new_data.get("industry") or existing.industry,
        location=new_data.get("location") or existing.location,
    )

# domains/conversation/routing.py - BUSINESS LOGIC (a verb)
from core.routing_config import CLARIFICATION_THRESHOLD

def should_clarify(confidence: float) -> bool:
    """Business rule: When to ask for clarification"""
    return confidence < CLARIFICATION_THRESHOLD
```

**The configuration** (threshold = 0.7) is in `core/`.
**The business logic** (the decision rule) is in `domains/`.

**Why not put SearchContext in domains/search/?**

It would create circular dependencies:

```
# BAD: Circular dependency
domains/conversation/  →  imports SearchContext from domains/search/
domains/search/        →  imports turn_utils from domains/conversation/
```

By putting shared structures in `core/`, all domains can import without cycles:

```
# GOOD: No circular dependency
           core/search_context.py
                 ↑           ↑
                 │           │
domains/conversation/   domains/search/
     (no dependency between them)
```

### Detailed: How a Query Flows Through the Layers

When a user types "Show me fintech companies in Amsterdam", here's exactly what happens:

```
USER: "Show me fintech companies in Amsterdam"
                    │
                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│  LAYER 1: FRAMEWORK (FastAPI)                                               │
│  ────────────────────────────                                               │
│                                                                             │
│  main.py receives HTTP POST /chat                                           │
│  "I got a request. Let me pass it to the workflow."                         │
│                                                                             │
│  Job: Handle HTTP, authentication, return response                          │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
                    │
                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│  LAYER 2: WORKFLOW (graph/workflow_v3.py)                                   │
│  ────────────────────────────────────────                                   │
│                                                                             │
│  LangGraph StateGraph definition:                                           │
│                                                                             │
│    "Start at ingest_and_prepare"                                            │
│    "Then go to extract_and_normalize"                                       │
│    "Then go to decide_route"                                                │
│    "If search needed → execute_search → generate_response"                  │
│    "If clarify needed → clarify_user → generate_response"                   │
│    "End"                                                                    │
│                                                                             │
│  Job: Define the GRAPH - which nodes exist and how they connect             │
│       (like a flowchart or map)                                             │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
                    │
                    │ calls nodes defined in ↓
                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│  LAYER 3: ORCHESTRATION (graph/nodes_v3/)                                   │
│  ────────────────────────────────────────                                   │
│                                                                             │
│  extract_and_normalize.py:                                                  │
│    1. Read state (get user message)                                         │
│    2. Call extract_with_gemini() from domains/nlu                           │
│    3. Call normalize_fields() from domains/nlu                              │
│    4. Write results back to state                                           │
│    5. Log telemetry                                                         │
│                                                                             │
│  Job: Coordinate each node - read state, call domain, write state           │
│       (like a manager delegating tasks)                                     │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
                    │
                    │ calls functions in ↓
                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│  LAYER 4: DOMAINS (domains/)                                                │
│  ───────────────────────────                                                │
│                                                                             │
│  domains/nlu/extraction.py:                                                 │
│    "fintech → industry, Amsterdam → location"                               │
│                                                                             │
│  domains/nlu/normalization.py:                                              │
│    "fintech → Financial Technology"                                         │
│                                                                             │
│  domains/search/companies.py:                                               │
│    "Query Supabase for Financial Technology in Amsterdam"                   │
│                                                                             │
│  Job: Do the actual work (the HOW)                                          │
│       (like specialists doing their job)                                    │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
                    │
                    │ uses data/config from ↓
                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│  LAYER 5: CORE (core/)                                                      │
│  ─────────────────────                                                      │
│                                                                             │
│  search_context.py → SearchContext dataclass (data container)               │
│  ontology_cache.py → "fintech" = "Financial Technology" (lookup table)      │
│  routing_config.py → THRESHOLD = 0.7 (settings)                             │
│  llm.py → Gemini client (infrastructure)                                    │
│                                                                             │
│  Job: Provide shared tools, data structures, and config                     │
│       (like a toolbox everyone uses)                                        │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

### Restaurant Analogy

| Layer | Restaurant Role | What They Do |
|-------|-----------------|--------------|
| **FastAPI** | Front door | Receives customers, returns food |
| **workflow_v3.py** | Floor plan / Process chart | "Orders go: Door → Kitchen → Table" |
| **nodes_v3/** | Manager | "Chef, cook this. Waiter, serve it." |
| **domains/** | Chef, Waiter | Actually cook, actually serve |
| **core/** | Kitchen equipment, recipes | Tools everyone uses |

### Quick Reference

| Layer | File(s) | Question It Answers |
|-------|---------|---------------------|
| **Framework** | `main.py` | WHERE do requests come from? |
| **Workflow** | `workflow_v3.py` | WHICH nodes exist and HOW do they connect? |
| **Orchestration** | `nodes_v3/*.py` | WHEN does each step happen within a node? |
| **Domains** | `domains/**/*.py` | HOW do we actually do the work? |
| **Core** | `core/*.py` | WHAT data/tools do we use? |

### Why This Architecture?

| Problem (Before v3.1) | Solution (After v3.1) |
|----------------------|----------------------|
| Business logic mixed with LangGraph orchestration | Clean separation: orchestration in `nodes_v3/`, logic in `domains/` |
| Hard to test business logic without mocking LangGraph | Domain functions are pure, framework-agnostic, easily testable |
| Tight coupling to LangGraph framework | Business logic can work with any workflow engine |
| 16 node files with mixed responsibilities | 7 thin orchestration wrappers + focused domain modules |

### Import Rules (Enforced by Tests)

| Layer | Can Import From | Cannot Import From |
|-------|-----------------|-------------------|
| `workflow_v3.py` | `nodes_v3/`, `core/`, `graph/state.py` | `domains/` directly |
| `nodes_v3/` | `domains/`, `core/`, `services/` | `graph/nodes/` (old) |
| `domains/` | `core/`, `services/`, `utils/` | `graph/` anything |

**Tests:** `backend/tests/invariants/test_import_boundaries.py` enforces these boundaries.

### Benefits

1. **Testability**: Unit test domain logic without LangGraph mocks
2. **Reusability**: Business logic could work with Temporal, Prefect, or other engines
3. **Maintainability**: Clear separation makes code easier to understand
4. **Team Scalability**: Teams can work on domains without LangGraph expertise
5. **Framework Independence**: LangGraph changes only affect `nodes_v3/`

### Enterprise Pattern Alignment

| Pattern | How We Apply It |
|---------|-----------------|
| **Hexagonal Architecture** | Orchestration adapters around domain core |
| **Clean Architecture** | Dependencies point inward (workflow → orchestration → domain) |
| **Domain-Driven Design** | Code organized by business domain |
| **Service Layer** | `nodes_v3/` acts as thin service layer |

---

## Current Limitations (Honest Assessment)

| Limitation | Impact | Mitigation Path |
|------------|--------|-----------------|
| Hardcoded display values | New work_env_type values won't render | Move to dynamic rendering from data sources |
| No real-time job data | Job postings may be stale | Integrate live job API (LinkedIn, Indeed) |
| Single-region deployment | Latency for non-EU users | Multi-region Supabase, edge functions |
| LLM fallback latency | 3-5s when grounded search triggers | Caching, background pre-computation |
| Limited to Netherlands focus | Not globally applicable yet | Expand ontology and data sources |

---

## Metrics That Matter

| Metric | Target | Why |
|--------|--------|-----|
| Search relevance (precision@5) | >80% | Users see useful companies in top results |
| Turn classification accuracy | >90% | Correct routing prevents broken flows |
| Response latency (p95) | <3s | User experience threshold |
| Context retention across turns | 100% | No lost constraints = trust |
| LLM fallback rate | <20% | Lower = better ontology coverage |

---

## Repository Structure

```
career-advisor-bot/
├── backend/
│   ├── main.py                 # FastAPI entry point
│   ├── graph/
│   │   ├── workflow_v3.py      # WORKFLOW LAYER: LangGraph StateGraph (7 composite nodes)
│   │   ├── state.py            # Conversation state schema
│   │   ├── nodes_v3/           # ✨ ORCHESTRATION LAYER (v3.1)
│   │   │   ├── ingest_and_prepare.py
│   │   │   ├── extract_and_normalize.py
│   │   │   ├── decide_route.py
│   │   │   ├── execute_search.py
│   │   │   ├── filter_context.py
│   │   │   ├── clarify_user.py
│   │   │   └── generate_response.py
│   │   └── nodes/              # Legacy shims (re-export from domains/)
│   ├── domains/                # ✨ DOMAIN LAYER (v3.1)
│   │   ├── conversation/       # Context, turn classification, user check
│   │   ├── response/           # Generation, enrichment, feedback
│   │   ├── nlu/                # Extraction, normalization (facade)
│   │   └── search/             # Search strategies (facade)
│   ├── core/
│   │   ├── llm.py              # Gemini configuration
│   │   ├── routing_config.py   # Centralized routing thresholds
│   │   └── ontology_cache.py   # Domain ontology
│   ├── services/               # Business logic services
│   └── tests/
│       ├── invariants/         # Must-pass boundary tests (imports, routing, state)
│       └── unit/               # Unit tests for services and utilities
├── frontend/
│   ├── app/                    # Next.js pages
│   ├── components/
│   │   ├── chat/               # Chat interface components
│   │   ├── dashboard/          # Kanban components (decomposed)
│   │   │   ├── SavedCompaniesKanban.tsx    # Orchestration layer (~855 lines)
│   │   │   ├── KanbanCompanyList.tsx       # Interested column
│   │   │   ├── KanbanJobsPanel.tsx         # Jobs panel
│   │   │   ├── KanbanShortlistPanel.tsx    # Shortlist column
│   │   │   └── KanbanNetworkingPanel.tsx   # Connect & Engage column
│   │   └── ...
│   ├── types/
│   │   └── index.ts            # Centralized shared types (Company, Message, PanelData, ProfileData)
│   └── hooks/                  # Custom hooks (useChat, useAuth)
├── docs/
│   ├── architecture-and-integrity/  # Test strategy, code integrity rules
│   └── ...
└── ontologies/                 # JSON ontology files
```

---

## Test Strategy

| Category | Location | Purpose |
|----------|----------|---------|
| **Invariant Tests** | `backend/tests/invariants/` | Must-pass boundary tests for routing, clarification, state safety |
| **Unit Tests** | `backend/tests/unit/` | Service and utility function coverage |
| **Manual Smoke Flows** | 3 canonical flows | Multi-turn search, topic switch, Kanban dashboard |

**Invariant tests guard:** Turn classification, clarification thresholds, routing decisions, state JSON safety.

**Manual flows validate:** End-to-end UX for search refinement, context retention, and dashboard functionality.

See `docs/architecture-and-integrity/CODE_INTEGRITY_CHECKLIST.md` for the full runnable checklist.

---

*Last updated: December 15, 2024 (v3.2 - Hexagonal Architecture + Domain Separation)*
