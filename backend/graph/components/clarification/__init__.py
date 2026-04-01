# graph/nodes/clarification/__init__.py
"""
Clarification generation node.

Enhanced clarification with intelligent question generation and context-aware
ambiguity resolution. Generates helpful clarification questions when user
intent is unclear or additional information is needed.

Exports:
    generate_clarification: Generate clarification question for user
    generate_contextual_clarification: Generate context-aware clarification (alias)
    should_request_clarification: Check if clarification should be requested

Service: services/response_service.py
"""

from graph.state import ConversationState
from core.metrics import track_node_execution
from core.routing_config import CLARIFICATION_CONFIDENCE_MIN
from middleware.error_handler import get_error_handler
from services.conversation.response_service import get_response_service, ClarificationResult
from typing import Dict
import logging
from datetime import datetime

logger = logging.getLogger(__name__)
error_handler = get_error_handler("clarification")


@track_node_execution("clarification")
async def generate_clarification(state: ConversationState) -> ConversationState:
    """
    Generate intelligent clarification questions - main entry point.

    This wrapper:
    1. Extracts inputs from state
    2. Calls stateless service
    3. Applies service result to state (state mutation happens here, not in service)

    Clarification Types:
    - Missing search criteria (industry, location, etc.)
    - Ambiguous references
    - Vague intent
    - Multiple possible interpretations
    - Profile completion prompts

    Args:
        state: Current conversation state

    Returns:
        Updated state with clarification response
    """
    thread_id = state.get("thread_id", "unknown")

    logger.info(f"\n{'='*80}")
    logger.info(f"CLARIFICATION GENERATOR - DELEGATING TO SERVICE")
    logger.info(f"Thread ID: {thread_id}")
    logger.info(f"{'='*80}")

    try:
        # Extract inputs from state
        clarification_needed = state.get("clarification_needed", "general")
        extraction_metadata = state.get("extraction_metadata", {})
        conversation_context = state.get("conversation_context", {})
        profile = state.get("profile", {})
        current_message = state.get("current_message", "")
        extracted_fields = state.get("extracted_fields", {})
        pending_clarifications = state.get("pending_clarifications", [])
        turn_count = state.get("turn_count", 0)

        # Call stateless service
        service = get_response_service()
        result: ClarificationResult = await service.generate_clarification(
            clarification_needed=clarification_needed,
            extraction_metadata=extraction_metadata,
            conversation_context=conversation_context,
            profile=profile,
            current_message=current_message,
            extracted_fields=extracted_fields,
            pending_clarifications=pending_clarifications,
            turn_count=turn_count,
            thread_id=thread_id
        )

        # Apply service results to state (state mutation happens in wrapper, not service)
        if not result.success:
            logger.error(f"[{thread_id}] Clarification service failed: {result.error_id}")
            state["response"] = result.response  # Use fallback response
            state["response_type"] = "clarification"
            return state

        # Apply successful results to state
        state["response"] = result.response
        state["response_type"] = result.response_type

        if result.clarification_metadata:
            state["clarification_metadata"] = result.clarification_metadata

        # Update pending clarifications if changed
        if result.pending_clarifications_updated:
            state["pending_clarifications"] = result.pending_clarifications_updated

        logger.info(f"[{thread_id}] Clarification generated successfully")
        return state

    except (RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; clarification wrapper should degrade on expected runtime/shape errors.
        error_id = error_handler.capture_error(e, thread_id=thread_id)
        logger.error(f"[{thread_id}] Clarification error: {error_id}")

        # Fallback clarification
        state["response"] = "What would you like to explore? I can help you find companies and opportunities."
        state["response_type"] = "clarification"

        return state


async def generate_contextual_clarification(state: ConversationState) -> ConversationState:
    """
    Generate smart clarifications for ambiguous intents.

    This is now handled within generate_clarification when
    extraction_metadata.needs_clarification is True.
    Kept for backward compatibility.

    Args:
        state: Current conversation state

    Returns:
        Updated state with clarification response
    """
    # Delegate to main function which handles contextual clarification
    return await generate_clarification(state)


def should_request_clarification(state: ConversationState) -> bool:
    """
    Determine if clarification should be requested based on extraction metadata.
    Helper function for routing decisions.

    Args:
        state: Current conversation state

    Returns:
        True if clarification should be requested
    """
    metadata = state.get("extraction_metadata", {})
    service = get_response_service()
    return service.should_request_clarification(
        extraction_metadata=metadata,
        clarification_confidence_min=CLARIFICATION_CONFIDENCE_MIN
    )


__all__ = [
    'generate_clarification',
    'generate_contextual_clarification',
    'should_request_clarification',
]
