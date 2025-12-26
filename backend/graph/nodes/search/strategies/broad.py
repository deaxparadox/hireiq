# backend/graph/nodes/search/strategies/broad.py
"""
Broad Search Strategy

Broad search as last resort when other strategies fail.
Falls back to general technology/software companies.

EXTRACTED FROM: legacy.py (function: _supabase_broad_search)
"""

import logging
from typing import Dict, List

from supabase import Client

from graph.nodes.search.strategies.filters import (
    apply_location_filter,
    apply_enriched_filters,
    apply_location_key_filter,
)

logger = logging.getLogger(__name__)


async def supabase_broad_search(
    client: Client,
    filters: Dict,
    limit: int,
    offset: int,
    thread_id: str
) -> List[Dict]:
    """
    Broad search as last resort.

    Used when all other search strategies fail to return results.
    Falls back to:
    1. Location-based search if location is specified
    2. Company type search if company_type is specified
    3. General technology/software companies as ultimate fallback

    Args:
        client: Supabase client instance
        filters: Search filters (location, company_type used as fallbacks)
        limit: Maximum results to return
        offset: Pagination offset
        thread_id: Thread ID for logging

    Returns:
        List of company dictionaries from broad search
    """
    try:
        query = client.table("companies").select("*")

        # ═══════════════════════════════════════════════════════════════
        # PHASE 2: Try key-based location filter first
        # ═══════════════════════════════════════════════════════════════
        normalized_keys = filters.get("_normalized_keys", {})
        location_key = normalized_keys.get("location") if normalized_keys else None

        if location_key:
            query, used = apply_location_key_filter(query, filters, thread_id)
            if used:
                logger.info(f"[{thread_id}] 🔑 BROAD KEY-BASED: location_key={location_key}")
        elif filters.get("location"):
            query = apply_location_filter(query, filters["location"], thread_id)
        elif filters.get("company_type"):
            query = query.eq("company_type", filters["company_type"])
        else:
            # Ultimate fallback: Technology and Software companies
            query = query.or_("industries.cs.{Technology},industries.cs.{Software}")

        # Apply enriched field filters (new Supabase schema)
        query = apply_enriched_filters(query, filters, thread_id)

        query = query.range(offset, offset + limit - 1)

        result = query.execute()
        companies = result.data or []

        logger.info(f"[{thread_id}] Broad search returned {len(companies)} companies")
        return companies

    except Exception as e:
        logger.error(f"[{thread_id}] Broad search failed: {e}")
        return []


__all__ = ["supabase_broad_search"]
