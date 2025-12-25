# Career Advisor Bot - System Architecture

**Version:** 3.8 (DB-First Jobs)
**Last Updated:** 2024-12-24
**Status:** Production-Ready ✅ Audited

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
11. [File Structure](#11-file-structure)
12. [API Reference](#12-api-reference)
13. [Quick Start Guide](#13-quick-start-guide)
14. [Architecture Evolution](#14-architecture-evolution)
15. [Deprecated Code](#15-deprecated-code)
16. [Major Entry Points by File](#16-major-entry-points-by-file)
17. [Related Documentation](#17-related-documentation)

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

### 3.1 The Three-Layer Architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                                                                              │
│   ╔═══════════════════════════════════════════════════════════════════════╗ │
│   ║                     PRESENTATION LAYER                                 ║ │
│   ║                       (User Interface)                                 ║ │
│   ╠═══════════════════════════════════════════════════════════════════════╣ │
│   ║                                                                        ║ │
│   ║   ┌──────────────────┐ ┌──────────────────┐ ┌──────────────────┐     ║ │
│   ║   │                  │ │                  │ │                  │     ║ │
│   ║   │   Chat Panel     │ │  Results Panel   │ │  Profile Modal   │     ║ │
│   ║   │                  │ │                  │ │                  │     ║ │
│   ║   │  ┌────────────┐  │ │  ┌────────────┐  │ │  Name: ______    │     ║ │
│   ║   │  │ User msg   │  │ │  │ Company 1  │  │ │  Skills: ____    │     ║ │
│   ║   │  ├────────────┤  │ │  ├────────────┤  │ │  Industry: __    │     ║ │
│   ║   │  │ Bot reply  │  │ │  │ Company 2  │  │ │                  │     ║ │
│   ║   │  ├────────────┤  │ │  ├────────────┤  │ │  [Save]          │     ║ │
│   ║   │  │ [Type...] │  │ │  │ Recruiter 1│  │ │                  │     ║ │
│   ║   │  └────────────┘  │ │  └────────────┘  │ │                  │     ║ │
│   ║   └──────────────────┘ └──────────────────┘ └──────────────────┘     ║ │
│   ║                                                                        ║ │
│   ║   Tech: Next.js 15 • React 19 • TypeScript • Tailwind CSS             ║ │
│   ║                                                                        ║ │
│   ╚═══════════════════════════════════════════════════════════════════════╝ │
│                                    │                                         │
│                                    │ HTTP/REST                               │
│                                    ▼                                         │
│   ╔═══════════════════════════════════════════════════════════════════════╗ │
│   ║                      BUSINESS LOGIC LAYER                              ║ │
│   ║                     (Processing & AI Logic)                            ║ │
│   ╠═══════════════════════════════════════════════════════════════════════╣ │
│   ║                                                                        ║ │
│   ║   ┌───────────────────────────────────────────────────────────────┐   ║ │
│   ║   │                    LANGGRAPH WORKFLOW                          │   ║ │
│   ║   │                                                                │   ║ │
│   ║   │  ┌─────────┐   ┌─────────┐   ┌─────────┐   ┌─────────┐       │   ║ │
│   ║   │  │Extract  │ → │Normalize│ → │ Route   │ → │ Search  │       │   ║ │
│   ║   │  │(Gemini) │   │(Ontology│   │(Decide) │   │(Query)  │       │   ║ │
│   ║   │  └─────────┘   └─────────┘   └─────────┘   └─────────┘       │   ║ │
│   ║   │       │             │             │             │             │   ║ │
│   ║   │       ▼             ▼             ▼             ▼             │   ║ │
│   ║   │  "fintech"    "Financial     search vs    Companies &        │   ║ │
│   ║   │               Technology"    clarify?     Recruiters         │   ║ │
│   ║   │                                                                │   ║ │
│   ║   └───────────────────────────────────────────────────────────────┘   ║ │
│   ║                                                                        ║ │
│   ║   Tech: Python • FastAPI • LangGraph • Google Gemini                  ║ │
│   ║                                                                        ║ │
│   ╚═══════════════════════════════════════════════════════════════════════╝ │
│                                    │                                         │
│                                    │ SQL/API                                 │
│                                    ▼                                         │
│   ╔═══════════════════════════════════════════════════════════════════════╗ │
│   ║                         DATA LAYER                                     ║ │
│   ║                    (Storage & Persistence)                             ║ │
│   ╠═══════════════════════════════════════════════════════════════════════╣ │
│   ║                                                                        ║ │
│   ║   ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐      ║ │
│   ║   │    SUPABASE     │  │     SQLITE      │  │    ONTOLOGIES   │      ║ │
│   ║   │   PostgreSQL    │  │   Local File    │  │    JSON Files   │      ║ │
│   ║   ├─────────────────┤  ├─────────────────┤  ├─────────────────┤      ║ │
│   ║   │  companies      │  │  checkpoints    │  │  industries     │      ║ │
│   ║   │  user_profiles  │  │  (conversation  │  │  professions    │      ║ │
│   ║   │  conv_sessions  │  │   state)        │  │  skills         │      ║ │
│   ║   │  jobs           │  │                 │  │  locations      │      ║ │
│   ║   │  saved_companies│  │                 │  │  career_levels  │      ║ │
│   ║   │  shortlisted_*  │  │                 │  │  + 10 more      │      ║ │
│   ║   │  interaction_   │  │                 │  │                 │      ║ │
│   ║   │    logs         │  │                 │  │                 │      ║ │
│   ║   └─────────────────┘  └─────────────────┘  └─────────────────┘      ║ │
│   ║                                                                        ║ │
│   ╚═══════════════════════════════════════════════════════════════════════╝ │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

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

---

## 5. LangGraph Workflow

### 5.1 The Node Pipeline (How Messages Get Processed)

> **Note:** This diagram shows the **conceptual processing flow** (12 logical steps).
> The actual implementation consolidates these into **7 composite LangGraph nodes**:
> `ingest_and_prepare`, `extract_and_normalize`, `decide_route`, `execute_search`,
> `filter_context`, `clarify_user`, `generate_response`. See Section 16 for code mapping.

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                    LANGGRAPH WORKFLOW PIPELINE (v3.0)                        │
│                   "The Journey of Your Message"                              │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│   START: User sends "Show me fintech companies"                              │
│      │                                                                       │
│      ▼                                                                       │
│   ┌──────────────────────────────────────────────────────────────────────┐  │
│   │  1. CHECK_USER                                                        │  │
│   │     ────────────                                                      │  │
│   │     Question: Is this a new or returning user?                        │  │
│   │     Action: Load user profile if exists                               │  │
│   └─────────────────────────────┬────────────────────────────────────────┘  │
│                                 │                                            │
│                                 ▼                                            │
│   ┌──────────────────────────────────────────────────────────────────────┐  │
│   │  2. EXTRACTION (Uses Google Gemini AI)                                │  │
│   │     ──────────                                                        │  │
│   │     Input: "Show me fintech companies"                                │  │
│   │     Output: {intent: "search", industry: "fintech"}                   │  │
│   └─────────────────────────────┬────────────────────────────────────────┘  │
│                                 │                                            │
│                                 ▼                                            │
│   ┌──────────────────────────────────────────────────────────────────────┐  │
│   │  3. NORMALIZATION                                                     │  │
│   │     ─────────────                                                     │  │
│   │     Input: "fintech"                                                  │  │
│   │     Output: "Financial Technology" (canonical term)                   │  │
│   │     Also: Adds synonyms ["fintech", "fin-tech", "finance tech"]      │  │
│   └─────────────────────────────┬────────────────────────────────────────┘  │
│                                 │                                            │
│                                 ▼                                            │
│   ┌──────────────────────────────────────────────────────────────────────┐  │
│   │  4. CONTEXT_MEMORY                                                    │  │
│   │     ──────────────                                                    │  │
│   │     Action: Remember what user said before                            │  │
│   │     Accumulates: Previous search criteria across turns               │  │
│   └─────────────────────────────┬────────────────────────────────────────┘  │
│                                 │                                            │
│                                 ▼                                            │
│   ┌──────────────────────────────────────────────────────────────────────┐  │
│   │  5-7. SEMANTIC_PARSER → ACTION_INFERENCE → REFERENCE_RESOLVER        │  │
│   │       ───────────────────────────────────────────────────────────    │  │
│   │       Semantic: Analyze query patterns                                │  │
│   │       Action: Predict what user wants                                 │  │
│   │       Reference: Resolve "that company" → actual name                │  │
│   └─────────────────────────────┬────────────────────────────────────────┘  │
│                                 │                                            │
│                                 ▼                                            │
│   ┌──────────────────────────────────────────────────────────────────────┐  │
│   │  8. HYBRID_ROUTING (The Decision Maker)                               │  │
│   │     ──────────────                                                    │  │
│   │     Decides: SEARCH, FILTER, CLARIFY, or RESPOND?                    │  │
│   │                                                                       │  │
│   │     ┌───────────────────────────────────────────────────────────┐    │  │
│   │     │                                                           │    │  │
│   │     │   "Show me fintech" ──────────────────▶ SEARCH            │    │  │
│   │     │   "Which ones in London?" ────────────▶ CONTEXT_FILTER    │    │  │
│   │     │   "Show me companies" ─────────────────▶ CLARIFY          │    │  │
│   │     │   "What is Spotify?" ─────────────────▶ RESPOND           │    │  │
│   │     │   "Tell me more about Wise" ──────────▶ RESPOND           │    │  │
│   │     │                                                           │    │  │
│   │     └───────────────────────────────────────────────────────────┘    │  │
│   └─────────────────────────────┬────────────────────────────────────────┘  │
│                                 │                                            │
│              ┌──────────────────┼───────────────────┬────────────┐          │
│              │                  │                   │            │          │
│              ▼                  ▼                   ▼            ▼          │
│   ┌────────────────┐  ┌────────────────┐  ┌────────────┐  ┌──────────┐     │
│   │    SEARCH      │  │ CONTEXT_FILTER │  │ CLARIFY    │  │ RESPOND  │     │
│   │                │  │                │  │            │  │ (Direct) │     │
│   │  Query DB for  │  │  Filter shown  │  │  Ask user  │  │          │     │
│   │  companies     │  │  companies by  │  │  for more  │  │  Answer  │     │
│   │  with enriched │  │  refinement    │  │  info      │  │  info    │     │
│   │  insights      │  │  criteria      │  │            │  │  queries │     │
│   └───────┬────────┘  └───────┬────────┘  └─────┬─────┘  └────┬─────┘     │
│           │                   │                 │              │           │
│           └───────────────────┴─────────────────┴──────────────┘           │
│                               │                                             │
│                               ▼                                             │
│   ┌──────────────────────────────────────────────────────────────────────┐  │
│   │  11. RESPONSE_GENERATION (Uses Google Gemini AI)                      │  │
│   │      ───────────────────                                              │  │
│   │      Creates: Natural language response with company recommendations │  │
│   └─────────────────────────────┬────────────────────────────────────────┘  │
│                                 │                                            │
│                                 ▼                                            │
│   ┌──────────────────────────────────────────────────────────────────────┐  │
│   │  12. FEEDBACK                                                         │  │
│   │      ────────                                                         │  │
│   │      Action: Log metrics for analytics                                │  │
│   └─────────────────────────────┬────────────────────────────────────────┘  │
│                                 │                                            │
│                                 ▼                                            │
│   END: Response sent to user with companies panel                           │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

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

### 5.3 ConversationState Architecture

**File:** `backend/graph/state.py`

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                      CONVERSATIONSTATE FIELD OWNERSHIP                       │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  EXTRACTION NODE WRITES:                                                     │
│  ───────────────────────                                                     │
│  raw_extractions          List of {term, type_hint, field_hint, confidence} │
│  extracted_fields         LEGACY - use normalized_fields instead            │
│  extraction_metadata      {intent, confidence, dimensions}                   │
│                                                                              │
│  NORMALIZATION NODE WRITES:                                                  │
│  ──────────────────────────                                                  │
│  normalized_fields        Canonical display names (e.g., "Finance & Insurance") │
│  normalized_keys          Ontology keys for graph joins (e.g., "finance_insurance") │
│  normalization_metadata   {field_results, synonyms_for_search, standard_codes}    │
│                                                                              │
│  SEARCH NODE WRITES:                                                         │
│  ────────────────────                                                        │
│  query_results            Raw database results                               │
│  enriched_results         Companies with match scores, reasons               │
│  shown_companies          Quick-access list for reference resolution        │
│                                                                              │
│  RESPONSE NODE WRITES:                                                       │
│  ─────────────────────                                                       │
│  response                 Natural language response text                     │
│  panel_data               Structured data for UI company panel               │
│  response_metadata        Quality metrics, timing                            │
│                                                                              │
│  CONTEXT (Cross-Node):                                                       │
│  ─────────────────────                                                       │
│  conversation_context     Accumulated context across turns                   │
│  active_context           Current working memory (sticky location/industry)  │
│  profile                  User profile data                                  │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

**Key Design Principle:** `normalized_keys` contains ontology dictionary keys (e.g., `"finance_insurance"`), not values computed from canonical names. This guarantees graph join correctness.

### 5.4 Hexagonal Architecture (v3.1 - Domain Separation)

**v3.1** introduces a clean **Hexagonal Architecture** (Ports & Adapters) pattern, separating LangGraph orchestration from business logic. This follows enterprise best practices for workflow systems.

#### Why This Refactor?

| Problem (Before) | Solution (After) |
|------------------|------------------|
| Business logic mixed with LangGraph orchestration | Clean separation: orchestration in `nodes_v3/`, logic in `domains/` |
| Hard to test business logic without mocking LangGraph | Domain functions are pure, framework-agnostic, easily testable |
| Tight coupling to LangGraph framework | Business logic can work with any workflow engine |
| 16 node files with mixed responsibilities | 7 thin orchestration wrappers + focused domain modules |

#### Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         WORKFLOW LAYER                                       │
│                    graph/workflow_v3.py                                      │
│         (LangGraph StateGraph definition, routing, edges)                    │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    │ imports from
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                      ORCHESTRATION LAYER                                     │
│                       graph/nodes_v3/                                        │
│                                                                              │
│   ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐            │
│   │ingest_and_      │  │extract_and_     │  │decide_route.py  │  ...       │
│   │prepare.py       │  │normalize.py     │  │                 │            │
│   └────────┬────────┘  └────────┬────────┘  └────────┬────────┘            │
│            │                    │                    │                      │
│   Responsibilities:                                                          │
│   • Read state                                                               │
│   • Call domain functions                                                    │
│   • Write state                                                              │
│   • Enforce budgets/timeouts                                                 │
│   • Log telemetry                                                            │
│                                                                              │
│   NO BUSINESS LOGIC HERE                                                     │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    │ imports from
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                        DOMAIN LAYER                                          │
│                          domains/                                            │
│                                                                              │
│   ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐            │
│   │ conversation/   │  │ response/       │  │ nlu/ (facade)   │            │
│   │                 │  │                 │  │                 │            │
│   │ • context_memory│  │ • response_gen  │  │ • extraction    │            │
│   │ • user_check    │  │ • feedback      │  │ • normalization │            │
│   │ • turn_utils    │  │ • enrichment    │  │                 │            │
│   └─────────────────┘  └─────────────────┘  └─────────────────┘            │
│                                                                              │
│   Responsibilities:                                                          │
│   • Pure business logic                                                      │
│   • Framework-agnostic (no LangGraph imports)                               │
│   • Independently testable                                                   │
│   • Reusable across different workflow engines                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

**Import Rules (Enforced by Invariant Tests):**

| Layer | Can Import From | Cannot Import From |
|-------|-----------------|-------------------|
| `workflow_v3.py` | `nodes_v3/`, `core/`, `graph/state.py` | `domains/` directly, `graph/nodes/` |
| `nodes_v3/` | `domains/`, `core/`, `services/`, `graph/state.py` | `graph/nodes/` (old structure) |
| `domains/` | `core/`, `services/`, `utils/` | `graph/` anything, LangGraph |

**Tests:** `backend/tests/invariants/` (94 tests across 8 files enforce state, routing, and import boundaries)

#### Benefits of This Architecture

1. **Testability**: Domain functions can be unit tested without LangGraph mocks
2. **Reusability**: Business logic could work with Temporal, Prefect, or any workflow engine
3. **Maintainability**: Clear separation makes code easier to understand and modify
4. **Team Scalability**: Teams can work on domain logic without understanding LangGraph
5. **Framework Independence**: LangGraph API changes only affect `nodes_v3/`, not business logic

#### Enterprise Pattern Alignment

This architecture follows patterns used in production AI/ML systems:

| Pattern | How We Apply It |
|---------|-----------------|
| **Hexagonal Architecture** | Orchestration adapters (`nodes_v3/`) around domain core (`domains/`) |
| **Clean Architecture** | Dependencies point inward (workflow → orchestration → domain) |
| **Domain-Driven Design** | Code organized by business domain (conversation, response, nlu) |
| **Service Layer** | `nodes_v3/` acts as thin service layer coordinating domain objects |

#### Migration Notes

The old `graph/nodes/` directory contains **backward-compatible shims** that re-export from `domains/`. New code should import from `domains/` directly.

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

**File:** `backend/domains/conversation/turn_classification.py` (canonical location; `graph/nodes/turn_utils/` contains shims)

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

**Documentation:** See `backend/graph/nodes/TURN_CLASSIFICATION.md` for full details.

### 5.7 State Management Architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                    STATE MANAGEMENT - SINGLE SOURCES OF TRUTH               │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  DATA                      CANONICAL LOCATION              WRITTEN BY       │
│  ────                      ──────────────────              ──────────       │
│                                                                              │
│  Raw Extractions     →     raw_extractions                 extraction.py    │
│  (surface forms)           {"target_industry": "fintech"}                   │
│                                                                              │
│  Normalized Values   →     normalized_fields               normalization.py │
│  (canonical names)         {"target_industry": "Finance..."}                │
│                                                                              │
│  Normalized Keys     →     normalized_keys                 normalization.py │
│  (ontology node keys)      {"target_industry": "finance_insurance"}         │
│                                                                              │
│  Shown Companies     →     conversation_context            post_search_     │
│  (full objects)            ["shown_companies"]             context.py       │
│                                                                              │
│  Turn Classification →     extraction_metadata             extraction.py    │
│                            ["turn_classification"]         (turn_utils)     │
│                            ["turn_type"]                                    │
│                                                                              │
│  Search Parameters   →     SearchContext dataclass         context_         │
│                            (via get_search_context)        memory.py        │
│                                                                              │
│  Current Search      →     conversation_context            context_         │
│  Criteria                  ["current_search"]              memory.py        │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

**Multi-Turn Refinement Flow:**
```
Turn 1: "Show me fintech in Europe"
    → extraction (intent=search_companies, turn_type=new_search)
    → hybrid_routing → SEARCH
    → shown_companies populated

Turn 2: "Which ones are in London?"
    → extraction (intent=search_companies, turn_type=refinement)
    → hybrid_routing detects: turn_type=refinement + shown_companies > 0
    → Routes to CONTEXT_FILTER (not SEARCH)
    → Filters existing companies without new database query

Turn 3: "Tell me more about Wise"
    → extraction (intent=explore_company)
    → hybrid_routing → RESPONSE_GENERATION
    → Uses shown_companies to find company details
```

**Architectural Principles:**
1. **Single Source of Truth:** Each piece of state has exactly one canonical location
2. **No Fallback Chains:** Readers access data from one location, not multiple fallbacks
3. **Clear Ownership:** Each node writes to specific state fields (documented in state.py)
4. **Turn Classification Drives Routing:** `extraction_metadata["turn_classification"]` is authoritative

### 5.8 Search Architecture

**Module:** `backend/graph/nodes/search/`

```
┌─────────────────────────────────────────────────────────────┐
│              PARALLEL SEARCH ORCHESTRATOR                   │
│                                                             │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐        │
│  │ COMPANIES   │  │ RECRUITERS  │  │   EVENTS    │        │
│  │ (parallel)  │  │ (parallel)  │  │ (parallel)  │        │
│  └──────┬──────┘  └──────┬──────┘  └──────┬──────┘        │
│         └────────────────┴────────────────┘                │
│                    asyncio.gather()                         │
└─────────────────────────────────────────────────────────────┘
                          │
                          ▼
┌─────────────────────────────────────────────────────────────┐
│           MULTI-STRATEGY CASCADE                            │
│                                                             │
│  EXACT → FUZZY → SEMANTIC → BROAD → LLM FALLBACK           │
│  (tries each until results found)                           │
│                                                             │
│  + KEY-FIRST LOOKUP (Phase 1A, 2024-12-20)                  │
│    If normalized_keys.target_industry exists:               │
│      → get_db_label_terms(key) returns canonical names      │
│      → Uses ONLY canonical names for DB search (no synonyms)│
│    Else: Falls back to string-based search (backward compat)│
│                                                             │
│  + filters.py (location, enriched filters)                  │
│  + helpers.py (industry variations, semantic keywords)      │
└─────────────────────────────────────────────────────────────┘
                          │
                          ▼
┌─────────────────────────────────────────────────────────────┐
│           PROCESSING & RANKING                              │
│                                                             │
│  • dedup.py: Remove duplicates, normalize names             │
│  • intent_filter.py: Filter by PRODUCER vs USER intent      │
│  • scoring.py: Simple 6-factor relevance scoring            │
└─────────────────────────────────────────────────────────────┘
```

**Module Structure:**
```
backend/graph/nodes/search/
├── __init__.py              # Search orchestrator
├── companies.py             # Company search API
├── events.py                # Events search (Grounded)
├── legacy.py                # Backward compatibility
├── scoring.py               # Ranking/scoring functions
│
├── strategies/              # Search strategy modules
│   ├── exact.py
│   ├── fuzzy.py
│   ├── semantic.py
│   ├── broad.py
│   ├── llm_fallback.py
│   ├── filters.py
│   └── helpers.py
│
├── processing/              # Post-processing
│   ├── dedup.py
│   └── intent_filter.py     # ✨ Intent verification
│
└── ranking/                 # Ranking interface
    └── __init__.py
```

### 5.9 Search & Jobs Architecture (Updated 2024-12-24) ✅

**Two-Stage Architecture:**

```
STAGE 1: Company Search (Chat/Matches)
┌─────────────────────────────────────────────────────┐
│  Source: Supabase `companies` table                 │
│  Filter BY: Industry + Location + Preferences       │
│  ✅ "Financial Technology" in Amsterdam             │
│  ✅ Offers visa sponsorship                         │
│  ✅ Company type, size, tech stack                  │
│                                                     │
│  Result: Companies matching criteria                │
└─────────────────────────────────────────────────────┘
                    │
                    ▼
STAGE 2: Job Discovery (View Jobs - DB-First)
┌─────────────────────────────────────────────────────┐
│  Source: Supabase `jobs` table                      │
│  Trigger: User clicks "View Jobs" on company        │
│                                                     │
│  Query: jobs WHERE company_id = X                   │
│         AND status = 'open'                         │
│         AND last_seen_at > now() - 60 days          │
│                                                     │
│  Result: Real job listings from database            │
└─────────────────────────────────────────────────────┘
```

**Key Design Decision (2024-12-24):**
Jobs are sourced from the database `jobs` table, not from web search. This ensures:
- ✅ **Reliability:** No hallucinated job listings or broken URLs
- ✅ **Performance:** Fast database queries vs slow web scraping
- ✅ **Accuracy:** Pre-verified job data with valid application URLs

**Implementation:**
- **Endpoint:** `POST /api/companies/{name}/jobs`
- **Source:** Supabase `jobs` table
- **Freshness:** 60-day rolling window (last_seen_at filter)

### 5.10 Scoring System

**Architecture:** Simple 6-factor scoring based on real database fields only.

| Factor | Weight | Data Source |
|--------|--------|-------------|
| Industry match | +0.25 | `company.industry` vs `profile.target_industry` |
| Location match | +0.15 | `company.location` vs `profile.preferred_location` |
| Tech stack overlap | +0.15 | `company.tech_stack` vs `profile.skills` |
| Review scores | +0.10 | `company.review_scores.overall` |
| Work environment | +0.10 | `company.work_env_type` vs `profile.work_preference` |
| Company maturity | +0.05 | `company.founded` (age-based) |
| Base score | 0.20 | Always applied |

**Match Quality Thresholds:** Excellent: ≥0.85 | Good: ≥0.70 | Decent: ≥0.55 | Poor: ≥0.40

**Key Files:**
- `backend/graph/nodes/search/scoring.py` - Core scoring logic (~360 lines)
- `backend/graph/nodes/search/config.py` - Thresholds and search configuration

**Design Principle:** Only score on fields that exist in the database. No phantom fields or hypothetical data.

### 5.11 Preference Filtering Architecture ✅

Two-tier preference filtering:

| Tier | System | Implementation |
|------|--------|----------------|
| **Database** | Supabase | WHERE clauses: visa, salary, language |
| **LLM Fallback** | Gemini | Prompt constraints: "MUST offer..." |

**Preferences Supported:** `visa_sponsorship`, `min_salary`, `working_language`

**Profile Fallback:** Query values override profile values (query > profile)

**Files:** `filters.py`, `legacy.py`

### 5.12 Intent-Aware Search Pipeline

Distinguishes companies that **PRODUCE** vs **USE** a technology (e.g., Intel vs Dell for "semiconductor").

| Stage | Component | Function |
|-------|-----------|----------|
| 1 | `llm_fallback.py` | Intent-aware prompt: "INCLUDE producers, EXCLUDE users" |
| 2 | `intent_filter.py` | Post-retrieval: KNOWN_PRODUCERS/USERS lookup + description analysis |
| 3 | `metrics.py` | Telemetry: Alert if match_rate < 50% (concept drift) |

**Test Coverage:** 23 tests in `tests/integration/test_concept_accuracy.py`

---

## 6. Memory Architecture

### 6.1 Two Types of Memory

The bot has two memory systems, like human short-term and long-term memory:

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         MEMORY ARCHITECTURE                                  │
│                  "How the Bot Remembers Things"                              │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│   ┌───────────────────────────────┐    ┌───────────────────────────────┐   │
│   │     SHORT-TERM MEMORY         │    │     LONG-TERM MEMORY          │   │
│   │       (Checkpointer)          │    │         (Store)               │   │
│   ├───────────────────────────────┤    ├───────────────────────────────┤   │
│   │                               │    │                               │   │
│   │  SCOPE: One conversation      │    │  SCOPE: Forever               │   │
│   │                               │    │                               │   │
│   │  STORAGE: SQLite              │    │  STORAGE: InMemory/Postgres   │   │
│   │                               │    │                               │   │
│   │  CONTAINS:                    │    │  CONTAINS:                    │   │
│   │  • Current chat messages      │    │  • User preferences           │   │
│   │  • Companies shown this       │    │  • Past searches              │   │
│   │    session                    │    │  • Learned behaviors          │   │
│   │  • Search context (canonical) │    │  • Profile data               │   │
│   │  • Current extracted info     │    │                               │   │
│   │                               │    │                               │   │
│   │  ANALOGY:                     │    │  ANALOGY:                     │   │
│   │  "What we're discussing NOW"  │    │  "What I know about you"      │   │
│   │                               │    │                               │   │
│   └───────────────────────────────┘    └───────────────────────────────┘   │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

| Type | Storage | Scope | Contains |
|------|---------|-------|----------|
| **Short-term** (Checkpointer) | SQLite | One conversation | Messages, shown companies, search context |
| **Long-term** (Store) | InMemory/Postgres | Forever | User preferences, past searches, profile |

### 6.2 Long-Term Memory Namespaces

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                     LONG-TERM MEMORY NAMESPACES                              │
│                                                                              │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│   USER_ID: "john_doe_123"                                                    │
│   │                                                                          │
│   ├── SEMANTIC (Facts about the user)                                        │
│   │   │                                                                      │
│   │   ├── skills: ["Python", "React", "Machine Learning"]                   │
│   │   ├── preferences: {remote_work: true, startup: true}                   │
│   │   └── profile: {industry: "tech", experience: "5 years"}                │
│   │                                                                          │
│   ├── EPISODIC (Past interactions)                                           │
│   │   │                                                                      │
│   │   ├── search_001: {query: "fintech", results: 10, date: "2025-11-28"}  │
│   │   ├── search_002: {query: "AI startups", results: 8, date: "2025-11-29"}│
│   │   └── liked_companies: ["Stripe", "OpenAI"]                             │
│   │                                                                          │
│   └── PROCEDURAL (Learned behaviors)                                         │
│       │                                                                      │
│       ├── preferred_company_size: "startup" (learned from searches)         │
│       └── search_patterns: {usually_filters_by_location: true}              │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 6.3 How Memory Works Across Sessions

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                        MEMORY IN ACTION                                      │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│   SESSION 1 (Monday)                                                         │
│   ──────────────────                                                         │
│   User: "Show me fintech companies in Amsterdam"                             │
│                     │                                                        │
│                     ▼                                                        │
│   ┌─────────────────────────────────────────┐                               │
│   │ SHORT-TERM: Stores conversation         │                               │
│   │ LONG-TERM:  Stores episode "fintech     │                               │
│   │             search in Amsterdam"        │                               │
│   └─────────────────────────────────────────┘                               │
│                                                                              │
│   ═══════════════════════════════════════════════════════════════════════   │
│   (User closes browser, comes back a week later)                            │
│   ═══════════════════════════════════════════════════════════════════════   │
│                                                                              │
│   SESSION 2 (Next Monday)                                                    │
│   ───────────────────────                                                    │
│   User: "Show me similar companies"                                          │
│                     │                                                        │
│                     ▼                                                        │
│   ┌─────────────────────────────────────────┐                               │
│   │ SHORT-TERM: Empty (new session)         │                               │
│   │ LONG-TERM:  Retrieves "fintech +        │                               │
│   │             Amsterdam" preference       │                               │
│   │             → Bot knows what to search! │                               │
│   └─────────────────────────────────────────┘                               │
│                                                                              │
│   Bot: "Based on your previous interest in fintech companies in Amsterdam,  │
│         here are some similar companies..."                                  │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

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

### 7.2 Ontology Structure Examples

**Industry Entry** (from `industries.json`):
```json
{
  "financial_technology": {
    "canonical_name": "Financial Technology",
    "description": "Technology-enabled financial services, payments, and digital banking",
    "naics_codes": ["5239", "5221"],
    "nace_codes": ["64.19", "66.19"],
    "synonyms": ["fintech", "fin-tech", "financial tech"],
    "subcategories": {
      "payments": {
        "canonical_name": "Payment Processing & Digital Payments",
        "synonyms": ["payment processing", "digital payments"],
        "confidence": 0.95
      }
    }
  }
}
```

**Profession Entry** (from `professions.json`):
```json
{
  "software_developers": {
    "canonical_name": "Software Developers",
    "description": "Design, develop, test, and maintain software applications",
    "isco_major_group": "2",
    "synonyms": ["developer", "software engineer", "programmer"],
    "subcategories": {
      "backend_developers": {
        "canonical_name": "Backend Developers",
        "isco_code": "2514",
        "confidence": 0.95
      }
    }
  }
}
```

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

**Service:** `backend/services/career_graph_service.py`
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

### 7.8 Graph Enrich Integration (December 2024)

**Purpose:** Enhance company cards with statistical career intelligence from P→I and P→I→P graph walks.

#### Data Flow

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
│  │     Cache hit: O(1) | Cache miss: ontology lookup               │    │
│  └─────────────────────────────────────────────────────────────────┘    │
│       │                                                                  │
│       ▼                                                                  │
│  ┌─────────────────────────────────────────────────────────────────┐    │
│  │  3. P→I EMPLOYMENT SHARE                                        │    │
│  │     CareerGraphService.get_industries(profession_key)           │    │
│  │     Find match for company's industry_key                       │    │
│  │     If weight > 0:                                              │    │
│  │       career_intelligence.industry_fit.employment_share = weight│    │
│  │       career_intelligence.industry_fit.explanation =            │    │
│  │         "35% of Software Developers work in Information Technology"│  │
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

#### Backend Integration

**File:** `backend/graph/nodes/enrichment/enrichment.py`
**Service:** `backend/services/career_graph_service.py`

```python
# Enrich existing career_intelligence with graph data
if profession_key and career_intelligence:
    graph_service = get_career_graph_service()

    # P→I: Get employment share for company's industry
    industries = graph_service.get_industries(profession_key, limit=10)
    company_industry_key = _get_cached_industry_key(company_industry)

    if match and match.weight > 0:
        career_intelligence["industry_fit"]["employment_share"] = match.weight
        career_intelligence["industry_fit"]["explanation"] = (
            f"{int(match.weight * 100)}% of {prof_display} work in {match.to_name}"
        )

    # P→I→P: Get adjacent roles (preserve existing if set)
    if not career_intelligence.get("career_paths"):
        adjacent = graph_service.get_adjacent_roles(profession_key, limit=5)
        career_intelligence["career_paths"] = [r.to_name for r in adjacent]
```

#### Frontend Display

**Feature Flag:** `NEXT_PUBLIC_SHOW_GRAPH_ENRICH=true`

| Component | Element | Condition |
|-----------|---------|-----------|
| `OpportunityCardHeader.tsx` | Industry Fit badge ("Industry fit: 35%") | `employment_share > 0` |
| `OpportunityValueSection.tsx` | Explanation line (italic, muted) | `employment_share > 0` AND `explanation` exists |
| `OpportunityDetailsSection.tsx` | Similar roles (comma-separated, max 3) | `career_paths.length > 0` |

**UX Rules:**
- No fallback text ("Unknown", "Common") - omit entirely if no data
- Badge only shows percentage, no qualitative labels
- Similar roles capped at 3 for visual density
- All elements hidden when flag is OFF

#### Metrics (Granular MISS Breakdown)

```python
GRAPH_ENRICH_METRICS = {
    "hit": 0,                    # employment_share OR career_paths set
    "miss_no_profession": 0,     # No profession_key available
    "miss_industry_unresolved": 0,  # Industry key lookup failed
    "miss_no_p2i_match": 0,      # Industry resolved but not in P→I list
    "error": 0,                  # Service threw exception
}
```

**Logging:**
```
[thread_id] GraphEnrich: HIT=7 MISS(prof=0, ind=2, p2i=1) ERROR=0 latency=12ms
```

#### Performance

- **Industry key cache:** Per-enrichment-batch, avoids repeated ontology lookups
- **Expected latency:** <5ms per company (in-memory graph service)
- **Graceful degradation:** Service failures leave existing `career_intelligence` unchanged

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

### 9.4 API Endpoints

```
SAVED COMPANIES
───────────────
POST   /api/companies/save                    Save company from chat
GET    /api/companies/saved                   Get all saved companies
PATCH  /api/companies/saved/{id}/status       Update company status

JOBS DISCOVERY & SHORTLISTING
─────────────────────────────
POST   /api/companies/{name}/jobs             Get jobs from DB (60-day window)
POST   /api/jobs/shortlist                    Add job to shortlist
GET    /api/jobs/shortlist                    Get shortlisted jobs
DELETE /api/jobs/shortlist/{id}               Remove from shortlist

NETWORKING INTELLIGENCE
───────────────────────
POST   /api/jobs/connect-engage               Generate networking guidance
       Returns: target_connections, recruiters, strategies, events

PORTFOLIO (prefix: /portfolio)
──────────────────────────────
POST   /portfolio/generate                    Generate portfolio from profile
POST   /portfolio/regenerate                  Regenerate with new template
GET    /portfolio/templates                   List available templates
GET    /portfolio/field-mappings              Get field mapping config
GET    /portfolio/preview/{user_id}           Preview portfolio

USER INTERACTIONS (prefix: /api)
────────────────────────────────
POST   /api/feedback                          Submit feedback
GET    /api/feedback/history                  Get feedback history
GET    /api/feedback/analytics                Feedback analytics
POST   /api/bookmarks                         Create bookmark
GET    /api/bookmarks                         List bookmarks
PUT    /api/bookmarks/{id}                    Update bookmark
DELETE /api/bookmarks/{id}                    Delete bookmark
POST   /api/reports                           Generate report
GET    /api/reports/{id}/status               Report status
GET    /api/reports                           List reports
POST   /api/session/validate                  Validate session

ADMIN (prefix: /admin)
──────────────────────
GET    /admin/users                           List users
GET    /admin/audit-logs                      Get audit logs
GET    /admin/analytics                       System analytics
POST   /admin/set-role                        Set user role
GET    /user/role                             Get current user role

DEBUG (dev only)
────────────────
GET    /debug/context/{thread_id}             Inspect conversation context
GET    /chat/progress/{session_id}            SSE progress stream
```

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

The `/backend/services/` directory has grown to 11 files.

### 10.1 Flow-Specific Services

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
│   ├── ontology_cache.py            # Taxonomy O(1) lookups
│   └── metrics.py                   # Performance tracking
├── graph/
│   ├── workflow_v3.py               # Main workflow (7 composite nodes)
│   ├── state.py                     # Conversation state schema
│   ├── memory.py                    # Checkpointer (short-term)
│   ├── store.py                     # LangGraph Store (long-term)
│   ├── nodes_v3/                    # ORCHESTRATION LAYER (v3.1)
│   │   ├── __init__.py              # Exports 7 composite node functions
│   │   ├── ingest_and_prepare.py    # Entry point orchestration
│   │   ├── extract_and_normalize.py # Extraction + normalization orchestration
│   │   ├── decide_route.py          # Routing orchestration
│   │   ├── execute_search.py        # Search orchestration
│   │   ├── filter_context.py        # Filter orchestration
│   │   ├── clarify_user.py          # Clarification orchestration
│   │   └── generate_response.py     # Response orchestration
│   └── nodes/                       # Legacy shims (re-export from domains/)
│       └── ...
├── domains/                         # DOMAIN LAYER (v3.1)
│   ├── __init__.py                  # Re-exports all domain functions
│   ├── conversation/                # Conversation domain
│   │   ├── context_memory.py        # Context management logic
│   │   ├── user_check.py            # User identification logic
│   │   └── turn_utils/              # Turn classification (SINGLE SOURCE)
│   ├── response/                    # Response domain
│   │   ├── response_generation.py   # Response generation logic
│   │   ├── feedback.py              # Feedback processing logic
│   │   └── enrichment.py            # Enrichment logic
│   ├── nlu/                         # NLU domain (facade)
│   │   └── __init__.py              # Re-exports extraction, normalization
│   └── search/                      # Search domain (facade)
│       └── __init__.py              # Re-exports search functions
├── services/
│   ├── company_display_service.py      # Chat: Format enriched data to text
│   ├── company_enrichment_service.py   # Browse: Parallel enrichment with caching
│   ├── company_tiering_service.py      # Tier A/B/C classification for companies
│   ├── company_validation_service.py   # Validate company data integrity
│   ├── positioning_advice_service.py   # Generate positioning advice (shared)
│   ├── career_intelligence_service.py  # Compute skill gaps, career paths (shared)
│   ├── career_graph_service.py         # P→I, I→P, P→I→P graph traversals
│   ├── explainability_service.py       # Generate human-readable explanations
│   ├── job_matching_service.py         # Job-to-profile matching logic
│   └── portfolio_service.py
├── utils/
│   ├── enrichment_cache.py          # 24h TTL cache for browse enrichment
│   ├── db_auth.py
│   └── workflow_monitor.py
├── middleware/
│   ├── auth.py                      # JWT authentication
│   └── error_handler.py
└── ontologies/                      # Taxonomy JSON files
    ├── industries.json
    ├── professions.json
    ├── skills.json
    └── ... (8 more files)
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

### 12.2 Full Endpoint Listing (50 Total)

**Router Mounts** (main.py:138-139):
| Router File | Prefix | Purpose |
|-------------|--------|---------|
| `routes/user_interactions_routes.py` | `/api` | Feedback, bookmarks, reports |
| `routes/portfolio_routes.py` | `/portfolio` | Portfolio generation |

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
  Workflow:          backend/graph/workflow_v3.py (7 composite nodes)
  Orchestration:     backend/graph/nodes_v3/ (thin wrappers, no business logic)
  Domain Logic:      backend/domains/ (pure business logic, framework-agnostic)
  State Schema:      backend/graph/state.py
  Turn Classification: backend/domains/conversation/turn_classification.py (SINGLE SOURCE!)
  LLM Config:        backend/core/llm.py (NEVER duplicate genai.configure!)
  Invariant Tests:   backend/tests/invariants/ (94 tests guard state/routing/imports)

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

### Workflow Engine (`backend/graph/workflow_v3.py`)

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

### Frontend Components (React/Next.js)

#### Main Pages
- **`app/page.tsx`** - Home page rendering MainLayout
- **`app/auth/login/page.tsx`** - Login page with Supabase authentication
- **`app/auth/signup/page.tsx`** - Signup page with Supabase authentication
- **`app/layout.tsx`** - Root layout with global providers

#### Core Components
- **`components/layout/MainLayout.tsx`** - Main application layout orchestrator
- **`components/chat/ChatInterface.tsx`** - Primary chat interface component
- **`components/chat/ChatInput.tsx`** - Message input with send functionality
- **`components/chat/MessageBubble.tsx`** - Individual message display
- **`components/chat/ActionBar.tsx`** - Chat action buttons and controls
- **`components/sidebar/Sidebar.tsx`** - Navigation sidebar with user controls
- **`components/profile/ProfileModal.tsx`** - User profile management modal
- **`components/companies/CompaniesPanel.tsx`** - Display searched companies in side panel
- **`components/portfolio/PortfolioRenderer.tsx`** - Render dynamic user portfolios

### Backend Services

#### CompanyDisplayService (`services/company_display_service.py`)
- **`prepare_companies_for_display()`** - Format company data for frontend display
- **`group_companies_by_relevance()`** - Group companies by relevance scores
- **`calculate_match_score()`** - Calculate user-company compatibility scores
- **`generate_panel_data()`** - Create structured data for company panel
- **`prepare_profile_for_frontend()`** - Sanitize profile data for frontend
- **`prepare_extracted_for_profile()`** - Format extracted data for profile use

#### PortfolioGeneratorService (`services/portfolio_service.py`)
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

### Node Implementation Layer (`backend/graph/nodes_v3/`)

Each composite node delegates to domain business logic:

| Node File | Main Export | Delegates To |
|-----------|-------------|--------------|
| `ingest_and_prepare.py` | `ingest_and_prepare()` | `domains/conversation/user_identity.py`, `state_lifecycle.py` |
| `extract_and_normalize.py` | `extract_and_normalize()` | `core/llm.py`, `core/ontology_cache.py` |
| `decide_route.py` | `decide_route()` | `domains/conversation/routing.py`, `turn_classification.py` |
| `execute_search.py` | `execute_search()` | Supabase queries, `services/company_tiering_service.py` |
| `filter_context.py` | `filter_context()` | `domains/conversation/context_filter.py` |
| `clarify_user.py` | `clarify_user()` | `domains/response/clarification.py` |
| `generate_response.py` | `generate_response()` | `domains/response/response.py`, `services/company_display_service.py` |

### Domain Business Logic (`backend/domains/`)

**conversation/** (9 files):
- **`turn_classification.py`** - Classify turn type (search, filter, clarify, general)
- **`routing.py`** - Route decisions based on turn type and context
- **`context_memory.py`** - Manage conversation context and history
- **`context_filter.py`** - Filter existing results by new criteria
- **`reference_resolution.py`** - Resolve "these", "those", pronouns
- **`action_inference.py`** - Infer user intent from message
- **`semantic_analysis.py`** - Semantic parsing of user input
- **`user_identity.py`** - User identification and returning user detection
- **`state_lifecycle.py`** - State initialization and cleanup

**response/** (4 files):
- **`response.py`** - Generate contextual responses
- **`clarification.py`** - Generate clarification requests
- **`enrichment.py`** - Enrich search results
- **`feedback.py`** - Process user feedback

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

## 17. Related Documentation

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
rg "tier.*[ABC]" backend/services/company_tiering_service.py

# Verify services exist
ls backend/services/*.py | wc -l

# Verify workflow nodes
rg "def (ingest|extract|decide|execute|filter|clarify|generate)" backend/graph/nodes_v3/

# Check deprecated folder structure
ls -la backend/_deprecated/
```

**Last Audit:** 2024-12-25
