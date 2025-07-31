"""Test configuration and fixtures"""

import pytest
import asyncio
from typing import AsyncGenerator
from httpx import AsyncClient
from fastapi.testclient import TestClient

# Import your app
import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'backend'))

from main import app
from graph.workflow_refactored import get_enhanced_workflow
from config.settings import settings

# Set test environment
os.environ["DEBUG"] = "true"
os.environ["DATABASE_URL"] = "sqlite:///test_career_advisor.db"

@pytest.fixture(scope="session")
def event_loop():
    """Create an instance of the default event loop for the test session."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()

@pytest.fixture
def client():
    """Create a test client for the FastAPI app."""
    return TestClient(app)

@pytest.fixture
async def async_client() -> AsyncGenerator[AsyncClient, None]:
    """Create an async test client."""
    async with AsyncClient(app=app, base_url="http://test") as ac:
        yield ac

@pytest.fixture
async def workflow():
    """Create a workflow instance for testing."""
    return await get_enhanced_workflow()

@pytest.fixture
def sample_conversation_state():
    """Sample conversation state for testing."""
    return {
        "thread_id": "test-thread-123",
        "current_message": "Show me companies in fintech",
        "messages": [],
        "profile": {},
        "conversation_context": {"turn_count": 0},
        "extracted_fields": {},
        "normalized_fields": {},
        "extraction_metadata": {},
        "query_results": {},
        "enriched_results": []
    }

@pytest.fixture
def sample_companies():
    """Sample company data for testing."""
    return [
        {
            "id": "1",
            "name": "Adyen",
            "industry": "Financial Technology",
            "location": "Amsterdam, Netherlands",
            "company_type": "public",
            "description": "Global payment platform",
            "relevance_score": 0.95
        },
        {
            "id": "2", 
            "name": "Revolut",
            "industry": "Financial Technology",
            "location": "London, UK",
            "company_type": "scaleup",
            "description": "Digital banking alternative",
            "relevance_score": 0.88
        }
    ]