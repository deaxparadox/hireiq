# Career Advisor Bot - Directory Structure

> **Version:** 6.0 | **Generated:** January 5, 2025
> **Purpose:** Complete project directory tree for developer reference

---

## Root Directory

```
career-advisor-bot/
├── backend/                    # Python FastAPI backend
├── frontend/                   # Next.js 15 React frontend
├── database/                   # SQL migration scripts
├── docs/                       # Project documentation
├── scripts/                    # Deployment and utility scripts
├── performance/                # Load testing (Locust)
├── .claude/                    # Claude Code settings
│
├── CLAUDE.md                   # Claude Code instructions (READ FIRST)
├── ARCHITECTURE.md             # High-level architecture overview
├── README.md                   # Project README
├── CHANGELOG.md                # Version history
├── directory_structure.md      # This file
├── requirements.txt            # Python dependencies
├── pyproject.toml              # Python project config
├── package.json                # Root npm config
└── .gitignore                  # Git ignore rules
```

---

## Backend (`backend/`)

```
backend/
├── main.py                         # FastAPI entry point + all API routes
├── pytest.ini                      # Pytest configuration
│
├── core/                           # Core infrastructure (8 files)
│   ├── llm.py                      # Gemini LLM configuration (centralized singleton)
│   ├── ontology_cache.py           # Domain ontology (9,200+ synonyms)
│   ├── ontology_adapter.py         # Ontology lookup utilities
│   ├── search_context.py           # SearchContext dataclass (SSOT)
│   ├── routing_config.py           # Centralized routing thresholds
│   ├── embeddings.py               # Sentence-transformers embeddings
│   ├── field_coverage.py           # Data-aware filtering (v5.0)
│   └── metrics.py                  # Telemetry and metrics
│
├── graph/                          # LangGraph workflow engine
│   ├── workflow_v3.py              # 7-node composite workflow
│   ├── state.py                    # ConversationState TypedDict
│   ├── state_validator.py          # State validation utilities
│   ├── memory.py                   # Conversation memory
│   ├── store.py                    # State persistence
│   │
│   ├── nodes_v3/                   # v3.1 Thin workflow wrappers (7 files)
│   │   ├── __init__.py
│   │   ├── ingest_and_prepare.py   # Entry point, user ID, state init
│   │   ├── extract_and_normalize.py # Extract → normalize → context
│   │   ├── decide_route.py         # Multi-factor routing decision
│   │   ├── execute_search.py       # Company search execution
│   │   ├── filter_context.py       # Filter existing results
│   │   ├── clarify_user.py         # Generate clarifications
│   │   └── generate_response.py    # Enrich + respond + telemetry
│   │
│   └── nodes/                      # Node wrappers (call services)
│       ├── extraction/             # Entity extraction (Gemini)
│       ├── normalization/          # Ontology normalization
│       ├── search/                 # Multi-strategy search
│       │   ├── strategies/         # exact, fuzzy, semantic, broad, llm
│       │   ├── processing/         # dedup, intent_filter
│       │   └── ranking/
│       ├── enrichment/             # Career intelligence enrichment
│       ├── response/               # Response generation
│       ├── context_memory/         # SearchContext management
│       ├── context_filter/         # Filter shown companies
│       ├── clarification/          # Clarification questions
│       ├── turn_utils/             # Turn classification
│       ├── user_check/             # User identification
│       ├── hybrid_routing/         # Routing decisions
│       ├── semantic_parser/        # Query analysis
│       ├── action_inference/       # Trajectory inference
│       ├── reference_resolver/     # "the first one" resolution
│       ├── feedback/               # Telemetry
│       └── state_lifecycle/        # State management
│
├── services/                       # Business logic services (SINGLE SOURCE OF TRUTH)
│   ├── turn_classification_service.py  # Turn type classification (1,100+ LOC)
│   ├── routing_service.py              # Hybrid routing decisions
│   ├── semantic_analysis_service.py    # Semantic pattern analysis
│   ├── action_inference_service.py     # Trajectory-based action inference
│   ├── reference_resolution_service.py # Company reference resolution
│   ├── filter_service.py               # Context filtering logic
│   ├── context_memory_service.py       # Context memory management
│   ├── user_service.py                 # User identity and state lifecycle
│   ├── response_service.py             # Response generation orchestration
│   ├── browse_service.py               # Browse endpoint logic
│   ├── company_display_service.py      # Company formatting
│   ├── company_enrichment_service.py   # LLM enrichment
│   ├── company_validation_service.py   # Company data validation
│   ├── company_tiering_service.py      # A/B/C tier classification
│   ├── career_intelligence_service.py  # Career insights
│   ├── career_graph_service.py         # P→I graph walks
│   ├── explainability_service.py       # Match explanations
│   ├── positioning_advice_service.py   # Career positioning
│   ├── portfolio_service.py            # Portfolio generation
│   └── job_matching_service.py         # Job matching logic
│
├── _deprecated/                    # Deprecated code (preserved for reference)
│   ├── README.md                   # Deprecation notes
│   └── services/
│       ├── grounded_job_service.py # Gemini grounded search (replaced by DB)
│       ├── live_job_checker.py     # Career page scraper (replaced by DB)
│       ├── serper_service.py       # Web search via Serper (replaced by DB)
│       └── job_extraction/         # ATS extraction utilities
│
├── models/                         # Pydantic models
│   ├── profile.py                  # User profile schema (27 fields)
│   ├── portfolio_schemas.py
│   └── user_interactions.py
│
├── routes/                         # API route modules
│   ├── portfolio_routes.py
│   └── user_interactions_routes.py
│
├── middleware/                     # FastAPI middleware
│   ├── auth.py                     # JWT authentication
│   └── error_handler.py            # Global error handling
│
├── config/                         # Configuration
│   └── settings.py                 # Pydantic settings
│
├── utils/                          # Utilities (10 files, ~2,960 LOC)
│   ├── db_auth.py                  # Database auth manager (914 LOC)
│   ├── behavioral_analysis.py      # Cross-session user analysis (503 LOC)
│   ├── state_validation.py         # State corruption detection (408 LOC)
│   ├── schema_management_cli.py    # Ontology CLI tool (337 LOC)
│   ├── flight_recorder.py          # JSONL trace logging (253 LOC)
│   ├── workflow_monitor.py         # SSE progress streaming (221 LOC)
│   ├── enrichment_cache.py         # 24h TTL LLM cache (173 LOC)
│   ├── profile_sanitizer.py        # Frontend sanitization (105 LOC)
│   ├── company_size.py             # Size category mapping (45 LOC)
│   └── __init__.py
│
├── ontologies/                     # Domain ontologies (JSON)
│   ├── industries.json             # 847 industries (NAICS, NACE)
│   ├── professions.json            # 550 roles (ISCO-08, O*NET)
│   ├── skills.json                 # 1,267 skill entries
│   ├── education.json              # 380 fields (ISCED-F 2013)
│   ├── languages.json              # 39 languages (ISO 639)
│   ├── locations.json              # 500+ locations (ISO 3166)
│   ├── career_levels.json          # 12 levels (IC + Management)
│   │
│   ├── profession_to_industries.json  # P→I graph edges
│   ├── industry_to_professions.json   # I→P graph edges
│   ├── education_to_professions.json  # E→P edges
│   ├── education_to_industries.json   # E→I edges
│   ├── skill_profession_mappings.json # S→P edges
│   │
│   ├── coverage_baseline.json      # Baseline coverage metrics
│   ├── coverage_report.json        # Current coverage
│   ├── audit_report.json           # Audit findings
│   └── schema_manager.py           # Schema utilities
│
├── tests/                          # Test suite
│   ├── conftest.py                 # Pytest fixtures
│   │
│   ├── invariants/                 # Must-pass boundary tests (8 files)
│   │   ├── test_clarification_boundary.py
│   │   ├── test_turn_classification_regression.py
│   │   ├── test_multiturn_regression.py
│   │   ├── test_state_schema_contract.py
│   │   ├── test_state_json_safety.py
│   │   ├── test_routing_helpers_signatures.py
│   │   ├── test_import_boundaries.py
│   │   └── test_ontology_scoring_invariants.py
│   │
│   ├── unit/                       # Unit tests
│   │   ├── test_turn_utils_contract.py
│   │   ├── test_turn_utils_ambiguity.py
│   │   ├── test_turn_utils_fallback.py
│   │   ├── test_industry_change.py
│   │   └── services/
│   │
│   ├── integration/                # Integration tests
│   │   ├── test_extraction_turn_classification.py
│   │   ├── test_context_awareness_comprehensive.py
│   │   ├── test_bess_multiturn.py
│   │   ├── test_concept_accuracy.py
│   │   └── test_conversation_bugs.py
│   │
│   ├── api/                        # API contract tests
│   ├── workflow/                   # Workflow tests
│   ├── e2e/                        # End-to-end tests
│   └── helpers/
│
├── migrations/                     # SQL migrations
│   └── *.sql
│
└── scripts/                        # Utility scripts
    ├── seed_companies.py
    └── seed_10_companies.py
```

---

## Frontend (`frontend/`)

```
frontend/
├── app/                            # Next.js 15 App Router
│   ├── page.tsx                    # Home page (MainLayout)
│   ├── layout.tsx                  # Root layout
│   ├── globals.css                 # Global styles
│   │
│   ├── auth/                       # Authentication pages
│   │   ├── login/page.tsx
│   │   └── signup/page.tsx
│   │
│   ├── landing/                    # Marketing landing page
│   │   └── page.tsx
│   │
│   └── admin/                      # Admin dashboard
│       ├── page.tsx
│       ├── users/page.tsx
│       └── audit-logs/page.tsx
│
├── components/                     # React components
│   │
│   ├── chat/                       # Chat interface
│   │   ├── ChatInterface.tsx       # Main chat orchestrator
│   │   ├── ChatInput.tsx           # Message input
│   │   ├── MessageBubble.tsx       # Message display
│   │   ├── InlineCompanyCard.tsx
│   │   ├── TypingIndicator.tsx
│   │   ├── WelcomeCard.tsx
│   │   ├── ActionBar.tsx
│   │   ├── MessageActions.tsx
│   │   ├── BreadcrumbsMenu.tsx
│   │   └── QuickActions.tsx
│   │
│   ├── opportunities/              # Company card components
│   │   ├── OpportunityCard.tsx     # Main card component
│   │   ├── OpportunityCardHeader.tsx
│   │   ├── OpportunityValueSection.tsx
│   │   ├── OpportunityDetailsSection.tsx
│   │   ├── OpportunityCardSkeleton.tsx
│   │   ├── TierBadge.tsx           # A/B/C tier display
│   │   └── types.ts
│   │
│   ├── dashboard/                  # Kanban board
│   │   ├── SavedCompaniesKanban.tsx
│   │   ├── KanbanCompanyList.tsx
│   │   ├── KanbanShortlistPanel.tsx
│   │   ├── KanbanJobsPanel.tsx
│   │   └── KanbanNetworkingPanel.tsx
│   │
│   ├── layout/                     # Layout components
│   │   └── MainLayout.tsx
│   │
│   ├── sidebar/                    # Navigation
│   │   └── Sidebar.tsx
│   │
│   ├── profile/                    # Profile management
│   │   ├── ProfileModal.tsx
│   │   ├── ResumeTab.tsx
│   │   └── PowerSkillsAssessment.tsx
│   │
│   ├── portfolio/                  # Portfolio generation
│   │   ├── PortfolioRenderer.tsx
│   │   └── templates/
│   │       ├── EngineerTemplate.tsx
│   │       ├── ManagerTemplate.tsx
│   │       ├── DesignerTemplate.tsx
│   │       └── DynamicTemplate.tsx
│   │
│   ├── settings/                   # Settings modals
│   │   ├── SettingsModal.tsx
│   │   ├── DiscoverModal.tsx
│   │   ├── HelpModal.tsx
│   │   ├── TasksModal.tsx
│   │   ├── UpgradePlanModal.tsx
│   │   └── LanguageSelector.tsx
│   │
│   ├── landing/                    # Landing page sections
│   │   ├── HeroSection.tsx
│   │   ├── HowItWorksSection.tsx
│   │   ├── WhyBetterSection.tsx
│   │   ├── ProductPreviewSection.tsx
│   │   ├── PricingSection.tsx
│   │   ├── SocialProofSection.tsx
│   │   ├── FinalCTASection.tsx
│   │   ├── Navbar.tsx
│   │   └── MockUIVisual.tsx
│   │
│   └── ui/                         # Reusable UI primitives
│       ├── LoadingSpinner.tsx
│       ├── CircularProgress.tsx
│       └── Toast.tsx
│
├── types/                          # TypeScript types
│   └── index.ts
│
├── hooks/                          # Custom React hooks
│   ├── useChat.ts
│   └── useAuth.ts
│
├── contexts/                       # React contexts
│   └── SettingsContext.tsx
│
├── lib/                            # Utilities
│   ├── supabase.ts
│   └── userInteractionsApi.ts
│
├── styles/                         # CSS files
│   ├── base.css
│   ├── components.css
│   ├── animations.css
│   ├── tokens.css
│   ├── utilities.css
│   ├── Sidebar.css
│   └── Portfolio.css
│
├── e2e/                            # Playwright E2E tests
│   ├── smoke.spec.ts
│   └── examples.spec.ts
│
├── public/                         # Static assets
│
├── package.json
├── tsconfig.json
├── next.config.ts
├── postcss.config.mjs
└── playwright.config.ts
```

---

## Database (`database/`)

```
database/
├── README.md
├── init.sql                        # Initial schema
│
├── 001_create_saved_companies.sql
├── 002_create_shortlisted_jobs.sql
├── 003_add_profile_fields.sql
│
├── company_enhancements.sql
├── job_seeker_priority_enhancements.sql
├── auth_migration.sql
├── audit_functions.sql
│
└── *.sql                           # Additional migrations
```

---

## Documentation (`docs/`)

```
docs/
├── README.md
├── SYSTEM_OVERVIEW.md              # Architecture documentation (v3.1)
│
├── architecture-and-integrity/     # Architecture & test docs
│   ├── ARCHITECTURE_STATUS_AND_TEST_STRATEGY.md
│   ├── CODE_INTEGRITY_RULES.md
│   └── MAINTAINABILITY_SPOTCHECK.md
│
├── ADMIN_ACCESS.md
├── ADMIN_FEATURES.md
├── BACKEND_REFACTOR_ANALYSIS.md
├── FUTURE_DIRECTORY_REORG_PLAN.md
│
├── EVENT_AGGREGATION_IMPLEMENTATION.md  # Future proposal
└── JOB_SCRAPING_PROPOSAL.md             # Future proposal
```

---

## Scripts (`scripts/`)

```
scripts/
├── deploy.sh                       # Deployment script
├── stop.sh                         # Stop services
├── backup.sh                       # Database backup
└── health-check.sh                 # Health monitoring
```

---

## Key File Counts

| Directory | Files | LOC | Purpose |
|-----------|-------|-----|---------|
| `backend/core/` | 8 | ~1,200 | Core infrastructure (LLM, ontology, embeddings) |
| `backend/graph/nodes_v3/` | 7 | ~500 | v3 thin workflow wrappers |
| `backend/graph/nodes/` | 40+ | ~3,000 | Node wrappers (call services) |
| `backend/services/` | 20+ | ~12,000 | Business logic (SINGLE SOURCE OF TRUTH) |
| `backend/utils/` | 10 | ~2,960 | Utilities and helpers |
| `backend/_deprecated/services/` | 4 | - | Deprecated (Serper, grounded job) |
| `backend/ontologies/` | 18 | - | Domain ontology JSON files |
| `backend/tests/invariants/` | 8 | - | Must-pass boundary tests |
| `frontend/components/` | 50+ | ~8,000 | React components |
| `database/` | 20+ | - | SQL migrations |
| `docs/` | 12+ | - | Documentation |

---

## Architecture Summary

```
v6.0 Services-First Architecture:

  workflow_v3.py (StateGraph - 7 nodes)
        │
        ▼
  nodes_v3/ (thin wrappers, 7 files)
        │
        ▼
  services/ (20+ files, ~12,000 LOC)
  └── SINGLE SOURCE OF TRUTH
      ├── turn_classification_service.py (1,100+ LOC)
      ├── routing_service.py
      ├── semantic_analysis_service.py
      ├── action_inference_service.py
      ├── reference_resolution_service.py
      ├── filter_service.py
      ├── response_service.py
      └── ...
        │
        ▼
  graph/nodes/ (thin wrappers)
  └── State mutation wrappers
      that call services
        │
        ▼
  core/ (8 files) + utils/ (10 files)
  └── ontology_cache (9,200+ synonyms)
  └── field_coverage (data-aware filtering)
```

**Key Principles:**
1. `services/` contains ALL business logic (stateless, typed results)
2. `nodes_v3/` orchestrates workflow, calls services directly
3. `graph/nodes/` provides backward-compatible wrappers that call services
4. No `domains/` directory - logic consolidated in services (v6.0)

---

*Last updated: January 5, 2025*
