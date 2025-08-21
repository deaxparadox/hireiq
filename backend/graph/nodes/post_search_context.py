# backend/graph/nodes/post_search_context.py
"""
NEW NODE: Post-search context manager to fix the timing issue
This node runs AFTER search to properly save shown companies
"""

from graph.state import ConversationState
from typing import Dict, Any, List
import logging
from datetime import datetime

logger = logging.getLogger(__name__)

async def update_search_context_after_search(state: ConversationState) -> ConversationState:
    """
    Update search context AFTER search has run to properly track shown companies
    This fixes the "show me more" repetition issue
    """
    thread_id = state.get("thread_id", "unknown")
    logger.info(f"🚀🚀🚀 POST-SEARCH CONTEXT NODE CALLED: Thread {thread_id}")
    logger.info(f"[{thread_id}] POST-SEARCH CONTEXT: Updating shown companies")
    
    # Get search results
    query_results = state.get("query_results", {})
    companies = query_results.get("companies", [])
    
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
        # Save the search criteria for future "show me more" requests
        normalized = state.get("normalized_fields", {})
        extracted = state.get("extracted_fields", {})
        
        search_context = {}
        for field in ["target_industry", "location", "target_company_type"]:
            value = normalized.get(field) or extracted.get(field)
            if value:
                if field == "target_industry":
                    search_context["industry"] = value
                elif field == "target_company_type":
                    search_context["company_type"] = value
                else:
                    search_context[field] = value
        
        if search_context:
            search_context["created_at"] = datetime.now().isoformat()
            context["current_search"] = search_context
            logger.info(f"[{thread_id}] Saved search context: {search_context}")
    
    # Convert set to list for JSON serialization
    context["shown_company_names"] = list(context["shown_company_names"])
    
    # Update state
    state["conversation_context"] = context
    
    # Add workflow state marker
    state["post_search_context_completed"] = True
    state["workflow_step"] = "post_search_context_complete"
    
    return state