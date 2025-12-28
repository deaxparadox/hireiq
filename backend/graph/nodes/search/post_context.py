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
    Also assigns tier labels (A/B/C) to companies using the same logic as /matches.

    This fixes the "show me more" repetition issue.
    """
    thread_id = state.get("thread_id", "unknown")
    logger.info(f"🚀🚀🚀 POST-SEARCH CONTEXT NODE CALLED: Thread {thread_id}")
    logger.info(f"[{thread_id}] POST-SEARCH CONTEXT: Updating shown companies")

    # Get search results
    query_results = state.get("query_results", {})
    companies = query_results.get("companies", [])

    # =========================================================================
    # TIER LABEL ASSIGNMENT (same logic as /matches)
    # Adds tier field to each company: A (DB + matching jobs), B (DB), C (LLM)
    # =========================================================================
    if companies:
        try:
            from services.company_tiering_service import assign_tier_labels_to_companies

            # Build matching context for tier assignment
            profile = state.get("profile", {})
            normalized_fields = state.get("normalized_fields", {})
            extraction_metadata = state.get("extraction_metadata", {})

            # P3 FIX: Pass target_industry explicitly for industry-based job matching
            target_industry = normalized_fields.get("target_industry")

            matching_context = {
                "origin": "chat",
                "query": target_industry or extraction_metadata.get("search_query"),
                "intent": extraction_metadata.get("intent"),
                "filters": state.get("search_params", {}).get("filters", {}),
                "user_profile": profile,
                "target_industry": target_industry,  # P3: For industry-based job matching
            }

            # Assign tier labels (same logic as compute_company_tiers)
            companies = await assign_tier_labels_to_companies(
                companies=companies,
                matching_context=matching_context,
                thread_id=thread_id
            )

            # Update query_results with tiered companies
            query_results["companies"] = companies
            state["query_results"] = query_results

            # Log tier distribution
            tier_counts = {"A": 0, "B": 0, "C": 0}
            for c in companies:
                tier = c.get("tier", "?")
                if tier in tier_counts:
                    tier_counts[tier] += 1
            logger.info(f"[{thread_id}] 🏷️ TIER LABELS: A={tier_counts['A']}, B={tier_counts['B']}, C={tier_counts['C']}")

        except Exception as e:
            logger.warning(f"[{thread_id}] Failed to assign tier labels: {e}")
    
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
    
    # Add workflow state marker
    state["post_search_context_completed"] = True
    state["workflow_step"] = "post_search_context_complete"
    
    return state