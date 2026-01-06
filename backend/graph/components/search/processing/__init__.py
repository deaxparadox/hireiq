# backend/graph/nodes/search/processing/__init__.py
"""
Search Processing Module

Post-search processing functions for company results:
- dedup: Deduplication and exclusion filtering
- context: Search context gathering and parameter building
- intent_filter: Post-retrieval verification (ChatGPT/Claude-inspired)

These functions are applied after search strategies return results,
before ranking is performed.
"""

from graph.components.search.processing.dedup import (
    deduplicate_companies,
    apply_exclusions,
    normalize_company_name,
)

from graph.components.search.processing.intent_filter import (
    filter_by_intent,
    verify_company_intent,
    calculate_concept_match_rate,
)

__all__ = [
    "deduplicate_companies",
    "apply_exclusions",
    "normalize_company_name",
    "filter_by_intent",
    "verify_company_intent",
    "calculate_concept_match_rate",
]
