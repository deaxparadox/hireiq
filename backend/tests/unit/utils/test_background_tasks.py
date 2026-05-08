"""Unit tests for utils.background_tasks.safe_create_task."""

import asyncio
import logging

import pytest

from utils.background_tasks import safe_create_task


@pytest.mark.asyncio
async def test_safe_create_task_success_completes_without_log(caplog):
    async def ok():
        return 42

    with caplog.at_level(logging.ERROR, logger="utils.background_tasks"):
        task = safe_create_task(ok(), name="ok_task")
        result = await task

    assert result == 42
    assert not [r for r in caplog.records if r.levelno >= logging.ERROR]


@pytest.mark.asyncio
async def test_safe_create_task_logs_unhandled_exception(caplog):
    async def boom():
        raise RuntimeError("kaboom")

    caplog.set_level(logging.ERROR)
    task = safe_create_task(boom(), name="boom_task")
    with pytest.raises(RuntimeError):
        await task
    # Yield once so the done-callback has a chance to run after the task
    # transitions to done state.
    await asyncio.sleep(0)

    rendered = [r.getMessage() for r in caplog.records if r.levelno >= logging.ERROR]
    assert any(
        "BACKGROUND_TASK_FAILED" in msg and "boom_task" in msg for msg in rendered
    ), f"expected an ERROR log naming the failing task; got {rendered!r}"


@pytest.mark.asyncio
async def test_safe_create_task_cancellation_does_not_log(caplog):
    async def long():
        await asyncio.sleep(60)

    with caplog.at_level(logging.ERROR, logger="utils.background_tasks"):
        task = safe_create_task(long(), name="cancel_task")
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task

    assert not [r for r in caplog.records if r.levelno >= logging.ERROR]
