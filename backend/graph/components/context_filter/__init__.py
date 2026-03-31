# graph/nodes/context_filter/__init__.py
"""
Context filtering for multi-turn conversation support.

This node handles queries like "which ones are in Amsterdam?" by filtering
previously shown companies instead of doing a new search.

Exports:
    filter_shown_companies: Filter previously shown companies based on new criteria
    has_filterable_context: Check if the state has companies that can be filtered

Service: services/filter_service.py
"""

from graph.state import ConversationState
from core.metrics import track_node_execution
from middleware.error_handler import get_error_handler
from services.search.filter_service import get_filter_service, FilterResult
import logging
from typing import Dict, List, Any

logger = logging.getLogger(__name__)
error_handler = get_error_handler("context_filter")


@track_node_execution("context_filter")
async def filter_shown_companies(state: ConversationState) -> ConversationState:
    """
    Filter previously shown companies based on new criteria from the current query.

    This wrapper:
    1. Extracts inputs from state
    2. Calls stateless service
    3. Applies service result to state (state mutation happens here, not in service)

    Handles multi-turn refinement queries like:
    - "Which ones are in Amsterdam?"
    - "Any of those in fintech?"
    - "Show only the remote ones"

    Args:
        state: Current conversation state

    Returns:
        Updated state with filtered results
    """
    thread_id = state.get("thread_id", "unknown")

    logger.info(f"\n{'='*80}")
    logger.info(f"CONTEXT FILTER - DELEGATING TO SERVICE")
    logger.info(f"Thread ID: {thread_id}")
    logger.info(f"{'='*80}")

    try:
        # Extract inputs from state
        conversation_context = state.get("conversation_context") or {}
        shown_companies = conversation_context.get("shown_companies", [])
        current_message = state.get("current_message", "")
        extracted_fields = state.get("extracted_fields") or {}
        normalized_fields = state.get("normalized_fields") or {}

        # Call stateless service
        service = get_filter_service()
        result: FilterResult = await service.filter_shown_companies(
            shown_companies=shown_companies,
            current_message=current_message,
            extracted_fields=extracted_fields,
            normalized_fields=normalized_fields,
            thread_id=thread_id
        )

        # Apply service result to state (state mutation happens in wrapper, not service)
        if result.fallback_to_search:
            logger.warning(f"[{thread_id}] Filter service indicated fallback to search")
            state["next_action"] = "search"
            state["context_filter_fallback"] = True
            if result.error_id:
                state["context_filter_error"] = result.error_id
            return state

        if not result.filter_applied:
            logger.info(f"[{thread_id}] No filter applied - returning all shown companies")
            state["panel_data"] = {
                "companies": result.filtered_companies,
                "filter_applied": False,
                "original_count": result.original_count,
                "filtered_count": result.filtered_count
            }
            return state

        # Update state with filtered results
        state["panel_data"] = {
            "companies": result.filtered_companies,
            "filter_applied": True,
            "filter_criteria": result.filter_criteria,
            "original_count": result.original_count,
            "filtered_count": result.filtered_count
        }

        # Update query_results for compatibility with response generation
        state["query_results"] = {
            "companies": result.filtered_companies,
            "total_count": result.filtered_count,
            "source": "context_filter",
            "filter_criteria": result.filter_criteria
        }

        # Set search_completed so response generation can proceed
        state["search_completed"] = True

        # Log filter results
        _log_filter_results(result, thread_id)

        return state

    except (RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; context filtering should degrade on expected runtime/shape errors.
        error_id = error_handler.capture_error(
            e,
            thread_id=thread_id,
            context={"stage": "context_filter"}
        )

        logger.error(f"[{thread_id}] Context filter error: {error_id}")

        # Fallback to new search
        state["next_action"] = "search"
        state["context_filter_fallback"] = True
        state["context_filter_error"] = error_id

        return state


def _log_filter_results(result: FilterResult, thread_id: str):
    """Log the filter results for debugging."""
    logger.info(f"[{thread_id}] CONTEXT FILTER COMPLETE:")
    logger.info(f"  Filter Criteria: {result.filter_criteria}")
    logger.info(f"  Original Count: {result.original_count}")
    logger.info(f"  Filtered Count: {result.filtered_count}")

    if result.filtered_companies:
        logger.info(f"  Sample matches:")
        for company in result.filtered_companies[:3]:
            name = company.get("name", "Unknown")
            location = company.get("location", "N/A")
            industry = company.get("industry", "N/A")
            logger.info(f"    - {name} | {location} | {industry}")

        if len(result.filtered_companies) > 3:
            logger.info(f"    ... and {len(result.filtered_companies) - 3} more")
    else:
        logger.info(f"  No companies matched the filter criteria")


def has_filterable_context(state: ConversationState) -> bool:
    """
    Check if the state has companies that can be filtered.
    Used by hybrid_routing to decide whether to route to context_filter.

    Args:
        state: Current conversation state

    Returns:
        True if there are shown companies that can be filtered
    """
    # shown_companies: Read from conversation_context (written by post_search_context.py)
    conversation_context = state.get("conversation_context") or {}
    shown_companies = conversation_context.get("shown_companies", [])
    return len(shown_companies) > 0


__all__ = ['filter_shown_companies', 'has_filterable_context']
