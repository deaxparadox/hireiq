# backend/graph/nodes/search/recruiters.py
"""
Recruiter Search Module

Handles Supabase-based recruiter searches with industry and location filtering.
Uses array overlap matching for multi-industry recruiters.
"""

import logging
from typing import Dict, Any, List

from graph.state import ConversationState
from graph.nodes.search.utils import get_supabase_client

logger = logging.getLogger(__name__)


def extract_industries_for_recruiter_search(
    search_context: Dict[str, Any],
    state: ConversationState,
    thread_id: str
) -> List[str]:
    """
    Extract industries from search context for recruiter matching.

    Uses normalized terms PLUS their synonyms from ontology to maximize recruiter matches.
    Example: "Financial Technology" has synonyms ["fintech", "finance"] in ontology
    Recruiters table has "Fintech" so including synonyms ensures matches.
    """
    industries = []
    industries_lower = set()

    def add_industry(term: str, source: str):
        """Add industry term if not already present (case-insensitive dedup)"""
        if term and term.lower() not in industries_lower:
            industries.append(term)
            industries_lower.add(term.lower())
            logger.debug(f"[{thread_id}] Recruiter search - {source}: {term}")

    # Get normalized fields and normalization metadata from state
    normalized = state.get("normalized_fields", {})
    normalization_metadata = state.get("normalization_metadata", {})

    # 1. Normalized industry (ontology term, e.g., "Financial Technology")
    normalized_industry = normalized.get("target_industry")
    if normalized_industry:
        add_industry(normalized_industry, "normalized")

    # 2. Get synonyms from normalization metadata
    field_results = normalization_metadata.get("field_results", {})
    industry_result = field_results.get("target_industry", {})
    industry_metadata = industry_result.get("metadata", {})
    synonyms = industry_metadata.get("synonyms", [])

    for synonym in synonyms:
        if synonym:
            capitalized = synonym.title() if " " in synonym else synonym.capitalize()
            add_industry(capitalized, "ontology_synonym")

    # 3. Search context target_industry
    target_industry = search_context.get("target_industry")
    if target_industry:
        add_industry(target_industry, "search_context")

    # 4. Cross-industry enrichments
    cross_industry = search_context.get("cross_industry_enrichments", {})
    enriched_industries = cross_industry.get("enriched_industries", [])
    for ind in enriched_industries:
        if ind:
            add_industry(ind, "cross_industry")

    # 5. Profile industries as fallback
    profile = state.get("profile", {})
    profile_target = profile.get("target_industry") or profile.get("current_industry")
    if profile_target:
        add_industry(profile_target, "profile")

    logger.info(f"[{thread_id}] Final industries for recruiter search: {industries}")
    return industries


async def search_recruiters(
    industries: List[str] = None,
    countries: List[str] = None,
    limit: int = 5
) -> List[Dict[str, Any]]:
    """
    Search recruiters matching user's target industries and location.

    Args:
        industries: List of industries to match (uses array overlap)
        countries: List of countries to filter by (default: Netherlands)
        limit: Maximum number of recruiters to return

    Returns:
        List of recruiter dictionaries
    """
    logger.info(f"[recruiters] Searching - industries: {industries}, countries: {countries}")

    supabase_client, client_error = get_supabase_client()

    if not supabase_client:
        logger.error(f"[recruiters] Supabase client not available: {client_error}")
        return []

    try:
        query = supabase_client.table('recruiters').select('*')

        if industries and len(industries) > 0:
            query = query.overlaps('industries', industries)

        if countries and len(countries) > 0:
            query = query.overlaps('countries', countries)

        result = query.limit(limit).execute()

        recruiters = result.data if result.data else []
        logger.info(f"[recruiters] Found {len(recruiters)} recruiters matching criteria")

        return recruiters

    except Exception as e:
        logger.error(f"[recruiters] Error searching recruiters: {e}")
        return []


async def search_recruiters_by_criteria(
    state: ConversationState,
    search_context: Dict[str, Any],
    thread_id: str,
    limit: int = 5
) -> List[Dict[str, Any]]:
    """
    High-level function to search recruiters based on conversation state and context.

    This function:
    1. Extracts relevant industries from state/context
    2. Determines countries from user profile or defaults
    3. Calls the search_recruiters function

    Args:
        state: Conversation state
        search_context: Current search context
        thread_id: Thread ID for logging
        limit: Maximum recruiters to return

    Returns:
        List of matching recruiters
    """
    # Extract industries for recruiter search
    industries = extract_industries_for_recruiter_search(search_context, state, thread_id)

    # Get countries from profile or default
    profile = state.get("profile", {})
    user_location = profile.get("location", "")

    # Default countries - can be expanded based on user location
    countries = ["Netherlands"]  # Default

    # Try to infer countries from user location
    if user_location:
        location_lower = user_location.lower()
        if any(term in location_lower for term in ["us", "usa", "united states", "america"]):
            countries = ["United States", "USA"]
        elif any(term in location_lower for term in ["uk", "united kingdom", "england", "london"]):
            countries = ["United Kingdom", "UK"]
        elif any(term in location_lower for term in ["germany", "berlin", "munich"]):
            countries = ["Germany"]
        elif any(term in location_lower for term in ["netherlands", "amsterdam", "dutch"]):
            countries = ["Netherlands"]

    logger.info(f"[{thread_id}] Searching recruiters with industries={industries}, countries={countries}")

    return await search_recruiters(
        industries=industries,
        countries=countries,
        limit=limit
    )


__all__ = [
    "search_recruiters",
    "search_recruiters_by_criteria",
    "extract_industries_for_recruiter_search",
]
