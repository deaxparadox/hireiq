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
from utils.state_validation import validate_state, StateCorruptionError
from services.company_validation_service import validation_service
from config.settings import settings
from typing import Dict, Any, List, Optional, Tuple
import json
import logging
import os
import time
from supabase import create_client, Client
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
from graph.nodes.search.config import (
    MAX_COMPANIES_PER_SEARCH,
    DIMENSION_SCORING_WEIGHTS,
    DIMENSION_SCORING_CONFIG,
    SCORING_CONFIG,
    MATCHING_THRESHOLDS,
    SEARCH_STRATEGIES,
    PERFORMANCE_THRESHOLDS,
    LLM_GENERATION_BASE_PROMPT,
    COMPANY_TYPE_CONSTRAINTS
)

# ============================================
# MODULAR IMPORTS (Phase: Break up search.py)
# ============================================
# These modules were extracted from this file to improve maintainability.
# The functions below re-export from these modules for backward compatibility.

# Import utility functions
from graph.nodes.search.utils import (
    safe_lower,
    safe_str,
    normalize_company_name,
    get_supabase_client,
    calculate_semantic_similarity_batch,
    build_semantic_query,
    apply_location_filter,
    apply_enriched_filters,
    deduplicate_companies,
    SEMANTIC_SIMILARITY_WEIGHT
)

# Import scoring functions
from graph.nodes.search.scoring import (
    adjust_weights_by_priorities,
    calculate_enriched_score,
    calculate_dimension_alignment,
    calculate_multi_dimensional_score,
    calculate_profile_alignment_bonus,
    determine_match_quality,
    generate_score_explanation,
    generate_comprehensive_explanation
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
        if filters.get("min_hiring_intent"):
            query = query.gte("hiring_intent_score", filters["min_hiring_intent"])
            logger.info(f"  ✓ min_hiring_intent: {filters['min_hiring_intent']}")

        # Filter by layoff risk (exclude high-risk companies)
        if filters.get("exclude_high_layoff_risk") and filters["exclude_high_layoff_risk"]:
            # Layoff risk score: lower is better (0.0-1.0 scale)
            query = query.lte("layoff_risk_score", 0.5)
            logger.info(f"  ✓ exclude_high_layoff_risk filter applied")

        # Filter by overall sentiment
        if filters.get("min_sentiment"):
            sentiment_value = filters["min_sentiment"]
            # Assuming sentiment is positive/neutral/negative
            if sentiment_value == "positive":
                query = query.eq("overall_sentiment", "positive")
                logger.info(f"  ✓ sentiment filter: positive only")

        # Filter by diversity & inclusion presence
        if filters.get("has_diversity_metrics") and filters["has_diversity_metrics"]:
            query = query.not_.is_("diversity_inclusion", "null")
            logger.info(f"  ✓ has_diversity_metrics filter applied")

        return query

    except Exception as e:
        logger.error(f"❌ [{thread_id}] Error applying enriched filters: {e}")
        return query


# ============================================
# MULTI-DIMENSIONAL SCORING SYSTEM
# ============================================

def _adjust_weights_by_priorities(profile: Dict[str, Any]) -> Dict[str, float]:
    """
    Adjust dimension weights based on user's career priorities (1-5 ratings)

    Maps priority fields to dimensions and rebalances weights proportionally
    """
    # Mapping from priority fields to dimension names
    PRIORITY_TO_DIMENSION = {
        'purpose_culture_priority': 'purpose_culture',
        'diversity_inclusion_priority': 'diversity_inclusion',
        'career_growth_priority': 'career_growth',
        'work_life_balance_priority': 'work_life_balance',
        'tech_stack_priority': 'tech_stack',
        'location_flexibility_priority': 'location_flexibility'
    }

    # Start with base weights
    adjusted_weights = dict(DIMENSION_SCORING_WEIGHTS)

    # Check if user has set any priorities
    has_priorities = any(profile.get(p) is not None for p in PRIORITY_TO_DIMENSION.keys())

    if not has_priorities:
        return adjusted_weights  # Return unchanged if no priorities set

    # Get priority ratings (1-5 scale)
    priorities = {}
    for priority_field, dimension in PRIORITY_TO_DIMENSION.items():
        rating = profile.get(priority_field)
        if rating is not None and 1 <= rating <= 5:
            priorities[dimension] = rating

    if not priorities:
        return adjusted_weights  # No valid priorities

    # Calculate adjustment multipliers based on ratings
    # Rating of 3 = neutral (1.0x), 5 = boost (1.4x), 1 = reduce (0.6x)
    multipliers = {}
    for dimension, rating in priorities.items():
        # Linear scaling: 1→0.6x, 3→1.0x, 5→1.4x
        multipliers[dimension] = 0.6 + (rating - 1) * 0.2

    # Apply multipliers to prioritized dimensions
    for dimension, multiplier in multipliers.items():
        if dimension in adjusted_weights:
            adjusted_weights[dimension] *= multiplier

    # Normalize weights to sum to 1.0
    total_weight = sum(adjusted_weights.values())
    if total_weight > 0:
        adjusted_weights = {k: v / total_weight for k, v in adjusted_weights.items()}

    return adjusted_weights

def calculate_multi_dimensional_score(company: Dict[str, Any], dimensions: Dict[str, Any],
                                     profile: Dict[str, Any], thread_id: str) -> Dict[str, Any]:
    """
    Calculate comprehensive multi-dimensional match score for a company

    Uses data-driven dimension configuration for cleaner, maintainable scoring
    """

    # Adjust dimension weights based on user priorities
    dimension_weights = _adjust_weights_by_priorities(profile)

    dimension_scores = {}
    total_weighted_score = 0.0
    active_dimensions = 0

    # Calculate individual dimension scores using data-driven approach
    for dim_name, dim_weight in dimension_weights.items():
        if dim_name in dimensions and dimensions[dim_name].get('score', 0) > 0.2:
            dimension_confidence = dimensions[dim_name].get('confidence', 0.5)
            user_preference_strength = dimensions[dim_name].get('score', 0.5)
            
            # Calculate company alignment for this dimension
            company_alignment = _calculate_dimension_alignment(
                company, dim_name, user_preference_strength, profile
            )
            
            weighted_alignment = company_alignment * dimension_confidence
            contribution = weighted_alignment * dim_weight
            total_weighted_score += contribution
            active_dimensions += 1
            
            dimension_scores[dim_name] = {
                "company_alignment": company_alignment,
                "user_confidence": dimension_confidence,
                "user_preference_strength": user_preference_strength,
                "weighted_alignment": weighted_alignment,
                "contribution_to_total": contribution,
                "dimension_weight": dim_weight
            }
    
    # Calculate overall score with bonuses
    base_score = SCORING_CONFIG["base_score"]
    
    # Multi-dimension bonus
    multi_dim_bonus = 0
    if active_dimensions > 1:
        aligned_dimensions = sum(1 for ds in dimension_scores.values() if ds["company_alignment"] > 0.6)
        multi_dim_bonus = min(aligned_dimensions * 0.02, SCORING_CONFIG["multi_dimension_bonus"])
    
    # Profile alignment bonus
    profile_bonus = _calculate_profile_alignment_bonus(company, profile, dimensions)
    
    # Final overall score
    overall_score = base_score + total_weighted_score + multi_dim_bonus + profile_bonus
    overall_score = max(0.0, min(1.0, overall_score))
    
    # Determine match quality
    match_quality = _determine_match_quality(overall_score)
    
    # Generate explanation
    explanation = _generate_score_explanation(
        dimension_scores, overall_score, multi_dim_bonus, profile_bonus, active_dimensions
    )
    
    return {
        "overall_score": overall_score,
        "dimension_scores": dimension_scores,
        "active_dimensions": active_dimensions,
        "multi_dimension_bonus": multi_dim_bonus,
        "profile_alignment_bonus": profile_bonus,
        "match_quality": match_quality,
        "explanation": explanation,
        "scoring_metadata": {
            "thread_id": thread_id,
            "timestamp": datetime.now().isoformat(),
            "total_weighted_score": total_weighted_score,
            "base_score": base_score
        }
    }

def _calculate_enriched_score(company: Dict[str, Any], dimension: str, config: Dict[str, Any]) -> Optional[float]:
    """
    Calculate dimension score using enriched Supabase fields
    Returns None if enriched data not available, allowing fallback to heuristic scoring

    This function prioritizes actual data over text-based heuristics when available.
    """

    if not config.get("use_enriched_data"):
        return None

    enriched_fields = config.get("enriched_fields", [])
    enriched_scoring = config.get("enriched_scoring", {})

    if not enriched_fields or not enriched_scoring:
        return None

    # Check if company has ANY enriched fields populated
    has_enriched_data = any(
        company.get(field) and company.get(field) not in [None, {}, [], ""]
        for field in enriched_fields
    )

    if not has_enriched_data:
        return None  # Fallback to heuristic scoring

    score = 0.5  # Base score when using enriched data
    weights_used = []

    # COMPENSATION PACKAGE - Use salary ranges, comp score, funding
    if dimension == "compensation_package":
        salary_ranges = company.get("salary_ranges", {})
        comp_score = company.get("compensation_competitiveness_score")
        funding = company.get("funding_status", {})

        if salary_ranges and isinstance(salary_ranges, dict) and salary_ranges:
            score += 0.3 * enriched_scoring.get("salary_ranges_weight", 0.4)
            weights_used.append("salary_ranges")

        if comp_score is not None:
            # Normalize comp_score (assume 0-100 scale) to 0-1
            normalized = min(comp_score / 100.0, 1.0) if comp_score > 1 else comp_score
            score += normalized * enriched_scoring.get("comp_score_weight", 0.35)
            weights_used.append("comp_score")

        if funding and isinstance(funding, dict) and funding:
            # Has funding = positive signal
            score += 0.25 * enriched_scoring.get("funding_weight", 0.25)
            weights_used.append("funding")

    # WORK LIFE BALANCE - Use flexibility, perks, benefits, work_env, reviews
    elif dimension == "work_life_balance":
        flexibility = company.get("flexibility", "")
        perks = company.get("perks", [])
        benefits = company.get("employee_benefits", {})
        work_env = company.get("work_env_type", "")
        reviews = company.get("review_scores", {})

        if flexibility:
            # Flexibility mentions positive indicators
            flex_bonus = 0.3 if any(term in flexibility.lower() for term in ["high", "flexible", "unlimited"]) else 0.15
            score += flex_bonus * enriched_scoring.get("flexibility_weight", 0.3)
            weights_used.append("flexibility")

        if perks and len(perks) > 0:
            # More perks = better score (cap at 10 perks)
            perks_score = min(len(perks) / 10.0, 1.0) * 0.35
            score += perks_score * enriched_scoring.get("perks_weight", 0.25)
            weights_used.append("perks")

        if benefits and isinstance(benefits, dict) and benefits:
            # Has structured benefits = positive
            benefit_count = len(benefits.keys())
            benefits_score = min(benefit_count / 8.0, 1.0) * 0.3
            score += benefits_score * enriched_scoring.get("benefits_weight", 0.25)
            weights_used.append("benefits")

        if work_env:
            # Remote/Hybrid = bonus
            env_bonus = 0.2 if any(term in work_env.lower() for term in ["remote", "hybrid"]) else 0.1
            score += env_bonus * enriched_scoring.get("work_env_weight", 0.1)
            weights_used.append("work_env")

        if reviews and isinstance(reviews, dict):
            wlb_score = reviews.get("work_life_balance", reviews.get("workLifeBalance"))
            if wlb_score:
                # Assume 0-5 scale, normalize to 0-1
                normalized = min(float(wlb_score) / 5.0, 1.0)
                score += normalized * enriched_scoring.get("review_score_weight", 0.1)
                weights_used.append("review_scores")

    # LOCATION FLEXIBILITY - Use work_env_type, flexibility, relocation, languages
    elif dimension == "location_flexibility":
        work_env = company.get("work_env_type", "")
        flexibility = company.get("flexibility", "")
        relocation = company.get("relocation_support", "")
        languages = company.get("working_language", [])

        if work_env:
            # Strong signal from work_env_type
            if "remote" in work_env.lower():
                score += 0.45 * enriched_scoring.get("work_env_weight", 0.45)
            elif "hybrid" in work_env.lower():
                score += 0.3 * enriched_scoring.get("work_env_weight", 0.45)
            weights_used.append("work_env")

        if flexibility:
            flex_bonus = 0.3 if "high" in flexibility.lower() else 0.15
            score += flex_bonus * enriched_scoring.get("flexibility_weight", 0.25)
            weights_used.append("flexibility")

        if relocation:
            score += 0.2 * enriched_scoring.get("relocation_weight", 0.15)
            weights_used.append("relocation")

        if languages and len(languages) > 1:
            # Multiple languages = more flexible
            score += 0.15 * enriched_scoring.get("language_weight", 0.15)
            weights_used.append("languages")

    # CAREER GROWTH - Use career_growth text, headcount_growth, active_jobs, posting_frequency
    elif dimension == "career_growth":
        career_text = company.get("career_growth", "")
        headcount_growth = company.get("headcount_growth_rate", "")
        active_jobs = company.get("active_job_count", 0)
        posting_freq = company.get("posting_frequency_30d", 0)
        functions = company.get("functions", {})

        if career_text:
            growth_bonus = 0.35 if any(term in career_text.lower() for term in ["excellent", "strong", "fast"]) else 0.2
            score += growth_bonus * enriched_scoring.get("career_growth_text_weight", 0.3)
            weights_used.append("career_growth_text")

        if headcount_growth:
            # Parse growth rate (e.g., "15%" or "growing")
            try:
                if "%" in headcount_growth:
                    growth_pct = float(headcount_growth.replace("%", "").strip())
                    # 10%+ growth is very good
                    growth_score = min(growth_pct / 20.0, 1.0) * 0.3
                    score += growth_score * enriched_scoring.get("headcount_growth_weight", 0.25)
                    weights_used.append("headcount_growth")
            except (ValueError, AttributeError):
                pass

        if active_jobs and active_jobs > 0:
            # Normalize by 50 jobs (companies with 50+ open roles get max score)
            jobs_score = min(active_jobs / 50.0, 1.0) * 0.3
            score += jobs_score * enriched_scoring.get("active_jobs_weight", 0.25)
            weights_used.append("active_jobs")

        if posting_freq and posting_freq > 0:
            # Posting frequently = hiring actively
            freq_score = min(posting_freq / 20.0, 1.0) * 0.15
            score += freq_score * enriched_scoring.get("posting_frequency_weight", 0.1)
            weights_used.append("posting_freq")

        if functions and isinstance(functions, dict) and functions:
            # Has career functions = positive
            score += 0.15 * enriched_scoring.get("functions_weight", 0.1)
            weights_used.append("functions")

    # COMPANY STABILITY - Use funding, layoffs, layoff_risk, revenue_growth
    elif dimension == "company_stability":
        funding = company.get("funding_status", {})
        layoffs = company.get("recent_layoffs", {})
        layoff_risk = company.get("layoff_risk_score")
        revenue_growth = company.get("revenue_growth_rate", "")

        if funding and isinstance(funding, dict) and funding:
            # Well-funded = stable (check stage)
            stage = funding.get("stage", "").lower() if isinstance(funding, dict) else ""
            if any(term in stage for term in ["series-c", "series-d", "ipo", "public"]):
                score += 0.35 * enriched_scoring.get("funding_weight", 0.3)
            elif "series" in stage:
                score += 0.2 * enriched_scoring.get("funding_weight", 0.3)
            weights_used.append("funding")

        if layoffs and isinstance(layoffs, dict):
            # Recent layoffs = negative signal
            if layoffs:
                score -= 0.25 * enriched_scoring.get("layoffs_weight", 0.3)
            weights_used.append("layoffs")

        if layoff_risk is not None:
            # Lower risk = higher stability (invert score)
            # Assume 0-1 scale where 0=no risk, 1=high risk
            stability_from_risk = (1.0 - min(layoff_risk, 1.0)) * 0.3
            score += stability_from_risk * enriched_scoring.get("layoff_risk_weight", 0.25)
            weights_used.append("layoff_risk")

        if revenue_growth:
            # Positive growth = stable
            growth_bonus = 0.2 if any(term in revenue_growth.lower() for term in ["growing", "positive", "strong"]) else 0.1
            score += growth_bonus * enriched_scoring.get("revenue_growth_weight", 0.15)
            weights_used.append("revenue_growth")

    # TECH STACK - Use tech_stack array, engineering_culture, skills_fingerprint
    elif dimension == "tech_stack":
        tech_stack = company.get("tech_stack", [])
        eng_culture = company.get("engineering_culture", [])
        skills_fp = company.get("skills_fingerprint", {})

        user_skills = _safe_lower(str(profile.get("skills", "")))

        if tech_stack and len(tech_stack) > 0:
            # Check overlap with user skills
            matches = sum(1 for tech in tech_stack if _safe_lower(tech) in user_skills)
            if matches > 0:
                match_score = min(matches / 5.0, 1.0) * 0.5
                score += match_score * enriched_scoring.get("tech_stack_weight", 0.5)
                weights_used.append("tech_stack")

        if eng_culture and len(eng_culture) > 0:
            # Modern practices = bonus
            modern_practices = ["agile", "devops", "ci/cd", "tdd", "code-review"]
            culture_matches = sum(1 for practice in eng_culture if any(mp in _safe_lower(practice) for mp in modern_practices))
            if culture_matches > 0:
                score += min(culture_matches / 3.0, 1.0) * 0.3 * enriched_scoring.get("engineering_culture_weight", 0.3)
                weights_used.append("eng_culture")

        if skills_fp and isinstance(skills_fp, dict) and skills_fp:
            # Has detailed skill requirements = positive
            score += 0.15 * enriched_scoring.get("skills_fingerprint_weight", 0.2)
            weights_used.append("skills_fp")

    # ... (continue for other dimensions)

    # Only return score if we actually used enriched data
    if weights_used:
        logger.debug(f"[{dimension}] Enriched scoring used: {', '.join(weights_used)} → {score:.3f}")
        return min(score, 1.0)  # Cap at 1.0

    return None  # Fallback to heuristic


def _calculate_dimension_alignment(company: Dict[str, Any], dimension: str,
                                  user_strength: float, profile: Dict[str, Any]) -> float:
    """
    REFACTORED: Data-driven dimension alignment calculation
    Replaces 14 separate hardcoded functions with one configurable function

    ENHANCED: Now checks for enriched Supabase data first, falls back to heuristics
    """
    
    if dimension not in DIMENSION_SCORING_CONFIG:
        return 0.5  # Unknown dimension

    config = DIMENSION_SCORING_CONFIG[dimension]

    # TRY ENRICHED SCORING FIRST (New Supabase schema)
    enriched_score = _calculate_enriched_score(company, dimension, config)
    if enriched_score is not None:
        # Successfully scored using enriched data
        return min(enriched_score, 1.0)

    # FALLBACK TO HEURISTIC SCORING (legacy behavior)
    score = 0.5  # Base score
    
    # Extract company fields for matching
    company_texts = []
    for field in config.get("company_fields", []):
        value = company.get(field, "")
        company_texts.append(_safe_lower(value))
    combined_text = " ".join(company_texts)
    
    # INDUSTRY ALIGNMENT (Enhanced with role-industry ontology compatibility)
    if dimension == "industry_alignment":
        # Existing exact/partial industry matching
        for profile_field in config.get("profile_fields", []):
            if profile_field in ["current_industry", "target_industry"]:  # Skip current_role for this loop
                profile_value = _safe_lower(profile.get(profile_field, ""))
                if profile_value:
                    if profile_value in combined_text:
                        score += config.get("match_bonus", 0.3)
                    elif any(profile_value in text for text in company_texts):
                        score += config.get("partial_match_bonus", 0.2)

        # ============================================================================
        # COMPREHENSIVE CROSS-INDUSTRY ENRICHMENT VALIDATION FRAMEWORK
        # ============================================================================
        # NEW: Role-industry compatibility using ontology-based scoring
        #
        # PROBLEM SOLVED: Industrial designers searching "product design companies"
        # were getting 100% design agencies instead of balanced mix of agencies +
        # hiring companies (Apple, Samsung, etc.)
        #
        # SOLUTION: Use schema_manager to calculate compatibility scores between
        # user's role and company industries based on real employment distribution data.
        # NOTE: Profession-to-industry MAPPING happens in normalization node (Phase 2).
        #       This code only does SCORING for ranking search results.
        #
        # EXAMPLE: Industrial Designer maps to:
        # - Manufacturing: 35% employment share, 0.9 confidence
        # - Information: 5% employment share, 0.8 confidence
        # This gives hiring companies (Apple=Manufacturing) compatibility bonuses
        # while still preserving exact industry matches for design agencies.
        # ============================================================================
        current_role = profile.get("current_role", "")
        company_industry = company.get("industry", "")

        if current_role and company_industry:
            try:
                # Import the schema manager to access profession-to-industries ontology
                from ontologies.schema_manager import get_cross_industry_schema_manager
                schema_manager = get_cross_industry_schema_manager()

                if schema_manager:
                    # Get profession industry data from ontology
                    profession_data = schema_manager.get_profession_industry_data(current_role)

                    if profession_data:
                        # Check both primary and secondary industries
                        all_industries = (
                            profession_data.get("industry_distribution", {}).get("primary_industries", []) +
                            profession_data.get("industry_distribution", {}).get("secondary_industries", [])
                        )

                        company_industry_lower = _safe_lower(company_industry)
                        min_employment_share = config.get("minimum_employment_share", 0.05)

                        for industry_data in all_industries:
                            ontology_industry = _safe_lower(industry_data.get("industry", ""))
                            employment_share = industry_data.get("employment_share", 0)
                            confidence = industry_data.get("confidence", 0)

                            # Check if company's industry matches ontology industry
                            if (ontology_industry in company_industry_lower or
                                company_industry_lower in ontology_industry) and employment_share >= min_employment_share:

                                # Calculate role-industry compatibility bonus
                                compatibility_bonus = config.get("role_industry_compatibility_bonus", 0.25)
                                # Scale bonus by employment share and confidence
                                scaled_bonus = compatibility_bonus * employment_share * confidence
                                score += scaled_bonus

                                logger.debug(f"Role-industry compatibility: {current_role} → {company_industry} "
                                           f"(employment_share={employment_share:.2f}, confidence={confidence:.2f}, "
                                           f"bonus={scaled_bonus:.3f})")
                                break

            except Exception as e:
                # Graceful fallback - don't break scoring if ontology fails
                logger.warning(f"Role-industry compatibility check failed: {e}")
                pass
    
    # COMPENSATION PACKAGE
    elif dimension == "compensation_package":
        for indicator in config.get("positive_indicators", []):
            if indicator in combined_text:
                score += config.get("indicator_bonus", 0.3)
                break
        for indicator in config.get("equity_indicators", []):
            if indicator in combined_text:
                score += config.get("equity_bonus", 0.2) * user_strength
                break
    
    # WORK LIFE BALANCE
    elif dimension == "work_life_balance":
        for indicator in config.get("positive_indicators", []):
            if indicator in combined_text:
                score += config.get("indicator_bonus", 0.3)
                break
        
        size = _safe_lower(company.get("size", ""))
        if any(term in size for term in ["1000+", "large", "enterprise"]):
            score += config.get("size_bonus_large", 0.1)
        elif any(term in size for term in ["100-1000", "medium"]):
            score += config.get("size_bonus_medium", 0.05)
        
        company_name = _safe_lower(company.get("name", ""))
        for good_company in config.get("known_good_companies", []):
            if good_company in company_name:
                score += config.get("known_company_bonus", 0.2)
                break
    
    # LOCATION FLEXIBILITY
    elif dimension == "location_flexibility":
        for indicator in config.get("remote_indicators", []):
            if indicator in combined_text:
                score += config.get("remote_bonus", 0.4)
                break
        
        company_name = _safe_lower(company.get("name", ""))
        if any(term in company_name for term in ["tech", "software", "digital", "app", "platform"]):
            score += config.get("tech_company_bonus", 0.1)
        
        if "global" in combined_text or "worldwide" in combined_text:
            score += config.get("global_bonus", 0.1)
    
    # CAREER GROWTH
    elif dimension == "career_growth":
        for indicator in config.get("growth_indicators", []):
            if indicator in combined_text:
                score += config.get("indicator_bonus", 0.3)
                break
        
        for indicator in config.get("fast_growing_indicators", []):
            if indicator in combined_text:
                score += config.get("fast_growing_bonus", 0.2)
                break
        
        size = _safe_lower(company.get("size", ""))
        if any(term in size for term in ["500+", "1000+", "large"]):
            score += config.get("size_bonus", 0.1)
    
    # COMPANY STABILITY
    elif dimension == "company_stability":
        for indicator in config.get("stability_indicators", []):
            if indicator in combined_text:
                score += config.get("indicator_bonus", 0.3)
                break
        
        founded_year = company.get("founded")
        if founded_year:
            try:
                year = int(founded_year)
                company_age = datetime.now().year - year
                if company_age > 10:
                    score += config.get("age_bonus_10plus", 0.2)
                elif company_age > 5:
                    score += config.get("age_bonus_5plus", 0.1)
            except (ValueError, TypeError):
                pass
    
    # TECH STACK
    elif dimension == "tech_stack":
        user_skills = _safe_lower(profile.get("skills", ""))
        for tech in config.get("tech_indicators", []):
            if tech in user_skills and tech in combined_text:
                score += config.get("skill_match_bonus", 0.1)
        
        for indicator in config.get("modern_indicators", []):
            if indicator in combined_text:
                score += config.get("modern_bonus", 0.2)
                break
    
    # PURPOSE CULTURE
    elif dimension == "purpose_culture":
        for indicator in config.get("purpose_indicators", []):
            if indicator in combined_text:
                score += config.get("indicator_bonus", 0.3)
                break
        
        for indicator in config.get("purpose_companies", []):
            if indicator in combined_text:
                score += config.get("purpose_company_bonus", 0.2)
                break
    
    # DIVERSITY INCLUSION
    elif dimension == "diversity_inclusion":
        for indicator in config.get("di_indicators", []):
            if indicator in combined_text:
                score += config.get("indicator_bonus", 0.3)
                break
        
        size = _safe_lower(company.get("size", ""))
        if any(term in size for term in ["500+", "1000+", "large"]):
            score += config.get("size_bonus", 0.1)
    
    # LEADERSHIP MANAGEMENT
    elif dimension == "leadership_management":
        for indicator in config.get("leadership_indicators", []):
            if indicator in combined_text:
                score += config.get("indicator_bonus", 0.3)
                break
        
        size = _safe_lower(company.get("size", ""))
        if any(term in size for term in ["200+", "500+", "established"]):
            score += config.get("size_bonus", 0.1)
    
    # CLIENT BASE PROJECTS
    elif dimension == "client_base_projects":
        for indicator in config.get("project_indicators", []):
            if indicator in combined_text:
                score += config.get("indicator_bonus", 0.3)
                break
        
        industry = _safe_lower(company.get("industry", ""))
        for indicator in config.get("consulting_indicators", []):
            if indicator in industry:
                score += config.get("consulting_bonus", 0.2)
                break
    
    # REPUTATION
    elif dimension == "reputation":
        for indicator in config.get("reputation_indicators", []):
            if indicator in combined_text:
                score += config.get("indicator_bonus", 0.3)
                break
        
        company_name = _safe_lower(company.get("name", ""))
        for well_known in config.get("well_known_companies", []):
            if well_known in company_name:
                score += config.get("well_known_bonus", 0.2)
                break
    
    # ROLE FIT
    elif dimension == "role_fit":
        target_role = _safe_lower(profile.get("target_role", ""))
        if target_role and target_role in combined_text:
            score += config.get("role_match_bonus", 0.3)
        
        user_skills = _safe_lower(profile.get("skills", ""))
        if user_skills:
            skills_list = [skill.strip() for skill in user_skills.split(",")]
            matches = sum(1 for skill in skills_list if skill in combined_text)
            max_matches = config.get("max_skill_matches", 3)
            bonus_per = config.get("skill_match_bonus_per", 0.1)
            score += min(matches * bonus_per, max_matches * bonus_per)
    
    # TEAM DYNAMICS
    elif dimension == "team_dynamics":
        for indicator in config.get("team_indicators", []):
            if indicator in combined_text:
                score += config.get("indicator_bonus", 0.3)
                break
        
        size = _safe_lower(company.get("size", ""))
        if any(term in size for term in ["50-200", "100-500", "medium"]):
            score += config.get("medium_size_bonus", 0.1)
    
    return min(1.0, score)

def _calculate_profile_alignment_bonus(company: Dict[str, Any], profile: Dict[str, Any], dimensions: Dict[str, Any]) -> float:
    """Calculate bonus for strong profile alignment"""
    bonus = 0.0
    
    company_industry = _safe_lower(company.get("industry", ""))
    profile_industry = _safe_lower(profile.get("target_industry", "") or profile.get("current_industry", ""))
    
    if profile_industry and profile_industry in company_industry:
        bonus += 0.05
    
    company_location = _safe_lower(company.get("location", ""))
    profile_location = _safe_lower(profile.get("location", "") or profile.get("preferred_location", ""))
    
    if profile_location and profile_location in company_location:
        bonus += 0.03
    
    strong_dimensions = sum(1 for dim_data in dimensions.values() 
                          if dim_data.get('confidence', 0) > 0.7 and dim_data.get('score', 0) > 0.6)
    
    if strong_dimensions >= 3:
        bonus += 0.05
    elif strong_dimensions >= 2:
        bonus += 0.03
    
    return min(bonus, SCORING_CONFIG["profile_alignment_bonus"])

def _determine_match_quality(overall_score: float) -> str:
    """Determine match quality category from overall score"""
    if overall_score >= MATCHING_THRESHOLDS["excellent_match"]:
        return "excellent"
    elif overall_score >= MATCHING_THRESHOLDS["good_match"]:
        return "good"
    elif overall_score >= MATCHING_THRESHOLDS["decent_match"]:
        return "decent"
    elif overall_score >= MATCHING_THRESHOLDS["poor_match"]:
        return "poor"
    else:
        return "minimal"

def _generate_score_explanation(dimension_scores: Dict[str, Dict], overall_score: float, 
                              multi_dim_bonus: float, profile_bonus: float, active_dimensions: int) -> str:
    """Generate human-readable explanation for the score"""
    
    top_dimensions = sorted(
        dimension_scores.items(),
        key=lambda x: x[1]["contribution_to_total"],
        reverse=True
    )[:3]
    
    explanation_parts = []
    
    match_quality = _determine_match_quality(overall_score)
    explanation_parts.append(f"This is a {match_quality} match (score: {overall_score:.2f})")
    
    if top_dimensions:
        top_dim_names = [dim[0].replace('_', ' ').title() for dim in top_dimensions]
        explanation_parts.append(f"Strongest alignments: {', '.join(top_dim_names)}")
    
    if multi_dim_bonus > 0:
        explanation_parts.append(f"Multi-dimension bonus: +{multi_dim_bonus:.2f}")
    
    if profile_bonus > 0:
        explanation_parts.append(f"Profile alignment bonus: +{profile_bonus:.2f}")
    
    return ". ".join(explanation_parts)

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
        
        basic_explanation = _generate_score_explanation(
            dimension_scores, 
            company.get("multi_dimensional_score", 0.5),
            0, 0, len(dimension_scores)
        )
        
        return {
            "summary": basic_explanation,
            "match_quality": _determine_match_quality(company.get("multi_dimensional_score", 0.5)),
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

                    keywords = []
                    if "&" in term:
                        parts = [p.strip() for p in term.split("&")]
                        keywords.extend(parts)

                    if "artificial intelligence" in term.lower():
                        keywords.extend(["Artificial Intelligence", "AI"])
                    if "machine learning" in term.lower():
                        keywords.extend(["Machine Learning", "ML"])
                    if "technology" in term.lower():
                        keywords.append("Technology")

                    for keyword in keywords:
                        if keyword.strip():
                            industry_conditions.append(f"industries.cs.{{{keyword.strip()}}}")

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
    
    try:
        query = client.table("companies").select("*")
        
        if filters.get("location"):
            query = _apply_location_filter(query, filters["location"], thread_id)
        elif filters.get("company_type"):
            query = query.eq("company_type", filters["company_type"])
        else:
            query = query.or_("industries.cs.{Technology},industries.cs.{Software}")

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
    """

    dimensions = context.get("dimensions", {})
    profile = context.get("user_profile", {})

    logger.info(f"[{thread_id}] Applying multi-dimensional scoring to {len(companies)} companies")
    logger.info(f"[{thread_id}] Active dimensions: {len([d for d in dimensions.values() if d.get('score', 0) > 0.2])}")

    # NEW: Calculate semantic similarity scores for all companies in batch
    semantic_query = _build_semantic_query(context, params)
    semantic_scores = {}
    if semantic_query and companies:
        semantic_scores = _calculate_semantic_similarity_batch(semantic_query, companies, thread_id)
        logger.info(f"[{thread_id}] 🧠 Semantic similarity enabled with query: '{semantic_query[:80]}...'")

    scored_companies = []

    for i, company in enumerate(companies):
        try:
            scoring_result = calculate_multi_dimensional_score(
                company, dimensions, profile, thread_id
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
                    "semantic_similarity_bonus": semantic_bonus,  # NEW: Semantic bonus contribution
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
        source_bonus = 0.001 if company.get("source") == "database" else 0.0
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
            
            search_context = {
                "intent": intent,
                "confidence": metadata.get("confidence", 0.5),
                "target_industry": current_search.get("industry") or normalized.get("target_industry") or extracted.get("target_industry"),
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
                # PHASE 2: Turn classification
                "turn_classification": turn_classification,
                "turn_type": turn_type,
                "preserve_context": preserve_context,
                "preserve_shown": preserve_shown
            }
            logger.info(f"🔧 SEARCH CONTEXT FIX [{thread_id}]: Using merged context - industry='{search_context.get('target_industry')}', location='{search_context.get('location')}'")
        elif force_fresh_search:
            logger.info(f"🚨 FORCED FRESH SEARCH [{thread_id}]: Context change detected, using fresh extraction")
            
            final_target_industry = normalized.get("target_industry") or extracted.get("target_industry")
            logger.info(f"🔍 FRESH SEARCH INDUSTRY [{thread_id}]: final='{final_target_industry}' (normalized='{normalized.get('target_industry')}', extracted='{extracted.get('target_industry')}')")
            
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
                # PHASE 2: Turn classification (fresh search resets context)
                "turn_classification": turn_classification,
                "turn_type": "new_search",  # Override - fresh search is always new
                "preserve_context": False,
                "preserve_shown": False
            }

            logger.info(f"🚨 FRESH SEARCH CONTEXT [{thread_id}]: industry='{search_context.get('target_industry')}', previous='{search_context.get('previous_industry')}'")
        else:
            logger.info(f"🔧 SEARCH CONTEXT FIX [{thread_id}]: No current_search context, using direct extraction")
            
            final_target_industry = normalized.get("target_industry") or extracted.get("target_industry")
            logger.error(f"🔍 TARGET INDUSTRY SELECTION [{thread_id}]: final='{final_target_industry}' (normalized='{normalized.get('target_industry')}', extracted='{extracted.get('target_industry')}')")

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
                params["filters"] = {"industry": "Technology"}
                logger.warning(f"⚠️ [{thread_id}] get_more_results: SearchContext empty ({search_ctx}), using Technology default")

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
                        # Only location/company_type specified - use Technology as default
                        filters["industry"] = "Technology"
                        logger.info(f"🔧 [{thread_id}] DEFAULT FALLBACK: No industry specified, using Technology as default")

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

    # REFINEMENT FIX: Add exclusions for search_companies when refining with shown_companies
    # This prevents duplicate companies from appearing in refinement results
    if intent in ["search_companies", "new_search", "refine_search"] and not params.get("exclusions"):
        shown_companies = context.get("shown_companies", [])
        if shown_companies:
            shown_names = [c.get("name") for c in shown_companies if c.get("name")]
            if shown_names:
                params["exclusions"] = shown_names
                logger.info(f"🔄 REFINEMENT FIX [{thread_id}]: Added {len(shown_names)} exclusions from shown_companies for refinement")

    params["filters"] = {k: v for k, v in params["filters"].items() if v}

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
                    company["source"] = "database"
                    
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

    if needed_count > 0:
        if current_count == 0:
            logger.info(f"[{thread_id}] 🤖 Using LLM fallback (no database results)")
        else:
            logger.info(f"[{thread_id}] 🤖 Using LLM supplementation ({current_count} DB + {needed_count} LLM = {MAX_COMPANIES_PER_SEARCH} total)")
        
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
                        llm_company["source"] = "llm_generated"
                        logger.debug(f"[{thread_id}] Fixed missing source for LLM company: {llm_company.get('name')}")
                
                combined_companies = db_companies + llm_companies[:needed_count]
                
                db_count = len([c for c in combined_companies if c.get("source") == "database"])
                llm_count = len([c for c in combined_companies if c.get("source") == "llm_generated"])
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

    # STEP 1: Validate company websites (centralized for all sources)
    if settings.company_validation_enabled and companies:
        logger.info(f"🔍 [{thread_id}] Starting website validation for {len(companies)} companies (DB + LLM)")
        original_count = len(companies)

        try:
            companies = await validation_service.validate_companies(companies)
            removed_count = original_count - len(companies)

            if removed_count > 0:
                logger.info(f"🚫 [{thread_id}] Website validation removed {removed_count}/{original_count} companies with invalid/dead websites")

            logger.info(f"✅ [{thread_id}] Website validation complete: {len(companies)}/{original_count} companies have verified websites")
        except Exception as e:
            logger.error(f"❌ [{thread_id}] Website validation failed: {e}, proceeding without validation")
    else:
        if not settings.company_validation_enabled:
            logger.warning(f"⚠️ [{thread_id}] Website validation is DISABLED - fake/dead companies may pass through")

    logger.info(f"[{thread_id}] After validation: {len(companies)} companies")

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
    
    logger.info(f"\n{'='*80}")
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
        
        search_params = _build_search_parameters(search_context, state, thread_id)
        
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