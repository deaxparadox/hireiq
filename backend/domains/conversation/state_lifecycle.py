# backend/domains/conversation/state_lifecycle.py
"""
Turn-scoped state lifecycle management.

DEPRECATED: Logic has been migrated to services/user_service.py
This file now delegates to UserService for backwards compatibility.
"""

from graph.state import ConversationState
from typing import Dict, Any
import logging

logger = logging.getLogger(__name__)

# Constants kept for backwards compatibility
TURN_SCOPED_FIELDS = {
    "enriched_results": [],
    "query_results": None,
    "panel_data": None,
    "response": "",
    "clarification_needed": None
}
SEARCH_ROUTES = ["search", "context_filter", "enrichment"]
CONTINUATION_INTENTS = ["get_more_results", "search_companies"]


async def clear_turn_state(state: ConversationState) -> ConversationState:
    """
    Clear transient fields unless continuing search flow.

    DEPRECATED: Delegates to services/user_service.py
    """
    thread_id = state.get("thread_id", "unknown")

    try:
        # Import service (avoid circular import at module level)
        from services.user_service import get_user_service

        service = get_user_service()

        # Call service with explicit inputs
        result = await service.clear_turn_state(
            routing_decision=state.get("routing_decision", {}),
            extraction_metadata=state.get("extraction_metadata", {}),
            enriched_results=state.get("enriched_results", []),
            query_results=state.get("query_results"),
            panel_data=state.get("panel_data"),
            response=state.get("response", ""),
            clarification_needed=state.get("clarification_needed"),
            thread_id=thread_id,
        )

        # Apply results to state
        if not result.state_preserved:
            state["enriched_results"] = result.enriched_results
            state["query_results"] = result.query_results
            state["panel_data"] = result.panel_data
            state["response"] = result.response
            state["clarification_needed"] = result.clarification_needed

        return state

    except Exception as e:
        logger.error(f"[{thread_id}] clear_turn_state error: {e}")
        return state


def get_turn_scoped_summary(state: ConversationState) -> Dict[str, Any]:
    """
    Get summary of turn-scoped state for debugging.

    DEPRECATED: Delegates to services/user_service.py
    """
    from services.user_service import get_user_service

    service = get_user_service()
    return service.get_turn_scoped_summary(
        enriched_results=state.get("enriched_results", []),
        query_results=state.get("query_results"),
        panel_data=state.get("panel_data"),
        response=state.get("response", ""),
        clarification_needed=state.get("clarification_needed"),
        routing_decision=state.get("routing_decision"),
        extraction_metadata=state.get("extraction_metadata"),
    )
