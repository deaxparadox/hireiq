"""
Unit tests for the run_post_voice_tasks job handler (audit G4).

Verifies the thin handler layer:
  - missing payload.user_id → ValueError (queue marks failed)
  - owner mismatch → RuntimeError (defensive)
  - normal path → wraps agents.post_voice_tasks.run_post_voice_tasks
  - handler registered under the correct job_type

We don't exercise the real run_post_voice_tasks here — that has its
own coverage in tests/unit/test_post_voice_tasks.py. The handler is
a thin orchestrator, so we just patch the wrapped function with a
spy and assert it was called.
"""

from __future__ import annotations

import pytest
from typing import Any, Dict, List, Optional


@pytest.fixture
def spy(monkeypatch):
    """Replace agents.post_voice_tasks.run_post_voice_tasks with a recorder."""
    calls: List[str] = []

    async def _fake(user_id: str) -> None:
        calls.append(user_id)

    monkeypatch.setattr("agents.post_voice_tasks.run_post_voice_tasks", _fake)
    return calls


@pytest.mark.asyncio
async def test_handler_invokes_wrapped_function(spy):
    from services.job_handlers.run_post_voice_tasks import handle_run_post_voice_tasks
    await handle_run_post_voice_tasks({"user_id": "u-1"}, user_id="u-1")
    assert spy == ["u-1"]


@pytest.mark.asyncio
async def test_handler_missing_user_id_raises():
    from services.job_handlers.run_post_voice_tasks import handle_run_post_voice_tasks
    with pytest.raises(ValueError, match="user_id"):
        await handle_run_post_voice_tasks({}, user_id="u-1")


@pytest.mark.asyncio
async def test_handler_owner_mismatch_raises():
    from services.job_handlers.run_post_voice_tasks import handle_run_post_voice_tasks
    with pytest.raises(RuntimeError, match="owner mismatch"):
        await handle_run_post_voice_tasks(
            {"user_id": "u-owner"}, user_id="u-attacker"
        )


@pytest.mark.asyncio
async def test_handler_job_user_none_is_allowed(spy):
    """The queue's job_user_id may be None for system-triggered runs.
    The wrapped function still receives the payload's user_id."""
    from services.job_handlers.run_post_voice_tasks import handle_run_post_voice_tasks
    await handle_run_post_voice_tasks({"user_id": "u-1"}, user_id=None)
    assert spy == ["u-1"]


@pytest.mark.asyncio
async def test_handler_registered_under_correct_job_type():
    from services import job_queue
    from services.job_handlers import run_post_voice_tasks  # noqa: F401
    assert "run_post_voice_tasks" in job_queue.JOB_HANDLERS
