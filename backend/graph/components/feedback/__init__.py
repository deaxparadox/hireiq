# graph/nodes/feedback/__init__.py
"""
Feedback processing node.

Enhanced feedback processing with comprehensive learning and state management.
Handles message summarization, interaction logging, profile finalization,
and state cleanup after response generation.

Exports:
    process_feedback: Process feedback and finalize turn

Service: services/response_service.py

Constants (for backward compatibility):
    MAX_MESSAGES_BEFORE_SUMMARIZATION: 20
    MESSAGES_TO_KEEP_FULL: 6
    MESSAGES_TO_SUMMARIZE: 10
"""

from graph.state import ConversationState, ConversationPhase
from core.metrics import track_node_execution
from middleware.error_handler import get_error_handler
from services.conversation.response_service import get_response_service, FeedbackResult
from langchain_core.messages import AIMessage
import logging
from typing import Dict, Any

logger = logging.getLogger(__name__)
error_handler = get_error_handler("feedback")

# Constants for backward compatibility
MAX_MESSAGES_BEFORE_SUMMARIZATION = 20
MESSAGES_TO_KEEP_FULL = 6
MESSAGES_TO_SUMMARIZE = 10


@track_node_execution("feedback")
async def process_feedback(state: ConversationState) -> ConversationState:
    """
    Enhanced feedback processing with comprehensive state management.

    This wrapper:
    1. Extracts inputs from state
    2. Calls stateless service
    3. Applies service result to state (state mutation happens here, not in service)

    Features:
    - Message summarization for bounded conversation history
    - Interaction data collection for analytics
    - Profile finalization
    - State cleanup for next turn

    Args:
        state: Current conversation state

    Returns:
        Updated state with feedback processed
    """
    thread_id = state.get("thread_id", "unknown")

    logger.info(f"\n{'='*80}")
    logger.info(f"FEEDBACK PROCESSOR - DELEGATING TO SERVICE")
    logger.info(f"Thread ID: {thread_id}")
    logger.info(f"{'='*80}")

    try:
        # Extract inputs from state
        response = state.get("response", "")
        response_type = state.get("response_type", "generated")
        messages = state.get("messages", [])
        profile = state.get("profile", {})
        conversation_context = state.get("conversation_context", {})
        extraction_metadata = state.get("extraction_metadata", {})
        query_results = state.get("query_results", {})
        enriched_results = state.get("enriched_results", [])
        normalization_metadata = state.get("normalization_metadata", {})
        routing_confidence = state.get("routing_confidence", 0.0)

        # Get conversation phase (handle enum)
        conversation_phase = state.get("conversation_phase", ConversationPhase.GREETING)
        phase_value = conversation_phase.value if hasattr(conversation_phase, 'value') else str(conversation_phase)

        # Call stateless service
        service = get_response_service()
        result: FeedbackResult = await service.process_feedback(
            response=response,
            response_type=response_type,
            messages=messages,
            profile=profile,
            conversation_context=conversation_context,
            extraction_metadata=extraction_metadata,
            query_results=query_results,
            enriched_results=enriched_results,
            conversation_phase=phase_value,
            routing_confidence=routing_confidence,
            normalization_metadata=normalization_metadata,
            thread_id=thread_id
        )

        # Apply service results to state (state mutation happens in wrapper, not service)
        if not result.success:
            logger.error(f"[{thread_id}] Feedback service failed: {result.error_id}")
            # Still apply fallback messages if available
            if result.messages_updated:
                state["messages"] = result.messages_updated
            return state

        # Apply successful results to state
        state["messages"] = result.messages_updated
        state["interaction_feedback"] = result.interaction_data

        # Update conversation context with summarization info if performed
        if result.summarization_performed:
            context = state.get("conversation_context", {})
            context["last_summarization"] = result.summarization_metadata
            state["conversation_context"] = context
            logger.info(f"[{thread_id}] Summarization metadata applied to context")

        # Apply profile updates
        if result.profile_updates:
            current_profile = state.get("profile", {})
            current_profile.update(result.profile_updates)
            state["profile"] = current_profile
            logger.info(f"[{thread_id}] Profile updates applied: {list(result.profile_updates.keys())}")

        # Cleanup temporary state fields
        for field in result.fields_to_cleanup:
            state.pop(field, None)

        logger.info(f"[{thread_id}] Feedback processing complete")
        return state

    except (RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; feedback wrapper should degrade on expected runtime/shape errors.
        error_id = error_handler.capture_error(e, thread_id=thread_id)
        logger.error(f"[{thread_id}] Feedback processing error: {error_id}")

        # Minimal cleanup - at least add response to messages
        if state.get("response"):
            messages = state.get("messages", [])
            messages.append(AIMessage(content=state["response"]))
            state["messages"] = messages

        return state


__all__ = ['process_feedback']
