# backend/utils/background_tasks.py
"""
Helpers for fire-and-forget background tasks.

Plain `asyncio.create_task(coro)` swallows exceptions: if the task fails,
nothing logs the failure unless someone awaits the task. The audit called
this out for analytics / activity-logging tasks scattered across the
routes — all silent failure paths.

`safe_create_task` attaches a done-callback that logs any unhandled
exception. Cancellation is not treated as an error. The returned task
behaves like the one from `asyncio.create_task`, so callers can still
await it or store a reference.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Coroutine, Optional

logger = logging.getLogger(__name__)


def _log_task_exception(task: "asyncio.Task[object]") -> None:
    if task.cancelled():
        return
    exc = task.exception()
    if exc is None:
        return
    logger.error(
        "BACKGROUND_TASK_FAILED name=%s error=%s",
        task.get_name(), exc, exc_info=exc,
    )


def safe_create_task(
    coro: Coroutine[object, object, object],
    *,
    name: Optional[str] = None,
) -> "asyncio.Task[object]":
    """Schedule `coro` as a background task with error logging.

    Equivalent to `asyncio.create_task(coro)` but attaches a done-callback
    that logs any unhandled exception (other than cancellation). Use for
    fire-and-forget analytics, activity logs, or other side effects whose
    failure should not break the caller but must be observable.
    """
    task = asyncio.create_task(coro, name=name)
    task.add_done_callback(_log_task_exception)
    return task
