# backend/graph/nodes_v3/clarify_user.py
"""
Composite Node 6: CLARIFY USER

Generate clarification questions.

From: clarification (no merge, logic unchanged)
LLM: Gemini Flash (for generating clarification)

Orchestration Only - calls existing function from graph/nodes/*
(Will migrate to domains/response/* in Phase 4)
"""

from graph.state import ConversationState
from typing import Dict, Any
import logging

# Import existing node function (preserved logic)
# Phase 1-3: Import from graph/nodes/*
# Phase 4+: Will import from domains/response/*
from graph.nodes.clarification import generate_clarification

# Import error handling
from middleware.error_handler import global_error_handler

logger = logging.getLogger(__name__)


async def clarify_user_node(
    state: ConversationState,
    node_tracker: Any = None
) -> ConversationState:
    """
    Composite Node 6: Generate clarification questions.

    Args:
        state: Current conversation state
        node_tracker: Optional NodeTracker instance for execution tracking

    Returns:
        Updated state with clarification response
    """
    thread_id = state.get("thread_id", "unknown")

    if node_tracker:
        node_tracker.track_node_start("clarify_user", thread_id)

    try:
        logger.info(f"[{thread_id}] CLARIFY_USER: Generating clarification")

        # Call existing clarification function
        state = await generate_clarification(state)

        response = state.get("response", "")
        logger.info(f"[{thread_id}]   Clarification: {len(response)} chars")

        logger.info(f"[{thread_id}] CLARIFY_USER: Complete")

        if node_tracker:
            node_tracker.track_node_end("clarify_user", True, thread_id, state)

        return state

    except Exception as e:
        error_id = global_error_handler.capture_error(
            e, node_name="clarify_user", thread_id=thread_id
        )
        logger.error(f"[{thread_id}] CLARIFY_USER FAILED: {error_id} - {e}")

        if node_tracker:
            node_tracker.track_node_end("clarify_user", False, thread_id)

        # Fallback clarification
        state["response"] = "What would you like to explore? I can help you find companies and opportunities."
        state["response_type"] = "clarification"
        return state
