# backend/graph/nodes/context_filter.py
"""
Context Filter Node for Multi-Turn Conversation Support

This node handles queries like "which ones are in Amsterdam?" by filtering
previously shown companies instead of doing a new search.

Design based on:
- LangGraph best practices (filter previous results, maintain context)
- CRITICAL_ISSUES.md Issue #1: Multi-turn context 0% pass rate
- LangChain context engineering patterns

Created: 2025-11-30
"""

from graph.state import ConversationState
from core.metrics import track_node_execution
from middleware.error_handler import get_error_handler
import logging
from typing import Dict, List, Any
import re

logger = logging.getLogger(__name__)
error_handler = get_error_handler("context_filter")


@track_node_execution("context_filter")
async def filter_shown_companies(state: ConversationState) -> ConversationState:
    """
    Filter previously shown companies based on new criteria from the current query.

    This handles multi-turn refinement queries like:
    - "Which ones are in Amsterdam?"
    - "Any of those in fintech?"
    - "Show only the remote ones"

    The node:
    1. Gets shown_companies from conversation context
    2. Extracts filter criteria from current message/extracted_fields
    3. Applies filters to the existing results
    4. Updates panel_data with filtered companies
    """
    thread_id = state.get("thread_id", "unknown")

    logger.info(f"\n{'='*80}")
    logger.info(f"CONTEXT FILTER - FILTERING PREVIOUS RESULTS")
    logger.info(f"Thread ID: {thread_id}")
    logger.info(f"{'='*80}")

    try:
        # shown_companies: Read from conversation_context (written by post_search_context.py)
        conversation_context = state.get("conversation_context", {})
        shown_companies = conversation_context.get("shown_companies", [])

        if not shown_companies:
            logger.warning(f"[{thread_id}] No shown companies to filter - falling back to search")
            # Set flag to indicate we should do a new search instead
            state["next_action"] = "search"
            state["context_filter_fallback"] = True
            return state

        logger.info(f"[{thread_id}] Filtering {len(shown_companies)} previously shown companies")

        # Extract filter criteria from the message and extracted fields
        filter_criteria = _extract_filter_criteria(state, thread_id)

        if not filter_criteria:
            logger.info(f"[{thread_id}] No filter criteria detected - returning all shown companies")
            # Just return the existing companies
            state["panel_data"] = {
                "companies": shown_companies,
                "filter_applied": False,
                "original_count": len(shown_companies),
                "filtered_count": len(shown_companies)
            }
            return state

        logger.info(f"[{thread_id}] Filter criteria: {filter_criteria}")

        # Apply filters
        filtered_companies = _apply_filters(shown_companies, filter_criteria, thread_id)

        logger.info(f"[{thread_id}] Filtered from {len(shown_companies)} to {len(filtered_companies)} companies")

        # Update state with filtered results
        state["panel_data"] = {
            "companies": filtered_companies,
            "filter_applied": True,
            "filter_criteria": filter_criteria,
            "original_count": len(shown_companies),
            "filtered_count": len(filtered_companies)
        }

        # Update query_results for compatibility with response generation
        state["query_results"] = {
            "companies": filtered_companies,
            "total_count": len(filtered_companies),
            "source": "context_filter",
            "filter_criteria": filter_criteria
        }

        # Set search_completed so response generation can proceed
        state["search_completed"] = True

        # Log filter results
        _log_filter_results(filtered_companies, filter_criteria, thread_id)

        return state

    except Exception as e:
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


def _extract_filter_criteria(state: ConversationState, thread_id: str) -> Dict[str, Any]:
    """
    Extract filter criteria from the current message and extracted fields.

    Looks for:
    - Location: "in Amsterdam", "in Germany", "based in Europe"
    - Industry: "in fintech", "in healthcare", "tech companies"
    - Company type: "startups", "enterprises", "remote"

    Phase 2: Uses normalized_keys for key-first location lookup when available.
    """
    criteria = {}

    current_message = state.get("current_message", "").lower()
    extracted_fields = state.get("extracted_fields", {})
    normalized_fields = state.get("normalized_fields", {})
    normalized_keys = state.get("normalized_keys", {})

    # PHASE 2: Key-first location lookup
    # Check normalized_keys first for reliable DB-label matching
    location_key = normalized_keys.get("location")
    if location_key:
        from core.ontology_cache import get_ontology_cache
        cache = get_ontology_cache()
        db_labels = cache.get_db_label_terms(location_key, "location", limit=15)
        if db_labels:
            # Store DB labels for exact matching in _matches_location
            criteria["location_db_labels"] = db_labels
            # Also store the canonical for display purposes
            criteria["location"] = normalized_fields.get("location") or extracted_fields.get("location") or location_key
            logger.info(f"[{thread_id}] 🔑 PHASE2: Location key '{location_key}' → {len(db_labels)} DB labels")
        else:
            # Key found but no DB labels - fallback to string
            if extracted_fields.get("location") or normalized_fields.get("location"):
                criteria["location"] = normalized_fields.get("location") or extracted_fields.get("location")
                logger.debug(f"[{thread_id}] Location key '{location_key}' has no DB labels, using string: {criteria['location']}")
    # Fallback: Use string-based location (backward compatible)
    elif extracted_fields.get("location") or normalized_fields.get("location"):
        criteria["location"] = normalized_fields.get("location") or extracted_fields.get("location")
        logger.debug(f"[{thread_id}] Filter location from extraction: {criteria['location']}")

    if extracted_fields.get("target_industry") or normalized_fields.get("target_industry"):
        criteria["industry"] = normalized_fields.get("target_industry") or extracted_fields.get("target_industry")
        logger.debug(f"[{thread_id}] Filter industry from extraction: {criteria['industry']}")

    # Pattern-based extraction from message for additional criteria
    location_patterns = [
        r'\b(?:in|from|based\s+in|located\s+in)\s+([A-Z][a-zA-Z\s]+?)(?:\?|$|,|\s+(?:that|which|and))',
        r'\b([A-Z][a-zA-Z]+)\s+(?:based|companies|ones)\b'
    ]

    if "location" not in criteria:
        for pattern in location_patterns:
            match = re.search(pattern, state.get("current_message", ""), re.IGNORECASE)
            if match:
                potential_location = match.group(1).strip()
                # Validate it looks like a location (not common words)
                common_non_locations = {"the", "these", "those", "which", "any", "some", "more", "all"}
                if potential_location.lower() not in common_non_locations:
                    criteria["location"] = potential_location
                    logger.debug(f"[{thread_id}] Filter location from pattern: {criteria['location']}")
                    break

    # Check for remote/hybrid filter
    if re.search(r'\b(remote|hybrid|work\s+from\s+home|wfh)\b', current_message):
        criteria["work_type"] = "remote"

    # Check for company type filter
    if re.search(r'\b(startup|startups)\b', current_message):
        criteria["company_type"] = "startup"
    elif re.search(r'\b(enterprise|enterprises|large|big)\b', current_message):
        criteria["company_type"] = "enterprise"

    return criteria


def _apply_filters(companies: List[Dict], criteria: Dict[str, Any], thread_id: str) -> List[Dict]:
    """
    Apply filter criteria to the list of companies.
    """
    if not criteria:
        return companies

    filtered = companies

    # Apply location filter
    # PHASE 2: Use DB labels when available for more reliable matching
    if "location" in criteria or "location_db_labels" in criteria:
        location_db_labels = criteria.get("location_db_labels")  # Key-first (Phase 2)
        location_filter = criteria.get("location", "").lower()  # Fallback string
        filtered = [
            c for c in filtered
            if _matches_location(c, location_filter, location_db_labels)
        ]
        filter_desc = f"{len(location_db_labels)} DB labels" if location_db_labels else location_filter
        logger.debug(f"[{thread_id}] After location filter ({filter_desc}): {len(filtered)} companies")

    # Apply industry filter
    if "industry" in criteria:
        industry_filter = criteria["industry"].lower()
        filtered = [
            c for c in filtered
            if _matches_industry(c, industry_filter)
        ]
        logger.debug(f"[{thread_id}] After industry filter ({industry_filter}): {len(filtered)} companies")

    # Apply work type filter
    if "work_type" in criteria:
        work_type_filter = criteria["work_type"].lower()
        filtered = [
            c for c in filtered
            if _matches_work_type(c, work_type_filter)
        ]
        logger.debug(f"[{thread_id}] After work_type filter ({work_type_filter}): {len(filtered)} companies")

    # Apply company type filter
    if "company_type" in criteria:
        company_type_filter = criteria["company_type"].lower()
        filtered = [
            c for c in filtered
            if _matches_company_type(c, company_type_filter)
        ]
        logger.debug(f"[{thread_id}] After company_type filter ({company_type_filter}): {len(filtered)} companies")

    return filtered


def _matches_location(company: Dict, location_filter: str, location_db_labels: List[str] = None) -> bool:
    """
    Check if company matches location filter.

    Phase 2: When location_db_labels is provided (from normalized_keys lookup),
    uses exact matching against known DB labels for more reliable filtering.
    Falls back to substring matching when DB labels not available.

    Args:
        company: Company dict to check
        location_filter: Lowercase string for substring matching (fallback)
        location_db_labels: List of known DB labels to match exactly (Phase 2)
    """
    # Check multiple location-related fields
    location_fields = ["location", "headquarters", "city", "country", "region"]

    # PHASE 2: If we have DB labels, use exact matching (more reliable)
    if location_db_labels:
        for field in location_fields:
            value = company.get(field, "")
            if value:
                # Check if company location matches any DB label
                for db_label in location_db_labels:
                    if db_label.lower() in value.lower() or value.lower() in db_label.lower():
                        return True
        # Also check address
        address = company.get("address", "")
        if address:
            for db_label in location_db_labels:
                if db_label.lower() in address.lower() or address.lower() in db_label.lower():
                    return True
        return False

    # Fallback: Original substring matching (backward compatible)
    for field in location_fields:
        value = company.get(field, "")
        if value and location_filter in value.lower():
            return True

    # Also check address if available
    address = company.get("address", "")
    if address and location_filter in address.lower():
        return True

    return False


def _matches_industry(company: Dict, industry_filter: str) -> bool:
    """Check if company matches industry filter."""
    industry_fields = ["industry", "sector", "category", "type"]

    for field in industry_fields:
        value = company.get(field, "")
        if value and industry_filter in value.lower():
            return True

    # Also check description
    description = company.get("description", "")
    if description and industry_filter in description.lower():
        return True

    return False


def _matches_work_type(company: Dict, work_type_filter: str) -> bool:
    """Check if company matches work type filter (remote, hybrid, etc.)."""
    work_fields = ["work_type", "remote", "work_arrangement", "flexibility"]

    for field in work_fields:
        value = str(company.get(field, "")).lower()
        if work_type_filter in value:
            return True

    # Check description for remote mentions
    if work_type_filter == "remote":
        description = company.get("description", "").lower()
        if any(kw in description for kw in ["remote", "work from home", "distributed", "wfh"]):
            return True

    return False


def _matches_company_type(company: Dict, company_type_filter: str) -> bool:
    """Check if company matches company type filter (startup, enterprise, etc.)."""
    type_fields = ["company_type", "type", "stage", "size"]

    for field in type_fields:
        value = str(company.get(field, "")).lower()
        if company_type_filter in value:
            return True

    # Infer from employee count if available
    employee_count = company.get("employee_count", 0)
    if isinstance(employee_count, int):
        if company_type_filter == "startup" and employee_count < 100:
            return True
        elif company_type_filter == "enterprise" and employee_count > 1000:
            return True

    return False


def _log_filter_results(filtered_companies: List[Dict], criteria: Dict[str, Any], thread_id: str):
    """Log the filter results for debugging."""
    logger.info(f"[{thread_id}] CONTEXT FILTER COMPLETE:")
    logger.info(f"  Filter Criteria: {criteria}")
    logger.info(f"  Matching Companies: {len(filtered_companies)}")

    if filtered_companies:
        logger.info(f"  Sample matches:")
        for company in filtered_companies[:3]:
            name = company.get("name", "Unknown")
            location = company.get("location", "N/A")
            industry = company.get("industry", "N/A")
            logger.info(f"    - {name} | {location} | {industry}")

        if len(filtered_companies) > 3:
            logger.info(f"    ... and {len(filtered_companies) - 3} more")
    else:
        logger.info(f"  No companies matched the filter criteria")


# Utility function for external use
def has_filterable_context(state: ConversationState) -> bool:
    """
    Check if the state has companies that can be filtered.
    Used by hybrid_routing to decide whether to route to context_filter.
    """
    # shown_companies: Read from conversation_context (written by post_search_context.py)
    conversation_context = state.get("conversation_context", {})
    shown_companies = conversation_context.get("shown_companies", [])
    return len(shown_companies) > 0
