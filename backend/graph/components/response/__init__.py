# graph/nodes/response/__init__.py
"""
Response generation node.

Enhanced response generation with context-aware natural language generation.
Creates personalized, conversational responses based on search results,
user profile, and conversation context.

Exports:
    generate_contextual_response: Generate contextual response for user

Service: services/response_service.py
"""

from graph.state import ConversationState, ConversationPhase
from core.metrics import track_node_execution
from core.search_context import get_search_context
from middleware.error_handler import get_error_handler
from services.conversation.response_service import get_response_service, ResponseGenerationResult
import logging
from typing import Dict, Any

logger = logging.getLogger(__name__)
error_handler = get_error_handler("response")


@track_node_execution("response")
async def generate_contextual_response(state: ConversationState) -> ConversationState:
    """
    Generate contextual response based on search results and conversation state.

    This wrapper:
    1. Extracts inputs from state
    2. Calls stateless service
    3. Applies service result to state (state mutation happens here, not in service)

    Response Types:
    - Search results presentation
    - Company detail responses
    - Clarification requests
    - Greeting/farewell messages
    - Error recovery messages
    - Profile acknowledgment
    - Conversational follow-ups

    Args:
        state: Current conversation state

    Returns:
        Updated state with generated response
    """
    thread_id = state.get("thread_id", "unknown")

    logger.info(f"\n{'='*80}")
    logger.info(f"RESPONSE GENERATION - DELEGATING TO SERVICE")
    logger.info(f"Thread ID: {thread_id}")
    logger.info(f"{'='*80}")

    try:
        # Extract inputs from state
        enriched_results = state.get("enriched_results") or []
        query_results = state.get("query_results") or {}
        profile = state.get("profile") or {}
        current_message = state.get("current_message", "")
        extracted_fields = state.get("extracted_fields") or {}
        normalized_fields = state.get("normalized_fields") or {}
        extraction_metadata = state.get("extraction_metadata") or {}
        conversation_context = state.get("conversation_context") or {}
        routing_decision = state.get("routing_decision") or {}

        # Get conversation phase (handle enum)
        conversation_phase = state.get("conversation_phase", ConversationPhase.GREETING)
        phase_value = conversation_phase.value if hasattr(conversation_phase, 'value') else str(conversation_phase)

        # Get search context as dict
        search_ctx = get_search_context(state)
        search_context_dict = {
            "industry": search_ctx.industry,
            "location": search_ctx.location,
            "role": search_ctx.role,
            "company_type": search_ctx.company_type,
            "company_name": search_ctx.company_name,
        }

        # Call stateless service
        service = get_response_service()
        result: ResponseGenerationResult = await service.generate_response(
            enriched_results=enriched_results,
            query_results=query_results,
            profile=profile,
            current_message=current_message,
            extracted_fields=extracted_fields,
            normalized_fields=normalized_fields,
            extraction_metadata=extraction_metadata,
            conversation_context=conversation_context,
            conversation_phase=phase_value,
            routing_decision=routing_decision,
            search_context=search_context_dict,
            thread_id=thread_id
        )

        # Apply service result to state (state mutation happens in wrapper, not service)
        if not result.success:
            logger.error(f"[{thread_id}] Response generation service failed: {result.error_id}")
            state["response"] = result.response  # Use fallback response
            state["response_type"] = "error"
            state["response_metadata"] = {"error": result.error_id}
            return state

        # Apply successful response to state
        state["response"] = result.response
        state["response_type"] = result.response_type
        state["response_metadata"] = {
            "company_count": result.company_count,
            "has_profile_context": result.has_profile_context,
            "includes_suggestions": result.includes_suggestions,
            "response_variant": result.response_variant,
            "processing_time": result.processing_time,
            "generation_strategy": result.generation_strategy
        }

        # Apply panel data if available
        if result.panel_data:
            state["panel_data"] = result.panel_data

        # Log response generation results
        _log_response_results(result, thread_id)

        return state

    except Exception as e:
        error_id = error_handler.capture_error(
            e,
            thread_id=thread_id,
            context={"stage": "response", "message": state.get("current_message", "")}
        )

        logger.error(f"[{thread_id}] Response generation error: {error_id}")

        # Fallback response
        state["response"] = (
            "I found some interesting companies for you. "
            "Let me know if you'd like more details about any of them, "
            "or if you'd like to refine your search."
        )
        state["response_type"] = "fallback"
        state["response_metadata"] = {
            "error": error_id,
            "fallback": True
        }

        return state


def _log_response_results(result: ResponseGenerationResult, thread_id: str):
    """Log response generation results."""
    logger.info(f"[{thread_id}] RESPONSE GENERATION COMPLETE:")
    logger.info(f"  Response Type: {result.response_type}")
    logger.info(f"  Company Count: {result.company_count}")
    logger.info(f"  Has Profile Context: {result.has_profile_context}")
    logger.info(f"  Includes Suggestions: {result.includes_suggestions}")
    logger.info(f"  Response Variant: {result.response_variant}")
    logger.info(f"  Generation Strategy: {result.generation_strategy}")
    logger.info(f"  Processing Time: {result.processing_time:.3f}s")

    # Log response preview
    response_preview = result.response[:100] + "..." if len(result.response) > 100 else result.response
    logger.info(f"  Response Preview: {response_preview}")


__all__ = ['generate_contextual_response']
