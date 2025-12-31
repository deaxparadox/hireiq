# backend/graph/nodes/search/strategies/exact_match.py
"""
Exact Match Strategy

Field-based exact matching with DATA-AWARE FILTERING.

Uses normalized keys for precise matching:
- industry_key
- location_key
- company_type

REFACTOR NOTE: Function remains in legacy.py for now due to complex dependencies.
This file serves as a forward declaration for future migration.
Import from legacy.py for actual implementation.
"""

from typing import Dict, List, Any
import logging

logger = logging.getLogger(__name__)

__all__ = ["supabase_exact_match"]


def supabase_exact_match(*args, **kwargs):
    """
    Wrapper for _supabase_exact_match in legacy.py.

    Enhanced exact match search with multi-field coverage and dual term search.
    Uses data-aware filtering from core/field_coverage.py.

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
    from graph.nodes.search.legacy import _supabase_exact_match

    return _supabase_exact_match(*args, **kwargs)
