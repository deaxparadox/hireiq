# backend/graph/nodes/search/__init__.py
"""
Search package.

The primary search pipeline uses:
- Layer 1: services.search.normalizer.normalize()
- Layer 2: services.search.retriever.retrieve()
- Layer 3: services.search.ranker.rank_and_filter()

Unified entry point: services.search.core_search_service.execute_core_search()
"""

from graph.components.search.events import (
    search_events,
)


__all__ = [
    "search_events",
]
