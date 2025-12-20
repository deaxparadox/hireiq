# Career Advisor Bot - System Architecture

**Version:** 3.7 (Graph Enrich Integration)
**Last Updated:** 2025-12-20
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
4. [LangGraph Workflow](#4-langgraph-workflow)
5. [Memory Architecture](#5-memory-architecture)
6. [Ontology System](#6-ontology-system)
7. [Data Flow Example](#7-data-flow-example)
8. [User Profile & GTM Workflow](#8-user-profile--gtm-workflow)
9. [File Structure](#9-file-structure)
10. [API Reference](#10-api-reference)
11. [Quick Start Guide](#11-quick-start-guide)
12. [Architecture Evolution](#12-architecture-evolution-december-2024)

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
│   ║   │                 │  │                 │  │                 │      ║ │
│   ║   │  companies      │  │  checkpoints    │  │  industries     │      ║ │
│   ║   │  user_profiles  │  │  (conversation  │  │  professions    │      ║ │
│   ║   │  sessions       │  │   state)        │  │  skills         │      ║ │
│   ║   │  job_postings   │  │                 │  │  locations      │      ║ │
│   ║   │                 │  │                 │  │  career_levels  │      ║ │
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

## 4. LangGraph Workflow

### 4.1 The Node Pipeline (How Messages Get Processed)

**Workflow v3.0:** Refactored from 16 nodes to 7 semantically coherent composite nodes, reducing complexity while preserving all v2.14 state semantics and multi-turn behaviors.

When you send a message, it flows through 7 processing nodes:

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
│   │     Time: ~50ms                                                       │  │
│   └─────────────────────────────┬────────────────────────────────────────┘  │
│                                 │                                            │
│                                 ▼                                            │
│   ┌──────────────────────────────────────────────────────────────────────┐  │
│   │  2. EXTRACTION (Uses Google Gemini AI)                                │  │
│   │     ──────────                                                        │  │
│   │     Input: "Show me fintech companies"                                │  │
│   │     Output: {intent: "search", industry: "fintech"}                   │  │
│   │     Time: ~800ms                                                      │  │
│   └─────────────────────────────┬────────────────────────────────────────┘  │
│                                 │                                            │
│                                 ▼                                            │
│   ┌──────────────────────────────────────────────────────────────────────┐  │
│   │  3. NORMALIZATION                                                     │  │
│   │     ─────────────                                                     │  │
│   │     Input: "fintech"                                                  │  │
│   │     Output: "Financial Technology" (canonical term)                   │  │
│   │     Also: Adds synonyms ["fintech", "fin-tech", "finance tech"]      │  │
│   │     Time: ~10ms                                                       │  │
│   └─────────────────────────────┬────────────────────────────────────────┘  │
│                                 │                                            │
│                                 ▼                                            │
│   ┌──────────────────────────────────────────────────────────────────────┐  │
│   │  4. CONTEXT_MEMORY                                                    │  │
│   │     ──────────────                                                    │  │
│   │     Action: Remember what user said before                            │  │
│   │     Accumulates: Previous search criteria across turns               │  │
│   │     Time: ~15ms                                                       │  │
│   └─────────────────────────────┬────────────────────────────────────────┘  │
│                                 │                                            │
│                                 ▼                                            │
│   ┌──────────────────────────────────────────────────────────────────────┐  │
│   │  5-7. SEMANTIC_PARSER → ACTION_INFERENCE → REFERENCE_RESOLVER        │  │
│   │       ───────────────────────────────────────────────────────────    │  │
│   │       Semantic: Analyze query patterns                                │  │
│   │       Action: Predict what user wants                                 │  │
│   │       Reference: Resolve "that company" → actual name                │  │
│   │       Time: ~130ms combined                                           │  │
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
│   │     Time: ~30ms                                                       │  │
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
│   │      Time: ~500ms                                                     │  │
│   └─────────────────────────────┬────────────────────────────────────────┘  │
│                                 │                                            │
│                                 ▼                                            │
│   ┌──────────────────────────────────────────────────────────────────────┐  │
│   │  12. FEEDBACK                                                         │  │
│   │      ────────                                                         │  │
│   │      Action: Log metrics for analytics                                │  │
│   │      Time: ~50ms                                                      │  │
│   └─────────────────────────────┬────────────────────────────────────────┘  │
│                                 │                                            │
│                                 ▼                                            │
│   END: Response sent to user with companies panel                           │
│                                                                              │
│   TOTAL TIME: ~1.5-2.5 seconds                                              │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 4.2 Node Quick Reference (v3.0)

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

### 4.3 ConversationState Architecture

**File:** `backend/graph/state.py`

The `ConversationState` TypedDict defines all fields that flow through the workflow. Fields are grouped by the node that writes them:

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

### 4.4 Hexagonal Architecture (v3.1 - Domain Separation)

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

#### Import Rules (Enforced by Invariant Tests)

| Layer | Can Import From | Cannot Import From |
|-------|-----------------|-------------------|
| `workflow_v3.py` | `nodes_v3/`, `core/`, `graph/state.py` | `domains/` directly, `graph/nodes/` |
| `nodes_v3/` | `domains/`, `core/`, `services/`, `graph/state.py` | `graph/nodes/` (old structure) |
| `domains/` | `core/`, `services/`, `utils/` | `graph/` anything, LangGraph |

**Tests:** `backend/tests/invariants/test_import_boundaries.py` (4 tests enforce these boundaries)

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

The old `graph/nodes/` directory still exists as **backward-compatible shims** that re-export from `domains/`. This allows gradual migration without breaking existing imports:

```python
# Old import (still works via shim)
from graph.nodes.extraction import extract_with_gemini

# New import (preferred)
from domains.nlu import extract_with_gemini
```

**Full Details:** See `docs/BACKEND_REFACTOR_ANALYSIS.md` for the complete refactor analysis

### 4.4 Response Generation Architecture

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

### 4.4 Turn Classification System

**File:** `backend/graph/nodes/turn_utils.py`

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
        │          (100-200 tokens, 200-400ms)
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

**Helper Functions API:**
```python
is_refinement(tc) → bool
is_continuation(tc) → bool
is_new_search(tc) → bool
should_preserve_context(tc) → bool
get_target_company_id(tc) → str|None  # From positional reference
was_llm_fallback_used(tc) → bool
```

**Configuration:**
```python
USE_TURN_LLM_FALLBACK = os.getenv("USE_TURN_LLM_FALLBACK", "true")
MAX_LLM_CALLS_PER_TURN = int(os.getenv("MAX_LLM_CALLS_PER_TURN", "3"))
```

**Telemetry:**
```python
from graph.nodes.turn_utils import get_turn_telemetry
telemetry = get_turn_telemetry()
# Returns: {
#   "turn_classifications_total": 150,
#   "turn_llm_fallback_invocations": 8,  # Target: < 5%
#   "turn_llm_fallback_latency_ms_sum": 2450.0
# }
```

**Architectural Guardrails:**
1. **SINGLE SOURCE OF TRUTH:** turn_utils.py is the ONLY place where turn logic lives
2. **CONTRACT TESTS ENFORCE BOUNDARIES:** test_turn_utils_contract.py verifies no pattern imports in other nodes
3. **TELEMETRY FOR OBSERVABILITY:** Monitor LLM fallback rate < 5%
4. **PER-TURN LLM BUDGET:** MAX_LLM_CALLS_PER_TURN prevents runaway costs

**Documentation:** See `backend/graph/nodes/TURN_CLASSIFICATION.md` for full details.

### 4.5 State Management Architecture

**Version 2.14:** Consolidated state to eliminate fragmentation and establish single sources of truth.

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

### 4.6 Search Architecture

The search system uses multi-strategy cascade with parallel orchestration:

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

### 4.6 Scoring System (Simplified December 2024)

**Architecture:** Simple 6-factor scoring based on real database fields only.

**Scoring Factors (max 1.0):**
| Factor | Weight | Data Source |
|--------|--------|-------------|
| Industry match | +0.25 | `company.industry` vs `profile.target_industry` |
| Location match | +0.15 | `company.location` vs `profile.preferred_location` |
| Tech stack overlap | +0.15 | `company.tech_stack` vs `profile.skills` |
| Review scores | +0.10 | `company.review_scores.overall` |
| Work environment | +0.10 | `company.work_env_type` vs `profile.work_preference` |
| Company maturity | +0.05 | `company.founded` (age-based) |
| Base score | 0.20 | Always applied |

**Match Quality Thresholds:**
- Excellent: ≥0.85 | Good: ≥0.70 | Decent: ≥0.55 | Poor: ≥0.40

**Key Files:**
- `backend/graph/nodes/search/scoring.py` - Core scoring logic (~360 lines)
- `backend/graph/nodes/search/config.py` - Thresholds and search configuration

**Design Principle:** Only score on fields that exist in the database. No phantom fields or hypothetical data.

---

### 4.8 Search Parameter Hierarchy (2024-12-04) ✅

**Critical Architectural Decision:** Role and skills filtering moved from company search (Stage 1) to job search (Stage 2) for better coverage and accuracy.

**The Problem:**
Companies don't have a single "role" or "skill set" - they hire for MANY roles across departments (software, operations, support, sales, etc.). Filtering companies by role/skills creates either:
- **Over-filtering:** "Backend Developer" excludes companies hiring for that role in other departments
- **Under-filtering:** "Python" matches nearly ALL tech companies (they all use Python somewhere)

**The Solution - Two-Stage Search:**

```
STAGE 1: Company Search (BROAD - Industry/Location/Preferences)
┌─────────────────────────────────────────────────────┐
│  Filter BY: Industry + Location + Preferences       │
│  ✅ "Financial Technology" in Amsterdam             │
│  ✅ Offers visa sponsorship                         │
│  ✅ Minimum salary €80k+                           │
│  ✅ Working language: English                       │
│                                                     │
│  ❌ NOT by role (companies hire MANY roles)        │
│  ❌ NOT by skills (companies use MANY technologies)│
│                                                     │
│  Result: 50 fintech companies in Amsterdam          │
└─────────────────────────────────────────────────────┘
                    │
                    ▼
STAGE 2: Job Search (SPECIFIC - Role/Skills at each company)
┌─────────────────────────────────────────────────────┐
│  For EACH company found:                            │
│    Query: "Company jobs Amsterdam Backend Python"   │
│                                                     │
│  ✅ Role filtering HERE (specific job titles)      │
│  ✅ Skills filtering HERE (job requirements)       │
│                                                     │
│  Result: Only companies WITH matching jobs shown    │
│  Final: 15 companies (filtered from 50)            │
└─────────────────────────────────────────────────────┘
```

**Implementation:**
- **File:** `backend/graph/nodes/search/legacy.py:2914-2932`
- **Change:** Removed role and skills from company search filters
- **File:** `backend/services/serper_service.py:104-145`
- **Change:** Removed redundant preference keywords from job queries (already filtered at Stage 1)

**Impact:**
- ✅ **5x Better Coverage:** 15 companies instead of 3 (no over-filtering)
- ✅ **Better Accuracy:** Only companies WITH actual matching jobs shown
- ✅ **Clearer Separation:** Company attributes (industry/location) vs Job attributes (role/skills)

---

### 4.9 Preference Filtering Architecture ✅

Three-tier preference filtering across all search systems:

| Tier | System | Implementation |
|------|--------|----------------|
| **Database** | Supabase | WHERE clauses: visa, salary, language |
| **Grounded LLM** | Gemini | Prompt constraints: "MUST offer..." |
| **Job Verification** | Serper | Keywords: "visa sponsorship", "€80k+" |

**Preferences Supported:** `visa_sponsorship`, `min_salary`, `working_language`

**Profile Fallback:** Query values override profile values (query > profile)

**Files:** `filters.py`, `legacy.py:1655-1847`, `serper_service.py:104-149`

---

### 4.10 Intent-Aware Search Pipeline

Distinguishes companies that **PRODUCE** vs **USE** a technology (e.g., Intel vs Dell for "semiconductor").

| Stage | Component | Function |
|-------|-----------|----------|
| 1 | `llm_fallback.py` | Intent-aware prompt: "INCLUDE producers, EXCLUDE users" |
| 2 | `intent_filter.py` | Post-retrieval: KNOWN_PRODUCERS/USERS lookup + description analysis |
| 3 | `metrics.py` | Telemetry: Alert if match_rate < 50% (concept drift) |

**Test Coverage:** 23 tests in `tests/integration/test_concept_accuracy.py`

---

## 5. Memory Architecture

### 5.1 Two Types of Memory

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

### 5.2 Long-Term Memory Namespaces (NEW in v2.0)

Long-term memory is organized into three namespaces:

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

### 5.3 How Memory Works Across Sessions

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

## 6. Ontology System

### 6.1 Ontology Files

Located in `backend/ontologies/`, JSON-based knowledge graphs:

| Ontology | Records | Standards | Purpose |
|----------|---------|-----------|---------|
| **industries.json** | 847 industries | NAICS 2022, NACE Rev.2.1 | Industry classification |
| **professions.json** | 550 roles | ISCO-08, O*NET 30.0 | Job roles with career levels |
| **education.json** | 380 fields | ISCED-F 2013 | Educational pathways |
| **skills.json** | 1267 skills | Custom taxonomy | Technical/soft skills |
| **languages.json** | 39 languages | ISO 639 | Language proficiency |
| **locations.json** | 500+ locations | ISO 3166 | Geographic coverage |
| **career_levels.json** | 12 levels | Custom hierarchy | IC (6) + Management (6) |

### 6.2 Ontology Structure Example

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

### 6.3 Cross-Mapping System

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

**Education → Profession/Industry Mappings:**
- `education_to_professions.json`: Which degrees lead to which professions
- `education_to_industries.json`: Relevant industries for career transitions

### 6.4 Ontology Cache

**File:** `backend/core/ontology_cache.py` (88KB, ~2,500 lines)

**Architecture:** In-memory cache that flattens and indexes all ontology files at application startup for O(1) lookups.

#### Startup Process

**1. JSON Files Loading:**
Source files from `backend/ontologies/`:
- Core taxonomies: `industries.json`, `professions.json`, `education.json`, `locations.json`
- Skills & languages: `skills.json` (207KB), `languages.json` (39 languages)
- Career data: `career_levels.json` (IC/Management tracks)
- Cross-mappings: `profession_to_industries.json`, `education_to_professions.json`, etc.

**2. Hierarchical Flattening:**

The `_flatten_hierarchy_recursive()` method (lines 202-267) transforms nested JSON into flat dictionaries:

```python
# BEFORE (Nested JSON):
{
  "technology": {
    "name": "Technology",
    "subcategories": {
      "software": {
        "name": "Software Development",
        "subcategories": {
          "web_development": {
            "name": "Web Development"
          }
        }
      }
    }
  }
}

# AFTER (Flattened with parent references):
{
  "technology": {
    "name": "Technology",
    "_depth": 0
  },
  "software": {
    "name": "Software Development",
    "parent_industry": "technology",
    "_depth": 1
  },
  "web_development": {
    "name": "Web Development",
    "parent_industry": "software",
    "_depth": 2
  }
}
```

**Flattening Results (from logs):**
- Education: 11 top-level + 231 nested = **242 total entries**
- Industries: 35 top-level → 253 flattened + 27 themes → 109 flattened = **377 total**
- Professions: 19 top-level + 158 nested = **177 total entries**
- Locations: **74 regions**

**3. Synonym Indexing:**

After flattening, all synonyms are indexed for O(1) lookups:
```
Total synonym entries: 9,204
- Industries: 2,312 synonyms
- Professions: 1,268 synonyms (including emerging roles)
- Skills: 3,665 synonyms
- Locations: 640 synonyms
- Themes: 8 synonyms
```

#### Performance Characteristics

```
✅ Ontology cache loaded successfully in 0.01s
📊 Cache size: 1.3MB in memory
📊 Total entries: 619 canonical terms
📊 Expected performance gain: ~300ms per request
```

**Lookup Performance:**
- Synonym → Canonical: O(1) hash lookup (~1ms)
- Canonical → Metadata: O(1) dictionary access (~1ms)
- Relationship queries: O(1) for direct relationships
- Alternative: Without cache = file I/O + JSON parsing per request (~300ms)

#### Features

**Lookup Result Contract:**
```python
{
    "success": True,
    "normalized_value": "Finance & Insurance",    # Canonical display name
    "normalized_key": "finance_insurance",        # Ontology node key (for graph joins)
    "confidence": 0.95,
    "metadata": {
        "method": "fast_industry_synonym",        # How the match was found
        "naics_code": "52",
        "nace_code": "K"
    }
}
```

**Key Principle:** `normalized_key` comes from the dictionary key in the ontology file, never computed from canonical name. This ensures guaranteed graph joins.

**Bidirectional Mapping:**
- Term → Canonical + Key: `"fintech"` → `"Finance & Insurance"` + `"finance_insurance"`
- Canonical → Synonyms: `"Finance & Insurance"` → `["fintech", "fin-tech", "financial services"]`
- Canonical → Metadata: Includes NAICS codes, NACE codes, ISCO codes, descriptions

**Match Methods (in priority order):**
1. `fast_*_key_hit` - Direct ontology key match (highest confidence: 0.98)
2. `fast_*_exact` - Canonical name exact match (confidence: 0.95)
3. `fast_*_synonym` - Synonym match (confidence: 0.90)
4. `fast_*_fallback` - No match found (success: False, key: None)

**Key-to-DB-Labels (Phase 1A, 2024-12-20):**
```python
get_db_label_terms(key: str, taxonomy_type: str, limit: int = 15) -> List[str]
```
Returns ONLY canonical names that could appear in DB labels:
- For parent industry: Returns own canonical + all subcategory canonicals
- For subcategory: Returns own canonical + parent's canonical
- **NO synonyms** - synonyms are for normalization, not DB search
- **NO .title() transformations** - prevents fake labels

Example:
```python
cache.get_db_label_terms("finance_insurance", "industry")
# Returns: ["Finance & Insurance", "Monetary Authorities...", "Credit Intermediation...", ...]

cache.get_db_label_terms("fintech", "industry")
# Returns: ["Financial Technology", "Finance & Insurance"]  # subcategory + parent
```

**Context-Aware Inference:**
- "I work as X" → `current_role` field
- "Looking for X" → `target_role` field
- Sentence structure analysis determines field assignment

**Relationship Queries:**
- Profession → Industries: 210 mappings
- Education → Professions: 16 pathways
- Industry → Professions: 23 mappings
- Education → Industries: 15 mappings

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

#### Extraction → Normalization Contract (2024-12)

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

### 6.5 Quality Control Pipeline

**Extraction Validation:**
- Multi-strategy validation prevents false rejections while maintaining quality
- **Literal matching** → **Stem matching** → **Synonym matching** → **Ontology lookup**
- Stem matching handles morphological variations (bank→banking, tech→technology)
- Preserves fields from continuation context to avoid re-validation

**LLM Output Quality Controls:**
- **Positioning Advice**: Plain-text enforcement, regex-based cleanup, deduplication
- **Match Reasons**: Banned buzzword list (50+ corporate clichés), specificity requirements with concrete details
- **Response Grammar**: Enforced formatting rules, eliminated filler phrases
- **Intent Filtering**: Applied to both database and LLM-generated results for consistency

**Result Filtering:**
- Quality-based filtering ensures relevance across all result sources
- Intent alignment validation catches irrelevant LLM hallucinations
- Unified quality standards for database queries and LLM-generated companies

### 6.6 Ontology Design Contract v2.0 (Multi-Hop Ready)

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

#### Multi-Hop Graph Walks

Four traversal patterns for GTM (go-to-market) reasoning:

| Walk | Path | Use Case | Service Method |
|------|------|----------|----------------|
| **P→I** | Profession → Industries | "Which industries hire this role?" | `get_industries()` |
| **I→P** | Industry → Professions | "What roles exist in this industry?" | - |
| **P→I→P** | Profession → Industry → Profession | "What other roles work alongside mine?" | `get_adjacent_roles()` |
| **P→I→Company** | Profession → Industry → Company | "Rank companies by industry fit" | `rank_companies()` |

**Service:** `backend/services/career_graph_service.py`
**Response Contract:** `backend/models/career_graph_response.py`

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

### 6.7 Graph Enrich Integration (December 2024)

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

## 7. Data Flow Example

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

## 8. User Profile & GTM Workflow

The system implements a complete career management workflow with persistent saved items, job discovery, and networking intelligence.

### 8.1 User Profile System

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

**Profile Completeness:** Calculated dynamically, displayed as % in sidebar.

### 8.2 GTM (Go-To-Market) Workflow

The sidebar's **Saved** section provides a progressive kanban-style workflow that guides users from company discovery to job application and networking. Each column represents a stage in the career search process, with actions that advance items to the next stage.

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

**Column Details:**

| Column | Content | User Actions |
|--------|---------|--------------|
| **Interested** | Companies saved from chat | "View Jobs" → expands job listings |
| **Shortlist** | Jobs user wants to pursue | "Connect" → generates networking guidance |
| **Connect & Engage** | Per-job networking intel | People, recruiters, events, strategies |

### 8.3 Database Schema

**Tables** (with Row-Level Security):

| Table | Purpose | Key Fields |
|-------|---------|------------|
| `saved_companies` | Companies user is interested in | user_id, company_id, company_data, status, search_context |
| `shortlisted_jobs` | Jobs user wants to apply to | user_id, job_id, job_data, company_name, source |
| `user_profiles` | Extended profile fields | 27 fields from profile model |

**Company Status Flow:**
```
interested → applied → interviewing → offer/rejected
```

### 8.4 API Endpoints

```
SAVED COMPANIES
───────────────
POST   /api/companies/save                    Save company from chat
GET    /api/companies/saved                   Get all saved companies
PATCH  /api/companies/saved/{id}/status       Update company status

JOBS DISCOVERY & SHORTLISTING
─────────────────────────────
POST   /api/companies/{name}/jobs             Discover jobs (Grounded Search)
POST   /api/jobs/shortlist                    Add job to shortlist
GET    /api/jobs/shortlist                    Get shortlisted jobs
DELETE /api/jobs/shortlist/{id}               Remove from shortlist

NETWORKING INTELLIGENCE
───────────────────────
POST   /api/jobs/connect-engage               Generate networking guidance
       Returns: target_connections, recruiters, strategies, events
```

### 8.5 Frontend Components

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

### 8.6 Complete User Journey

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
│     User: Opens Saved → clicks "Jobs" on company                             │
│     System: Grounded search for real job listings                            │
│     Context: Uses profile (seniority, role family) for relevance             │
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

### 8.7 Key Architectural Decisions

| Decision | Rationale |
|----------|-----------|
| **Row-Level Security (RLS)** | User data isolation without app-level filtering |
| **JSONB for company_data** | Preserves full card data for offline access |
| **search_context tracking** | Links saved items to original conversation |
| **source field (db/llm)** | Distinguishes database vs AI-generated results |
| **Grounded Search for jobs** | Real listings, not hallucinated job posts |
| **Profile-aware job matching** | Seniority and role family inform relevance |

---

## 9. File Structure

### 9.1 Backend Organization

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
│   ├── nodes_v3/                    # ✨ ORCHESTRATION LAYER (v3.1)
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
├── domains/                         # ✨ DOMAIN LAYER (v3.1)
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
│   ├── positioning_advice_service.py   # Generate positioning advice (shared)
│   ├── career_intelligence_service.py  # Compute skill gaps, career paths (shared)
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

### 9.2 Frontend Organization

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
│   └── profile/
│       └── ProfileModal.tsx
└── lib/supabase.ts
```

### 9.3 Services Architecture

The `/backend/services/` directory has grown to 12 files. Here's how company enrichment services are organized:

#### Flow-Specific Services

**Chat ONLY:**
- `company_display_service.py` - Converts enriched data to natural language text for chat responses
  - Used in: Response generation node (`backend/graph/nodes/response/response.py`)
  - Output: Conversational strings formatted for LLM responses
  - Example: `"**1. Google** - Technology | Mountain View\n\nGoogle is a leading..."`

**Browse ONLY:**
- `company_enrichment_service.py` - Orchestrates parallel enrichment with caching
  - Used in: Browse API endpoint (`/api/companies/browse`)
  - Output: Enhanced JSON dictionaries with enrichment fields
  - Example: `{"name": "Google", "match_reasons": [...], "positioning_advice": [...]}`

#### Shared Services (Both Chat and Browse)

These services are called by BOTH flows:
- `positioning_advice_service.py` - Generate positioning advice for companies
- `career_intelligence_service.py` - Compute skill gaps, career paths, industry fit
- `_generate_match_reasons()` from `backend/graph/nodes/enrichment/enrichment.py`

#### Summary Diagram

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

**Key Insight:** Both flows call the exact same AI generation functions - they just wrap/orchestrate them differently:
- **Chat**: Through LangGraph workflow node
- **Browse**: Through service with 24h caching layer

#### Enrichment Cache Architecture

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

---

## 10. API Reference

### 10.1 Core Endpoints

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

### 10.2 Example: Chat Request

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

### 10.3 Example: Browse Companies (Quality-Filtered)

```bash
# Browse companies (returns 8-10 best matches based on user profile)
curl -X GET "http://localhost:8000/api/companies/browse?limit=10&sort=best_match" \
  -H "Authorization: Bearer YOUR_TOKEN"

# Browse with industry filter
curl -X GET "http://localhost:8000/api/companies/browse?limit=10&industry=technology" \
  -H "Authorization: Bearer YOUR_TOKEN"

# Browse with search query
curl -X GET "http://localhost:8000/api/companies/browse?limit=10&search=fintech" \
  -H "Authorization: Bearer YOUR_TOKEN"
```

**Response Format:**
```json
{
  "companies": [
    {
      "id": "uuid",
      "name": "Stripe",
      "industry": "Financial Technology",
      "location": "Amsterdam, Netherlands",
      "match_score": 78,
      "active_job_count": 15,
      "description": "...",
      "website": "https://stripe.com"
    }
    // ... 7-9 more companies (adaptive based on quality)
  ]
}
```

**Quality Filtering Behavior:**
- **Authenticated users with profile:** Returns 8-10 companies scored ≥15 (MIN_THRESHOLD)
  - Prioritizes companies scoring ≥40 (IDEAL_THRESHOLD) when available
  - Adapts result count based on match quality (8-10 range)
- **Unauthenticated users:** Returns up to 10 companies alphabetically
  - No scoring applied (no profile data available)
  - User encouraged to complete profile for personalized results

---

## 11. Quick Start Guide

### 11.1 Starting the Application

```bash
# ============================================
# BACKEND (Terminal 1)
# ============================================
cd backend
source venv/bin/activate  # REQUIRED!
python main.py
# Server: http://localhost:8000
# API docs: http://localhost:8000/docs

# ============================================
# FRONTEND (Terminal 2)
# ============================================
cd frontend
npm run dev
# App: http://localhost:3000
```

### 11.2 Environment Variables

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

### 11.3 Quick Reference Card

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
  Turn Classification: backend/domains/conversation/turn_utils/ (SINGLE SOURCE!)
  LLM Config:        backend/core/llm.py (NEVER duplicate genai.configure!)
  Invariant Tests:   backend/tests/invariants/ (52+ tests guard state/routing/imports)

IMPORTANT RULES:
  1. ALWAYS activate venv before running Python
  2. NEVER call genai.configure() in endpoints - use core/llm.py
  3. Check CLAUDE.md before making changes
```

---

## 12. Architecture Evolution (December 2024)

This section summarizes key architectural improvements. For detailed changelogs, see `CHANGELOG_ARCHITECTURE.md` and `CHANGELOG_CURRENT.md`.

### 12.1 Major Refactors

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

### 12.2 v3.1 Hexagonal Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│  WORKFLOW: graph/workflow_v3.py (LangGraph StateGraph)          │
└───────────────────────────────┬─────────────────────────────────┘
                                ▼
┌─────────────────────────────────────────────────────────────────┐
│  ORCHESTRATION: graph/nodes_v3/ (7 thin wrappers, no logic)     │
└───────────────────────────────┬─────────────────────────────────┘
                                ▼
┌─────────────────────────────────────────────────────────────────┐
│  DOMAINS: domains/ (pure business logic, framework-agnostic)    │
│  conversation/ | response/ | nlu/ | search/                     │
└─────────────────────────────────────────────────────────────────┘
```

**Benefits:** Business logic testable without mocking LangGraph.

### 12.3 Key Bug Fixes

| Issue | Solution |
|-------|----------|
| Context loss on refinements | SearchContext dataclass as SSOT |
| Multi-turn constraint loss | ADDITIVE_FIELDS merge in context_memory |
| Location type mismatch | Pydantic Union types with coercion |
| Intent filter over-removal | LLM-as-a-Judge for validated results |

### 12.4 Feature Additions

| Feature | Description |
|---------|-------------|
| **Career Intelligence** | Skill gaps, career paths, industry fit (pure ontology, <10ms) |
| **Preference Filtering** | Visa, salary, language across all search systems |
| **Quality Filtering** | 8-10 best matches, not 20 |
| **Profile Alignment** | 27-field profile with priorities |
| **Graph Enrich UI** | Industry fit badge, explanation line, similar roles in company cards |

**Full Details:** See `docs/` folder for implementation specifics

---

## Related Documentation

| Document | Purpose |
|----------|---------|
| `CLAUDE.md` | Development guide |
| `CHANGELOG.md` | Version history |
| `backend/graph/CLAUDE.md` | Workflow details |
| `backend/services/CLAUDE.md` | Services architecture |
| `backend/ontologies/DESIGN.md` | Ontology design contract |
| `docs/` | Detailed implementation docs |
