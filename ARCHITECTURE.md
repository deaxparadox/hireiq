# Career Advisor Bot - System Architecture

**Version:** 6.7 | **Last Updated:** 2026-01-24 | **Status:** Production-Ready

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
5. [LangGraph Workflow](#5-langgraph-workflow)
6. [Memory Architecture](#6-memory-architecture)
7. [Ontology System](#7-ontology-system)
8. [Data Flow Example](#8-data-flow-example)
9. [User Profile & GTM Workflow](#9-user-profile--gtm-workflow)
10. [Services Architecture](#10-services-architecture)
11. [Frontend Architecture](#11-frontend-architecture)
12. [Data Pipeline](#12-data-pipeline)
13. [Directory Structure](#13-directory-structure)
14. [Hard Constraints & Invariants](#14-hard-constraints--invariants)
15. [Architecture Evolution](#15-architecture-evolution)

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
- Career Intelligence (skill gap analysis, career path projection, industry fit scoring)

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

### 3.1 The Three-Layer Architecture

| Layer | Technology | Purpose |
|-------|------------|---------|
| **Presentation** | Next.js 15, React 19, TypeScript, Tailwind CSS | Chat UI, Results Panel, Profile Modal |
| **Business Logic** | Python, FastAPI, LangGraph, Google Gemini | 7 composite workflow nodes |
| **Data** | Supabase (PostgreSQL), SQLite (checkpoints), JSON ontologies | Companies, profiles, jobs, conversation state |

### 3.2 Companies Database Schema (29 columns)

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

### 4.1 Tiered Company Classification

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                      TIER A / B / C CLASSIFICATION                           │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  TIER A  │  DB company + ROLE-MATCHING jobs                                 │
│  ────────│───────────────────────────────────────────────────────────────── │
│          │  • Role/title matches user's target_role (ontology synonym)      │
│          │  • "QA Engineer" matches "Test Engineer", "SDET", etc.           │
│          │  Badge: "3 jobs for QA Engineers" (green, pulse)                 │
│          │  Action: Apply Now                                               │
│                                                                              │
│  TIER B  │  DB company + SKILLS-MATCHING jobs (different role)              │
│  ────────│───────────────────────────────────────────────────────────────── │
│          │  • Jobs use user's skills but role doesn't match                 │
│          │  • e.g., Python Developer job when targeting QA Engineer         │
│          │  • Requires 2+ user skills in job's requirements                 │
│          │  Badge: "5 jobs using Python, React" (amber)                     │
│          │  Action: Consider pivoting OR Connect First                      │
│                                                                              │
│  TIER C  │  NO matching jobs OR unverified (LLM-generated)                  │
│  ────────│───────────────────────────────────────────────────────────────── │
│          │  • DB company with jobs but NONE match role OR skills            │
│          │  • DB company with 0 active jobs                                 │
│          │  • LLM-generated company (no company_id)                         │
│          │  Badge: "20 jobs (none match)" or "Unverified" (gray/blue)       │
│          │  Action: Connect Anyway (speculative networking)                 │
│                                                                              │
│  DISPLAY ORDER:  Tier A → Tier B → Tier C                                   │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

**View Jobs Button**: Enabled for Tier A and B (shows matching jobs). Disabled for Tier C (no matching jobs).

### 4.2 Company Identity Contract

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

**Source Normalization:**

| Input Source | Normalized To |
|--------------|---------------|
| `"db"`, `"database"`, `"supabase"` | `"db"` |
| `"llm"`, `"llm_generated"` | `"llm"` |
| `None` + `company_id` present | `"db"` |
| `None` + no ID | `"llm"` |

**Enrichment Merge Rules:**

| Rule | Description |
|------|-------------|
| **Join Key** | Primary: `company_id`. Fallback: normalized name |
| **Direction** | DB dict → overlay enrichment. Never replace DB dict |
| **Identity (never overwrite)** | id, company_id, source, name, website, location, industries |
| **Enrichment (can overlay)** | match_reasons, positioning_advice, career_intelligence |

### 4.3 Search & Tiering Policy

| Aspect | Matches (`/api/companies/matches`) | Chat (`/chat`) |
|--------|-----------------------------------|----------------|
| **Trigger** | Profile-driven | Query-driven |
| **Authentication** | Required (401) | Optional |
| **Industry Mode** | `strict_industry=True` | Standard expansion |
| **DB-First** | Tier A/B only; Tier C only if DB empty | Tier A/B first; Tier C supplements if <10 |
| **Enrichment** | Always applied | Always applied |
| **Save/Heart** | Enabled (all have `company_id`) | Enabled only if `company_id` exists |

**Invariants:**
- Tier A/B always appear before Tier C in results
- DB companies never have `tier="C"` or `source="llm"`
- Tier C companies never have `company_id`

### 4.4 Explicit vs Profile Filter Contract

```
┌─────────────────────────────────────────────────────────────────┐
│              FILTER STRATEGY (v6.3)                              │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  SOURCE          FILTER TYPE      BEHAVIOR                       │
│  ──────          ───────────      ────────                       │
│  Query/UI        HARD             Exclude non-matches            │
│  Profile         SOFT             Boost score, never exclude     │
│                                                                  │
├─────────────────────────────────────────────────────────────────┤
│  /chat:   hard_filter_fields = [explicit query fields only]      │
│  /browse: hard_filter_fields = [industry, location]              │
│           soft_preferences   = [company_type, visa, etc.]        │
└─────────────────────────────────────────────────────────────────┘
```

**Invariants:**
- Profile preference fields never appear in `hard_filter_fields`
- `retrieval_metadata.hard_filter_fields` exposed for debugging
- `retrieval_metadata.soft_preferences` contains profile-derived fields

---

## 5. LangGraph Workflow

### 5.1 The Node Pipeline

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

| # | Composite Node | What It Does | LLM Usage |
|---|----------------|--------------|-----------|
| 1 | `ingest_and_prepare` | Entry point, user ID, state init | None |
| 2 | `extract_and_normalize` | Extract raw → canonicalize → update context | Gemini Flash |
| 3 | `decide_route` | Determine next action | None (95%), Gemini (5%) |
| 4 | `execute_search` | Multi-strategy search cascade | Gemini (grounded) |
| 5 | `filter_context` | Filter shown companies | None |
| 6 | `clarify_user` | Generate clarification questions | Gemini Flash |
| 7 | `generate_response` | Enrich, respond, log telemetry | Gemini Flash |

### 5.3 State Contract (ConversationState)

**Key Fields by Category:**
- **Extraction**: `raw_extractions`, `extraction_metadata` (intent, confidence)
- **Normalization**: `normalized_fields` (canonical names), `normalized_keys` (ontology keys)
- **Search**: `query_results`, `enriched_results`, `shown_companies`
- **Response**: `response`, `panel_data`, `response_metadata`
- **Cross-Node**: `conversation_context`, `active_context`, `profile`

**Key Invariant:** `normalized_keys` contains ontology dictionary keys, never computed from canonical names.

### 5.4 Services-First Architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         WORKFLOW LAYER                                       │
│         (LangGraph StateGraph definition, routing, edges)                    │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                      ORCHESTRATION LAYER (7 nodes)                           │
│   Thin wrappers: read state → call service → write state → log telemetry   │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                     SERVICES LAYER (~15,000 LOC)                             │
│                    SINGLE SOURCE OF TRUTH                                    │
│                                                                              │
│   services/conversation/  - Routing, response, context, turn classification │
│   services/search/        - Core search, job matching, filtering            │
│   services/tiering/       - A/B/C tier classification                       │
│   services/intelligence/  - Career paths, skill gaps, graph walks           │
│   services/enrichment/    - Company display, LLM enrichment                 │
│   services/extraction/    - Entity extraction, normalization, query rewrite │
│   services/user/          - User management, browse, portfolio              │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                         CORE + UTILS                                         │
│   core/llm, core/ontology_cache, utils/db_auth, utils/enrichment_cache      │
└─────────────────────────────────────────────────────────────────────────────┘
```

**Key Principles:**
- Services are **stateless** - no `ConversationState` coupling
- Services take **explicit inputs** - easy to test
- Services return **typed dataclasses** - predictable output
- State mutation happens in **nodes/wrappers only**

### 5.5 Turn Classification System

**Hybrid Architecture (95% deterministic, 5% LLM fallback):**

```
Coverage Breakdown:
  70% → State Diff (PRIMARY, deterministic)
  10% → Positional Resolver ("the second one" → index)
  15% → Pattern Matching ("which ones", "those in")
   5% → LLM Fallback (only for truly ambiguous cases)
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

### 5.6 Unified Search Pipeline

```
UNIFIED SEARCH PIPELINE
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
                    │ Filter Strategy  │
                    │ EXPLICIT → HARD  │
                    │ PROFILE  → SOFT  │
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
                    └────────┬─────────┘
                             │
                             ▼
                      Tiered Results
```

**Three-Tier Classification:**
- **Tier A**: Role-matching jobs (job title matches user's target_role)
- **Tier B**: Skills-matching jobs (jobs use user's skills, different role)
- **Tier C**: No matching jobs (neither role nor skills match) OR unverified

### 5.7 Company Search Cascade

When a user searches (e.g., "show me AI companies in London"), the system uses a **sequential cascade with parallel fallbacks**:

```
┌─────────────────────────────────────────────────────────────────────────┐
│                    COMPANY SEARCH CASCADE                                │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│  PHASE 1: industry_key Exact Match                                       │
│  ────────────────────────────────                                        │
│  Query: companies WHERE industry_key = 'artificial_intelligence'         │
│                                                                          │
│         ↓ (if 0 results)                                                 │
│                                                                          │
│  PHASE 1.5: Ontology Synonym Expansion                                   │
│  ─────────────────────────────────────                                   │
│  Gets synonyms from ontology for the industry key:                       │
│    'artificial_intelligence' → ['AI', 'machine learning',                │
│                                 'deep learning', 'neural networks']      │
│                                                                          │
│  Query: companies WHERE                                                  │
│           industries CONTAINS 'AI' OR description ILIKE '%AI%' OR        │
│           industries CONTAINS 'machine learning' OR ...                  │
│                                                                          │
│         ↓ (if still 0 results)                                           │
│                                                                          │
│  PHASE 2: Label-Based Fuzzy Search (Parallel)                            │
│  ────────────────────────────────────────────                            │
│  Gets industry variations via LLM, then:                                 │
│                                                                          │
│  Query: companies WHERE                                                  │
│           industries CONTAINS {variation} OR                             │
│           description ILIKE %{variation}%                                │
│           ─────────────────────────────────                              │
│                  (these run in PARALLEL)                                 │
│                                                                          │
│         ↓ (if still < minimum threshold)                                 │
│                                                                          │
│  PHASE 3: LLM Grounded Search (Fallback)                                 │
│  ───────────────────────────────────────                                 │
│  Uses Gemini with Google Search grounding to find companies              │
│  Only triggered when database results are insufficient                   │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

**Note:** Companies can be found via `description` even if `industries` is miscategorized.

### 5.8 Intent Precedence Layer

**Core Invariant:** Industry changes require explicit user intent.

```
No previous anchor     → new_search (anchor_locked = False)
Explicit switch signal → switch_industry (anchor_locked = False)
Otherwise              → refine_search (anchor_locked = True) ← BLOCKS industry change
```

**Switch Detection Patterns:** `switch to`, `change to`, `change industry to`, `instead`, `different industry`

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

---

## 7. Ontology System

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
| **profession_to_industries.json** | P→I graph edges |
| **industry_to_professions.json** | I→P graph edges |
| **education_to_professions.json** | E→P edges |
| **education_to_industries.json** | E→I edges |
| **skill_profession_mappings.json** | S→P edges |

### 7.2 Ontology Structure

**Entry Format:** Each ontology entry contains:
- `key` (stable join key, e.g., `"software_developers"`)
- `canonical_name` (display name, e.g., `"Software Developers"`)
- `synonyms` (alternative terms for lookup)
- `external_ids` (NAICS, NACE, ISCO codes)
- `subcategories` (nested specializations)

### 7.3 Ontology Cache

**Startup Process:**
1. JSON Files Loading
2. Hierarchical Flattening (O(1) lookups)
3. Synonym Indexing (9,204 synonym entries)

**Match Methods (in priority order):**
1. Direct ontology key match (confidence: 0.98)
2. Canonical name exact match (confidence: 0.95)
3. Synonym match (confidence: 0.90)
4. No match fallback

### 7.4 Extraction → Normalization Contract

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
│  │  raw_extractions: {"target_industry": "fintech"}                │   │
│  └─────────────────────────────────────────────────────────────────┘   │
│       │                                                                 │
│       ▼                                                                 │
│  ┌─────────────────────────────────────────────────────────────────┐   │
│  │  NORMALIZATION (canonicalizes with preprocessing)               │   │
│  │  normalized_fields: {"target_industry": "Finance & Insurance"}  │   │
│  │  normalized_keys: {"target_industry": "finance_insurance"}      │   │
│  └─────────────────────────────────────────────────────────────────┘   │
│       │                                                                 │
│       ▼                                                                 │
│  Graph Service uses normalized_keys for joins (not string matching)    │
│                                                                         │
└────────────────────────────────────────────────────────────────────────┘
```

### 7.5 Multi-Hop Graph Walks

| Walk | Path | Use Case |
|------|------|----------|
| **P→I** | Profession → Industries | "Which industries hire this role?" |
| **I→P** | Industry → Professions | "What roles exist in this industry?" |
| **P→I→P** | Profession → Industry → Profession | "What other roles work alongside mine?" |
| **P→I→Company** | Profession → Industry → Company | "Rank companies by industry fit" |

**Total Coverage:** 377 industries, 177 professions, 1,015 skills, 74 locations, 12 career levels, 69 languages, 9,204 synonyms

---

## 8. Data Flow Example

```
┌─────────────────────────────────────────────────────────────────────────────┐
│              USER: "Show me fintech companies in Amsterdam"                  │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│  STEP 1: Frontend sends HTTP request                                         │
│  POST /chat { session_id, content: "Show me fintech companies..." }         │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│  STEP 2: Extraction Node (Gemini AI)                                         │
│  raw_extractions = { target_industry: "fintech", location: "Amsterdam" }    │
│  extraction_metadata = { intent: "search_companies", confidence: 0.92 }     │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│  STEP 3: Normalization Node (Ontology)                                       │
│  "fintech" → "Finance & Insurance" (canonical)                              │
│  normalized_keys = { target_industry: "finance_insurance" }                 │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│  STEP 4: Search Node (Supabase)                                              │
│  Query DB with normalized criteria → 5 companies found with enrichment      │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│  STEP 5: Response Node (Gemini AI)                                           │
│  Generates natural language response with company cards                      │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│  STEP 6: Response to Frontend                                                │
│  { message: "I found 5 fintech companies...", panel_data: { companies } }  │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 9. User Profile & GTM Workflow

### 9.1 User Profile Structure (27 fields)

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           USER PROFILE STRUCTURE                             │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  ESSENTIAL INFO (10 fields)                                                  │
│  target_role, target_industry, target_company_type, target_location         │
│  min_salary_fulltime, availability_to_start, visa_sponsorship_required      │
│                                                                              │
│  CAREER PRIORITIES (6 fields, 1-5 scale)                                     │
│  purpose_culture_priority, diversity_inclusion_priority                      │
│  career_growth_priority, work_life_balance_priority                          │
│                                                                              │
│  SOFT SKILLS (4 fields)                                                      │
│  communication_style, teamwork_leadership, adaptability_creativity           │
│                                                                              │
│  RESUME DATA (7 fields, JSONB)                                               │
│  current_role, resume_education[], resume_work_experience[], resume_skills[] │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 9.2 GTM Kanban Workflow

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
│        │ "View Jobs"         │ "Add to              │ • People at company    │
│        ▼                     │  Shortlist"          │ • External recruiters  │
│  Jobs panel expands    ─────▶ Shortlisted     ────▶ │ • Industry events      │
│  with real listings           jobs appear            │ • Connection tips      │
│                               here                   └───────────────────────┘│
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 9.3 Complete User Journey

1. **DISCOVER** - User searches, system returns companies with match scores
2. **SAVE** - User clicks "Save" on company card
3. **EXPLORE JOBS** - Opens Saved → "View Jobs" → Real job listings from DB
4. **SHORTLIST** - Clicks "Add to Shortlist" on job
5. **CONNECT & ENGAGE** - Networking guidance (connections, recruiters, events)
6. **TRACK PROGRESS** - Status: interested → applied → interviewing → offer

### 9.4 Database Schema

**Tables** (with Row-Level Security):

| Table | Purpose | Key Fields |
|-------|---------|------------|
| `companies` | Company database | 29 columns (see Section 3.2) |
| `jobs` | Job listings | company_id, title, description, posted_date |
| `user_profiles` | Extended profile fields | 27 fields from profile model |
| `saved_companies` | Companies user is interested in | user_id, company_id, company_data, status |
| `shortlisted_jobs` | Jobs user wants to apply to | user_id, job_id, job_data, company_name |
| `conversation_sessions` | Session tracking | session_id, user_id, created_at |
| `interaction_logs` | Detailed interaction analytics | user_id, session_id, action, metadata |

**Company Status Flow:** `interested → applied → interviewing → offer/rejected`

**Save Flow:** `/chat` or `/browse` → `POST /api/companies/save` → `saved_companies` table → `GET /api/companies/saved` → Kanban UI

### 9.5 Key Architectural Decisions

| Decision | Rationale |
|----------|-----------|
| **Row-Level Security (RLS)** | User data isolation without app-level filtering |
| **JSONB for company_data** | Preserves full card data for offline access |
| **search_context tracking** | Links saved items to original conversation |
| **source field (db/llm)** | Distinguishes database vs AI-generated results |
| **DB-first job fetching** | Real listings from `jobs` table, not web search |
| **Job query limits** | 500 total jobs, 100 per company (prevents query explosion) |

---

## 10. Services Architecture

### 10.1 Services Overview

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                        SERVICES LAYER OVERVIEW                               │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  TIERING & MATCHING (NO LLM)                                                │
│  • Job matching         → Tier A job filtering, constraint matching         │
│  • Company tiering      → Unified A/B/C classification                      │
│                                                                              │
│  CAREER INTELLIGENCE (NO LLM - Pure Ontology)                               │
│  • Career intelligence  → Skill gaps, career paths, industry fit            │
│  • Career graph         → P→I, I→P, P→I→P graph traversals                  │
│                                                                              │
│  ENRICHMENT & DISPLAY                                                        │
│  • Company enrichment   → Parallel LLM enrichment with caching              │
│  • Positioning advice   → Company-specific positioning tips (LLM)           │
│  • Company display      → Format companies for display (NO LLM)             │
│                                                                              │
│  EXTRACTION & NORMALIZATION                                                  │
│  • Entity extraction    → Gemini-based entity extraction                    │
│  • Normalization        → Ontology-based field normalization                │
│  • Query rewrite        → Elliptical query expansion for multi-turn         │
│                                                                              │
│  CONVERSATION & ROUTING                                                      │
│  • Turn classification  → Classify turn type (95% deterministic)            │
│  • Routing              → Hybrid routing decisions                           │
│  • Context memory       → Context and conversation memory management        │
│  • Response             → Response orchestration                             │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 10.2 Job Matching Scoring Logic

Jobs are scored using a **point-based system**. A job matches if **score >= 2**.

```
┌─────────────────────────────────────────────────────────────────────────┐
│                    JOB MATCHING POINT SYSTEM                             │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│  CRITERIA                              POINTS    CONDITION               │
│  ────────                              ──────    ─────────               │
│  Role/profession match                 +2        Ontology synonym match  │
│  Career level compatible               +1        Same or ±1 level        │
│  Skills overlap (2+ skills)            +2        Set intersection        │
│  Skills overlap (1 skill)              +1        Set intersection        │
│  Language match (explicit)             +2        User specified language │
│  Language match (from profile)         +1        Profile fallback        │
│  Visa sponsorship (explicit)           +2        User specified visa     │
│  Visa sponsorship (from profile)       +1        Profile fallback        │
│  Work arrangement match                +2        remote/hybrid/onsite    │
│                                                                          │
│  THRESHOLD: score >= 2 → Tier A (matching job)                          │
│             score < 2  → Tier B (job exists but doesn't match)          │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

**Hard Filter Stage (for explicit fields):**
Before scoring, jobs are filtered by MUST constraints if the field was explicitly set:
- `visa_sponsorship` explicit → exclude jobs without visa
- `career_level` explicit → exclude incompatible levels
- `location` explicit → exclude jobs in other locations
- `work_arrangement` explicit → exclude non-matching arrangements

### 10.3 Service Dependency Graph

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                    SERVICE DEPENDENCY GRAPH                                  │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│   company_enrichment_service                                                 │
│           ├──→ positioning_advice_service                                    │
│           ├──→ career_intelligence_service                                   │
│           └──→ enrichment_cache (24h TTL)                                    │
│                                                                              │
│   company_tiering_service                                                    │
│           └──→ job_matching_service                                          │
│                                                                              │
│   career_intelligence_service                                                │
│           └──→ ontology_cache                                                │
│                                                                              │
│   career_graph_service                                                       │
│           └──→ ontologies/*.json                                             │
│                                                                              │
│   portfolio_service                                                          │
│           ├──→ LLM (Gemini)                                                  │
│           └──→ db_auth                                                       │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 10.4 Enrichment Cache Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    ENRICHMENT CACHE                          │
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

### 10.5 Connect & Engage System

When a user moves a company to "Connect & Engage", the system finds relevant contacts and helps with outreach.

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                    CONNECT & ENGAGE PIPELINE                                 │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│   User clicks "Connect & Engage" on saved company                            │
│                              │                                               │
│                              ▼                                               │
│   ┌──────────────────────────────────────────────────────────┐              │
│   │  1. EXTRACT DOMAIN                                        │              │
│   │     company.website → "stripe.com"                        │              │
│   └──────────────────────────────────────────────────────────┘              │
│                              │                                               │
│                              ▼                                               │
│   ┌──────────────────────────────────────────────────────────┐              │
│   │  2. CONTACT DISCOVERY (Waterfall)                         │              │
│   │                                                           │              │
│   │     Prospeo API ──► found? ──► return contacts            │              │
│   │          │                                                │              │
│   │          ▼ (if empty)                                     │              │
│   │     Apollo API ──► found? ──► return contacts             │              │
│   │          │                                                │              │
│   │          ▼ (if empty)                                     │              │
│   │     Return empty []                                       │              │
│   └──────────────────────────────────────────────────────────┘              │
│                              │                                               │
│                              ▼                                               │
│   ┌──────────────────────────────────────────────────────────┐              │
│   │  3. JOB SIGNAL EXTRACTION                                 │              │
│   │     Scan company's job descriptions for targeting signals │              │
│   │     "Looking for React devs" → prioritize engineering     │              │
│   └──────────────────────────────────────────────────────────┘              │
│                              │                                               │
│                              ▼                                               │
│   ┌──────────────────────────────────────────────────────────┐              │
│   │  4. CONTACT ENRICHMENT                                    │              │
│   │     Add: email, LinkedIn, title, seniority                │              │
│   └──────────────────────────────────────────────────────────┘              │
│                              │                                               │
│                              ▼                                               │
│   ┌──────────────────────────────────────────────────────────┐              │
│   │  5. EMAIL DRAFT GENERATION (LLM)                          │              │
│   │     User profile + company context → personalized email   │              │
│   └──────────────────────────────────────────────────────────┘              │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

**Provider Architecture:**

```
┌─────────────────────────────────────────────────────────────┐
│                 CONTACT PROVIDER PATTERN                     │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│   BaseContactProvider (abstract)                             │
│        │                                                     │
│        ├──► ProspeoProvider                                  │
│        │       • Primary provider                            │
│        │       • Email finder + company search               │
│        │                                                     │
│        └──► ApolloProvider                                   │
│                • Fallback provider                           │
│                • Broader coverage, less accuracy             │
│                                                              │
│   Waterfall logic in ContactService:                         │
│   for provider in [prospeo, apollo]:                         │
│       contacts = provider.search(domain)                     │
│       if contacts: return contacts                           │
│   return []                                                  │
│                                                              │
└─────────────────────────────────────────────────────────────┘
```

**Key Files:**
- `backend/services/contacts/` - Contact discovery and enrichment
- `backend/services/engage/` - Email draft generation
- `frontend/components/dashboard/ConnectEngagePanel.tsx` - UI

---

## 11. Frontend Architecture

The frontend is a **Next.js 15** application with **React 19**, **TypeScript**, and **Tailwind CSS v4**.

### 11.1 Key Components

| Component | Purpose |
|-----------|---------|
| **ChatInterface** | Main chat UI, company saving, progress display |
| **ProfileModal** | 5-tab profile editor (Goal, Priorities, Resume, Skills, Persona) |
| **SavedCompaniesKanban** | Kanban: Interested → Shortlist → Connect & Engage |
| **Sidebar** | Navigation, profile indicator, account dropdown |
| **PortfolioRenderer** | Portfolio generation with caching |
| **MessageBubble** | User/bot messages with inline company cards |
| **OpportunityCard** | Company card with tier badge, save button |
| **TierBadge** | Visual tier indicator (A/B/C with colors) |

### 11.2 Component Hierarchy

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                    FRONTEND COMPONENT HIERARCHY                              │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  app/layout.tsx                                                              │
│  └── Providers: SettingsProvider, ToastProvider                              │
│       └── app/page.tsx                                                       │
│            └── MainLayout (orchestrator)                                     │
│                 ├── Sidebar (fixed, 80px)                                   │
│                 │   ├── Navigation icons                                     │
│                 │   └── Profile completion indicator                         │
│                 │                                                            │
│                 └── ChatInterface (main content area)                       │
│                      ├── Landing state (search)                             │
│                      ├── MessageBubble                                      │
│                      └── ChatInput                                          │
│                                                                              │
│  MODAL COMPONENTS                                                            │
│  ProfileModal      → Full-screen profile management (5 tabs)                 │
│  PortfolioRenderer → Portfolio generation                                    │
│  SavedCompaniesKanban → 3-column Kanban board                               │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 11.3 State Management

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                    STATE MANAGEMENT APPROACH                                 │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  NO REDUX/ZUSTAND - Uses React hooks and context only                        │
│                                                                              │
│  CONTEXTS                                                                    │
│  SettingsContext → theme, language, notifications                            │
│                                                                              │
│  HOOKS                                                                       │
│  useAuth → user, session, signUp(), signIn(), signOut()                     │
│  useChat → messages, isLoading, SSE progress, sendMessage()                 │
│                                                                              │
│  SESSION PERSISTENCE                                                         │
│  • Chat state: sessionStorage (per-tab)                                      │
│  • Settings: localStorage (cross-tab)                                        │
│  • Auth: Supabase JWT (HttpOnly cookie)                                     │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 11.4 Real-Time Progress (SSE)

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                    SSE WORKFLOW PROGRESS FLOW                                │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  Frontend (useChat)               Backend (workflow_monitor)                │
│                                                                              │
│  1. User clicks "Send"                                                       │
│         ├──→ Connect to GET /chat/progress/{sessionId}                      │
│         │         └──→ WorkflowMonitor.subscribe(sessionId)                 │
│         └──→ POST /chat                                                      │
│                                                                              │
│  2. Workflow executes, events broadcast via asyncio.Queue:                   │
│         ←──── { type: "progress", step: "Analyzing your request..." }       │
│         ←──── { type: "progress", step: "Finding companies..." }            │
│         ←──── { type: "progress", step: "Enriching results..." }            │
│         ←──── { type: "progress", step: "Generating response..." }          │
│         ←──── { type: "complete" }                                          │
│                                                                              │
│  3. TypingIndicator shows step names to user                                 │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 12. Data Pipeline

### 12.1 Pipeline Overview

The system uses a two-repository data pipeline:

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         DATA PIPELINE OVERVIEW                               │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  EXTERNAL DATA                 INGESTION                    RUNTIME          │
│  ────────────                  ─────────                    ───────          │
│                                                                              │
│  PredictLeads     ─────►   company-enrichment-tool   ─────►   Supabase      │
│  (Excel Export)            (Python scripts)                 (PostgreSQL)    │
│                                                                              │
│       │                            │                              │          │
│       │                            ▼                              ▼          │
│       │                    ┌───────────────┐              ┌─────────────┐   │
│       └────────────────►   │ run_full_     │  ──────────► │ companies   │   │
│         Companies +        │ ingestion.py  │              │ jobs        │   │
│         Jobs data          └───────────────┘              └─────────────┘   │
│                                                                  │          │
│                                                                  ▼          │
│                                    career-advisor-bot                        │
│                                    (Runtime application)                     │
│                                                                              │
│                            ┌───────────────────┐                             │
│                            │ backfill_         │                             │
│                            │ ontology_keys.py  │                             │
│                            └───────────────────┘                             │
│                                     │                                        │
│                                     ▼                                        │
│                            ┌───────────────────┐                             │
│                            │ industry_key      │                             │
│                            │ location_key      │                             │
│                            │ skill_ids         │                             │
│                            └───────────────────┘                             │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 12.2 Ingestion Flow (company-enrichment-tool)

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         INGESTION FLOW                                       │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  INPUT: PredictLeads_Report.xlsx                                            │
│         ├── Companies Sheet (618 companies)                                 │
│         └── Job Openings Sheet (407K jobs)                                  │
│                                                                              │
│                             │                                                │
│                             ▼                                                │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │  PHASE 1: Company Ingestion                                          │   │
│  │  ───────────────────────────────                                     │   │
│  │  • Read Companies sheet                                              │   │
│  │  • Map to CanonicalCompany model                                     │   │
│  │  • UPSERT on (website) key                                           │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                             │                                                │
│                             ▼                                                │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │  PHASE 2: Job Ingestion                                              │   │
│  │  ─────────────────────────                                           │   │
│  │  • Read Job Openings sheet                                           │   │
│  │  • Resolve company_id via website domain                             │   │
│  │  • Map to CanonicalJob model                                         │   │
│  │  • UPSERT on (company_id, source_url) key                            │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                             │                                                │
│                             ▼                                                │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │  PHASE 3: Derived Fields                                             │   │
│  │  ────────────────────────                                            │   │
│  │  • Compute active_job_count per company                              │   │
│  │  • Extract required_skills from Keywords column                      │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                              │
│  OUTPUT: Supabase tables populated                                          │
│          • companies: 618 rows                                               │
│          • jobs: ~407K rows                                                  │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 12.3 Ontology Backfill (career-advisor-bot)

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                      ONTOLOGY BACKFILL FLOW                                  │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  RUN: python scripts/backfill_ontology_keys.py                              │
│                                                                              │
│  ┌───────────────────────────────────────────────────────────────────────┐  │
│  │  For each company in Supabase:                                        │  │
│  │                                                                        │  │
│  │  1. INDUSTRY KEY                                                      │  │
│  │     industries[] → ontology lookup → industry_key                     │  │
│  │     "Artificial Intelligence" → "artificial_intelligence"             │  │
│  │     Coverage: 82% (507/618)                                           │  │
│  │                                                                        │  │
│  │  2. LOCATION KEY                                                      │  │
│  │     location string → ontology lookup → location_key                  │  │
│  │     "Amsterdam, Netherlands" → "netherlands"                          │  │
│  │     Coverage: 92% (570/618)                                           │  │
│  │                                                                        │  │
│  │  3. SKILL IDS                                                         │  │
│  │     required_skills[] → ontology lookup → skill_ids[]                 │  │
│  │     ["Python", "React"] → ["python", "react"]                         │  │
│  │     Coverage: ~40% (partial matches)                                  │  │
│  └───────────────────────────────────────────────────────────────────────┘  │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 12.4 Data Source Boundaries

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                      DATA SOURCE BOUNDARIES                                  │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  SOURCE              │ PROVIDES                  │ DOES NOT PROVIDE          │
│  ────────────────────│───────────────────────────│──────────────────────────│
│                      │                           │                           │
│  PredictLeads        │ • Company identity        │ • Visa sponsorship        │
│  (Excel export)      │ • Job listings            │ • Tech stack details      │
│                      │ • Employee count          │ • Culture keywords        │
│                      │ • Funding status          │ • Real skills parsing     │
│                      │ • Working language        │ • Review scores           │
│                      │                           │                           │
│  ────────────────────│───────────────────────────│──────────────────────────│
│                      │                           │                           │
│  Ontology Backfill   │ • industry_key            │ • career_level_key        │
│  (derived)           │ • location_key            │ • profession_keys         │
│                      │ • skill_ids (partial)     │                           │
│                      │                           │                           │
│  ────────────────────│───────────────────────────│──────────────────────────│
│                      │                           │                           │
│  crawl4ai            │ (FUTURE)                  │                           │
│  (not implemented)   │ • tech_stack              │                           │
│                      │ • visa_sponsorship        │                           │
│                      │ • culture_keywords        │                           │
│                      │                           │                           │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 12.5 Scheduling Recommendation

| Data Type | Frequency | Script | Notes |
|-----------|-----------|--------|-------|
| Companies | Monthly | `run_full_ingestion.py` | UPSERT is safe |
| Jobs | Every 2-3 days | `run_full_ingestion.py` | UPSERT is safe |
| Ontology keys | After each ingestion | `backfill_ontology_keys.py` | Idempotent |

---

## 13. Directory Structure

```
career-advisor-bot/
│
├── backend/                           # Python FastAPI application
│   ├── main.py                        # Entry point
│   ├── config/                        # Settings
│   ├── core/                          # LLM, ontology_cache
│   ├── graph/                         # LangGraph workflow
│   │   ├── workflow/                  # Node definitions
│   │   ├── components/                # Node implementations
│   │   └── state.py                   # ConversationState
│   ├── middleware/                    # Auth, errors
│   ├── models/                        # Pydantic schemas
│   ├── ontologies/                    # JSON taxonomies
│   ├── routes/                        # API endpoints
│   ├── services/                      # Business logic (~15K LOC)
│   │   ├── conversation/              # routing, response, context, turn_classification
│   │   ├── enrichment/                # company_enrichment, display, positioning
│   │   ├── extraction/                # extraction, normalization, query_rewrite
│   │   ├── filtering/                 # hard_constraint, fact_filter
│   │   ├── intelligence/              # career_intelligence, career_graph
│   │   ├── search/                    # core_search, job_matching
│   │   ├── tiering/                   # company_tiering_service
│   │   └── user/                      # browse, portfolio
│   └── utils/                         # db_auth, cache, diagnostics
│
├── frontend/                          # Next.js 15 application
│   ├── app/                           # App Router
│   │   ├── page.tsx                   # Home
│   │   ├── layout.tsx                 # Root layout
│   │   └── auth/                      # Login/signup
│   ├── components/
│   │   ├── chat/                      # ChatInterface, ChatInput, MessageBubble
│   │   ├── opportunities/             # OpportunityCard, TierBadge, JobsPanel
│   │   ├── profile/                   # ProfileModal (5 tabs)
│   │   ├── dashboard/                 # SavedCompaniesKanban, JobShortlist
│   │   └── sidebar/                   # Sidebar navigation
│   ├── hooks/                         # useAuth, useChat
│   ├── contexts/                      # SettingsContext
│   └── lib/                           # API client, utils
│
├── database/                          # Migrations, schema
└── docs/                              # Documentation
```

---

## 14. Hard Constraints & Invariants

### 14.1 Architecture Layers (Separation of Concerns)

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                      ARCHITECTURE LAYER BOUNDARIES                           │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  LAYER          │ RESPONSIBILITY              │ MUST NOT DO                 │
│  ───────────────│─────────────────────────────│────────────────────────────│
│                 │                             │                             │
│  INGESTION      │ Persist facts to database   │ Extract skills              │
│                 │ PredictLeads → Supabase     │ Compute tier labels         │
│                 │                             │                             │
│  ───────────────│─────────────────────────────│────────────────────────────│
│                 │                             │                             │
│  ENRICHMENT     │ Add derived intelligence    │ Query database directly     │
│                 │ Skill extraction (future)   │ Assign tiers                │
│                 │                             │                             │
│  ───────────────│─────────────────────────────│────────────────────────────│
│                 │                             │                             │
│  TIERING        │ A/B/C tier classification   │ Write to database           │
│                 │ Role match, skills match    │ Fetch data (receives it)    │
│                 │                             │                             │
│  ───────────────│─────────────────────────────│────────────────────────────│
│                 │                             │                             │
│  SEARCH/CHAT    │ Orchestrate presentation    │ Bypass tiering              │
│                 │ Format response             │ Directly classify           │
│                 │                             │                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 14.2 Table Responsibilities

**INVARIANT**: Database stores FACTS only, never VIEW-level concepts.

| Table | STORES | MUST NOT STORE |
|-------|--------|----------------|
| `companies` | Identity, location, industry | Tier, fit, relevance scores |
| `jobs` | Title, skills, company FK | User-specific evaluation |
| `user_profiles` | Who user is, preferences | Inferred intelligence |

### 14.3 Tier Assignment Location

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                      WHERE TIER A/B/C EXISTS                                 │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  Database (facts only)                                                       │
│      │                                                                       │
│      ▼                                                                       │
│  Search (retrieval)                                                          │
│      │                                                                       │
│      ▼                                                                       │
│  Filtering (remove impossible)                                               │
│      │                                                                       │
│      ▼                                                                       │
│  Classification (role match, skills match, neither)                          │
│      │                                                                       │
│      ▼                                                                       │
│  ╔═══════════════════════════════════════════════════════╗                  │
│  ║  TIERING (A/B/C assignment) ← HERE AND ONLY HERE      ║                  │
│  ╚═══════════════════════════════════════════════════════╝                  │
│      │                                                                       │
│      ▼                                                                       │
│  Response (UI cards or conversational)                                       │
│                                                                              │
│  INVARIANT: If tier logic is in database/ingestion/search → BUG             │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 14.4 /browse vs /chat Parity

**INVARIANT**: Backend flow MUST be identical after search input.

| Aspect | /browse | /chat |
|--------|---------|-------|
| How search starts | Profile-driven + UI filters | Query-driven (NLU extraction) |
| Filtering | **SAME** | **SAME** |
| Classification | **SAME** | **SAME** |
| Tiering | **SAME** | **SAME** |
| Response format | UI cards | Conversational |

If tiering produces different results for the same constraints → **BUG**

### 14.5 Explicit Anti-Patterns

**NEVER DO THESE:**

| Anti-Pattern | Why It's Wrong |
|--------------|----------------|
| Store tier/fit in database | Tier is VIEW-level, not storage |
| Filter jobs inside tiering | Filtering happens BEFORE tiering |
| Score jobs inside filtering | Filtering is binary (include/exclude) |
| Infer facts from missing data | Missing = unknown, not false |
| Let Discovery remove results | Discovery ADDS, never subtracts |
| Use ontology keys to imply fit | Keys are for lookup speed only |

### 14.6 Field Classification

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                      ONTOLOGY KEY STATUS                                     │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  KEY                │ STATUS          │ USAGE                               │
│  ───────────────────│─────────────────│────────────────────────────────────│
│  industry_key       │ ✅ CORE          │ Indexed, actively queried           │
│  location_key       │ ✅ CORE          │ Indexed, actively queried           │
│  career_level_key   │ ❌ DEPRECATED    │ 100% NULL, no population source     │
│  profession_keys    │ ❌ DEPRECATED    │ 100% NULL, no population source     │
│  language_keys      │ ⚠️ SECONDARY    │ Scoring bonus only (+0.06)          │
│  skill_ids          │ ⚠️ SECONDARY    │ Scoring bonus only (+0.06)          │
│                                                                              │
│  INVARIANT: Primary matching MUST work even if secondary keys are NULL      │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 14.7 Signal Quality Warnings

**Skills Matching**: APPROXIMATE (Keywords tags, not real skills)
- `jobs.required_skills` = PredictLeads "Keywords" column
- Contains tags like "Internship", "Remote" - NOT real skills

**Language Filtering**: TWO LEVELS
- Job-level: `jobs.language` (~99% populated after re-ingestion)
- Company-level: `companies.working_language` (scoring bonus only)

**Future Enrichment Columns**: 100% NULL
```
tech_stack, visa_sponsorship, work_env_type, culture_keywords,
perks, diversity_inclusion, review_scores, salary_ranges
```

---

## 15. Architecture Evolution

### 15.1 Major Refactors

| Refactor | Date | Impact |
|----------|------|--------|
| **SearchContext SSOT** | 2024-12-02 | Eliminated context loss |
| **v3.0 Node Reduction** | 2024-12-14 | 16 → 7 nodes (56% reduction) |
| **Key-Based Normalization** | 2024-12-19 | `normalized_keys` for graph joins |
| **DB-First Jobs** | 2024-12-24 | Jobs from `jobs` table, not web search |
| **DB-First Chat + Matches** | 2024-12-26 | Tier A/B priority |
| **Intent Precedence (v4.0)** | 2024-12-29 | Industry anchor protection |
| **Data-Aware Filtering (v5.0)** | 2024-12-30 | Field coverage-based filtering |
| **Services-First (v6.0)** | 2025-01-05 | All logic in `services/` (~15K LOC) |
| **Unified Search (v6.1)** | 2025-01-06 | `/chat` + `/browse` share core pipeline |
| **Directory Restructure (v6.2)** | 2025-01-06 | Services organized by domain |
| **Explicit vs Profile (v6.3)** | 2025-01-07 | Profile fields as soft preferences |
| **Query Rewriting (v6.4)** | 2026-01-08 | Elliptical query expansion for multi-turn |
| **Tiering Consolidation (v6.5)** | 2026-01-14 | Unified Path A/B with 100% parity validation |
| **Career Intelligence Matching (v6.6)** | 2026-01-16 | Implemented hard constraint filtering |
| **Data Pipeline Alignment (v6.6)** | 2026-01-18 | Added language field to jobs, signal quality docs |
| **Connect & Engage (v6.7)** | 2026-01-24 | Contact discovery, provider waterfall, email drafts |

### 15.2 Key Bug Fixes

| Issue | Solution |
|-------|----------|
| Context loss on refinements | SearchContext dataclass as SSOT |
| Multi-turn constraint loss | ADDITIVE_FIELDS merge in context_memory |
| DB companies misclassified as Tier C | Source normalization in tiering |
| Profile collapsing results to zero | Explicit vs Profile filter contract |
| Follow-up messages lost entity context | Query rewriting for elliptical queries |

### 15.3 Performance Targets

| Metric | Target |
|--------|--------|
| **Response Time** | < 2 seconds for 95% of requests |
| **Memory Usage** | < 512MB per conversation |
| **Database Queries** | < 100ms response |
| **Error Rate** | < 1% for production traffic |
| **Cache Hit Rate** | > 60% after 24h, > 75% after 30 days |
| **Enrichment Cold** | 500-800ms (LLM call) |
| **Enrichment Warm** | < 10ms (cache hit) |

---

## Related Documentation

| Document | Purpose |
|----------|---------|
| `README.md` | Quick start, file structure, API reference |
| `CLAUDE.md` | Development guide for Claude Code |
| `CHANGELOG.md` | Version history |

---

*Last updated: January 24, 2026 (v6.7)*
