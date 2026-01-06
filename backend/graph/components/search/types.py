# backend/graph/nodes/search/types.py
"""
Search Types and Constants

REFACTOR PHASE 1: Centralized type definitions and constants for search module.
All constants previously scattered across legacy.py are consolidated here.
"""

from typing import Dict, Any, List, Optional, TypedDict
from .config import MAX_COMPANIES_PER_SEARCH, MIN_DB_RESULTS_BEFORE_LLM_FALLBACK

# Re-export from config for backward compatibility
__all__ = [
    "MAX_COMPANIES_PER_SEARCH",
    "MIN_DB_RESULTS_BEFORE_LLM_FALLBACK",
    "MAX_FALLBACK_TERMS",
    "SearchResult",
    "CompanyDict",
    "SearchParams",
]

# Maximum number of fallback terms to use in ontology-based search
MAX_FALLBACK_TERMS = 5

# Type definitions for search results
class SearchResult(TypedDict, total=False):
    """Type definition for search results"""
    companies: List[Dict[str, Any]]
    strategy_results: Dict[str, Any]
    performance_metrics: Dict[str, Any]
    errors: List[str]
    source: str
    database_status: Dict[str, Any]
    success: bool
    total_count: int
    is_exhausted: bool
    exhaustion_message: Optional[str]
    processing_info: Dict[str, Any]


class CompanyDict(TypedDict, total=False):
    """Type definition for a company dictionary"""
    name: str
    industry: str
    industries: List[str]
    location: str
    description: str
    website: str
    employee_count: int
    founded: int
    source: str  # "db" or "llm"
    tier: str  # "A", "B", "C"
    relevance_score: float
    match_reasons: List[str]


class SearchParams(TypedDict, total=False):
    """Type definition for search parameters"""
    limit: int
    offset: int
    filters: Dict[str, Any]
    search_strategies: List[str]
    ranking_factors: Dict[str, float]
    exclusions: List[str]
    strict_industry: bool
    original_industry: Optional[str]
    raw_user_term: Optional[str]
