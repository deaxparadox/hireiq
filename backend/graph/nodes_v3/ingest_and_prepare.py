# backend/graph/nodes_v3/ingest_and_prepare.py
"""
Composite Node 1: INGEST AND PREPARE

Entry point - user identification and state initialization.

Merges: check_user + clear_turn_state
LLM: None

Orchestration Only - thin wrapper that calls domain functions.

Logic previously in:
- graph/nodes/user_check.py -> domains/conversation (check_user_status)
- graph/nodes/state_lifecycle.py -> domains/conversation (clear_turn_state)
"""

from graph.state import ConversationState
from typing import Dict, Any
import logging

# Phase 4: Import from domains/ (re-exports from original locations)
from domains.conversation import check_user_status, clear_turn_state

# Import metrics and error handling
from core.metrics import metrics_collector
from middleware.error_handler import global_error_handler

# Import workflow monitor for SSE
from utils.workflow_monitor import track_node

logger = logging.getLogger(__name__)


async def ingest_and_prepare_node(
    state: ConversationState,
    node_tracker: Any = None
) -> ConversationState:
    """
    Composite Node 1: Entry point - user identification and state initialization.

    Flow:
    1. Start workflow tracking
    2. Check if returning user, load profile
    3. Clear turn-scoped state fields
    4. Return state with routing hint (greeting vs process)

    Args:
        state: Current conversation state
        node_tracker: Optional NodeTracker instance for execution tracking

    Returns:
        Updated state with user info and cleared turn state
    """
    thread_id = state.get("thread_id", "unknown")

    # Track node start if tracker provided
    if node_tracker:
        node_tracker.start_workflow(thread_id)
        node_tracker.track_node_start("ingest_and_prepare", thread_id)

    try:
        logger.info(f"[{thread_id}] INGEST_AND_PREPARE: Starting")

        # Step 1: Check user status (call existing function)
        metrics_collector.track_conversation_start(thread_id)
        state = await check_user_status(state)

        # Step 2: Check if we should skip to greeting response
        if state.get("user_greeting"):
            logger.info(f"[{thread_id}] INGEST_AND_PREPARE: User greeting detected, skipping to response")
            state["_skip_to_response"] = True
            if node_tracker:
                node_tracker.track_node_end("ingest_and_prepare", True, thread_id, state)
            return state

        # Step 3: Clear turn-scoped state (call existing function)
        state = await clear_turn_state(state)

        state["_skip_to_response"] = False
        logger.info(f"[{thread_id}] INGEST_AND_PREPARE: Complete")

        if node_tracker:
            node_tracker.track_node_end("ingest_and_prepare", True, thread_id, state)

        return state

    except Exception as e:
        error_id = global_error_handler.capture_error(
            e, node_name="ingest_and_prepare", thread_id=thread_id
        )
        logger.error(f"[{thread_id}] INGEST_AND_PREPARE FAILED: {error_id} - {e}")

        if node_tracker:
            node_tracker.track_node_end("ingest_and_prepare", False, thread_id)

        # Graceful fallback
        state["is_returning_user"] = False
        state["_skip_to_response"] = False
        return state
