# Career Advisor Bot - LangGraph Multi-Node Workflow

> **Version:** 5.0 | **Last Updated:** December 30, 2024

A sophisticated, multi-turn, context-aware Career Advisor Bot built with LangGraph, Google Gemini LLM, and Supabase. This implementation features deep modularity, comprehensive observability, and production-ready error handling.

## 🏗️ Architecture Overview

### Core Components

- **LangGraph Workflow v3**: 7-node consolidated workflow with intelligent routing
- **Google Gemini 2.5 Flash**: Entity extraction, NLU, and grounded search
- **Supabase PostgreSQL**: Production database with SQLite fallback for conversation state
- **FastAPI Backend**: High-performance API with ~35 endpoints
- **Next.js 15 Frontend**: React 19 with TypeScript and Tailwind CSS v4
- **Ontology System**: 9,200+ synonym lookups with NAICS/NACE/ISCO codes
- **Persistent Memory**: AsyncSQLite for conversation state management
- **Observability**: LangSmith integration with SSE progress streaming

### Workflow v3 Architecture (7 Nodes)

```
ingest_and_prepare → [extract_and_normalize | generate_response]
                              │
                              ▼
                        decide_route
                              │
            ┌─────────────────┼─────────────────┐
            ▼                 ▼                 ▼
     execute_search    filter_context    clarify_user
            │                 │                 │
            └─────────────────┴─────────────────┘
                              │
                              ▼
                      generate_response → END
```

**Node Consolidation (v2 → v3):**

| v3 Node | Consolidates from v2 |
|---------|---------------------|
| ingest_and_prepare | check_user + clear_turn_state |
| extract_and_normalize | extraction + normalization + context_memory |
| decide_route | semantic_parser + action_inference + reference_resolver + routing |
| execute_search | search + post_search_context |
| filter_context | context_filter |
| clarify_user | clarification |
| generate_response | enrichment + response + feedback |

## 🚀 Quick Start

### Prerequisites

- Python 3.9+
- Google API Key (Gemini)
- Supabase Account (optional, has local fallback)
- LangSmith Account (optional, for observability)

### Installation

1. **Clone and Setup Environment**
```bash
git clone <repository-url>
cd career-advisor-bot
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
```

2. **Environment Configuration**
```bash
cp .env.example .env
# Edit .env with your API keys
```

3. **Start the Application**
```bash
cd backend
python main.py
```

The API will be available at `http://localhost:8000`

## 🔧 Configuration

### Environment Variables

Create a `.env` file in the backend directory:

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

### Supabase Setup (Optional)

If using Supabase, create a `companies` table:

```sql
CREATE TABLE companies (
    id SERIAL PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    industry VARCHAR(255),
    location VARCHAR(255),
    company_type VARCHAR(50),
    size VARCHAR(50),
    description TEXT,
    website VARCHAR(255),
    founded INTEGER,
    employees VARCHAR(50),
    product_or_technology_area TEXT,
    required_skills TEXT[],
    created_at TIMESTAMP DEFAULT NOW()
);

-- Create indexes for performance
CREATE INDEX idx_companies_industry ON companies(industry);
CREATE INDEX idx_companies_location ON companies(location);
CREATE INDEX idx_companies_type ON companies(company_type);
```

## 📡 API Endpoints

### Core Chat Endpoints

- `POST /chat/initialize` - Initialize or resume conversation
- `POST /chat` - Process chat messages with workflow execution
- `GET /conversation/{thread_id}` - Get conversation history
- `DELETE /conversation/{thread_id}` - Clear conversation history

### User Management

- `GET /user/profile` - Get authenticated user profile
- `PUT /user/profile` - Update user profile (bulk)
- `GET /user/conversations` - Get user conversation history
- `DELETE /user/delete-all-data` - GDPR-compliant data deletion
- `GET /user/data-summary` - Show user data before deletion

### Company & Jobs

- `GET /api/companies/saved` - Get saved companies
- `POST /api/companies/save` - Save company to kanban
- `PUT /api/companies/{id}/status` - Update company status
- `DELETE /api/companies/{id}` - Remove saved company
- `GET /api/companies/{id}/jobs` - Get jobs for company (Tier A/B)
- `POST /api/jobs/shortlist` - Add job to shortlist
- `GET /api/jobs/shortlisted` - Get shortlisted jobs

### Portfolio & Career Intelligence

- `POST /api/portfolio/generate` - Generate user portfolio
- `GET /api/portfolio/{user_id}` - Get generated portfolio
- `GET /api/career/skill-gaps` - Analyze skill gaps
- `GET /api/career/transition-paths` - Get career transition paths

### Administrative

- `GET /health` - System health check
- `GET /admin/migration-status` - Database migration status (debug mode)
- `GET /test/db-connection` - Test database connectivity
- `GET /api/schema/industries` - List normalized industries
- `POST /api/schema/normalize` - Normalize industry term

### Example Usage

**Initialize Conversation:**
```bash
curl -X POST "http://localhost:8000/chat/initialize" \
  -H "Content-Type: application/json" \
  -d '{"session_id": null}'
```

**Send Message:**
```bash
curl -X POST "http://localhost:8000/chat" \
  -H "Content-Type: application/json" \
  -d '{
    "content": "Show me companies in fintech",
    "session_id": "your-session-id"
  }'
```

## 🏛️ Deep Architecture

### Workflow v3 Node Responsibilities

#### 1. `ingest_and_prepare`
- **Purpose**: Entry point - identify user, prepare turn state
- **Consolidates**: check_user + clear_turn_state
- **Features**: Session validation, returning user detection, state initialization
- **Location**: `backend/graph/nodes_v3/ingest_and_prepare.py`

#### 2. `extract_and_normalize`
- **Purpose**: Extract entities with Gemini, normalize to canonical forms
- **Consolidates**: extraction + normalization + context_memory
- **Features**: 9,200+ synonym lookups, NAICS/NACE/ISCO code mapping
- **Entities**: `career_goal`, `target_industry`, `location`, `skills`, `work_preferences`, etc.
- **Location**: `backend/graph/nodes_v3/extract_and_normalize.py`

#### 3. `decide_route`
- **Purpose**: Multi-factor routing decision
- **Consolidates**: semantic_parser + action_inference + reference_resolver + hybrid_routing
- **Routes To**: SEARCH | FILTER | CLARIFY | RESPOND
- **Features**: Confidence scoring, trajectory analysis, context awareness
- **Location**: `backend/graph/nodes_v3/decide_route.py`

#### 4. `execute_search`
- **Purpose**: Execute multi-strategy company search
- **Consolidates**: search + post_search_context
- **Strategies**: Exact → Fuzzy → Semantic → Broad → LLM fallback
- **Features**: Tiered results (A/B/C), pagination, deduplication
- **Location**: `backend/graph/nodes_v3/execute_search.py`

#### 5. `filter_context`
- **Purpose**: Apply filters to existing results
- **Features**: Refinement without new search, context preservation
- **Location**: `backend/graph/nodes_v3/filter_context.py`

#### 6. `clarify_user`
- **Purpose**: Generate clarification requests for missing info
- **Features**: Context-aware questions, suggestion chips
- **Location**: `backend/graph/nodes_v3/clarify_user.py`

#### 7. `generate_response`
- **Purpose**: Enrich results, generate response, collect telemetry
- **Consolidates**: enrichment + response + feedback
- **Features**: Career intelligence, positioning advice, LangSmith metrics
- **Location**: `backend/graph/nodes_v3/generate_response.py`

---

### Services Layer (~6,800 LOC)

The services layer provides reusable business logic:

```
┌─────────────────────────────────────────────────────────────┐
│                    Services Layer                           │
├─────────────────────────────────────────────────────────────┤
│  job_matching_service.py (846 LOC)                          │
│  └─ Tier A job matching, constraint-based filtering         │
│                                                             │
│  company_tiering_service.py (764 LOC)                       │
│  └─ A/B/C tier classification, profile-based scoring        │
│                                                             │
│  career_intelligence_service.py (1,416 LOC)                 │
│  └─ Skill gaps, career paths, market intelligence           │
│                                                             │
│  explainability_service.py (1,109 LOC)                      │
│  └─ Match explanations, positioning tips, STAR stories      │
│                                                             │
│  portfolio_service.py (957 LOC)                             │
│  └─ Dynamic portfolio generation, template selection        │
│                                                             │
│  company_display_service.py (540 LOC)                       │
│  └─ Format companies for frontend display                   │
│                                                             │
│  positioning_advice_service.py (454 LOC)                    │
│  └─ Company-specific positioning recommendations            │
│                                                             │
│  career_graph_service.py (329 LOC)                          │
│  └─ Profession→Industry graph walks                         │
│                                                             │
│  company_validation_service.py (256 LOC)                    │
│  └─ Website validation, data quality checks                 │
│                                                             │
│  company_enrichment_service.py (212 LOC)                    │
│  └─ Parallel LLM enrichment with caching                    │
└─────────────────────────────────────────────────────────────┘
```

---

### Ontology System

The system uses a comprehensive ontology cache (`backend/core/ontology_cache.py`) with 9,200+ synonym lookups:

| Domain | Entries | Standards |
|--------|---------|-----------|
| Industries | 377 | NAICS, NACE |
| Professions | 177 | ISCO-08, O*NET |
| Skills | 1,015 | Custom taxonomy |
| Languages | 69 | ISO 639 |
| Career Levels | 12 | IC (6) + Management (6) |
| Locations | 74 | ISO 3166 regions |

### Error Handling Strategy

#### Multi-Level Error Handling
1. **Node Level**: Individual node error capture and recovery
2. **Workflow Level**: Graceful degradation between nodes
3. **API Level**: Comprehensive HTTP error responses
4. **System Level**: Global error tracking and alerting

#### Error Recovery Patterns
- **Extraction Failure**: Fallback to pattern matching
- **Search Failure**: Local database fallback
- **LLM Timeout**: Template-based responses
- **Memory Failure**: Minimal state preservation

#### Observability Features
- **Structured Logging**: JSON-formatted logs with correlation IDs
- **Metrics Collection**: Node performance, success rates, user engagement
- **Error Tracking**: Detailed error context and stack traces
- **LangSmith Integration**: Distributed tracing and observability

## 🧪 Testing

### Running Tests

```bash
# Unit tests
pytest tests/unit/ -v

# Integration tests
pytest tests/integration/ -v

# End-to-end tests
pytest tests/e2e/ -v

# Coverage report
pytest --cov=backend --cov-report=html
```

### Test Structure

```
tests/
├── unit/
│   ├── test_extraction.py
│   ├── test_normalization.py
│   ├── test_routing.py
│   └── test_search.py
├── integration/
│   ├── test_workflow.py
│   └── test_api.py
└── e2e/
    └── test_conversation_flow.py
```

## 🚢 Deployment

### Local Development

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

Deploy to any cloud platform supporting Node.js and Python:
- **Vercel/Netlify**: Frontend deployment
- **Railway/Render/Heroku**: Backend API deployment  
- **Supabase**: Managed PostgreSQL database

### Production Considerations

1. **Environment Variables**: Use secure secret management
2. **Database**: Use managed Supabase or PostgreSQL
3. **Monitoring**: Enable LangSmith and application metrics
4. **Scaling**: Configure horizontal scaling for FastAPI
5. **Security**: Enable HTTPS, API rate limiting
6. **Backup**: Regular database and conversation state backups

## 📊 Monitoring and Observability

### Built-in Metrics

- **Conversation Metrics**: Turn success rates, user engagement
- **Node Performance**: Execution times, error rates
- **Search Quality**: Result relevance, user satisfaction
- **System Health**: Memory usage, response times

### Accessing Metrics

```bash
# System health
curl http://localhost:8000/health

# Detailed metrics (debug mode)
curl http://localhost:8000/metrics
```

### LangSmith Integration

The system automatically exports traces to LangSmith when configured:

- **Conversation Flows**: Complete conversation traces
- **Node Execution**: Individual node performance
- **Error Tracking**: Detailed error context
- **User Feedback**: Conversation quality metrics

## 🔧 Customization

### Adding New Industries

Update `backend/ontologies/industries.json`:

```json
{
  "your_industry": {
    "canonical_name": "Your Industry",
    "synonyms": ["alt1", "alt2"],
    "naics_code": "12345678",
    "nace_code": "A.01.1",
    "parent": "parent_industry_key"
  }
}
```

### Custom Search Strategies

Implement in `backend/graph/nodes/search/strategies/`:

```python
# backend/graph/nodes/search/strategies/your_strategy.py
async def your_custom_search_strategy(client, filters, params):
    # Your custom search logic
    return companies
```

### Response Templates

Customize in `backend/domains/response/response.py`:

```python
RESPONSE_TEMPLATES = {
    "your_template": "Your custom response template"
}
```

### Ontology Updates

Use the CLI tool for ontology management:

```bash
cd backend
source venv/bin/activate
python utils/schema_management_cli.py --help
```

## 📚 Advanced Features

### Conversation Analytics

- **User Journey Tracking**: Complete conversation flow analysis
- **Intent Classification**: Detailed intent recognition metrics
- **Search Pattern Analysis**: User search behavior insights
- **Conversion Tracking**: Success rate optimization

### A/B Testing Framework

The system supports A/B testing for:
- Response generation strategies
- Search ranking algorithms
- Clarification question types
- UI interaction patterns

### Multi-Language Support

Framework ready for:
- Language detection
- Multi-language entity extraction
- Localized response generation
- Regional company databases

## 🤝 Contributing

### Development Setup

1. Fork the repository
2. Create feature branch: `git checkout -b feature/your-feature`
3. Install development dependencies: `pip install -r requirements-dev.txt`
4. Run tests: `pytest`
5. Submit pull request

### Code Standards

- **Python**: Follow PEP 8, use type hints
- **Testing**: Minimum 80% code coverage
- **Documentation**: Comprehensive docstrings
- **Logging**: Structured logging with appropriate levels

### Performance Guidelines

- **Response Time**: < 2 seconds for 95% of requests
- **Memory Usage**: < 512MB per conversation
- **Database**: Optimize queries for < 100ms response
- **Error Rate**: < 1% for production traffic

## 📄 License

This project is licensed under the MIT License - see the LICENSE file for details.

## 🆘 Support

### Troubleshooting

**Common Issues:**

1. **Gemini API Errors**: Check API key and quota limits
2. **Supabase Connection**: Verify URL and key format
3. **Memory Issues**: Check SQLite database permissions
4. **Import Errors**: Ensure all dependencies installed

**Debug Mode:**

Set `DEBUG=true` in `.env` for verbose logging and additional endpoints.

### Getting Help

- **Issues**: GitHub Issues for bug reports
- **Discussions**: GitHub Discussions for questions
- **Documentation**: Check `/docs` endpoint in debug mode
- **Health Check**: Monitor `/health` endpoint

---

Built with LangGraph, FastAPI, Next.js 15, Google Gemini 2.5 Flash, and Supabase.

*For detailed architecture documentation, see `ARCHITECTURE.md`*
*For user flow documentation, see `USER_FLOW.md`*
*For directory structure, see `Directory_structure.md`*