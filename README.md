# Career Advisor Bot - LangGraph Multi-Node Workflow

A sophisticated, multi-turn, context-aware Career Advisor Bot built with LangGraph, Google Gemini LLM, and Supabase. This implementation features deep modularity, comprehensive observability, and production-ready error handling.

## 🏗️ Architecture Overview

### Core Components

- **LangGraph Workflow**: Multi-node workflow orchestration with intelligent routing
- **Google Gemini Integration**: Advanced entity extraction and natural language understanding
- **Supabase Database**: Structured company data with fallback to local JSON
- **FastAPI Backend**: High-performance API with comprehensive error handling
- **Persistent Memory**: AsyncSQLite for conversation state management
- **Observability**: LangSmith integration with comprehensive metrics

### Workflow Nodes

```
check_user → extraction → normalization → context_memory → routing
                                    ↓                        ↘
                               {search}                  {clarification}
                                    ↓                        ↘
                               enrichment → response → feedback
```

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

### Core Endpoints

- `POST /chat/initialize` - Initialize or resume conversation
- `POST /chat` - Send message and get response
- `GET /conversation/{thread_id}` - Get conversation history
- `GET /health` - System health check
- `GET /metrics` - System metrics (debug mode only)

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

### Node Responsibilities

#### 1. User Check Node (`check_user`)
- **Purpose**: Identify returning vs new users
- **Features**: Session analysis, personalized greetings
- **Logging**: User session info, profile analysis
- **Error Handling**: Graceful fallback to new user flow

#### 2. Extraction Node (`extraction`)
- **Purpose**: Extract intent and entities using Gemini
- **Features**: Context-aware extraction, confidence scoring
- **Entities**: `career_goal`, `target_industry`, `location`, `current_role`, `company`, `skills`, `years_experience`, `work_preferences`, `target_company_type`
- **Fallback**: Pattern-based extraction if Gemini fails
- **Logging**: Raw Gemini output, confidence scores, failed extractions

#### 3. Normalization Node (`normalization`)
- **Purpose**: Authoritative normalization via schema manager
- **Features**: Hierarchical mapping, fuzzy matching, spell correction
- **Integration**: `industry_schema.json` and SME ontology
- **Fallback**: LLM-assisted normalization if schema fails
- **Logging**: Mapping transformations, normalization failures

#### 4. Context Memory Node (`context_memory`)
- **Purpose**: Manage conversation state and context
- **Features**: Slot filling, context pollution prevention, multi-turn management
- **State Management**: Current phase, pagination, search filters
- **Logging**: Before/after states, slot filling progress

#### 5. Routing Node (`routing`)
- **Purpose**: Intelligent routing based on intent and confidence
- **Logic**: Route to search if sufficient info, clarification if missing
- **Features**: Confidence thresholds, fallback logic
- **Logging**: Routing decisions, confidence levels, missing slots

#### 6. Search Node (`search`)
- **Purpose**: Multi-strategy company search
- **Strategies**: Exact match, fuzzy matching, broad search
- **Data Sources**: Supabase primary, local JSON fallback
- **Features**: Pagination, query optimization
- **Logging**: DB queries, performance metrics, fallback triggers

#### 7. Clarification Node (`clarification`)
- **Purpose**: Generate natural language clarifications
- **Features**: Context-aware questions, example suggestions
- **UI Support**: Suggestion chips, action buttons
- **Fallback**: Template-based responses if LLM fails

#### 8. Enrichment Node (`enrichment`)
- **Purpose**: Add explanations and context to results
- **Features**: Match reasoning, similarity suggestions
- **Enhancement**: Company insights, relevance scoring
- **Logging**: Enrichment steps, response quality metrics

#### 9. Response Node (`response`)
- **Purpose**: Generate natural, contextual responses
- **Features**: Multi-turn awareness, personalization
- **Quality**: Response validation, helpfulness scoring
- **Logging**: Response generation metrics, quality scores

#### 10. Feedback Node (`feedback`)
- **Purpose**: Capture interaction data for learning
- **Features**: Active learning storage, performance metrics
- **Integration**: LangSmith compatibility
- **Logging**: User feedback, interaction analytics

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

Update `backend/ml_pipeline/ontologies/industry_schema.json`:

```json
{
  "industries": {
    "your_industry": {
      "canonical_name": "Your Industry",
      "synonyms": ["alt1", "alt2"],
      "gics_code": "12345678",
      "confidence": 0.95
    }
  }
}
```

### Custom Search Strategies

Implement in `backend/graph/nodes/search.py`:

```python
async def your_custom_search_strategy(client, filters, params):
    # Your custom search logic
    return companies
```

### Response Templates

Customize in `backend/graph/nodes/response.py`:

```python
RESPONSE_TEMPLATES = {
    "your_template": "Your custom response template"
}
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

Built with ❤️ using LangGraph, FastAPI, and modern Python practices.