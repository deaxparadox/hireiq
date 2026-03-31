# graph/nodes/context_memory/__init__.py
"""
Context memory management for conversation state.

Enhanced context management with intelligent state tracking and context pollution prevention.
Implements sophisticated memory management with full observability.

This node handles:
- Session context: Ongoing conversation (user questions, intents, entities, bot answers)
- User context: User profile (skills, work history, preferences, goals, location)
- Task/contextual intent: Job search phase, extracted entities, disambiguation flags
- Short-term memory: Session state persistence within current conversation
- Long-term memory: User history, preference learning, cross-session recall
- Context retrieval: Fast, reliable state management without race conditions
- Dynamic use: Context-aware search, ranking, filtering based on user context
- Corrections handling: Efficient updating when user contradicts or changes info

Exports:
    update_context_memory: Main context memory management function

Service: services/context_memory_service.py
"""

from graph.state import ConversationState
from core.metrics import track_node_execution
from middleware.error_handler import get_error_handler
from services.conversation.context_memory_service import get_context_memory_service, ContextMemoryResult
from core.search_context import get_search_context
import logging
from typing import Dict, Any

logger = logging.getLogger(__name__)
error_handler = get_error_handler("context_memory")


@track_node_execution("context_memory")
async def update_context_memory(state: ConversationState) -> ConversationState:
    """
    Enhanced context memory management with intelligent state tracking.

    This wrapper:
    1. Extracts inputs from state
    2. Calls stateless service
    3. Applies service result to state (state mutation happens here, not in service)

    Features:
    - Intent-based context separation
    - Intelligent search context management with preservation rules
    - Profile accumulation with conflict resolution
    - Conversation flow tracking
    - Context pollution prevention
    - Memory optimization
    - Comprehensive audit trail

    Args:
        state: Current conversation state

    Returns:
        Updated state with context memory changes
    """
    thread_id = state.get("thread_id", "unknown")

    logger.info(f"\n{'='*80}")
    logger.info(f"CONTEXT MEMORY NODE - DELEGATING TO SERVICE")
    logger.info(f"Thread ID: {thread_id}")
    logger.info(f"{'='*80}")

    try:
        # Extract inputs from state
        conversation_context = state.get("conversation_context") or {}
        extracted_fields = state.get("extracted_fields") or {}
        normalized_fields = state.get("normalized_fields") or {}
        extraction_metadata = state.get("extraction_metadata") or {}
        query_results = state.get("query_results") or {}
        profile = state.get("profile") or {}
        active_context = state.get("active_context") or {}
        dimensions = state.get("dimensions") or {}
        current_message = state.get("current_message", "")

        # Get search context
        search_context = get_search_context(state)

        # Call stateless service
        service = get_context_memory_service()
        result: ContextMemoryResult = await service.update_context(
            conversation_context=conversation_context,
            extracted_fields=extracted_fields,
            normalized_fields=normalized_fields,
            extraction_metadata=extraction_metadata,
            query_results=query_results,
            profile=profile,
            active_context=active_context,
            dimensions=dimensions,
            current_message=current_message,
            search_context=search_context,
            thread_id=thread_id
        )

        # Apply service results to state (state mutation happens in wrapper, not service)
        if not result.success:
            logger.error(f"[{thread_id}] Context memory service failed: {result.error_id}")
            # Initialize context if needed even on error
            if not state.get("conversation_context"):
                state["conversation_context"] = _initialize_conversation_context()
            return state

        # Apply updated contexts
        state["conversation_context"] = result.conversation_context
        state["profile"] = result.profile
        state["dimensions"] = result.dimensions

        # Add memory metadata
        state["memory_metadata"] = {
            "processing_time": result.processing_time,
            "context_size": result.context_size,
            "profile_size": result.profile_size,
            "statistics": {
                "turn_count": result.turn_count,
                "shown_companies_count": result.shown_companies_count,
                "memory_health_score": result.memory_health_score
            },
            "phase_transition": result.phase_changed,
            "search_context_updated": result.search_context_updated
        }

        # Log completion
        logger.info(f"[{thread_id}] Context memory update complete")
        logger.info(f"  Turn: {result.turn_count}")
        logger.info(f"  Phase: {result.conversation_phase}")
        logger.info(f"  Companies shown: {result.shown_companies_count}")
        logger.info(f"  Health: {result.memory_health_score:.2f}")

        return state

    except (RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; context memory wrapper should degrade on expected runtime/shape errors.
        error_id = error_handler.capture_error(
            e,
            thread_id=thread_id,
            context={"stage": "context_memory"}
        )

        logger.error(f"[{thread_id}] Context memory error: {error_id}")

        # Minimal state update to prevent total failure
        if not state.get("conversation_context"):
            state["conversation_context"] = _initialize_conversation_context()

        return state


def _initialize_conversation_context() -> Dict[str, Any]:
    """Initialize a new conversation context with proper structure."""
    from datetime import datetime
    from graph.state import ConversationPhase

    return {
        # Basic metadata
        "turn_count": 0,
        "conversation_start": datetime.now().isoformat(),
        "last_update": datetime.now().isoformat(),

        # Search management
        "search_history": [],
        "current_search": None,
        "shown_companies": [],
        "shown_company_names": [],
        "search_context_age": 0,

        # Conversation flow
        "conversation_phase": ConversationPhase.GREETING,
        "phase_history": [],
        "intent_sequence": [],
        "routing_decisions": [],

        # User interaction tracking
        "user_engagement": {
            "questions_asked": 0,
            "searches_performed": 0,
            "companies_explored": 0,
            "profile_fields_shared": 0
        },

        # Memory optimization
        "memory_version": "2.0",
        "last_cleanup": datetime.now().isoformat(),
        "context_warnings": []
    }


__all__ = ['update_context_memory']
