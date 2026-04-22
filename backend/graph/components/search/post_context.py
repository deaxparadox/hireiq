# backend/graph/nodes/post_search_context.py
"""
NEW NODE: Post-search context manager to fix the timing issue
This node runs AFTER search to properly save shown companies
"""

from graph.state import ConversationState
import logging

logger = logging.getLogger(__name__)

async def update_search_context_after_search(state: ConversationState) -> ConversationState:
    """
    Update search context AFTER search has run to properly track shown companies.

    NOTE: Tiering is now handled exclusively in execute_search_node via compute_company_tiers().
    This node only tracks shown_companies for context continuity.

    This fixes the "show me more" repetition issue.
    """
    thread_id = state.get("thread_id", "unknown")
    logger.info(f"🚀🚀🚀 POST-SEARCH CONTEXT NODE CALLED: Thread {thread_id}")
    logger.info(f"[{thread_id}] POST-SEARCH CONTEXT: Updating shown companies")

    # Get search results
    query_results = state.get("query_results", {})
    companies = query_results.get("companies", [])

    # =========================================================================
    # TIERING REMOVED - Now handled exclusively in execute_search_node
    # (backend/graph/nodes_v3/execute_search.py) via compute_company_tiers()
    # This node only tracks shown_companies for context continuity
    # =========================================================================

    # Get existing context
    context = state.get("conversation_context", {})
    
    # Initialize if needed
    if "shown_companies" not in context:
        context["shown_companies"] = []
    if "shown_company_names" not in context:
        context["shown_company_names"] = set()
    
    # Convert set back if it was serialized as list
    if isinstance(context["shown_company_names"], list):
        context["shown_company_names"] = set(context["shown_company_names"])
    
    # Add new companies to shown list
    new_count = 0
    for company in companies:
        name = company.get("name", "").lower()
        if name and name not in context["shown_company_names"]:
            context["shown_companies"].append(company)
            context["shown_company_names"].add(name)
            new_count += 1

    # FIFO eviction: cap shown_companies at 50
    MAX_SHOWN = 50
    if len(context["shown_companies"]) > MAX_SHOWN:
        evicted = context["shown_companies"][:-MAX_SHOWN]
        context["shown_companies"] = context["shown_companies"][-MAX_SHOWN:]
        evicted_names = {c.get("name", "").lower() for c in evicted}
        kept_names = {c.get("name", "").lower() for c in context["shown_companies"]}
        context["shown_company_names"] -= (evicted_names - kept_names)

    logger.info(f"[{thread_id}] Added {new_count} new companies to shown list")
    logger.info(f"[{thread_id}] Total shown companies: {len(context['shown_companies'])}")
    
    # Update current search if this was a new search
    metadata = state.get("extraction_metadata", {})
    intent = metadata.get("intent", "")
    
    if intent == "search_companies":
        # 🔧 FIX: DON'T overwrite accumulated current_search from context_memory
        # The context_memory node already properly accumulated the search criteria
        # This node should only handle shown_companies tracking, not search criteria
        existing_search = context.get("current_search", {})
        logger.info(f"[{thread_id}] Preserving accumulated search context: {existing_search}")
        # No need to overwrite current_search - context_memory already did this correctly
    
    # Convert set to list for JSON serialization
    context["shown_company_names"] = list(context["shown_company_names"])
    
    # Update state
    state["conversation_context"] = context

    # =========================================================================
    # INVARIANT CHECK: active_context.shown_companies should NOT exist
    # Canonical location is conversation_context["shown_companies"] only
    # =========================================================================
    active_ctx_shown = state.get("active_context", {}).get("shown_companies")
    if active_ctx_shown:
        logger.error(
            f"[{thread_id}] INVARIANT VIOLATION: active_context.shown_companies exists "
            f"with {len(active_ctx_shown)} items. This is dead code that should be removed."
        )
        # In DEBUG mode, optionally fail fast:
        # import os
        # if os.getenv("DEBUG", "").lower() == "true":
        #     raise AssertionError("active_context.shown_companies should not exist")

    # Add workflow state marker
    state["post_search_context_completed"] = True
    state["workflow_step"] = "post_search_context_complete"

    return state