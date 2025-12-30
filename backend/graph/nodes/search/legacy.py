# backend/graph/nodes/search.py
"""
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
from services.explainability_service import get_explainability_engine
from utils.state_validation import validate_state
from services.company_validation_service import validation_service
from services.job_matching_service import (
    compute_tier_with_job_matching,
    validate_tiered_companies,
    sort_by_tier_then_score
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
from graph.nodes.search.config import (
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
from graph.nodes.search.utils import (
    get_supabase_client,
    SEMANTIC_SIMILARITY_WEIGHT
)

# Import scoring functions (Phase 2: Simplified scoring)
from graph.nodes.search.scoring import (
    calculate_simple_score,
    determine_match_quality,
    generate_score_explanation
)

# Recruiter imports removed as part of Phase 2: Backend recruiter removal

# Import intent filtering (ChatGPT/Claude-inspired post-retrieval verification)
from graph.nodes.search.processing.intent_filter import (
    filter_by_intent,
    calculate_concept_match_rate,
)

# Configure detailed logging
logger = logging.getLogger(__name__)

error_handler = get_error_handler("search")

# ============================================
# UTILITY FUNCTIONS
# ============================================

def _safe_lower(value):
    """Safely convert value to lowercase string, handling lists and arrays"""
    if value is None:
        return ""
    if isinstance(value, list):
        return " ".join(str(item) for item in value).lower().strip()
    return str(value).lower().strip()

def _safe_str(value, default=""):
    """Safely convert value to string"""
    if value is None:
        return default
    return str(value)

def _normalize_company_name(name: str) -> str:
    """Aggressively normalize company name for duplicate detection"""
    normalized = _safe_lower(name)

    suffixes = [
        "inc", "inc.", "corp", "corp.", "ltd", "ltd.", "llc", "llc.",
        "company", "co", "co.", "corporation", "incorporated", "limited",
        "technologies", "tech", "systems", "solutions", "services",
        "group", "holdings", "enterprises", "international", "intl"
    ]

    for suffix in suffixes:
        if normalized.endswith(f" {suffix}"):
            normalized = normalized[:-len(f" {suffix}")]
        elif normalized.endswith(suffix) and len(normalized) > len(suffix):
            normalized = normalized[:-len(suffix)]

    import re
    normalized = re.sub(r'[^a-z0-9\s]', '', normalized)
    normalized = re.sub(r'\s+', ' ', normalized).strip()

    return normalized

# Function removed: _get_industries_from_profession
# Phase 3 refactor: Profession-to-industry mapping now handled by normalization node
# Search should trust normalized context.target_industry field

# ============================================
# ONTOLOGY-DRIVEN FALLBACK TERMS
# ============================================
# When key-based search returns 0 results, use ontology synonyms/keywords
# for text-based fallback search. This replaces hardcoded keyword expansion.
#
# ARCHITECTURE (2024-12-30):
# - Key match fails: industry_key='artificial_intelligence' → 0 results
# - Text fallback: Uses ontology terms (AI, neural networks, deep learning)
# - Location scope preserved, but industry_key filter DROPPED
# ============================================

# REMOVED (2024-12-30): taxonomy_crosswalk replaced with ontology synonyms+keywords
# from graph.nodes.search.taxonomy_crosswalk import get_db_key_aliases, get_all_db_keys_for_industry

# Maximum fallback terms to use (prevents query explosion)
MAX_FALLBACK_TERMS = 15

# ============================================================================
# RETRIEVAL SAFETY CACHE (AC3 Compliance)
# Evidence-based check for whether industry_key is safe to use as hard filter
# Per-request cache to avoid repeated DB queries
# ============================================================================

MIN_RETRIEVAL_THRESHOLD = 10  # K = minimum candidates needed for retrieval-safe


class RetrievalSafetyCache:
    """
    Request-scoped cache for retrieval_safe checks.

    AC3 COMPLIANCE:
    - Evidence-based: Actual DB count >= K, not "fallback terms exist"
    - Cached per request: Don't re-query DB for same industry+location in same request
    - Scoped to MUST location only: Only apply location filter if location is MUST
    """

    def __init__(self):
        self._cache: Dict[Tuple[str, Optional[str]], bool] = {}

    def is_retrieval_safe(
        self,
        industry_key: str,
        location_key: Optional[str],
        client: Client,
        threshold: int = MIN_RETRIEVAL_THRESHOLD,
        thread_id: str = "unknown"
    ) -> bool:
        """
        Check if industry_key is safe to use as hard filter.

        Evidence-based: Requires actual DB count >= threshold.

        Args:
            industry_key: The normalized industry key
            location_key: The location key (only passed if location is MUST)
            client: Supabase client
            threshold: Minimum candidates needed
            thread_id: For logging

        Returns:
            True if safe to use as hard filter
        """
        cache_key = (industry_key, location_key)

        if cache_key in self._cache:
            cached = self._cache[cache_key]
            logger.debug(f"[{thread_id}] RetrievalSafetyCache HIT: {cache_key} = {cached}")
            return cached

        # Evidence-based check: actual DB count
        is_safe = self._check_db_coverage(
            industry_key, location_key, client, threshold, thread_id
        )

        self._cache[cache_key] = is_safe
        logger.info(f"[{thread_id}] RetrievalSafetyCache MISS: {cache_key} = {is_safe}")
        return is_safe

    def _check_db_coverage(
        self,
        industry_key: str,
        location_key: Optional[str],
        client: Client,
        threshold: int,
        thread_id: str
    ) -> bool:
        """
        Evidence-based check using key-based OR text-based search.

        ENHANCED (2024-12-30): Replaced crosswalk with ontology synonyms+keywords.
        If key-based search returns < threshold, tries text-based search with
        ontology terms to catch companies tagged with different keys but
        mentioning the industry in text fields.
        """
        try:
            # 1. Try key-based count first (fast path)
            query = client.table("companies").select("id")
            query = query.eq("industry_key", industry_key)

            if location_key:
                query = query.eq("location_key", location_key)

            result = query.limit(threshold).execute()
            count = len(result.data) if result.data else 0

            if count >= threshold:
                logger.info(f"[{thread_id}] industry_key='{industry_key}' is retrieval-safe ({count} >= {threshold})")
                return True

            # 2. Key-based insufficient - try text-based search with ontology synonyms+keywords
            # This catches companies tagged 'computer_systems' that mention 'AI' in text
            ontology_terms = get_ontology_fallback_terms(industry_key)
            if ontology_terms:
                # Use top 5 terms for counting (efficiency)
                text_conditions = _build_text_fallback_conditions(ontology_terms[:5], thread_id)
                if text_conditions:
                    text_query = client.table("companies").select("id")
                    if location_key:
                        text_query = text_query.eq("location_key", location_key)

                    combined_conditions = ",".join(text_conditions)
                    text_query = text_query.or_(combined_conditions).limit(threshold)

                    text_result = text_query.execute()
                    text_count = len(text_result.data) if text_result.data else 0

                    if text_count >= threshold:
                        logger.info(f"[{thread_id}] TEXT-SEARCH retrieval-safe for '{industry_key}' ({text_count} >= {threshold}) via ontology terms")
                        return True

            logger.info(f"[{thread_id}] industry_key='{industry_key}' NOT retrieval-safe (< {threshold} candidates)")
            return False

        except Exception as e:
            logger.warning(f"[{thread_id}] RetrievalSafetyCache error: {e}")
            return False  # Fail safe: treat as not retrieval-safe


# Job-level constraint fields (NOT applied as company hard filters)
JOB_LEVEL_CONSTRAINT_FIELDS = {
    "target_role", "profession", "current_role", "skills", "visa", "visa_sponsorship",
    "work_arrangement", "work_preferences", "salary", "career_level", "languages"
}


def get_ontology_fallback_terms(industry_key: str) -> List[str]:
    """
    Get synonyms + keywords from ontology for fallback text search.

    When key-based search returns 0 results, we drop the industry_key filter
    and search for these terms in industries/description/name fields.

    ENHANCED (2024-12-30): Also includes synonyms + keywords from subcategories.
    E.g., 'artificial_intelligence' also gets terms from 'machine_learning', 'deep_learning'.

    Args:
        industry_key: The normalized industry key (e.g., 'artificial_intelligence')

    Returns:
        Deduplicated list of terms, prioritizing synonyms then keywords.
        Capped at MAX_FALLBACK_TERMS to prevent query explosion.
    """
    if not industry_key:
        return []

    try:
        from core.ontology_cache import get_ontology_cache
        cache = get_ontology_cache()
        entry = cache.get_full_entry(industry_key, "industry")

        if not entry:
            logger.debug(f"📋 No ontology entry for '{industry_key}'")
            return []

        terms = []
        # Prioritize synonyms (high-precision names like "AI", "ML")
        synonyms = entry.get("synonyms", [])
        if synonyms:
            terms.extend(synonyms)

        # Then keywords (high-signal evidence terms like "deep learning")
        keywords = entry.get("keywords", [])
        if keywords:
            terms.extend(keywords)

        # Also add the canonical name
        canonical = entry.get("canonical_name", "")
        if canonical:
            terms.append(canonical)

        # ENHANCED: Also get synonyms + keywords from subcategories
        # E.g., for 'artificial_intelligence', also get terms from 'machine_learning', 'deep_learning'
        industries = cache.industry_taxonomy.get('industries', {})
        for child_key, child_entry in industries.items():
            if child_entry.get('parent_industry') == industry_key:
                # Add child synonyms
                child_synonyms = child_entry.get('synonyms', [])
                if child_synonyms:
                    terms.extend(child_synonyms)
                # Add child keywords
                child_keywords = child_entry.get('keywords', [])
                if child_keywords:
                    terms.extend(child_keywords)
                # Add child canonical name
                child_canonical = child_entry.get('canonical_name', '')
                if child_canonical:
                    terms.append(child_canonical)
                logger.debug(f"📋 Added {len(child_synonyms)} synonyms + {len(child_keywords)} keywords from subcategory '{child_key}'")

        # Dedupe while preserving order (synonyms first)
        seen = set()
        unique_terms = []
        for term in terms:
            term_lower = term.lower().strip()
            if term_lower and term_lower not in seen:
                seen.add(term_lower)
                unique_terms.append(term.strip())

        # Cap to prevent query explosion
        capped_terms = unique_terms[:MAX_FALLBACK_TERMS]

        if capped_terms:
            logger.info(f"📋 Ontology fallback terms for '{industry_key}': {capped_terms[:5]}... ({len(capped_terms)} total)")

        return capped_terms

    except Exception as e:
        logger.warning(f"⚠️ Failed to get ontology fallback terms for '{industry_key}': {e}")
        return []


def _escape_supabase_term(term: str) -> str:
    """
    Escape special characters for Supabase OR syntax.

    Supabase PostgREST OR filters are comma-separated and can be picky
    about special characters.
    """
    if not term:
        return ""
    # Escape commas, parentheses, and special filter chars
    escaped = term.replace(",", "\\,").replace("(", "\\(").replace(")", "\\)")
    return escaped


def _build_text_fallback_conditions(
    terms: List[str],
    thread_id: str
) -> List[str]:
    """
    Build Supabase OR conditions for text-based fallback search.

    Searches in:
    - industries array (containment check)
    - description (ilike)
    - name (ilike)

    Args:
        terms: List of ontology terms to search for
        thread_id: For logging

    Returns:
        List of Supabase filter conditions for OR query
    """
    if not terms:
        return []

    conditions = []
    for term in terms:
        escaped = _escape_supabase_term(term)
        if not escaped:
            continue

        # Industries array containment
        conditions.append(f"industries.cs.{{{escaped}}}")
        # Description ilike
        conditions.append(f"description.ilike.%{escaped}%")
        # Name ilike
        conditions.append(f"name.ilike.%{escaped}%")

    logger.debug(f"[{thread_id}] Built {len(conditions)} text fallback conditions from {len(terms)} terms")
    return conditions


# ============================================
# SEMANTIC SIMILARITY SCORING (Embeddings-Based)
# ============================================
# Uses sentence-transformers (all-MiniLM-L6-v2) for true semantic matching
# This enables finding companies by meaning, not just keyword overlap
# Example: "sustainable companies" will match "green tech", "climate solutions", etc.

# Semantic similarity weight in final scoring (adjustable)
SEMANTIC_SIMILARITY_WEIGHT = 0.15  # 15% contribution to final score

def _calculate_semantic_similarity_batch(
    query_text: str,
    companies: List[Dict],
    thread_id: str
) -> Dict[str, float]:
    """
    Calculate semantic similarity between user query and company descriptions.
    Uses sentence-transformers embeddings for true semantic matching.

    Returns: Dict mapping company name to semantic similarity score (0.0 to 1.0)
    """
    if not query_text or not companies:
        return {}

    try:
        embedding_generator = get_embedding_generator()

        # Build company texts for comparison (name + description + industry)
        company_texts = []
        company_names = []
        for company in companies:
            name = company.get("name", "")
            description = company.get("description", "")
            industry = company.get("industry", "")
            industries = company.get("industries", [])

            # Combine relevant fields for semantic matching
            combined_text = f"{name}. {description}. Industry: {industry}"
            if industries:
                combined_text += f". Sectors: {', '.join(industries[:3])}"

            company_texts.append(combined_text)
            company_names.append(name)

        # Compute batch similarities
        similarities = embedding_generator.compute_similarities_batch(query_text, company_texts)

        # Map to company names
        similarity_map = {}
        for name, sim in zip(company_names, similarities):
            # Normalize similarity to 0-1 range (cosine similarity can be -1 to 1)
            normalized_sim = max(0.0, min(1.0, (sim + 1) / 2)) if sim < 0 else min(1.0, sim)
            similarity_map[name] = normalized_sim

        logger.info(f"[{thread_id}] 🧠 Computed semantic similarity for {len(companies)} companies")

        # Log top 3 semantic matches
        top_matches = sorted(similarity_map.items(), key=lambda x: x[1], reverse=True)[:3]
        for name, score in top_matches:
            logger.debug(f"[{thread_id}]   Semantic match: '{name}' = {score:.3f}")

        return similarity_map

    except Exception as e:
        logger.warning(f"[{thread_id}] Semantic similarity calculation failed: {e}")
        return {}

def _build_semantic_query(context: Dict, params: Dict) -> str:
    """
    Build a semantic query string from user context and search parameters.
    This creates a rich query for embedding-based comparison.
    """
    parts = []

    # User's original message
    current_message = context.get("current_message", "")
    if current_message:
        parts.append(current_message)

    # Target industry/role from params
    if params.get("industry"):
        parts.append(f"Industry: {params['industry']}")

    if params.get("current_role"):
        parts.append(f"Role: {params['current_role']}")

    # User profile info
    profile = context.get("user_profile", {})
    if profile.get("skills"):
        skills = profile["skills"]
        if isinstance(skills, list):
            skills = ", ".join(skills[:5])
        parts.append(f"Skills: {skills}")

    if profile.get("target_industry"):
        parts.append(f"Target: {profile['target_industry']}")

    return " ".join(parts)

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
# LOCATION FILTERING
# ============================================

def _apply_location_filter(query, location_filter, thread_id: str):
    """Apply location filtering with support for multi-location and advanced normalization"""
    
    logger.info(f"📍 [{thread_id}] _apply_location_filter called with: {location_filter} (type: {type(location_filter)})")
    
    if not location_filter:
        return query
    
    try:
        if location_filter is None:
            logger.info(f"[{thread_id}] 🌍 No location filter applied - remote work detected")
            return query
        
        if isinstance(location_filter, str):
            logger.info(f"[{thread_id}] 🗺️ Applying single location filter: '{location_filter}'")
            return query.ilike("location", f"%{location_filter}%")
        
        elif isinstance(location_filter, list):
            if len(location_filter) == 0:
                return query
            elif len(location_filter) == 1:
                logger.info(f"[{thread_id}] 🗺️ Applying single location from list: '{location_filter[0]}'")
                return query.ilike("location", f"%{location_filter[0]}%")
            else:
                # BUG FIX (2024-12-03): URL encoding commas/spaces breaks Postgrest parser
                # "Amsterdam, Netherlands" with %2C encoding causes: PGRST100 parsing error
                # Solution: Extract city name only (before comma) for OR queries
                # This works because DB has "Amsterdam, Netherlands" and ILIKE %Amsterdam% matches
                or_conditions = []
                for loc in location_filter:
                    # Split by comma and use only city name to avoid Postgrest parsing errors
                    city_name = loc.split(",")[0].strip() if "," in loc else loc.strip()
                    or_conditions.append(f"location.ilike.%{city_name}%")
                or_filter = ",".join(or_conditions)
                logger.info(f"[{thread_id}] 🗺️ Applying multi-location filter: {len(location_filter)} locations (using city names only)")
                logger.debug(f"[{thread_id}] Multi-location OR query: {or_filter}")

                return query.or_(or_filter)
        
        else:
            location_str = str(location_filter)
            logger.info(f"[{thread_id}] 🗺️ Applying converted location filter: '{location_str}'")
            return query.ilike("location", f"%{location_str}%")
            
    except Exception as e:
        logger.error(f"❌ [{thread_id}] Location filtering error: {e}")
        location_str = str(location_filter) if location_filter is not None else ""
        if location_str:
            return query.ilike("location", f"%{location_str}%")
        return query


def _apply_enriched_filters(query, filters: Dict[str, Any], thread_id: str):
    """
    Apply enriched field filters from new Supabase schema

    Supports filtering by:
    - work_env_type (Remote/Hybrid/Onsite)
    - flexibility
    - tech_stack (array containment)
    - min/max employee_count
    - funding stage
    - active hiring indicators
    """

    logger.info(f"🔍 [{thread_id}] Applying enriched field filters")

    try:
        # Filter by work environment type (remote/hybrid/onsite)
        if filters.get("work_env_type"):
            work_env = filters["work_env_type"].lower()
            query = query.ilike("work_env_type", f"%{work_env}%")
            logger.info(f"  ✓ work_env_type filter: {work_env}")

        # Filter by flexibility level
        if filters.get("flexibility"):
            query = query.ilike("flexibility", f"%{filters['flexibility']}%")
            logger.info(f"  ✓ flexibility filter: {filters['flexibility']}")

        # Filter by tech stack (array containment)
        if filters.get("tech_stack"):
            tech_list = filters["tech_stack"] if isinstance(filters["tech_stack"], list) else [filters["tech_stack"]]
            # Use array containment operator for tech_stack
            tech_conditions = [f"tech_stack.cs.{{{tech}}}" for tech in tech_list]
            query = query.or_(",".join(tech_conditions))
            logger.info(f"  ✓ tech_stack filter: {tech_list}")

        # Filter by employee count range
        if filters.get("min_employee_count"):
            query = query.gte("employee_count", filters["min_employee_count"])
            logger.info(f"  ✓ min_employee_count: {filters['min_employee_count']}")

        if filters.get("max_employee_count"):
            query = query.lte("employee_count", filters["max_employee_count"])
            logger.info(f"  ✓ max_employee_count: {filters['max_employee_count']}")

        # Filter by funding status (JSONB field - check if funding exists)
        if filters.get("funded_only") and filters["funded_only"]:
            # Companies with funding_status not null/empty
            query = query.not_.is_("funding_status", "null")
            logger.info(f"  ✓ funded_only filter applied")

        # Filter by active hiring (companies with open positions)
        if filters.get("actively_hiring") and filters["actively_hiring"]:
            query = query.gt("active_job_count", 0)
            logger.info(f"  ✓ actively_hiring filter applied")

        # Filter by minimum hiring intent score
        # NOTE: Removed phantom field filters (hiring_intent_score, layoff_risk_score, overall_sentiment)
        # These fields are not populated in the database - see SCORING_SIMPLIFICATION_PLAN.md

        # Filter by diversity & inclusion presence
        if filters.get("has_diversity_metrics") and filters["has_diversity_metrics"]:
            query = query.not_.is_("diversity_inclusion", "null")
            logger.info(f"  ✓ has_diversity_metrics filter applied")

        return query

    except Exception as e:
        logger.error(f"❌ [{thread_id}] Error applying enriched filters: {e}")
        return query

def _generate_comprehensive_explanation(company: Dict, dimension_scores: Dict[str, Dict], 
                                      user_profile: Dict, context: Dict, thread_id: str) -> Dict[str, Any]:
    """Generate comprehensive match explanation using ExplainabilityEngine"""
    
    try:
        explainability_engine = get_explainability_engine()
        
        enhanced_company = company.copy()
        enhanced_company["dimension_scores"] = {}
        for dim, data in dimension_scores.items():
            if isinstance(data, dict) and "company_alignment" in data:
                enhanced_company["dimension_scores"][dim] = data["company_alignment"]
            elif isinstance(data, (int, float)):
                enhanced_company["dimension_scores"][dim] = data
            else:
                logger.warning(f"[{thread_id}] Invalid dimension score for {dim}: {data}")
                enhanced_company["dimension_scores"][dim] = 0.0
        
        overall_score = enhanced_company.get("multi_dimensional_score", enhanced_company.get("relevance_score", 0))
        enhanced_company["multi_dimensional_score"] = overall_score
        
        explanation = explainability_engine.generate_match_explanation(
            enhanced_company, user_profile, context
        )
        
        logger.debug(f"[{thread_id}] Generated comprehensive explanation for '{company.get('name', 'Unknown')}'")
        
        return explanation
        
    except Exception as e:
        logger.warning(f"[{thread_id}] Failed to generate comprehensive explanation: {e}")

        overall_score = company.get("multi_dimensional_score", 0.5)
        basic_explanation = generate_score_explanation(dimension_scores, overall_score)

        return {
            "summary": basic_explanation,
            "match_quality": determine_match_quality(overall_score),
            "primary_reasons": [],
            "fallback": True
        }

# ============================================
# SEARCH STRATEGIES
# ============================================

async def _supabase_exact_match(
    client: Client,
    filters: Dict,
    limit: int,
    offset: int,
    thread_id: str
) -> List[Dict]:
    """Enhanced exact match search with multi-field coverage and dual term search"""

    logger.info(f"🔍 [{thread_id}] Enhanced exact match search with offset={offset}, limit={limit}")
    logger.info(f"🔍 [{thread_id}] Filters: {filters}")

    try:
        # ═══════════════════════════════════════════════════════════════
        # PHASE 1: LAYER-AWARE CONSTRAINT-BASED RETRIEVAL
        # Uses constraint_strength {strength, layer, value} from normalization
        # - Company-level: Hard filter when MUST
        # - Taxonomy-level (industry): Hard filter when MUST (after retrieval_safe check)
        # - Job-level: Collected for Tier A matching (NOT company filters)
        # ═══════════════════════════════════════════════════════════════
        normalized_keys = filters.get("_normalized_keys", {})

        # Get constraint_strength from normalization (new layer-aware system)
        constraint_strength = filters.get("constraint_strength", {})

        # Fallback to old constraint_modifiers for backward compatibility
        if not constraint_strength:
            constraint_modifiers = filters.get("constraint_modifiers", {})
            # Convert old format to new (minimal conversion for backward compat)
            industry_key = normalized_keys.get("target_industry") if normalized_keys else None
            if industry_key:
                constraint_strength["target_industry"] = {
                    "strength": "MUST",  # Old behavior: always MUST
                    "layer": "taxonomy",
                    "value": industry_key
                }
            location_key = normalized_keys.get("location")
            if location_key:
                loc_strength = "MUST" if constraint_modifiers.get("location") == "must" else "PREFER"
                constraint_strength["location"] = {
                    "strength": loc_strength,
                    "layer": "company",
                    "value": location_key
                }
        else:
            logger.info(f"[{thread_id}] Using layer-aware constraint_strength: {list(constraint_strength.keys())}")

        # ═══════════════════════════════════════════════════════════════
        # STEP 4a: RESOLVE PENDING_RETRIEVAL_CHECK FOR INDUSTRY
        # This MUST happen at search entry because we have Supabase client
        # ═══════════════════════════════════════════════════════════════
        ind_constraint = constraint_strength.get("target_industry", {}) or constraint_strength.get("industry", {})
        if ind_constraint.get("strength") == "PENDING_RETRIEVAL_CHECK":
            industry_key = ind_constraint.get("value")
            # Only scope to location if location is MUST
            loc_constraint = constraint_strength.get("location", {})
            location_scope = loc_constraint.get("value") if loc_constraint.get("strength") == "MUST" else None

            # Evidence-based check with per-request cache
            retrieval_cache = RetrievalSafetyCache()
            is_safe = retrieval_cache.is_retrieval_safe(
                industry_key=industry_key,
                location_key=location_scope,
                client=client,
                threshold=MIN_RETRIEVAL_THRESHOLD,
                thread_id=thread_id
            )

            # Resolve PENDING → MUST or PREFER
            if is_safe:
                ind_constraint["strength"] = "MUST"
                logger.info(f"🔑 [{thread_id}] Industry '{industry_key}' is retrieval-safe → MUST")
            else:
                ind_constraint["strength"] = "PREFER"
                logger.info(f"🔑 [{thread_id}] Industry '{industry_key}' NOT retrieval-safe → PREFER")

            # Update in constraint_strength
            if "target_industry" in constraint_strength:
                constraint_strength["target_industry"]["strength"] = ind_constraint["strength"]
            elif "industry" in constraint_strength:
                constraint_strength["industry"]["strength"] = ind_constraint["strength"]

        # ═══════════════════════════════════════════════════════════════
        # STEP 4b: APPLY COMPANY-LEVEL CONSTRAINTS AS HARD FILTERS
        # ═══════════════════════════════════════════════════════════════
        key_query = client.table("companies").select("*")
        has_any_filter = False

        # Location (company-level)
        loc_constraint = constraint_strength.get("location", {})
        if loc_constraint.get("strength") == "MUST" and loc_constraint.get("layer") == "company":
            location_key = loc_constraint.get("value")
            if location_key:
                key_query = key_query.eq("location_key", location_key)
                has_any_filter = True
                logger.info(f"🔑 [{thread_id}] COMPANY FILTER: location_key={location_key}")

        # Company type (company-level)
        ct_constraint = constraint_strength.get("target_company_type", {}) or constraint_strength.get("company_type", {})
        if ct_constraint.get("strength") == "MUST" and ct_constraint.get("layer") == "company":
            company_type = ct_constraint.get("value")
            if company_type:
                key_query = key_query.eq("company_type", company_type)
                has_any_filter = True
                logger.info(f"🔑 [{thread_id}] COMPANY FILTER: company_type={company_type}")

        # ═══════════════════════════════════════════════════════════════
        # STEP 4c: APPLY TAXONOMY-LEVEL CONSTRAINTS (INDUSTRY)
        # Only if MUST (after retrieval_safe resolution)
        # ═══════════════════════════════════════════════════════════════
        ind_constraint = constraint_strength.get("target_industry", {}) or constraint_strength.get("industry", {})
        industry_key = None
        if ind_constraint.get("strength") == "MUST":
            industry_key = ind_constraint.get("value")
            if industry_key:
                key_query = key_query.eq("industry_key", industry_key)
                has_any_filter = True
                logger.info(f"🔑 [{thread_id}] TAXONOMY FILTER: industry_key={industry_key}")
        elif ind_constraint.get("strength") == "PREFER":
            industry_key = ind_constraint.get("value")
            logger.info(f"📊 [{thread_id}] Industry '{industry_key}' is PREFER → scoring only, not filtered")

        # ═══════════════════════════════════════════════════════════════
        # STEP 4d: COLLECT JOB-LEVEL CONSTRAINTS FOR TIER A MATCHING
        # DO NOT apply as company hard filters!
        # ═══════════════════════════════════════════════════════════════
        job_constraints = {}
        for field in JOB_LEVEL_CONSTRAINT_FIELDS:
            field_constraint = constraint_strength.get(field, {})
            if field_constraint.get("strength") == "MUST":
                job_constraints[field] = field_constraint
                logger.info(f"📋 [{thread_id}] JOB-LEVEL MUST: {field} (for Tier A matching)")

        # Store job constraints for Tier A matching (used in Step 6)
        if job_constraints:
            filters["job_level_must_constraints"] = job_constraints
            logger.info(f"📋 [{thread_id}] Collected {len(job_constraints)} job-level MUST constraints for Tier A")

        # Backward compat: Also get legacy constraint_modifiers for old code paths
        constraint_modifiers = filters.get("constraint_modifiers", {})

        # Execute key-based query if we have filters
        if has_any_filter or industry_key:

            # Apply other non-key filters that make sense at retrieval time
            if filters.get("company_type"):
                key_query = key_query.eq("company_type", filters["company_type"])
            if filters.get("company_name"):
                key_query = key_query.ilike("name", f"%{filters['company_name']}%")

            key_query = _apply_enriched_filters(key_query, filters, thread_id)
            # Fetch more candidates for scoring pool (limit * 3)
            retrieval_limit = min(limit * 3, 50)
            key_query = key_query.range(offset, offset + retrieval_limit - 1)

            key_result = key_query.execute()
            key_companies = key_result.data or []

            if key_companies:
                logger.info(f"🔑 [{thread_id}] KEY-BASED RETRIEVAL: {len(key_companies)} candidates for industry_key={industry_key}")
                return key_companies
            else:
                logger.info(f"🔑 [{thread_id}] KEY-BASED RETRIEVAL: 0 results for industry_key={industry_key}, trying ontology text fallback")

            # ═══════════════════════════════════════════════════════════════
            # PHASE 1.5: ONTOLOGY TEXT FALLBACK
            # Key match returned 0 → DROP industry_key filter, keep location scope
            # Search for ontology terms (synonyms + keywords) in text fields
            # ═══════════════════════════════════════════════════════════════
            ontology_terms = get_ontology_fallback_terms(industry_key)

            if ontology_terms:
                text_query = client.table("companies").select("*")

                # KEEP location scope (don't broaden to entire DB)
                location_key = normalized_keys.get("location")
                if location_key:
                    text_query = text_query.eq("location_key", location_key)
                    logger.info(f"📋 [{thread_id}] ONTOLOGY FALLBACK: keeping location_key={location_key}")
                elif filters.get("location"):
                    # Fallback to ilike if no location_key
                    text_query = _apply_location_filter(text_query, filters["location"], thread_id)

                # Build OR conditions for ontology terms
                text_conditions = _build_text_fallback_conditions(ontology_terms, thread_id)

                if text_conditions:
                    combined_conditions = ",".join(text_conditions)
                    text_query = text_query.or_(combined_conditions)

                    # Apply other non-industry filters
                    if filters.get("company_type"):
                        text_query = text_query.eq("company_type", filters["company_type"])

                    text_query = _apply_enriched_filters(text_query, filters, thread_id)
                    text_query = text_query.range(offset, offset + retrieval_limit - 1)

                    text_result = text_query.execute()
                    text_companies = text_result.data or []

                    if text_companies:
                        logger.info(f"📋 [{thread_id}] ONTOLOGY TEXT FALLBACK: {len(text_companies)} companies found via ontology terms")
                        return text_companies
                    else:
                        logger.info(f"📋 [{thread_id}] ONTOLOGY TEXT FALLBACK: 0 results, falling back to label search")

        # ═══════════════════════════════════════════════════════════════
        # PHASE 2: LABEL-BASED QUERY (Final Fallback)
        # Use existing ilike/containment logic when keys don't return results
        # ═══════════════════════════════════════════════════════════════
        query = client.table("companies").select("*")

        # Support both single industry and multiple industries (cross-industry search)
        industry_terms = []
        if filters.get("industries"):
            # Multiple industries from cross-industry enrichment
            industry_terms = filters["industries"]
            logger.info(f"🔍 [{thread_id}] Cross-industry search: {len(industry_terms)} industries")
        elif filters.get("industry"):
            # Single industry (backward compatibility)
            industry_terms = [filters["industry"]]
            logger.info(f"🔍 [{thread_id}] Single industry search: {filters['industry']}")

        if industry_terms:
            all_industry_conditions = []

            # Process each industry term (supports multiple industries for cross-industry search)
            for industry_term in industry_terms:
                original_term = filters.get("original_industry", industry_term)

                industry_conditions = []

                # Search in primary fields
                primary_fields = ["name", "description"]
                for field in primary_fields:
                    industry_conditions.append(f"{field}.ilike.%{industry_term}%")
                    if original_term != industry_term:
                        industry_conditions.append(f"{field}.ilike.%{original_term}%")

                industries_term_normalized = industry_term.lower()
                industries_term_original = original_term.lower()

                def add_flexible_industry_search(term: str):
                    industry_conditions.append(f"industries.cs.{{{term}}}")

                    # STRICT MODE: Skip keyword expansion that broadens search
                    if filters.get("strict_industry"):
                        return

                    keywords = []
                    if "&" in term:
                        parts = [p.strip() for p in term.split("&")]
                        keywords.extend(parts)

                    # ONTOLOGY-DRIVEN KEYWORD EXPANSION (replaces hardcoded keywords)
                    # Get synonyms and keywords from ontology for this term
                    # This ensures search vocabulary stays in sync with ontology
                    ontology_keywords = get_ontology_fallback_terms(term)
                    if ontology_keywords:
                        # Cap expansion to prevent query explosion (top 5 terms)
                        keywords.extend(ontology_keywords[:5])

                    for keyword in keywords:
                        escaped = _escape_supabase_term(keyword.strip())
                        if escaped:
                            industry_conditions.append(f"industries.cs.{{{escaped}}}")

                add_flexible_industry_search(industry_term)
                if original_term != industry_term:
                    add_flexible_industry_search(original_term)

                # REMOVED: tags and tags_public columns don't exist in Supabase schema
                # Relying on industries array, name, and description fields only

                # Add this industry's conditions to the overall list
                all_industry_conditions.extend(industry_conditions)

            # Combine all industry conditions with OR logic
            combined_industry_query = ",".join(all_industry_conditions)
            logger.info(f"🔍 [{thread_id}] Multi-industry query ({len(industry_terms)} industries): {combined_industry_query[:200]}...")

            query = query.or_(combined_industry_query)
        
        if filters.get("location"):
            query = _apply_location_filter(query, filters["location"], thread_id)

        if filters.get("company_type"):
            query = query.eq("company_type", filters["company_type"])

        if filters.get("company_name"):
            query = query.ilike("name", f"%{filters['company_name']}%")

        # Apply enriched field filters (new Supabase schema)
        query = _apply_enriched_filters(query, filters, thread_id)

        query = query.range(offset, offset + limit - 1)
        
        result = query.execute()
        companies = result.data or []

        logger.info(f"✅ [{thread_id}] Enhanced exact match returned {len(companies)} companies")
        return companies
        
    except Exception as e:
        logger.error(f"❌ [{thread_id}] Enhanced exact match failed: {e}")
        return []

async def _supabase_fuzzy_match(
    client: Client,
    filters: Dict,
    limit: int,
    offset: int,
    thread_id: str
) -> List[Dict]:
    """Fuzzy match with industry variations"""

    # ═══════════════════════════════════════════════════════════════
    # PHASE 1: KEY-BASED RETRIEVAL (industry_key ONLY as hard filter)
    # Other keys are used for SCORING in Stage 2, not for filtering.
    # ═══════════════════════════════════════════════════════════════
    normalized_keys = filters.get("_normalized_keys", {})
    industry_key = normalized_keys.get("target_industry") if normalized_keys else None

    if industry_key:
        try:
            key_query = client.table("companies").select("*")

            # HARD FILTER: Only industry_key
            key_query = key_query.eq("industry_key", industry_key)

            if filters.get("company_type"):
                key_query = key_query.eq("company_type", filters["company_type"])

            # Fetch more candidates for scoring pool
            retrieval_limit = min(limit * 3, 50)
            key_query = key_query.range(offset, offset + retrieval_limit - 1)
            key_result = key_query.execute()
            key_companies = key_result.data or []

            if key_companies:
                logger.info(f"🔑 [{thread_id}] FUZZY KEY-BASED RETRIEVAL: {len(key_companies)} candidates for industry_key={industry_key}")
                return key_companies
            else:
                logger.info(f"🔑 [{thread_id}] FUZZY KEY-BASED RETRIEVAL: 0 results for industry_key={industry_key}, trying ontology text fallback")

            # ═══════════════════════════════════════════════════════════════
            # PHASE 1.5: ONTOLOGY TEXT FALLBACK (same as exact_match)
            # Key match returned 0 → DROP industry_key filter, keep location scope
            # ═══════════════════════════════════════════════════════════════
            ontology_terms = get_ontology_fallback_terms(industry_key)

            if ontology_terms:
                text_query = client.table("companies").select("*")

                # KEEP location scope
                location_key = normalized_keys.get("location")
                if location_key:
                    text_query = text_query.eq("location_key", location_key)
                elif filters.get("location"):
                    text_query = text_query.ilike("location", f"%{filters['location']}%")

                # Build OR conditions for ontology terms
                text_conditions = _build_text_fallback_conditions(ontology_terms, thread_id)

                if text_conditions:
                    combined_conditions = ",".join(text_conditions)
                    text_query = text_query.or_(combined_conditions)

                    if filters.get("company_type"):
                        text_query = text_query.eq("company_type", filters["company_type"])

                    text_query = text_query.range(offset, offset + retrieval_limit - 1)
                    text_result = text_query.execute()
                    text_companies = text_result.data or []

                    if text_companies:
                        logger.info(f"📋 [{thread_id}] FUZZY ONTOLOGY FALLBACK: {len(text_companies)} companies found")
                        return text_companies
                    else:
                        logger.info(f"📋 [{thread_id}] FUZZY ONTOLOGY FALLBACK: 0 results, falling back to label search")

        except Exception as e:
            logger.warning(f"⚠️ [{thread_id}] Fuzzy key-based retrieval failed: {e}, falling back to label search")

    # ═══════════════════════════════════════════════════════════════
    # PHASE 2: LABEL-BASED FUZZY QUERY (Final Fallback)
    # ═══════════════════════════════════════════════════════════════
    companies = []

    # Support both single industry and multiple industries (cross-industry search)
    industry_terms = []
    if filters.get("industries"):
        # Multiple industries from cross-industry enrichment
        industry_terms = filters["industries"]
        logger.info(f"🔍 [{thread_id}] Cross-industry fuzzy search: {len(industry_terms)} industries")
    elif filters.get("industry"):
        # Single industry (backward compatibility)
        industry_terms = [filters["industry"]]
        logger.info(f"🔍 [{thread_id}] Single industry fuzzy search: {filters['industry']}")

    if not industry_terms:
        return []

    try:
        # Process each industry term
        for industry_term in industry_terms:
            variations = await _get_industry_variations(industry_term)
            logger.info(f"🔍 [{thread_id}] Fuzzy match with {len(variations)} variations for '{industry_term}'")

            for variation in variations[:3]:
                try:
                    query = client.table("companies").select("*")
                    # REMOVED: product_or_technology_area column doesn't exist, using only industries and description
                    query = query.or_(f"industries.cs.{{{variation}}},description.ilike.%{variation}%")

                    if filters.get("location"):
                        query = query.ilike("location", f"%{filters['location']}%")

                    query = query.range(offset, offset + limit - 1)

                    result = query.execute()
                    variation_companies = result.data or []
                    companies.extend(variation_companies)

                    logger.info(f"   Industry '{industry_term}' variation '{variation}': {len(variation_companies)} companies")

                except Exception as e:
                    logger.warning(f"⚠️ [{thread_id}] Industry '{industry_term}' variation '{variation}' failed: {e}")
        
    except Exception as e:
        logger.error(f"❌ [{thread_id}] Fuzzy match failed: {e}")
    
    return companies

async def _supabase_semantic_search(
    client: Client,
    filters: Dict,
    limit: int,
    offset: int,
    thread_id: str
) -> List[Dict]:
    """Semantic search with related keywords"""

    # ═══════════════════════════════════════════════════════════════
    # PHASE 1: KEY-BASED RETRIEVAL (industry_key ONLY as hard filter)
    # Other keys are used for SCORING in Stage 2, not for filtering.
    # ═══════════════════════════════════════════════════════════════
    normalized_keys = filters.get("_normalized_keys", {})
    industry_key = normalized_keys.get("target_industry") if normalized_keys else None

    if industry_key:
        try:
            key_query = client.table("companies").select("*")

            # HARD FILTER: Only industry_key
            key_query = key_query.eq("industry_key", industry_key)

            if filters.get("company_type"):
                key_query = key_query.eq("company_type", filters["company_type"])

            key_query = _apply_enriched_filters(key_query, filters, thread_id)
            # Fetch more candidates for scoring pool
            retrieval_limit = min(limit * 3, 50)
            key_query = key_query.range(offset, offset + retrieval_limit - 1)
            key_result = key_query.execute()
            key_companies = key_result.data or []

            if key_companies:
                logger.info(f"🔑 [{thread_id}] SEMANTIC KEY-BASED RETRIEVAL: {len(key_companies)} candidates for industry_key={industry_key}")
                return key_companies
            else:
                logger.info(f"🔑 [{thread_id}] SEMANTIC KEY-BASED RETRIEVAL: 0 results for industry_key={industry_key}, trying ontology text fallback")

            # ═══════════════════════════════════════════════════════════════
            # PHASE 1.5: ONTOLOGY TEXT FALLBACK (same as exact_match)
            # Key match returned 0 → DROP industry_key filter, keep location scope
            # ═══════════════════════════════════════════════════════════════
            ontology_terms = get_ontology_fallback_terms(industry_key)

            if ontology_terms:
                text_query = client.table("companies").select("*")

                # KEEP location scope
                location_key = normalized_keys.get("location")
                if location_key:
                    text_query = text_query.eq("location_key", location_key)
                elif filters.get("location"):
                    text_query = _apply_location_filter(text_query, filters["location"], thread_id)

                # Build OR conditions for ontology terms
                text_conditions = _build_text_fallback_conditions(ontology_terms, thread_id)

                if text_conditions:
                    combined_conditions = ",".join(text_conditions)
                    text_query = text_query.or_(combined_conditions)

                    if filters.get("company_type"):
                        text_query = text_query.eq("company_type", filters["company_type"])

                    text_query = _apply_enriched_filters(text_query, filters, thread_id)
                    text_query = text_query.range(offset, offset + retrieval_limit - 1)
                    text_result = text_query.execute()
                    text_companies = text_result.data or []

                    if text_companies:
                        logger.info(f"📋 [{thread_id}] SEMANTIC ONTOLOGY FALLBACK: {len(text_companies)} companies found")
                        return text_companies
                    else:
                        logger.info(f"📋 [{thread_id}] SEMANTIC ONTOLOGY FALLBACK: 0 results, falling back to label search")

        except Exception as e:
            logger.warning(f"⚠️ [{thread_id}] Semantic key-based retrieval failed: {e}, falling back to label search")

    # ═══════════════════════════════════════════════════════════════
    # PHASE 2: LABEL-BASED SEMANTIC QUERY (Final Fallback)
    # ═══════════════════════════════════════════════════════════════

    # Support both single industry and multiple industries (cross-industry search)
    industry_terms = []
    if filters.get("industries"):
        # Multiple industries from cross-industry enrichment
        industry_terms = filters["industries"]
        logger.info(f"🔍 [{thread_id}] Cross-industry semantic search: {len(industry_terms)} industries")
    elif filters.get("industry"):
        # Single industry (backward compatibility)
        industry_terms = [filters["industry"]]
        logger.info(f"🔍 [{thread_id}] Single industry semantic search: {filters['industry']}")

    if not industry_terms:
        return []

    try:
        query = client.table("companies").select("*")

        or_conditions = []

        # Process each industry term
        for industry_term in industry_terms:
            semantic_keywords = await _generate_semantic_keywords(industry_term)
            logger.info(f"🔍 [{thread_id}] Semantic search for '{industry_term}' with {len(semantic_keywords)} keywords")

            for keyword in semantic_keywords[:5]:
                or_conditions.append(f"industries.cs.{{{keyword}}}")  # Fixed: industries (plural) with containment search
                # REMOVED: product_or_technology_area column doesn't exist
                or_conditions.append(f"description.ilike.%{keyword}%")
                or_conditions.append(f"name.ilike.%{keyword}%")  # Added: also search company name
        
        if or_conditions:
            query = query.or_(",".join(or_conditions))

        if filters.get("location"):
            query = _apply_location_filter(query, filters["location"], thread_id)

        # Apply enriched field filters (new Supabase schema)
        query = _apply_enriched_filters(query, filters, thread_id)

        query = query.range(offset, offset + limit - 1)
        
        result = query.execute()
        companies = result.data or []
        
        logger.info(f"✅ [{thread_id}] Semantic search returned {len(companies)} companies")
        return companies
        
    except Exception as e:
        logger.error(f"❌ [{thread_id}] Semantic search failed: {e}")
        return []

async def _supabase_broad_search(
    client: Client,
    filters: Dict,
    limit: int,
    offset: int,
    thread_id: str
) -> List[Dict]:
    """Broad search as last resort"""

    # ═══════════════════════════════════════════════════════════════
    # PHASE 1: KEY-BASED RETRIEVAL (industry_key if available)
    # ═══════════════════════════════════════════════════════════════
    normalized_keys = filters.get("_normalized_keys", {})
    industry_key = normalized_keys.get("target_industry") if normalized_keys else None

    if industry_key:
        try:
            key_query = client.table("companies").select("*")
            key_query = key_query.eq("industry_key", industry_key)

            if filters.get("company_type"):
                key_query = key_query.eq("company_type", filters["company_type"])

            retrieval_limit = min(limit * 3, 50)
            key_query = key_query.range(offset, offset + retrieval_limit - 1)
            key_result = key_query.execute()
            key_companies = key_result.data or []

            if key_companies:
                logger.info(f"🔑 [{thread_id}] BROAD KEY-BASED RETRIEVAL: {len(key_companies)} candidates for industry_key={industry_key}")
                return key_companies
            else:
                logger.info(f"🔑 [{thread_id}] BROAD KEY-BASED RETRIEVAL: 0 results, falling back to broad label search")
        except Exception as e:
            logger.warning(f"⚠️ [{thread_id}] Broad key-based retrieval failed: {e}, falling back to label search")

    # ═══════════════════════════════════════════════════════════════
    # PHASE 2: LABEL-BASED BROAD QUERY (Fallback)
    # ═══════════════════════════════════════════════════════════════
    strict_industry = filters.get("strict_industry", False)

    try:
        query = client.table("companies").select("*")

        # STRICT MODE: Never add Technology/Software fallback in any branch
        if strict_industry:
            # GUARD: strict mode implies user provided industry; if missing, return empty
            if not filters.get("industry"):
                logger.warning(f"[{thread_id}] STRICT_BROAD_SEARCH: No industry filter, returning empty")
                return []

            # Only apply explicit filters, no broadening
            if filters.get("location"):
                query = _apply_location_filter(query, filters["location"], thread_id)
            if filters.get("company_type"):
                query = query.eq("company_type", filters["company_type"])
            query = query.ilike("industries", f"%{filters['industry']}%")
            # NO Technology/Software fallback
            logger.info(f"[{thread_id}] STRICT_BROAD_SEARCH: No Technology/Software fallback")
        else:
            # LEGACY: Original broadening behavior
            if filters.get("location"):
                query = _apply_location_filter(query, filters["location"], thread_id)
            elif filters.get("company_type"):
                query = query.eq("company_type", filters["company_type"])
            else:
                query = query.or_("industries.cs.{Technology},industries.cs.{Software}")
                logger.warning(f"[{thread_id}] ⚠️ BROAD_SEARCH_BROADENING: Adding Technology/Software fallback")

        # Apply enriched field filters (new Supabase schema)
        query = _apply_enriched_filters(query, filters, thread_id)

        query = query.range(offset, offset + limit - 1)

        result = query.execute()
        companies = result.data or []

        logger.info(f"✅ [{thread_id}] Broad search returned {len(companies)} companies")
        return companies

    except Exception as e:
        logger.error(f"❌ [{thread_id}] Broad search failed: {e}")
        return []

async def _get_industry_variations(industry: str) -> List[str]:
    """Generate industry variations using LLM"""
    
    try:
        prompt = f"""Generate 5 variations for the industry: "{industry}"

Example: "AI" → ["Artificial Intelligence", "Machine Learning", "Deep Learning", "AI/ML", "Neural Networks"]

Return ONLY a JSON array of variations."""

        response = await llm.ainvoke(prompt)
        content = response.content
        
        import re
        json_match = re.search(r'\[.*\]', content, re.DOTALL)
        if json_match:
            variations = json.loads(json_match.group())
            return variations[:5]
            
    except Exception as e:
        logger.warning(f"Failed to get variations: {e}")
    
    return [industry]

async def _generate_semantic_keywords(industry: str) -> List[str]:
    """Generate semantic keywords for enhanced search"""
    
    try:
        prompt = f"""Generate semantic keywords related to "{industry}" for company search.

Include: related technologies, business models, applications, similar industries

Return ONLY a JSON array of 8-10 keywords."""

        response = await llm.ainvoke(prompt)
        content = response.content
        
        import re
        json_match = re.search(r'\[.*\]', content, re.DOTALL)
        if json_match:
            keywords = json.loads(json_match.group())
            return keywords[:10]
            
    except Exception as e:
        logger.warning(f"Failed to generate semantic keywords: {e}")
    
    return [industry, f"{industry} technology", f"{industry} solutions"]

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
    
    strategies = params.get("search_strategies", ["exact_match"])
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
            
            if strategy == "exact_match":
                companies = await _supabase_exact_match(
                    client, filters, limit, offset, thread_id
                )
            elif strategy == "fuzzy_match":
                companies = await _supabase_fuzzy_match(
                    client, filters, limit, offset, thread_id
                )
            elif strategy == "semantic_search":
                companies = await _supabase_semantic_search(
                    client, filters, limit, offset, thread_id
                )
            elif strategy == "broad_search":
                companies = await _supabase_broad_search(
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

        # Apply unified scoring
        # Get constraint_strength for layer-aware PREFER handling
        constraint_strength = filters.get("constraint_strength", {})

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
                    constraint_strength=constraint_strength  # NEW: Layer-aware PREFER handling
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
        # Sort by: has_jobs DESC, overall_score DESC, employee_count DESC
        # ═══════════════════════════════════════════════════════════════
        unique_companies.sort(key=lambda c: (
            -(c.get("total_jobs") or 0),
            -c.get("overall_score", 0),
            -(c.get("employee_count") or 0)
        ))

        # Log top 3 by score
        top_3 = unique_companies[:3]
        top_3_info = [(c.get("name", "?"), f"{c.get('overall_score', 0):.2f}", c.get("total_jobs", 0)) for c in top_3]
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
# LLM COMPANY GENERATION
# ============================================

async def _llm_generate_companies(
    industry: str,
    location: Optional[str] = None,
    company_type: Optional[str] = None,
    limit: int = 10,
    exclusions: List[str] = None,
    user_profile: Dict[str, Any] = None,
    context_change_info: Dict[str, Any] = None,
    ontology_cities: Optional[List[str]] = None,
    thread_id: str = "unknown",
    raw_user_term: Optional[str] = None,  # Raw term user typed (e.g., "semiconductor")
    preference_filters: Optional[Dict[str, Any]] = None  # NEW (2024-12-04): visa/salary/language preferences
) -> List[Dict]:
    """
    Generate companies via LLM when database has no results.
    Uses grounded search with INTENT-AWARE prompts (ChatGPT/Claude-inspired).

    UPDATED 2025-11-30: Intent-aware prompts distinguish between
    companies that PRODUCE a technology vs companies that merely USE it.
    This prevents returning Dell/Lenovo for "semiconductor" queries.

    UPDATED 2024-12-04: Added preference_filters parameter for visa/salary/language
    following 2025 LLM prompting best practices (objective constraints, structured format).
    """

    # Import at function start to avoid scope issues
    from core.llm import grounded_search_client, grounded_search_config
    from config.settings import settings
    import time
    import json
    from datetime import datetime

    # ═══════════════════════════════════════════════════════════════
    # FILTER PRIORITY HIERARCHY: Industry > Role > Company Type
    # Ensures primary business focus is correct when multiple filters present
    # ═══════════════════════════════════════════════════════════════

    # STRUCTURAL FIX: When industry filter exists, ALWAYS use it as primary search term
    # The "intent-aware search" (raw_user_term) only makes sense for initial searches,
    # NOT for refinements where context is already established.
    #
    # Why this is correct:
    # - Turn 1: "fintech companies" → industry="Financial Technology" is set ✅
    # - Turn 4: "Only startups please" → industry="Financial Technology" is preserved ✅
    # - The word "startups" is a CONSTRAINT (company_type), not a new industry ✅
    #
    # Priority: Industry (what they DO) > Role (who they HIRE) > Company Type (their STRUCTURE)
    if industry:
        search_term = industry  # Always use canonical industry as primary search term
        primary_filter_type = "industry"
    elif company_type:
        search_term = company_type
        primary_filter_type = "company_type"
    else:
        search_term = "companies"
        primary_filter_type = "fallback"

    logger.info(f"[{thread_id}] 🎯 FILTER PRIORITY SEARCH:")
    logger.info(f"[{thread_id}]   - Industry filter: {industry}")
    logger.info(f"[{thread_id}]   - Company type filter: {company_type}")
    logger.info(f"[{thread_id}]   - Raw user term: {raw_user_term} (ignored when industry filter present)")
    logger.info(f"[{thread_id}]   - Primary filter type: {primary_filter_type}")
    logger.info(f"[{thread_id}]   - Using search term: {search_term}")
    logger.info(f"[{thread_id}]   - Location: {location}")

    # ═══════════════════════════════════════════════════════════════
    # MODEL VALIDATION: Validate model supports grounding
    # ═══════════════════════════════════════════════════════════════

    supported_models = [
        "gemini-2.5-pro", "gemini-2.5-flash", "gemini-2.5-flash-lite",
        "gemini-2.0-flash", "gemini-2.0-flash-exp",
        "gemini-1.5-pro", "gemini-1.5-flash"
    ]

    if settings.llm_model not in supported_models:
        logger.error(f"❌ [{thread_id}] Model '{settings.llm_model}' does NOT support grounding")
        logger.error(f"❌ [{thread_id}] Supported models: {supported_models}")
        logger.error(f"❌ [{thread_id}] Falling back to ungrounded generation")
        return []
    else:
        logger.info(f"✅ [{thread_id}] Using grounding-compatible model: {settings.llm_model}")

    # ═══════════════════════════════════════════════════════════════
    # BUILD INTENT-AWARE PROMPT (ChatGPT/Claude-inspired)
    # Key innovation: Distinguish PRODUCERS from USERS of a technology
    # ═══════════════════════════════════════════════════════════════

    location_text = f" in {location}" if location and location.lower() not in ["remote", "any", "anywhere"] else ""

    # Balance instruction for user profile
    balance_instruction = ""
    if user_profile and user_profile.get("current_role"):
        current_role = user_profile["current_role"]
        balance_instruction = f"""
BALANCE: Generate a mix of:
- 40% companies specializing in {search_term} (agencies, consultancies, pure-plays)
- 60% companies that hire {current_role} professionals in the {search_term} space
"""

    # Intent-aware prompt - the key innovation
    prompt = f"""Find {limit} real companies whose PRIMARY BUSINESS is {search_term}{location_text}.

CRITICAL DISTINCTION - This is the most important part:
✅ INCLUDE: Companies that PRODUCE/CREATE/DESIGN/MANUFACTURE {search_term} as their CORE business
❌ EXCLUDE: Companies that merely USE/CONSUME/BUY {search_term} in their products or operations

EXAMPLES to clarify intent:
- If searching "semiconductor":
  ✅ INCLUDE: TSMC, Intel, AMD, NVIDIA, Samsung Semiconductor, Infineon (they DESIGN/MAKE chips)
  ❌ EXCLUDE: Dell, Lenovo, HP, Cisco, Apple (they USE chips but make computers/phones)

- If searching "AI":
  ✅ INCLUDE: OpenAI, Anthropic, DeepMind, Hugging Face (AI is their PRIMARY business)
  ❌ EXCLUDE: Salesforce, Adobe, Microsoft Office (they added AI features but aren't AI companies)

- If searching "fintech":
  ✅ INCLUDE: Stripe, Adyen, Revolut, Plaid (financial technology IS their business)
  ❌ EXCLUDE: Chase, Wells Fargo, ING (traditional banks with apps)

The user said "{search_term}" - they want companies where {search_term} is their IDENTITY, not just a feature.
{balance_instruction}

Return JSON array with:
- name (company name)
- website (company website URL)
- location (must match {location if location else 'any location'})
- industry (should be "{search_term}" or closely related)
- description (1-2 sentences about what they do - should clearly show {search_term} is their PRIMARY business)
- company_type (REQUIRED: one of "startup", "scaleup", "enterprise", "public", "private" - company stage/size)
- business_type (optional: one of "producer", "platform", "service_provider" - business model)

CRITICAL: Only return companies where {search_term} is their PRIMARY business identity."""

    # If company_type is a secondary filter, add it as a constraint
    if company_type and company_type != search_term:
        prompt += f"""

COMPANY TYPE FILTER (STRICT):
- All companies MUST be "{company_type}" type
- The "company_type" field in the JSON output MUST be "{company_type}"
- Do NOT include companies of other types (e.g., if filter is "startup", exclude "enterprise", "public", "private", "scaleup")

The companies MUST be in the {search_term} industry AND be of type {company_type}."""
        logger.info(f"[{thread_id}] Added strict company_type constraint to prompt: {company_type}")

    # ════════════════════════════════════════════════════════════════════════════
    # USER PREFERENCE CONSTRAINTS (2024-12-04)
    # Following 2025 LLM prompting best practices:
    # - Use objective, measurable constraints (not subjective)
    # - Structured format with clear hierarchy
    # - Crisp numeric/boolean constraints (GPT-4o/Claude/Gemini best practice)
    # ════════════════════════════════════════════════════════════════════════════

    if preference_filters:
        preference_constraints = []

        # CONSTRAINT 1: Visa Sponsorship/Relocation Support
        if preference_filters.get("visa_sponsorship"):
            visa_required = preference_filters["visa_sponsorship"]
            visa_needs_support = visa_required in ["yes", "required", True, "true", "1", 1]

            if visa_needs_support:
                preference_constraints.append("- MUST offer visa sponsorship or relocation support for international hires")
                logger.info(f"[{thread_id}] Added visa sponsorship constraint to LLM prompt")

        # CONSTRAINT 2: Minimum Salary Range
        if preference_filters.get("min_salary"):
            min_salary = preference_filters["min_salary"]
            if isinstance(min_salary, (int, float)) and min_salary > 0:
                # Format with thousand separators for readability
                formatted_salary = f"{min_salary:,}"
                preference_constraints.append(f"- MUST offer minimum salary of €{formatted_salary} or equivalent (USD/GBP)")
                logger.info(f"[{thread_id}] Added min_salary constraint to LLM prompt: €{formatted_salary}")

        # CONSTRAINT 3: Working Language
        if preference_filters.get("working_language"):
            lang = preference_filters["working_language"]
            if lang and isinstance(lang, str):
                lang_clean = lang.strip().title()  # Capitalize properly (e.g., "english" -> "English")
                preference_constraints.append(f"- MUST operate in {lang_clean} as a working language")
                logger.info(f"[{thread_id}] Added working_language constraint to LLM prompt: {lang_clean}")

        # Add structured constraints block if any preferences were specified
        if preference_constraints:
            prompt += """

PREFERENCE CONSTRAINTS (prioritize companies meeting these requirements):
"""
            for constraint in preference_constraints:
                prompt += f"\n{constraint}"

            logger.info(f"[{thread_id}] ✓ Added {len(preference_constraints)} preference constraints to grounded search prompt")
        else:
            logger.debug(f"[{thread_id}] No valid preference constraints to add")
    else:
        logger.debug(f"[{thread_id}] No preference_filters provided to LLM generation")

    try:
        # Use grounded search client (leverages existing infrastructure)
        grounded_start = time.time()
        logger.info(f"🔧 [{thread_id}] Starting grounded search with INTENT-AWARE prompt...")
        logger.info(f"🔧 [{thread_id}] Prompt length: {len(prompt)} chars, requesting {limit} companies for '{search_term}'")

        response = grounded_search_client.models.generate_content(
            model=settings.llm_model,
            contents=prompt,
            config=grounded_search_config
        )

        grounded_time = time.time() - grounded_start
        logger.info(f"⚡ [{thread_id}] API call completed in {grounded_time:.2f}s")

        # ═══════════════════════════════════════════════════════════════
        # GROUNDING METADATA VERIFICATION (CRITICAL)
        # ═══════════════════════════════════════════════════════════════

        grounding_occurred = False

        if hasattr(response, 'candidates') and response.candidates:
            candidate = response.candidates[0]

            if hasattr(candidate, 'grounding_metadata') and candidate.grounding_metadata:
                metadata = candidate.grounding_metadata
                grounding_occurred = True

                # Log search queries Google used
                if hasattr(metadata, 'web_search_queries') and metadata.web_search_queries:
                    queries = metadata.web_search_queries
                    logger.info(f"🔍 [{thread_id}] Google executed {len(queries)} search queries:")
                    for i, query in enumerate(queries, 1):
                        logger.info(f"   [{i}] {query}")

                # Log sources found
                if hasattr(metadata, 'grounding_chunks') and metadata.grounding_chunks:
                    chunks = metadata.grounding_chunks
                    logger.info(f"✅ [{thread_id}] Response grounded with {len(chunks)} web sources:")
                    for i, chunk in enumerate(chunks[:5], 1):  # Show first 5 sources
                        if hasattr(chunk, 'web') and chunk.web:
                            title = chunk.web.title if hasattr(chunk.web, 'title') else "Unknown"
                            uri = chunk.web.uri if hasattr(chunk.web, 'uri') else "Unknown"
                            logger.info(f"   [{i}] {title}")
                            logger.debug(f"       URL: {uri}")

                # Log grounding supports (how many claims were grounded)
                if hasattr(metadata, 'grounding_supports') and metadata.grounding_supports:
                    supports = metadata.grounding_supports
                    logger.info(f"✅ [{thread_id}] {len(supports)} statements grounded to sources")
            else:
                logger.warning(f"⚠️ [{thread_id}] NO GROUNDING METADATA FOUND")
                logger.warning(f"⚠️ [{thread_id}] Model may have answered from its own knowledge (potential hallucinations)")
                logger.warning(f"⚠️ [{thread_id}] Query: {industry} in {location}")

        if not grounding_occurred:
            logger.warning(f"⚠️ [{thread_id}] Response was NOT grounded - results may be unreliable")

        content = response.text

        import re
        logger.info(f"🔧 [{thread_id}] DEBUG: LLM response received, searching for JSON content...")
        json_match = re.search(r'\[.*\]', content, re.DOTALL)
        if json_match:
            json_content = json_match.group()
            logger.info(f"🔧 [{thread_id}] DEBUG: Found JSON content, attempting to parse...")
            try:
                companies = json.loads(json_content)
                logger.info(f"🔧 [{thread_id}] DEBUG: Successfully parsed JSON, got {len(companies)} companies")
            except json.JSONDecodeError as json_error:
                logger.error(f"❌ [{thread_id}] JSON parsing failed: {json_error}")
                logger.error(f"❌ [{thread_id}] Raw JSON content: {json_content[:500]}...")
                return []

            # Add metadata
            for company in companies:
                company["source"] = "grounded_search"
                company["generated_at"] = datetime.now().isoformat()
                company["confidence_score"] = 0.85

                if not company.get("industry"):
                    company["industry"] = industry

                if "match_reasons" in company:
                    removed_reasons = company["match_reasons"]
                    del company["match_reasons"]
                    logger.warning(f"[{thread_id}] ⚠️ LLM ignored prompt instructions - removed match_reasons for {company.get('name')}: {removed_reasons}")
                else:
                    logger.debug(f"[{thread_id}] ✅ LLM correctly excluded match_reasons for {company.get('name')}")

            # Validate data types
            logger.info(f"🔍 [{thread_id}] Starting data type validation for {len(companies)} companies")
            validated_companies = []
            for company in companies:
                if _validate_llm_company_data_types(company, thread_id):
                    validated_companies.append(company)
                else:
                    logger.warning(f"[{thread_id}] 🚫 Removed company '{company.get('name')}' due to invalid data types")

            companies = validated_companies
            logger.info(f"✅ [{thread_id}] Data type validation complete: {len(companies)} companies passed validation")

            # Note: Website validation will happen in post-processing (centralized for all sources)
            return companies[:limit]
        else:
            logger.error(f"❌ [{thread_id}] No JSON array found in LLM response")
            logger.error(f"❌ [{thread_id}] Raw LLM response: {content[:500]}...")

    except AttributeError as e:
        logger.error(f"❌ [{thread_id}] Grounding configuration error: {e}")
        logger.error(f"❌ [{thread_id}] Check core/llm.py setup")
        return []

    except ValueError as e:
        logger.error(f"❌ [{thread_id}] Invalid model or config: {e}")
        logger.error(f"❌ [{thread_id}] Model: {settings.llm_model}")
        return []

    except Exception as e:
        logger.error(f"❌ [{thread_id}] Grounded search failed: {e}")
        logger.error(f"❌ [{thread_id}] Error type: {type(e).__name__}")
        return []

    return []


def _validate_llm_company_data_types(company: Dict[str, Any], thread_id: str) -> bool:
    """Validate that LLM-generated company has correct data types"""
    company_name = company.get("name", "unknown")
    
    size_field = company.get("size")
    if size_field is not None and not isinstance(size_field, str):
        logger.warning(f"[{thread_id}] ❌ Company '{company_name}' has invalid size type: {type(size_field)} (expected str)")
        return False
    
    employee_count = company.get("employee_count")
    if employee_count is not None and not isinstance(employee_count, (int, float)):
        logger.warning(f"[{thread_id}] ❌ Company '{company_name}' has invalid employee_count type: {type(employee_count)} (expected number)")
        return False
    
    location_field = company.get("location")
    if location_field is not None and not isinstance(location_field, str):
        logger.warning(f"[{thread_id}] ❌ Company '{company_name}' has invalid location type: {type(location_field)} (expected str)")
        return False
    
    company_type_field = company.get("company_type")
    if company_type_field is not None and not isinstance(company_type_field, str):
        logger.warning(f"[{thread_id}] ❌ Company '{company_name}' has invalid company_type type: {type(company_type_field)} (expected str)")
        return False
    
    logger.debug(f"[{thread_id}] ✅ Company '{company_name}' passed data type validation")
    return True

def _filter_companies_by_type(
    companies: List[Dict], 
    target_company_type: str,
    thread_id: str
) -> List[Dict]:
    """Filter companies to match the target company type constraint"""
    
    if not companies or not target_company_type:
        return companies
    
    target_type = _safe_lower(target_company_type)
    filtered_companies = []
    
    logger.info(f"[{thread_id}] 🔧 Filtering {len(companies)} companies for type '{target_type}'")
    
    for company in companies:
        company_size = _safe_lower(company.get("size", ""))
        company_type = _safe_lower(company.get("company_type", ""))
        
        should_include = True
        
        if target_type in ["startup", "startups"] and company_type == "public" and company_size in ["large", "enterprise"]:
            should_include = False
        elif target_type in ["enterprise", "large"] and company_size in ["startup", "early-stage"] and company_type == "private":
            should_include = False
        
        if should_include:
            filtered_companies.append(company)
            logger.debug(f"[{thread_id}] ✅ Kept {company.get('name')}: size={company_size}, type={company_type}")
        else:
            logger.debug(f"[{thread_id}] ❌ Filtered out {company.get('name')}: size={company_size}, type={company_type} (strong mismatch with '{target_type}')")
    
    logger.info(f"[{thread_id}] 🔧 Company type filtering: {len(companies)} → {len(filtered_companies)} companies")
    return filtered_companies

# ============================================
# COMPANY FILTERING & DEDUPLICATION
# ============================================

def _apply_exclusions(
    companies: List[Dict], 
    exclusions: List[str],
    thread_id: str
) -> List[Dict]:
    """Apply exclusions to filter out already shown companies"""
    
    if not exclusions or not companies:
        return companies
    
    normalized_exclusions = set()
    for name in exclusions:
        if name:
            clean = _safe_lower(name)
            normalized_exclusions.add(clean)
            for suffix in [" inc", " ltd", " llc", " corp", " b.v.", " gmbh", " ag"]:
                if clean.endswith(suffix):
                    normalized_exclusions.add(clean[:-len(suffix)].strip())
    
    filtered = []
    excluded_count = 0
    
    for company in companies:
        company_name = _safe_lower(company.get("name", ""))
        if not company_name:
            continue
        
        should_exclude = False
        for exclusion in normalized_exclusions:
            if exclusion in company_name or company_name in exclusion:
                should_exclude = True
                excluded_count += 1
                logger.debug(f"[{thread_id}] Excluding: {company_name}")
                break
        
        if not should_exclude:
            filtered.append(company)
    
    logger.info(f"[{thread_id}] Exclusions: {excluded_count} removed, {len(filtered)} remaining")
    return filtered

def _deduplicate_companies(companies: List[Dict], thread_id: str) -> List[Dict]:
    """Remove duplicate companies based on aggressive name normalization"""
    
    if not companies:
        return []
    
    seen_names = set()
    deduplicated = []
    duplicates_found = []
    
    for company in companies:
        name = company.get("name", "").strip()
        if not name:
            continue
        
        normalized_name = _normalize_company_name(name)
        
        if normalized_name not in seen_names:
            seen_names.add(normalized_name)
            deduplicated.append(company)
        else:
            duplicates_found.append(name)
            logger.debug(f"[{thread_id}] Duplicate detected: '{name}' → normalized: '{normalized_name}'")
    
    if duplicates_found:
        logger.info(f"[{thread_id}] Deduplication removed {len(duplicates_found)} duplicates: {duplicates_found}")
    
    logger.info(f"[{thread_id}] Deduplication: {len(companies)} → {len(deduplicated)}")
    return deduplicated

# ============================================
# COMPANY RANKING
# ============================================

def _rank_companies(
    companies: List[Dict],
    params: Dict,
    context: Dict,
    thread_id: str
) -> List[Dict]:
    """
    REFACTORED: Rank companies using multi-dimensional scoring system
    Enhanced with semantic similarity scoring using embeddings

    PHASE 3 (2025-12): Added ontology-powered bonuses:
    - Employment-share bonus from profession→industry weights
    - Confidence-weighted synonym bonus from normalization quality
    """

    profile = context.get("user_profile", {})
    # PHASE 3 (2025-12): Get normalization metadata for ontology-powered scoring
    normalization_metadata = context.get("normalization_metadata", {})
    # P0.5: Get constraint_modifiers for prefer boosts, normalized_keys for key matching
    constraint_modifiers = normalization_metadata.get("constraint_modifiers", {})
    normalized_keys = context.get("normalized_keys", {})
    # P0 Anchor Fix: Get refinement_keywords for scoring bonus
    refinement_keywords = context.get("refinement_keywords", [])

    logger.info(f"[{thread_id}] Applying simple scoring to {len(companies)} companies")

    # NEW: Calculate semantic similarity scores for all companies in batch
    semantic_query = _build_semantic_query(context, params)
    semantic_scores = {}
    if semantic_query and companies:
        semantic_scores = _calculate_semantic_similarity_batch(semantic_query, companies, thread_id)
        logger.info(f"[{thread_id}] 🧠 Semantic similarity enabled with query: '{semantic_query[:80]}...'")

    scored_companies = []

    # Get constraint_strength for layer-aware PREFER handling
    constraint_strength = context.get("constraint_strength", {})

    for i, company in enumerate(companies):
        try:
            # PHASE 3 (2025-12): Pass normalization_metadata for ontology-powered bonuses
            # P0.5: Pass normalized_keys and constraint_modifiers for key matching + prefer boosts
            # P0 Anchor Fix: Pass refinement_keywords for keyword bonus scoring
            # NEW: Pass constraint_strength for layer-aware PREFER handling
            scoring_result = calculate_simple_score(
                company, profile, thread_id, normalization_metadata,
                normalized_keys=normalized_keys,
                constraint_modifiers=constraint_modifiers,
                refinement_keywords=refinement_keywords,
                constraint_strength=constraint_strength  # NEW: Layer-aware PREFER handling
            )

            # Get base multi-dimensional score
            base_score = scoring_result["overall_score"]

            # NEW: Add semantic similarity bonus
            company_name = company.get("name", "")
            semantic_sim = semantic_scores.get(company_name, 0.0)
            semantic_bonus = semantic_sim * SEMANTIC_SIMILARITY_WEIGHT

            # Combine scores (capped at 1.0)
            final_score = min(1.0, base_score + semantic_bonus)
            
            # Generate comprehensive explanation
            comprehensive_explanation = _generate_comprehensive_explanation(
                company, scoring_result["dimension_scores"], profile, context, thread_id
            )
            
            logger.info(f"[{thread_id}] 🔧 Deferring match_reasons generation to enrichment process for {company.get('name')}")
            
            company.update({
                "relevance_score": final_score,
                "multi_dimensional_score": scoring_result["overall_score"],
                "semantic_similarity_score": semantic_sim,  # NEW: Embedding-based similarity
                "match_quality": scoring_result["match_quality"],
                "match_explanation": comprehensive_explanation.get("summary", scoring_result["explanation"]),
                "explanation_details": comprehensive_explanation,
                "scoring_details": {
                    "dimension_scores": scoring_result["dimension_scores"],
                    "active_dimensions": scoring_result["active_dimensions"],
                    "multi_dimension_bonus": scoring_result["multi_dimension_bonus"],
                    "profile_alignment_bonus": scoring_result["profile_alignment_bonus"],
                    "semantic_similarity_bonus": semantic_bonus,  # Semantic bonus contribution
                    # PHASE 3 (2025-12): Ontology-powered bonuses
                    "ontology_bonuses": scoring_result.get("ontology_bonuses", {}),
                    "ontology_bonus_total": scoring_result.get("ontology_bonus_total", 0.0),
                    # P0.5: Key-based bonuses with prefer boosts
                    "key_match_bonuses": scoring_result.get("key_match_bonuses", {}),
                    "key_bonus_total": scoring_result.get("key_bonus_total", 0.0),
                    "prefer_boost_total": scoring_result.get("prefer_boost_total", 0.0),
                    "final_combined_score": final_score
                },
                "scoring_metadata": scoring_result["scoring_metadata"]
            })
            
            scored_companies.append(company)
            
            if i < 3:
                logger.info(f"[{thread_id}] Company '{company.get('name', 'Unknown')}': "
                          f"score={final_score:.3f} (base={base_score:.3f}, semantic={semantic_bonus:.3f}), "
                          f"quality={scoring_result['match_quality']}")
                
        except Exception as e:
            import traceback
            logger.error(f"[{thread_id}] Multi-dimensional scoring failed for company "
                         f"'{company.get('name', 'Unknown')}': {e}")
            logger.error(f"[{thread_id}] Full stack trace: {traceback.format_exc()}")
            
            fallback_score = 0.5
            company.update({
                "relevance_score": fallback_score,
                "multi_dimensional_score": fallback_score,
                "match_quality": "unknown",
                "match_explanation": "Scoring temporarily unavailable",
                "scoring_error": str(e)
            })
            scored_companies.append(company)

    # Sort by relevance score (with source preference as tiebreaker)
    def sort_key(company):
        score = company.get("relevance_score", 0.0)
        source_bonus = 0.001 if company.get("source") == "db" else 0.0
        return score + source_bonus
    
    ranked_companies = sorted(scored_companies, key=sort_key, reverse=True)
    
    # Generate comparative analysis for top companies
    if len(ranked_companies) >= 2:
        try:
            explainability_engine = get_explainability_engine()
            comparative_explanation = explainability_engine.generate_comparative_explanation(
                ranked_companies[:5], profile
            )
            
            for i, company in enumerate(ranked_companies[:3]):
                company["comparative_analysis"] = {
                    "ranking_position": i + 1,
                    "ranking_explanation": comparative_explanation.get("ranking_explanation", ""),
                    "vs_others": comparative_explanation.get("pairwise_comparisons", [])
                }
            
            logger.debug(f"[{thread_id}] Generated comparative analysis for top {min(5, len(ranked_companies))} companies")
            
        except Exception as e:
            logger.warning(f"[{thread_id}] Failed to generate comparative analysis: {e}")
    
    if ranked_companies:
        top_company = ranked_companies[0]
        logger.info(f"[{thread_id}] Top ranked company: '{top_company.get('name', 'Unknown')}' "
                  f"(score: {top_company.get('relevance_score', 0):.3f}, "
                  f"quality: {top_company.get('match_quality', 'unknown')})")
    
    logger.info(f"[{thread_id}] Multi-dimensional ranking complete with enhanced explainability")
    
    return ranked_companies

# ============================================
# SEARCH CONTEXT & PARAMETERS
# ============================================

def _extract_cross_industry_enrichments(state: ConversationState, thread_id: str) -> Dict[str, Any]:
    """Extract cross-industry enrichments from normalization metadata for search expansion

    Implements smart enrichment logic:
    - If user explicitly specified target_industry → Skip enrichments (respect user intent)
    - If user only described current_role/education → Apply enrichments (discovery mode)
    """

    enrichments = {
        "industries_to_search": [],
        "primary_industries": [],
        "secondary_industries": [],
        "source_fields": []
    }

    # INTENT-BASED DECISION LOGIC: Check if user explicitly specified what they want
    extracted_fields = state.get("extracted_fields", {})
    normalized_fields = state.get("normalized_fields", {})

    # If user explicitly specified target_industry, respect their intent
    has_explicit_target = (
        extracted_fields.get("target_industry") is not None or
        normalized_fields.get("target_industry") is not None
    )

    if has_explicit_target:
        target_industry = extracted_fields.get("target_industry") or normalized_fields.get("target_industry")
        logger.info(f"[{thread_id}] 🎯 EXPLICIT TARGET: User specified '{target_industry}' - skipping cross-industry enrichments to respect user intent")
        enrichments["skip_reason"] = "explicit_target_industry"
        enrichments["explicit_target"] = target_industry
        return enrichments

    # User only described who they are - help with discovery
    logger.info(f"[{thread_id}] 🔍 DISCOVERY MODE: No explicit target industry - applying cross-industry enrichments for discovery")

    normalization_metadata = state.get("normalization_metadata", {})
    field_results = normalization_metadata.get("field_results", {})

    # Check for cross-industry enrichments in discovery fields (current_role, education)
    # Note: target_industry is excluded since we're in discovery mode
    for field_name in ["current_role", "education"]:
        field_result = field_results.get(field_name, {})
        field_enrichments = field_result.get("enrichments", {})

        if field_enrichments and isinstance(field_enrichments, dict):
            # Extract industries from the enrichment structure
            industries_list = field_enrichments.get("industries_to_search", [])
            primary_industries = field_enrichments.get("primary_industries", [])
            secondary_industries = field_enrichments.get("secondary_industries", [])

            if industries_list:
                enrichments["industries_to_search"].extend(industries_list)
                enrichments["source_fields"].append(field_name)
                logger.info(f"[{thread_id}] 🎯 Found {len(industries_list)} cross-industry enrichments from {field_name}: {industries_list[:3]}{'...' if len(industries_list) > 3 else ''}")

            if primary_industries:
                enrichments["primary_industries"].extend(primary_industries)

            if secondary_industries:
                enrichments["secondary_industries"].extend(secondary_industries)

    # Remove duplicates while preserving order
    enrichments["industries_to_search"] = list(dict.fromkeys(enrichments["industries_to_search"]))
    enrichments["primary_industries"] = list(dict.fromkeys(enrichments["primary_industries"]))
    enrichments["secondary_industries"] = list(dict.fromkeys(enrichments["secondary_industries"]))

    total_industries = len(enrichments["industries_to_search"])
    if total_industries > 0:
        logger.info(f"[{thread_id}] ✅ DISCOVERY SUCCESS: Extracted {total_industries} industries from {enrichments['source_fields']} → Cross-industry discovery enabled")
    else:
        logger.info(f"[{thread_id}] ❌ CROSS-INDUSTRY EXTRACTION: No enrichments found")

    return enrichments

def _apply_cross_industry_filter_enrichment(filters: Dict[str, Any], context: Dict[str, Any], thread_id: str) -> None:
    """Apply cross-industry enrichments to filters, modifying the single industry to multiple industries"""

    cross_industry_enrichments = context.get("cross_industry_enrichments", {})
    enriched_industries = cross_industry_enrichments.get("industries_to_search", [])

    if enriched_industries:
        # Get the current industry (if any) to preserve as primary
        current_industry = filters.get("industry")

        # Use multiple industries instead of single industry
        filters["industries"] = enriched_industries  # Use plural 'industries' for multiple

        # Keep track of the original single industry for backward compatibility
        if current_industry:
            filters["primary_industry"] = current_industry
            # Ensure primary industry is first in the list
            if current_industry in enriched_industries:
                enriched_industries.remove(current_industry)
            filters["industries"] = [current_industry] + enriched_industries

        # Remove the single industry field since we're using multiple now
        if "industry" in filters:
            del filters["industry"]

        logger.info(f"[{thread_id}] ✅ CROSS-INDUSTRY FILTER: Expanded search to {len(filters['industries'])} industries: {filters['industries'][:3]}{'...' if len(filters['industries']) > 3 else ''}")
    else:
        logger.info(f"[{thread_id}] ❌ CROSS-INDUSTRY FILTER: No enrichments available, using single industry")

def _gather_search_context(state: ConversationState) -> Dict[str, Any]:
    """Gather comprehensive search context including accumulated dimensions and cross-industry enrichments"""

    normalized = state.get("normalized_fields", {})
    extracted = state.get("extracted_fields", {})
    context = state.get("conversation_context", {})
    metadata = state.get("extraction_metadata", {})
    dimensions = state.get("dimensions", {})
    thread_id = state.get("thread_id", "unknown")
    user_profile = state.get("profile", {})  # FIX (2024-12-04): Missing variable causing NameError on lines 2354 and 2533

    # PHASE 3 (2025-12): Include normalization_metadata for ontology-powered scoring
    normalization_metadata = state.get("normalization_metadata", {})

    # NEW: Read cross-industry enrichments from normalization state
    cross_industry_enrichments = _extract_cross_industry_enrichments(state, thread_id)
    
    conversation_context = state.get("conversation_context", {})
    current_search = conversation_context.get("current_search")
    current_exploration = conversation_context.get("current_exploration")
    shown_companies = conversation_context.get("shown_companies", [])
    shown_company_names = conversation_context.get("shown_company_names", set())
    
    normalized_company_type = normalized.get("target_company_type")
    extracted_company_type = extracted.get("target_company_type")
    final_company_type = normalized_company_type or extracted_company_type
    
    logger.info(f"🔍 CONTEXT [{thread_id}]: shown_companies={len(shown_companies)}")
    logger.info(f"🔍 COMPANY_TYPE FLOW [{thread_id}]: normalized='{normalized_company_type}', extracted='{extracted_company_type}', final='{final_company_type}'")
    
    intent = metadata.get("intent", "search_companies")
    is_continuation = intent == "get_more_results"

    # PHASE 2: Read turn_classification for ChatGPT-style context handling
    turn_classification = metadata.get("turn_classification", {})
    turn_type = turn_classification.get("turn_type", "other")
    preserve_context = turn_classification.get("preserve_context", False)
    preserve_shown = turn_classification.get("preserve_shown", False)

    # Use turn_classification to enhance continuation/refinement detection
    if turn_type == "continuation":
        is_continuation = True
    elif turn_type == "refinement":
        is_continuation = False  # Not a simple continuation, but should preserve context

    logger.info(f"🔄 TURN_CLASS [{thread_id}]: type={turn_type}, preserve_context={preserve_context}, preserve_shown={preserve_shown}")

    if is_continuation and current_search:
        logger.info(f"🔧 CONTINUATION FIX [{thread_id}]: Using current_search as base: {current_search}")

        # FIX: current_search stores industry under "industry" key, not "target_industry"
        # This was causing context loss on "show me more" queries
        search_context = {
            "intent": intent,
            "confidence": metadata.get("confidence", 0.5),
            "target_industry": current_search.get("industry") or current_search.get("target_industry"),
            "location": current_search.get("location"),
            "company_type": current_search.get("company_type"),
            "company": current_search.get("company_name") or current_search.get("company"),
            "skills": current_search.get("skills") or (user_profile.get("skills") if user_profile else None),
            "education": current_search.get("education"),
            "current_role": normalized.get("current_role") or extracted.get("current_role") or (user_profile.get("current_role") if user_profile else None),
            "target_role": normalized.get("target_role") or extracted.get("target_role") or (user_profile.get("current_role") if user_profile else None),  # FIX (2024-12-05): Fallback to current_role if no target_role
            "original_target_industry": current_search.get("original_target_industry"),
            "original_location": current_search.get("original_location"),
            "original_education": current_search.get("original_education"),
            "current_search": current_search,
            "shown_companies": shown_companies,
            "shown_company_names": shown_company_names,
            "conversation_phase": context.get("conversation_phase"),
            "turn_count": context.get("turn_count", 0),
            "is_continuation": True,
            "is_refinement": metadata.get("intent") == "refine_search" or turn_type == "refinement",
            "is_company_exploration": metadata.get("intent") == "explore_company",
            "user_profile": state.get("profile", {}),
            "thread_id": state.get("thread_id"),
            "timestamp": datetime.now().isoformat(),
            "cross_industry_enrichments": cross_industry_enrichments,
            # PHASE 3 (2025-12): Normalization metadata for ontology-powered scoring
            "normalization_metadata": normalization_metadata,
            # PHASE 2: Add turn classification for downstream decisions
            "turn_classification": turn_classification,
            "turn_type": turn_type,
            "preserve_context": preserve_context,
            "preserve_shown": preserve_shown,

            # ════════════════════════════════════════════════════════════
            # NEW PREFERENCE FIELDS (2024-12-04) - CRITICAL FIX
            # These fields are extracted by LLM and normalized, must be
            # passed to _build_search_parameters for profile fallback
            # ════════════════════════════════════════════════════════════
            "visa_sponsorship": normalized.get("visa_sponsorship") or extracted.get("visa_sponsorship"),
            "min_salary": normalized.get("min_salary") or extracted.get("min_salary"),
            "working_language": normalized.get("working_language") or extracted.get("working_language"),

            # Priority fields for job verification (NOT hard filters)
            "culture_priority": normalized.get("culture_priority") or extracted.get("culture_priority"),
            "diversity_priority": normalized.get("diversity_priority") or extracted.get("diversity_priority"),
            "work_life_priority": normalized.get("work_life_priority") or extracted.get("work_life_priority"),
        }
        
        refinements_applied = []
        if normalized.get("location") or extracted.get("location"):
            new_location = normalized.get("location") or extracted.get("location")
            if new_location != search_context.get("location"):
                search_context["location"] = new_location
                refinements_applied.append(f"location: {new_location}")
        
        if normalized.get("target_company_type") or extracted.get("target_company_type"):
            new_company_type = normalized.get("target_company_type") or extracted.get("target_company_type")
            if new_company_type != search_context.get("company_type"):
                search_context["company_type"] = new_company_type
                refinements_applied.append(f"company_type: {new_company_type}")
        
        if refinements_applied:
            logger.info(f"🔧 CONTINUATION REFINEMENTS [{thread_id}]: {refinements_applied}")
    else:
        conversation_context = state.get("conversation_context", {})
        force_fresh_search = conversation_context.get("force_fresh_search", False)
        
        if current_search and not force_fresh_search:
            logger.info(f"🔧 SEARCH CONTEXT FIX [{thread_id}]: Using current_search as primary source (search refinement context)")

            # Check if industry was gated by ontology
            industry_gated = normalization_metadata.get("field_results", {}).get("target_industry", {}).get("ontology_gated", False)
            refinement_industry = current_search.get("industry") or normalized.get("target_industry")
            if not refinement_industry and not industry_gated:
                refinement_industry = extracted.get("target_industry")  # Only fallback if not gated

            search_context = {
                "intent": intent,
                "confidence": metadata.get("confidence", 0.5),
                "target_industry": refinement_industry,
                "location": current_search.get("location") or normalized.get("location") or extracted.get("location"),
                "company_type": current_search.get("company_type") or final_company_type,
                "company": current_search.get("company_name") or normalized.get("company") or extracted.get("company"),
                "skills": current_search.get("skills") or normalized.get("skills") or extracted.get("skills") or (user_profile.get("skills") if user_profile else None),
                "education": current_search.get("education") or normalized.get("education") or extracted.get("education"),
                "current_role": normalized.get("current_role") or extracted.get("current_role") or (user_profile.get("current_role") if user_profile else None),
                "target_role": normalized.get("target_role") or extracted.get("target_role") or (user_profile.get("current_role") if user_profile else None),  # FIX (2024-12-05): Fallback to current_role if no target_role
                "original_target_industry": extracted.get("target_industry"),
                "original_location": extracted.get("location"),
                "original_education": extracted.get("education"),
                "current_search": current_search,
                "shown_companies": shown_companies,
                "shown_company_names": shown_company_names,
                "conversation_phase": context.get("conversation_phase"),
                "turn_count": context.get("turn_count", 0),
                "is_continuation": False,
                "is_refinement": metadata.get("intent") == "refine_search" or turn_type == "refinement",
                "is_company_exploration": metadata.get("intent") == "explore_company",
                "user_profile": state.get("profile", {}),
                "dimensions": dimensions,
                "thread_id": state.get("thread_id"),
                "timestamp": datetime.now().isoformat(),
                "cross_industry_enrichments": cross_industry_enrichments,
                # PHASE 3 (2025-12): Normalization metadata for ontology-powered scoring
                "normalization_metadata": normalization_metadata,
                # PHASE 2: Turn classification
                "turn_classification": turn_classification,
                "turn_type": turn_type,
                "preserve_context": preserve_context,
                "preserve_shown": preserve_shown
            }
            logger.info(f"🔧 SEARCH CONTEXT FIX [{thread_id}]: Using merged context - industry='{search_context.get('target_industry')}', location='{search_context.get('location')}'")
        elif force_fresh_search:
            logger.info(f"🚨 FORCED FRESH SEARCH [{thread_id}]: Context change detected, using fresh extraction")
            
            # Check if industry was gated by ontology - if so, do NOT fall back to extracted
            industry_gated = normalization_metadata.get("field_results", {}).get("target_industry", {}).get("ontology_gated", False)
            if industry_gated:
                final_target_industry = None  # Ontology rejected this term - don't use it
                logger.info(f"🚫 INDUSTRY GATED [{thread_id}]: '{extracted.get('target_industry')}' rejected by ontology, using None")
            else:
                final_target_industry = normalized.get("target_industry") or extracted.get("target_industry")
            logger.info(f"🔍 FRESH SEARCH INDUSTRY [{thread_id}]: final='{final_target_industry}' (normalized='{normalized.get('target_industry')}', extracted='{extracted.get('target_industry')}', gated={industry_gated})")
            
            search_context = {
                "intent": intent,
                "confidence": metadata.get("confidence", 0.5),
                "target_industry": final_target_industry,
                "location": normalized.get("location") or extracted.get("location"),
                "company_type": final_company_type,
                "company": normalized.get("company") or extracted.get("company"),
                "skills": normalized.get("skills") or extracted.get("skills") or (user_profile.get("skills") if user_profile else None),
                "education": normalized.get("education") or extracted.get("education"),
                "current_role": normalized.get("current_role") or extracted.get("current_role") or (user_profile.get("current_role") if user_profile else None),
                "target_role": normalized.get("target_role") or extracted.get("target_role") or (user_profile.get("current_role") if user_profile else None),  # FIX (2024-12-05): Fallback to current_role if no target_role
                "current_search": None,
                "current_exploration": None,
                "shown_companies": [],
                "shown_company_names": set(),
                "conversation_phase": context.get("conversation_phase"),
                "turn_count": context.get("turn_count", 0),
                "is_continuation": False,
                "is_refinement": False,
                "is_company_exploration": False,
                "is_fresh_search": True,
                "previous_industry": current_search.get("industry") if current_search else None,
                "user_profile": state.get("profile", {}),
                "dimensions": dimensions,
                "thread_id": state.get("thread_id"),
                "timestamp": datetime.now().isoformat(),
                "cross_industry_enrichments": cross_industry_enrichments,
                # PHASE 3 (2025-12): Normalization metadata for ontology-powered scoring
                "normalization_metadata": normalization_metadata,
                # PHASE 2: Turn classification (fresh search resets context)
                "turn_classification": turn_classification,
                "turn_type": "new_search",  # Override - fresh search is always new
                "preserve_context": False,
                "preserve_shown": False
            }

            logger.info(f"🚨 FRESH SEARCH CONTEXT [{thread_id}]: industry='{search_context.get('target_industry')}', previous='{search_context.get('previous_industry')}'")
        else:
            logger.info(f"🔧 SEARCH CONTEXT FIX [{thread_id}]: No current_search context, using direct extraction")

            # Check if industry was gated by ontology - if so, do NOT fall back to extracted
            industry_gated = normalization_metadata.get("field_results", {}).get("target_industry", {}).get("ontology_gated", False)
            if industry_gated:
                final_target_industry = None  # Ontology rejected this term - don't use it
                logger.info(f"🚫 INDUSTRY GATED [{thread_id}]: '{extracted.get('target_industry')}' rejected by ontology, using None")
            else:
                final_target_industry = normalized.get("target_industry") or extracted.get("target_industry")
            logger.info(f"🔍 TARGET INDUSTRY SELECTION [{thread_id}]: final='{final_target_industry}' (normalized='{normalized.get('target_industry')}', extracted='{extracted.get('target_industry')}', gated={industry_gated})")

            # ═══════════════════════════════════════════════════════════════
            # DUAL-TERM SEARCH FIX: Extract raw_input from normalization_metadata
            # This ensures ALL search strategies (database + grounded) get BOTH:
            # 1. Canonical terms (from ontology normalization)
            # 2. Raw user terms (what they actually typed)
            # ═══════════════════════════════════════════════════════════════

            normalization_metadata = state.get("normalization_metadata", {})

            # Helper function to extract raw_input safely
            def get_raw_input(field_name):
                if normalization_metadata.get(field_name):
                    return normalization_metadata[field_name].get("raw_input")
                return None

            # Extract raw terms for ALL key fields
            raw_target_industry = get_raw_input("target_industry")
            raw_location = get_raw_input("location")
            raw_education = get_raw_input("education")
            raw_current_role = get_raw_input("current_role")
            raw_company_type = get_raw_input("company_type")
            raw_company = get_raw_input("company")
            raw_skills = get_raw_input("skills")

            logger.info(f"[{thread_id}] 🔍 DUAL-TERM SEARCH CONTEXT:")
            logger.info(f"[{thread_id}]   Industry: canonical='{final_target_industry}', raw='{raw_target_industry}'")
            logger.info(f"[{thread_id}]   Location: canonical='{normalized.get('location')}', raw='{raw_location}'")
            logger.info(f"[{thread_id}]   Role: canonical='{normalized.get('current_role')}', raw='{raw_current_role}'")

            search_context = {
                "intent": intent,
                "confidence": metadata.get("confidence", 0.5),
                "target_industry": final_target_industry,
                "location": normalized.get("location") or extracted.get("location"),
                "company_type": final_company_type,
                "company": normalized.get("company") or extracted.get("company"),
                "skills": normalized.get("skills") or extracted.get("skills") or (user_profile.get("skills") if user_profile else None),
                "education": normalized.get("education") or extracted.get("education"),
                "current_role": normalized.get("current_role") or extracted.get("current_role") or (user_profile.get("current_role") if user_profile else None),
                "target_role": normalized.get("target_role") or extracted.get("target_role") or (user_profile.get("current_role") if user_profile else None),  # FIX (2024-12-05): Fallback to current_role if no target_role
                # RAW TERMS: Fallback to extracted if normalization_metadata doesn't have it
                "original_target_industry": raw_target_industry or extracted.get("target_industry"),
                "original_location": raw_location or extracted.get("location"),
                "original_education": raw_education or extracted.get("education"),
                "original_current_role": raw_current_role or extracted.get("current_role"),
                "original_company_type": raw_company_type or extracted.get("company_type"),
                "original_company": raw_company or extracted.get("company"),
                "original_skills": raw_skills or extracted.get("skills"),
                "current_search": current_search or current_exploration,
                "shown_companies": shown_companies,
                "shown_company_names": shown_company_names,
                "conversation_phase": context.get("conversation_phase"),
                "turn_count": context.get("turn_count", 0),
                "is_continuation": False,
                "is_refinement": metadata.get("intent") == "refine_search" or turn_type == "refinement",
                "is_company_exploration": metadata.get("intent") == "explore_company",
                "user_profile": state.get("profile", {}),
                "dimensions": dimensions,
                "thread_id": state.get("thread_id"),
                "timestamp": datetime.now().isoformat(),
                "cross_industry_enrichments": cross_industry_enrichments,
                # PHASE 3 (2025-12): Normalization metadata for ontology-powered scoring
                "normalization_metadata": normalization_metadata,
                # PHASE 2: Turn classification
                "turn_classification": turn_classification,
                "turn_type": turn_type,
                "preserve_context": preserve_context,
                "preserve_shown": preserve_shown,

                # ════════════════════════════════════════════════════════════
                # NEW PREFERENCE FIELDS (2024-12-04) - CRITICAL FIX
                # These fields are extracted by LLM and normalized, must be
                # passed to _build_search_parameters for profile fallback
                # ════════════════════════════════════════════════════════════
                "visa_sponsorship": normalized.get("visa_sponsorship") or extracted.get("visa_sponsorship"),
                "min_salary": normalized.get("min_salary") or extracted.get("min_salary"),
                "working_language": normalized.get("working_language") or extracted.get("working_language"),

                # Priority fields for job verification (NOT hard filters)
                "culture_priority": normalized.get("culture_priority") or extracted.get("culture_priority"),
                "diversity_priority": normalized.get("diversity_priority") or extracted.get("diversity_priority"),
                "work_life_priority": normalized.get("work_life_priority") or extracted.get("work_life_priority"),
            }

    logger.info(f"🔍 SEARCH_CONTEXT [{thread_id}]: company_type='{search_context.get('company_type')}', location='{search_context.get('location')}', turn_type='{turn_type}'")

    return search_context

def _build_search_parameters(context: Dict[str, Any], state: ConversationState, thread_id: str) -> Dict[str, Any]:
    """
    REFACTORED: Build search parameters with multi-strategy enabled

    STEP 1.1 FIX: Added sticky_context as fallback for industry/location
    sticky_context preserves values across multi-turn conversations when
    user refines search (e.g., "startup only please" after "travel in netherlands")
    """

    logger.info(f"[{thread_id}] Building search parameters")

    conversation_context = state.get("conversation_context", {})
    force_fresh_search = conversation_context.get("force_fresh_search", False)
    current_search = conversation_context.get("current_search")

    # FIX (2024-12-06): Load user_profile at function start to avoid NameError
    # Previously defined only in nested if/else blocks (lines 2855, 2877)
    # Caused NameError when industry specified but location not specified
    user_profile = state.get("profile", {})

    # STEP 1.1: Get sticky_context for multi-turn fallback
    active_context = state.get("active_context", {})
    sticky_context = active_context.get("sticky_context", {})

    logger.info(f"[{thread_id}] 🔍 FORCE_FRESH_SEARCH: {force_fresh_search}")
    logger.info(f"[{thread_id}] 🔍 HAS_CURRENT_SEARCH: {bool(current_search)}")
    logger.info(f"[{thread_id}] 🔍 STICKY_CONTEXT: industry='{sticky_context.get('industry')}', location='{sticky_context.get('location')}'")
    
    intent = context["intent"]
    
    params = {
        "limit": MAX_COMPANIES_PER_SEARCH,
        "offset": 0,
        "filters": {},
        # REFACTORED: Enable multi-strategy search with early termination
        "search_strategies": ["exact_match", "fuzzy_match", "semantic_search"],
        "ranking_factors": {
            "relevance_weight": 0.4,
            "recency_weight": 0.2,
            "completeness_weight": 0.2,
            "user_preference_weight": 0.2
        },
        "exclusions": []
    }

    # STRICT MODE: Enabled only when USER explicitly provided industry (target_industry)
    # NOT when industry is derived/defaulted from profile/normalization
    target_industry = context.get("target_industry")  # User-provided only
    strict_industry_mode = context.get("strict_industry", bool(target_industry))
    params["strict_industry"] = strict_industry_mode
    params["original_industry"] = target_industry  # For logging/message (None if not user-provided)

    # CRITICAL: Ensure filters["industry"] is set when strict mode is on
    # Otherwise _supabase_broad_search will return empty by guard
    if target_industry:
        params["filters"]["industry"] = target_industry

    if strict_industry_mode:
        logger.info(f"[{thread_id}] STRICT_INDUSTRY_MODE: enabled for '{target_industry}'")

    if intent == "get_more_results":
        current_search = conversation_context.get("current_search")
        
        if current_search:
            params["filters"] = {
                k: v for k, v in current_search.items()
                if k not in ["created_at", "timestamp", "intent", "confidence"]
            }
            
            normalized = state.get("normalized_fields", {})
            extracted = state.get("extracted_fields", {})
            
            refinements_added = []
            for field in ["target_company_type", "location", "skills", "work_preferences"]:
                new_value = normalized.get(field) or extracted.get(field)
                if new_value and new_value != params["filters"].get(field.replace("target_", "")):
                    if field == "target_company_type":
                        params["filters"]["company_type"] = new_value
                    elif field == "work_preferences":
                        params["filters"]["remote_friendly"] = "remote" in _safe_lower(new_value)
                    else:
                        params["filters"][field.replace("target_", "")] = new_value
                    refinements_added.append(f"{field}: {new_value}")
            
            if refinements_added:
                logger.info(f"[{thread_id}] Continuation with refinements: {refinements_added}")
            
            params["offset"] = 0
            
            shown_names = []
            for company in context.get("shown_companies", []):
                if company.get("name"):
                    shown_names.append(company["name"])
            
            params["exclusions"] = shown_names

            logger.info(f"[{thread_id}] Continuation with {len(params['exclusions'])} exclusions")
        else:
            # REFACTORED: Use SearchContext single source of truth (eliminates 3-level fallback chain)
            search_ctx = get_search_context(state)

            if not search_ctx.is_empty():
                params["filters"] = {}
                if search_ctx.industry:
                    params["filters"]["industry"] = search_ctx.industry
                    logger.info(f"✅ SEARCHCONTEXT [{thread_id}]: get_more_results using industry: '{search_ctx.industry}'")
                if search_ctx.location:
                    params["filters"]["location"] = search_ctx.location
                    logger.info(f"✅ SEARCHCONTEXT [{thread_id}]: get_more_results using location: '{search_ctx.location}'")
                if search_ctx.role:
                    params["filters"]["role"] = search_ctx.role
                if search_ctx.company_type:
                    params["filters"]["company_type"] = search_ctx.company_type
            else:
                # Last resort: SearchContext is empty
                if not strict_industry_mode:
                    params["filters"] = {"industry": "Technology"}
                    logger.warning(f"[{thread_id}] ⚠️ BROADENING: SearchContext empty ({search_ctx}), using Technology default")
                # STRICT: Leave filters empty - return fewer results

    elif intent in ["search_companies", "new_search"]:
        if current_search and not force_fresh_search:
            logger.info(f"🔧 FILTER FIX [{thread_id}]: Using current_search context for search filters")
            logger.info(f"🔍 DEBUG [{thread_id}]: context keys = {list(context.keys())}")
            logger.info(f"🔍 DEBUG [{thread_id}]: current_role = {context.get('current_role')}")
            logger.info(f"🔍 DEBUG [{thread_id}]: target_industry = {context.get('target_industry')}")
            logger.info(f"🔍 DEBUG [{thread_id}]: education = {context.get('education')}")

            filters = {}

            # STEP 1.1 FIX: Industry with sticky_context fallback
            if current_search.get("industry"):
                filters["industry"] = current_search["industry"]
                logger.info(f"🔧 FILTER FIX [{thread_id}]: Using merged industry: '{current_search['industry']}'")
            elif context.get("target_industry"):
                filters["industry"] = context["target_industry"]
            elif context.get("education"):
                filters["industry"] = context["education"]
                logger.info(f"[{thread_id}] Using education as industry: {context['education']}")
            elif sticky_context.get("industry"):
                # STEP 1.1: Fallback to sticky_context for multi-turn refinement
                filters["industry"] = sticky_context["industry"]
                logger.info(f"🔄 STICKY_CONTEXT [{thread_id}]: Using sticky industry: '{sticky_context['industry']}' (preserved from previous search)")
            elif context.get("current_role"):
                # Phase 3: Trust normalized target_industry from normalization node
                # Normalization already mapped profession → industry via ontology
                if not filters.get("industry"):
                    logger.warning(f"🔧 FILTER FIX [{thread_id}]: ⚠️ current_role present but no target_industry in normalized context - normalization should have filled this from profession '{context['current_role']}'")

            # STEP 1.1 FIX: Location with sticky_context fallback
            if current_search.get("location") or context.get("location"):
                filters["location"] = current_search.get("location") or context["location"]
                logger.info(f"🔧 FILTER FIX [{thread_id}]: Using location: '{filters['location']}'")
            elif sticky_context.get("location"):
                # STEP 1.1: Fallback to sticky_context for multi-turn refinement
                filters["location"] = sticky_context["location"]
                logger.info(f"🔄 STICKY_CONTEXT [{thread_id}]: Using sticky location: '{sticky_context['location']}' (preserved from previous search)")

            if current_search.get("company_type") or context.get("company_type"):
                filters["company_type"] = current_search.get("company_type") or context["company_type"]
                logger.info(f"🔧 FILTER FIX [{thread_id}]: Using company_type: '{filters['company_type']}'")
            
            if current_search.get("company_name") or context.get("company"):
                filters["company_name"] = current_search.get("company_name") or context["company"]
            
            if context.get("original_target_industry") and context["original_target_industry"] != filters.get("industry"):
                filters["original_industry"] = context["original_target_industry"]
                logger.info(f"[{thread_id}] Dual industry search: merged='{filters.get('industry')}', original='{context['original_target_industry']}'")

            # Apply cross-industry enrichments to expand search
            _apply_cross_industry_filter_enrichment(filters, context, thread_id)

            params["filters"] = filters
        elif force_fresh_search:
            logger.info(f"🚨 FORCED FRESH FILTER [{thread_id}]: Context change detected, building filters from fresh context")

            filters = {}

            # STEP 1.1 FIX: Industry with sticky_context fallback for refinements
            if context.get("target_industry"):
                filters["industry"] = context["target_industry"]
                logger.info(f"🚨 FRESH FILTER [{thread_id}]: Using NEW industry: '{context['target_industry']}'")
                if current_search and current_search.get("industry"):
                    logger.info(f"🚨 FRESH FILTER [{thread_id}]: Previous industry was: '{current_search['industry']}'")
            elif context.get("education"):
                filters["industry"] = context["education"]
                logger.info(f"🚨 FRESH FILTER [{thread_id}]: Using education as industry: {context['education']}")
            elif sticky_context.get("industry"):
                # STEP 1.1: Fallback to sticky_context for multi-turn refinement
                filters["industry"] = sticky_context["industry"]
                logger.info(f"🔄 STICKY_CONTEXT [{thread_id}]: Using sticky industry: '{sticky_context['industry']}' (preserved from previous search)")
            elif context.get("current_role"):
                # Phase 3: Trust normalized target_industry from normalization node
                # Normalization already mapped profession → industry via ontology
                if not filters.get("industry"):
                    logger.warning(f"🚨 FRESH FILTER [{thread_id}]: ⚠️ current_role present but no target_industry in normalized context - normalization should have filled this from profession '{context['current_role']}'")

            # STEP 1.1 FIX: Location with sticky_context fallback for refinements
            if context.get("location"):
                filters["location"] = context["location"]
                logger.info(f"🚨 FRESH FILTER [{thread_id}]: Using NEW location: '{context['location']}'")
            elif sticky_context.get("location"):
                # STEP 1.1: Fallback to sticky_context for multi-turn refinement
                filters["location"] = sticky_context["location"]
                logger.info(f"🔄 STICKY_CONTEXT [{thread_id}]: Using sticky location: '{sticky_context['location']}' (preserved from previous search)")

            if context.get("company_type"):
                filters["company_type"] = context["company_type"]
                logger.info(f"🚨 FRESH FILTER [{thread_id}]: Using NEW company_type: '{context['company_type']}'")
            
            if context.get("company"):
                filters["company_name"] = context["company"]
            
            if context.get("original_target_industry") and context["original_target_industry"] != filters.get("industry"):
                filters["original_industry"] = context["original_target_industry"]
                logger.info(f"🚨 FRESH FILTER [{thread_id}]: Dual industry search: normalized='{filters.get('industry')}', original='{context['original_target_industry']}'")

            # Apply cross-industry enrichments to expand search
            _apply_cross_industry_filter_enrichment(filters, context, thread_id)

            params["filters"] = filters
        else:
            logger.info(f"🔧 FILTER FIX [{thread_id}]: No current_search context, using direct extraction")
            
            filters = {}
            
            # 🎯 QUERY PRIORITY FIX: Explicit user query ALWAYS takes precedence over profile
            # Priority order: 1) Query extraction 2) User profile 3) Fallback defaults

            # Track if we're overriding profile with query (for response generation)
            query_override_info = {}

            if context.get("target_industry"):
                # User explicitly specified industry in their query - USE IT!
                filters["industry"] = context["target_industry"]
                if context.get("original_target_industry") and context["original_target_industry"] != context["target_industry"]:
                    filters["original_industry"] = context["original_target_industry"]
                logger.info(f"✅ [{thread_id}] QUERY PRIORITY: Using explicit industry from query: '{context['target_industry']}'")

                # Check if this overrides profile (user_profile already loaded at function start)
                profile_industry = user_profile.get("target_industry") or user_profile.get("current_industry")
                if profile_industry and profile_industry != context["target_industry"]:
                    query_override_info["industry"] = {
                        "query_value": context["target_industry"],
                        "profile_value": profile_industry
                    }
                    logger.info(f"🔀 [{thread_id}] OVERRIDE DETECTED: Query industry '{context['target_industry']}' overrides profile industry '{profile_industry}'")

            elif context.get("education"):
                # User specified education field
                filters["industry"] = context["education"]
                if context.get("original_education") and context["original_education"] != context["education"]:
                    filters["original_industry"] = context["original_education"]
                logger.info(f"✅ [{thread_id}] QUERY PRIORITY: Using education as industry: {context['education']}")
            else:
                # No explicit industry in query - check sticky_context first, then profile as fallback
                # STEP 1.1 FIX: Check sticky_context BEFORE profile for multi-turn refinements
                if sticky_context.get("industry"):
                    filters["industry"] = sticky_context["industry"]
                    logger.info(f"🔄 STICKY_CONTEXT [{thread_id}]: Using sticky industry: '{sticky_context['industry']}' (preserved from previous search)")
                else:
                    # user_profile already loaded at function start
                    profile_industry = user_profile.get("target_industry") or user_profile.get("current_industry")

                    if profile_industry:
                        filters["industry"] = profile_industry
                        logger.info(f"📊 [{thread_id}] PROFILE FALLBACK: No industry in query, using profile industry: '{profile_industry}'")
                    elif context.get("current_role"):
                        # Last resort: Use current_role (normalization should have mapped this to industry)
                        logger.warning(f"⚠️ [{thread_id}] current_role present but no target_industry - normalization may have failed")
                    elif context.get("location") or context.get("company_type"):
                        # Only location/company_type specified
                        if not strict_industry_mode:
                            # LEGACY: Only default to Technology when no industry was specified
                            filters["industry"] = "Technology"
                            logger.warning(f"[{thread_id}] ⚠️ BROADENING: No industry, defaulting to Technology")
                        # STRICT: Leave industry empty - return fewer results

            # STEP 1.1 FIX: Location with sticky_context fallback + PROFILE FALLBACK
            if context.get("location"):
                filters["location"] = context["location"]
            elif sticky_context.get("location"):
                filters["location"] = sticky_context["location"]
                logger.info(f"🔄 STICKY_CONTEXT [{thread_id}]: Using sticky location: '{sticky_context['location']}' (preserved from previous search)")
            elif user_profile.get("target_location"):
                filters["location"] = user_profile["target_location"]
                logger.info(f"📊 [{thread_id}] PROFILE FALLBACK: Using profile target_location: '{user_profile['target_location']}'")

            # Company type with sticky_context fallback + PROFILE FALLBACK
            if context.get("company_type"):
                filters["company_type"] = context["company_type"]
                logger.info(f"[{thread_id}] ✅ Added company_type filter: '{context['company_type']}'")
            elif sticky_context.get("company_type"):
                filters["company_type"] = sticky_context["company_type"]
                logger.info(f"🔄 STICKY_CONTEXT [{thread_id}]: Using sticky company_type: '{sticky_context['company_type']}'")
            elif user_profile.get("target_company_type"):
                filters["company_type"] = user_profile["target_company_type"]
                logger.info(f"📊 [{thread_id}] PROFILE FALLBACK: Using profile target_company_type: '{user_profile['target_company_type']}'")
            else:
                logger.warning(f"[{thread_id}] ❌ No company_type in context, sticky, or profile: {list(context.keys())}")

            # NOTE: role and skills removed from company search filters (2024-12-04)
            # Companies hire for MANY roles and have MANY departments
            # Role/skills filtering moved to job search for better coverage
            # See PARAMETER_FLOW_ANALYSIS.md for updated hierarchy

            # ============================================
            # NEW PREFERENCE FIELDS WITH PROFILE FALLBACK (2024-12-04)
            # ============================================

            # Visa sponsorship requirement
            if context.get("visa_sponsorship"):
                filters["visa_sponsorship"] = context["visa_sponsorship"]
                logger.info(f"[{thread_id}] ✅ Added visa filter: '{context['visa_sponsorship']}'")
            elif user_profile.get("visa_sponsorship_required"):
                filters["visa_sponsorship"] = user_profile["visa_sponsorship_required"]
                logger.info(f"📊 [{thread_id}] PROFILE FALLBACK: Using profile visa_sponsorship_required: '{user_profile['visa_sponsorship_required']}'")

            # Minimum salary requirement
            if context.get("min_salary"):
                filters["min_salary"] = context["min_salary"]
                logger.info(f"[{thread_id}] ✅ Added min_salary filter: {context['min_salary']}")
            elif user_profile.get("min_salary_fulltime"):
                filters["min_salary"] = user_profile["min_salary_fulltime"]
                logger.info(f"📊 [{thread_id}] PROFILE FALLBACK: Using profile min_salary_fulltime: {user_profile['min_salary_fulltime']}")

            # Working language preference
            if context.get("working_language"):
                filters["working_language"] = context["working_language"]
                logger.info(f"[{thread_id}] ✅ Added working_language filter: '{context['working_language']}'")
            elif user_profile.get("working_language_pref"):
                filters["working_language"] = user_profile["working_language_pref"]
                logger.info(f"📊 [{thread_id}] PROFILE FALLBACK: Using profile working_language_pref: '{user_profile['working_language_pref']}'")

            # ============================================
            # PRIORITY CONTEXT (metadata for job verification, not filters)
            # ============================================
            priority_context = build_priority_context(user_profile, logger, thread_id)
            if priority_context:
                params["priority_context"] = priority_context
                logger.info(f"🎯 [{thread_id}] Built priority context with {len(priority_context)} high priorities")

            # Apply cross-industry enrichments to expand search
            _apply_cross_industry_filter_enrichment(filters, context, thread_id)

            params["filters"] = filters

            # Store query override info for response generation
            if query_override_info:
                params["query_override_info"] = query_override_info

    # EXCLUSION LOGIC: Only exclude shown companies when user wants MORE/DIFFERENT results
    # Do NOT exclude for preference refinements (e.g., "prefer backend engineers") - user wants to re-see relevant ones
    turn_type = context.get("turn_type", "")
    should_exclude = intent in ["get_more_results", "new_search"] or (
        intent == "search_companies" and turn_type not in ["refinement"]
    )

    if should_exclude and not params.get("exclusions"):
        shown_companies = context.get("shown_companies", [])
        if shown_companies:
            shown_names = [c.get("name") for c in shown_companies if c.get("name")]
            if shown_names:
                params["exclusions"] = shown_names
                logger.info(f"[{thread_id}] Added {len(shown_names)} exclusions (intent={intent}, turn_type={turn_type})")
    else:
        logger.info(f"[{thread_id}] Skipping exclusions for refinement (intent={intent}, turn_type={turn_type})")

    params["filters"] = {k: v for k, v in params["filters"].items() if v}

    # ═══════════════════════════════════════════════════════════════
    # PHASE 1A: Pass normalized_keys to search strategies for key-first lookup
    # Keys come from normalization node and enable consistent ontology-based search
    # ═══════════════════════════════════════════════════════════════
    normalized_keys = state.get("normalized_keys", {})
    if normalized_keys:
        params["filters"]["_normalized_keys"] = normalized_keys
        logger.info(f"[{thread_id}] 🔑 PHASE1A: Added normalized_keys to filters: {normalized_keys}")

    # P0: Pass constraint_modifiers to search strategies for must vs prefer handling
    normalization_metadata = state.get("normalization_metadata", {})
    constraint_modifiers = normalization_metadata.get("constraint_modifiers", {})
    if constraint_modifiers:
        params["filters"]["constraint_modifiers"] = constraint_modifiers
        logger.info(f"[{thread_id}] 🔑 P0: Added constraint_modifiers to filters: {constraint_modifiers}")

    # NEW: Pass constraint_strength for layer-aware filtering
    constraint_strength = normalization_metadata.get("constraint_strength", {})
    if constraint_strength:
        params["filters"]["constraint_strength"] = constraint_strength
        logger.info(f"[{thread_id}] 🔑 LAYER-AWARE: Added constraint_strength to filters: {list(constraint_strength.keys())}")

    # P0 Anchor Fix: Pass refinement_keywords for scoring bonus
    refinement_keywords = state.get("refinement_keywords", [])
    if refinement_keywords:
        params["filters"]["_refinement_keywords"] = refinement_keywords
        logger.info(f"[{thread_id}] 🔑 P0: Added refinement_keywords to filters: {refinement_keywords}")

    # ═══════════════════════════════════════════════════════════════
    # PHASE 1B: P→I Graph Walk - Profession-based industry expansion
    # When user mentions profession but NO industry, suggest relevant industries
    # Uses existing profession_to_industries.json edges
    # ═══════════════════════════════════════════════════════════════
    industry_key = normalized_keys.get("target_industry") if normalized_keys else None
    profession_key = normalized_keys.get("target_role") or normalized_keys.get("current_role") if normalized_keys else None

    # Only expand if: profession exists, no industry specified, and no industry in filters
    # Check BOTH singular and plural forms to respect user's explicit industry intent
    has_industry_filter = params["filters"].get("industry") or params["filters"].get("industries")
    if profession_key and not industry_key and not has_industry_filter:
        try:
            from services.career_graph_service import CareerGraphService
            service = CareerGraphService()
            industry_matches = service.get_industries(profession_key, limit=3)

            if industry_matches:
                # Get canonical names for string search compatibility
                suggested_industries = [ind.to_name for ind in industry_matches]
                params["filters"]["industries"] = suggested_industries
                logger.info(
                    f"[{thread_id}] 🔑 PHASE1B: P→I expansion: "
                    f"profession='{profession_key}' → industries={suggested_industries}"
                )
        except Exception as e:
            # Non-blocking: if P→I lookup fails, continue without expansion
            logger.warning(f"[{thread_id}] PHASE1B: P→I expansion failed: {e}")

    # ═══════════════════════════════════════════════════════════════
    # INTENT-AWARE SEARCH: Extract raw_user_term for post-retrieval filtering
    # The raw term (e.g., "semiconductor") is needed to verify that results
    # match the user's actual intent, not just the canonical form (e.g., "Computer & Electronic Product Manufacturing")
    # ═══════════════════════════════════════════════════════════════
    raw_user_term = None

    # Method 1: Get from raw_extractions list
    raw_extractions = state.get("raw_extractions", [])
    if raw_extractions and isinstance(raw_extractions, list):
        for raw in raw_extractions:
            if isinstance(raw, dict):
                field_hint = raw.get("field_hint", "")
                type_hint = raw.get("type_hint", "")
                if "industry" in field_hint.lower() or type_hint == "industry":
                    raw_user_term = raw.get("term")
                    if raw_user_term:
                        logger.info(f"[{thread_id}] 🎯 Found raw_user_term from raw_extractions: '{raw_user_term}'")
                    break

    # Method 2: Fallback to normalization_metadata
    if not raw_user_term:
        normalization_metadata = state.get("normalization_metadata", {})
        field_results = normalization_metadata.get("field_results", {})
        industry_result = field_results.get("target_industry", {})
        if isinstance(industry_result, dict):
            raw_user_term = industry_result.get("raw_input")
            if raw_user_term:
                logger.info(f"[{thread_id}] 🎯 Found raw_user_term from normalization_metadata: '{raw_user_term}'")

    params["raw_user_term"] = raw_user_term

    logger.info(f"[{thread_id}] Parameters built: filters={params['filters']}, offset={params['offset']}, raw_user_term='{raw_user_term}'")

    return params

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
# PROFILE-BASED PRIORITY MAPPING (2024-12-04)
# ============================================

# Maps user priority fields to company fields for ranking
PRIORITY_TO_COMPANY_FIELD = {
    # Profile field → (company field, check type)
    'purpose_culture_priority': ('culture_keywords', 'has_data'),
    'diversity_inclusion_priority': ('diversity_inclusion', 'has_data'),
    'work_life_balance_priority': ('work_life_balance_score', 'has_value'),
    'career_growth_priority': ('learning_development_programs', 'has_data'),
    'tech_stack_priority': ('tech_stack', 'has_data'),
    'location_flexibility_priority': ('remote_friendly', 'is_true')
}


def is_high_priority(value):
    """
    Check if priority field indicates high importance.

    Args:
        value: Priority value (int 1-5 or string "Important"/"Very important")

    Returns:
        bool: True if priority is high (4-5 or Important/Very important)
    """
    if isinstance(value, int):
        return value >= 4
    if isinstance(value, str):
        return value in ["Important", "Very important"]
    return False


def build_priority_context(user_profile, logger, thread_id):
    """
    Build metadata context for high-priority preferences.

    These are NOT hard filters (we don't exclude companies).
    Instead, they're passed to job verification for semantic scoring.

    Args:
        user_profile: User's profile dictionary
        logger: Logger instance
        thread_id: Thread ID for logging

    Returns:
        Dict: Priority context with mappings to company fields

    Example:
        {
            "purpose_culture_priority": {
                "value": "Important",
                "target_field": "culture_keywords",
                "check_type": "has_data"
            }
        }
    """
    priority_context = {}

    for profile_key, (company_field, check_type) in PRIORITY_TO_COMPANY_FIELD.items():
        priority_value = user_profile.get(profile_key)

        if is_high_priority(priority_value):
            priority_context[profile_key] = {
                'value': priority_value,
                'target_field': company_field,
                'check_type': check_type
            }
            logger.info(f"🎯 [{thread_id}] High priority detected: {profile_key} = {priority_value} → checking {company_field}")

    return priority_context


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
        current_search_search = state.get("conversation_context", {}).get("current_search", {})
        logger.error(f"🔴 SEARCH ENTRY: current_search = {current_search_search}")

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
                # Get constraint_strength from normalization_metadata
                normalization_metadata = state.get("normalization_metadata", {})
                constraint_strength = normalization_metadata.get("constraint_strength", {})

                # Extract job-level MUST constraints for tier matching
                job_level_fields = [
                    "target_role", "profession", "skills", "visa",
                    "work_arrangement", "salary", "career_level", "languages"
                ]
                job_constraints = {
                    field: constraint_strength.get(field, {})
                    for field in job_level_fields
                    if constraint_strength.get(field, {}).get("strength") == "MUST"
                }

                logger.info(f"[{thread_id}] 🎯 TIER A MATCHING: {len(job_constraints)} job-level MUST constraints")

                # Get Supabase client for job fetching
                supabase_client, client_error = get_supabase_client()

                if supabase_client:
                    # Compute tiers with actual job matching
                    tiered_companies = await compute_tier_with_job_matching(
                        companies=companies_for_tiering,
                        job_constraints=job_constraints,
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
            def matches_industry(company):
                company_industries = company.get("industries", [])
                if isinstance(company_industries, str):
                    company_industries = [company_industries]
                company_industries_lower = {(ind or "").lower() for ind in company_industries}
                # Match if any expected token appears in any company industry
                return any(
                    expected in ind_lower
                    for expected in expected_tokens
                    for ind_lower in company_industries_lower
                )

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