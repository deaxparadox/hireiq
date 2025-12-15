# backend/graph/nodes_v3/execute_search.py
"""
Composite Node 4: EXECUTE SEARCH

Multi-strategy search cascade + context update.

Merges: search + post_search_context
LLM: Gemini Flash (grounded search fallback)

Orchestration Only - thin wrapper that calls domain functions.

Logic previously in:
- graph/nodes/search/ -> domains/search (FACADE - implementation not moved)
- graph/nodes/search/post_context.py -> domains/search (update_search_context_after_search)

Note: Search is the largest subsystem and is NOT physically moved in this refactor.
domains/search/ is a thin facade re-exporting from graph/nodes/search/.
"""

from graph.state import ConversationState
from typing import Dict, Any
import logging

# Phase 4: Import from domains/ (facade re-exports from original locations)
from domains.search import search_companies_supabase, update_search_context_after_search

# Import error handling
from middleware.error_handler import global_error_handler

logger = logging.getLogger(__name__)


async def execute_search_node(
    state: ConversationState,
    node_tracker: Any = None
) -> ConversationState:
    """
    Composite Node 4: Multi-strategy search cascade + context update.

    Flow:
    1. Execute multi-strategy search (exact, fuzzy, semantic, grounded)
    2. Update conversation_context["shown_companies"]
    3. Always proceed to enrichment

    Args:
        state: Current conversation state
        node_tracker: Optional NodeTracker instance for execution tracking

    Returns:
        Updated state with search results and updated context
    """
    thread_id = state.get("thread_id", "unknown")

    if node_tracker:
        node_tracker.track_node_start("execute_search", thread_id)

    try:
        logger.info(f"[{thread_id}] EXECUTE_SEARCH: Running search strategies")

        # Step 1: Execute search (call existing function)
        state = await search_companies_supabase(state)

        query_results = state.get("query_results", {})
        companies = query_results.get("companies", [])
        logger.info(f"[{thread_id}]   Search found: {len(companies)} companies")

        # Step 2: Update context with search results (call existing function)
        state = await update_search_context_after_search(state)

        context = state.get("conversation_context", {})
        shown = len(context.get("shown_companies", []))
        logger.info(f"[{thread_id}]   Context updated: {shown} shown_companies")

        logger.info(f"[{thread_id}] EXECUTE_SEARCH: Complete")

        if node_tracker:
            node_tracker.track_node_end("execute_search", True, thread_id, state)

        return state

    except Exception as e:
        error_id = global_error_handler.capture_error(
            e, node_name="execute_search", thread_id=thread_id
        )
        logger.error(f"[{thread_id}] EXECUTE_SEARCH FAILED: {error_id} - {e}")

        if node_tracker:
            node_tracker.track_node_end("execute_search", False, thread_id)

        # Empty search results
        state["query_results"] = {
            "companies": [],
            "error": str(e),
            "error_id": error_id,
            "success": False
        }
        return state
