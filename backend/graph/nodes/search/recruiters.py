# backend/graph/nodes/search/recruiters.py
"""
Recruiter Search Module

Handles Supabase-based recruiter searches with industry and location filtering.
Uses array overlap matching for multi-industry recruiters.
"""

import logging
from typing import Dict, Any, List
from urllib.parse import urlparse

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


def _normalize_recruiter_url(url: str) -> str:
    """
    Normalize a recruiter website URL to ensure it's properly formatted.

    Unlike company validation (which checks HTTP accessibility), this only normalizes
    format since recruiter data is curated and we trust the source.

    Args:
        url: The URL to normalize

    Returns:
        Normalized URL with proper https:// prefix, or empty string if invalid
    """
    if not url or not isinstance(url, str):
        return ""

    url = url.strip()

    # Already has a scheme
    if url.startswith(('http://', 'https://')):
        return url

    # Add https:// prefix
    return f"https://{url}"


def _normalize_recruiter_data(recruiter: Dict[str, Any]) -> Dict[str, Any]:
    """
    Normalize recruiter data before returning to frontend.

    Ensures URLs are properly formatted and provides fallbacks where appropriate.
    This prevents broken links in the UI when recruiter data has missing/invalid URLs.

    Args:
        recruiter: Raw recruiter dictionary from database

    Returns:
        Normalized recruiter dictionary with proper URL formatting
    """
    # Normalize website URL
    website = recruiter.get("website", "")
    normalized_website = _normalize_recruiter_url(website)

    # Normalize LinkedIn URL
    linkedin = recruiter.get("linkedin_url", "")
    normalized_linkedin = _normalize_recruiter_url(linkedin)

    # If website is empty/invalid but LinkedIn exists, use LinkedIn as fallback
    if not normalized_website and normalized_linkedin:
        logger.debug(f"[recruiters] Using LinkedIn as fallback for {recruiter.get('name')}: {normalized_linkedin}")
        recruiter["website"] = normalized_linkedin
        recruiter["linkedin_url"] = normalized_linkedin
    else:
        recruiter["website"] = normalized_website
        recruiter["linkedin_url"] = normalized_linkedin

    return recruiter


def _is_company_recruiter(recruiter: Dict[str, Any]) -> bool:
    """
    Check if a recruiter is a company-affiliated recruiter (not an external recruiter).

    Company recruiters (internal HR) should be filtered out because:
    - They're already represented in the company cards
    - Job seekers need EXTERNAL recruiters who can help them get INTO companies
    - "Philips Recruitment", "Amazon HR", etc. are not helpful as separate recruiter listings

    Args:
        recruiter: Recruiter dictionary

    Returns:
        True if this is a company recruiter (should be filtered out), False if external
    """
    name = (recruiter.get("name") or "").lower()

    # Filter out obvious company recruiters
    company_keywords = [
        "recruitment",  # "Philips Recruitment"
        " hr",          # "Amazon HR", "Google HR"
        "talent acquisition",  # "Meta Talent Acquisition"
        "hiring",       # "Apple Hiring Team"
        "careers",      # "Microsoft Careers"
        "people team",  # "Spotify People Team"
    ]

    for keyword in company_keywords:
        if keyword in name:
            logger.debug(f"[recruiters] Filtering out company recruiter: {recruiter.get('name')}")
            return True

    return False


async def search_recruiters(
    industries: List[str] = None,
    countries: List[str] = None,
    limit: int = 5,
    exclude_ids: List[str] = None
) -> List[Dict[str, Any]]:
    """
    Search recruiters matching user's target industries and location.

    IMPORTANT: Only returns EXTERNAL recruiters (filters out company-affiliated recruiters).
    Company recruiters like "Philips Recruitment" are excluded because:
    - They're already represented in the company cards
    - Job seekers need external third-party recruiters who can help them get hired

    Args:
        industries: List of industries to match (uses array overlap)
        countries: List of countries to filter by (default: Netherlands)
        limit: Maximum number of recruiters to return
        exclude_ids: List of recruiter IDs to exclude (for pagination)

    Returns:
        List of EXTERNAL recruiter dictionaries (company recruiters filtered out)
    """
    logger.info(f"[recruiters] Searching - industries: {industries}, countries: {countries}")

    supabase_client, client_error = get_supabase_client()

    if not supabase_client:
        logger.error(f"[recruiters] Supabase client not available: {client_error}")
        return []

    try:
        # Fetch extra results to account for filtering
        fetch_limit = limit * 3  # Fetch 3x to ensure we get enough after filtering

        query = supabase_client.table('recruiters').select('*')

        if industries and len(industries) > 0:
            query = query.overlaps('industries', industries)

        if countries and len(countries) > 0:
            query = query.overlaps('countries', countries)

        result = query.limit(fetch_limit).execute()

        all_recruiters = result.data if result.data else []

        # Filter out company recruiters (internal HR)
        external_recruiters = [
            r for r in all_recruiters
            if not _is_company_recruiter(r)
        ]

        # Filter out already-shown recruiters (for pagination)
        if exclude_ids:
            external_recruiters = [
                r for r in external_recruiters
                if str(r.get("id")) not in exclude_ids
            ]
            logger.debug(f"[recruiters] Filtered out {len(all_recruiters) - len(external_recruiters)} already-shown recruiters")

        # Deduplicate by name (case-insensitive)
        seen_names = set()
        unique_recruiters = []
        for recruiter in external_recruiters:
            name_lower = (recruiter.get("name") or "").lower()
            if name_lower and name_lower not in seen_names:
                seen_names.add(name_lower)
                unique_recruiters.append(recruiter)

        # Limit to requested amount
        final_recruiters = unique_recruiters[:limit]

        # Normalize recruiter data (URLs, fallbacks) before returning
        normalized_recruiters = [_normalize_recruiter_data(r) for r in final_recruiters]

        logger.info(
            f"[recruiters] Found {len(all_recruiters)} total, "
            f"{len(external_recruiters)} external (after filtering company recruiters), "
            f"{len(unique_recruiters)} unique, "
            f"returning {len(normalized_recruiters)}"
        )

        return normalized_recruiters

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
    2. Determines countries from SEARCH LOCATION (same as companies), NOT profile
    3. Calls the search_recruiters function

    IMPORTANT: Recruiters must match the SAME location as companies to be useful.
    If searching for companies in USA, show USA recruiters (not Netherlands recruiters).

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

    # PRIORITY 1: Use location from search_context (same as companies!)
    search_location = search_context.get("location")
    normalized_location = state.get("normalized_fields", {}).get("location")

    # PRIORITY 2: Fallback to profile location
    profile = state.get("profile", {})
    profile_location = profile.get("location", "")

    # Use search location first, then profile, then default
    location = search_location or normalized_location or profile_location

    logger.info(f"[{thread_id}] Recruiter location sources: search={search_location}, normalized={normalized_location}, profile={profile_location}")

    # Map location to countries list
    countries = ["Netherlands"]  # Default fallback

    if location:
        location_lower = location.lower()

        # USA variants
        if any(term in location_lower for term in ["us", "usa", "united states", "america"]):
            countries = ["United States", "USA"]
        # UK variants
        elif any(term in location_lower for term in ["uk", "united kingdom", "england", "london", "scotland", "wales"]):
            countries = ["United Kingdom", "UK"]
        # Germany
        elif any(term in location_lower for term in ["germany", "berlin", "munich", "frankfurt", "hamburg"]):
            countries = ["Germany"]
        # Netherlands
        elif any(term in location_lower for term in ["netherlands", "amsterdam", "dutch", "rotterdam", "utrecht", "eindhoven"]):
            countries = ["Netherlands"]
        # France
        elif any(term in location_lower for term in ["france", "paris", "lyon", "marseille"]):
            countries = ["France"]
        # Belgium
        elif any(term in location_lower for term in ["belgium", "brussels", "antwerp"]):
            countries = ["Belgium"]
        # Spain
        elif any(term in location_lower for term in ["spain", "madrid", "barcelona"]):
            countries = ["Spain"]
        # Italy
        elif any(term in location_lower for term in ["italy", "rome", "milan"]):
            countries = ["Italy"]
        else:
            logger.warning(f"[{thread_id}] Could not map location '{location}' to country, using Netherlands default")

    logger.info(f"[{thread_id}] Searching recruiters with industries={industries}, countries={countries}, location_source='{location}'")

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
