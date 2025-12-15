# backend/domains/conversation/state_lifecycle.py
"""
Turn-scoped state lifecycle management.

Contains logic previously in: graph/nodes/state_lifecycle/state_lifecycle.py

Prevents state pollution by clearing transient fields between turns while preserving
conversation-scoped data like search history and profile information.

This solves CRITICAL #1, #5, and MAJOR #1 from ARCHITECTURE_AUDIT.md:
- enriched_results never cleared → old companies persist forever
- Enrichment always runs → response contamination
- No state lifecycle management → everything persists

Reference: IMPLEMENTATION_PLAN.md Target 1
"""

from graph.state import ConversationState
from typing import Dict, Any
import logging

logger = logging.getLogger(__name__)

# Fields that should be cleared each turn unless continuing a search flow
TURN_SCOPED_FIELDS = {
    "enriched_results": [],
    "query_results": None,
    "panel_data": None,
    "response": "",
    "clarification_needed": None
}

# Routes that indicate active search flow (preserve search data)
SEARCH_ROUTES = ["search", "context_filter", "enrichment"]

# Intents that indicate search continuation (preserve search data)
CONTINUATION_INTENTS = ["get_more_results", "search_companies"]


async def clear_turn_state(state: ConversationState) -> ConversationState:
    """
    Clear transient fields unless continuing search flow

    This node runs after check_user and before extraction to ensure each turn
    starts with a clean slate, preventing old search results from contaminating
    new queries.

    Preservation logic:
    - IF last route was search/enrichment OR current intent is continuation
      → PRESERVE search data (enriched_results, query_results, panel_data)
    - ELSE → CLEAR all turn-scoped fields

    Args:
        state: Current conversation state

    Returns:
        Updated state with cleared or preserved fields
    """
    thread_id = state.get("thread_id", "unknown")

    # Check if last turn was search-related
    last_route = state.get("routing_decision", {}).get("route")

    # Check current intent (may be set from previous extraction)
    current_intent = state.get("extraction_metadata", {}).get("intent")

    # Determine if we should preserve search state
    should_preserve = (
        last_route in SEARCH_ROUTES or
        current_intent in CONTINUATION_INTENTS
    )

    if not should_preserve:
        # Clear turn-scoped fields
        cleared_fields = []
        for field, default_value in TURN_SCOPED_FIELDS.items():
            if state.get(field) != default_value:
                cleared_fields.append(field)
                state[field] = default_value

        if cleared_fields:
            logger.info(
                f"[{thread_id}] Cleared turn-scoped fields: {', '.join(cleared_fields)}"
            )
        else:
            logger.debug(f"[{thread_id}] No turn-scoped fields to clear")
    else:
        logger.info(
            f"[{thread_id}] Preserved search state "
            f"(last_route={last_route}, intent={current_intent})"
        )

    return state


def get_turn_scoped_summary(state: ConversationState) -> Dict[str, Any]:
    """
    Get summary of turn-scoped state for debugging

    Args:
        state: Current conversation state

    Returns:
        Dictionary with counts and status of turn-scoped fields
    """
    return {
        "enriched_results_count": len(state.get("enriched_results", [])),
        "has_query_results": bool(state.get("query_results")),
        "has_panel_data": bool(state.get("panel_data")),
        "has_response": bool(state.get("response")),
        "has_clarification": bool(state.get("clarification_needed")),
        "last_route": state.get("routing_decision", {}).get("route"),
        "current_intent": state.get("extraction_metadata", {}).get("intent")
    }
