# backend/graph/nodes/search_recruiters.py
"""
Recruiter Search Functions

Search and match recruiters based on user's target industries and location:
- Industry extraction from search context and normalization metadata
- Supabase recruiter table queries with array overlap matching
- Synonym expansion for better recruiter matching

EXTRACTED FROM: search.py (Phase: Break up search.py into modular files)
"""

from typing import Dict, Any, List
import logging

from graph.state import ConversationState
from graph.nodes.search_utils import get_supabase_client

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

    Args:
        search_context: The gathered search context
        state: Full conversation state
        thread_id: Thread ID for logging

    Returns:
        List of industries to use for recruiter search (normalized + synonyms)
    """
    industries = []
    industries_lower = set()  # Track lowercase versions to avoid duplicates

    def add_industry(term: str, source: str):
        """Add industry term if not already present (case-insensitive dedup)"""
        if term and term.lower() not in industries_lower:
            industries.append(term)
            industries_lower.add(term.lower())
            logger.info(f"[{thread_id}] Recruiter search - {source}: {term}")

    # Get normalized fields and normalization metadata from state
    normalized = state.get("normalized_fields", {})
    normalization_metadata = state.get("normalization_metadata", {})

    # 1. Normalized industry (ontology term, e.g., "Financial Technology")
    normalized_industry = normalized.get("target_industry")
    if normalized_industry:
        add_industry(normalized_industry, "normalized")

    # 2. Get synonyms from normalization metadata (ontology provides these)
    # This is the KEY: ontology stores synonyms like ["fintech", "finance"] for "Financial Technology"
    field_results = normalization_metadata.get("field_results", {})
    industry_result = field_results.get("target_industry", {})
    industry_metadata = industry_result.get("metadata", {})
    synonyms = industry_metadata.get("synonyms", [])

    # DEBUG: Log what we're seeing
    logger.debug(f"[{thread_id}] SYNONYMS DEBUG: field_results keys={list(field_results.keys())}")
    logger.debug(f"[{thread_id}] SYNONYMS DEBUG: industry_result={industry_result}")
    logger.debug(f"[{thread_id}] SYNONYMS DEBUG: synonyms={synonyms}")

    for synonym in synonyms:
        if synonym:
            # Capitalize for better matching (recruiters table has "Fintech" not "fintech")
            capitalized = synonym.title() if " " in synonym else synonym.capitalize()
            add_industry(capitalized, "ontology_synonym")

    # 3. Search context target_industry (may be merged/final value)
    target_industry = search_context.get("target_industry")
    if target_industry:
        add_industry(target_industry, "search_context")

    # 4. Cross-industry enrichments (from profession-to-industry mapping)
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
    logger.info(f"[recruiters] Searching recruiters - industries: {industries}, countries: {countries}")

    supabase_client, client_error = get_supabase_client()

    if not supabase_client:
        logger.error(f"[recruiters] Supabase client not available: {client_error}")
        return []

    try:
        # Start with base query
        query = supabase_client.table('recruiters').select('*')

        # Filter by industries if provided (using overlap for array matching)
        if industries and len(industries) > 0:
            # Supabase uses 'ov' for overlap operator on arrays
            query = query.overlaps('industries', industries)

        # Filter by countries if provided
        if countries and len(countries) > 0:
            query = query.overlaps('countries', countries)

        # Execute query with limit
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
