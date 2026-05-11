"""
run_post_voice_tasks handler. Audit G4.

The voice agent currently runs persona-summary + LMR generation + referral
code creation via FastAPI's background_tasks.add_task. That's
in-process — if the API worker is restarted (deploy, OOM, Railway
shuffle, etc.) between the voice session ending and the persona being
persisted, the user's session data is silently lost.

This handler wraps the existing run_post_voice_tasks in the persistent
D1 queue. Behaviour:

  - The job survives worker restart (it's a row in background_jobs).
  - The 10-minute stale-running rescue in services/job_queue.py re-queues
    the job if a worker dies mid-execution.
  - Idempotency_key keyed by (user_id, minute) prevents re-enqueue spam
    when the frontend retries the POST.
  - The wrapped function already has per-subtask try/except for transient
    errors; partial success is logged but does not raise. The queue's
    retry path therefore only fires on UNHANDLED exceptions (config
    errors, import failures, etc.).

Payload:
  { "user_id": "<uuid>" }
"""

from __future__ import annotations

import logging
from typing import Any, Dict, Optional

from services.job_queue import register_handler

logger = logging.getLogger(__name__)


@register_handler("run_post_voice_tasks")
async def handle_run_post_voice_tasks(
    payload: Dict[str, Any],
    user_id: Optional[str],
) -> None:
    """Run persona + LMR + referral generation for the user.

    payload.user_id and the job's user_id MUST agree. The job's user_id
    column is the canonical source for RLS on background_jobs reads;
    payload.user_id is what the wrapped function consumes.
    """
    payload_user_id = payload.get("user_id")
    if not payload_user_id:
        raise ValueError("run_post_voice_tasks payload missing 'user_id'")

    if user_id and user_id != payload_user_id:
        # Defensive — the route MUST enqueue with user_id = payload.user_id.
        raise RuntimeError(
            f"run_post_voice_tasks owner mismatch user_id={user_id} payload={payload_user_id}"
        )

    # Lazy import to avoid pulling Gemini + LiveKit graphs at handler-registration time.
    from agents.post_voice_tasks import run_post_voice_tasks

    logger.info("POST_VOICE_TASKS_HANDLER_START user=%s", payload_user_id[:8])
    await run_post_voice_tasks(payload_user_id)
    logger.info("POST_VOICE_TASKS_HANDLER_DONE user=%s", payload_user_id[:8])
