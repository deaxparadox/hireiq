# backend/graph/nodes/search/strategies/fuzzy_match.py
"""
Fuzzy Match Strategy

Fuzzy string matching with industry variations for broader recall.
Uses LLM to generate industry variations when key-based search fails.

REFACTOR NOTE: Functions remain in legacy.py for now due to complex dependencies.
This file serves as a forward declaration for future migration.
Import from legacy.py for actual implementation.
"""

from typing import Dict, List, Any
import logging

logger = logging.getLogger(__name__)

__all__ = ["supabase_fuzzy_match", "get_industry_variations"]


def supabase_fuzzy_match(*args, **kwargs):
    """
    Wrapper for _supabase_fuzzy_match in legacy.py.

    Fuzzy match with industry variations and ontology fallback.

    Args:
        client: Supabase client
        filters: Search filters dict
        limit: Max results to return
        offset: Pagination offset
        thread_id: For logging

    Returns:
        List of company dictionaries
    """
    # Import here to avoid circular imports
    from graph.nodes.search.legacy import _supabase_fuzzy_match

    return _supabase_fuzzy_match(*args, **kwargs)


def get_industry_variations(*args, **kwargs):
    """
    Wrapper for _get_industry_variations in legacy.py.

    Generate industry variations using LLM.

    Args:
        industry: Industry name to generate variations for

    Returns:
        List of industry variation strings
    """
    # Import here to avoid circular imports
    from graph.nodes.search.legacy import _get_industry_variations

    return _get_industry_variations(*args, **kwargs)
