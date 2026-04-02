"""
Unit tests for voice agent session timeout and metrics (backend/agents/voice_agent.py).

Verifies SESSION_TIMEOUT_SECONDS and that session metrics exist and are numeric.
Does not run the agent or LiveKit.

Run from backend: pytest tests/unit/test_voice_agent_session.py -v
"""

import sys
import types
from pathlib import Path

import pytest

_backend = Path(__file__).resolve().parent.parent.parent
if str(_backend) not in sys.path:
    sys.path.insert(0, str(_backend))
# Ensure agents dir is on path so "voice_agent" resolves to agents/voice_agent.py
_agents = _backend / "agents"
if str(_agents) not in sys.path:
    sys.path.insert(0, str(_agents))

# Stub "database" so voice_agent can be imported without real Supabase (unit test only)
_db = types.ModuleType("database")
_db.supabase_client = None
_db.get_user_profile = lambda *a, **kw: None
sys.modules["database"] = _db


def test_session_timeout_constant():
    """Session timeout is 30 minutes."""
    from voice_agent import SESSION_TIMEOUT_SECONDS

    assert SESSION_TIMEOUT_SECONDS == 30 * 60


def test_voice_session_metrics_exist():
    """Module has metrics counters for started and errored sessions."""
    import voice_agent as voice_agent

    assert hasattr(voice_agent, "_voice_sessions_started")
    assert hasattr(voice_agent, "_voice_sessions_errored")
    assert isinstance(voice_agent._voice_sessions_started, int)
    assert isinstance(voice_agent._voice_sessions_errored, int)
