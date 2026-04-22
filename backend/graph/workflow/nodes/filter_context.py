# backend/graph/nodes_v3/filter_context.py
"""
Composite Node 5: FILTER CONTEXT

Filter existing shown_companies for refinement turns.

From: context_filter (no merge, logic unchanged)
LLM: None

Orchestration Only - thin wrapper that calls service layer.

Architecture:
- Service: FilterService.filter_shown_companies() handles logic
- Node: Handles state mutation using service results
"""

from graph.state import ConversationState
from typing import Dict, Any
import logging
import httpx
from postgrest.exceptions import APIError as PostgrestAPIError

# Service layer import
from services.search.filter_service import get_filter_service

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

        # Get service instance
        filter_service = get_filter_service()

        # Get shown companies from conversation context
        conversation_context = state.get("conversation_context", {})
        shown_companies = conversation_context.get("shown_companies", [])

        # Call service with explicit state fields
        result = await filter_service.filter_shown_companies(
            shown_companies=shown_companies,
            current_message=state.get("current_message", ""),
            extracted_fields=state.get("extracted_fields", {}),
            normalized_fields=state.get("normalized_fields", {}),
            conversation_context=conversation_context,
            thread_id=thread_id,
        )

        # Apply results to state (explicit state mutation)
        # NOTE: panel_data is NOT written here — generate_response owns it exclusively.
        # Filter metadata goes to filter_metadata; companies go to query_results.
        if result.success and not result.fallback_to_search:
            state["filter_metadata"] = {
                "filter_applied": result.filter_applied,
                "filter_criteria": result.filter_criteria,
                "original_count": result.original_count,
                "filtered_count": result.filtered_count,
            }
            state["query_results"] = {
                "companies": result.filtered_companies,
                "total_count": result.filtered_count,
                "source": "context_filter",
                "filter_criteria": result.filter_criteria,
            }
            logger.info(f"[{thread_id}]   Filtered to: {result.filtered_count} companies")
        elif result.fallback_to_search:
            # Fallback to new search
            state["next_action"] = "search"
            logger.info(f"[{thread_id}]   Falling back to search (no filterable context)")

        logger.info(f"[{thread_id}] FILTER_CONTEXT: Complete")

        if node_tracker:
            node_tracker.track_node_end("filter_context", True, thread_id, state)

        return state

    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; filter_context should only fall back on expected transport/state errors.
        error_id = global_error_handler.capture_error(
            e, node_name="filter_context", thread_id=thread_id
        )
        logger.error(f"[{thread_id}] FILTER_CONTEXT FAILED: {error_id} - {e}")

        if node_tracker:
            node_tracker.track_node_end("filter_context", False, thread_id)

        # Error is already logged - return state as-is per schema contract rules
        return state
