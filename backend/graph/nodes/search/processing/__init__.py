# backend/graph/nodes/search/processing/__init__.py
"""
Search Processing Module

Post-search processing functions for company results:
- dedup: Deduplication and exclusion filtering
- context: Search context gathering and parameter building

These functions are applied after search strategies return results,
before ranking is performed.
"""

from graph.nodes.search.processing.dedup import (
    deduplicate_companies,
    apply_exclusions,
    normalize_company_name,
)

__all__ = [
    "deduplicate_companies",
    "apply_exclusions",
    "normalize_company_name",
]
