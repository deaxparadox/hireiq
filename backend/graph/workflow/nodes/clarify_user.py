# backend/graph/nodes_v3/clarify_user.py
"""
Composite Node 6: CLARIFY USER

Generate clarification questions.

From: clarification (no merge, logic unchanged)
LLM: Gemini Flash (for generating clarification)

Orchestration Only - thin wrapper that calls service layer.

Architecture:
- Service: ResponseService.generate_clarification() handles logic
- Node: Handles state mutation using service results
"""

from graph.state import ConversationState
from typing import Dict, Any
import logging
import httpx
from postgrest.exceptions import APIError as PostgrestAPIError

# Service layer import
from services.conversation.response_service import get_response_service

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

        # Get service instance
        response_service = get_response_service()

        # Call service with explicit state fields
        result = await response_service.generate_clarification(
            clarification_needed=state.get("clarification_needed", "general"),
            extraction_metadata=state.get("extraction_metadata", {}),
            conversation_context=state.get("conversation_context", {}),
            profile=state.get("profile", {}),
            current_message=state.get("current_message", ""),
            extracted_fields=state.get("extracted_fields", {}),
            pending_clarifications=state.get("pending_clarifications", []),
            turn_count=state.get("turn_count", 0),
            thread_id=thread_id,
        )

        # Apply results to state (explicit state mutation)
        if result.success:
            state["response"] = result.response
            state["response_type"] = result.response_type
        else:
            # Service failed but returned fallback
            state["response"] = result.response
            state["response_type"] = result.response_type

        # Signal generate_response to skip its LLM call — clarification is final
        state["skip_response_generation"] = True

        logger.info(f"[{thread_id}]   Clarification: {len(result.response)} chars")
        logger.info(f"[{thread_id}] CLARIFY_USER: Complete")

        if node_tracker:
            node_tracker.track_node_end("clarify_user", True, thread_id, state)

        return state

    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; clarify_user should only fall back on expected transport/state errors.
        error_id = global_error_handler.capture_error(
            e, node_name="clarify_user", thread_id=thread_id
        )
        logger.error(f"[{thread_id}] CLARIFY_USER FAILED: {error_id} - {e}")

        if node_tracker:
            node_tracker.track_node_end("clarify_user", False, thread_id)

        # Fallback clarification
        state["response"] = "What would you like to explore? I can help you find companies and opportunities."
        state["response_type"] = "clarification"
        state["skip_response_generation"] = True
        return state
