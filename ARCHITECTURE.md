# Career Advisor Bot — System Architecture

**Version:** 8.7 | **Last Updated:** 2026-04-17 | **Status:** Production-Ready

---

## Quick Visual Summary

```
                         ┌─────────────┐
                         │    USER      │
                         └──────┬──────┘
                                │
                    ┌───────────▼───────────┐
                    │   Landing Page (/)     │
                    │   "Personalize" CTA    │
                    └───────────┬───────────┘
                                │
              ┌─────────────────┼─────────────────┐
              │                 │                 │
       ┌──────▼──────┐   ┌─────▼─────┐    ┌─────▼──────┐
       │ JOURNEY A   │   │ JOURNEY B │    │ JOURNEY C  │
       │ New user    │   │ Returning │    │ Returning  │
       │             │   │ complete  │    │ incomplete │
       └──────┬──────┘   └─────┬─────┘    └─────┬──────┘
              │                │                │
              ▼                ▼                ▼
   ┌──────────────────┐   ┌─────────┐   ┌─────────────────┐
   │ Signup (email)   │   │ Log in  │   │ Log in          │
   │        │         │   └────┬────┘   └────────┬────────┘
   │        ▼         │        │                 │
   │ Confirm email    │        ▼                 ▼
   │        │         │  ┌──────────┐     ┌────────────────┐
   │        ▼         │  │  GATE    │     │    GATE        │
   │ CV Upload        │  │  check   │     │    check FAIL  │
   │ (MANDATORY)      │  │  PASS    │     │                │
   │  → Gemini parse  │  │          │     │ target_role OR │
   │  → user_profiles │  │ target_  │     │ resume_skills  │
   │    (resume_*)    │  │ role +   │     │ missing        │
   │        │         │  │ resume_  │     │       │        │
   │        ▼         │  │ skills   │     │       ▼        │
   │ Voicebot Akira   │  │ present  │     │ /app/profile  │
   │ Path B           │  └────┬─────┘     │ ?incomplete    │
   │ (CV_PREFILL mode)│       │           │ =true          │
   │ → target_role,   │       │           │                │
   │   salary, prefs  │       │           │ Missing fields │
   │ → user_profiles  │       │           │ highlighted RED│
   │ → user_assess-   │       │           │                │
   │   ments (8 dims) │       │           │ User fills →   │
   │        │         │       │           └────────┬───────┘
   │ GATE:BYPASSED    │       │                    │
   │        │         │       │                    │
   └────────┼─────────┘       │                    │
            │                 │                    │
            └─────────────────┼────────────────────┘
                              ▼
                   ┌────────────────────┐
                   │  /app/matches      │
                   │  (Discover)        │
                   │                    │
                   │  Core Search A–J   │
                   └────────────────────┘

  MINIMUM FOR MATCHES: target_role + resume_skills (both non-empty)
  GATE BYPASS:         Journey A never sees the profile form —
                       CV parse + voicebot are assumed to have populated
                       both gate fields. User lands directly on Matches.
  FULL COMPLETENESS:   9 fields (resume_full_name, resume_email,
                       target_role, target_industry, target_location,
                       current_role, availability_to_start,
                       visa_sponsorship_required, working_language_pref)
```

```
┌──────────────────────────────────────────────────────────────────┐
│              FRONTEND  (Next.js 15 / React 19)                    │
│                                                                   │
│  Onboarding · Chat · Matches · Pipeline · Tracking · Profile     │
│  (Sentry error tracking · PostHog analytics)                      │
└──────────────────────────┬───────────────────────────────────────┘
                           │ REST + SSE
┌──────────────────────────▼───────────────────────────────────────┐
│              BACKEND  (FastAPI / Python)                           │
│                                                                   │
│  ┌───────────────────────────────────────────────────────────┐   │
│  │  Middleware: CORS → JWT Auth → Subscription → Sentry        │   │
│  │             → Rate Limit → SlowAPI → Size → Security Headers│   │
│  └─────────────────────────┬─────────────────────────────────┘   │
│                             ▼                                     │
│  ┌───────────────────────────────────────────────────────────┐   │
│  │  20 Route Files                                             │   │
│  │  /auth · /chat · /user · /resume · /companies · /jobs      │   │
│  │  /contacts · /engage · /email · /tracking · /portfolio     │   │
│  │  /application-materials · /billing · /schema · /admin      │   │
│  │  /unsubscribe · /livekit · /webhooks · /interactions        │   │
│  └─────────────────────────┬─────────────────────────────────┘   │
│                             ▼                                     │
│  ┌───────────────────────────────────────────────────────────┐   │
│  │  LangGraph Workflow (7 nodes)                               │   │
│  │  ingest → extract → route → search/filter/clarify           │   │
│  │  → generate_response → END                                  │   │
│  └─────────────────────────┬─────────────────────────────────┘   │
│                             ▼                                     │
│  ┌───────────────────────────────────────────────────────────┐   │
│  │  Services Layer (13 domains + 5 standalones)               │   │
│  │  conversation · search · tiering · intelligence             │   │
│  │  enrichment · extraction · filtering · contacts             │   │
│  │  engage · email · outreach · user · sync                    │   │
│  │  + standalones: hiring_signals · fact_sheet · resume_parser │   │
│  │                 resume_refresh · saved_companies_refresh    │   │
│  └─────────────────────────┬─────────────────────────────────┘   │
│                             ▼                                     │
│  ┌───────────────────────────────────────────────────────────┐   │
│  │  Core: Ontology Cache (15K+ synonyms)                       │   │
│  │        Knowledge Graph (P→I, E→P, S→P walks)                │   │
│  │        LLM (Gemini 2.5 Flash)                               │   │
│  │        Embeddings (MiniLM, non-retrieval only)              │   │
│  └─────────────────────────┬─────────────────────────────────┘   │
└─────────────────────────────┬────────────────────────────────────┘
                              │
       ┌──────────────────────┼──────────────────────┐
       ▼                      ▼                      ▼
┌────────────────┐  ┌──────────────────┐  ┌──────────────────┐
│  Supabase      │  │  LangGraph       │  │  JSON (13 files) │
│  (PostgreSQL)  │  │  checkpointer    │  │  (ontology)      │
│  26+ tables    │  │  Postgres (prod) │  │  industries      │
│  companies     │  │  → SQLite        │  │  professions     │
│  jobs          │  │  → Memory        │  │  skills          │
│  user_profiles │  │  (3-tier         │  │  + 5 cross-maps  │
│  + CRM tables  │  │   fallback)      │  │  + 5 more        │
│  + outreach    │  │                  │  │                  │
│  + analytics   │  │                  │  │                  │
└────────────────┘  └──────────────────┘  └──────────────────┘
       │
       │ Also queried by:
       ▼
┌──────────────────────────────────────────────────────────────┐
│                    EXTERNAL SERVICES                          │
│                                                              │
│  Apollo / Prospeo    Contact discovery (waterfall)           │
│  Resend              Transactional email + webhooks          │
│  PredictLeads        Company + job data (batch import)       │
│  LiveKit + OpenAI    Voice rooms + realtime voice model      │
│  Sentry              Error tracking (BE + FE)                │
│  PostHog             Product analytics (FE)                  │
└──────────────────────────────────────────────────────────────┘
```

---

## Table of Contents

0. [System Overview](#0-system-overview)
1. [Technology Stack](#1-technology-stack)
2. [System Layers](#2-system-layers)
    - 2.5 [Data Flow Hub](#25-data-flow-hub)
3. [LangGraph Workflow](#3-langgraph-workflow)
4. [Ontology & Graph System](#4-ontology--graph-system)
5. [Services Architecture](#5-services-architecture)
6. [API Surface](#6-api-surface)
7. [Frontend Architecture](#7-frontend-architecture)
8. [Tiering & Matching](#8-tiering--matching)
9. [Data Pipeline](#9-data-pipeline)
10. [User Journey](#10-user-journey)
11. [Middleware & Security Stack](#11-middleware--security-stack)
12. [Voice Agent System](#12-voice-agent-system)
13. [Observability Stack](#13-observability-stack)
14. [Directory Structure](#14-directory-structure)
15. [Hard Constraints](#15-hard-constraints)
16. [Architecture Evolution](#16-architecture-evolution)
    - 16.1 [M2a / M2b Roadmap](#161-m2a--m2b-roadmap)

---

## 0. System Overview

### What Trajectry Is

Trajectry is an AI-powered career discovery and outreach platform for
job seekers. A candidate uploads their CV and completes a short voice
interview with Akira (the voice agent); the system builds a structured
profile, matches them to companies and jobs ranked by fit, finds
hiring-team contacts, and helps them send personalized outreach and
track their pipeline.

The goal: *"never apply to a random job again."* Instead of mass-applying,
candidates work through a curated, tier-ranked set of companies where
they have the best odds, and contact hiring managers directly.

### Users

```
┌──────────────────────────────────────────────────────────────┐
│  PERSONA         PRIMARY USE CASE                             │
│  ───────         ──────────────────                            │
│  Candidate       Discover companies + jobs, build profile,    │
│                  reach out to hiring teams, track pipeline    │
│                                                               │
│  Employer        (Planned / M2b) Post roles, manage candidates│
│  (planned)       — sprint docs in docs/employer-sprints/      │
│                                                               │
│  Admin           Observe usage, manage users, view audit logs │
│                  via /admin dashboard                         │
└──────────────────────────────────────────────────────────────┘
```

### Core Capabilities

```
┌──────────────────────────────────────────────────────────────────────┐
│  1. Onboarding           CV upload (Gemini parse) + voice interview  │
│                          (Akira / LiveKit) populate 36-col profile + │
│                          8-dimension capability assessment           │
│                                                                       │
│  2. Company + Job Match  Unified core search pipeline (Blocks A–J,   │
│                          §8.5) over ~6.5K companies + ~414K jobs,    │
│                          ranked by 4-component composite into A/B/C  │
│                          tiers                                        │
│                                                                       │
│  3. Graph Ranking        Taxonomy-backed knowledge graph with 10K+   │
│                          synonyms (P→I, E→P, S→P walks) produces     │
│                          explainable match reasons                   │
│                                                                       │
│  4. Contact Discovery    Waterfall provider stack                    │
│                          (Apollo → Prospeo → LinkedIn fallback)      │
│                          finds hiring managers + recruiters          │
│                                                                       │
│  5. Outreach             LLM-generated personalized emails via       │
│                          Resend, with rate limiting, blacklist,      │
│                          suppression list, delivery webhooks          │
│                                                                       │
│  6. Pipeline Tracking    Kanban saved companies, shortlisted jobs,   │
│                          activity timeline, reminders                │
│                                                                       │
│  7. Conversational UI    LangGraph workflow handles multi-turn chat  │
│                          over the same search pipeline, with         │
│                          elliptical query resolution ("the second    │
│                          one", "filter for remote")                  │
└──────────────────────────────────────────────────────────────────────┘
```

### Non-Goals (Explicitly Out of Scope)

- No mass-apply / auto-apply / spray-and-pray job submissions
- No ATS / resume auto-submission to job boards
- No live job-board scraping (PredictLeads data is refreshed in batch)
- No peer-to-peer messaging between candidates
- No in-app payment processing — billing is subscription-only via an
  external payment provider (see `/api/billing` routes)

### How This Document Is Organized

§1–§2 describe the tech stack and layered architecture. §2.5 is the
data-flow hub showing how user input, external data, and responses
move through the system. §3–§9 go deep on individual subsystems
(workflow, ontology, services, APIs, frontend, tiering, data).
§10–§22 cover cross-cutting concerns (user journey, middleware, voice,
observability, directory structure, hard constraints, historical
decisions).

---

## 1. Technology Stack

```
┌────────────────────────────────────────────────────────────┐
│  LAYER           TECHNOLOGY           PURPOSE              │
│  ─────           ──────────           ───────              │
│  Frontend        Next.js 15           App Router + SSR     │
│                  React 19             UI components        │
│                  TypeScript           Type safety          │
│                  Tailwind CSS v4      Design system        │
│                                                            │
│  Backend         FastAPI              REST API + SSE       │
│                  Python 3.11+         Runtime (3.13 prod)  │
│                  LangGraph 1.0        Lib (workflow v3)    │
│                  Google Gemini 2.5    LLM (Flash)          │
│                                                            │
│  Data            Supabase (Postgres)  Companies, profiles  │
│                  LangGraph ckpt       Conversation state   │
│                    Postgres (prod)     via POSTGRES_      │
│                    → SQLite (dev+fb)   CHECKPOINT_URL     │
│                    → Memory (last)                          │
│                  JSON files (13)      Ontology taxonomies  │
│                                                            │
│  Auth            Supabase Auth        JWT + JWKS (RS256)   │
│                                                            │
│  Voice           LiveKit              Real-time voice      │
│                  OpenAI Realtime      Voice agent model    │
│                                                            │
│  Observability   Sentry               Error tracking       │
│                  PostHog              Product analytics    │
│                                                            │
│  External        Apollo               Contact discovery    │
│                  Prospeo              Contact fallback     │
│                  Resend               Transactional email  │
│                  PredictLeads         Company/job data     │
└────────────────────────────────────────────────────────────┘
```

---

## 2. System Layers

```
┌──────────────────────────────────────────────────────────────────────┐
│                         PRESENTATION LAYER                            │
│   Next.js 15 · React 19 · TypeScript · Tailwind CSS v4               │
│   Pages: Landing · Auth · Chat · Explore · Saved · Track · Profile   │
└───────────────────────────────┬──────────────────────────────────────┘
                                │ REST + SSE
┌───────────────────────────────▼──────────────────────────────────────┐
│                     MIDDLEWARE STACK (8 layers, request order)         │
│   CORS → JWT Auth (JWKS RS256) → Subscription Gating →                │
│   Error Handler (Sentry) → Global Rate Limit (200/min) →              │
│   SlowAPI (per-route limits) → Request Size (1MB) → Security Headers  │
└───────────────────────────────┬──────────────────────────────────────┘
                                │
┌───────────────────────────────▼──────────────────────────────────────┐
│                         API LAYER (FastAPI)                            │
│   20 route files · liveness + readiness probes                       │
│   /chat · /companies · /jobs · /contacts · /email · /resume          │
│   /application-materials · /billing · /portfolio · /tracking · ...   │
└───────────────────────────────┬──────────────────────────────────────┘
                                │
┌───────────────────────────────▼──────────────────────────────────────┐
│                      WORKFLOW LAYER (LangGraph)                        │
│   7 composite nodes · StateGraph (workflow v3) · conditional routing  │
│   Thin wrappers: read state → call service → write state              │
└───────────────────────────────┬──────────────────────────────────────┘
                                │
┌───────────────────────────────▼──────────────────────────────────────┐
│                      SERVICES LAYER (~36K LOC)                        │
│   Stateless · explicit inputs · typed returns · no state coupling     │
│                                                                       │
│   conversation/   search/    tiering/    intelligence/  enrichment/   │
│   extraction/     filtering/  contacts/   engage/       email/       │
│   outreach/       user/       sync/       + hiring_signals, resume   │
└───────────────────────────────┬──────────────────────────────────────┘
                                │
┌───────────────────────────────▼──────────────────────────────────────┐
│                         CORE + UTILS                                  │
│   ontology_cache · knowledge_graph · ontology_adapter · llm           │
│   search_context · embeddings · db_auth · enrichment_cache            │
│   field_coverage · metrics · routing_config                           │
└───────────────────────────────┬──────────────────────────────────────┘
                                │
┌───────────────────────────────▼──────────────────────────────────────┐
│                         DATA LAYER                                    │
│   Supabase (companies, jobs, profiles, saved, shortlisted)            │
│   LangGraph checkpointer (Postgres prod → SQLite → Memory fallback)    │
│   JSON (13 ontology files)                                            │
└──────────────────────────────────────────────────────────────────────┘
```

---

## 2.5 Data Flow Hub

Data moves through Trajectry along four paths. This section is a
single-glance summary — each arrow points to the detailed section that
covers the step.

### 2.5.1 Write Path: User Input → Database

```
┌──────────────────────────────────────────────────────────────────────┐
│  USER INPUT              BACKEND PROCESSING            DATABASE       │
│  ──────────              ──────────────────            ────────       │
│                                                                       │
│  CV Upload (PDF)    ──►  resume_parser (Gemini)   ──►  user_profiles  │
│                          §9.1b                         (resume_*)      │
│                                                                       │
│  Voicebot audio     ──►  LiveKit room             ──►  user_profiles  │
│  (LiveKit)               → Akira agent                 user_assessments│
│                          → extraction service          (8 dims)        │
│                          §9.1b, §12                                    │
│                                                                       │
│  ProfileModal       ──►  /api/user/profile        ──►  user_profiles  │
│  (manual edit)           PATCH                         (merged)        │
│                                                                       │
│  Chat message       ──►  /chat → LangGraph        ──►  Checkpointer   │
│                          workflow_v3 §3                (Postgres/SQLite│
│                                                         /Memory)       │
│                                                    ──► user_preferences│
│                                                                       │
│  Save company       ──►  /api/saved-companies     ──►  saved_companies│
│                          POST                          (kanban state)  │
│                                                                       │
│  Send email         ──►  /api/email/send          ──►  sent_emails    │
│                          → email_service §5           outreach_log     │
│                          → Resend API                  (audit trail)   │
└──────────────────────────────────────────────────────────────────────┘
```

Detail: §3 (LangGraph), §9.1b (CV + voicebot), §12 (voice agent),
§11 (auth middleware on every write).

### 2.5.2 Read Path: Database → User

```
┌──────────────────────────────────────────────────────────────────────┐
│  USER REQUEST           BACKEND LOOKUP             FRONTEND RENDER    │
│  ────────────           ──────────────             ───────────────    │
│                                                                       │
│  /app/matches      ──►  /api/browse/companies ──► OpportunityCard     │
│                         → core_search (§8.5)       grid + TierBadge   │
│                         → company_tiering          + match reasons    │
│                         → company_enrichment       §7.2               │
│                                                                       │
│  /app/pipeline     ──►  /api/saved-companies  ──► SavedCompaniesKanban│
│                         → Supabase query          + InlineJobCard     │
│                         → enrichment_cache §5.3    §7.2               │
│                                                                       │
│  /app/profile      ──►  /api/user/profile     ──► ProfileModal        │
│                         → user_profiles read      (Goal / Preferences │
│                                                    / Resume / Persona)│
│                                                                       │
│  Chat message      ──►  /chat → workflow      ──► MessageBubble + SSE │
│                         → SSE progress stream     TypingIndicator §7.5│
└──────────────────────────────────────────────────────────────────────┘
```

Detail: §6 (API surface), §7 (frontend components), §17 (full request
flow walkthrough).

### 2.5.3 Search Path: The Unified A–J Pipeline

Both `/chat` and `/browse` route into the same 10-block pipeline
defined in §8.5. At a glance:

```
  query + profile  ──►  A  Normalize
                        B  Profile Fallback Merge
                        C  Expand (ontology synonyms)
                        D  Retrieve (3 SQL strategies)
                        E  Post-Process
                        F  Graph Ranking (P→I walks)
                        G  Blacklist
                        H  Tiering + 4-component Scoring
                        I  Filter (hard + soft)
                        J  Limit + Return  ──►  ranked companies
```

Side inputs: ontology JSON (§4), user assessments (§9), enrichment
cache (§5.3), company_blacklist (§9.5). Detail: §8.5 (pipeline),
§17 (walkthrough).

### 2.5.4 External Data Ingestion (Offline / Batch)

```
┌──────────────────────────────────────────────────────────────────────┐
│  PredictLeads Excel    ──►  company-enrichment-tool  ──►  Supabase    │
│  (~6.5K companies,          (separate repo)               companies   │
│   ~414K jobs)                                             jobs        │
│                                                                       │
│                        ──►  backfill_ontology_keys   ──►  industry_key│
│                             (scripts/)                    skill_ids   │
│                                                           location_key│
└──────────────────────────────────────────────────────────────────────┘
```

No live PredictLeads API calls in the request path. Data is static
between batch refreshes. Detail: §9.1, §9.4.

---

## 3. LangGraph Workflow

### 3.1 Node Pipeline

```
                        ┌─────────────────────┐
                        │  ingest_and_prepare  │
                        │  (user ID, state)    │
                        └──────────┬──────────┘
                                   │
                    ┌──────────────▼──────────────┐
                    │   extract_and_normalize      │
                    │   (Gemini → ontology keys)   │
                    └──────────────┬──────────────┘
                                   │
                    ┌──────────────▼──────────────┐
                    │        decide_route          │
                    │   (95% deterministic, 5% LLM)│
                    └──┬───────┬───────┬───────┬──┘
                       │       │       │       │
              ┌────────▼──┐ ┌─▼─────┐ │  ┌────▼────────┐
              │  execute   │ │filter │ │  │  clarify    │
              │  _search   │ │_context│ │  │  _user      │
              │ (Supabase  │ │       │ │  │ (ask user)  │
              │  + Gemini) │ │       │ │  │             │
              └────────┬───┘ └──┬────┘ │  └────┬────────┘
                       │        │      │       │
                       └────────┴──────┴───────┘
                                   │
                    ┌──────────────▼──────────────┐
                    │     generate_response        │
                    │  (enrich + respond + log)    │
                    └──────────────┬──────────────┘
                                   │
                                  END
```

### 3.2 Node Reference

| # | Node | Purpose | LLM? |
|---|------|---------|------|
| 1 | `ingest_and_prepare` | Identify user, init turn state | No |
| 2 | `extract_and_normalize` | Extract intent/entities, canonicalize via ontology | Gemini |
| 3 | `decide_route` | Multi-factor routing decision | Rarely |
| 4 | `execute_search` | Multi-strategy company search cascade | Gemini (grounded) |
| 5 | `filter_context` | Apply filters to existing results | No |
| 6 | `clarify_user` | Generate clarification questions | Gemini |
| 7 | `generate_response` | Enrich results, generate NL response | Gemini |

### 3.3 Routing Paths

```
decide_route ──► SEARCH   (new search with criteria)     → execute_search
             ──► FILTER   (refine existing results)      → filter_context
             ──► CLARIFY  (missing required info)        → clarify_user
             ──► RESPOND  (greeting, info query, etc.)   → generate_response
```

### 3.4 Search Cascade (3 SQL Strategies)

```
Strategy 1: text_search  (weight 1.0, 5s timeout)
    │  Ontology-translated categories + O*NET codes → SQL query
    │  (< limit results?)
    ▼
Strategy 2: exact_match  (weight 0.9, 5s timeout)
    │  Same SQL, stricter — requires job-backed companies
    │  (< limit results?)
    ▼
Strategy 3: fuzzy_match  (weight 0.7, 7s timeout)
    │  LLM generates synonym variations → translate → SQL
    │  (< MIN_DB_RESULTS_BEFORE_LLM_FALLBACK?)
    ▼
LLM Fallback: Gemini grounded search (only if < 2 DB results)

All strategies query Supabase via SQL. No vector/semantic search.
Sequential execution with early termination once limit reached.
```

---

## 4. Ontology & Graph System

### 4.1 Taxonomy Files (13 files)

```
┌──────────────────────────────────────────────────────────────────┐
│                    PRIMARY TAXONOMIES (7 files)                    │
├──────────────────────────────────────────────────────────────────┤
│  industries.json      258 entries   NAICS 2022, NACE Rev.2.1    │
│  professions.json     586 entries   ISCO-08, O*NET 30.0         │
│  education.json       248 entries   ISCED-F 2013                │
│  skills.json          1,248 skills  Custom taxonomy              │
│  languages.json       69 langs      ISO 639                      │
│  locations.json       299 places    ISO 3166                     │
│  career_levels.json   12 levels     IC (6) + Management (6)     │
├──────────────────────────────────────────────────────────────────┤
│                   CROSS-DOMAIN MAPPINGS (5 files)                 │
├──────────────────────────────────────────────────────────────────┤
│  profession_to_industries.json     P → I    2,798 edges           │
│  industry_to_professions.json      I → P    reverse index        │
│  education_to_professions.json     E → P    education paths      │
│  education_to_industries.json      E → I    education paths      │
│  skill_profession_mappings.json    S → P    skill associations   │
├──────────────────────────────────────────────────────────────────┤
│  backfill_report.json              Ingestion diagnostics         │
├──────────────────────────────────────────────────────────────────┤
│  TOTAL SYNONYM LOOKUPS: ~15,000+                                 │
└──────────────────────────────────────────────────────────────────┘
```

### 4.2 Graph Walks

```
┌─────────────────────────────────────────────────────────────────────────┐
│                        ONTOLOGY GRAPH WALKS                              │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│  P → I          Profession → Industries                                  │
│                 "Which industries hire this role?"                        │
│                                                                          │
│  I → P          Industry → Professions                                   │
│                 "What roles exist in this industry?"                      │
│                                                                          │
│  P → I → P      Profession → Industry → Profession                      │
│                 "What adjacent roles work alongside mine?"                │
│                                                                          │
│  P → I → Co     Profession → Industry → Company                         │
│                 Graph ranking: score companies by industry fit            │
│                                                                          │
│  E → P          Education → Professions                                  │
│                 "What can I do with this degree?"                         │
│                                                                          │
│  E → I          Education → Industries                                   │
│                 "Which industries value this education?"                  │
│                                                                          │
│  E → P → I      Education → Profession → Industry → Company             │
│                 "Why this works" explanations for company matches         │
│                                                                          │
│  S → P          Skills → Professions                                     │
│                 "What roles use these skills?"                            │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

### 4.3 Extraction → Normalization Pipeline

```
User: "Show me fintech companies"
              │
              ▼
┌─────────────────────────────┐
│  EXTRACTION (Gemini)        │
│  raw: "fintech"             │
└──────────────┬──────────────┘
               │
               ▼
┌─────────────────────────────┐
│  NORMALIZATION (Ontology)   │
│  canonical: "Finance"       │
│  key: "finance_insurance"   │
└──────────────┬──────────────┘
               │
               ▼
  Graph service uses keys for joins
  (never string matching)
```

### 4.4 Runtime Ontology Paths

```
┌──────────────────────────────────────────────────────────────────────────┐
│                    TWO-PATH ONTOLOGY ARCHITECTURE                         │
├──────────────────────────────────────────────────────────────────────────┤
│                                                                           │
│  PATH 1: OntologyCache  (core/ontology_cache.py, ~3350 LOC)             │
│  ─────────────────────                                                    │
│  Structure:  7 type-specific synonym maps → unified _synonym_to_canonical │
│  Lookup:     O(1) hash map, 15,000+ synonym entries                      │
│  Purpose:    Normalization — raw user terms → canonical ontology keys     │
│  Startup:    Loads 12 JSON files, builds reverse indexes (S→P, E→P, E→I) │
│  Fallback:   Embeddings semantic match (threshold 0.70) on hash miss     │
│  Entry:      lookup_term() — single source of truth for normalization    │
│                                                                           │
│  PATH 2: KnowledgeGraph  (core/knowledge_graph.py, ~1740 LOC)           │
│  ──────────────────────                                                   │
│  Structure:  9 NodeTypes, 24 EdgeTypes, weighted directed edges          │
│  Traversal:  get_neighbors(), get_edges_between(), export_subgraph()     │
│  Purpose:    Ranking + intelligence — P→I employment shares, career paths│
│  Built:      build_knowledge_graph() from OntologyCache data (read-only) │
│  Dynamic:    inject_person_node() / inject_job_node() at request time    │
│                                                                           │
│  BRIDGE: OntologyTranslator  (services/search/ontology_translator.py)    │
│  ──────────────────────────                                               │
│  238 LinkedIn → ontology industry key mappings                           │
│  17 profession → O*NET family prefix mappings                            │
│  28 ontology industry key → PredictLeads category mappings               │
│  Purpose:    Translate DB labels to ontology keys for SQL queries        │
│                                                                           │
│  ┌───────────────┐    build_knowledge_graph()   ┌──────────────────┐    │
│  │ OntologyCache  │ ──────────────────────────► │ KnowledgeGraph    │    │
│  │ (normalize)    │                              │ (rank + explain)  │    │
│  └───────┬────────┘                              └────────┬─────────┘    │
│          │                                                │              │
│          ▼                                                ▼              │
│  extract_and_normalize                          graph_ranking_service    │
│  core_search (strategy translation)             career_intelligence     │
│  filter_service                                 education_mappings      │
│                                                                           │
│  ┌────────────────────┐                                                  │
│  │ OntologyTranslator  │ ◄── used by search strategies to convert       │
│  │ (bridge)            │     ontology keys → SQL-compatible values       │
│  └────────────────────┘                                                  │
│                                                                           │
└──────────────────────────────────────────────────────────────────────────┘
```

### 4.5 Embeddings (Non-Retrieval)

```
┌──────────────────────────────────────────────────────────────────────────┐
│  Model: all-MiniLM-L6-v2 (SentenceTransformer) + TF-IDF fallback       │
│  ⚠️  SEMANTIC_FALLBACK_ENABLED = False — disabled 2026-04-16 due to     │
│  production timeouts (batch inference ran 10+ min per request). Pre-   │
│  compute offline + store in pgvector before re-enabling.               │
│  Cache: LRU, 24h TTL, max 1000 entries                                  │
│  Singleton: get_embedding_generator()                                    │
├──────────────────────────────────────────────────────────────────────────┤
│                                                                           │
│  WHERE EMBEDDINGS FIRE (3 places — none are search retrieval):           │
│                                                                           │
│  1. Ontology fallback  (core/ontology_cache.py)                          │
│     When: exact synonym hash miss in lookup_term()                       │
│     What: cosine similarity against known terms, threshold 0.70          │
│     Why:  typo correction ("fintec" → "fintech")                         │
│                                                                           │
│  2. Reference resolution  (graph/components/reference_resolver/)         │
│     When: multi-turn chat, user says "those companies" or "the 2nd one" │
│     What: embed current utterance vs prior result descriptions           │
│     Why:  resolve anaphora to specific prior results                     │
│                                                                           │
│  3. Extraction dimensions  (graph/components/extraction/)                │
│     When: /chat extraction parses structured entities from user input    │
│     What: feature vectors for dimension classification                   │
│     Why:  help structured extraction when pattern matching is ambiguous  │
│                                                                           │
│  NOT used in search retrieval. All 3 search strategies are SQL-based.   │
│                                                                           │
└──────────────────────────────────────────────────────────────────────────┘
```

---

## 5. Services Architecture

### 5.1 Service Domains

```
┌──────────────────────────────────────────────────────────────────────────┐
│                       SERVICES LAYER (13 domains)                         │
├──────────────────────────────────────────────────────────────────────────┤
│                                                                           │
│  CONVERSATION (10 services)                                               │
│  ├── turn_classification     95% deterministic, 5% LLM fallback         │
│  ├── routing                 hybrid routing decisions                    │
│  ├── context_memory          conversation memory management              │
│  ├── response                response orchestration                      │
│  ├── action_inference        infer user's intended action                │
│  ├── reference_resolution    resolve "the second one" → index           │
│  ├── semantic_analysis       semantic parsing of user messages           │
│  ├── preference_extractor    extract preferences from conversation       │
│  ├── preference_store        persist extracted preferences               │
│  └── session_summarizer      summarize conversation sessions             │
│                                                                           │
│  SEARCH (7 services)                                                      │
│  ├── core_search             unified search pipeline (/chat + /browse)   │
│  ├── job_matching            point-based job scoring                      │
│  ├── filter_service          hard/soft filter application                │
│  ├── industry_expansion      ontology-based industry broadening          │
│  ├── ontology_translator     DB labels → ontology keys for SQL           │
│  ├── industry_resolver       DB-backed + fuzzy industry resolution       │
│  └── apply_now_contract      apply-now eligibility contract              │
│                                                                           │
│  INTELLIGENCE (8 services)                                                │
│  ├── career_graph            P→I, I→P, E→P, E→I, S→P graph walks        │
│  ├── graph_ranking           score companies via graph traversal         │
│  ├── career_intelligence     skill gaps, career paths, industry fit      │
│  ├── education_mappings      E→P, E→I education-based explanations       │
│  ├── positioning_advice      company-specific positioning tips (LLM)     │
│  ├── profession_suggest      suggest related professions                 │
│  ├── graph_insights          graph-derived insights                      │
│  └── labor_market_research   labor market research analysis              │
│                                                                           │
│  TIERING (3 services)                                                     │
│  ├── company_tiering         A/B/C tier + 4-component composite scoring  │
│  ├── company_validation      validate company identity invariants        │
│  └── apply_now_scoring       4-weight composite scoring (0-100)          │
│                                                                           │
│  ENRICHMENT (4 services)                                                  │
│  ├── company_enrichment      parallel LLM enrichment with caching        │
│  ├── company_display         format companies for frontend               │
│  ├── explainability          human-readable match explanations           │
│  └── skill_extractor         extract skills from job descriptions        │
│                                                                           │
│  EXTRACTION (3 services)                                                  │
│  ├── extraction              Gemini entity extraction                    │
│  ├── normalization           ontology-based canonicalization             │
│  └── query_rewrite           elliptical query expansion (multi-turn)     │
│                                                                           │
│  FILTERING (4 services)                                                   │
│  ├── fact_filter             binary include/exclude                      │
│  ├── location_filter         location-based filtering                    │
│  ├── language_filter         language-based filtering                    │
│  └── constants + models      filter config and types                     │
│                                                                           │
│  CONTACTS (7 services)                                                    │
│  ├── contact_service         orchestrator with waterfall logic           │
│  ├── apollo_provider         primary contact provider                    │
│  ├── prospeo_provider        fallback contact provider                   │
│  ├── linkedin_fallback       LinkedIn search URL generation              │
│  ├── contact_inference       infer relevant contacts from signals        │
│  ├── job_signals             extract hiring signals from descriptions    │
│  └── base_provider + protocol  provider abstraction                      │
│                                                                           │
│  ENGAGE (5 services)                                                      │
│  ├── email_draft             personalized outreach email generation (LLM)│
│  ├── draft_context           build context for email drafts              │
│  ├── prompt_templates        email generation templates                  │
│  ├── cover_letter_service    tailored cover letter generation (LLM)      │
│  └── tailored_resume_service tailored resume generation (LLM)            │
│                                                                           │
│  EMAIL (3 services)                                                       │
│  ├── email_service           send emails via Resend                      │
│  ├── webhook_service         handle Resend delivery webhooks             │
│  └── constants + models      email config and types                      │
│                                                                           │
│  OUTREACH (1 service)                                                     │
│  └── outreach_limiter        rate limiting + blacklist enforcement        │
│                                                                           │
│  USER (5 services)                                                        │
│  ├── browse                  profile-driven company browsing             │
│  ├── portfolio               portfolio generation (LLM)                  │
│  ├── user_service            user management                             │
│  ├── stripe_billing_service  Stripe checkout + subscription management   │
│  └── subscription_service    plan limits + gating enforcement            │
│                                                                           │
│  STANDALONE (5 files in services/ + sync/ subdomain)                      │
│  ├── hiring_signals_service    per-company hiring metrics (11 signals)   │
│  ├── resume_parser             CV → structured profile (Gemini)          │
│  ├── resume_refresh            refresh stale resume data                 │
│  ├── fact_sheet_service        company fact sheet generation             │
│  ├── saved_companies_refresh   refresh enrichment on saved companies     │
│  └── sync/cleanup_service      data cleanup tasks                        │
│                                                                           │
└──────────────────────────────────────────────────────────────────────────┘
```

### 5.2 Service Dependency Graph

```
┌──────────────────────────────────────────────────────────────────────┐
│                    SERVICE DEPENDENCIES                                │
├──────────────────────────────────────────────────────────────────────┤
│                                                                       │
│  core_search                                                          │
│  ├──► ontology_translator  (DB labels → ontology keys)               │
│  ├──► industry_expansion   (ontology parent → child)                 │
│  ├──► industry_resolver    (DB-backed + fuzzy resolution)            │
│  ├──► search_engine        (3 SQL strategies → Supabase)             │
│  ├──► company_tiering      (A/B/C classification)                    │
│  ├──► graph_ranking        (P→I edge weights)                        │
│  └──► company_blacklist    (step 3.7 exclusion)                      │
│                                                                       │
│  company_tiering                                                      │
│  ├──► job_matching         (point-based job scoring)                 │
│  └──► apply_now_scoring    (4-weight composite, 0-100)               │
│                                                                       │
│  company_enrichment                                                   │
│  ├──► positioning_advice   (LLM)                                     │
│  ├──► career_intelligence  (ontology)                                │
│  ├──► explainability       (match reasons)                           │
│  └──► enrichment_cache     (24h TTL)                                 │
│                                                                       │
│  graph_ranking                                                        │
│  └──► career_graph         (P→I, E→I, S→P walks)                    │
│       └──► ontology JSON   (13 files, read-only)                     │
│                                                                       │
│  contact_service                                                      │
│  ├──► apollo_provider      (primary)                                 │
│  ├──► prospeo_provider     (fallback)                                │
│  └──► linkedin_fallback    (last resort)                             │
│                                                                       │
│  email_service                                                        │
│  ├──► suppression_list     (pre-send check)                          │
│  ├──► outreach_limiter     (rate limit + blacklist)                  │
│  └──► Resend API           (delivery)                                │
│                                                                       │
│  email_draft                                                          │
│  ├──► draft_context        (company + profile data)                  │
│  └──► LLM (Gemini)        (personalization)                          │
│                                                                       │
│  hiring_signals_service    (standalone, no dependencies)              │
│  └──► Supabase             (jobs + companies tables, read-only)      │
│                                                                       │
└──────────────────────────────────────────────────────────────────────┘
```

### 5.3 Enrichment Cache

```
┌───────────────────────────────────────────────────┐
│  Key:   user_id : company_id : profile_hash       │
│  TTL:   24 hours                                   │
│  Hash:  MD5(skills, current_role, target_role...)  │
│  Hit:   <10ms                                      │
│  Miss:  500-800ms (LLM call)                       │
│  Auto-invalidates when profile changes             │
└───────────────────────────────────────────────────┘
```

---

## 6. API Surface

### 6.1 Health & Readiness Probes

```
GET  /health   →  DB connectivity check (queries user_profiles, 3s timeout, 503 on failure)
GET  /ready    →  Readiness (checks Supabase + Gemini + optionally LiveKit; 503 if down)
```

### 6.2 Route Files (20)

```
┌──────────────────────────────────────────────────────────────────────────┐
│                          API ROUTES (20 files)                             │
├──────────────────────────────────────────────────────────────────────────┤
│                                                                           │
│  core_routes.py                                                           │
│  ├── GET    /                          API root + status                  │
│  ├── GET    /health                    liveness probe                    │
│  └── GET    /ready                     readiness probe (Supabase+Gemini) │
│                                                                           │
│  auth_routes.py                                                           │
│  ├── POST   /auth/session              exchange JWT → httpOnly cookie    │
│  ├── DELETE /auth/session              logout (clear cookie)             │
│  └── GET    /auth/session/verify       verify current session            │
│                                                                           │
│  chat_routes.py                                                           │
│  ├── POST   /chat/initialize           init or resume conversation       │
│  ├── POST   /chat                      process message through workflow  │
│  ├── GET    /chat/progress/{id}        SSE workflow progress stream      │
│  ├── GET    /conversation/{id}         get conversation history          │
│  └── DELETE /conversation/{id}         clear conversation                │
│                                                                           │
│  companies_routes.py                                                      │
│  ├── POST   /api/companies/save        save company to kanban            │
│  ├── GET    /api/companies/saved       get saved companies               │
│  ├── GET    /api/companies/browse      profile-driven browsing           │
│  ├── GET    /api/companies/matches     curated profile matches           │
│  ├── PATCH  /api/companies/saved/{id}/status   update status             │
│  ├── DELETE /api/companies/saved/remove         unsave company           │
│  └── POST   /api/companies/{name}/jobs          get company jobs         │
│                                                                           │
│  jobs_routes.py                                                           │
│  ├── POST   /api/jobs/shortlist        add job to shortlist              │
│  ├── GET    /api/jobs/shortlist        get shortlisted jobs              │
│  ├── DELETE /api/jobs/shortlist/{id}   remove from shortlist             │
│  ├── DELETE /api/jobs/shortlist        bulk delete                       │
│  ├── POST   /api/jobs/connect-engage   networking guidance               │
│  └── POST   /api/jobs/track-intent     track apply/connect intent        │
│                                                                           │
│  user_routes.py                                                           │
│  ├── GET    /user/profile              get authenticated user's profile  │
│  ├── PUT    /user/profile              update profile                    │
│  ├── GET    /user/profile-completeness profile completeness score        │
│  ├── GET    /user/public-profile       public profile view               │
│  ├── GET    /user/role                 get user role                     │
│  ├── GET    /user/conversations        list user conversations           │
│  ├── DELETE /user/delete-all-data      GDPR delete all user data         │
│  ├── GET    /user/data-summary         GDPR data summary                 │
│  ├── PUT    /user/persona              update persona                    │
│  └── GET    /user/persona              get persona                       │
│                                                                           │
│  resume_routes.py                                                         │
│  ├── POST   /user/upload-resume        parse CV (PDF/DOCX) via Gemini   │
│  └── POST   /user/apply-resume-merge   apply parsed CV to profile       │
│                                                                           │
│  contacts_routes.py                                                       │
│  ├── GET    /api/companies/{id}/contacts       contacts by company ID    │
│  ├── GET    /api/companies/by-name/{n}/contacts  contacts by name        │
│  ├── POST   /api/contacts/seed                 seed test contacts        │
│  └── GET    /api/contacts/linkedin-search      LinkedIn search URLs      │
│                                                                           │
│  engage_routes.py                                                         │
│  ├── POST   /api/engage/email-draft    generate outreach email           │
│  └── GET    /api/engage/health         health check                      │
│                                                                           │
│  email_routes.py                                                          │
│  ├── POST   /api/emails/send           send email via Resend             │
│  ├── GET    /api/emails/sent           get sent emails                   │
│  └── GET    /api/emails/status         email service status              │
│                                                                           │
│  email_webhooks.py                                                        │
│  ├── POST   /webhooks/resend           Resend delivery webhook           │
│  └── GET    /webhooks/resend/health    webhook health                    │
│                                                                           │
│  tracking_routes.py                                                       │
│  ├── GET    /api/tracking/activities    list activities                   │
│  ├── POST   /api/tracking/activities    create activity                  │
│  ├── GET    /api/tracking/reminders     list reminders                   │
│  ├── POST   /api/tracking/reminders     create reminder                  │
│  ├── PATCH  /api/tracking/reminders/{id}    update reminder              │
│  ├── DELETE /api/tracking/reminders/{id}    delete reminder              │
│  ├── POST   /api/tracking/reminders/{id}/complete   mark complete        │
│  ├── POST   /api/tracking/reminders/{id}/snooze     snooze reminder      │
│  └── GET    /api/tracking/summary       tracking dashboard summary       │
│                                                                           │
│  portfolio_routes.py                                                      │
│  ├── POST   /portfolio/generate         generate portfolio               │
│  ├── POST   /portfolio/regenerate       regenerate (skip cache)          │
│  ├── GET    /portfolio/field-mappings   portfolio field mappings          │
│  └── GET    /portfolio/preview/{user_id}  preview portfolio              │
│                                                                           │
│  user_interactions_routes.py                                              │
│  ├── POST   /interactions/feedback      submit feedback                  │
│  ├── GET    /interactions/feedback/history   feedback history             │
│  ├── POST   /interactions/bookmarks     create bookmark                  │
│  ├── GET    /interactions/bookmarks     list bookmarks                   │
│  ├── PUT    /interactions/bookmarks/{id}   update bookmark               │
│  ├── DELETE /interactions/bookmarks/{id}   delete bookmark               │
│  └── POST   /interactions/reports       submit report                    │
│                                                                           │
│  livekit_routes.py                                                        │
│  ├── POST   /livekit/token              generate LiveKit room token      │
│  └── GET    /livekit/health             LiveKit health check             │
│                                                                           │
│  schema_routes.py                                                         │
│  ├── GET    /api/schema/industries      list all normalized industries   │
│  └── POST   /api/schema/normalize       normalize an industry term       │
│                                                                           │
│  unsubscribe_routes.py                                                    │
│  └── GET    /api/unsubscribe            email unsubscribe (public)       │
│                                                                           │
│  application_materials_routes.py                                          │
│  ├── POST   /api/application-materials/cover-letter  tailored CL         │
│  └── POST   /api/application-materials/resume        tailored resume     │
│                                                                           │
│  billing_routes.py                                                        │
│  ├── GET    /api/billing/status         current subscription status      │
│  ├── POST   /api/billing/checkout       create checkout session          │
│  ├── POST   /api/billing/portal         open customer portal             │
│  └── POST   /api/billing/webhook        payment provider webhook         │
│                                                                           │
│  admin_routes.py  (12 endpoints across /admin, /test, /metrics, /debug)  │
│  ├── GET    /admin/migration-status     DB migration status              │
│  ├── GET    /admin/deprecation-report   deprecated field report          │
│  ├── POST   /admin/set-role             set user role                    │
│  ├── GET    /admin/users                list all users                   │
│  ├── GET    /admin/audit-logs           audit log viewer                 │
│  ├── GET    /admin/analytics            admin analytics                  │
│  ├── GET    /test/db-connection         DB connection test               │
│  ├── GET    /metrics/search             search metrics                   │
│  ├── POST   /metrics/search/reset       reset search metrics             │
│  ├── GET    /metrics/fallback           fallback metrics                 │
│  ├── POST   /metrics/fallback/mode/{m}  set fallback mode                │
│  └── GET    /debug/context/{thread_id}  debug conversation context       │
│                                                                           │
└──────────────────────────────────────────────────────────────────────────┘
```

---

## 7. Frontend Architecture

### 7.1 Pages & Routing

```
┌──────────────────────────────────────────────────────────┐
│  ROUTE                   PAGE                             │
│  ─────                   ────                             │
│  /                       Landing page + LandingLayout     │
│  /?auth=login            Landing + LoginModal overlay     │
│  /?auth=signup           Landing + SignupModal overlay    │
│  /about                  About page                       │
│                                                           │
│  /app                    App shell (→ profile or chat)    │
│  /app/chat               Chat interface                   │
│  /app/matches            Discover/browse matches          │
│  /app/pipeline           Saved companies kanban           │
│  /app/tracking           Activity & reminders             │
│  /app/profile            Profile editor                   │
│  /app/settings           Settings                         │
│  /app/help               Help                             │
│  /app/language           Language selector                 │
│  /app/onboarding         Voice onboarding (Akira)         │
│                                                           │
│  /auth/login             Login (legacy, simplified)       │
│  /auth/signup            Signup (legacy, simplified)      │
│                                                           │
│  /admin                  Admin dashboard                  │
│  /admin/users            User management                  │
│  /admin/audit-logs       Audit log viewer                 │
└──────────────────────────────────────────────────────────┘

Auth modals overlay on landing page instead of separate pages.
/app/* routes share AppLayout with fixed sidebar + main content.
```

### 7.1b Component Directory Inventory

```
┌──────────────────────────────────────────────────────────────────────┐
│  frontend/components/ (16 directories)                                │
│                                                                       │
│  analytics/      PostHog event wrappers, funnel tracking              │
│  auth/           LoginModal, SignupModal, protected-route helpers     │
│  chat/           ChatInterface, MessageBubble, ChatInput, ActionBar   │
│  contacts/       ContactCard, SuggestedContacts, contact UI           │
│  dashboard/      Admin dashboard panels                               │
│  engage/         EmailDraftPanel, outreach composition UI             │
│  landing/        LandingLayout, Hero, footer, marketing sections      │
│  opportunities/  OpportunityCard, TierBadge, OpportunityDetails       │
│  portfolio/      Portfolio generation UI (LLM-authored)               │
│  profile/        ProfileModal tabs (Goal, Preferences, Resume,        │
│                  Your Persona, Private notes), ResumeTab              │
│  providers/      SettingsProvider, ToastProvider, PostHogProvider     │
│  settings/       Settings modal, toggles, preference forms            │
│  sidebar/        Sidebar (fixed 80px), AccountDropdown                │
│  tracking/       TrackingModal, ActivityTimeline, ReminderWidget      │
│  ui/             Shared primitives (Spinner, Toast, buttons)          │
│  voice/          AkiraOnboarding, LiveKit connection, mic controls    │
└──────────────────────────────────────────────────────────────────────┘
```

### 7.2 Component Hierarchy

```
app/layout.tsx
└── Providers: SettingsProvider, ToastProvider, PostHogProvider
     │
     ├── / (Landing — LandingLayout)
     │   ├── LandingLayout (header + footer + auth modals)
     │   │   ├── LoginModal (overlay, triggered by ?auth=login)
     │   │   └── SignupModal (overlay, triggered by ?auth=signup)
     │   └── LandingPage
     │        ├── Hero section ("Never apply to a random job again")
     │        └── CTA → /app or /app?view=profile
     │
     └── /app/* (App Shell — AppLayout)
         └── AppLayout (AppShellContext provider)
              ├── Sidebar (fixed 80px, overlay on mobile)
              │   ├── Compass → /app/matches
              │   ├── Plus → /app/chat (new chat)
              │   ├── Building2 → /app/pipeline
              │   ├── ListChecks → /app/tracking
              │   ├── UserCircle → /app/profile (+ completion badge)
              │   └── Avatar → Account dropdown
              │        ├── Settings / Language / Help
              │        ├── Admin (if admin role)
              │        └── Logout / Delete Data
              │
              ├── Mobile Header (< 768px: menu toggle + sidebar overlay)
              │
              └── Route-Based Content (each /app/* route = own page)
                   │
                   ├── /app/chat
                   │   └── ChatInterface
                   │        ├── MessageBubble (with InlineCompanyCard)
                   │        ├── ActionBar
                   │        ├── TypingIndicator (SSE progress)
                   │        └── ChatInput
                   │
                   ├── /app/matches
                   │   └── DiscoverModal (embedInPage=true)
                   │        ├── MatchesEmptyState / MatchesOnboarding
                   │        └── OpportunityCard grid
                   │             ├── OpportunityCardHeader + TierBadge
                   │             ├── OpportunityValueSection
                   │             └── OpportunityDetailsSection
                   │
                   ├── /app/pipeline
                   │   └── SavedCompaniesKanban (embedInPage=true)
                   │        ├── KanbanCompanyList (My Companies)
                   │        ├── KanbanNetworkingPanel (Connect & Engage)
                   │        │    ├── SuggestedContacts + ContactCard
                   │        │    └── EmailDraftPanel
                   │        └── InlineJobCard (within companies)
                   │
                   ├── /app/tracking
                   │   └── TrackingModal (embedInPage=true, 3 tabs)
                   │        ├── Overview (summary dashboard)
                   │        ├── Activities (ActivityTimeline)
                   │        └── Reminders (ReminderWidget)
                   │
                   ├── /app/profile
                   │   └── ProfileModal (embedInPage=true)
                   │        ├── Goal · Preferences · Resume · Your Persona · Private notes
                   │        ├── Persona view · Portfolio view
                   │        ├── ResumeTab, PowerSkillsAssessment
                   │        └── AkiraOnboarding (voice, optional)
                   │
                   ├── /app/onboarding
                   │   └── OnboardingPage (voice + manual entry)
                   │
                   └── /app/{settings,help,language}
                        └── Respective modal components (embedInPage=true)
```

### 7.3 State Management

```
┌──────────────────────────────────────────────────────────────┐
│  No Redux / Zustand — React hooks + context only              │
│                                                               │
│  CONTEXTS                                                     │
│  ├── AppShellContext    sessionId, profile, fileUploadTrigger │
│  │                      onNewChat (shared across /app/* pages)│
│  └── SettingsContext    theme, language, notifications         │
│                                                               │
│  HOOKS                                                        │
│  ├── useAuth           user, session, signUp/In/Out           │
│  ├── useChat           messages, SSE progress, sendMessage    │
│  └── useLiveKit        voice connection, mic control          │
│                                                               │
│  PERSISTENCE                                                  │
│  ├── sessionStorage    chat state (per-tab)                   │
│  ├── localStorage      settings (cross-tab)                   │
│  └── Supabase JWT      auth (HttpOnly cookie)                 │
└──────────────────────────────────────────────────────────────┘
```

### 7.4 Design System

```
┌──────────────────────────────────────────────────────────────┐
│  CSS FILES (7)                                                │
│  ├── tokens.css       design tokens (colors, shadows, radii) │
│  ├── base.css         resets and base styles                 │
│  ├── animations.css   keyframes + scroll-fade-in             │
│  ├── components.css   spinner, chat input styles             │
│  ├── utilities.css    layout, z-index, hover utilities       │
│  ├── Portfolio.css    portfolio-specific styles               │
│  └── Sidebar.css      sidebar-specific styles                │
│                                                               │
│  globals.css          Tailwind imports + @theme inline map   │
│                                                               │
│  TOKENS                                                       │
│  ├── Accent:     #6C5CE7 (purple)                            │
│  ├── Background: #FAFAF8 (warm cream)                        │
│  ├── Card:       #FFFFFF                                     │
│  ├── Border:     #E5E5E0 (warm gray)                         │
│  └── Text:       primary / secondary / muted                 │
│                                                               │
│  Z-INDEX                                                      │
│  ├── Modals:     z-[100]                                     │
│  ├── Overlays:   z-[200]                                     │
│  └── Toast:      z-[9999]                                    │
└──────────────────────────────────────────────────────────────┘
```

### 7.5 SSE Workflow Progress

```
Frontend (useChat)                Backend (workflow_monitor)

1. User clicks Send
   ├──► GET /chat/progress/{id}  ──► WorkflowMonitor.subscribe()
   └──► POST /chat

2. Workflow executes, SSE events broadcast:
   ◄── { step: "Analyzing your request..." }
   ◄── { step: "Finding companies..." }
   ◄── { step: "Enriching results..." }
   ◄── { step: "Generating response..." }
   ◄── { type: "complete" }

3. TypingIndicator shows step names in real time
```

---

## 8. Tiering & Matching

### 8.1 Three-Tier Classification

```
┌──────────────────────────────────────────────────────────────────────┐
│                   TIER A / B / C CLASSIFICATION                       │
├──────────────────────────────────────────────────────────────────────┤
│                                                                       │
│  TIER A   DB company + ROLE-MATCHING jobs                            │
│           Job title matches user's target_role (ontology synonym)     │
│           Badge: "3 jobs for QA Engineers" (green, pulse)            │
│                                                                       │
│  TIER B   DB company + SKILLS-MATCHING jobs (different role)         │
│           Jobs use user's skills but role doesn't match              │
│           Badge: "5 jobs using Python, React" (amber)                │
│                                                                       │
│  TIER C   NO matching jobs OR unverified (LLM-generated)            │
│           Badge: "20 jobs (none match)" or "Unverified" (gray)       │
│                                                                       │
│  DISPLAY: Tier A → Tier B → Tier C                                   │
│                                                                       │
│  INVARIANT: Tier is computed at runtime, never stored in DB          │
└──────────────────────────────────────────────────────────────────────┘
```

### 8.2 Job Matching Point System

```
┌──────────────────────────────────────────────────────────┐
│  CRITERIA                          POINTS                 │
│  ────────                          ──────                 │
│  Role/profession match             +2                     │
│  Career level compatible (±1)      +1                     │
│  Skills overlap (2+ skills)        +2                     │
│  Skills overlap (1 skill)          +1                     │
│  Language match (explicit)         +2                     │
│  Language match (from profile)     +1                     │
│  Visa sponsorship (explicit)       +1                     │
│                                                           │
│  THRESHOLD: score >= 2 → matching job                     │
└──────────────────────────────────────────────────────────┘
```

### 8.3 Graph Ranking (Static Weights)

```
User profile (profession, education, skills)
    │
    ▼
┌─────────────────────────────────────────────────────┐
│  career_graph_service.rank_companies()               │
│                                                      │
│  For each company:                                   │
│    1. P → I walk: does user's profession map         │
│       to this company's industry?                    │
│    2. E → I walk: does user's education map          │
│       to this company's industry?                    │
│    3. S → P walk: do user's skills associate         │
│       with professions in this industry?             │
│    4. Combine scores → graph_score                   │
│    5. Generate graph_why explanation                  │
│    6. Generate why_this_works (education path)        │
└─────────────────────────────────────────────────────┘
    │
    ▼
Companies ranked and annotated with explanations

CURRENT (static):
  Edge weights = P→I employment shares from ontology JSON files
  Computed at startup via build_knowledge_graph()
  Weight formula: 0.5 * (share / max_share) + 0.5 * confidence
  Affects sort order within tiers (step 3.5 + 5.5 in search pipeline)

PLANNED (M2b SQ-3):
  Blend static ontology weights with live job distribution from `jobs` table
  HiringSignalsService already computes hiring_velocity, freshness_ratio,
  activity_score — not yet wired to graph ranking
```

### 8.4 Filter Strategy

```
┌──────────────────────────────────────────────────────┐
│  SOURCE          FILTER TYPE    BEHAVIOR              │
│  ──────          ───────────    ────────              │
│  Query/UI        HARD           Exclude non-matches   │
│  Profile         SOFT           Boost score, never    │
│                                 exclude               │
│                                                       │
│  /chat:   hard = [explicit query fields only]         │
│  /browse: hard = [industry, location]                 │
│           soft = [company_type, visa, etc.]           │
│                                                       │
│  INVARIANT: Profile fields never in hard_filter       │
└──────────────────────────────────────────────────────┘
```

### 8.5 Unified Search Pipeline (Blocks A–J)

The `/chat` and `/browse` endpoints converge on a single `CoreSearchService`
pipeline. Both feed the same 10-block core (A–J); only the pre-search
extraction and post-search enrichment differ. For the canonical step-by-step
reference see `docs/SEARCH_PIPELINE_EXPLAINED.md`.

**Naming caveat:** the A–J block labels are a documentation abstraction. Code
uses numbered STEP labels (12 steps) in `backend/services/search/core_search_service.py`.
Mapping:

| Doc block | Code step (`core_search_service.py`) |
|---|---|
| A. NORMALIZE | STEP 1 (normalize) + STEP 2 (build query_context) |
| B. PROFILE FALLBACK MERGE | STEP 2.5 |
| C. EXPAND | STEP 2.55 (KG transferable) + STEP 2.6 (industry hierarchy) |
| D. RETRIEVE | STEP 3 (multi-strategy SQL) |
| E. POST-PROCESS | tail of STEP 3 (website/data validation) |
| F. GRAPH RANKING | STEP 3.5 |
| G. BLACKLIST | STEP 3.7 (Story 12) |
| H. TIERING + SCORING | STEP 4 (tier) + STEP 4.5 (threshold actions, Story 11) |
| I. FILTER | part of STEP 4.5 |
| J. LIMIT + RETURN | STEP 5 (finalize) + STEP 5.5 (sort by graph_score within tier) |

```
┌─────────────────────────┐          ┌─────────────────────────┐
│  /browse                │          │  /chat                  │
│  ───────                │          │  ─────                  │
│  UI filters / profile   │          │  Free-text message      │
│  (dropdowns, search box)│          │                         │
│     │                   │          │     │                   │
│     ▼                   │          │     ▼                   │
│  Direct param mapping   │          │  LangGraph workflow v3  │
│  (industry, role, loc)  │          │  ├─ extract_normalize   │
│                         │          │  ├─ decide_route        │
│                         │          │  └─ execute_search      │
│                         │          │     (NLU extraction)    │
└───────────┬─────────────┘          └────────────┬────────────┘
            │                                     │
            └──────────────┬──────────────────────┘
                           ▼
              ┌────────────────────────────┐
              │  CoreSearchService         │
              │  (15s overall timeout)     │
              │  backend/services/search/  │
              │    core_search_service.py  │
              └─────────────┬──────────────┘
                            ▼
      ┌─────────────────────────────────────────────────────┐
      │     UNIFIED CORE SEARCH — Blocks A through J        │
      │     (identical for /browse and /chat)               │
      └─────────────────────────────────────────────────────┘
                            │
                            ▼
      ┌──────────────────────────────────┐
      │  A. NORMALIZE                    │ ◄── Ontology Cache
      │  Map raw terms → canonical IDs   │     (industries, roles,
      │                                  │      skills, locations)
      └──────────────┬───────────────────┘
                     ▼
      ┌──────────────────────────────────┐
      │  B. PROFILE FALLBACK MERGE       │ ◄── user_profiles
      │  Extracted fields WIN.            │     (Supabase — fills
      │  Profile fills only the gaps.     │      missing fields only)
      └──────────────┬───────────────────┘
                     ▼
      ┌──────────────────────────────────┐
      │  C. EXPAND                       │ ◄── P→I graph
      │  Transferable industries (P→I)   │     Industry hierarchy
      │  Parent→children subcategories   │     (ontology_cache)
      └──────────────┬───────────────────┘
                     ▼
      ┌──────────────────────────────────┐
      │  D. RETRIEVE                     │ ◄── Ontology Translator
      │  Multi-strategy SQL cascade       │     (categories → PL codes,
      │    1. text_search                │      role → O*NET family)
      │    2. exact_match                │
      │    3. fuzzy_match (LLM variants) │ ◄── jobs + companies tables
      │  5-min TTL cache keyed on MD5    │     (Supabase)
      │  All SQL — NO vector search       │
      └──────────────┬───────────────────┘
                     ▼
      ┌──────────────────────────────────┐
      │  E. POST-PROCESS                 │
      │  Validate websites, filter bad   │
      │  data, cap count                 │
      └──────────────┬───────────────────┘
                     ▼
      ┌──────────────────────────────────┐
      │  F. GRAPH RANKING                │ ◄── P→I employment shares
      │  Reorder by employment share     │     (static ontology JSON)
      │  (ordering only — no score)      │
      └──────────────┬───────────────────┘
                     ▼
      ┌──────────────────────────────────┐
      │  G. BLACKLIST                    │ ◄── company_blacklist
      │  Drop globally blocked companies │     (Supabase)
      └──────────────┬───────────────────┘
                     ▼
      ┌──────────────────────────────────┐
      │  H. TIERING + SCORING            │ ◄── jobs (per company)
      │  Classify each company:          │ ◄── user_profiles LMR JSONB
      │    Tier A = role match            │ ◄── Hiring Signals Service
      │    Tier B = skills match          │ ◄── KG market_view
      │    Tier C = no matching job       │
      │  Then 8-component composite       │
      │  0-100 score (scoring INSIDE      │
      │  tiering service)                 │
      └──────────────┬───────────────────┘
                     ▼
      ┌──────────────────────────────────┐
      │  I. FILTER                       │
      │  Keep Tier A + B only             │
      │  Score ≥ 40 floor                 │
      │  Confidence bands → agent_action  │
      │    ≥90 auto_draft  ≥75 recommend  │
      │    ≥60 watchlist   <60 ignore     │
      └──────────────┬───────────────────┘
                     ▼
      ┌──────────────────────────────────┐
      │  J. LIMIT + RETURN               │
      │  Cap to N (default 10)            │
      │  Packaged as CoreSearchResult     │
      └──────────────┬───────────────────┘
                     │
        ┌────────────┴────────────┐
        ▼                         ▼
┌─────────────────────┐   ┌─────────────────────┐
│  /browse            │   │  /chat              │
│  post-search        │   │  post-search        │
│                     │   │                     │
│  Local skill        │   │  Per-company LLM    │
│  overlap scoring    │   │  enrichment:        │
│  (fast, no LLM)     │   │   match_reasons,    │
│                     │   │   positioning,      │
│  Transform for      │   │   career_intel      │
│  grid layout        │   │                     │
│                     │   │  Conversational     │
│                     │   │  response + panel   │
│                     │   │  data               │
└─────────────────────┘   └─────────────────────┘
```

**4-component composite score (Block H) — updated 2026-04-17:**

| Component      | Weight | Signal |
|----------------|-------:|--------|
| role_match     |   0.40 | Best job title match to target_role via ontology + ONET codes |
| skills_overlap |   0.25 | user_skills ∩ job.extracted_skills (falls back to tags) |
| location_match |   0.20 | User target_location vs job/company location tokens |
| freshness      |   0.15 | Recency of job posting (≤2d=1.0, ≤7d=0.7, older=0.4) |

`score = sum(weight * component_score) * 100`. All 4 components almost always
have real data — null components default to 0.5 neutral, not 0. CI-2 preference
penalties applied after base score.

**Tier B fix**: Tier B companies (skills match, no role match) are capped at
role_match=0.5 neutral rather than 0.0 — they are not penalised for the reason
they were classified as Tier B.

**Removed from scoring** (kept as functions for UI display signals):
market_opportunity, company_fit, logistics, industry_depth, category_alignment.

**Tiering rules (Block H) — tier is a UI label only (Phase 2):**
- Each job gets exactly one label: `ROLE > SKILLS > NONE` (priority order)
- A company inherits the **best** tier across its jobs
- Tier A = role match, Tier B = skills match, Tier C = no matching job
- Skill matching uses ontology adjacency (Django counts 0.5× as Python)
- Tier label is used for UI display only — it does NOT drive sort or filtering
- Filter gate: `has_matching_jobs` (semantic) — companies with no matching job are dropped
- Sort: pure `composite_score DESC` — score is the single truth

**Data sources feeding the pipeline:**

| Block | Data source | Purpose |
|-------|-------------|---------|
| A | Ontology Cache | Normalize raw terms to canonical IDs |
| B | user_profiles | Fill gaps with stored preferences |
| C | Ontology Cache (P→I + hierarchy) | Expand industries and roles |
| D | Ontology Translator + jobs + companies | SQL retrieval cascade |
| E | — | Purely data-quality cleanup |
| F | Ontology P→I employment shares | graph_score for UI display only (ranking disabled — Phase 2) |
| G | company_blacklist | Global exclusions |
| H | jobs + user_profiles.lmr + HiringSignalsService + KG market_view | Tier + score |
| I | — | Cutoffs only |
| J | — | Packaging |

**Parity invariant (Block A–J identical):** `/chat` and `/browse` must produce
the same set of companies when given the same constraints. The only legal
divergence is pre-search extraction (NLU vs direct params) and post-search
enrichment (LLM vs local).

---

## 9. Data Pipeline

### 9.1 Overview

```
┌──────────────────────────────────────────────────────────────────────┐
│                       DATA PIPELINE                                   │
├──────────────────────────────────────────────────────────────────────┤
│                                                                       │
│  EXTERNAL DATA              INGESTION TOOL            RUNTIME DB     │
│                                                                       │
│  PredictLeads      ──►  company-enrichment-tool  ──►  Supabase      │
│  (Excel Export)          (separate repo)              (PostgreSQL)   │
│  • 6,539 companies                                    • companies   │
│  • ~414K jobs                                         • jobs        │
│                                                                       │
│                     ──►  backfill_ontology_keys.py                   │
│                          (this repo, scripts/)                       │
│                          • industry_key (82% coverage)               │
│                          • location_key (9% coverage — 91% NULL)    │
│                          • skill_ids (partial)                       │
│                                                                       │
└──────────────────────────────────────────────────────────────────────┘
```

### 9.1b Candidate Data Ingestion

```
┌──────────────────────────────────────────────────────────────────────┐
│                  CANDIDATE DATA FLOWS                                  │
├──────────────────────────────────────────────────────────────────────┤
│                                                                       │
│  CV UPLOAD                                                            │
│  ─────────                                                            │
│  User uploads CV → Gemini parse → user_profiles                      │
│  Fields written: resume_work_experience, resume_education,            │
│                  resume_skills, raw_cv_text                           │
│  Session mode: CV_PREFILL (voice agent adapts questions accordingly) │
│                                                                       │
│  VOICEBOT (Akira)                                                     │
│  ────────────────                                                     │
│  Voice conversation → incremental saves → user_profiles              │
│                                        → user_assessments (8 dims)   │
│  Assessment dimensions: communication_clarity, technical_depth,      │
│    domain_expertise, problem_solving_rigor, ownership_accountability,│
│    experience_consistency, impact_evidence, overall_credibility      │
│  Scores: 0.0-1.0 per dimension                                      │
│  Incremental: profile saved after each extracted field, not at end   │
│                                                                       │
│  ┌─────────────┐     ┌─────────────┐     ┌──────────────────┐       │
│  │  CV Upload   │     │  Voicebot   │     │  Manual Profile  │       │
│  │  (Gemini)    │     │  (Akira)    │     │  (ProfileModal)  │       │
│  └──────┬───────┘     └──────┬──────┘     └────────┬─────────┘       │
│         │                    │                      │                 │
│         └────────────────────┴──────────────────────┘                 │
│                              │                                        │
│                              ▼                                        │
│                    ┌──────────────────┐                               │
│                    │  user_profiles   │  (36 cols)                    │
│                    │  user_assessments│  (13 cols, 8 dimensions)      │
│                    └──────────────────┘                               │
│                                                                       │
└──────────────────────────────────────────────────────────────────────┘
```

### 9.2 Companies Schema (31 columns)

```
┌──────────────────────────────────────────────────────────────┐
│  CATEGORY        COLUMNS                     STATUS          │
│  ────────        ───────                     ──────          │
│  Identity        id, name, description,      Populated      │
│                  website, logo_url                           │
│                                                              │
│  Classification  industries, company_type,   Populated      │
│                  employee_count, founded                     │
│                                                              │
│  Location        location                    Populated      │
│                                                              │
│  Hiring          required_skills,            Populated      │
│                  active_job_count,                           │
│                  career_page_urls                            │
│                                                              │
│  Ontology Keys   industry_key,              Populated      │
│                  location_key, skill_ids                     │
│                                                              │
│  Financial       funding_status,             Populated      │
│                  recent_layoffs,                             │
│                  revenue_band                                │
│                                                              │
│  ── UNPOPULATED (100% NULL) ──────────────────────────      │
│  tech_stack, visa_sponsorship, work_env_type,                │
│  culture_keywords, perks, diversity_inclusion,               │
│  review_scores, salary_ranges                                │
│                                                              │
└──────────────────────────────────────────────────────────────┘
```

### 9.3 Database Tables

```
┌──────────────────────────────────────────────────────────────────────┐
│                    SUPABASE TABLES (26+)                               │
├──────────────────────────────────────────────────────────────────────┤
│                                                                       │
│  CORE DATA                                                            │
│  ─────────                                                            │
│  companies              Company database (31 cols)   Public read     │
│  jobs                   Job listings (29 cols)       Public read     │
│  industry_mappings      DB industry → ontology key   Public read     │
│  unmapped_industries    Industries pending mapping    Public read     │
│  recruiters             Recruiter data               Public read     │
│                                                                       │
│  USER DATA                                                            │
│  ─────────                                                            │
│  user_profiles          Extended profile (36 cols)   User-scoped     │
│  user_assessments       Capability scores (8 dims)   User-scoped     │
│  user_preferences       Extracted preferences        User-scoped     │
│  saved_companies        Kanban saved companies       User-scoped     │
│  shortlisted_jobs       Jobs user wants to apply     User-scoped     │
│  job_pipeline           Job application pipeline     User-scoped     │
│                                                                       │
│  OUTREACH & EMAIL                                                     │
│  ────────────────                                                     │
│  company_contacts       Contact lookup results       User-scoped     │
│  sent_emails            Emails sent via Resend       User-scoped     │
│  email_events           Delivery webhooks (opens,    Service         │
│                         clicks, bounces)                              │
│  outreach_log           Rate limiting audit trail    User-scoped     │
│  suppression_list       Unsubscribed/bounced emails  Service         │
│  company_blacklist      Companies blocked from       Service         │
│                         outreach + search                             │
│                                                                       │
│  TRACKING & ANALYTICS                                                 │
│  ────────────────────                                                 │
│  activities             Activity timeline            User-scoped     │
│  reminders              Tracking reminders           User-scoped     │
│  conversation_sessions  Session tracking             User-scoped     │
│  interaction_logs       Usage analytics              User-scoped     │
│  user_feedback          Feedback submissions         User-scoped     │
│  user_bookmarks         User bookmarks               User-scoped     │
│  user_reports           User reports                 User-scoped     │
│  audit_logs             Admin audit trail            Admin           │
│                                                                       │
│  MATERIALIZED VIEWS                                                   │
│  ──────────────────                                                   │
│  user_behavior_summary     Aggregated behavior       Analytics       │
│  user_industry_patterns    Industry preference data  Analytics       │
│                                                                       │
│  LANGGRAPH CHECKPOINTER (3-tier fallback, backend/graph/memory.py)    │
│  ────────────────────────────────────────────────────────────         │
│  Postgres (prod)        When POSTGRES_CHECKPOINT_URL set              │
│    → SQLite             Dev default + prod fallback (career_advisor.db)│
│    → Memory             Last-resort fallback (does NOT persist)       │
│                                                                       │
└──────────────────────────────────────────────────────────────────────┘
```

### 9.4 PredictLeads Field Mapping Notes

```
┌──────────────────────────────────────────────────────────────┐
│  FIELD               SOURCE                   NOTE            │
│  ─────               ──────                   ────            │
│  required_skills     PredictLeads Keywords    Tags like       │
│                      (tags column)            "Internship",   │
│                                               NOT parsed      │
│                                               job skills      │
│                                                               │
│  language            PredictLeads             "Job Language"  │
│                      column                    column          │
│                                                               │
│  last_seen_at        PredictLeads             When job was    │
│                      verification              last verified   │
│                                               as open         │
│                                                               │
│  STATUS: No live API — data is static in Supabase,            │
│          refreshed via batch imports only                      │
└──────────────────────────────────────────────────────────────┘
```

### 9.5 Blacklist & Suppression

```
┌──────────────────────────────────────────────────────────────────────┐
│  company_blacklist table                                               │
│  ├── Excluded from search results (step 3.7 in search pipeline)      │
│  └── Blocked from outreach (outreach_limiter checks before send)     │
│                                                                       │
│  suppression_list table                                                │
│  ├── Populated on unsubscribe action (unsubscribe_routes.py)         │
│  ├── Checked before sending any email (email_service.py)             │
│  └── Filtered from contact results (contact_service.py)              │
└──────────────────────────────────────────────────────────────────────┘
```

### 9.6 Hiring Signals

```
┌──────────────────────────────────────────────────────────────────────┐
│  HiringSignalsService  (services/hiring_signals_service.py, 522 LOC) │
├──────────────────────────────────────────────────────────────────────┤
│                                                                       │
│  Computes per-company hiring intelligence from jobs + companies      │
│  tables. Pure computation — zero DB writes, zero PL API calls.       │
│                                                                       │
│  11 METRICS per company:                                              │
│  active_job_count, jobs_posted_30d, hiring_velocity,                 │
│  hiring_intensity, freshness_ratio, fill_rate, role_diversity,       │
│  seniority_distribution, category_spread, hiring_activity_score      │
│                                                                       │
│  Composite activity_score formula:                                    │
│    freshness_ratio * 40 + min(velocity, 100) * 0.30                  │
│    + volume_score * 0.20 + spread_score * 0.10                       │
│                                                                       │
│  STATUS: Enrichment-only (used by portfolio_service market view).    │
│  NOT wired to graph ranking or tiering (planned M2b SQ-3).          │
│                                                                       │
└──────────────────────────────────────────────────────────────────────┘
```

---

## 10. User Journey

Three journeys converge on the Matches page. Every onboarding bug maps back
to one of them breaking. For the user-facing description, see `USER_FLOW.md`.

```
┌──────────────────────────────────────────────────────────────────────────┐
│                       THREE JOURNEYS TO MATCHES                           │
├──────────────────────────────────────────────────────────────────────────┤
│                                                                           │
│  JOURNEY A — NEW USER                                                     │
│  (Personalize → Signup → CV → Voicebot → Matches)                         │
│                                                                           │
│  Landing → [Personalize] → SignupModal → email confirm                    │
│    Step 1: /app/onboarding — CV Upload (MANDATORY, no skip button)        │
│            PDF/DOCX → Gemini parse → user_profiles                        │
│              resume_skills, resume_work_experience,                       │
│              resume_education, raw_cv_text                                │
│    Step 2: Voicebot Akira Path B (CV_PREFILL mode)                        │
│            Fewer questions because CV already populated skills:           │
│              target_role, salary, preferences, visa, location             │
│            Writes user_profiles + user_assessments (8 dims)               │
│    Gate:  BYPASSED for Journey A                                          │
│           CV parse + voicebot are assumed to have populated both          │
│           target_role AND resume_skills. Go straight to /app/matches.     │
│           The profile form is NOT shown after onboarding.                 │
│                                                                           │
│  JOURNEY B — RETURNING COMPLETE USER                                      │
│  (Login → Matches)                                                        │
│                                                                           │
│  Landing → [Personalize] → LoginModal → /app router                       │
│    Gate:  target_role AND resume_skills both present? YES                 │
│           → /app/matches directly (no profile, no voicebot)               │
│                                                                           │
│  JOURNEY C — RETURNING INCOMPLETE USER                                    │
│  (Login → Profile with red fields → Matches)                              │
│                                                                           │
│  Landing → [Personalize] → LoginModal → /app router                       │
│    Gate:  target_role OR resume_skills missing? YES                       │
│           → /app/profile?incomplete=true                                  │
│           Form view with RED-highlighted required fields                  │
│           (NOT voice — startWithVoice=false)                              │
│           User already uploaded CV + spoke to Akira previously, but       │
│           data was lost (voicebot miscapture, CV parse miss, or manual    │
│           delete). Must fill missing gate fields before Matches unlocks.  │
│                                                                           │
├──────────────────────────────────────────────────────────────────────────┤
│                       POST-ONBOARDING LOOP                                │
├──────────────────────────────────────────────────────────────────────────┤
│                                                                           │
│  1. DISCOVER                                                              │
│     Chat or /app/matches → AI returns companies with match scores        │
│     Graph ranking explains WHY each company fits                         │
│                   │                                                       │
│                   ▼                                                       │
│  2. SAVE                                                                  │
│     Click heart → company moves to Kanban (Interested column)            │
│                   │                                                       │
│                   ▼                                                       │
│  3. EXPLORE JOBS                                                          │
│     View Jobs → real job listings from DB, scored and tiered             │
│                   │                                                       │
│                   ▼                                                       │
│  4. SHORTLIST                                                             │
│     Add to Shortlist → job moves to Shortlist column                     │
│                   │                                                       │
│                   ▼                                                       │
│  5. CONNECT & ENGAGE                                                      │
│     Find contacts (Apollo → Prospeo → LinkedIn fallback)                 │
│     Generate personalized outreach emails                                │
│     Send emails via Resend                                               │
│                   │                                                       │
│                   ▼                                                       │
│  6. TRACK                                                                 │
│     Status: interested → contacted → applied → interviewing → offer      │
│     Activity timeline + reminders                                        │
│                                                                           │
│  PROFILE LOOP (runs in parallel)                                          │
│  Chat reveals preferences → profile auto-enriches → better matches       │
│  Manual profile editing via 5-tab ProfileModal                           │
│  Portfolio generation from accumulated profile data                      │
│                                                                           │
└──────────────────────────────────────────────────────────────────────────┘
```

### 10.1 Contact Discovery Waterfall

```
Company domain
    │
    ▼
Apollo API ──► found? ──► return contacts
    │
    ▼ (empty)
Prospeo API ──► found? ──► return contacts
    │
    ▼ (empty)
LinkedIn search URLs (fallback)
    │
    ▼
Contact inference (job signals + role matching)
    │
    ▼
Email draft generation (LLM)
    │
    ▼
Send via Resend
```

---

## 11. Middleware & Security Stack

```
┌──────────────────────────────────────────────────────────────────────────┐
│  REQUEST PROCESSING PIPELINE                                              │
│  (Middleware runs in REVERSE registration order on inbound requests.     │
│   Registration order in backend/main.py::create_app is bottom-up here.)      │
│                                                                           │
│  Incoming Request                                                        │
│       │                                                                   │
│       ▼                                                                   │
│  ┌─────────────────────────────┐                                         │
│  │  1. CORS                    │  Origin: FRONTEND_URL, ADDITIONAL_CORS  │
│  │  (FastAPI CORSMiddleware)   │  Outermost: clients always get CORS     │
│  └──────────────┬──────────────┘  headers even on auth/rate-limit errors │
│                 ▼                                                         │
│  ┌─────────────────────────────┐                                         │
│  │  2. JWT Authentication      │  JWKS RS256 (production)                │
│  │  (auth.py)                  │  Unverified decode (DEBUG=true)         │
│  └──────────────┬──────────────┘  24h JWKS cache, auto-refresh          │
│                 ▼                                                         │
│  ┌─────────────────────────────┐                                         │
│  │  3. Subscription Gating     │  Enforces plan limits via Stripe        │
│  │  (subscription.py)          │  Bypass when                            │
│  └──────────────┬──────────────┘  SUBSCRIPTION_GATING_ENABLED=false     │
│                 ▼                                                         │
│  ┌─────────────────────────────┐                                         │
│  │  4. Error Handler           │  Structured logging + Sentry capture    │
│  │  (error_handler.py)         │  Graceful error responses               │
│  └──────────────┬──────────────┘                                         │
│                 ▼                                                         │
│  ┌─────────────────────────────┐                                         │
│  │  5. Global Rate Limit       │  200 req/min per IP (IP-level fuse)     │
│  │  (rate_limit.py)            │                                         │
│  └──────────────┬──────────────┘                                         │
│                 ▼                                                         │
│  ┌─────────────────────────────┐                                         │
│  │  6. SlowAPI                 │  Per-route decorator limits             │
│  │  (SlowAPIMiddleware)        │  /chat/initialize: 10/min, etc.         │
│  └──────────────┬──────────────┘                                         │
│                 ▼                                                         │
│  ┌─────────────────────────────┐                                         │
│  │  7. Request Size Validation │  Reject body > 1MB (HTTP 413)           │
│  │  (request_size.py)          │                                         │
│  └──────────────┬──────────────┘                                         │
│                 ▼                                                         │
│  ┌─────────────────────────────┐                                         │
│  │  8. Security Headers        │  CSP, X-Frame-Options,                  │
│  │  (security_headers.py)      │  X-Content-Type-Options, HSTS           │
│  └──────────────┬──────────────┘  (applied to response on way out)       │
│                 ▼                                                         │
│  ┌─────────────────────────────┐                                         │
│  │  Route Handler              │  Business logic                        │
│  └─────────────────────────────┘                                         │
│                                                                           │
│  Exempt from auth: /health, /ready, /                                    │
└──────────────────────────────────────────────────────────────────────────┘
```

### 11.1 Config Validation & Readiness

```
┌──────────────────────────────────────────────────────────┐
│  STARTUP SEQUENCE                                         │
│  ─────────────────                                        │
│  1. Load .env                                             │
│  2. Validate required config (GOOGLE_API_KEY, etc.)       │
│  3. Initialize Sentry (if SENTRY_DSN_BACKEND set)         │
│  4. Load ontology cache (~10K entries)                     │
│  5. Load field coverage cache                              │
│  6. Compile LangGraph workflow + health check              │
│  7. Initialize schema manager                              │
│  8. Log subsystem status                                   │
│  9. Server ready                                           │
│                                                            │
│  PROBES                                                    │
│  ──────                                                    │
│  GET /health  →  DB check  (queries user_profiles, 3s      │
│                             timeout; 503 on failure)       │
│  GET /ready   →  Readiness (checks Supabase, Gemini,       │
│                             LiveKit; 503 if any down)      │
└──────────────────────────────────────────────────────────┘
```

### 11.2 Environment Variables Reference

Source of truth: `backend/config/settings.py`. Grouped by subsystem.

```
┌──────────────────────────────────────────────────────────────────────────┐
│  REQUIRED (startup fails without these)                                  │
│  ────────                                                                 │
│  GOOGLE_API_KEY              Gemini LLM                                  │
│  SUPABASE_URL                Supabase project URL                        │
│  SUPABASE_ANON_KEY           Supabase anon/service key                   │
│  SECRET_KEY                  JWT / session secret                        │
│                                                                           │
│  CHECKPOINTER (LangGraph conversation state)                             │
│  ────────────                                                             │
│  POSTGRES_CHECKPOINT_URL     Prod: use AsyncPostgresSaver (Story 9)      │
│  DATABASE_URL                Fallback SQLite path (dev/prod fallback)    │
│                                                                           │
│  AUTH / CORS                                                              │
│  ───────────                                                              │
│  FRONTEND_URL                Primary CORS origin                         │
│  BACKEND_URL                 Same-origin for API docs                    │
│  ADDITIONAL_CORS_ORIGINS     Comma-separated extra origins (Vercel etc.) │
│                                                                           │
│  BILLING / SUBSCRIPTION                                                   │
│  ──────────────────────                                                   │
│  STRIPE_SECRET_KEY           Stripe API key                              │
│  STRIPE_WEBHOOK_SECRET       Stripe webhook signature                    │
│  STRIPE_PRICE_MONTHLY_ID     Monthly plan price ID                       │
│  STRIPE_PRICE_ANNUAL_ID      Annual plan price ID                        │
│  SUBSCRIPTION_GATING_ENABLED Bypass gating when false (dev)              │
│                                                                           │
│  CONTACTS / OUTREACH                                                      │
│  ───────────────────                                                      │
│  APOLLO_API_KEY              Primary contact provider                    │
│  PROSPEO_API_KEY             Fallback contact provider                   │
│  RESEND_API_KEY              Transactional email                         │
│  PREDICTLEADS_API_KEY        Company + job enrichment                    │
│                                                                           │
│  VOICE (Akira)                                                            │
│  ─────────────                                                            │
│  LIVEKIT_URL                 LiveKit server URL                          │
│  LIVEKIT_API_KEY             LiveKit API key                             │
│  LIVEKIT_API_SECRET          LiveKit API secret                          │
│  OPENAI_API_KEY              OpenAI Realtime API                         │
│  AKIRA_REALTIME_MODEL        Model ID (default gpt-4o-mini-realtime-preview)│
│  AKIRA_VAD_THRESHOLD         Voice-activity detection threshold          │
│  AKIRA_VAD_PREFIX_MS         Speech prefix padding                       │
│  AKIRA_VAD_SILENCE_MS        End-of-speech silence window                │
│                                                                           │
│  OBSERVABILITY                                                            │
│  ─────────────                                                            │
│  SENTRY_DSN_BACKEND          Backend error tracking                      │
│  NEXT_PUBLIC_SENTRY_DSN      Frontend error tracking                     │
│  NEXT_PUBLIC_POSTHOG_KEY     Product analytics (frontend env var)        │
│  LANGSMITH_API_KEY           Optional workflow tracing                   │
└──────────────────────────────────────────────────────────────────────────┘
```

---

## 12. Voice Agent System

```
┌──────────────────────────────────────────────────────────────────────┐
│                      VOICE AGENT (AKIRA)                              │
├──────────────────────────────────────────────────────────────────────┤
│                                                                       │
│  PURPOSE: Voice-based profile onboarding — conversational interview   │
│  STATUS:  Optional (requires LiveKit + OpenAI credentials)            │
│                                                                       │
│  ┌─────────────────────┐         ┌────────────────────────────┐      │
│  │  Frontend            │  WebRTC  │  LiveKit Server            │      │
│  │  AkiraOnboarding.tsx │ ◄──────► │  (rooms, tracks, tokens)   │      │
│  │  AudioVisualizer.tsx │         │                            │      │
│  │  useLiveKit.ts       │         └──────────┬─────────────────┘      │
│  └─────────────────────┘                    │                         │
│                                              ▼                         │
│                                    ┌────────────────────────┐          │
│                                    │  Backend Voice Agent    │          │
│                                    │  agents/voice_agent.py  │          │
│                                    │                         │          │
│                                    │  • OpenAI Realtime      │          │
│                                    │  • Profile extraction   │          │
│                                    │  • Supabase persistence │          │
│                                    └──────────┬─────────────┘          │
│                                               │                        │
│                                               ▼                        │
│                                    ┌────────────────────────┐          │
│                                    │  Support Agents         │          │
│                                    │  background_assessment  │          │
│                                    │    → async 8-dim scores │          │
│                                    │  post_voice_tasks       │          │
│                                    │    → post-call profile  │          │
│                                    │  cost_tracker           │          │
│                                    │    → session cost log   │          │
│                                    │  database + validators  │          │
│                                    └────────────────────────┘          │
│                                                                       │
│  FLOW:                                                                │
│  User clicks "Talk to Akira" → LiveKit room created →                │
│  Voice conversation → Profile fields extracted →                      │
│  Saved to user_profiles in Supabase                                   │
│                                                                       │
│  ENDPOINT: POST /livekit/token (token generation)                    │
│                                                                       │
│  REQUIRED ENV:                                                        │
│  LIVEKIT_URL, LIVEKIT_API_KEY, LIVEKIT_API_SECRET, OPENAI_API_KEY   │
│                                                                       │
└──────────────────────────────────────────────────────────────────────┘
```

---

## 13. Observability Stack

```
┌──────────────────────────────────────────────────────────────────────┐
│                       OBSERVABILITY                                    │
├──────────────────────────────────────────────────────────────────────┤
│                                                                       │
│  SENTRY (Error Tracking)                                              │
│  ├── Backend:  sentry-sdk[fastapi], 10% trace sample rate            │
│  │   └── ErrorHandlerMiddleware captures all unhandled exceptions     │
│  └── Frontend: @sentry/nextjs                                        │
│      ├── instrumentation-client.ts (browser errors)                   │
│      ├── sentry.server.config.ts  (SSR errors)                       │
│      ├── sentry.edge.config.ts    (edge runtime errors)              │
│      └── error.tsx boundary integration                              │
│                                                                       │
│  POSTHOG (Product Analytics)                                          │
│  ├── PostHogProvider wraps root layout                               │
│  ├── PostHogPageView tracks route changes automatically              │
│  ├── lib/analytics.ts: trackEvent(), trackPageView()                 │
│  └── Chat events tracked in useChat hook                             │
│                                                                       │
│  DEBUG LOGGING (Development Only)                                     │
│  ├── debugLog / debugError / debugWarn (lib/debugLog.ts)             │
│  └── Gated behind NODE_ENV === 'development'                         │
│                                                                       │
│  BACKEND METRICS                                                      │
│  ├── NodeTracker: workflow node execution timing                     │
│  ├── core/metrics.py: extraction, search, tiering stats              │
│  └── Workflow health checks at startup                               │
│                                                                       │
│  REQUIRED ENV:                                                        │
│  SENTRY_DSN_BACKEND (backend), NEXT_PUBLIC_SENTRY_DSN (frontend)    │
│  NEXT_PUBLIC_POSTHOG_KEY (analytics)                                 │
│                                                                       │
└──────────────────────────────────────────────────────────────────────┘
```

---

## 14. Directory Structure

```
career-advisor-bot/
│
├── backend/
│   ├── main.py                           Entry point (+ /health, /ready)
│   ├── config/settings.py                Pydantic settings + validation
│   ├── agents/
│   │   ├── voice_agent.py                LiveKit voice agent (Akira)
│   │   ├── background_assessment.py      Async 8-dimension scoring
│   │   ├── post_voice_tasks.py           Post-call profile tasks
│   │   ├── cost_tracker.py               Session cost logging
│   │   ├── database.py                   Voice agent DB helper
│   │   └── validators.py                 Input validation for voice
│   ├── core/
│   │   ├── llm.py                        Gemini model instances
│   │   ├── ontology_cache.py             Taxonomy cache (10K+ lookups)
│   │   ├── knowledge_graph.py            Career KG engine
│   │   ├── search_context.py             Search context SSOT
│   │   ├── embeddings.py                 Sentence transformers
│   │   ├── field_coverage.py             DB field coverage stats
│   │   ├── metrics.py                    Performance metrics
│   │   ├── ontology_adapter.py           Adapter pattern
│   │   └── routing_config.py             Route config
│   ├── graph/
│   │   ├── state.py                      ConversationState definition
│   │   ├── memory.py                     Memory management
│   │   ├── store.py                      State store
│   │   ├── workflow/
│   │   │   ├── graph.py                  StateGraph definition + edges
│   │   │   └── nodes/ (7)               Node wrappers
│   │   └── components/ (16 dirs)         Node implementations
│   ├── middleware/
│   │   ├── auth.py                       JWT auth (JWKS RS256)
│   │   ├── error_handler.py              Error handling + Sentry
│   │   ├── rate_limit.py                 Rate limiting (200/min)
│   │   ├── request_size.py               Request size limit (1MB)
│   │   └── security_headers.py           CSP, X-Frame, HSTS
│   ├── models/                           Pydantic schemas
│   ├── ontologies/ (13 JSON files)       Taxonomy data
│   ├── routes/ (20 files)                API endpoints
│   │   └── See Section 6.2 for full list
│   ├── services/ (13 domains, ~36K LOC)  Business logic
│   ├── utils/
│   │   ├── db_auth.py                    DB auth, profile sync
│   │   ├── pii.py                        PII detection/masking
│   │   └── ...                           Cache, diagnostics
│   └── tests/
│       ├── unit/                         Auth, rate limit, security tests
│       └── integration/                  Voice agent tests
│
├── frontend/
│   ├── app/
│   │   ├── page.tsx                      Landing page
│   │   ├── app/                          App shell (/app/* routes)
│   │   │   ├── layout.tsx                AppLayout + Sidebar
│   │   │   ├── page.tsx                  Router (→ profile or chat)
│   │   │   ├── chat/page.tsx             Chat interface
│   │   │   ├── matches/page.tsx          Discover matches
│   │   │   ├── pipeline/page.tsx         Saved companies kanban
│   │   │   ├── tracking/page.tsx         Activity & reminders
│   │   │   ├── profile/page.tsx          Profile editor
│   │   │   ├── onboarding/page.tsx       Voice onboarding (Akira)
│   │   │   └── {settings,help,language}  Other app pages
│   │   ├── auth/                         Login + Signup (legacy)
│   │   ├── about/                        About page
│   │   ├── admin/                        Admin pages
│   │   ├── error.tsx                     Error boundary (Sentry)
│   │   ├── not-found.tsx                 404 page
│   │   └── global-error.tsx              Global error handler
│   ├── components/
│   │   ├── auth/ (4)                     LoginModal, SignupModal + helpers
│   │   ├── analytics/ (1)               PostHogPageView
│   │   ├── providers/ (1)               PostHogProvider
│   │   ├── voice/ (4)                    AkiraOnboarding, AudioVisualizer
│   │   ├── chat/ (8)                     Chat UI
│   │   ├── opportunities/ (9)            Company/opportunity cards
│   │   ├── dashboard/ (5)                Kanban board
│   │   ├── contacts/ (3)                 Contact cards
│   │   ├── engage/ (2)                   Email drafts
│   │   ├── tracking/ (3)                 Activity + reminders (3 tabs)
│   │   ├── profile/ (3)                  Profile modal
│   │   ├── portfolio/ (1)                Portfolio view
│   │   ├── landing/ (5)                  LandingPage, LandingLayout
│   │   ├── sidebar/ (1)                  Navigation (icon sidebar)
│   │   ├── settings/ (6)                 Settings modals
│   │   └── ui/ (11)                      Shared UI (ConfirmModal, etc.)
│   ├── hooks/ (3)                        useAuth, useChat, useLiveKit
│   ├── contexts/ (2)                     AppShellContext, SettingsContext
│   ├── lib/
│   │   ├── config.ts                     API URL config
│   │   ├── analytics.ts                  PostHog helpers
│   │   ├── debugLog.ts                   Dev-only logging
│   │   ├── livekitApi.ts                 LiveKit API client
│   │   └── ...                           Supabase client, utils
│   ├── styles/ (7 CSS files)             Design system
│   ├── instrumentation-client.ts          Sentry browser config
│   ├── sentry.server.config.ts           Sentry SSR config
│   └── sentry.edge.config.ts             Sentry edge config
│
├── database/                              Migrations, schema
├── scripts/                               Backfill scripts
└── ARCHITECTURE.md                        This file
```

---

## 15. Hard Constraints

### 15.1 Layer Boundaries

```
┌──────────────────────────────────────────────────────────────────────┐
│  LAYER          RESPONSIBILITY               MUST NOT DO             │
│  ─────          ──────────────               ───────────             │
│  Ingestion      Persist facts to database    Compute tiers           │
│  Enrichment     Add derived intelligence     Query DB directly       │
│  Tiering        A/B/C classification         Write to database       │
│  Search/Chat    Orchestrate presentation     Bypass tiering          │
└──────────────────────────────────────────────────────────────────────┘
```

### 15.2 Identity Invariants

```
┌──────────────────────────────────────────────────────────────┐
│  IF company has company_id (from DB):                         │
│    source = "db"   │   tier = "A" or "B"                     │
│                                                               │
│  IF company has NO company_id (LLM-generated):                │
│    source = "llm"  │   tier = "C"                            │
│                                                               │
│  company_id MUST be preserved through all transforms          │
└──────────────────────────────────────────────────────────────┘
```

### 15.3 Table Rules

```
┌──────────────────────────────────────────────────────────────┐
│  DATABASE STORES FACTS ONLY — NEVER VIEW-LEVEL CONCEPTS       │
│                                                               │
│  companies   STORES: identity, location, industry             │
│              NEVER:  tier, fit, relevance scores              │
│                                                               │
│  jobs        STORES: title, skills, company FK                │
│              NEVER:  user-specific evaluation                 │
│                                                               │
│  profiles    STORES: who user is, preferences                 │
│              NEVER:  inferred intelligence                    │
└──────────────────────────────────────────────────────────────┘
```

### 15.4 /browse vs /chat Parity

```
┌──────────────────────────────────────────────────────────────┐
│  ASPECT           /browse             /chat                   │
│  ──────           ───────             ─────                   │
│  Input            Profile + UI        Query (NLU extraction) │
│  Filtering        SAME                SAME                    │
│  Tiering          SAME                SAME                    │
│  Graph Ranking    SAME                SAME                    │
│  Output format    UI cards            Conversational          │
│                                                               │
│  Same constraints → same results (INVARIANT)                  │
└──────────────────────────────────────────────────────────────┘
```

### 15.5 Anti-Patterns

```
┌──────────────────────────────────────────────────────────────┐
│  NEVER DO THESE:                                              │
│  • Store tier/fit in database (tier is VIEW-level)            │
│  • Filter jobs inside tiering (filtering is BEFORE tiering)  │
│  • Score jobs inside filtering (filtering is binary)          │
│  • Infer facts from missing data (missing = unknown)          │
│  • Call genai.configure() in endpoints (use core/llm.py)     │
│  • Let discovery remove results (discovery ADDS only)         │
└──────────────────────────────────────────────────────────────┘
```

---

## 16. Architecture Evolution

| Version | Date | Change |
|---------|------|--------|
| v3.0 | 2024-12-14 | Node reduction: 16 → 7 composite nodes |
| v4.0 | 2024-12-29 | Intent precedence: industry anchor protection |
| v5.0 | 2024-12-30 | Data-aware filtering: field coverage stats |
| v6.0 | 2025-01-05 | Services-first: all logic in services/ (~15K LOC) |
| v6.1 | 2025-01-06 | Unified search: /chat + /browse share pipeline |
| v6.3 | 2025-01-07 | Explicit vs Profile filter contract |
| v6.4 | 2026-01-08 | Query rewriting for multi-turn conversations |
| v6.5 | 2026-01-14 | Tiering consolidation with 100% parity validation |
| v6.6 | 2026-01-16 | Career Intelligence: hard constraint filtering |
| v6.7 | 2026-01-24 | Connect & Engage: contacts, email drafts |
| v6.8 | 2026-01-28 | Graph ranking: P→I wired into /browse pipeline |
| v6.9 | 2026-02-01 | Ontology expansion: industry hierarchy + S→P index |
| v7.0 | 2026-02-08 | Education mappings: E→P, E→I, "Why this works" |
| v7.1 | 2026-02-15 | LiveKit voice agent (Akira) + voice onboarding |
| v7.2 | 2026-02-18 | Security hardening: middleware stack (6 layers), JWKS RS256, rate limiting |
| v7.3 | 2026-02-22 | Config validation + readiness checks (/health, /ready probes) |
| v7.4 | 2026-02-25 | App shell architecture: /app/* routing, auth modals, sidebar rewrite |
| v8.0 | 2026-03-01 | Observability: Sentry error tracking + PostHog analytics (full-stack) |
| v8.1 | 2026-04-04 | M2a: CV context in voice (AI-1), incremental saves (VA-2), hiring signals (HS-LITE), persist persona (SC-13) |
| v8.2 | 2026-04-09 | Documentation alignment: three-journey model (A/B/C), A–J search pipeline in §8.5, §17 walkthrough rewritten, route count 18 → 20 (application-materials, billing) |
| v8.3 | 2026-04-09 | Comprehensiveness pass: added §0 System Overview (business framing, personas, capabilities, non-goals), §2.5 Data Flow Hub (write/read/search/ingestion paths), §7.1b frontend component directory inventory (16 dirs), fixed §5.1 standalone list (added saved_companies_refresh) |
| v8.4 | 2026-04-09 | Truth-check pass: checkpointer fix — SQLite is NOT the only option. LangGraph uses 3-tier fallback: Postgres (prod via POSTGRES_CHECKPOINT_URL) → SQLite (dev + prod fallback) → Memory (last resort). Updated §1, §2, §2.5.1, §9.3, and USER_FLOW.md persistence table |
| v8.5 | 2026-04-09 | Full truth-audit sweep (7 fixes). (1) Contact waterfall reversed in 6 places — actual order is Apollo → Prospeo → LinkedIn (verified contact_service.py:196-201). (2) Middleware stack undercounted (6→8): added `SubscriptionMiddleware` + `SlowAPIMiddleware`, fixed CORS position (outermost) in §2 + §11 pipeline diagram. (3) Services §1 listed `hiring_signals` as domain — it's a standalone file; swapped in `sync/` and added standalone listing. (4) Added §11.2 Environment Variables Reference with Stripe/subscription/VAD/CORS vars previously missing. (5) Python 3.9+ → 3.11+ (venv runs 3.13). (6) Added §8.5 A–J ↔ STEP mapping table (code uses 12 STEPs, doc uses 10 blocks). (7) Typo: "StatGraph" → "StateGraph" |
| v8.8 | 2026-04-17 | Phase 2 architecture fixes: (1) Tier label is now UI-only — composite_score is single sort truth (pure DESC, no tier priority). (2) Filter gate changed from tier-based to has_matching_jobs (semantic). (3) Tier B cap removed from scoring — score is purely numeric. (4) Graph ranking disabled (GRAPH_RANKING_ENABLED=False default) — graph_score retained as UI display signal only. (5) _MODE_FILTER_CONFIG dict centralizes browse/chat/auto_draft thresholds (floor, skip_ignore, confidence thresholds) in one place. (6) extracted_skills backfill script + English normalization fix in skill_extractor.py. |
| v8.7 | 2026-04-17 | Search pipeline improvements: (1) BERT semantic fallback disabled (10+ min timeouts). (2) Browse mode: floor=0, Story 11 ignore filter skipped. (3) market_view 60-min TTL cache (8–10s → ~2s latency). (4) Hard company-level pre-filters: language (company excluded if all jobs language-filtered), visa (excluded if all remaining jobs have visa_sponsorship=False, NULLs pass). (5) Composite scoring simplified 8→4 components: role_match(0.40), skills_overlap(0.25), location_match(0.20), freshness(0.15). (6) Tier B penalty fix: if tier==B and r_score<0.3, cap to 0.5 neutral. (7) remote_preference resolved from 3 field variants. (8) target_location list flattened before scoring. |
| v8.6 | 2026-04-09 | Exhaustive truth-audit pass (~50 fixes). Ontology counts corrected (industries 381→258, education 242→248, skills ~1K→1,248, languages ~40→69, locations 500+→299, P→I edges 431→2,798, total synonyms 10K→15K+). OntologyCache LOC 2100→3350. KnowledgeGraph EdgeTypes 26→24. OntologyTranslator mappings: LinkedIn 241→238, CATEGORY_TO_INDUSTRY 33→28. Rate limit 100→200/min in §2, §11, §14. Services LOC 27K→36K in §2, §14. Engage 3→5 services, User 3→5 services. Health endpoint: not liveness — checks DB connectivity with 3s timeout. All API route prefixes verified and corrected (engage `/api/engage/`, email `/api/emails/`, tracking `/api/tracking/`, livekit `/livekit/`). Portfolio: `/templates` → `/field-mappings`. Admin routes 6→12. Job matching: visa +2/+1 → +1, work_arrangement REMOVED. Assessment dimensions: 8 names corrected. ProfileModal tabs: Essential/Priorities/Skills → Goal/Preferences/Persona/Private notes. Sentry browser: sentry.client.config.ts → instrumentation-client.ts. Frontend component counts corrected (5 dirs). §19 import rules: nonexistent paths replaced with actual graph/workflow/ paths. Brittle line refs replaced with symbol refs. AKIRA_REALTIME_MODEL default corrected. POSTHOG env var name corrected. Middleware order fixed in Quick Visual. |

### 16.1 M2a / M2b Roadmap

```
┌──────────────────────────────────────────────────────────────────────────┐
│                     M2a — COVER LETTER, RESUME, BILLING                   │
│                     Assigned: Deepanshu                                    │
├──────────────────────────────────────────────────────────────────────────┤
│                                                                           │
│  STORY        TITLE                                 STATUS                │
│  ─────        ─────                                 ──────                │
│  AI-1         CV context in voice agent prompt       DONE                 │
│  VA-2         Incremental profile saves (voice)      DONE                 │
│  SC-13        Persist persona + wire market view     DONE                 │
│  HS-LITE      Hiring signals for market view         DONE                 │
│  BUG-1        Fix apply button (status + UI)         DONE                 │
│  BUG-2        Voice save recovery + post-voice jobs  DONE                 │
│  3e-14        Cover letter generation                DONE                 │
│  3e-146       Resume tailoring per application       DONE                 │
│  3h-1         Subscription status + middleware       DONE                 │
│  3h-2         Stripe checkout integration            DONE                 │
│                                                                           │
│  Execution order:                                                         │
│  AI-1 → VA-2 → HS-LITE → SC-13 → BUG-1 → (3e-14 + 3e-146) → 3h-1→3h-2│
│  ════════════════════════════════════════════════════════════════════════  │
│  (all done — M2a complete 2026-04-08)                                    │
│                                                                           │
├──────────────────────────────────────────────────────────────────────────┤
│                     M2b — TRIAL LIFECYCLE + GEMINI MIGRATION              │
│                     Assigned: TBD                                         │
├──────────────────────────────────────────────────────────────────────────┤
│                                                                           │
│  STORY        TITLE                                 STATUS                │
│  ─────        ─────                                 ──────                │
│  SQ-1         Search & scoring pipeline QA           not started          │
│  SQ-2         Semantic search with embeddings        not started          │
│  SQ-3         Dynamic graph ranking (live jobs)      not started          │
│  3j-2         Cost infra + Gemini 3.x migration      not started          │
│  3d-84        Match transparency UI (finish)         ~30%                 │
│  3h-3         Trial lifecycle (7-day)                not started          │
│  3i-1         Agent activity feed (finish)           ~30%                 │
│                                                                           │
│  Execution order:                                                         │
│  SQ-1 → (SQ-2 + SQ-3) → (3j-2 + 3d-84) → (3h-3 + 3i-1)               │
│                                                                           │
│  HARD DEADLINE: Gemini 3.x migration (3j-2) must ship by 2026-06-17    │
│                                                                           │
├──────────────────────────────────────────────────────────────────────────┤
│                                                                           │
│  PROGRESS:   ██████████░░░░░░  10/17 done (M2a complete), 7 pending     │
│                                                                           │
└──────────────────────────────────────────────────────────────────────────┘
```

---

## 17. Request Flow: Search Walkthrough

This walkthrough traces a single user query all the way through the
Unified Search Pipeline (Blocks A–J, see §8.5). Chat and Browse share
the same pipeline; only the entry adapters differ.

```
User (chat): "Find me fintech startups in Amsterdam with visa sponsorship"
                                │
                                ▼
╔═══════════════════════════════════════════════════════════════════════╗
║ FRONT DOOR — LangGraph workflow (chat only)                             ║
║                                                                         ║
║  ingest_and_prepare  → user_id, session, turn state                    ║
║  extract_and_normalize → Gemini → raw extracted terms                  ║
║         {                                                              ║
║           industries: ["fintech"],                                     ║
║           company_types: ["startup"],                                  ║
║           locations: ["Amsterdam"],                                    ║
║           requirements: ["visa_sponsorship"]                           ║
║         }                                                              ║
║  decide_route → SEARCH (confidence 0.92, deterministic)                ║
║                                                                         ║
║  (Browse entry skips the front door: UI filters are passed directly   ║
║   to Block A as pre-extracted canonical terms.)                       ║
╚═══════════════════════════════════════════════════════════════════════╝
                                │
                                ▼
              UNIFIED CORE SEARCH PIPELINE (Blocks A–J)

┌───────────────────────────────────────────────────────────────────────┐
│ A. NORMALIZE  ◄── Ontology Cache                                       │
│    fintech  → "Financial Technology" (canonical id + synonyms)         │
│    Amsterdam → location_id (country/region metadata attached)          │
│    startup  → company_type canonical                                   │
│    visa sponsorship → requirement flag                                 │
└──────────────────────────────┬────────────────────────────────────────┘
                               ▼
┌───────────────────────────────────────────────────────────────────────┐
│ B. PROFILE FALLBACK MERGE  ◄── user_profiles                           │
│    Extracted terms WIN. Profile only fills gaps (e.g. user has         │
│    target_role="backend engineer", salary_min, work_env_type that      │
│    were not mentioned in this turn).                                   │
└──────────────────────────────┬────────────────────────────────────────┘
                               ▼
┌───────────────────────────────────────────────────────────────────────┐
│ C. EXPAND  ◄── Ontology Cache                                          │
│    Add parent/child industries, adjacent roles, synonyms for skills    │
│    and locations — boosts recall before SQL.                           │
└──────────────────────────────┬────────────────────────────────────────┘
                               ▼
┌───────────────────────────────────────────────────────────────────────┐
│ D. RETRIEVE  ◄── Ontology Translator + Supabase (jobs, companies)      │
│    Translate canonical ids to DB category strings, build SQL WHERE,    │
│    run multi-strategy cascade:                                         │
│      text_search  (weight 1.0) ──► exact_match (0.9) ──► fuzzy (0.8)  │
│    All strategies SQL — no vector retrieval.                           │
└──────────────────────────────┬────────────────────────────────────────┘
                               ▼
┌───────────────────────────────────────────────────────────────────────┐
│ E. POST-PROCESS                                                        │
│    Deduplicate on company_id, merge jobs under parent companies,       │
│    attach match reasons from the matched category keys.                │
└──────────────────────────────┬────────────────────────────────────────┘
                               ▼
┌───────────────────────────────────────────────────────────────────────┐
│ F. GRAPH RANKING  ◄── Knowledge Graph + Ontology Cache                 │
│    Walk P→I, E→P, S→P edges to compute centrality boost for each      │
│    company relative to the user's profession/industry/skills.          │
└──────────────────────────────┬────────────────────────────────────────┘
                               ▼
┌───────────────────────────────────────────────────────────────────────┐
│ G. BLACKLIST  ◄── company_blacklist                                    │
│    Remove companies the user has blocked (or that the system has      │
│    blacklisted for outreach/suppression).                              │
└──────────────────────────────┬────────────────────────────────────────┘
                               ▼
┌───────────────────────────────────────────────────────────────────────┐
│ H. TIERING + SCORING  ◄── user_profiles, jobs+companies               │
│    PRE-FILTER (before tiering):                                        │
│      • Language: exclude company if all jobs language-incompatible     │
│      • Visa: exclude company if all jobs deny sponsorship (NULL=pass)  │
│    Tier A: at least one job matches target_role                        │
│    Tier B: at least one job matches skills (no role match)            │
│    Tier C: company in right industry, no matching job                  │
│    Composite score (0..1) = 4-component weighted sum                  │
│    (role_match 0.40, skills_overlap 0.25, location 0.20, freshness    │
│     0.15). market_view cached 60min — UI display only, not scoring.   │
└──────────────────────────────┬────────────────────────────────────────┘
                               ▼
┌───────────────────────────────────────────────────────────────────────┐
│ I. FILTER                                                              │
│    Apply hard filters: visa sponsorship required, remote/on-site,     │
│    freshness thresholds, salary floor, etc. These never relax.        │
└──────────────────────────────┬────────────────────────────────────────┘
                               ▼
┌───────────────────────────────────────────────────────────────────────┐
│ J. LIMIT + RETURN                                                      │
│    Order by composite_score DESC (tier is UI label only), clip to     │
│    limit, return to                                                    │
│    caller with full scoring breakdown and reasons.                     │
└──────────────────────────────┬────────────────────────────────────────┘
                               ▼
╔═══════════════════════════════════════════════════════════════════════╗
║ BACK DOOR — post-search adapters                                        ║
║                                                                         ║
║  /chat:   generate_response → enrich with match reasons, positioning   ║
║           advice, and a natural-language summary + panel_data          ║
║  /browse: pass-through to UI (already structured for card grid)        ║
╚═══════════════════════════════════════════════════════════════════════╝

Refinement Example (chat-only, short-circuits the pipeline):
  Turn 1: "Show me fintech in Europe"  → execute_search → full A–J → 6 co
  Turn 2: "Which ones are in London?"  → filter_context → in-memory only
                                          (no Block D, applies Block I to
                                           the existing result set)
  Turn 3: "Tell me more about Wise"    → generate_response → from
                                          shown_companies in session state
```

Parity invariant: a /browse request with the same canonical input as a
/chat request must produce the same (ordered) result set — the only
difference is the front-door adapter (LangGraph NLU vs UI filters) and
the back-door adapter (natural-language enrichment vs raw card data).

---

## 18. External Integrations

```
┌──────────────────────────────────────────────────────────────────────────┐
│                    EXTERNAL SYSTEMS MAP                                    │
│                                                                           │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  ┌─────────────┐  │
│  │ Google       │  │ Supabase     │  │ LiveKit      │  │ OpenAI      │  │
│  │ Gemini 2.5   │  │ (DB + Auth)  │  │ (Voice)      │  │ (Voice LLM) │  │
│  │              │  │              │  │              │  │             │  │
│  │ • Extraction │  │ • PostgreSQL │  │ • WebRTC     │  │ • Realtime  │  │
│  │ • Grounded   │  │ • JWT Auth   │  │ • Room mgmt  │  │   voice     │  │
│  │   search     │  │ • Row-level  │  │ • Token gen  │  │   model     │  │
│  │ • Enrichment │  │   security   │  │              │  │             │  │
│  └──────────────┘  └──────────────┘  └──────────────┘  └─────────────┘  │
│                                                                           │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  ┌─────────────┐  │
│  │ Sentry       │  │ PostHog      │  │ Apollo /     │  │ Resend      │  │
│  │ (Errors)     │  │ (Analytics)  │  │ Prospeo      │  │ (Email)     │  │
│  │              │  │              │  │ (Contacts)   │  │             │  │
│  │ • BE + FE    │  │ • Page views │  │ • Multi-     │  │ • Delivery  │  │
│  │ • Perf traces│  │ • Events     │  │   provider   │  │ • Webhooks  │  │
│  │ • 10% sample │  │ • No PII     │  │ • LinkedIn   │  │ • Tracking  │  │
│  │              │  │              │  │   fallback   │  │             │  │
│  └──────────────┘  └──────────────┘  └──────────────┘  └─────────────┘  │
└──────────────────────────────────────────────────────────────────────────┘
```

---

## 19. Hexagonal Architecture

The backend follows a Ports & Adapters pattern with five layers:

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
│                      (HTTP, middleware, authentication)       │
│                                                              │
└──────────────────────────────────────────────────────────────┘
```

### Import Rules

| Layer | Can Import From | Cannot Import From |
|-------|-----------------|-------------------|
| `graph/workflow/graph.py` | `graph/workflow/nodes/`, `core/`, `graph/state.py` | `services/` directly |
| `graph/workflow/nodes/` | `services/`, `core/`, `graph/components/` | — |
| `services/` | `core/`, `utils/` | `graph/` anything |

---

## 20. Key Design Decisions

| Decision | Rationale | Trade-off |
|----------|-----------|-----------|
| LangGraph over simple chains | Complex routing, checkpointing, multiple execution paths | Higher complexity |
| Ontology cache over pure LLM | Deterministic normalization, O(1) lookups, explainable | Requires maintenance |
| Multi-strategy search | No single strategy covers all query types | Longer response times |
| Supabase over custom DB | Managed Postgres, built-in auth, real-time | Vendor lock-in |
| Gemini 2.5 Flash | Grounded search, cost-effective, fast | Less capable for complex reasoning |
| CoreSearchService as SSOT | Prevents forked heuristics between chat and browse | Additional abstraction |
| App shell architecture | Consistent navigation, sidebar-driven UX | More complex routing |
| LiveKit for voice | Real-time bidirectional audio, room-based | Additional infra dependency |
| Sentry + PostHog | Full-stack error tracking + analytics | Two additional SaaS deps |

---

## 21. Current Limitations

| Limitation | Impact | Mitigation Path |
|------------|--------|-----------------|
| 91% of companies have NULL location_key | Location search misses most companies | Re-run import with location mapping |
| No live PredictLeads API integration | Job postings may be stale | Implement scheduled data refresh |
| required_skills are tags, not parsed skills | Skill matching is approximate | NLP-based skill extraction from descriptions |
| Single-region deployment | Latency for non-EU users | Multi-region Supabase, edge functions |
| LLM fallback latency | 3-5s when grounded search triggers | Caching, background pre-computation |
| Embeddings model English-only | MiniLM-L6-v2 — multilingual typo correction limited | Swap to multilingual-e5-small |
| Static graph ranking weights | P→I employment shares from ontology JSON, no live job signal | Planned SQ-3: blend with HiringSignalsService |
| HiringSignalsService not wired | Computed but not used in ranking or tiering | Planned M2b SQ-3 integration |

---

## 22. Metrics & Testing

### Metrics That Matter

| Metric | Target | Why |
|--------|--------|-----|
| Search relevance (precision@5) | >80% | Useful companies in top results |
| Turn classification accuracy | >90% | Correct routing prevents broken flows |
| Response latency (p95) | <3s | User experience threshold |
| Context retention across turns | 100% | No lost constraints = trust |
| LLM fallback rate | <20% | Lower = better ontology coverage |
| Sentry error rate | <1% | Production stability target |

### Test Strategy

| Category | Location | Purpose |
|----------|----------|---------|
| Invariant Tests | `tests/invariants/` | Must-pass boundary tests for routing, state |
| Unit Tests | `tests/unit/` | Service + middleware coverage |
| Integration Tests | `tests/integration/` | Voice agent and workflow integration |
| Manual Smoke Flows | 3 canonical flows | Multi-turn search, topic switch, Kanban |

---

*Last updated: April 17, 2026 (v8.8)*
