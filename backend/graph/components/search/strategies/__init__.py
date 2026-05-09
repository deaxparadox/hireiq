# backend/graph/components/search/strategies/__init__.py
"""
Search Strategies Package

Only text_search remains in active use — exact_match and fuzzy_match
were removed (no production callers; replaced by the unified
services/search/retriever.py paths A/B/C).
"""

from .text_search import supabase_text_search, _supabase_text_search

__all__ = [
    "supabase_text_search",
    "_supabase_text_search",
]
