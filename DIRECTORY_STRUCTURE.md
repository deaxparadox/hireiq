# Career Advisor Bot - Directory Structure

> **Generated:** December 15, 2024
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
├── TODO.md                     # Active tasks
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
├── core/                           # Core infrastructure
│   ├── llm.py                      # Gemini LLM configuration (centralized)
│   ├── ontology_cache.py           # Domain ontology (9,200+ synonyms)
│   ├── search_context.py           # SearchContext dataclass
│   ├── routing_config.py           # Centralized routing thresholds
│   ├── embeddings.py               # Sentence-transformers embeddings
│   └── metrics.py                  # Telemetry and metrics
│
├── graph/                          # LangGraph workflow engine
│   ├── workflow_v3.py              # 7-node composite workflow
│   ├── state.py                    # ConversationState TypedDict
│   ├── state_validator.py          # State validation utilities
│   ├── memory.py                   # Conversation memory
│   ├── store.py                    # State persistence
│   │
│   └── nodes/                      # Workflow nodes
│       ├── extraction/             # Entity extraction (Gemini)
│       │   ├── extraction.py       # Main extraction logic
│       │   ├── extraction_llm.py   # LLM extraction calls
│       │   ├── extraction_predetect.py
│       │   ├── extraction_postprocess.py
│       │   ├── extraction_validate.py
│       │   ├── extraction_context.py
│       │   ├── extraction_dimensions.py
│       │   ├── sanitize.py
│       │   └── types.py
│       │
│       ├── normalization/          # Ontology normalization
│       │   ├── normalization.py    # Main normalization
│       │   ├── normalization_cached.py
│       │   ├── normalization_llm.py
│       │   ├── normalization_strategies.py
│       │   ├── normalization_enrichment.py
│       │   ├── normalization_completion.py
│       │   └── normalization_types.py
│       │
│       ├── search/                 # Multi-strategy search
│       │   ├── companies.py        # Main company search
│       │   ├── config.py           # Search configuration
│       │   ├── scoring.py          # 6-factor relevance scoring
│       │   ├── post_context.py     # Post-search context update
│       │   ├── events.py           # Event search
│       │   ├── legacy.py           # Legacy search code
│       │   ├── utils.py
│       │   │
│       │   ├── strategies/         # Search strategies
│       │   │   ├── exact.py        # Exact match
│       │   │   ├── fuzzy.py        # Fuzzy match
│       │   │   ├── semantic.py     # pgvector semantic
│       │   │   ├── broad.py        # Broad search
│       │   │   ├── llm_fallback.py # Gemini grounded search
│       │   │   ├── filters.py      # Query filters
│       │   │   └── helpers.py
│       │   │
│       │   ├── processing/         # Result processing
│       │   │   ├── dedup.py        # Deduplication
│       │   │   └── intent_filter.py # PRODUCER vs USER intent
│       │   │
│       │   └── ranking/            # Result ranking
│       │
│       ├── enrichment/             # Career intelligence enrichment
│       │   └── enrichment.py
│       │
│       ├── response/               # Response generation
│       │   └── response.py         # NL response + panel_data
│       │
│       ├── context_memory/         # SearchContext management
│       │   └── context_memory.py
│       │
│       ├── context_filter/         # Filter shown companies
│       │   └── context_filter.py
│       │
│       ├── clarification/          # Clarification questions
│       │   └── clarification.py
│       │
│       ├── turn_utils/             # Turn classification
│       │   └── turn_utils.py       # Deterministic + LLM fallback
│       │
│       ├── user_check/             # User identification
│       │   └── user_check.py
│       │
│       ├── hybrid_routing/         # Routing decisions
│       │   └── hybrid_routing.py
│       │
│       ├── semantic_parser/        # Query analysis
│       │   └── semantic_parser.py
│       │
│       ├── action_inference/       # Trajectory inference
│       │   └── action_inference.py
│       │
│       ├── reference_resolver/     # "the first one" resolution
│       │   └── reference_resolver.py
│       │
│       ├── feedback/               # Telemetry
│       │   └── feedback.py
│       │
│       ├── state_lifecycle/        # State management
│       │   └── state_lifecycle.py
│       │
│       ├── README.md
│       └── TURN_CLASSIFICATION.md
│
├── services/                       # Business logic services
│   ├── company_display_service.py  # Company formatting
│   ├── company_enrichment_service.py # LLM enrichment
│   ├── company_validation_service.py
│   ├── career_intelligence_service.py
│   ├── explainability_service.py   # Match explanations
│   ├── positioning_advice_service.py
│   ├── portfolio_service.py        # Portfolio generation
│   ├── grounded_job_service.py     # Job search
│   ├── live_job_checker.py
│   ├── serper_service.py           # Web search
│   │
│   └── job_extraction/             # Job scraping
│       ├── ats_extractors.py
│       ├── readability_extractor.py
│       └── url_filters.py
│
├── models/                         # Pydantic models
│   ├── profile.py                  # User profile schema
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
├── utils/                          # Utilities
│   ├── db_auth.py                  # Database auth manager
│   ├── profile_sanitizer.py
│   ├── behavioral_analysis.py
│   ├── workflow_monitor.py
│   ├── state_validation.py
│   ├── enrichment_cache.py
│   └── schema_management_cli.py
│
├── ontologies/                     # Domain ontologies (JSON)
│   ├── industries.json             # 150+ industries
│   ├── professions.json            # 200+ professions
│   ├── skills.json                 # 1,267 skill entries
│   ├── languages.json              # 39 languages
│   ├── locations.json              # Geographic data
│   ├── education.json
│   ├── career_levels.json
│   ├── profession_to_industries.json
│   ├── industry_to_professions.json
│   ├── education_to_professions.json
│   ├── education_to_industries.json
│   ├── skill_profession_mappings.json
│   ├── schema_manager.py
│   ├── ontology_validator.py
│   └── validation_report.json
│
├── tests/                          # Test suite
│   ├── conftest.py                 # Pytest fixtures
│   ├── README.md
│   │
│   ├── invariants/                 # Must-pass boundary tests
│   │   ├── test_clarification_boundary.py
│   │   ├── test_turn_classification_regression.py
│   │   ├── test_multiturn_regression.py
│   │   ├── test_state_schema_contract.py
│   │   ├── test_state_json_safety.py
│   │   └── test_routing_helpers_signatures.py
│   │
│   ├── unit/                       # Unit tests
│   │   ├── test_turn_utils_contract.py
│   │   ├── test_turn_utils_ambiguity.py
│   │   ├── test_turn_utils_fallback.py
│   │   ├── test_industry_change.py
│   │   └── services/
│   │       └── test_career_intelligence_service.py
│   │
│   ├── integration/                # Integration tests
│   │   ├── test_extraction_turn_classification.py
│   │   ├── test_context_awareness_comprehensive.py
│   │   ├── test_bess_multiturn.py
│   │   ├── test_concept_accuracy.py
│   │   ├── test_comprehensive_conversations.py
│   │   └── test_conversation_bugs.py
│   │
│   ├── api/                        # API contract tests
│   │   └── test_chat_contracts.py
│   │
│   ├── workflow/                   # Workflow tests
│   │   └── test_golden_conversations.py
│   │
│   ├── e2e/                        # End-to-end tests
│   │   └── test_golden_smoke_flows.py
│   │
│   └── helpers/
│       └── conversation_runner.py
│
├── migrations/                     # SQL migrations
│   ├── 001_delete_phantom_columns.sql
│   └── rename_target_company_to_target_company_type.sql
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
│   ├── CLAUDE.md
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
│   ├── CLAUDE.md
│   │
│   ├── chat/                       # Chat interface
│   │   ├── ChatInterface.tsx       # Main chat orchestrator
│   │   ├── ChatInput.tsx           # Message input
│   │   ├── MessageBubble.tsx       # Message display
│   │   ├── InlineCompanyCard.tsx   # Company card wrapper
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
│   │   └── types.ts                # Card type definitions
│   │
│   ├── dashboard/                  # Kanban board
│   │   ├── SavedCompaniesKanban.tsx # Orchestration (~855 lines)
│   │   ├── KanbanCompanyList.tsx    # Interested column
│   │   ├── KanbanShortlistPanel.tsx # Shortlist column
│   │   ├── KanbanJobsPanel.tsx      # Jobs panel
│   │   └── KanbanNetworkingPanel.tsx # Connect & Engage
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
│   │   ├── DiscoverModal.tsx       # Browse companies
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
│   └── index.ts                    # Centralized types (Company, Message, PanelData, ProfileData)
│
├── hooks/                          # Custom React hooks
│   ├── useChat.ts                  # Chat state management
│   └── useAuth.ts                  # Supabase authentication
│
├── contexts/                       # React contexts
│   └── SettingsContext.tsx
│
├── lib/                            # Utilities
│   ├── supabase.ts                 # Supabase client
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
│   ├── examples.spec.ts
│   ├── README.md
│   ├── SETUP.md
│   ├── QUICKREF.md
│   └── TEST_SUMMARY.md
│
├── public/                         # Static assets
│   ├── file.svg
│   ├── globe.svg
│   ├── next.svg
│   ├── vercel.svg
│   └── window.svg
│
├── package.json
├── tsconfig.json
├── next.config.ts
├── postcss.config.mjs
├── playwright.config.ts
└── README.md
```

---

## Database (`database/`)

```
database/
├── README.md
├── init.sql                        # Initial schema
│
├── 001_create_saved_companies.sql  # Saved companies table
├── 002_create_shortlisted_jobs.sql # Shortlisted jobs table
├── 003_add_profile_fields.sql      # Profile enhancements
│
├── company_enhancements.sql        # Company table updates
├── rollback_company_enhancements.sql
├── job_seeker_priority_enhancements.sql
├── job_seeker_priority_data.sql
├── rollback_job_seeker_priorities.sql
│
├── auth_migration.sql              # Authentication
├── audit_functions.sql             # Audit logging
│
├── add_text_columns.sql
├── add_missing_folder_columns.sql
├── add_conversation_foreign_keys.sql
├── fix_conversation_function_types_v2.sql
├── fix_interaction_logs_foreign_key.sql
│
├── create_conversation_functions.sql
├── simple_conversation_fields.sql
├── custom_enhanced_data.sql
│
├── SAFE_user_interactions.sql
└── SIMPLE_user_interactions.sql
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
│   ├── CODE_INTEGRITY_CHECKLIST.md
│   ├── CODE_INTEGRITY_RULES.md
│   ├── TEST_COVERAGE_ANALYSIS.md
│   ├── STATIC_ANALYSIS_REPORT.md
│   └── MAINTAINABILITY_SPOTCHECK.md
│
├── ADMIN_ACCESS.md                 # Admin panel docs
├── ADMIN_FEATURES.md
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

## Performance (`performance/`)

```
performance/
└── locustfile.py                   # Load testing with Locust
```

---

## Key File Counts

| Directory | Files | Purpose |
|-----------|-------|---------|
| `backend/graph/nodes/` | 40+ | Workflow node implementations |
| `backend/services/` | 15 | Business logic services |
| `backend/ontologies/` | 15 | Domain ontology JSON files |
| `backend/tests/` | 30+ | Test suite |
| `frontend/components/` | 45+ | React components |
| `database/` | 20+ | SQL migrations |
| `docs/` | 10+ | Documentation |

---

*Last updated: December 15, 2024*
