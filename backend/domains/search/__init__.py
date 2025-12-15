# backend/domains/search/__init__.py
"""
Search Domain - FACADE ONLY

This is a thin facade that re-exports search entrypoints from their existing location.
The search implementation is NOT moved in this refactor per the plan.

Search is the largest and highest-risk subsystem. Moving it would create
compounding risk with the node/domain restructure.

Future work (separate project):
- Physically move search implementation here
- Put legacy.py behind interface and feature flag
"""

# Re-export from existing locations (FACADE - no physical move)
# Search stays in graph/nodes/search/ for this refactor

from graph.nodes.search import (
    search_companies_supabase,
)

from graph.nodes.search.post_context import (
    update_search_context_after_search,
)

__all__ = [
    "search_companies_supabase",
    "update_search_context_after_search",
]
