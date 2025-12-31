# backend/graph/nodes/search/strategies/text_search.py
"""
Text Search Strategy

PRIMARY search strategy using data-aware filtering and ontology-based text matching.

Field weights (BM25F pattern):
- name = 100%
- industries = 80%
- description + producer = 60%
- description = 30%

REFACTOR NOTE: Function remains in legacy.py for now due to complex dependencies.
This file serves as a forward declaration for future migration.
Import from legacy.py for actual implementation.
"""

from typing import Dict, List, Any
import logging

logger = logging.getLogger(__name__)

__all__ = ["supabase_text_search"]


# Import actual implementation from legacy.py
# This maintains backward compatibility while enabling gradual migration
def supabase_text_search(*args, **kwargs):
    """
    Wrapper for _supabase_text_search in legacy.py.

    Primary text-based search with DATA-AWARE FILTERING.

    Hard filters applied based on field coverage:
    1. Always-safe: location_key, company_name, company_type, working_language
    2. Dynamic: work_env_type, visa_sponsorship (when can_hard_filter() = True)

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
    from graph.nodes.search.legacy import _supabase_text_search
    import asyncio

    # Call the async function
    return _supabase_text_search(*args, **kwargs)
