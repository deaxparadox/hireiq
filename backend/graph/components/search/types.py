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
    "SearchResult",
    "CompanyDict",
    "SearchParams",
]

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
    categories: List[str]
    location: str
    location_data: List[Dict[str, Any]]
    description: str
    website: str
    # Story 7 (Sprint 2c): align to source-agnostic schema (PredictLeads returns founded year as string).
    founded_year: str
    employees_min: int
    employees_max: int
    logo_url: str
    social_url: str
    specialties: List[str]
    company_type: str
    funding_stage: str
    funding_amount: str
    naics6_codes: List[str]
    revenue_range: str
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
