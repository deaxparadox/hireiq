# System Overview

**Version:** 3.1 (Frontend Consolidation + Test Strategy)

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
│  │                 LangGraph Workflow Engine (v3.0)                     │   │
│  │                        7 Composite Nodes                             │   │
│  │                                                                      │   │
│  │   ┌───────────────────┐     ┌───────────────────────────┐           │   │
│  │   │ ingest_and_prepare│ ──▶ │ extract_and_normalize     │           │   │
│  │   │ (user + state)    │     │ (extraction + norm + ctx) │           │   │
│  │   └───────────────────┘     └─────────────┬─────────────┘           │   │
│  │                                           ▼                          │   │
│  │                             ┌───────────────────────────┐           │   │
│  │                             │      decide_route         │           │   │
│  │                             │ (semantic + inference +   │           │   │
│  │                             │  resolver + routing)      │           │   │
│  │                             └───────────┬───────────────┘           │   │
│  │                    ┌────────┬───────────┼───────────┬────────┐      │   │
│  │                    ▼        ▼           ▼           ▼        ▼      │   │
│  │              execute_  filter_    clarify_    direct   generate_    │   │
│  │               search   context     user      response   response    │   │
│  │                    └────────┴───────────┴───────────┴────────┘      │   │
│  │                                         │                            │   │
│  │                                         ▼                            │   │
│  │                                        END                           │   │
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
| Workflow | LangGraph StateGraph | 7-node composite workflow orchestration (v3.0) |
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
│   │   ├── workflow_v3.py      # LangGraph workflow (7 composite nodes)
│   │   ├── state.py            # Conversation state schema
│   │   └── nodes/              # Node implementations (wrapped by v3 composites)
│   ├── core/
│   │   ├── llm.py              # Gemini configuration
│   │   ├── routing_config.py   # Centralized routing thresholds
│   │   └── ontology_cache.py   # Domain ontology
│   ├── services/               # Business logic
│   └── tests/
│       ├── invariants/         # Must-pass boundary tests (clarification, routing, state)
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

*Last updated: December 15, 2024 (v3.1 - Frontend Consolidation + Test Strategy)*
