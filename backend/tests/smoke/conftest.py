# backend/tests/smoke/conftest.py
"""
Pytest configuration for smoke tests.
"""

import pytest
import sys
from pathlib import Path

# Ensure backend is in path
backend_path = Path(__file__).parent.parent.parent
sys.path.insert(0, str(backend_path))


@pytest.fixture(scope="session")
def event_loop():
    """Create event loop for async tests."""
    import asyncio
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest.fixture(autouse=True)
def setup_logging():
    """Configure logging for tests."""
    import logging
    logging.basicConfig(level=logging.WARNING)
    # Enable debug for state tracer during tests
    logging.getLogger("state_tracer").setLevel(logging.DEBUG)
    logging.getLogger("contracts").setLevel(logging.DEBUG)
