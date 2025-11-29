# CLAUDE.md

🚨🚨🚨 **CLAUDE CODE: MANDATORY FIRST STEP FOR ALL PYTHON OPERATIONS** 🚨🚨🚨

**BEFORE EVERY SINGLE PYTHON COMMAND/TEST/SERVER START:**
1. Check directory: `pwd` (must be `/Users/amritabhui/Desktop/career-advisor-bot/backend`)
2. Navigate if needed: `cd backend` 
3. ACTIVATE VENV: `source venv/bin/activate`
4. THEN run your Python command

**YOU HAVE MADE THIS MISTAKE MULTIPLE TIMES. NEVER SKIP THIS STEP AGAIN.**

---

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 🚨 IMPORTANT: Required Reading Before Starting Any Task

**Before working on any task in this repository, you MUST read these documentation files in this order:**

1. **Root Documentation (ALWAYS READ FIRST):**
   - `CLAUDE.md` (this file) - Project overview and architecture
   - `CHANGELOG.md` - Recent changes and project evolution context

2. **Module-Specific Documentation (READ FOR RELEVANT MODULES):**
   - `backend/graph/CLAUDE.md` - LangGraph workflow system
   - `backend/services/CLAUDE.md` - Business logic services
   - `backend/utils/CLAUDE.md` - Utility functions and helpers
   - `backend/middleware/CLAUDE.md` - FastAPI middleware
   - `backend/models/CLAUDE.md` - Data models and schemas
   - `backend/routes/CLAUDE.md` - API route definitions
   - `frontend/components/CLAUDE.md` - React components
   - `frontend/app/CLAUDE.md` - Next.js App Router

**Why This Matters:**
- Saves time by understanding existing patterns before reading code
- Prevents reinventing existing functionality
- Ensures consistency with established architectural decisions
- Provides context about recent changes and their rationale
- Gives you the "big picture" before diving into specific files

**Workflow:**
1. Start with root CLAUDE.md + CHANGELOG.md
2. Read relevant module CLAUDE.md files based on your task
3. Then examine specific code files with full context
4. Update CHANGELOG.md when making changes
5. Update relevant CLAUDE.md files if adding new patterns

Critical Rules : Code Review & Improvement 1. Do not delete or shorten functions unless explicitly requested. 2. Never make structural changes without explaining the reason for each change first. 3. For every change, add a short comment explaining why you did it. 4. Make only the specific, targeted changes I request—do not refactor unrelated code. 5. If uncertain about a section, ask for clarification before changing it

🚨 **VIRTUAL ENVIRONMENT RULE - NEVER FORGET THIS:**
**BEFORE running ANY Python command, test, or server:**
1. `cd backend` 
2. `source venv/bin/activate` 
3. Then run your command
**NO EXCEPTIONS. This rule applies to ALL Python execution in this project.**

🚨 **CRITICAL: Gemini Configuration Anti-Pattern - NEVER DO THIS:**
**When adding new endpoints that use Google Gemini:**
- ❌ **NEVER** call `genai.configure()` in individual endpoints or functions
- ❌ **NEVER** create multiple Gemini configuration instances
- ✅ **ALWAYS** use the existing configuration from `backend/core/llm.py`
- ✅ **ALWAYS** import and use pre-configured model instances

**Why This Matters:**
Duplicate `genai.configure()` calls create global state pollution that causes search context contamination between different API endpoints. This was the root cause of a critical bug where "Show me companies in semiconductor" returned mechanical engineering companies due to previous search context bleeding through shared Gemini configuration state.

**Correct Pattern:**
```python
# ❌ WRONG - Don't do this in endpoints
import google.generativeai as genai
genai.configure(api_key=os.getenv("GOOGLE_API_KEY"))
model = GenerativeModel('gemini-2.5-flash')

# ✅ CORRECT - Use centralized LLM instances
from core.llm import llm, structured_llm, grounded_search_model

# For normal chat/generation tasks
response = await llm.ainvoke("Your prompt here")

# For structured extraction (lower temperature)
response = await structured_llm.ainvoke("Extract structured data...")

# For grounded search (web search capabilities)
response = grounded_search_model.generate_content("Search for real data...")
```

## 📚 Documentation Index

This project has comprehensive module-specific documentation to help you understand each component:

### Backend Documentation
| Module | File | Purpose |
|--------|------|---------|
| Workflow Engine | `backend/graph/CLAUDE.md` | LangGraph workflow, nodes, state management |
| Business Logic | `backend/services/CLAUDE.md` | Company display, portfolio generation, transition intelligence |
| Utilities | `backend/utils/CLAUDE.md` | Database auth, profile sanitization, behavioral analysis |
| Middleware | `backend/middleware/CLAUDE.md` | Authentication, error handling, performance monitoring |
| Data Models | `backend/models/CLAUDE.md` | Pydantic schemas, validation, serialization |
| API Routes | `backend/routes/CLAUDE.md` | FastAPI routers, endpoint organization |

### Frontend Documentation
| Module | File | Purpose |
|--------|------|---------|
| Components | `frontend/components/CLAUDE.md` | React components, UI patterns, styling |
| App Router | `frontend/app/CLAUDE.md` | Next.js pages, layouts, authentication |

### Project Documentation
| File | Purpose |
|------|---------|
| `CLAUDE.md` | This file - project overview and entry point |
| `CHANGELOG.md` | Project evolution, recent changes, architectural decisions |

**Quick Navigation:**
- 🔄 Working with workflows? → `backend/graph/CLAUDE.md`
- 🎨 Building UI components? → `frontend/components/CLAUDE.md`
- 🔌 Adding API endpoints? → `backend/routes/CLAUDE.md`
- 📊 Processing data? → `backend/services/CLAUDE.md`
- 🔧 Need utilities? → `backend/utils/CLAUDE.md`

## Architecture Overview

This is a sophisticated career advisor bot built with LangGraph, Google Gemini LLM, and Supabase. The system features a multi-node workflow orchestration with intelligent routing, persistent memory, and comprehensive observability.

### Core Components

- **Backend**: Python FastAPI application with enhanced LangGraph workflow engine
- **Frontend**: Next.js 15 React application with TypeScript and Tailwind CSS
- **Database**: Supabase PostgreSQL with local SQLite fallback for conversation state
- **LLM**: Google Gemini 2.5 Flash for entity extraction, natural language understanding, and grounded search
- **Workflow**: LangGraph StateGraph with 15+ specialized nodes including contextual routing system
- **Semantic Processing**: Sentence-transformers for contextual understanding and reference resolution

### Key Architecture Files

- `backend/main.py` - FastAPI application entry point with comprehensive API endpoints
- `backend/graph/workflow_refactored.py` - Enhanced LangGraph workflow with node execution tracking
- `backend/graph/state.py` - Conversation state management and types
- `backend/graph/nodes/` - Individual workflow nodes (extraction, routing, search, etc.)
- `frontend/app/` - Next.js application structure with chat interface

## Development Commands

### Backend Development

**🚨 CRITICAL: Proper Server Startup Process (ALWAYS FOLLOW THIS SEQUENCE):**
**NEVER run Python commands without activating the virtual environment first!**

```bash
# 1. Kill any processes on ports 8000, 8001
lsof -ti:8000 | xargs kill -9 2>/dev/null || true
lsof -ti:8001 | xargs kill -9 2>/dev/null || true

# 2. Navigate to backend directory
cd backend

# 3. Activate virtual environment (ABSOLUTELY REQUIRED - NO EXCEPTIONS)
source venv/bin/activate

# 4. Start the development server
python main.py
```

**⚠️ FOR ALL PYTHON COMMANDS (tests, scripts, server):**
```bash
cd backend
source venv/bin/activate  # NEVER SKIP THIS STEP
<your python command here>
```

Alternative using make:
```bash
# After killing ports and activating venv
make dev
```

Run tests:
```bash
# All tests
make test

# Unit tests only
make test-unit

# Integration tests only
make test-integration
```

Code quality checks:
```bash
# Run all linting
make lint

# Format code
make format

# Type checking
make type-check
```

### Frontend Development

Start the frontend development server:
```bash
cd frontend
npm run dev
```

Build for production:
```bash
npm run build
```

Run linting:
```bash
npm run lint
```

### Full Stack Development

For full stack development, run both backend and frontend separately:
```bash
# Backend (Terminal 1)
cd backend
source venv/bin/activate
python main.py

# Frontend (Terminal 2)  
cd frontend
npm run dev
```

## Workflow Architecture

The application uses a sophisticated LangGraph workflow with contextual routing and multi-factor decision making:

```
check_user → extraction → normalization → context_memory → semantic_parser → action_inference → reference_resolver → hybrid_routing → [search|context_filter|enrichment|clarification|response_generation] → response_generation → feedback → END
```

### Key Workflow Nodes

#### Core Processing Nodes
1. **check_user** (`backend/graph/nodes/user_check.py`) - Identify returning vs new users
2. **extraction** (`backend/graph/nodes/extraction.py`) - Extract intent and entities using Gemini
3. **normalization** (`backend/graph/nodes/normalization.py`) - Normalize fields using schema manager
4. **context_memory** (`backend/graph/nodes/context_memory.py`) - Manage conversation state

#### New Contextual Routing Nodes
5. **semantic_parser** (`backend/graph/nodes/semantic_parser.py`) - Analyze user queries using embeddings and pattern matching
6. **action_inference** (`backend/graph/nodes/action_inference.py`) - Trajectory-based decision making from conversation history
7. **reference_resolver** (`backend/graph/nodes/reference_resolver.py`) - Resolve user references to shown companies
8. **hybrid_routing** (`backend/graph/nodes/hybrid_routing.py`) - Multi-factor routing combining intent, semantics, and context

#### Action Execution Nodes
9. **search** (`backend/graph/nodes/search.py`) - Multi-strategy company search
10. **context_filter** (`backend/graph/nodes/context_filter.py`) - Apply filters to existing results without re-searching
11. **clarification** (`backend/graph/nodes/clarification.py`) - Generate clarification requests
12. **enrichment** (`backend/graph/nodes/enrichment.py`) - Enrich search results with context
13. **response** (`backend/graph/nodes/response.py`) - Generate contextual natural language responses
14. **feedback** (`backend/graph/nodes/feedback.py`) - Process interaction feedback

#### Legacy Nodes (Backward Compatibility)
15. **routing** (`backend/graph/nodes/routing.py`) - Legacy intent-based routing for fallback

### Profile Management System

The system features a sophisticated profile management approach:

- **Pending Suggestions**: Profile updates are collected as suggestions requiring user approval
- **Intent-based Updates**: Different handling for `share_info` vs `search_companies` intents  
- **User Approval Flow**: All profile changes require explicit user confirmation via `/profile/approve-suggestion` endpoint
- **No Auto-sync**: Profile updates only persist to database after user approval

## Configuration

### Environment Variables

Required environment variables (create `.env` in `backend/` directory):

```env
# Required - Google Gemini API
GOOGLE_API_KEY=your_google_api_key_here

# Optional - Supabase (will use local fallback if not provided)
SUPABASE_URL=your_supabase_url
SUPABASE_ANON_KEY=your_supabase_anon_key

# Optional - LangSmith Observability
LANGSMITH_API_KEY=your_langsmith_api_key
LANGSMITH_PROJECT=career-advisor-bot

# Application Settings
DEBUG=true
FRONTEND_URL=http://localhost:3000
DATABASE_URL=sqlite:///career_advisor.db
```

### Dependencies

Backend uses Python 3.9+ with key dependencies:
- FastAPI for API framework
- LangGraph for workflow orchestration
- LangChain for LLM integration
- Google Generative AI for Gemini access
- Supabase for database operations
- AsyncSQLite for conversation checkpointing

Frontend uses Node.js with:
- Next.js 15 with Turbopack
- React 19
- TypeScript
- Tailwind CSS v4
- Supabase client

## Testing

The project includes comprehensive testing:

- **Unit Tests**: `tests/unit/` - Test individual components
- **Integration Tests**: `tests/integration/` - Test workflow integration  
- **E2E Tests**: `tests/e2e/` - Test complete API flows

Run tests with coverage:
```bash
pytest tests/ -v --cov=backend --cov-report=html
```

## Database Schema

### Supabase Tables (Production)

Key tables for the application:
- `companies` - Company data with industry, location, skills
- `user_profiles` - User profile information  
- `conversation_sessions` - Session tracking
- `interaction_logs` - Detailed interaction analytics

### Local SQLite (Development)

For conversation checkpointing:
- `career_advisor.db` - LangGraph conversation state persistence

## API Endpoints

### Core Chat Endpoints

- `POST /chat/initialize` - Initialize or resume conversation
- `POST /chat` - Process chat messages with workflow execution
- `POST /profile/approve-suggestion` - Approve or dismiss profile suggestions

### User Management

- `GET /user/profile` - Get authenticated user profile
- `PUT /user/profile` - Update user profile (bulk)
- `GET /user/conversations` - Get user conversation history
- `DELETE /user/delete-all-data` - GDPR-compliant data deletion

### Administrative

- `GET /health` - System health check
- `GET /admin/migration-status` - Database migration status (debug mode)

## Common Development Tasks

### Adding New Workflow Nodes

1. Create node file in `backend/graph/nodes/`
2. Import and add to workflow in `backend/graph/workflow_refactored.py`
3. Update routing logic if needed
4. Add comprehensive logging and error handling

### Modifying Profile Fields

1. Update schema in `backend/models/profile.py` 
2. Modify profile management logic in `backend/graph/nodes/profile_management.py`
3. Update frontend forms and validation
4. Run database migrations if needed

### Adding New API Endpoints

1. Add endpoint to `backend/main.py` or create new router in `backend/routes/`
2. Include proper authentication and error handling
3. Add comprehensive logging
4. Update API documentation

### Frontend Component Development

1. Create components in `frontend/components/`
2. Follow existing patterns for authentication and state management
3. Use TypeScript and Tailwind CSS consistently
4. Integrate with backend API endpoints

## Debugging and Observability

The system includes comprehensive debugging features:

- **Node Execution Tracking**: Detailed logging of workflow node execution with timestamps
- **Error Handling**: Multi-level error capture with graceful fallbacks
- **Metrics Collection**: Performance and interaction metrics
- **LangSmith Integration**: Distributed tracing when configured

Enable debug mode by setting `DEBUG=true` in environment variables.

## Deployment

### Local Development

For local development and testing:

```bash
# Backend
cd backend
source venv/bin/activate
python main.py

# Frontend (separate terminal)
cd frontend
npm run dev
```

### Production Deployment

The application can be deployed to any cloud platform that supports Node.js and Python applications. Configure environment variables and database connections as needed for your deployment target.

## Major Entry Points by File

### Backend API (`backend/main.py`)

#### Request Models
- **`InitializeRequest`** - Model for conversation initialization
- **`ApproveSuggestionRequest`** - Model for profile suggestion approval

#### API Endpoints
- **`@app.on_event("startup")`** - Initialize async components, validate configuration
- **`@app.get("/")`** - Root endpoint returning API status and capabilities
- **`@app.get("/health")`** - Health check endpoint with system configuration status
- **`@app.post("/chat/initialize")`** - Initialize or resume conversation, handles returning users
- **`@app.post("/chat")`** - Main chat endpoint processing messages through workflow
- **`@app.post("/profile/approve-suggestion")`** - Approve/dismiss profile suggestions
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

### Workflow Engine (`backend/graph/workflow_refactored.py`)

#### Core Functions
- **`get_enhanced_workflow()`** - Get compiled workflow with checkpointer
- **`create_enhanced_career_advisor_workflow()`** - Build the StateGraph workflow
- **`workflow_health_check()`** - Perform workflow health validation
- **`log_integration_status()`** - Log workflow integration status

#### Node Wrappers (with error handling and tracking)
- **`check_user_node()`** - Analyze if user is new or returning
- **`extraction_node()`** - Extract intent and entities with Gemini
- **`normalization_node()`** - Normalize extracted fields using schema
- **`context_memory_node()`** - Update conversation context and state
- **`profile_management_node()`** - Handle profile updates with pending suggestions
- **`routing_node()`** - Make intelligent routing decisions based on intent
- **`search_node()`** - Execute company search with multiple strategies
- **`post_search_context_node()`** - Update context after search completion
- **`clarification_node()`** - Generate clarification requests for missing info
- **`enrichment_node()`** - Enrich search results with additional context
- **`response_generation_node()`** - Generate contextual natural language responses
- **`feedback_node()`** - Process conversation completion and metrics

#### Routing Functions
- **`route_after_check_user()`** - Route to extraction or response based on user state
- **`route_after_profile_management()`** - Always routes to intelligent routing
- **`route_after_routing()`** - Route to search/clarification/response based on intent
- **`route_after_search()`** - Route to enrichment or response based on results

#### Helper Classes
- **`NodeTracker`** - Track node execution timing and debugging information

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

#### TransitionIntelligenceService (`services/transition_intelligence_service.py`)
- **`analyze_transition()`** - Analyze potential career transitions
- **`calculate_similarity()`** - Calculate similarities between roles
- **`generate_recommendations()`** - Generate career transition recommendations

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

### Individual Workflow Nodes

Each node in `backend/graph/nodes/` has a main processing function:

- **`extract_with_gemini()`** - Entity extraction using Google Gemini LLM
- **`normalize_fields()`** - Field normalization using schema manager
- **`update_context_memory()`** - Context and conversation state management
- **`manage_user_profile()`** - Profile management with pending suggestions system
- **`intelligent_routing()`** - Intent-based routing logic with confidence scoring
- **`search_companies_supabase()`** - Multi-strategy company search execution
- **`update_search_context_after_search()`** - Post-search context updates
- **`generate_clarification()`** - Clarification request generation for missing information
- **`enrich_results()`** - Search result enrichment with additional context
- **`generate_contextual_response()`** - Natural language response generation
- **`process_feedback()`** - Feedback processing and metrics collection
- **`check_user_status()`** - User status and returning user detection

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

## Performance Considerations

- **Response Time**: Target < 2 seconds for 95% of requests
- **Memory Usage**: < 512MB per conversation
- **Database Queries**: Optimized for < 100ms response
- **Error Rate**: < 1% for production traffic

---

## 🚧 CURRENT WORK IN PROGRESS (2024-11-29)

### Architecture Refactor: Clean Separation & Ontology Completeness

**Goal:** Make the architecture so tight that it never needs fundamental changes.

**Reference Document:** `backend/ARCHITECTURE_REFACTOR_PLAN.md`

---

### PHASE 1: Ontology Cache Completeness ✅ COMPLETED

**File:** `backend/core/ontology_cache.py`

**What was done:**
1. Loaded 4 missing ontology files:
   - `skills.json` (207KB) - 15 categories, 1267 skill synonym entries
   - `languages.json` - 39 languages, 184 synonym entries
   - `career_levels.json` - IC (6 levels) + Management (6 levels)
   - `skill_profession_mappings.json` - 15 profession→skill mappings

2. Removed references to 2 missing files:
   - `domain_taxonomy.json` → removed `_load_professional_domains()`
   - `industry_schema.json` → removed `_load_industry_schema()`

3. Added synonym indexing for skills and languages with O(1) lookup

---

### PHASE 2: Cross-Mapping Relationships ✅ COMPLETED

**File:** `backend/core/ontology_cache.py` - `get_relationships()` method

**What was done:**
Fixed ALL 4 cross-mapping lookups to use correct JSON paths:

| Mapping | OLD (broken) | NEW (fixed) |
|---------|--------------|-------------|
| Profession→Industry | `self.profession_to_industry[key]` | `self.profession_to_industry['mappings'][key]['industry_distribution']['primary_industries']` |
| Industry→Profession | `mapping.get('common_roles', [])` | `mapping['profession_opportunities'][category]['professions']` |
| Education→Profession | `mapping.get('leads_to', [])` | `mapping['pathways'][category]['professions']` |
| Education→Industry | (missing) | `mapping['industry_pathways'][category]['industries']` |

**Test Results:**
- Profession→Industry: 8 relationships for `software_developers`
- Industry→Profession: 15 relationships for `information` sector
- Education→Profession: 53 relationships for `engineering`
- Education→Industry: 22 relationships for `engineering`

---

### PHASE 3: Clean Extraction ✅ COMPLETED

**File:** `backend/graph/nodes/extraction.py`

**What was done:**
1. `detect_raw_extractions()` function already existed - outputs raw terms only
2. `extract_with_gemini()` writes to `state["raw_extractions"]`
3. **KEY FIX:** Removed merge of `pre_detected` (canonical forms) into `extracted_fields`
   - Lines 2784-2806: Removed the code that merged canonical forms from `detect_known_acronyms()`
   - Extraction now ONLY outputs raw terms, canonical forms come from normalization
4. LLM hints still use canonical forms for accuracy (acceptable - doesn't pollute state)

---

### PHASE 4: Clean Normalization ✅ COMPLETED

**File:** `backend/graph/nodes/normalization.py`

**What was done:**
1. `_normalize_raw_extractions()` function exists (line 315) - reads from `raw_extractions`
2. Converts raw terms to canonical forms with full metadata
3. Includes knowledge graph readiness data:
   - `standard_codes` - NAICS, NACE, ISCO codes
   - `relationships` - for Neo4j edges
   - `provenance` - audit trail

**Normalization output structure:**
```python
{
    "normalized_fields": {"target_industry": "Financial Technology"},
    "normalization_metadata": {
        "target_industry": {
            "raw_input": "fintech",
            "canonical": "Financial Technology",
            "match_method": "synonym",
            "confidence": 0.95,
            "synonyms_for_search": ["fintech", "fin-tech"],
            "standard_codes": {"NAICS": "5239", "NACE": "64.19"},
            "relationships": [...],
            "provenance": {...}
        }
    }
}
```

---

### PHASE 5: State Schema Update ✅ COMPLETED

**File:** `backend/graph/state.py`

**What was done:**
1. `raw_extractions` field already declared
2. Added field ownership table documenting which node writes which fields:
   - `raw_extractions` → extraction node
   - `extracted_fields` → extraction node (LEGACY)
   - `extraction_metadata` → extraction node
   - `normalized_fields` → normalization node
   - `normalization_metadata` → normalization node

---

### OPTIONAL ENHANCEMENTS ✅ COMPLETED

1. ✅ Handle `cross_sector_themes` in `industry_to_professions.json` (8 synonyms)
2. ✅ Handle `emerging_roles` in `professions.json` (62 entries indexed)

---

### ALL PHASES COMPLETE (2024-11-29)

The architecture refactor is DONE. Clean separation achieved:
- **Extraction** outputs raw terms only → `raw_extractions`
- **Normalization** converts to canonical forms → `normalized_fields` + `normalization_metadata`
- **State** has documented field ownership