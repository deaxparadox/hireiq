# backend/graph/nodes/search/search_engine.py
"""
Search Engine - Core Search Implementation

Renamed from legacy.py (2024-12-31) after modularization refactor.
See strategies/, context.py, scoring.py, llm_fallback.py, post_processing.py
for extracted modules.

Advanced Multi-Strategy Company Search with Cross-Industry Intelligence

SEARCH CAPABILITIES:
- Multi-strategy execution: Exact match, fuzzy search, semantic search, LLM generation
- 14-dimensional scoring: Industry alignment, compensation, work-life balance, location flexibility
- Normalized field consumption: Trusts target_industry from normalization node (Phase 3)
- Professional context detection: Balanced agency/hiring company generation

CROSS-INDUSTRY ENRICHMENT FRAMEWORK:
- Smart industry alignment: Enhanced scoring with role_industry_compatibility_bonus
- Professional context detection: Triggers balanced 40%/60% generation strategy
- Employment share weighting: Industrial Designer → Manufacturing (35%) + Information (5%)
- Graceful ontology fallbacks: Maintains functionality if schema_manager fails

SEARCH INTELLIGENCE:
- Context-aware LLM prompts: Conditional professional context insertion
- Balanced generation validation: E2E tested 37.5% agencies + 62.5% hiring companies
- Multi-turn context preservation: Accumulated search criteria across conversations
- Performance optimization: Configurable timeouts and strategy weights

TECHNICAL INNOVATIONS:
- Consolidated dimension scoring with data-driven configuration
- Real-time metrics collection and execution tracking
- Comprehensive error handling with structured logging
- Thread-safe execution with proper resource cleanup

PHASE 3 REFACTOR:
- Removed profession-to-industry mapping logic (now in normalization node)
- Search trusts normalized context.target_industry field
- Simplified filter building by removing ontology file loads
"""

from graph.state import ConversationState
from core.llm import llm
# REMOVED: get_embedding_generator — not used in search retrieval or scoring.
# Embeddings (core/embeddings.py) are used only in ontology_cache.py (fallback),
# reference_resolver.py (multi-turn), and extraction_dimensions.py (parsing).
from core.metrics import metrics_collector
from middleware.error_handler import get_error_handler
from core.search_context import get_search_context
from services.enrichment.explainability_service import get_explainability_engine
from services.tiering.company_validation_service import validation_service
from services.search.job_matching_service import (
    compute_tier_with_job_matching,
    validate_tiered_companies,
    sort_by_tier_then_score
)
from core.field_coverage import (
    can_hard_filter,
    get_boost_weight,
    is_sparse_field,
    ensure_cache_fresh,
    ALWAYS_HARD_FIELDS,
)
from config.settings import settings
from typing import Dict, Any, List, Optional, Tuple
import json
import logging
import time
from supabase import create_client, Client
from postgrest.exceptions import APIError as PostgrestAPIError
import httpx
from datetime import datetime
import asyncio

# ============================================================================
# CONTEXTUAL INDUSTRY ALIGNMENT & BALANCED SEARCH SOLUTION
# ============================================================================
# COMMIT: "implement contextual industry alignment & balanced search solution"
#
# PROBLEM SOLVED: Role-based queries returned 100% specialized agencies instead
# of balanced mix. "I'm an industrial designer. Show me product design companies"
# returned only IDEO, Frog vs Apple, Samsung.
#
# SOLUTION COMPONENTS IN THIS FILE:
# 1. Enhanced industry alignment scoring with ontology-based compatibility (lines 389-436)
# 2. Professional context detection for balanced generation (lines 1245-1258)
# 3. Conditional LLM prompting: 40% agencies + 60% hiring companies (lines 1282-1287)
# 4. Employment share weighting: Industrial Designer → Manufacturing/Information
#
# VALIDATION: 16/16 E2E tests passed, 37.5% agencies + 62.5% hiring companies
# KEY INSIGHT: Equal scoring (0.590) across all company types prevents bias
# ============================================================================

# Import centralized configuration
from graph.components.search.config import (
    MAX_COMPANIES_PER_SEARCH,
    MIN_DB_RESULTS_BEFORE_LLM_FALLBACK,
    SEARCH_STRATEGIES
)

# ============================================
# MODULAR IMPORTS (Phase: Break up search.py)
# ============================================
# These modules were extracted from this file to improve maintainability.
# The functions below re-export from these modules for backward compatibility.

# Import utility functions
from graph.components.search.utils import (
    get_supabase_client,
    SEMANTIC_SIMILARITY_WEIGHT,
    # REFACTOR PHASE 2: Import these from utils.py for deduplication
    safe_lower,
    safe_str,
    get_ontology_fallback_terms,
    escape_supabase_term,
    build_text_fallback_conditions,
    log_search_context,
    MAX_FALLBACK_TERMS,
    JOB_LEVEL_CONSTRAINT_FIELDS,
    # NOTE: normalize_company_name and deduplicate_companies imported from post_processing.py
)

# Import filter functions (Phase 3: Move filters)
from graph.components.search.filters import (
    apply_location_filter,
    apply_enriched_filters,
)

# Import scoring functions (Phase 2: Simplified scoring, Phase 5: Ranking)
from graph.components.search.scoring import (
    determine_match_quality,
    generate_score_explanation,
    # Phase 5: Moved from legacy.py
    generate_comprehensive_explanation_advanced,
)

# Recruiter imports removed as part of Phase 2: Backend recruiter removal

# REFACTOR PHASE 4: Import strategy functions from strategies package
from graph.components.search.strategies import (
    supabase_text_search,
    supabase_exact_match,
    supabase_fuzzy_match,
    get_industry_variations,
)

# REFACTOR PHASE 6: Import LLM fallback functions
from graph.components.search.llm_fallback import (
    llm_generate_companies,
    validate_llm_company_data_types,
)

# REFACTOR PHASE 7: Import post-processing functions
from graph.components.search.post_processing import (
    filter_companies_by_type,
    apply_exclusions,
    deduplicate_companies,
    normalize_company_name,
)

# REFACTOR PHASE 8: context.py deleted — /matches migrated to execute_core_search()

# Import intent filtering (ChatGPT/Claude-inspired post-retrieval verification)
from graph.components.search.processing.intent_filter import (
    filter_by_intent,
    calculate_concept_match_rate,
)

# Configure detailed logging
logger = logging.getLogger(__name__)

error_handler = get_error_handler("search")

# ============================================
# BACKWARD COMPATIBILITY ALIASES
# ============================================
# REFACTOR PHASE 2: These functions are now in utils.py
# Alias with underscore prefix for backward compatibility with existing code

_safe_lower = safe_lower
_safe_str = safe_str
_escape_supabase_term = escape_supabase_term
_build_text_fallback_conditions = build_text_fallback_conditions
_log_search_context = log_search_context
# REMOVED: _calculate_semantic_similarity_batch, _build_semantic_query aliases
# These were never called in search_engine.py. The functions exist in utils.py
# but are only used by scoring.py (dead code, not in production pipeline).
# Phase 3: Filter aliases (now imported from filters.py)
_apply_location_filter = apply_location_filter
_apply_enriched_filters = apply_enriched_filters
# Phase 4: Strategy aliases (now imported from strategies package)
_supabase_text_search = supabase_text_search
_supabase_exact_match = supabase_exact_match
_supabase_fuzzy_match = supabase_fuzzy_match
_get_industry_variations = get_industry_variations
# Phase 6: LLM fallback aliases (now imported from llm_fallback.py)
_llm_generate_companies = llm_generate_companies
_validate_llm_company_data_types = validate_llm_company_data_types
# Phase 7: Post-processing aliases (now imported from post_processing.py)
_filter_companies_by_type = filter_companies_by_type
_apply_exclusions = apply_exclusions
_deduplicate_companies = deduplicate_companies
_normalize_company_name = normalize_company_name
# Phase 8: context.py deleted — aliases removed

# ============================================
# LEGACY UTILITY FUNCTIONS (NOW IMPORTED FROM UTILS.PY)
# ============================================
# REFACTOR PHASE 2: The following functions were moved to utils.py:
# - _safe_lower -> safe_lower
# - _safe_str -> safe_str
# - _normalize_company_name -> normalize_company_name
# - _deduplicate_companies -> deduplicate_companies
# - _apply_location_filter -> apply_location_filter
# - _apply_enriched_filters -> apply_enriched_filters
# - get_ontology_fallback_terms (same name)
# - _escape_supabase_term -> escape_supabase_term
# - _build_text_fallback_conditions -> build_text_fallback_conditions
# - _log_search_context -> log_search_context
# - _log_search_completion -> log_search_completion
# REMOVED: _calculate_semantic_similarity_batch, _build_semantic_query (never called)
#
# Remaining aliases are defined above for backward compatibility.

# ============================================
# ONTOLOGY-DRIVEN FALLBACK TERMS (MOVED TO UTILS.PY)
# ============================================
# REFACTOR PHASE 2: These functions have been moved to utils.py:
# - get_ontology_fallback_terms() -> utils.get_ontology_fallback_terms()
# - _escape_supabase_term() -> utils.escape_supabase_term()
# - _build_text_fallback_conditions() -> utils.build_text_fallback_conditions()
# - MAX_FALLBACK_TERMS -> utils.MAX_FALLBACK_TERMS
# - JOB_LEVEL_CONSTRAINT_FIELDS -> utils.JOB_LEVEL_CONSTRAINT_FIELDS
#
# Aliases are defined at the top of this file for backward compatibility.
# See lines 146-157 for the backward compatibility alias definitions.

# ============================================
# SEMANTIC SIMILARITY SCORING (IN UTILS.PY — NOT USED IN PRODUCTION PIPELINE)
# ============================================
# These functions exist in utils.py but are NOT called by any production code path:
# - calculate_semantic_similarity_batch() — only used by scoring.py (dead code)
# - build_semantic_query() — only used by scoring.py (dead code)
# - SEMANTIC_SIMILARITY_WEIGHT — only used by scoring.py (dead code)
# The production scoring path is apply_now_composite_scoring.py, not scoring.py.

# ============================================
# SUPABASE CLIENT MANAGEMENT
# ============================================

_supabase_client = None
_client_initialized = False
_initialization_error = None

def get_supabase_client() -> Tuple[Optional[Client], Optional[str]]:
    """Get Supabase client with service role key for backend operations"""
    global _supabase_client, _client_initialized, _initialization_error
    
    if _client_initialized:
        return _supabase_client, _initialization_error
    
    try:
        # TD1-4: Prefer shared Supabase client singleton (avoid per-request AsyncClient).
        from utils.db_auth import get_shared_supabase
        _supabase_client, _initialization_error = get_shared_supabase()
        
        _client_initialized = True
        if _supabase_client:
            logger.info("✅ Supabase backend client initialized (shared)")
            return _supabase_client, None
        logger.error("❌ Supabase backend client unavailable: %s", _initialization_error)
        return None, _initialization_error
        
    except (ValueError, TypeError, AttributeError, PostgrestAPIError, httpx.HTTPError) as e:
        # TD1-2: Avoid blind exception handling; capture expected init failures with context.
        _initialization_error = f"Failed to initialize Supabase: {str(e)}"
        logger.error(f"❌ {_initialization_error}")
        _client_initialized = True
        return None, _initialization_error

# ============================================
# LOCATION FILTERING (MOVED TO FILTERS.PY)
# ============================================
# REFACTOR PHASE 3: Filter functions moved to filters.py:
# - _apply_location_filter() -> filters.apply_location_filter()
# - _apply_enriched_filters() -> filters.apply_enriched_filters()
#
# Aliases are defined at the top of this file for backward compatibility.
# See lines 161-162 for the backward compatibility alias definitions.

# ============================================
# COMPREHENSIVE EXPLANATION (MOVED TO scoring.py)
# ============================================
# REFACTOR PHASE 5: Explanation function moved to scoring.py:
# - _generate_comprehensive_explanation() -> scoring.generate_comprehensive_explanation_advanced()
#
# Backward compatibility alias is defined at line 181 in this file.

# ============================================
# SEARCH STRATEGIES (MOVED TO strategies/ PACKAGE)
# ============================================
# REFACTOR PHASE 4: Strategy functions moved to strategies package:
# - _supabase_exact_match() -> strategies/exact_match.py
# - _supabase_text_search() -> strategies/text_search.py
# - _supabase_fuzzy_match() -> strategies/fuzzy_match.py
# - _get_industry_variations() -> strategies/fuzzy_match.py
#
# Backward compatibility aliases are defined at lines 171-175 in this file.
# Import: from graph.components.search.strategies import supabase_text_search, etc.

# =============================================================================
# RECRUITER SEARCH FUNCTIONS
# =============================================================================

async def search_recruiters(
    industries: List[str] = None,
    countries: List[str] = None,
    limit: int = 5
) -> List[Dict[str, Any]]:
    """
    Search recruiters matching user's target industries and location.

    Args:
        industries: List of industries to match (uses array overlap)
        countries: List of countries to filter by (default: Netherlands)
        limit: Maximum number of recruiters to return

    Returns:
        List of recruiter dictionaries
    """
    logger.info(f"[recruiters] Searching recruiters - industries: {industries}, countries: {countries}")

    supabase_client, client_error = get_supabase_client()

    if not supabase_client:
        logger.error(f"[recruiters] Supabase client not available: {client_error}")
        return []

    try:
        # Start with base query
        query = supabase_client.table('recruiters').select('*')

        # Filter by industries if provided (using overlap for array matching)
        if industries and len(industries) > 0:
            # Supabase uses 'ov' for overlap operator on arrays
            query = query.overlaps('industries', industries)

        # Filter by countries if provided
        if countries and len(countries) > 0:
            query = query.overlaps('countries', countries)

        # Execute query with limit
        result = query.limit(limit).execute()

        recruiters = result.data if result.data else []
        logger.info(f"[recruiters] Found {len(recruiters)} recruiters matching criteria")

        return recruiters

    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Recruiter search is best-effort; suppress expected DB/transport/shape failures.
        logger.exception("[recruiters] Error searching recruiters")
        return []