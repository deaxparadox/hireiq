# Career Advisor Bot — System Architecture

**Version:** 8.0 | **Last Updated:** 2026-03-11 | **Status:** Production-Ready

---

## Quick Visual Summary

```
┌──────────────────────────────────────────────────────────────────────────────┐
│                           CAREER ADVISOR BOT                                  │
│                                                                               │
│   USER ──► Landing Page ──► Auth Modal ──► /app/* Shell                      │
│                  │                            │                               │
│                  │                   Chat / Matches / Pipeline / Track        │
│                  │                            │                               │
│                  ▼ (optional)                 ▼                               │
│   ┌──────────────────┐  ┌───────────────────────────────────────────────┐   │
│   │  VOICE ONBOARD   │  │          FRONTEND  (Next.js 15 / React 19)    │   │
│   │  LiveKit + Akira │  │  App Shell · Chat · Cards · Kanban · Profile  │   │
│   └────────┬─────────┘  └──────────────────┬────────────────────────────┘   │
│            │                               │ REST + SSE                      │
│            │  ┌────────────────────────────▼────────────────────────────┐   │
│            └──►          BACKEND  (FastAPI / Python)                     │   │
│               │  Middleware Stack · LangGraph · Services · Ontology      │   │
│               └────────────────────────────┬────────────────────────────┘   │
│                                            │                                │
│   ┌────────────────────────────────────────▼────────────────────────────┐   │
│   │                  DATA  (Supabase + SQLite + JSON)                    │   │
│   │  Companies · Jobs · Profiles · Saved · Ontologies · Conversations   │   │
│   └─────────────────────────────────────────────────────────────────────┘   │
│                                                                              │
│   ┌─────────────────────────────────────────────────────────────────────┐   │
│   │                  OBSERVABILITY  (Sentry + PostHog)                   │   │
│   │  Error Tracking · Performance · Analytics · Page Views              │   │
│   └─────────────────────────────────────────────────────────────────────┘   │
│                                                                               │
└──────────────────────────────────────────────────────────────────────────────┘
```

---

## Table of Contents

1. [Technology Stack](#1-technology-stack)
2. [System Layers](#2-system-layers)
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
│                  Python 3.9+          Runtime              │
│                  LangGraph v3         Workflow engine       │
│                  Google Gemini 2.5    LLM (Flash)          │
│                                                            │
│  Data            Supabase (Postgres)  Companies, profiles  │
│                  SQLite               Conversation state   │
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
│  External        Prospeo              Contact discovery    │
│                  Apollo               Contact fallback     │
│                  Resend               Transactional email  │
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
│                     MIDDLEWARE STACK (6 layers)                        │
│   Security Headers → Request Size (1MB) → Rate Limiting (100/min)    │
│   → CORS → Error Handler (Sentry) → JWT Auth (JWKS RS256)           │
└───────────────────────────────┬──────────────────────────────────────┘
                                │
┌───────────────────────────────▼──────────────────────────────────────┐
│                         API LAYER (FastAPI)                            │
│   12 route files · /apiv1 prefix · liveness + readiness probes       │
│   /chat · /companies · /jobs · /contacts · /email · /livekit · ...   │
└───────────────────────────────┬──────────────────────────────────────┘
                                │
┌───────────────────────────────▼──────────────────────────────────────┐
│                      WORKFLOW LAYER (LangGraph)                        │
│   7 composite nodes · StatGraph v3 · conditional routing              │
│   Thin wrappers: read state → call service → write state              │
└───────────────────────────────┬──────────────────────────────────────┘
                                │
┌───────────────────────────────▼──────────────────────────────────────┐
│                      SERVICES LAYER (~27K LOC)                        │
│   Stateless · explicit inputs · typed returns · no state coupling     │
│                                                                       │
│   conversation/   search/   tiering/   intelligence/   enrichment/   │
│   extraction/     filtering/   contacts/   engage/   email/   user/  │
└───────────────────────────────┬──────────────────────────────────────┘
                                │
┌───────────────────────────────▼──────────────────────────────────────┐
│                         CORE + UTILS                                  │
│   ontology_cache · llm · search_context · embeddings · db_auth       │
│   enrichment_cache · field_coverage · metrics · routing_config        │
└───────────────────────────────┬──────────────────────────────────────┘
                                │
┌───────────────────────────────▼──────────────────────────────────────┐
│                         DATA LAYER                                    │
│   Supabase (companies, jobs, profiles, saved, shortlisted)            │
│   SQLite (conversation checkpoints)                                   │
│   JSON (13 ontology files)                                            │
└──────────────────────────────────────────────────────────────────────┘
```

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

### 3.4 Search Cascade

```
Phase 1: industry_key exact match
    │ (0 results?)
    ▼
Phase 1.5: ontology synonym expansion
    │ (0 results?)
    ▼
Phase 2: label-based fuzzy search (parallel variations)
    │ (< threshold?)
    ▼
Phase 3: LLM grounded search (Gemini + Google Search)
```

---

## 4. Ontology & Graph System

### 4.1 Taxonomy Files (13 files)

```
┌──────────────────────────────────────────────────────────────────┐
│                    PRIMARY TAXONOMIES (7 files)                    │
├──────────────────────────────────────────────────────────────────┤
│  industries.json      381 entries   NAICS 2022, NACE Rev.2.1    │
│  professions.json     586 entries   ISCO-08, O*NET 30.0         │
│  education.json       242 entries   ISCED-F 2013                │
│  skills.json          ~1000 skills  Custom taxonomy              │
│  languages.json       ~40 langs     ISO 639                      │
│  locations.json       500+ places   ISO 3166                     │
│  career_levels.json   12 levels     IC (6) + Management (6)     │
├──────────────────────────────────────────────────────────────────┤
│                   CROSS-DOMAIN MAPPINGS (5 files)                 │
├──────────────────────────────────────────────────────────────────┤
│  profession_to_industries.json     P → I    431 edges            │
│  industry_to_professions.json      I → P    reverse index        │
│  education_to_professions.json     E → P    education paths      │
│  education_to_industries.json      E → I    education paths      │
│  skill_profession_mappings.json    S → P    skill associations   │
├──────────────────────────────────────────────────────────────────┤
│  backfill_report.json              Ingestion diagnostics         │
├──────────────────────────────────────────────────────────────────┤
│  TOTAL SYNONYM LOOKUPS: 10,313                                   │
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

---

## 5. Services Architecture

### 5.1 Service Domains

```
┌──────────────────────────────────────────────────────────────────────────┐
│                       SERVICES LAYER (~27K LOC)                           │
├──────────────────────────────────────────────────────────────────────────┤
│                                                                           │
│  CONVERSATION (7 services)                                                │
│  ├── turn_classification   95% deterministic, 5% LLM fallback           │
│  ├── routing               hybrid routing decisions                      │
│  ├── context_memory        conversation memory management                │
│  ├── response              response orchestration                        │
│  ├── action_inference      infer user's intended action                  │
│  ├── reference_resolution  resolve "the second one" → index             │
│  └── semantic_analysis     semantic parsing of user messages             │
│                                                                           │
│  SEARCH (4 services)                                                      │
│  ├── core_search           unified search pipeline (/chat + /browse)     │
│  ├── job_matching          point-based job scoring                        │
│  ├── filter_service        hard/soft filter application                  │
│  └── industry_expansion    ontology-based industry broadening            │
│                                                                           │
│  INTELLIGENCE (6 services)                                                │
│  ├── career_graph          P→I, I→P, E→P, E→I, S→P graph walks          │
│  ├── graph_ranking         score companies via graph traversal           │
│  ├── career_intelligence   skill gaps, career paths, industry fit        │
│  ├── education_mappings    E→P, E→I education-based explanations         │
│  ├── positioning_advice    company-specific positioning tips (LLM)       │
│  └── profession_suggest    suggest related professions                   │
│                                                                           │
│  TIERING (2 services)                                                     │
│  ├── company_tiering       A/B/C tier classification                     │
│  └── company_validation    validate company identity invariants          │
│                                                                           │
│  ENRICHMENT (3 services)                                                  │
│  ├── company_enrichment    parallel LLM enrichment with caching          │
│  ├── company_display       format companies for frontend                 │
│  └── explainability        human-readable match explanations             │
│                                                                           │
│  EXTRACTION (3 services)                                                  │
│  ├── extraction            Gemini entity extraction                      │
│  ├── normalization         ontology-based canonicalization               │
│  └── query_rewrite         elliptical query expansion (multi-turn)       │
│                                                                           │
│  FILTERING (5 services)                                                   │
│  ├── fact_filter           binary include/exclude                        │
│  ├── location_filter       location-based filtering                      │
│  ├── language_filter       language-based filtering                      │
│  ├── level_filter          career level filtering                        │
│  └── constants + models    filter config and types                       │
│                                                                           │
│  CONTACTS (7 services)                                                    │
│  ├── contact_service       orchestrator with waterfall logic             │
│  ├── prospeo_provider      primary contact provider                      │
│  ├── apollo_provider       fallback contact provider                     │
│  ├── linkedin_fallback     LinkedIn search URL generation                │
│  ├── contact_inference     infer relevant contacts from signals          │
│  ├── job_signals           extract hiring signals from job descriptions  │
│  └── base_provider + protocol  provider abstraction                      │
│                                                                           │
│  ENGAGE (3 services)                                                      │
│  ├── email_draft           personalized outreach email generation (LLM)  │
│  ├── draft_context         build context for email drafts                │
│  └── prompt_templates      email generation templates                    │
│                                                                           │
│  EMAIL (3 services)                                                       │
│  ├── email_service         send emails via Resend                        │
│  ├── webhook_service       handle Resend delivery webhooks               │
│  └── constants + models    email config and types                        │
│                                                                           │
│  USER (3 services)                                                        │
│  ├── browse                profile-driven company browsing               │
│  ├── portfolio             portfolio generation (LLM)                    │
│  └── user_service          user management                               │
│                                                                           │
└──────────────────────────────────────────────────────────────────────────┘
```

### 5.2 Service Dependency Graph

```
company_enrichment
    ├──► positioning_advice (LLM)
    ├──► career_intelligence (ontology)
    ├──► explainability
    └──► enrichment_cache (24h TTL)

company_tiering
    └──► job_matching

career_graph
    └──► ontology JSON files (P→I, I→P, E→P, E→I, S→P)

graph_ranking
    └──► career_graph

contact_service
    ├──► prospeo_provider (primary)
    ├──► apollo_provider (fallback)
    └──► linkedin_fallback (last resort)

email_draft
    ├──► draft_context
    └──► LLM (Gemini)

core_search
    ├──► industry_expansion
    ├──► company_tiering
    └──► Supabase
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
GET  /apiv1/health   →  Liveness (200 if process alive, no dependency checks)
GET  /apiv1/ready    →  Readiness (503 if Supabase/Gemini/LiveKit down)
```

### 6.2 Route Files (12)

```
┌──────────────────────────────────────────────────────────────────────────┐
│                          API ROUTES                                       │
├──────────────────────────────────────────────────────────────────────────┤
│                                                                           │
│  chat_routes.py                                                           │
│  ├── POST   /chat/initialize          init or resume conversation        │
│  ├── POST   /chat                     process message through workflow   │
│  ├── GET    /chat/progress/{id}       SSE workflow progress stream       │
│  ├── GET    /conversation/{id}        get conversation history           │
│  └── DELETE /conversation/{id}        clear conversation                 │
│                                                                           │
│  companies_routes.py                                                      │
│  ├── POST   /api/companies/save       save company to kanban             │
│  ├── GET    /api/companies/saved      get saved companies                │
│  ├── GET    /api/companies/browse     profile-driven browsing            │
│  ├── GET    /api/companies/matches    curated profile matches            │
│  ├── PATCH  /api/companies/saved/{id}/status   update status             │
│  ├── DELETE /api/companies/saved/remove         unsave company           │
│  └── POST   /api/companies/{name}/jobs          get company jobs         │
│                                                                           │
│  jobs_routes.py                                                           │
│  ├── POST   /api/jobs/shortlist       add job to shortlist               │
│  ├── GET    /api/jobs/shortlist       get shortlisted jobs               │
│  ├── DELETE /api/jobs/shortlist/{id}  remove from shortlist              │
│  ├── DELETE /api/jobs/shortlist       bulk delete                        │
│  ├── POST   /api/jobs/connect-engage  networking guidance                │
│  └── POST   /api/jobs/track-intent    track apply/connect intent         │
│                                                                           │
│  contacts_routes.py                                                       │
│  ├── GET    /api/companies/{id}/contacts       contacts by company ID    │
│  ├── GET    /api/companies/by-name/{n}/contacts  contacts by name        │
│  ├── POST   /api/contacts/seed                 seed test contacts        │
│  └── GET    /api/contacts/linkedin-search      LinkedIn search URLs      │
│                                                                           │
│  engage_routes.py                                                         │
│  ├── POST   /engage/email-draft       generate outreach email            │
│  └── GET    /engage/health            health check                       │
│                                                                           │
│  email_routes.py                                                          │
│  ├── POST   /email/send               send email via Resend              │
│  ├── GET    /email/sent               get sent emails                    │
│  └── GET    /email/status             email service status               │
│                                                                           │
│  email_webhooks.py                                                        │
│  ├── POST   /webhooks/resend          Resend delivery webhook            │
│  └── GET    /webhooks/resend/health   webhook health                     │
│                                                                           │
│  tracking_routes.py                                                       │
│  ├── GET    /tracking/activities       list activities                    │
│  ├── POST   /tracking/activities       create activity                   │
│  ├── GET    /tracking/reminders        list reminders                    │
│  ├── POST   /tracking/reminders        create reminder                   │
│  ├── PATCH  /tracking/reminders/{id}   update reminder                   │
│  ├── DELETE /tracking/reminders/{id}   delete reminder                   │
│  ├── POST   /tracking/reminders/{id}/complete   mark complete            │
│  ├── POST   /tracking/reminders/{id}/snooze     snooze reminder          │
│  └── GET    /tracking/summary          tracking dashboard summary        │
│                                                                           │
│  portfolio_routes.py                                                      │
│  ├── POST   /portfolio/generate        generate portfolio                │
│  ├── POST   /portfolio/regenerate      regenerate (skip cache)           │
│  ├── GET    /portfolio/templates       list templates                    │
│  └── GET    /portfolio/preview/{id}    preview portfolio                 │
│                                                                           │
│  user_interactions_routes.py                                              │
│  ├── POST   /interactions/feedback     submit feedback                   │
│  ├── GET    /interactions/feedback/history   feedback history             │
│  ├── POST   /interactions/bookmarks    create bookmark                   │
│  ├── GET    /interactions/bookmarks    list bookmarks                    │
│  ├── PUT    /interactions/bookmarks/{id}   update bookmark               │
│  ├── DELETE /interactions/bookmarks/{id}   delete bookmark               │
│  └── POST   /interactions/reports      submit report                     │
│                                                                           │
│  livekit_routes.py                                                        │
│  └── POST   /api/livekit/token         generate LiveKit room token       │
│                                                                           │
│  admin_routes.py                                                          │
│  ├── GET    /admin/migration-status    DB migration status               │
│  ├── GET    /admin/deprecation-report  deprecated field report           │
│  ├── POST   /admin/set-role            set user role                     │
│  ├── GET    /admin/users               list all users                    │
│  ├── GET    /admin/audit-logs          audit log viewer                  │
│  └── GET    /admin/analytics           admin analytics                   │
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
│  /app/language            Language selector                │
│  /app/tasks              Tasks                            │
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
              │        ├── Settings / Language / Tasks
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
                   │        ├── Essential · Priorities · Resume · Skills
                   │        ├── Persona view · Portfolio view
                   │        ├── ResumeTab, PowerSkillsAssessment
                   │        └── AkiraOnboarding (voice, optional)
                   │
                   └── /app/{settings,help,language,tasks}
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
│  Visa sponsorship (explicit)       +2                     │
│  Visa sponsorship (from profile)   +1                     │
│  Work arrangement match            +2                     │
│                                                           │
│  THRESHOLD: score >= 2 → matching job                     │
└──────────────────────────────────────────────────────────┘
```

### 8.3 Graph Ranking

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

### 8.5 Unified Search Pipeline

```
/chat endpoint ──┐
                 ├──► execute_core_search()
/browse endpoint─┘        │
                          ▼
                  Input Shaping
                  (extract fields, merge profile)
                          │
                          ▼
                  Filter Strategy
                  (explicit → HARD, profile → SOFT)
                          │
                          ▼
                  Search Cascade
                  (exact → synonym → fuzzy → LLM)
                          │
                          ▼
                  Tier Classification (A/B/C)
                          │
                          ▼
                  Graph Ranking (if enabled)
                          │
                          ▼
                  Enrichment + Explanations
                          │
                          ▼
                  Tiered Results
```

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

### 9.2 Companies Schema (29 columns)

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
│  TABLE                  PURPOSE                     RLS             │
│  ─────                  ───────                     ───             │
│  companies              Company database (29 cols)  Public read     │
│  jobs                   Job listings                Public read     │
│  user_profiles          Extended profile (27 fields) User-scoped   │
│  user_assessments       Capability scores (8 dims)   User-scoped   │
│  saved_companies        Kanban saved companies       User-scoped   │
│  shortlisted_jobs       Jobs user wants to apply     User-scoped   │
│  conversation_sessions  Session tracking             User-scoped   │
│  interaction_logs       Analytics                    User-scoped   │
│  activities             Tracking activity timeline   User-scoped   │
│  reminders              Tracking reminders           User-scoped   │
│  user_feedback          User feedback submissions    User-scoped   │
│  user_bookmarks         User bookmarks               User-scoped   │
│  user_reports           User reports                  User-scoped   │
│                                                                      │
│  SQLite (local)         LangGraph conversation checkpoints           │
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

---

## 10. User Journey

```
┌──────────────────────────────────────────────────────────────────────────┐
│                         COMPLETE USER JOURNEY                             │
├──────────────────────────────────────────────────────────────────────────┤
│                                                                           │
│  1. DISCOVER                                                              │
│     Chat or Explore → AI returns companies with match scores              │
│     Graph ranking explains WHY each company fits                          │
│                   │                                                       │
│                   ▼                                                       │
│  2. SAVE                                                                  │
│     Click heart → company moves to Kanban (Interested column)             │
│                   │                                                       │
│                   ▼                                                       │
│  3. EXPLORE JOBS                                                          │
│     View Jobs → real job listings from DB, scored and tiered              │
│                   │                                                       │
│                   ▼                                                       │
│  4. SHORTLIST                                                             │
│     Add to Shortlist → job moves to Shortlist column                      │
│                   │                                                       │
│                   ▼                                                       │
│  5. CONNECT & ENGAGE                                                      │
│     Find contacts (Prospeo → Apollo → LinkedIn fallback)                  │
│     Generate personalized outreach emails                                 │
│     Send emails via Resend                                                │
│                   │                                                       │
│                   ▼                                                       │
│  6. TRACK                                                                 │
│     Status flow: interested → contacted → applied → interviewing → offer  │
│     Activity timeline + reminders                                         │
│                                                                           │
│  PROFILE LOOP (runs in parallel)                                          │
│  Chat reveals preferences → profile auto-enriches → better matches        │
│  Manual profile editing via 5-tab ProfileModal                            │
│  Portfolio generation from accumulated profile data                       │
│                                                                           │
└──────────────────────────────────────────────────────────────────────────┘
```

### 10.1 Contact Discovery Waterfall

```
Company domain
    │
    ▼
Prospeo API ──► found? ──► return contacts
    │
    ▼ (empty)
Apollo API ──► found? ──► return contacts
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
│                     REQUEST PROCESSING PIPELINE                           │
│                                                                           │
│  Incoming Request                                                        │
│       │                                                                   │
│       ▼                                                                   │
│  ┌─────────────────────────────┐                                         │
│  │  Security Headers           │  CSP, X-Frame-Options,                  │
│  │  (security_headers.py)      │  X-Content-Type-Options, HSTS           │
│  └──────────────┬──────────────┘                                         │
│                 ▼                                                         │
│  ┌─────────────────────────────┐                                         │
│  │  Request Size Validation    │  Reject body > 1MB (HTTP 413)           │
│  │  (request_size.py)          │                                         │
│  └──────────────┬──────────────┘                                         │
│                 ▼                                                         │
│  ┌─────────────────────────────┐                                         │
│  │  Rate Limiting              │  Global: 100 req/min per IP             │
│  │  (rate_limit.py + SlowAPI)  │  /chat/initialize: 10/min              │
│  └──────────────┬──────────────┘  Other endpoints: 60/min               │
│                 ▼                                                         │
│  ┌─────────────────────────────┐                                         │
│  │  CORS                       │  Origin: FRONTEND_URL                   │
│  │  (FastAPI CORSMiddleware)   │                                         │
│  └──────────────┬──────────────┘                                         │
│                 ▼                                                         │
│  ┌─────────────────────────────┐                                         │
│  │  Error Handler              │  Structured logging + Sentry capture    │
│  │  (error_handler.py)         │  Graceful error responses               │
│  └──────────────┬──────────────┘                                         │
│                 ▼                                                         │
│  ┌─────────────────────────────┐                                         │
│  │  JWT Authentication         │  JWKS RS256 (production)                │
│  │  (auth.py)                  │  Unverified decode (DEBUG=true)         │
│  └──────────────┬──────────────┘  24h JWKS cache, auto-refresh          │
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
│  GET /health  →  Liveness  (200 if process alive)          │
│  GET /ready   →  Readiness (checks Supabase, Gemini,       │
│                             LiveKit; 503 if any down)      │
└──────────────────────────────────────────────────────────┘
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
│                                    │  (927 lines)            │          │
│                                    │                         │          │
│                                    │  • OpenAI Realtime      │          │
│                                    │  • Profile extraction   │          │
│                                    │  • Supabase persistence │          │
│                                    └────────────────────────┘          │
│                                                                       │
│  FLOW:                                                                │
│  User clicks "Talk to Akira" → LiveKit room created →                │
│  Voice conversation → Profile fields extracted →                      │
│  Saved to user_profiles in Supabase                                   │
│                                                                       │
│  ENDPOINT: POST /api/livekit/token (token generation)                │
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
│      ├── sentry.client.config.ts  (browser errors)                   │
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
│   │   ├── rate_limit.py                 Rate limiting (100/min)
│   │   ├── request_size.py               Request size limit (1MB)
│   │   └── security_headers.py           CSP, X-Frame, HSTS
│   ├── models/                           Pydantic schemas
│   ├── ontologies/ (13 JSON files)       Taxonomy data
│   ├── routes/ (12 files)                API endpoints
│   │   └── livekit_routes.py             LiveKit token generation
│   ├── services/ (11 domains, ~27K LOC)  Business logic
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
│   │   │   └── {settings,help,...}       Other app pages
│   │   ├── auth/                         Login + Signup (legacy)
│   │   ├── about/                        About page
│   │   ├── admin/                        Admin pages
│   │   ├── error.tsx                     Error boundary (Sentry)
│   │   ├── not-found.tsx                 404 page
│   │   └── global-error.tsx              Global error handler
│   ├── components/
│   │   ├── auth/ (2)                     LoginModal, SignupModal
│   │   ├── analytics/ (1)               PostHogPageView
│   │   ├── providers/ (1)               PostHogProvider
│   │   ├── voice/ (3)                    AkiraOnboarding, AudioVisualizer
│   │   ├── chat/ (9)                     Chat UI
│   │   ├── opportunities/ (9)            Company cards
│   │   ├── dashboard/ (5)                Kanban board
│   │   ├── contacts/ (2)                 Contact cards
│   │   ├── engage/ (1)                   Email drafts
│   │   ├── email/ (1)                    Email status
│   │   ├── tracking/ (3)                 Activity + reminders (3 tabs)
│   │   ├── profile/ (3)                  Profile modal
│   │   ├── portfolio/ (5)                Portfolio + templates
│   │   ├── landing/ (4)                  LandingPage, LandingLayout, etc.
│   │   ├── sidebar/ (1)                  Navigation (icon sidebar)
│   │   ├── settings/ (6)                 Settings modals
│   │   └── ui/ (7)                       Shared UI (ConfirmModal, etc.)
│   ├── hooks/ (3)                        useAuth, useChat, useLiveKit
│   ├── contexts/ (2)                     AppShellContext, SettingsContext
│   ├── lib/
│   │   ├── config.ts                     API URL config
│   │   ├── analytics.ts                  PostHog helpers
│   │   ├── debugLog.ts                   Dev-only logging
│   │   ├── livekitApi.ts                 LiveKit API client
│   │   └── ...                           Supabase client, utils
│   ├── styles/ (7 CSS files)             Design system
│   ├── sentry.client.config.ts           Sentry browser config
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

---

## 17. Request Flow: Search Walkthrough

```
User: "Find me fintech startups in Amsterdam with visa sponsorship"
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────────┐
│ 1. EXTRACTION (Gemini LLM)                                          │
│    Raw terms: fintech, startups, Amsterdam, visa sponsorship        │
└─────────────────────────────────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────────┐
│ 2. NORMALIZATION (Ontology Cache)                                    │
│    fintech → "Financial Technology" + synonyms                      │
│    Amsterdam → location_id with country/region metadata             │
│    startups → company_type: "startup"                               │
└─────────────────────────────────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────────┐
│ 3. CONTEXT MEMORY                                                    │
│    Merge with existing SearchContext (accumulated constraints from   │
│    prior turns). Profile fallback for missing preferences.          │
└─────────────────────────────────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────────┐
│ 4. HYBRID ROUTING (Deterministic + LLM)                              │
│    Intent: search_companies | Confidence: 0.92                      │
└─────────────────────────────────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────────┐
│ 5. MULTI-STRATEGY SEARCH                                             │
│    Exact Match → Fuzzy Match → Semantic → LLM Grounded Search       │
│    Deduplicate → Intent Filter → 6-Factor Scoring → Rank           │
└─────────────────────────────────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────────┐
│ 6. TIERING (CompanyTieringService)                                   │
│    Tier A: Jobs matching target_role → strong fit                   │
│    Tier B: Jobs matching skills → potential fit                      │
│    Tier C: Company in right industry → exploratory                  │
└─────────────────────────────────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────────┐
│ 7. ENRICHMENT + RESPONSE                                             │
│    • Match reasons: "Your Python skills align with their stack"     │
│    • Positioning advice: "Emphasize your payments experience"       │
│    • Natural language summary + structured panel_data for UI        │
└─────────────────────────────────────────────────────────────────────┘

Refinement Example:
  Turn 1: "Show me fintech in Europe"    → execute_search → 6 companies
  Turn 2: "Which ones are in London?"    → filter_context → 3 companies (no DB query)
  Turn 3: "Tell me more about Wise"      → generate_response → from shown_companies
```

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
| `workflow_v3.py` | `nodes_v3/`, `core/`, `graph/state.py` | `domains/` directly |
| `nodes_v3/` | `domains/`, `core/`, `services/` | `graph/nodes/` (old) |
| `domains/` | `core/`, `services/`, `utils/` | `graph/` anything |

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

*Last updated: March 11, 2026 (v8.0)*
