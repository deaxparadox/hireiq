# backend/graph/nodes/search/strategies/__init__.py
"""
Search Strategies Module

Contains different search strategies for company discovery:
- exact: Exact match search with multi-field coverage
- fuzzy: Fuzzy match with industry variations
- semantic: Semantic search with related keywords
- broad: Broad search as last resort
- llm_fallback: LLM-generated companies when database search fails

Each strategy follows a cascading pattern: try exact → fuzzy → semantic → broad → llm_fallback

Also includes:
- filters: Location and enriched field filtering
- helpers: LLM-based variation/keyword generation
"""

from graph.nodes.search.strategies.exact import supabase_exact_match
from graph.nodes.search.strategies.fuzzy import supabase_fuzzy_match
from graph.nodes.search.strategies.semantic import supabase_semantic_search
from graph.nodes.search.strategies.broad import supabase_broad_search
from graph.nodes.search.strategies.llm_fallback import llm_generate_companies
from graph.nodes.search.strategies.filters import (
    apply_location_filter,
    apply_enriched_filters,
)
from graph.nodes.search.strategies.helpers import (
    get_industry_variations,
    generate_semantic_keywords,
)

__all__ = [
    # Main strategies
    "supabase_exact_match",
    "supabase_fuzzy_match",
    "supabase_semantic_search",
    "supabase_broad_search",
    "llm_generate_companies",
    # Filters
    "apply_location_filter",
    "apply_enriched_filters",
    # Helpers
    "get_industry_variations",
    "generate_semantic_keywords",
]
