# backend/graph/nodes/search/strategies/__init__.py
"""
Search Strategies Package

REFACTOR PHASE 4: Package for search strategy implementations.
Each strategy is a separate module for better testability and maintainability.

Strategies:
- text_search: BM25F-style weighted text search (PRIMARY)
- exact_match: Field-based exact matching with data-aware filtering
- fuzzy_match: Fuzzy string matching with industry variations

NOTE: Actual implementations remain in legacy.py for now.
These modules provide wrapper functions that delegate to legacy.py,
enabling gradual migration without breaking existing functionality.
"""

from .text_search import supabase_text_search
from .exact_match import supabase_exact_match
from .fuzzy_match import supabase_fuzzy_match, get_industry_variations

__all__ = [
    "supabase_text_search",
    "supabase_exact_match",
    "supabase_fuzzy_match",
    "get_industry_variations",
]
