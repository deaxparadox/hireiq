# Test Suite Organization

This directory contains the comprehensive test suite organized into 3 layers, proving the system behaves like a career-focused ChatGPT.

## Test Layers

### Layer 1: Workflow Brain (tests/workflow/)
**Golden Conversation Tests** - Validates the core workflow logic and conversation handling.

- **Purpose**: Test multi-turn conversation flows with ChatGPT-level sophistication
- **Focus**: Context retention, entity extraction, intent understanding, natural flow
- **Key Tests**:
  - `test_golden_conversations.py` - Complete conversation scenarios
- **Run**: `pytest tests/workflow/ -v`
- **Marker**: `@pytest.mark.workflow`

### Layer 2: API Contracts (tests/api/)
**HTTP Contract Tests** - Validates the API layer adheres to specifications.

- **Purpose**: Test API request/response contracts and behavior
- **Focus**: Schema validation, error handling, authentication, documentation accuracy
- **Key Tests**:
  - `test_chat_contracts.py` - Chat endpoint contracts
- **Run**: `pytest tests/api/ -v`
- **Marker**: `@pytest.mark.api`

### Layer 3: Frontend E2E (tests/frontend/) - Coming Soon
**End-to-End UI Tests** - Validates the complete user experience.

- **Purpose**: Test full user workflows through the UI
- **Focus**: User interactions, visual feedback, error states
- **Requires**: Running frontend server
- **Run**: `pytest tests/frontend/ -v`
- **Marker**: `@pytest.mark.frontend`

## Legacy Test Organization

Existing tests are organized by scope:

### Unit Tests (tests/unit/)
Fast, isolated tests for individual functions and modules.
- `test_turn_classification_invariants.py` - Turn classification logic
- `test_turn_utils_*.py` - Utility function tests

### Integration Tests (tests/integration/)
Tests that involve multiple components working together.
- `test_extraction_turn_classification.py` - Extraction + classification
- `test_bess_multiturn.py` - Multi-turn conversation handling
- `test_context_awareness_comprehensive.py` - Context retention
- `test_conversation_bugs.py` - Bug fix regression tests

### E2E Tests (tests/e2e/)
Full system tests that exercise the complete workflow.
- `test_failure_modes.py` - Error handling scenarios
- `test_context_memory_e2e.py` - Memory persistence
- `test_json_spec_scenarios.py` - Specification compliance

## Running Tests

### Run All Tests (Master Runner)
```bash
# From backend directory
./run_all_tests.py
```

### Run Specific Layers
```bash
# Layer 1: Workflow brain
pytest tests/workflow/ -v

# Layer 2: API contracts
pytest tests/api/ -v

# Layer 3: Frontend E2E (when available)
pytest tests/frontend/ -v
```

### Run by Legacy Organization
```bash
# All unit tests
pytest tests/unit/ -v

# All integration tests
pytest tests/integration/ -v

# All E2E tests
pytest tests/e2e/ -v
```

### Run by Marker
```bash
# Workflow layer tests
pytest -m workflow -v

# API layer tests
pytest -m api -v

# Unit tests only
pytest -m unit -v

# Integration tests only
pytest -m integration -v
```

### Run with Coverage
```bash
pytest tests/ -v --cov=backend --cov-report=html
```

## Test Fixtures

Common fixtures are defined in `conftest.py`:
- `mock_state` - Mock conversation state
- `mock_workflow` - Mock workflow graph
- `test_client` - FastAPI test client
- `db_session` - Database session for tests

## Writing Tests

### Workflow Layer Tests
Focus on conversation logic and context:
```python
@pytest.mark.workflow
@pytest.mark.asyncio
async def test_golden_conversation_refinement():
    """Test multi-turn refinement flow"""
    # Setup initial conversation state
    # Simulate user turns
    # Verify context retention
    # Check response quality
```

### API Layer Tests
Focus on contract compliance:
```python
@pytest.mark.api
def test_chat_endpoint_schema(test_client):
    """Test /chat endpoint request/response schema"""
    # Send valid request
    # Verify response schema
    # Check error cases
    # Validate documentation
```

### Frontend E2E Tests (Coming Soon)
Focus on user workflows:
```python
@pytest.mark.frontend
def test_search_refinement_flow(browser):
    """Test complete search refinement UI flow"""
    # Login user
    # Execute search
    # Refine results
    # Verify UI feedback
```

## CI/CD Integration

The master test runner is designed for CI/CD pipelines:
```yaml
# Example GitHub Actions workflow
- name: Run Test Suite
  run: |
    cd backend
    source venv/bin/activate
    ./run_all_tests.py
```

## Test Quality Standards

All tests should:
- Have clear, descriptive names
- Include docstrings explaining what they test
- Be independent and idempotent
- Clean up resources after execution
- Use appropriate markers
- Run in under 5 seconds (or use `@pytest.mark.slow`)

## Debugging Tests

```bash
# Run with full traceback
pytest tests/workflow/test_golden_conversations.py -vv --tb=long

# Run with print statements visible
pytest tests/workflow/test_golden_conversations.py -s

# Run single test
pytest tests/workflow/test_golden_conversations.py::test_specific_scenario -v

# Run with debugger on failure
pytest tests/workflow/test_golden_conversations.py --pdb
```

## Questions?

See:
- `/Users/amritabhui/Desktop/career-advisor-bot/CLAUDE.md` - Project overview
- `/Users/amritabhui/Desktop/career-advisor-bot/backend/graph/CLAUDE.md` - Workflow documentation
