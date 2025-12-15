# backend/graph/nodes_v3/filter_context.py
"""
Composite Node 5: FILTER CONTEXT

Filter existing shown_companies for refinement turns.

From: context_filter (no merge, logic unchanged)
LLM: None

Orchestration Only - calls existing function from graph/nodes/*
(Will migrate to domains/conversation/* in Phase 4)
"""

from graph.state import ConversationState
from typing import Dict, Any
import logging

# Import existing node function (preserved logic)
# Phase 1-3: Import from graph/nodes/*
# Phase 4+: Will import from domains/conversation/*
from graph.nodes.context_filter import filter_shown_companies

# Import error handling
from middleware.error_handler import global_error_handler

logger = logging.getLogger(__name__)


async def filter_context_node(
    state: ConversationState,
    node_tracker: Any = None
) -> ConversationState:
    """
    Composite Node 5: Filter existing shown_companies for refinement turns.

    This handles multi-turn refinement queries like:
    - "Which ones offer visa sponsorship?"
    - "Only show me the remote ones"

    Args:
        state: Current conversation state
        node_tracker: Optional NodeTracker instance for execution tracking

    Returns:
        Updated state with filtered shown_companies
    """
    thread_id = state.get("thread_id", "unknown")

    if node_tracker:
        node_tracker.track_node_start("filter_context", thread_id)

    try:
        logger.info(f"[{thread_id}] FILTER_CONTEXT: Filtering shown companies")

        # Call existing filter function
        state = await filter_shown_companies(state)

        context = state.get("conversation_context", {})
        shown = len(context.get("shown_companies", []))
        logger.info(f"[{thread_id}]   Filtered to: {shown} companies")

        logger.info(f"[{thread_id}] FILTER_CONTEXT: Complete")

        if node_tracker:
            node_tracker.track_node_end("filter_context", True, thread_id, state)

        return state

    except Exception as e:
        error_id = global_error_handler.capture_error(
            e, node_name="filter_context", thread_id=thread_id
        )
        logger.error(f"[{thread_id}] FILTER_CONTEXT FAILED: {error_id} - {e}")

        if node_tracker:
            node_tracker.track_node_end("filter_context", False, thread_id)

        # Error is already logged - return state as-is per schema contract rules
        return state
