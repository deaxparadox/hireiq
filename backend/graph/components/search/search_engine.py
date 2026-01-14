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
from core.embeddings import get_embedding_generator
from core.metrics import metrics_collector, track_node_execution
from middleware.error_handler import get_error_handler
from core.search_context import get_search_context
from services.enrichment.explainability_service import get_explainability_engine
from utils.state_validation import validate_state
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
from datetime import datetime
import uuid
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
    log_search_completion,
    MAX_FALLBACK_TERMS,
    JOB_LEVEL_CONSTRAINT_FIELDS,
    calculate_semantic_similarity_batch,
    build_semantic_query,
    # NOTE: normalize_company_name and deduplicate_companies imported from post_processing.py
)

# Import filter functions (Phase 3: Move filters)
from graph.components.search.filters import (
    apply_location_filter,
    apply_enriched_filters,
)

# Import scoring functions (Phase 2: Simplified scoring, Phase 5: Ranking)
from graph.components.search.scoring import (
    calculate_simple_score,
    determine_match_quality,
    generate_score_explanation,
    # Phase 5: Moved from legacy.py
    rank_companies,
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

# REFACTOR PHASE 8: Import context functions
from graph.components.search.context import (
    gather_search_context,
    build_search_parameters,
    extract_cross_industry_enrichments,
    apply_cross_industry_filter_enrichment,
    build_priority_context,
    is_high_priority,
    PRIORITY_TO_COMPANY_FIELD,
)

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
_log_search_completion = log_search_completion
_calculate_semantic_similarity_batch = calculate_semantic_similarity_batch
_build_semantic_query = build_semantic_query
# Phase 3: Filter aliases (now imported from filters.py)
_apply_location_filter = apply_location_filter
_apply_enriched_filters = apply_enriched_filters
# Phase 4: Strategy aliases (now imported from strategies package)
_supabase_text_search = supabase_text_search
_supabase_exact_match = supabase_exact_match
_supabase_fuzzy_match = supabase_fuzzy_match
_get_industry_variations = get_industry_variations
# Phase 5: Scoring aliases (now imported from scoring.py)
_rank_companies = rank_companies
_generate_comprehensive_explanation = generate_comprehensive_explanation_advanced
# Phase 6: LLM fallback aliases (now imported from llm_fallback.py)
_llm_generate_companies = llm_generate_companies
_validate_llm_company_data_types = validate_llm_company_data_types
# Phase 7: Post-processing aliases (now imported from post_processing.py)
_filter_companies_by_type = filter_companies_by_type
_apply_exclusions = apply_exclusions
_deduplicate_companies = deduplicate_companies
_normalize_company_name = normalize_company_name
# Phase 8: Context function aliases (now imported from context.py)
_gather_search_context = gather_search_context
_build_search_parameters = build_search_parameters
_extract_cross_industry_enrichments = extract_cross_industry_enrichments
_apply_cross_industry_filter_enrichment = apply_cross_industry_filter_enrichment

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
# - _calculate_semantic_similarity_batch -> calculate_semantic_similarity_batch
# - _build_semantic_query -> build_semantic_query
#
# Aliases are defined above for backward compatibility.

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
# SEMANTIC SIMILARITY SCORING (MOVED TO UTILS.PY)
# ============================================
# REFACTOR PHASE 2: These functions have been moved to utils.py:
# - _calculate_semantic_similarity_batch() -> utils.calculate_semantic_similarity_batch()
# - _build_semantic_query() -> utils.build_semantic_query()
# - SEMANTIC_SIMILARITY_WEIGHT -> utils.SEMANTIC_SIMILARITY_WEIGHT
#
# Aliases are defined at the top of this file for backward compatibility.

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
        from config.settings import settings
        
        url = settings.supabase_url.strip()
        key = settings.backend_database_key.strip()
        
        logger.info(f"SUPABASE BACKEND CLIENT:")
        logger.info(f"   - URL configured: {bool(url)}")
        logger.info(f"   - Key configured: {bool(key)}")
        logger.info(f"   - Using service role: {bool(settings.supabase_service_key)}")
        
        if not url or not key:
            _initialization_error = "Supabase credentials not configured"
            logger.error(f"❌ {_initialization_error}")
            _client_initialized = True
            return None, _initialization_error
        
        _supabase_client = create_client(url, key)
        logger.info("✅ Supabase backend client initialized")
        _client_initialized = True
        return _supabase_client, None
        
    except Exception as e:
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

# ============================================
# MULTI-STRATEGY SEARCH EXECUTION
# ============================================

async def _search_supabase_multi_strategy(
    client: Client,
    params: Dict[str, Any],
    thread_id: str
) -> Dict[str, Any]:
    """
    REFACTORED: Execute Supabase search with multiple strategies and early termination
    """

    # Ensure field coverage cache is fresh for data-aware filtering/boosting
    await ensure_cache_fresh(client)

    strategies = params.get("search_strategies", ["text_search", "exact_match", "fuzzy_match"])
    filters = params.get("filters", {})
    limit = min(params.get("limit", 10), MAX_COMPANIES_PER_SEARCH)
    offset = params.get("offset", 0)

    # Pass strict_industry to filters for strategy functions
    filters["strict_industry"] = params.get("strict_industry", False)

    strategy_results = {}
    all_companies = []

    logger.info(f"[{thread_id}] Executing Supabase strategies: {strategies}")
    logger.info(f"[{thread_id}] Filters: {filters}")
    logger.info(f"[{thread_id}] Offset: {offset}, Limit: {limit}")

    for strategy in strategies:
        # Check if strategy is enabled
        if not SEARCH_STRATEGIES.get(strategy, {}).get("enabled", True):
            logger.info(f"[{thread_id}] Strategy {strategy} is disabled, skipping")
            continue
        
        strategy_start = time.time()
        
        try:
            logger.info(f"🔍 [{thread_id}] Executing strategy: {strategy}")
            
            if strategy == "text_search":
                # PRIMARY STRATEGY: Text search with ontology terms
                companies = await _supabase_text_search(
                    client, filters, limit, offset, thread_id
                )
            elif strategy == "exact_match":
                companies = await _supabase_exact_match(
                    client, filters, limit, offset, thread_id
                )
            elif strategy == "fuzzy_match":
                companies = await _supabase_fuzzy_match(
                    client, filters, limit, offset, thread_id
                )
            else:
                companies = []
            
            strategy_time = time.time() - strategy_start
            
            strategy_results[strategy] = {
                "count": len(companies),
                "execution_time": strategy_time,
                "success": True
            }
            
            for company in companies:
                company["search_strategy"] = strategy
                company["strategy_weight"] = SEARCH_STRATEGIES.get(strategy, {}).get("weight", 0.5)
                company["source"] = "db"  # Tag as DB source for validation pipeline

            all_companies.extend(companies)
            
            logger.info(f"✅ [{thread_id}] Strategy {strategy}: {len(companies)} results in {strategy_time:.3f}s")
            logger.info(f"[{thread_id}] STAGE:STRATEGY:{strategy} count={len(companies)}")
            
            # REFACTORED: Early termination if we have enough companies
            if len(all_companies) >= limit:
                logger.info(f"✅ [{thread_id}] Got {len(all_companies)} companies, stopping strategy cascade")
                break
            
        except Exception as e:
            strategy_time = time.time() - strategy_start
            strategy_results[strategy] = {
                "count": 0,
                "execution_time": strategy_time,
                "success": False,
                "error": str(e)
            }
            logger.error(f"❌ [{thread_id}] Strategy {strategy} failed: {e}")

    # ═══════════════════════════════════════════════════════════════
    # STAGE 2: UNIFIED SCORING (Single Shared Layer)
    # All candidates go through the same scorer regardless of strategy
    # ═══════════════════════════════════════════════════════════════
    if all_companies:
        # Deduplicate by company ID or name
        seen_ids = set()
        unique_companies = []
        for company in all_companies:
            company_id = company.get("id") or company.get("name", "")
            if company_id and company_id not in seen_ids:
                seen_ids.add(company_id)
                unique_companies.append(company)

        logger.info(f"📊 [{thread_id}] STAGE 2: Scoring {len(unique_companies)} unique candidates (from {len(all_companies)} total)")

        # Get normalized_keys and user profile for scoring
        normalized_keys = filters.get("_normalized_keys", {})
        user_profile = params.get("user_profile", {})
        # P0.5: Get constraint_modifiers for prefer boosts
        constraint_modifiers = filters.get("constraint_modifiers", {})
        # P0 Anchor Fix: Get refinement_keywords for scoring bonus
        refinement_keywords = filters.get("_refinement_keywords", [])
        # FIELD-WEIGHTED SCORING (2024-12-31): Get raw_user_term for text match quality
        raw_user_term = params.get("raw_user_term")

        # Apply unified scoring
        # SIMPLIFIED (2024-12-30): constraint_strength REMOVED - using data-aware filtering

        for company in unique_companies:
            try:
                score_result = calculate_simple_score(
                    company,
                    user_profile,
                    thread_id,
                    normalization_metadata=None,
                    normalized_keys=normalized_keys,
                    constraint_modifiers=constraint_modifiers,  # P0.5: Enable prefer boosts
                    refinement_keywords=refinement_keywords,  # P0 Anchor Fix: Keyword bonus
                    raw_user_term=raw_user_term  # Field-weighted text scoring
                )
                company["overall_score"] = score_result["overall_score"]
                company["key_bonus_total"] = score_result.get("key_bonus_total", 0)
                company["prefer_boost_total"] = score_result.get("prefer_boost_total", 0)  # P0.5
                company["match_quality"] = score_result["match_quality"]
            except Exception as e:
                logger.warning(f"⚠️ [{thread_id}] Scoring failed for {company.get('name', 'unknown')}: {e}")
                company["overall_score"] = 0.2  # Base score fallback
                company["key_bonus_total"] = 0
                company["match_quality"] = "minimal"

        # ═══════════════════════════════════════════════════════════════
        # STAGE 3: UNIFIED RANKING
        # Sort by: active_job_count DESC, overall_score DESC, employee_count DESC
        # This ensures companies with more jobs are prioritized
        #
        # HISTORY (commit 83d8d07): Originally used "total_jobs" which was NEVER SET,
        # causing all companies to sort by overall_score only. Fixed to use "active_job_count"
        # which is the actual database field. At 83d8d07, text_search.py had no ORDER BY
        # and only retrieved 50 companies, so Eleven Labs appeared by chance (arbitrary
        # Postgres row order). With database growth (357+ AI companies), explicit ordering
        # by active_job_count became necessary to ensure relevant companies are retrieved.
        # ═══════════════════════════════════════════════════════════════
        unique_companies.sort(key=lambda c: (
            -(c.get("active_job_count") or 0),
            -c.get("overall_score", 0),
            -(c.get("employee_count") or 0)
        ))

        # Log top 3 by score
        top_3 = unique_companies[:3]
        top_3_info = [(c.get("name", "?"), f"{c.get('overall_score', 0):.2f}", c.get("active_job_count", 0)) for c in top_3]
        logger.info(f"🏆 [{thread_id}] Top 3 by score: {top_3_info}")

        # Return top `limit` results
        all_companies = unique_companies[:limit]
        logger.info(f"✅ [{thread_id}] UNIFIED RANKING: Returning {len(all_companies)} companies after scoring and sorting")

    return {
        "companies": all_companies,
        "strategy_results": strategy_results,
        "performance_metrics": _calculate_performance_metrics(strategy_results)
    }

def _calculate_performance_metrics(strategy_results: Dict) -> Dict[str, Any]:
    """Calculate performance metrics from strategy results"""
    
    total_time = sum(r.get("execution_time", 0) for r in strategy_results.values())
    successful = sum(1 for r in strategy_results.values() if r.get("success", False))
    total = len(strategy_results)
    
    return {
        "total_execution_time": total_time,
        "successful_strategies": successful,
        "total_strategies": total,
        "success_rate": successful / total if total > 0 else 0,
        "performance_class": "fast" if total_time < 2 else "acceptable" if total_time < 5 else "slow"
    }

# ============================================
# LLM COMPANY GENERATION (MOVED TO llm_fallback.py)
# ============================================
# REFACTOR PHASE 6: LLM functions moved to llm_fallback.py:
# - _llm_generate_companies() -> llm_fallback.llm_generate_companies()
# - _validate_llm_company_data_types() -> llm_fallback.validate_llm_company_data_types()
#
# Backward compatibility aliases are defined at lines 189-190 in this file.

# ============================================
# COMPANY FILTERING & DEDUPLICATION (MOVED TO post_processing.py)
# ============================================
# REFACTOR PHASE 7: Post-processing functions moved to post_processing.py:
# - _filter_companies_by_type() -> post_processing.filter_companies_by_type()
# - _apply_exclusions() -> post_processing.apply_exclusions()
# - _deduplicate_companies() -> post_processing.deduplicate_companies()
# - _normalize_company_name() -> post_processing.normalize_company_name()
#
# Backward compatibility aliases are defined at lines 200-203 in this file.

# ============================================
# COMPANY RANKING (MOVED TO scoring.py)
# ============================================
# REFACTOR PHASE 5: Ranking function moved to scoring.py:
# - _rank_companies() -> scoring.rank_companies()
#
# Backward compatibility alias is defined at line 180 in this file.

# ============================================
# SEARCH CONTEXT & PARAMETERS (MOVED TO context.py)
# ============================================
# REFACTOR PHASE 8: Context functions moved to context.py:
# - _gather_search_context() -> context.gather_search_context()
# - _build_search_parameters() -> context.build_search_parameters()
# - _extract_cross_industry_enrichments() -> context.extract_cross_industry_enrichments()
# - _apply_cross_industry_filter_enrichment() -> context.apply_cross_industry_filter_enrichment()
# - build_priority_context() -> context.build_priority_context()
# - is_high_priority() -> context.is_high_priority()
# - PRIORITY_TO_COMPANY_FIELD -> context.PRIORITY_TO_COMPANY_FIELD
#
# Backward compatibility aliases are defined at lines 215-219 in this file.


# (Function bodies removed - see context.py for implementations)


# ============================================
# MAIN SEARCH EXECUTION
# ============================================

async def _execute_multi_strategy_search_simplified(
    params: Dict[str, Any], 
    context: Dict[str, Any],
    thread_id: str, 
    database_status: Dict[str, Any],
    state: ConversationState
) -> Dict[str, Any]:
    """
    Execute search - try database first with multi-strategy, fallback to LLM if needed
    """
    
    search_start = time.time()
    logger.info(f"[{thread_id}] Executing multi-strategy search")
    
    search_results = {
        "companies": [],
        "strategy_results": {},
        "performance_metrics": {},
        "errors": [],
        "source": "unknown",
        "database_status": database_status
    }
    
    exclusions = params.get("exclusions", [])
    logger.info(f"[{thread_id}] Exclusions: {len(exclusions)} companies to exclude")
    
    # Try database search first
    if database_status["available"] and database_status["companies_table_accessible"]:
        logger.info(f"[{thread_id}] Database available - attempting database search")
        
        supabase_client, supabase_error = get_supabase_client()
        
        if supabase_client:
            try:
                supabase_results = await _search_supabase_multi_strategy(
                    supabase_client, params, thread_id
                )
                
                db_companies = supabase_results.get("companies", [])
                db_companies = _deduplicate_companies(db_companies, thread_id)
                db_companies = _apply_exclusions(db_companies, exclusions, thread_id)
                
                for company in db_companies:
                    company["source"] = "db"
                    
                    if not company.get("industry") and company.get("industries"):
                        industries_array = company.get("industries", [])
                        if industries_array and len(industries_array) > 0:
                            company["industry"] = industries_array[0]
                            logger.debug(f"[{thread_id}] Converted industries to industry for {company.get('name')}: {company['industry']}")

                search_results["companies"] = db_companies
                search_results["source"] = "supabase"
                search_results.update(supabase_results)
                
                logger.info(f"✅ [{thread_id}] Database search: {len(db_companies)} companies after filtering")
                
                if len(db_companies) < MAX_COMPANIES_PER_SEARCH:
                    logger.info(f"[{thread_id}] Database returned {len(db_companies)} companies, need {MAX_COMPANIES_PER_SEARCH - len(db_companies)} more from LLM")
                    search_results["partial_db_results"] = db_companies
                    search_results["companies"] = db_companies
                else:
                    logger.info(f"[{thread_id}] Database returned sufficient companies ({len(db_companies)})")
                    search_time = time.time() - search_start
                    logger.info(f"🏁 [{thread_id}] Database search successful in {search_time:.2f}s")
                    return search_results
                
            except Exception as e:
                error_msg = f"Supabase search failed: {str(e)}"
                logger.error(f"❌ [{thread_id}] {error_msg}")
                search_results["errors"].append(error_msg)
    else:
        logger.warning(f"⚠️ [{thread_id}] Database not available")
    
    # LLM supplementation
    db_companies = search_results.get("companies", [])
    current_count = len(db_companies)
    needed_count = MAX_COMPANIES_PER_SEARCH - current_count
    
    # Check if LLM search fallback is disabled (for faster tests)
    if settings.skip_llm_search_fallback and current_count >= settings.min_companies_for_context_tests:
        logger.info(f"[{thread_id}] ⏭️ Skipping LLM fallback (SKIP_LLM_SEARCH_FALLBACK=true, have {current_count} companies >= min {settings.min_companies_for_context_tests})")
        search_results["source"] = "supabase_only"
        search_time = time.time() - search_start
        logger.info(f"🏁 [{thread_id}] Total search time (no LLM): {search_time:.2f}s")
        return search_results

    # P2 FIX: Only trigger LLM fallback when DB results are truly insufficient
    # Previously: triggered whenever DB < 10 (too aggressive, diluted quality)
    # Now: only trigger when DB < MIN_DB_RESULTS_BEFORE_LLM_FALLBACK (typically 2)
    if current_count < MIN_DB_RESULTS_BEFORE_LLM_FALLBACK:
        if current_count == 0:
            logger.info(f"[{thread_id}] 🤖 Using LLM fallback (no database results)")
        else:
            logger.info(f"[{thread_id}] 🤖 Using LLM fallback ({current_count} DB results < {MIN_DB_RESULTS_BEFORE_LLM_FALLBACK} threshold)")
        needed_count = MAX_COMPANIES_PER_SEARCH - current_count  # Calculate how many to request from LLM
    elif needed_count > 0:
        # We have sufficient DB results - don't dilute with LLM
        logger.info(f"[{thread_id}] ✅ Sufficient DB results ({current_count} >= {MIN_DB_RESULTS_BEFORE_LLM_FALLBACK}), skipping LLM fallback")
        needed_count = 0  # Skip LLM generation

    if needed_count > 0:
        
        try:
            filters = params.get("filters", {})
            industry = filters.get("industry", "Technology")
            raw_location = filters.get("location")
            company_type_param = filters.get("company_type")
            
            location_for_llm = raw_location
            ontology_cities = None
            
            if raw_location:
                if isinstance(raw_location, list):
                    location_for_llm = raw_location[0] if raw_location else None
                    ontology_cities = raw_location
                    logger.info(f"[{thread_id}] 🗺️ ONTOLOGY: Using normalized cities: {ontology_cities[:3]}{'...' if len(ontology_cities) > 3 else ''}")
                else:
                    try:
                        from ontologies.schema_manager import get_cached_location_schema_manager
                        location_schema = get_cached_location_schema_manager()
                        normalization_result = location_schema.normalize(str(raw_location))
                        
                        if normalization_result.confidence >= 0.8 and normalization_result.normalized_locations:
                            ontology_cities = normalization_result.normalized_locations
                            location_for_llm = raw_location
                            logger.info(f"[{thread_id}] 🗺️ ONTOLOGY: '{raw_location}' mapped to {len(ontology_cities)} cities")
                        else:
                            logger.info(f"[{thread_id}] 🗺️ ONTOLOGY: No mapping found for '{raw_location}', using as-is")
                    except Exception as e:
                        logger.warning(f"[{thread_id}] ⚠️ Could not access location ontology: {e}")
            
            logger.info(f"[{thread_id}] 🔍 LLM supplementation params: industry={industry}, location={location_for_llm}, ontology_cities={len(ontology_cities) if ontology_cities else 0}, company_type={company_type_param}")
            logger.info(f"[{thread_id}] 🔍 Full search filters: {filters}")
            
            combined_exclusions = list(exclusions)
            for company in db_companies:
                if company.get("name"):
                    combined_exclusions.append(company["name"])
            
            base_user_profile = context.get("user_profile", {})
            user_profile = base_user_profile.copy()
            
            normalized_fields = state.get("normalized_fields", {})
            if normalized_fields:
                stable_profile_fields = {
                    "skills": normalized_fields.get("skills", user_profile.get("skills", [])),
                    "current_role": normalized_fields.get("current_role", user_profile.get("current_role", "")),
                    "years_experience": normalized_fields.get("years_experience", user_profile.get("years_experience", ""))
                    # "career_goal" removed - deprecated, using target_role instead
                }
                user_profile.update(stable_profile_fields)
            
            semantic_analysis = state.get("semantic_analysis", {})
            if semantic_analysis:
                user_profile["semantic_entities"] = semantic_analysis.get("entities", [])
                user_profile["semantic_intent"] = semantic_analysis.get("intent", "")
            
            dimensions = state.get("dimensions", {})
            if dimensions:
                user_profile["dimensions_scores"] = dimensions
            
            conversation_context = state.get("conversation_context", {})
            context_change_info = {
                "is_fresh_search": context.get("is_fresh_search", False),
                "force_fresh_search": conversation_context.get("force_fresh_search", False),
                "previous_industry": context.get("previous_industry")
            }
            
            # Extract raw user term for intent-aware search (ChatGPT/Claude-inspired fix)
            # This prevents returning Dell/Lenovo for "semiconductor" queries
            raw_user_term = None

            # raw_extractions is a LIST of dicts, each with 'term', 'type_hint', 'field_hint', etc.
            raw_extractions = state.get("raw_extractions", [])
            if raw_extractions and isinstance(raw_extractions, list):
                # Find the first industry-related extraction
                for raw in raw_extractions:
                    if isinstance(raw, dict):
                        field_hint = raw.get("field_hint", "")
                        type_hint = raw.get("type_hint", "")
                        # Look for industry-related extractions
                        if "industry" in field_hint.lower() or type_hint == "industry":
                            raw_user_term = raw.get("term")
                            logger.info(f"[{thread_id}] Found raw industry term from raw_extractions: '{raw_user_term}'")
                            break

            # Also check normalization_metadata for raw_input (fallback)
            if not raw_user_term:
                normalization_metadata = state.get("normalization_metadata", {})
                field_results = normalization_metadata.get("field_results", {})
                industry_result = field_results.get("target_industry", {})
                if isinstance(industry_result, dict):
                    raw_user_term = industry_result.get("raw_input")
                    if raw_user_term:
                        logger.info(f"[{thread_id}] Found raw industry term from normalization_metadata: '{raw_user_term}'")

            if raw_user_term:
                logger.info(f"[{thread_id}] 🎯 Intent-aware search: raw_user_term='{raw_user_term}', canonical='{industry}'")
            else:
                logger.warning(f"[{thread_id}] ⚠️ No raw_user_term found, using canonical industry: '{industry}'")

            # Extract preference filters for LLM prompt constraints
            preference_filters = {
                "visa_sponsorship": filters.get("visa_sponsorship"),
                "min_salary": filters.get("min_salary"),
                "working_language": filters.get("working_language")
            }

            llm_companies = await _llm_generate_companies(
                industry=industry,
                location=location_for_llm,
                company_type=company_type_param,
                limit=needed_count,
                exclusions=combined_exclusions,
                user_profile=user_profile,
                context_change_info=context_change_info,
                ontology_cities=ontology_cities,
                thread_id=thread_id,
                raw_user_term=raw_user_term,  # Pass raw term for intent-aware search
                preference_filters=preference_filters  # NEW (2024-12-04): Pass visa/salary/language preferences
            )
            
            if llm_companies:
                llm_companies = _apply_exclusions(llm_companies, combined_exclusions, thread_id)
                
                if company_type_param:
                    llm_companies = _filter_companies_by_type(llm_companies, company_type_param, thread_id)
                
                for llm_company in llm_companies:
                    if not llm_company.get("source"):
                        llm_company["source"] = "llm"
                        logger.debug(f"[{thread_id}] Fixed missing source for LLM company: {llm_company.get('name')}")
                
                combined_companies = db_companies + llm_companies[:needed_count]
                
                db_count = len([c for c in combined_companies if c.get("source") == "db"])
                llm_count = len([c for c in combined_companies if c.get("source") == "llm"])
                logger.info(f"[{thread_id}] Source verification: {db_count} database, {llm_count} llm_generated companies")
                
                search_results["companies"] = combined_companies
                search_results["source"] = "hybrid_db_llm" if db_companies else "llm_fallback"
                
                logger.info(f"✅ [{thread_id}] Combined results: {len(db_companies)} DB + {len(llm_companies)} LLM = {len(combined_companies)} total")
            else:
                search_results["companies"] = db_companies
                search_results["source"] = "supabase_partial"
                logger.warning(f"[{thread_id}] LLM supplementation failed, using {len(db_companies)} database companies only")
        
        except Exception as e:
            error_msg = f"LLM fallback failed: {str(e)}"
            logger.error(f"❌ [{thread_id}] {error_msg}")
            search_results["errors"].append(error_msg)
    else:
        logger.info(f"[{thread_id}] ✅ Using {current_count} database companies (no supplementation needed)")
        search_results["source"] = "supabase"
    
    search_time = time.time() - search_start
    logger.info(f"🏁 [{thread_id}] Total search time: {search_time:.2f}s")
    logger.info(f"🏁 [{thread_id}] Final company count: {len(search_results['companies'])}")
    
    return search_results

# ============================================
# POST-PROCESSING
# ============================================

async def _post_process_search_results(
    results: Dict,
    params: Dict,
    context: Dict,
    thread_id: str
) -> Dict[str, Any]:
    """
    Post-process search results with validation, ranking and limiting

    CENTRALIZED VALIDATION: This is the single point where ALL companies
    (both database and LLM-generated) are validated for website accessibility.
    This ensures consistent quality regardless of source.
    """

    companies = results.get("companies", [])

    logger.info(f"[{thread_id}] Post-processing {len(companies)} companies")

    # STEP 1: Validate company websites (LLM companies only - DB companies are pre-verified)
    # FIX (2024-12-27): Skip validation for DB companies since their websites are already verified
    if settings.company_validation_enabled and companies:
        # Split companies by source
        db_companies = [c for c in companies if c.get('source') == 'db']
        llm_companies = [c for c in companies if c.get('source') != 'db']

        logger.info(f"🔍 [{thread_id}] Website validation: {len(db_companies)} DB (pre-verified), {len(llm_companies)} LLM (need validation)")

        validated_llm_companies = llm_companies
        if llm_companies:
            original_llm_count = len(llm_companies)
            try:
                validated_llm_companies = await validation_service.validate_companies(llm_companies)
                removed_count = original_llm_count - len(validated_llm_companies)

                if removed_count > 0:
                    logger.info(f"🚫 [{thread_id}] Website validation removed {removed_count}/{original_llm_count} LLM companies with invalid/dead websites")

                logger.info(f"✅ [{thread_id}] Website validation complete: {len(validated_llm_companies)}/{original_llm_count} LLM companies have verified websites")
            except Exception as e:
                logger.error(f"❌ [{thread_id}] Website validation failed: {e}, proceeding without validation")

        # Combine DB companies (trusted) with validated LLM companies
        companies = db_companies + validated_llm_companies
        logger.info(f"✅ [{thread_id}] Total companies after validation: {len(db_companies)} DB + {len(validated_llm_companies)} LLM = {len(companies)}")
    else:
        if not settings.company_validation_enabled:
            logger.warning(f"⚠️ [{thread_id}] Website validation is DISABLED - fake/dead companies may pass through")

    logger.info(f"[{thread_id}] After validation: {len(companies)} companies")

    # STEP 1.5: Normalize missing fields (especially for LLM-generated companies)
    # STRUCTURAL FIX (2024-12-14): Ensure consistent data across DB and LLM sources
    for company in companies:
        # Normalize visa_sponsorship - LLM may omit this
        if not company.get("visa_sponsorship"):
            company["visa_sponsorship"] = "unknown"

        # Normalize other commonly missing fields
        if not company.get("remote_work_policy"):
            company["remote_work_policy"] = company.get("work_env_type", "unknown")

        if not company.get("employee_count") and company.get("size"):
            # Try to parse size string to employee_count
            size = company.get("size", "")
            if isinstance(size, str):
                size_lower = size.lower()
                if "startup" in size_lower or "small" in size_lower:
                    company["employee_count"] = 50
                elif "medium" in size_lower:
                    company["employee_count"] = 500
                elif "large" in size_lower or "enterprise" in size_lower:
                    company["employee_count"] = 5000

    logger.info(f"[{thread_id}] Normalized missing fields for {len(companies)} companies")

    # STEP 2: Intent filtering (ChatGPT/Claude-inspired post-retrieval verification)
    # This filters out companies that USE a technology vs PRODUCE it
    # Example: For "semiconductor", filter out Dell (uses chips) but keep Intel (makes chips)
    raw_user_term = params.get("raw_user_term")
    canonical_term = params.get("filters", {}).get("industry", "Unknown")
    if raw_user_term and companies:
        logger.info(f"🎯 [{thread_id}] Starting intent filter for raw_term='{raw_user_term}'")
        pre_filter_count = len(companies)
        pre_filter_names = [c.get("name", "Unknown") for c in companies]

        try:
            companies = await filter_by_intent(
                companies=companies,
                raw_term=raw_user_term,
                llm_client=None,  # Use heuristics only (fast), no LLM calls
                thread_id=thread_id,
                use_llm_verification=False,  # Disable LLM verification for speed
                max_llm_verifications=0
            )

            post_filter_names = {c.get("name", "Unknown") for c in companies}
            filtered_out_names = [n for n in pre_filter_names if n not in post_filter_names]

            filtered_count = pre_filter_count - len(companies)
            if filtered_count > 0:
                logger.info(f"🚫 [{thread_id}] Intent filter removed {filtered_count}/{pre_filter_count} companies that don't match '{raw_user_term}' intent")

            # Calculate concept match rate for telemetry
            match_rate = calculate_concept_match_rate(companies, raw_user_term)
            logger.info(f"📊 [{thread_id}] Intent filter: {len(companies)} companies passed, concept_match_rate={match_rate:.2%}")

            # Track concept accuracy telemetry (for alerting and dashboards)
            metrics_collector.track_concept_accuracy(
                thread_id=thread_id,
                raw_term=raw_user_term,
                canonical_term=canonical_term,
                total_companies=pre_filter_count,
                filtered_companies=len(companies),
                match_rate=match_rate,
                filtered_out_names=filtered_out_names
            )

        except Exception as e:
            logger.error(f"❌ [{thread_id}] Intent filter failed: {e}, proceeding without filtering")
    else:
        if not raw_user_term:
            logger.debug(f"[{thread_id}] Skipping intent filter - no raw_user_term available")

    logger.info(f"[{thread_id}] After intent filter: {len(companies)} companies")

    is_continuation = context.get("is_continuation", False)
    shown_companies_count = len(context.get("shown_companies", []))
    is_exhausted = False
    exhaustion_message = None
    
    if is_continuation and len(companies) == 0:
        is_exhausted = True
        total_shown = shown_companies_count
        if total_shown == 0:
            exhaustion_message = "No companies found matching your criteria."
        elif total_shown < 5:
            exhaustion_message = f"I've shown all {total_shown} companies matching your criteria. Would you like to broaden your search?"
        else:
            exhaustion_message = f"I've shown all {total_shown} companies matching your criteria. Would you like to:\n- Broaden your search criteria?\n- Try different filters?\n- Explore the companies shown in more detail?"
        
        logger.info(f"[{thread_id}] EXHAUSTION DETECTED: No more companies for continuation (shown: {total_shown})")
    
    elif is_continuation and len(companies) < MAX_COMPANIES_PER_SEARCH // 2:
        logger.info(f"[{thread_id}] NEAR EXHAUSTION: Only {len(companies)} new companies found")
    
    if not companies:
        return {
            "success": False,
            "companies": [],
            "total_count": 0,
            "is_exhausted": is_exhausted,
            "exhaustion_message": exhaustion_message,
            "processing_info": {
                "original_count": 0,
                "final_count": 0
            }
        }
    
    companies = _rank_companies(companies, params, context, thread_id)
    companies = companies[:MAX_COMPANIES_PER_SEARCH]
    
    for i, company in enumerate(companies):
        if not company.get("search_context"):
            company["search_context"] = {
                "search_filters": params.get("filters", {}),
                "search_params": params
            }
        
        if not company.get("relevance_score"):
            company["relevance_score"] = 0.9 - (i * 0.05)
    
    # Enhanced processing info with verification transparency
    processing_info = {
        "original_count": len(results.get("companies", [])),
        "final_count": len(companies),
        "source": results.get("source", "unknown"),
        "verification_stats": {
            "companies_checked": len(results.get("companies", [])),
            "companies_validated": len(companies),
            "filters_applied": list(params.get("filters", {}).keys()),
            "job_verification_performed": bool(params.get("role") or params.get("skills")),
            "search_strategy": params.get("search_strategy", "standard"),
            "quality_filters": {
                "min_relevance_applied": bool(params.get("min_relevance_score")),
                "location_verified": bool(params.get("location")),
                "industry_verified": bool(params.get("industry")),
                "skills_matched": bool(params.get("skills"))
            }
        }
    }
    
    logger.info(f"[{thread_id}] Final processed: {len(companies)} companies")

    near_exhaustion_message = None
    if is_continuation and len(companies) < MAX_COMPANIES_PER_SEARCH // 2 and len(companies) > 0:
        total_shown_after = shown_companies_count + len(companies)
        near_exhaustion_message = f"Here are {len(companies)} more companies. Note that we're reaching the end of available matches for your criteria."
        logger.info(f"[{thread_id}] NEAR EXHAUSTION WARNING: Only {len(companies)} new companies, total will be {total_shown_after}")

    return {
        "success": True,
        "companies": companies,
        "total_count": len(companies),
        "is_exhausted": False,
        "exhaustion_message": near_exhaustion_message,
        "processing_info": processing_info,
        "performance_metrics": results.get("performance_metrics", {}),
        "source": results.get("source", "unknown")
    }

def _update_state_with_search_results(
    state: ConversationState,
    results: Dict,
    params: Dict,
    thread_id: str
):
    """Update state with search results including companies and recruiters"""

    companies = results.get("companies", [])
    recruiters = results.get("recruiters", [])

    state["query_results"] = {
        "companies": companies,
        "recruiters": recruiters,  # NEW: Include recruiters from parallel search
        "search_params": params,
        "total_count": len(companies),
        "recruiter_count": len(recruiters),  # NEW: Track recruiter count
        "source": results.get("source", "unknown"),
        "success": results.get("success", False),
        "performance_metrics": results.get("performance_metrics", {}),
        "processing_info": results.get("processing_info", {}),
        "query_override_info": params.get("query_override_info", {})
    }

    logger.info(f"[{thread_id}] 🔧 DEBUG: State updated with {len(companies)} companies, {len(recruiters)} recruiters")
    logger.info(f"[{thread_id}] 🔧 DEBUG: Source: {results.get('source')}")
    logger.info(f"[{thread_id}] 🔧 DEBUG: results dict companies count: {len(results.get('companies', []))}")
    logger.info(f"[{thread_id}] 🔧 DEBUG: search success: {results.get('success', False)}")
    if len(companies) == 0:
        logger.error(f"[{thread_id}] 🚨 CRITICAL: Search results contain 0 companies!")
    if len(recruiters) > 0:
        logger.info(f"[{thread_id}] ✅ Recruiters included in state: {[r.get('name', 'Unknown') for r in recruiters[:3]]}")

async def _test_database_connection(thread_id: str) -> Dict[str, Any]:
    """Test database connection and RLS policies"""
    
    logger.info(f"🔍 [{thread_id}] Testing database connection")
    
    database_status = {
        "available": False,
        "client_initialized": False,
        "companies_table_accessible": False,
        "rls_policies_working": False,
        "errors": []
    }
    
    supabase_client, client_error = get_supabase_client()
    
    if not supabase_client:
        database_status["errors"].append(f"Client initialization failed: {client_error}")
        logger.error(f"❌ [{thread_id}] Database client not available")
        return database_status
    
    database_status["client_initialized"] = True
    
    try:
        test_query = supabase_client.table("companies").select("name").limit(1)
        result = test_query.execute()
        
        if result.data is not None:
            database_status["companies_table_accessible"] = True
            database_status["rls_policies_working"] = True
            database_status["available"] = True
            logger.info(f"✅ [{thread_id}] Database accessible")
        
    except Exception as e:
        database_status["errors"].append(str(e))
        logger.error(f"❌ [{thread_id}] Database test failed: {e}")
    
    return database_status

def _log_search_context(context: Dict[str, Any], thread_id: str):
    """Log search context"""
    
    logger.info(f"[{thread_id}] SEARCH CONTEXT:")
    logger.info(f"  Intent: {context['intent']}")
    logger.info(f"  Industry: {context.get('target_industry', 'None')}")
    logger.info(f"  Location: {context.get('location', 'None')}")
    logger.info(f"  Is Continuation: {context['is_continuation']}")
    logger.info(f"  Shown Companies: {len(context.get('shown_companies', []))}")

def _log_search_completion(results: Dict, search_time: float, thread_id: str):
    """Log search completion"""
    
    logger.info(f"\n{'='*60}")
    logger.info(f"SEARCH COMPLETION SUMMARY")
    logger.info(f"Thread ID: {thread_id}")
    logger.info(f"Success: {results.get('success', False)}")
    logger.info(f"Companies Found: {results.get('total_count', 0)}")
    logger.info(f"Total Time: {search_time:.3f}s")
    logger.info(f"Source: {results.get('source', 'unknown')}")
    logger.info(f"{'='*60}\n")

# ============================================
# RECRUITER SEARCH HELPER FUNCTIONS
# ============================================

def _extract_industries_for_recruiter_search(
    search_context: Dict[str, Any],
    state: ConversationState,
    thread_id: str
) -> List[str]:
    """
    Extract industries from search context for recruiter matching.

    Uses normalized terms PLUS their synonyms from ontology to maximize recruiter matches.
    Example: "Financial Technology" has synonyms ["fintech", "finance"] in ontology
    Recruiters table has "Fintech" so including synonyms ensures matches.

    Args:
        search_context: The gathered search context
        state: Full conversation state
        thread_id: Thread ID for logging

    Returns:
        List of industries to use for recruiter search (normalized + synonyms)
    """
    industries = []
    industries_lower = set()  # Track lowercase versions to avoid duplicates

    def add_industry(term: str, source: str):
        """Add industry term if not already present (case-insensitive dedup)"""
        if term and term.lower() not in industries_lower:
            industries.append(term)
            industries_lower.add(term.lower())
            logger.info(f"[{thread_id}] 📌 Recruiter search - {source}: {term}")

    # Get normalized fields and normalization metadata from state
    normalized = state.get("normalized_fields", {})
    normalization_metadata = state.get("normalization_metadata", {})

    # 1. Normalized industry (ontology term, e.g., "Financial Technology")
    normalized_industry = normalized.get("target_industry")
    if normalized_industry:
        add_industry(normalized_industry, "normalized")

    # 2. Get synonyms from normalization metadata (ontology provides these)
    # This is the KEY: ontology stores synonyms like ["fintech", "finance"] for "Financial Technology"
    field_results = normalization_metadata.get("field_results", {})
    industry_result = field_results.get("target_industry", {})
    industry_metadata = industry_result.get("metadata", {})
    synonyms = industry_metadata.get("synonyms", [])

    # DEBUG: Log what we're seeing
    logger.info(f"[{thread_id}] 🔍 SYNONYMS DEBUG: field_results keys={list(field_results.keys())}")
    logger.info(f"[{thread_id}] 🔍 SYNONYMS DEBUG: industry_result={industry_result}")
    logger.info(f"[{thread_id}] 🔍 SYNONYMS DEBUG: synonyms={synonyms}")

    for synonym in synonyms:
        if synonym:
            # Capitalize for better matching (recruiters table has "Fintech" not "fintech")
            capitalized = synonym.title() if " " in synonym else synonym.capitalize()
            add_industry(capitalized, "ontology_synonym")

    # 3. Search context target_industry (may be merged/final value)
    target_industry = search_context.get("target_industry")
    if target_industry:
        add_industry(target_industry, "search_context")

    # 4. Cross-industry enrichments (from profession-to-industry mapping)
    cross_industry = search_context.get("cross_industry_enrichments", {})
    enriched_industries = cross_industry.get("enriched_industries", [])
    for ind in enriched_industries:
        if ind:
            add_industry(ind, "cross_industry")

    # 5. Profile industries as fallback
    profile = state.get("profile", {})
    profile_target = profile.get("target_industry") or profile.get("current_industry")
    if profile_target:
        add_industry(profile_target, "profile")

    logger.info(f"[{thread_id}] 🎯 Final industries for recruiter search: {industries}")
    return industries


# ============================================
# PROFILE-BASED PRIORITY MAPPING (MOVED TO context.py)
# ============================================
# REFACTOR PHASE 8: Priority functions moved to context.py:
# - PRIORITY_TO_COMPANY_FIELD -> context.PRIORITY_TO_COMPANY_FIELD
# - is_high_priority() -> context.is_high_priority()
# - build_priority_context() -> context.build_priority_context()
#
# Imported at line 165-167, used via import (no alias needed).


# ============================================
# MAIN NODE FUNCTION
# ============================================

@track_node_execution("search")
async def search_companies_supabase(state: ConversationState) -> ConversationState:
    """
    REFACTORED: Multi-dimensional search with intelligent company scoring
    - Consolidated dimension scoring (data-driven)
    - Enabled multi-strategy search (exact → fuzzy → semantic)
    - Removed duplicate code
    - Cleaner separation of concerns
    """
    thread_id = state.get("thread_id", "unknown")
    turn = state.get("turn_count", 0)

    # Generate unique request_id for this search session (for tracing)
    request_id = str(uuid.uuid4())[:8]

    logger.info(f"\n{'='*80}")
    logger.info(f"[{request_id}] 🔎 SEARCH_PIPELINE_START thread={thread_id}")
    logger.info(f"REFACTORED SEARCH NODE - MULTI-STRATEGY ENABLED")
    logger.info(f"Thread ID: {thread_id}")
    logger.info(f"Max Companies Per Search: {MAX_COMPANIES_PER_SEARCH}")
    logger.info(f"Features: Multi-strategy search, 14-dimension scoring, application metrics")
    logger.info(f"{'='*80}")
    
    search_start_time = time.time()
    
    try:
        is_valid_before, issues_before = validate_state(state, "search_before", thread_id)
        if not is_valid_before:
            logger.warning(f"[{thread_id}] State validation issues before search: {issues_before}")

        # CRITICAL: Log search ENTRY
        # FIXED: Changed from logger.error to logger.debug (was incorrectly using ERROR level for debug output)
        current_search_search = state.get("conversation_context", {}).get("current_search", {})
        logger.debug(f"🔴 SEARCH ENTRY: current_search = {current_search_search}")

        # 🔍 CRITICAL DIAGNOSTIC: What does search node actually read?
        conversation_context = state.get("conversation_context", {})
        current_search = conversation_context.get("current_search", {})
        extracted_fields = state.get("extracted_fields", {})
        normalized_fields = state.get("normalized_fields", {})

        logger.info(f"🔍 DIAGNOSTIC [{thread_id}] SEARCH READS FROM:")
        logger.info(f"   current_search: {current_search}")
        logger.info(f"   extracted_fields: {extracted_fields}")
        logger.info(f"   normalized_fields: {normalized_fields}")
        logger.info(f"   conversation_context keys: {list(conversation_context.keys())}")

        search_context = _gather_search_context(state)
        _log_search_context(search_context, thread_id)

        # STAGE:PARSE - Log extracted industry and location from search context
        logger.info(f"[{request_id}] STAGE:PARSE industry={search_context.get('target_industry')} location={search_context.get('location')}")

        search_params = _build_search_parameters(search_context, state, thread_id)

        # STAGE:PARAMS - Log the filters built for search
        logger.info(f"[{request_id}] STAGE:PARAMS filters={search_params.get('filters')} strict_industry={search_params.get('strict_industry')}")

        database_status = await _test_database_connection(thread_id)
        
        # =====================================================================
        # PARALLEL SEARCH: Execute company and recruiter searches concurrently
        # This improves performance by running both searches simultaneously
        # =====================================================================

        # Extract industries for recruiter search from search context
        recruiter_industries = _extract_industries_for_recruiter_search(search_context, state, thread_id)

        # Run company search and recruiter search in parallel using asyncio.gather
        company_search_task = _execute_multi_strategy_search_simplified(
            search_params, search_context, thread_id, database_status, state
        )

        recruiter_search_task = search_recruiters(
            industries=recruiter_industries,
            countries=["Netherlands"],  # Default to Netherlands, can be extended
            limit=5
        )

        # Execute both searches in parallel
        search_results, recruiters = await asyncio.gather(
            company_search_task,
            recruiter_search_task,
            return_exceptions=True  # Don't fail if one search fails
        )

        # Handle potential exceptions from parallel execution
        if isinstance(search_results, Exception):
            logger.error(f"[{thread_id}] Company search failed: {search_results}")
            search_results = {"companies": [], "success": False}

        if isinstance(recruiters, Exception):
            logger.error(f"[{thread_id}] Recruiter search failed: {recruiters}")
            recruiters = []

        logger.info(f"[{thread_id}] 🔄 Parallel search complete: {len(search_results.get('companies', []))} companies, {len(recruiters)} recruiters")

        processed_results = await _post_process_search_results(
            search_results, search_params, search_context, thread_id
        )

        # Add recruiters to processed results for state update
        processed_results["recruiters"] = recruiters if recruiters else []

        # =====================================================================
        # STEP 6: TIER A JOB MATCHING - Compute tiers based on actual job matching
        # This is CRITICAL for the constraint strength system to work correctly
        # Job-level MUST constraints are applied here, NOT at company retrieval
        # =====================================================================
        companies_for_tiering = processed_results.get("companies", [])
        if companies_for_tiering:
            try:
                # SIMPLIFIED (2024-12-30): Build query_context from normalized fields
                # constraint_strength REMOVED - using data-aware filtering
                normalized_fields = state.get("normalized_fields", {})
                normalized_keys = state.get("normalized_keys", {})

                # Merge normalized_fields and normalized_keys for query_context
                query_context = {
                    **normalized_fields,
                    **normalized_keys,  # Keys override display names
                }

                logger.info(f"[{thread_id}] 🎯 TIER A MATCHING: Using query_context with {len(query_context)} fields")

                # Get Supabase client for job fetching
                supabase_client, client_error = get_supabase_client()

                if supabase_client:
                    # Compute tiers with actual job matching
                    # NOTE (G2): Shadow mode flag is checked only in core_search_service.py
                    # This workflow node uses Path A directly (no branching here)
                    tiered_companies = await compute_tier_with_job_matching(
                        companies=companies_for_tiering,
                        query_context=query_context,
                        client=supabase_client,
                        thread_id=thread_id
                    )

                    # Validate all companies have tier + reason (AC4 guardrail)
                    validate_tiered_companies(tiered_companies)

                    # Sort by tier (A > B > C) then score
                    sorted_companies = sort_by_tier_then_score(tiered_companies)

                    processed_results["companies"] = sorted_companies

                    # Log tier distribution
                    tier_counts = {"A": 0, "B": 0, "C": 0}
                    for c in sorted_companies:
                        tier = c.get("tier", "C")
                        tier_counts[tier] = tier_counts.get(tier, 0) + 1
                    logger.info(f"[{thread_id}] ✅ TIER DISTRIBUTION: A={tier_counts['A']}, B={tier_counts['B']}, C={tier_counts['C']}")
                else:
                    logger.warning(f"[{thread_id}] ⚠️ Supabase client unavailable for job matching, skipping tiering")

            except Exception as tier_error:
                logger.error(f"[{thread_id}] ❌ Tiering error (non-fatal): {tier_error}")
                # Non-fatal: continue with untiered companies

        # GUARDRAIL: In strict mode, filter out companies that don't match the expected industry
        # Note: original_industry is user-provided (target_industry), not derived
        if search_params.get("strict_industry") and search_params.get("original_industry"):
            original = search_params["original_industry"].lower()
            original_count = len(processed_results.get("companies", []))

            # Synonym sets for common industries (only used in strict mode matching)
            # Prevents accidental exclusion of valid companies with alternate naming
            INDUSTRY_SYNONYMS = {
                "financial technology": {"financial technology", "fintech"},
                "fintech": {"financial technology", "fintech"},
                "artificial intelligence": {"artificial intelligence", "ai", "machine learning", "ml"},
                "healthtech": {"healthtech", "health technology", "healthcare technology"},
            }

            # Get expected tokens for matching
            expected_tokens = INDUSTRY_SYNONYMS.get(original, {original})

            # Filter companies: keep only those matching any expected token
            # PROVENANCE FIX (2024-12-31): Also check description (text search match)
            # Companies found via text search should NOT be excluded just because
            # their industries array doesn't contain the expected term
            def matches_industry(company):
                company_industries = company.get("industries", [])
                if isinstance(company_industries, str):
                    company_industries = [company_industries]
                company_industries_lower = {(ind or "").lower() for ind in company_industries}

                # Check 1: Match in industries array (field match)
                field_match = any(
                    expected in ind_lower
                    for expected in expected_tokens
                    for ind_lower in company_industries_lower
                )
                if field_match:
                    return True

                # Check 2: Match in description (text search match - provenance)
                # This preserves companies found via text search
                description = (company.get("description") or "").lower()
                name = (company.get("name") or "").lower()
                text_match = any(
                    expected in description or expected in name
                    for expected in expected_tokens
                )
                return text_match

            filtered_companies = [c for c in processed_results.get("companies", []) if matches_industry(c)]
            filtered_count = len(filtered_companies)

            if filtered_count < original_count:
                excluded_count = original_count - filtered_count
                logger.warning(f"[{request_id}] ⚠️ GUARDRAIL_FILTER: Removed {excluded_count} companies not matching '{original}'")
                processed_results["companies"] = filtered_companies

                # Update ALL counts used by UI for consistency
                processed_results["total_found"] = filtered_count
                processed_results["companies_count"] = filtered_count
                # Add post-filter count for transparency
                processed_results["post_filter_count"] = filtered_count
                processed_results["pre_filter_count"] = original_count

                # If strategy_results exists, note the filtering
                if "strategy_results" in processed_results:
                    processed_results["strategy_results"]["guardrail_filtered"] = excluded_count

        # STRICT MODE: Add message when returning fewer results
        if search_params.get("strict_industry") and len(processed_results.get("companies", [])) == 0:
            original_industry = search_params.get("original_industry", "your industry")
            processed_results["strict_mode_message"] = (
                f"I couldn't find verified {original_industry} companies in your area. "
                f"Would you like me to: 1) Search a broader location, or 2) Look for related industries?"
            )

        _update_state_with_search_results(
            state, processed_results, search_params, thread_id
        )
        
        search_time = time.time() - search_start_time
        metrics_collector.track_search_success(
            thread_id, 
            processed_results["success"], 
            len(processed_results.get("companies", []))
        )
        
        _log_search_completion(processed_results, search_time, thread_id)
        
        state["search_completed"] = True
        state["workflow_step"] = "search_complete"
        
        logger.info(f"[{thread_id}] ✅ Search validation temporarily disabled - companies should flow through now")

        # STAGE:FINAL - Log final results with industries
        final_companies = processed_results.get("companies", [])
        final_industries = set()
        for c in final_companies:
            inds = c.get("industries", [])
            if isinstance(inds, str):
                inds = [inds]
            final_industries.update(inds)
        logger.info(f"[{request_id}] STAGE:FINAL total={len(final_companies)} industries={final_industries}")

        return state
        
    except Exception as e:
        error_id = error_handler.capture_error(
            e, 
            thread_id=thread_id,
            context={"stage": "search_node"}
        )
        
        logger.error(f"[{thread_id}] Search node error: {error_id}")
        
        state["query_results"] = {
            "companies": [],
            "error": str(e),
            "error_id": error_id,
            "search_params": {},
            "source": "error"
        }

        return state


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

    except Exception as e:
        logger.error(f"[recruiters] Error searching recruiters: {e}")
        return []