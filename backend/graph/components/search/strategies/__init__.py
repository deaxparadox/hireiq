# backend/graph/nodes/search/strategies/__init__.py
"""
Search Strategies Package

REFACTOR PHASE 4: Package for search strategy implementations.
Each strategy is a separate module for better testability and maintainability.

Strategies:
- text_search: BM25F-style weighted text search (PRIMARY)
- exact_match: Field-based exact matching with data-aware filtering
- fuzzy_match: Fuzzy string matching with industry variations

All implementations are in their respective modules (not wrappers to legacy.py).
"""

from .text_search import supabase_text_search, _supabase_text_search
from .exact_match import supabase_exact_match, _supabase_exact_match
from .fuzzy_match import supabase_fuzzy_match, get_industry_variations, _supabase_fuzzy_match, _get_industry_variations

__all__ = [
    # Public API
    "supabase_text_search",
    "supabase_exact_match",
    "supabase_fuzzy_match",
    "get_industry_variations",
    # Backward compatibility aliases (underscore-prefixed)
    "_supabase_text_search",
    "_supabase_exact_match",
    "_supabase_fuzzy_match",
    "_get_industry_variations",
]
