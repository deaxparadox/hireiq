# backend/tests/invariants/conftest.py
"""
Shared fixtures for LangGraph invariant tests.
"""

import pytest
import asyncio
import sys
from pathlib import Path
from typing import Dict, Any
from datetime import datetime

# Ensure backend is in path
backend_path = Path(__file__).parent.parent.parent
sys.path.insert(0, str(backend_path))


@pytest.fixture(scope="session")
def event_loop():
    """Create event loop for async tests."""
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest.fixture(autouse=True)
def setup_logging():
    """Configure logging for tests."""
    import logging
    logging.basicConfig(level=logging.WARNING)
    # Enable debug for specific loggers during invariant tests
    logging.getLogger("state_tracer").setLevel(logging.DEBUG)
    logging.getLogger("contracts").setLevel(logging.DEBUG)


def create_initial_state(thread_id: str) -> Dict[str, Any]:
    """
    Create a minimal valid initial state for testing.
    
    This provides the minimum required fields for workflow execution.
    """
    return {
        "thread_id": thread_id,
        "current_message": "",
        "messages": [],
        "profile": {},
        "profile_completion": {},
        "conversation_context": {},
        "active_context": {},
        "turn_count": 0,
        "pending_clarifications": [],
        "raw_extractions": [],
        "extracted_fields": {},
        "extraction_metadata": {},
        "normalized_fields": {},
        "normalized_keys": {},
        "normalization_metadata": {},
        "dimensions": {},
        "query_results": {},
        "enriched_results": [],
        "response": "",
        "response_type": "",
        "is_returning_user": False,
        "next_action": "",
        "routing_confidence": 0.0,
        "interaction_feedback": {},
        "extraction_success": False,
        "search_completed": False,
        "post_search_context_completed": False,
        "enrichment_completed": False,
        "authenticated": False,
    }


def create_full_test_state(thread_id: str = "test-full") -> Dict[str, Any]:
    """
    Create a fully populated state for serialization tests.
    
    This exercises all state fields to ensure JSON serialization works.
    """
    state = create_initial_state(thread_id)
    
    # Add typical values for all fields
    state.update({
        "current_message": "Show me AI companies in London",
        "profile": {
            "current_role": "Software Engineer",
            "target_industry": "AI",
            "location_preference": "London",
        },
        "conversation_context": {
            "turn_count": 1,
            "shown_companies": [{"id": "1", "name": "Test Co"}],
            "current_search": {"industry": "AI", "location": "London"},
        },
        "active_context": {
            "active_filters": {},
            "pending_action": None,
            "search_params": {"industry": "AI"},
            "reference_context": {},
            "filter_stack": [],
            "sticky_context": {
                "location": "London",
                "industry": "Artificial Intelligence",
                "last_updated_turn": 1,
            },
            "last_update": datetime.now().isoformat(),
        },
        "extracted_fields": {
            "target_industry": "AI",
            "location": "London",
        },
        "extraction_metadata": {
            "success": True,
            "intent": "search_companies",
            "confidence": 0.9,
            "turn_classification": {
                "turn_type": "new_search",
                "preserve_context": False,
            },
        },
        "normalized_fields": {
            "target_industry": "Artificial Intelligence & Machine Learning",
            "location": "London, UK",
        },
        "normalized_keys": {
            "target_industry": "artificial_intelligence",
            "location": "london_uk",
        },
        "search_context": {
            "industry": "Artificial Intelligence & Machine Learning",
            "location": "London, UK",
            "turn_number": 1,
            "source": "search_companies",
        },
        "query_rewrite_metadata": {
            "original": "Show me AI companies in London",
            "rewritten": "Show me AI companies in London",
            "is_elliptical": False,
            "ellipsis_type": "none",
            "switched_field": None,
        },
        "turn_count": 1,
    })
    
    return state


@pytest.fixture
def initial_state():
    """Fixture providing a fresh initial state."""
    return create_initial_state(f"test-{datetime.now().timestamp()}")


@pytest.fixture
def full_state():
    """Fixture providing a fully populated state."""
    return create_full_test_state(f"test-full-{datetime.now().timestamp()}")


# Make helpers available to tests
__all__ = [
    "create_initial_state",
    "create_full_test_state",
]
