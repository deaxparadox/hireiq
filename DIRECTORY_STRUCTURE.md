# Career Advisor Bot - Directory Structure

> **Version:** 6.2 | **Updated:** January 7, 2025
> **Purpose:** Scannable 2-level project overview for developers

---

## Quick Overview

```
career-advisor-bot/
├── backend/                    # Python FastAPI backend (~15K LOC)
├── frontend/                   # Next.js 15 React frontend (~8K LOC)
├── database/                   # SQL migrations (25 files)
├── docs/                       # Project documentation (11 files)
├── scripts/                    # Deployment scripts (4 files)
└── [Config Files]              # CLAUDE.md, ARCHITECTURE.md, etc.
```

---

## Backend (`backend/`)

```
backend/
├── main.py                     # FastAPI entry point (50+ endpoints)
│
├── core/                       # Infrastructure (9 modules)
│   ├── llm.py                  #   Gemini LLM config (NEVER duplicate!)
│   ├── ontology_cache.py       #   9,200+ synonym lookups
│   ├── embeddings.py           #   Sentence-transformers
│   └── [6 more]                #   metrics, routing_config, search_context, etc.
│
├── graph/                      # LangGraph workflow engine
│   ├── workflow_v3.py          #   7-node StateGraph definition
│   ├── state.py                #   ConversationState TypedDict
│   ├── nodes_v3/               #   Orchestration layer (7 thin wrappers)
│   └── nodes/                  #   Legacy wrappers → call services
│
├── services/                   # Business logic (24 modules, ~15K LOC)
│   ├── core_search_service.py      # ★ Unified /chat + /browse pipeline
│   ├── job_matching_service.py     # Job-to-profile matching + tier A
│   ├── company_tiering_service.py  # A/B/C tier classification
│   ├── extraction_service.py       # Entity extraction (Gemini)
│   ├── normalization_service.py    # Field normalization (ontology)
│   ├── turn_classification_service.py  # Turn type detection
│   ├── routing_service.py          # Hybrid routing decisions
│   ├── response_service.py         # Response orchestration
│   └── [16 more]                   # See ARCHITECTURE.md §10.1
│
├── models/                     # Pydantic schemas (4 files)
├── routes/                     # API routes (6 files)
├── middleware/                 # Auth + error handling (2 files)
├── config/                     # Settings (1 file)
│
├── utils/                      # Utilities (10 modules, ~3K LOC)
│   ├── db_auth.py              #   Supabase operations (914 LOC)
│   └── [9 more]                #   cache, monitoring, validation
│
├── ontologies/                 # Domain ontologies (18 JSON files)
│   ├── industries.json         #   847 industries (NAICS, NACE)
│   ├── professions.json        #   550 roles (ISCO, O*NET)
│   └── [16 more]               #   skills, mappings, locations
│
├── tests/                      # Test suite (60+ files)
│   ├── invariants/             #   Contract tests (19 files)
│   ├── unit/                   #   Unit tests
│   ├── integration/            #   Integration tests
│   └── e2e/                    #   End-to-end tests
│
└── _deprecated/                # Legacy code (preserved)
```

---

## Frontend (`frontend/`)

```
frontend/
├── app/                        # Next.js 15 App Router
│   ├── page.tsx                #   Home → MainLayout
│   ├── layout.tsx              #   Root layout + providers
│   ├── auth/                   #   Login/signup pages
│   ├── admin/                  #   Admin dashboard
│   └── landing/                #   Marketing page
│
├── components/                 # React components (49 files, 10 subdirs)
│   ├── chat/                   #   ChatInterface, MessageBubble, etc.
│   ├── opportunities/          #   OpportunityCard, TierBadge
│   ├── dashboard/              #   SavedCompaniesKanban
│   ├── profile/                #   ProfileModal, ResumeTab
│   ├── portfolio/              #   PortfolioRenderer + templates
│   └── [5 more]                #   settings, landing, ui, layout, sidebar
│
├── hooks/                      # useChat, useAuth
├── contexts/                   # SettingsContext
├── lib/                        # supabase, userInteractionsApi
├── styles/                     # CSS (7 files)
└── e2e/                        # Playwright tests
```

---

## Other Directories

| Directory | Files | Purpose |
|-----------|-------|---------|
| `database/` | 25 | SQL migrations and schema definitions |
| `docs/` | 11 | Architecture docs, proposals, integrity rules |
| `scripts/` | 4 | deploy.sh, backup.sh, health-check.sh |

---

## Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────┐
│                     v6.1 ARCHITECTURE                           │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  workflow_v3.py (StateGraph - 7 nodes)                          │
│         │                                                       │
│         ▼                                                       │
│  nodes_v3/ (thin wrappers - state mutation only)                │
│         │                                                       │
│         ▼                                                       │
│  services/ (24 modules, ~15K LOC)                               │
│  └── SINGLE SOURCE OF TRUTH for business logic                  │
│      ├── core_search_service.py   ← unified /chat + /browse     │
│      ├── job_matching_service.py  ← tier A/B/C + job matching   │
│      └── [22 more services]                                     │
│         │                                                       │
│         ▼                                                       │
│  core/ (9 files) + ontologies/ (18 files)                       │
│  └── ontology_cache (9,200+ synonym lookups)                    │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

---

## Unified Search Pipeline (v6.2)

```
/chat endpoint ──┐
                 │
                 ├──► core_search_service.execute_core_search()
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
                    │ Filter Strategy  │
                    │ EXPLICIT → HARD  │
                    │ PROFILE  → SOFT  │
                    │ (scoring only)   │
                    └────────┬─────────┘
                             │
                             ▼
                    ┌──────────────────┐
                    │ Tier Classif.    │
                    │ ┌──────────────┐ │
                    │ │ A: Role+Jobs │ │
                    │ │ B: Jobs only │ │
                    │ │ C: No jobs   │ │
                    │ └──────────────┘ │
                    └──────────────────┘
```

---

## File Counts

| Directory | Files | LOC | Purpose |
|-----------|-------|-----|---------|
| `backend/core/` | 9 | ~1,200 | LLM, ontology, embeddings |
| `backend/services/` | 24 | ~15,000 | Business logic (7 domains) |
| `backend/routes/` | 6 | ~3,500 | API route handlers |
| `backend/graph/workflow/nodes/` | 7 | ~500 | Workflow orchestration |
| `backend/utils/` | 10 | ~3,000 | Utilities and helpers |
| `backend/ontologies/` | 20 | - | JSON + schema + docs |
| `backend/tests/` | 60+ | - | Unit, integration, e2e, invariants |
| `frontend/components/` | 49 | ~8,000 | React components (10 subdirs) |

---

## Key Principles

1. **services/** contains ALL business logic (stateless, typed results)
2. **workflow/nodes/** orchestrates workflow, calls services directly
3. **routes/** handles HTTP concerns, delegates to services
4. **core_search_service.py** unifies /chat and /browse search
5. **Explicit vs Profile**: Query fields → hard filters, profile fields → soft (scoring)
6. Three-tier classification (A/B/C) with job-level matching

---

*Last updated: January 7, 2025 (v6.2)*
