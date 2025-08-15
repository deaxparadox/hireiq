# CLAUDE.md - Services Module

This file provides guidance to Claude Code (claude.ai/code) when working with the services module, which contains business logic and data processing services.

## Module Overview

The `backend/services/` module contains specialized service classes that handle business logic, data transformation, and complex processing tasks. These services are used by the workflow nodes and API endpoints to perform specific operations.

## Service Files

### CompanyDisplayService (`company_display_service.py`)

Handles company data formatting and display logic for the frontend.

#### Key Functions

- **`prepare_companies_for_display(companies, profile, context)`** - Format raw company data for frontend display
- **`group_companies_by_relevance(companies, profile)`** - Group companies by relevance scores
- **`calculate_match_score(company, profile)`** - Calculate user-company compatibility score
- **`generate_panel_data(companies, search_context)`** - Create structured data for company panel
- **`format_company_highlights(company, profile)`** - Generate company highlight text
- **`prepare_profile_for_frontend(profile)`** - Sanitize profile data for frontend consumption
- **`prepare_extracted_for_profile(extracted)`** - Format extracted data for profile updates

#### Usage Examples

```python
from services.company_display_service import CompanyDisplayService

# Initialize service
display_service = CompanyDisplayService()

# Format companies for display
formatted_companies = await display_service.prepare_companies_for_display(
    companies=raw_companies,
    profile=user_profile,
    context=conversation_context
)

# Calculate match scores
for company in companies:
    match_score = display_service.calculate_match_score(company, user_profile)
    company['match_score'] = match_score

# Generate panel data
panel_data = display_service.generate_panel_data(
    companies=formatted_companies,
    search_context=search_metadata
)
```

#### Configuration

```python
class DisplayConfig:
    """Configuration for company display formatting"""
    MAX_COMPANIES_PER_PAGE = 10
    MIN_MATCH_SCORE = 0.3
    HIGHLIGHT_THRESHOLD = 0.7
    RELEVANCE_GROUPS = ["high", "medium", "low"]
```

### PortfolioGeneratorService (`portfolio_service.py`)

Generates dynamic user portfolios based on profile data and career goals.

#### Key Functions

- **`generate_portfolio(profile, template_type)`** - Generate complete user portfolio
- **`generate_section(section_type, profile_data)`** - Generate individual portfolio sections
- **`format_for_template(portfolio_data, template)`** - Format portfolio for specific templates
- **`generate_skills_section(skills, experience)`** - Create skills showcase section
- **`generate_experience_summary(work_history)`** - Summarize work experience
- **`generate_career_objective(goals, profile)`** - Create career objective statement

#### Usage Examples

```python
from services.portfolio_service import PortfolioGeneratorService

# Initialize service
portfolio_service = PortfolioGeneratorService()

# Generate complete portfolio
portfolio = await portfolio_service.generate_portfolio(
    profile=user_profile,
    template_type="engineer"  # or "manager", "designer", "dynamic"
)

# Generate specific sections
skills_section = await portfolio_service.generate_skills_section(
    skills=profile["skills"],
    experience=profile["years_experience"]
)

experience_section = await portfolio_service.generate_experience_summary(
    work_history=profile["work_history"]
)
```

#### Portfolio Templates

- **Engineer Template**: Technical skills focus, project highlights, code samples
- **Manager Template**: Leadership experience, team achievements, strategic thinking
- **Designer Template**: Creative portfolio, visual projects, design process
- **Dynamic Template**: Adapts based on user profile and career goals

### TransitionIntelligenceService (`transition_intelligence_service.py`)

Analyzes career transitions and provides intelligent recommendations.

#### Key Functions

- **`analyze_transition(current_role, target_role, profile)`** - Analyze career transition feasibility
- **`calculate_similarity(role_a, role_b)`** - Calculate similarity between roles
- **`generate_recommendations(transition_analysis)`** - Generate transition recommendations
- **`identify_skill_gaps(current_skills, target_skills)`** - Identify missing skills
- **`suggest_career_paths(profile, industry_trends)`** - Suggest potential career paths
- **`calculate_transition_timeline(skill_gaps, experience)`** - Estimate transition timeline

#### Transition Types

```python
class TransitionType(Enum):
    LATERAL = "lateral"           # Same level, different function
    VERTICAL = "vertical"         # Same function, higher level  
    DIAGONAL = "diagonal"         # Different function and level
    INDUSTRY_SWITCH = "industry_switch"  # Same role, different industry
    CAREER_PIVOT = "career_pivot" # Complete career change
```

#### Usage Examples

```python
from services.transition_intelligence_service import TransitionIntelligenceService

# Initialize service
transition_service = TransitionIntelligenceService()

# Analyze career transition
transition_analysis = await transition_service.analyze_transition(
    current_role="Software Engineer",
    target_role="Engineering Manager", 
    profile=user_profile
)

# Get recommendations
recommendations = await transition_service.generate_recommendations(
    transition_analysis
)

# Identify skill gaps
skill_gaps = transition_service.identify_skill_gaps(
    current_skills=profile["skills"],
    target_skills=target_role_requirements
)
```

## Service Development Patterns

### Creating a New Service

1. **Define the service class**:
```python
# services/my_new_service.py
from typing import Dict, List, Any, Optional
import logging

logger = logging.getLogger(__name__)

class MyNewService:
    """Service for handling my specific business logic"""
    
    def __init__(self):
        self.config = self._load_config()
    
    def _load_config(self) -> Dict[str, Any]:
        """Load service configuration"""
        return {
            "max_items": 100,
            "timeout": 30,
            "cache_ttl": 3600
        }
    
    async def process_data(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """Main processing function"""
        try:
            logger.info(f"Processing data with {len(input_data)} items")
            
            # Your business logic here
            result = self._perform_processing(input_data)
            
            logger.info(f"Processing complete, generated {len(result)} results")
            return result
            
        except Exception as e:
            logger.error(f"Processing failed: {e}")
            raise
    
    def _perform_processing(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Private method for core processing logic"""
        # Implementation here
        return {}
```

2. **Add service configuration** (if needed):
```python
class MyServiceConfig:
    """Configuration class for MyNewService"""
    DEFAULT_TIMEOUT = 30
    MAX_RETRIES = 3
    CACHE_ENABLED = True
```

3. **Create service tests**:
```python
# tests/unit/services/test_my_new_service.py
import pytest
from services.my_new_service import MyNewService

@pytest.fixture
def service():
    return MyNewService()

@pytest.mark.asyncio
async def test_process_data(service):
    input_data = {"test": "data"}
    result = await service.process_data(input_data)
    assert result is not None
```

### Service Integration Patterns

#### Using Services in Workflow Nodes

```python
# In a workflow node
from services.company_display_service import CompanyDisplayService

async def my_workflow_node(state: ConversationState) -> ConversationState:
    # Initialize service
    display_service = CompanyDisplayService()
    
    # Use service
    companies = state.get("query_results", {}).get("companies", [])
    profile = state.get("profile", {})
    
    formatted_companies = await display_service.prepare_companies_for_display(
        companies=companies,
        profile=profile,
        context=state.get("conversation_context", {})
    )
    
    # Update state
    state["formatted_companies"] = formatted_companies
    return state
```

#### Using Services in API Endpoints

```python
# In main.py or route handlers
from services.portfolio_service import PortfolioGeneratorService

@app.get("/user/portfolio")
async def generate_user_portfolio(request: Request):
    current_user = get_current_user(request)
    
    # Get user profile
    profile = await get_user_profile(current_user.id)
    
    # Generate portfolio
    portfolio_service = PortfolioGeneratorService()
    portfolio = await portfolio_service.generate_portfolio(
        profile=profile,
        template_type="dynamic"
    )
    
    return {"portfolio": portfolio}
```

## Data Transformation Patterns

### Input Validation

```python
def validate_input(self, data: Dict[str, Any]) -> bool:
    """Validate input data structure"""
    required_fields = ["field1", "field2", "field3"]
    
    for field in required_fields:
        if field not in data:
            raise ValueError(f"Missing required field: {field}")
    
    return True
```

### Output Formatting

```python
def format_output(self, raw_data: List[Dict]) -> Dict[str, Any]:
    """Format raw data for API response"""
    return {
        "data": raw_data,
        "count": len(raw_data),
        "timestamp": datetime.now().isoformat(),
        "status": "success"
    }
```

### Error Handling

```python
async def safe_processing(self, data: Dict[str, Any]) -> Dict[str, Any]:
    """Process data with comprehensive error handling"""
    try:
        result = await self._process_data(data)
        return {"success": True, "data": result}
        
    except ValidationError as e:
        logger.warning(f"Validation error: {e}")
        return {"success": False, "error": "invalid_input", "message": str(e)}
        
    except ExternalServiceError as e:
        logger.error(f"External service error: {e}")
        return {"success": False, "error": "service_unavailable", "message": "Please try again later"}
        
    except Exception as e:
        logger.error(f"Unexpected error: {e}")
        return {"success": False, "error": "processing_failed", "message": "An error occurred"}
```

## Performance Optimization

### Caching Strategies

```python
from functools import lru_cache
import asyncio
from typing import Optional

class CachedService:
    def __init__(self):
        self._cache = {}
        self._cache_ttl = {}
    
    async def get_with_cache(self, key: str, ttl: int = 3600) -> Optional[Any]:
        """Get data with TTL-based caching"""
        if key in self._cache:
            if time.time() - self._cache_ttl.get(key, 0) < ttl:
                return self._cache[key]
            else:
                # Cache expired
                del self._cache[key]
                del self._cache_ttl[key]
        
        # Fetch fresh data
        data = await self._fetch_data(key)
        self._cache[key] = data
        self._cache_ttl[key] = time.time()
        return data
```

### Batch Processing

```python
async def process_batch(self, items: List[Dict], batch_size: int = 10) -> List[Dict]:
    """Process items in batches for better performance"""
    results = []
    
    for i in range(0, len(items), batch_size):
        batch = items[i:i + batch_size]
        batch_results = await asyncio.gather(*[
            self._process_single_item(item) for item in batch
        ])
        results.extend(batch_results)
    
    return results
```

## Testing Services

### Unit Testing

```python
# tests/unit/services/test_company_display_service.py
import pytest
from services.company_display_service import CompanyDisplayService

@pytest.fixture
def service():
    return CompanyDisplayService()

@pytest.fixture
def sample_companies():
    return [
        {"name": "TechCorp", "industry": "Technology", "location": "SF"},
        {"name": "FinanceInc", "industry": "Finance", "location": "NYC"}
    ]

@pytest.fixture
def sample_profile():
    return {
        "target_industry": "Technology",
        "location": "San Francisco",
        "skills": ["Python", "React"]
    }

@pytest.mark.asyncio
async def test_prepare_companies_for_display(service, sample_companies, sample_profile):
    result = await service.prepare_companies_for_display(
        companies=sample_companies,
        profile=sample_profile,
        context={}
    )
    
    assert len(result) == 2
    assert all("match_score" in company for company in result)
```

### Integration Testing

```python
# tests/integration/test_service_integration.py
@pytest.mark.asyncio
async def test_service_chain():
    """Test multiple services working together"""
    
    # Setup
    display_service = CompanyDisplayService()
    portfolio_service = PortfolioGeneratorService()
    
    # Test data flow
    companies = await get_test_companies()
    profile = await get_test_profile()
    
    # Process through services
    formatted_companies = await display_service.prepare_companies_for_display(
        companies, profile, {}
    )
    
    portfolio = await portfolio_service.generate_portfolio(
        profile, "dynamic"
    )
    
    # Verify results
    assert formatted_companies
    assert portfolio
    assert portfolio["sections"]
```

## Common Service Tasks

### Adding New Business Logic

1. Identify the domain area (company processing, user data, analytics, etc.)
2. Create new service class or extend existing one
3. Implement core processing methods
4. Add error handling and logging
5. Create unit tests
6. Integrate with workflow nodes or API endpoints

### Extending Existing Services

1. Add new methods to existing service classes
2. Maintain backward compatibility
3. Update configuration if needed
4. Add tests for new functionality
5. Update service documentation

### Service Configuration Management

```python
# services/config.py
from pydantic import BaseSettings

class ServiceConfig(BaseSettings):
    """Global service configuration"""
    company_display_max_results: int = 50
    portfolio_cache_ttl: int = 3600
    transition_analysis_timeout: int = 30
    
    class Config:
        env_prefix = "SERVICE_"
```

## Best Practices

1. **Single Responsibility**: Each service should handle one domain area
2. **Async/Await**: Use async methods for I/O operations
3. **Error Handling**: Comprehensive error handling with appropriate logging
4. **Type Hints**: Use type hints for all public methods
5. **Documentation**: Document complex business logic
6. **Testing**: Unit test all public methods
7. **Configuration**: Use configuration classes for service settings
8. **Logging**: Add structured logging for debugging and monitoring