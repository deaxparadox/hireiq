"""
Pytest Configuration and Shared Fixtures

This module provides:
- Custom pytest markers registration
- Shared fixtures for tests
- Test environment setup/teardown
"""

import pytest
import os
import uuid


# ============================================================================
# Marker Registration
# ============================================================================

def pytest_configure(config):
    """Register custom markers to avoid warnings."""
    config.addinivalue_line(
        "markers", "e2e: End-to-end tests that run full workflow (may be slow)"
    )
    config.addinivalue_line(
        "markers", "slow: Tests that take significant time (>5s)"
    )
    config.addinivalue_line(
        "markers", "unit: Unit tests (fast, isolated)"
    )
    config.addinivalue_line(
        "markers", "integration: Integration tests (multiple components)"
    )
    config.addinivalue_line(
        "markers", "skip_ci: Tests to skip in CI (requires manual setup)"
    )
    # NOTE: 'llm' marker is registered in pytest.ini (canonical location)


# ============================================================================
# Collection Hooks for CI Optimization
# ============================================================================

def pytest_collection_modifyitems(config, items):
    """
    Modify test collection based on command-line options.

    Usage:
        pytest -m "not e2e"           # Skip e2e tests (fast dev loop)
        pytest -m "not slow"          # Skip slow tests
        pytest -m "unit"              # Only unit tests
        pytest -m "e2e"               # Only e2e tests
        pytest -m "e2e and not slow"  # E2E but not slow ones
        pytest -m "llm"               # Only LLM tests (explicit opt-in)
        RUN_LLM_TESTS=true pytest     # Include LLM tests
    """
    # Check if we're in CI mode (skip slow tests by default)
    if os.environ.get("CI") == "true":
        skip_slow = pytest.mark.skip(reason="Slow test skipped in CI by default")
        for item in items:
            if "slow" in item.keywords and "e2e" in item.keywords:
                # Only skip if both slow AND e2e
                item.add_marker(skip_slow)

    # Skip LLM tests unless explicitly requested
    # LLM tests require actual API calls and are expensive
    run_llm_tests = os.environ.get("RUN_LLM_TESTS", "").lower() == "true"
    user_selected_llm = config.option.markexpr and "llm" in config.option.markexpr

    if not run_llm_tests and not user_selected_llm:
        skip_llm = pytest.mark.skip(
            reason="LLM tests skipped by default. Set RUN_LLM_TESTS=true or use -m llm to run."
        )
        for item in items:
            if "llm" in item.keywords:
                item.add_marker(skip_llm)


# ============================================================================
# Environment Fixtures
# ============================================================================

# NOTE: Removed session-scoped event_loop fixture.
# pytest-asyncio is configured with asyncio_default_fixture_loop_scope = function
# in pytest.ini, so each test gets its own event loop. This prevents the
# "Event loop is closed" error that occurred when the LLM's aiohttp client
# was bound to a session-scoped loop that got closed between tests.


@pytest.fixture(autouse=True)
def setup_test_environment():
    """Set up test environment variables."""
    # Store original values
    original_env = {}
    test_vars = {
        "USE_TURN_LLM_FALLBACK": "false",  # Disable LLM fallback by default
        "DEBUG": "true",
        "TESTING": "true",
    }

    for key, value in test_vars.items():
        original_env[key] = os.environ.get(key)
        os.environ[key] = value

    yield

    # Restore original values
    for key, original_value in original_env.items():
        if original_value is None:
            os.environ.pop(key, None)
        else:
            os.environ[key] = original_value


# ============================================================================
# Session Fixtures
# ============================================================================

@pytest.fixture
def unique_session_id() -> str:
    """Generate a unique session ID for test isolation."""
    return f"test-{uuid.uuid4().hex[:8]}"


@pytest.fixture
def unique_user_id() -> str:
    """Generate a unique user ID for test isolation."""
    return f"user-{uuid.uuid4().hex[:8]}"


@pytest.fixture
def session_pair() -> tuple:
    """Generate a pair of unique session IDs for isolation tests."""
    return (
        f"test-a-{uuid.uuid4().hex[:8]}",
        f"test-b-{uuid.uuid4().hex[:8]}",
    )


# ============================================================================
# Mock Fixtures
# ============================================================================

@pytest.fixture
def mock_shown_companies():
    """Sample shown companies for testing positional references."""
    return [
        {"id": "company-1", "name": "Stripe", "industry": "Fintech"},
        {"id": "company-2", "name": "Adyen", "industry": "Fintech"},
        {"id": "company-3", "name": "Mollie", "industry": "Fintech"},
        {"id": "company-4", "name": "Bunq", "industry": "Fintech"},
        {"id": "company-5", "name": "Klarna", "industry": "Fintech"},
    ]


@pytest.fixture
def mock_search_context():
    """Sample search context for testing refinements."""
    return {
        "current_search": {
            "industry": "fintech",
            "location": "Amsterdam",
        },
        "shown_companies": [],
        "turn_count": 1,
    }


@pytest.fixture
def mock_conversation_context():
    """Full mock conversation context."""
    return {
        "current_search": {
            "industry": "fintech",
            "location": "Amsterdam",
            "company_type": "startup",
        },
        "shown_companies": [
            {"id": "c1", "name": "Company A"},
            {"id": "c2", "name": "Company B"},
        ],
        "filters_applied": ["remote"],
        "turn_count": 3,
        "last_intent": "search_companies",
    }


# ============================================================================
# Ontology Cache Fixtures
# ============================================================================

@pytest.fixture(scope="session", autouse=True)
def initialize_ontology_cache():
    """
    Initialize the global ontology cache for tests that need it.

    This is session-scoped so the cache is loaded once per test session,
    not for each test. This significantly speeds up e2e tests that rely
    on ontology lookups.
    """
    from core.ontology_cache import init_ontology_cache
    try:
        stats = init_ontology_cache()
        print(f"\n[conftest] Ontology cache initialized: {stats}")
    except (FileNotFoundError, OSError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; ontology cache init is best-effort in tests.
        print(f"\n[conftest] Warning: Could not initialize ontology cache: {e}")
    yield


# ============================================================================
# Workflow Fixtures
# ============================================================================

@pytest.fixture
async def workflow():
    """Get the compiled workflow for reuse across tests."""
    from graph.workflow.graph import get_enhanced_workflow
    return await get_enhanced_workflow()


@pytest.fixture
async def test_workflow(initialize_ontology_cache):
    """
    Create a fresh workflow with its own checkpointer for each test.

    This avoids the 'bound to different event loop' error that occurs when
    multiple async tests share a global checkpointer. Each test gets its own
    checkpointer bound to the current event loop.

    Usage:
        @pytest.mark.asyncio
        async def test_my_feature(test_workflow):
            result = await test_workflow.ainvoke(...)
    """
    from graph.workflow.graph import create_test_workflow
    return await create_test_workflow()


# ============================================================================
# Cleanup Fixtures
# ============================================================================

@pytest.fixture(autouse=True)
def reset_telemetry():
    """Reset turn classification telemetry after each test."""
    yield

    try:
        from graph.components.turn_utils import reset_turn_telemetry
        reset_turn_telemetry()
    except ImportError:
        pass  # Module not available


# ============================================================================
# Helper Functions
# ============================================================================

def assert_turn_invariant(turn_classification: dict):
    """
    Assert that turn classification satisfies key invariants.

    Use this in tests to verify turn_type → preserve_* flag relationships.
    """
    turn_type = turn_classification.get("turn_type")
    preserve_context = turn_classification.get("preserve_context")
    preserve_shown = turn_classification.get("preserve_shown")

    if turn_type == "new_search":
        assert preserve_context is False, \
            f"INVARIANT: new_search must have preserve_context=False, got {preserve_context}"
        assert preserve_shown is False, \
            f"INVARIANT: new_search must have preserve_shown=False, got {preserve_shown}"

    elif turn_type == "refinement":
        assert preserve_context is True, \
            f"INVARIANT: refinement must have preserve_context=True, got {preserve_context}"

    elif turn_type == "continuation":
        assert preserve_context is True, \
            f"INVARIANT: continuation must have preserve_context=True, got {preserve_context}"
        assert preserve_shown is True, \
            f"INVARIANT: continuation must have preserve_shown=True, got {preserve_shown}"

    elif turn_type == "clarification_answer":
        assert preserve_context is True, \
            f"INVARIANT: clarification_answer must have preserve_context=True, got {preserve_context}"


# Export helper for use in tests
__all__ = [
    "assert_turn_invariant",
    "unique_session_id",
    "unique_user_id",
    "mock_shown_companies",
    "mock_search_context",
    "mock_conversation_context",
]
