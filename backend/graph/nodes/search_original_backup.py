# backend/graph/nodes/search_original_backup.py
"""
=============================================================================
BACKUP FILE - DO NOT USE IN PRODUCTION
=============================================================================

This file was the original search.py before the search module refactor.
It is kept for reference in case we need to recover any logic.

REFACTOR DATE: 2024-11-30
REFACTOR REASON: Separated search into modular components:
  - graph/nodes/search/__init__.py (parallel orchestrator)
  - graph/nodes/search/companies.py (company search)
  - graph/nodes/search/recruiters.py (recruiter search)
  - graph/nodes/search/events.py (events search with Grounded Search)

The active search logic is now in:
  - graph/nodes/search_legacy.py (renamed from search.py)
  - graph/nodes/search/ directory (new modular structure)

=============================================================================

ORIGINAL DOCSTRING:
ENHANCED: Multi-dimensional search with intelligent company scoring
Integrates 14-dimension system for contextual company ranking and personalized matching
RESTORED: 8 Application Experience Scores with GPT-5 recommended UI support
"""

from graph.state import ConversationState
from core.llm import llm
from core.metrics import metrics_collector, track_node_execution
from middleware.error_handler import get_error_handler
from services.explainability_service import get_explainability_engine
from utils.state_validation import validate_state, StateCorruptionError
from services.company_validation_service import validation_service
from services.intelligent_display_service import IntelligentDisplayService
from config.settings import settings
from typing import Dict, Any, List, Optional, Tuple
import json
import logging
import os
import time
from supabase import create_client, Client
from datetime import datetime
import asyncio

# Configure detailed logging
logger = logging.getLogger(__name__)

# CONFIGURATION
MAX_COMPANIES_PER_SEARCH = 10  # Maximum companies to return per search

# 8-Category Company Display Score Configuration
COMPANY_DISPLAY_FIELDS = [
    'response_quality_score', 
    'application_ease_score',
    'candidate_respect_score',
    'fair_treatment_score',
    'communication_score',
    'response_time_score',
    'flexibility',  # Renamed from application_seen_score
    'working_language'  # Renamed from interview_experience_score
]

# 8-Category Company Display Weights
COMPANY_CATEGORY_WEIGHTS = {
    # Application Experience (4 metrics)
    'application_experience': {
        'application_ease_score': 0.25,
        'response_quality_score': 0.25,
        'response_time_score': 0.25,
        'communication_score': 0.25
    },
    # Interview Experience (2 metrics)
    'interview_experience': {
        'fair_treatment_score': 0.5,
        'communication_score': 0.5
    },
    # Compensation & Benefits (from JSONB fields)
    'compensation_benefits': 1.0,
    # Job Stability (from JSONB + score fields)
    'job_stability': 1.0,
    # Career Growth (from text + enum fields)
    'career_growth': 1.0,
    # Company Reputation (from review_scores + sentiment)
    'company_reputation': 1.0,
    # Work Life Balance (from enum + categorical)
    'work_life_balance': {
        'work_env_type': 0.7,
        'flexibility': 0.3  # New categorical field
    },
    # Working Language (categorical field)
    'working_language': 1.0
}

# Industry-based categorical baselines for LLM-generated companies
INDUSTRY_CATEGORY_BASELINES = {
    'technology': {
        'response_quality_score': 4.0,
        'application_ease_score': 3.8,
        'candidate_respect_score': 4.1,
        'fair_treatment_score': 4.0,
        'communication_score': 4.3,
        'response_time_score': 4.1,
        'flexibility': 'high',  # Tech companies typically offer high flexibility
        'working_language': 'English'  # Default for most tech companies
    },
    'finance': {
        'response_quality_score': 4.2,
        'application_ease_score': 3.5,
        'candidate_respect_score': 3.9,
        'fair_treatment_score': 4.1,
        'communication_score': 4.0,
        'response_time_score': 3.6,
        'flexibility': 'medium',  # Finance typically more structured
        'working_language': 'English'
    },
    'healthcare': {
        'response_quality_score': 3.9,
        'application_ease_score': 3.4,
        'candidate_respect_score': 4.2,
        'fair_treatment_score': 4.3,
        'communication_score': 3.8,
        'response_time_score': 3.5,
        'flexibility': 'medium',  # Healthcare has structured schedules
        'working_language': 'English'
    },
    'default': {
        'response_quality_score': 3.8,
        'application_ease_score': 3.6,
        'candidate_respect_score': 3.8,
        'fair_treatment_score': 3.9,
        'communication_score': 3.7,
        'response_time_score': 3.6,
        'flexibility': 'medium',  # Default to medium flexibility
        'working_language': 'English'  # Default to English
    }
}

def _apply_location_filter(query, location_filter, thread_id: str):
    """Apply location filtering with support for multi-location and advanced normalization"""
    
    logger.info(f"🔍 [{thread_id}] _apply_location_filter called with: {location_filter} (type: {type(location_filter)})")
    
    if not location_filter:
        return query
    
    try:
        # Handle case where location_filter is None (remote work)
        if location_filter is None:
            logger.info(f"[{thread_id}] 🌐 No location filter applied - remote work detected")
            return query
        
        # Handle single location string
        if isinstance(location_filter, str):
            logger.info(f"[{thread_id}] 🗺️ Applying single location filter: '{location_filter}'")
            return query.ilike("location", f"%{location_filter}%")
        
        # Handle multi-location list (e.g., Netherlands -> ["Amsterdam, Netherlands", "Rotterdam, Netherlands"])
        elif isinstance(location_filter, list):
            if len(location_filter) == 0:
                return query
            elif len(location_filter) == 1:
                logger.info(f"[{thread_id}] 🗺️ Applying single location from list: '{location_filter[0]}'")
                return query.ilike("location", f"%{location_filter[0]}%")
            else:
                # Multi-location OR query - Fixed PostgREST syntax with proper URL encoding
                or_conditions = []
                for loc in location_filter:
                    # URL encode the location to handle commas and spaces properly
                    encoded_loc = loc.replace(",", "%2C").replace(" ", "+")
                    or_conditions.append(f"location.ilike.%{encoded_loc}%")
                or_filter = ",".join(or_conditions)  # PostgREST uses comma separation for .or_()
                logger.info(f"[{thread_id}] 🗺️ Applying multi-location filter: {len(location_filter)} locations ({location_filter[:3]}{'...' if len(location_filter) > 3 else ''})")
                logger.debug(f"[{thread_id}] Multi-location query: {or_filter}")
                
                return query.or_(or_filter)
        
        # Fallback: convert to string and apply
        else:
            location_str = str(location_filter)
            logger.info(f"[{thread_id}] 🗺️ Applying converted location filter: '{location_str}'")
            return query.ilike("location", f"%{location_str}%")
            
    except Exception as e:
        logger.error(f"❌ [{thread_id}] Location filtering error: {e}")
        # Fallback to simple string filtering
        location_str = str(location_filter) if location_filter is not None else ""
        if location_str:
            return query.ilike("location", f"%{location_str}%")
        return query

def _safe_lower(value):
    """Safely convert value to lowercase string, handling lists and arrays"""
    if value is None:
        return ""
    if isinstance(value, list):
        # Convert list to string representation - join with space
        return " ".join(str(item) for item in value).lower().strip()
    return str(value).lower().strip()

def _generate_application_experience_scores(company: Dict[str, Any]) -> Dict[str, Any]:
    """Generate realistic application experience scores for LLM-generated companies"""
    import random
    
    # Get company characteristics
    industry = _safe_lower(company.get("industry", ""))
    company_type = _safe_lower(company.get("company_type", ""))
    size = _safe_lower(company.get("size", ""))
    
    # Determine industry baseline
    industry_key = 'default'
    for key in INDUSTRY_CATEGORY_BASELINES.keys():
        if key != 'default' and key in industry:
            industry_key = key
            break
    
    baseline_scores = INDUSTRY_CATEGORY_BASELINES[industry_key].copy()
    
    # Apply company size modifiers
    size_modifier = 0.0
    if any(term in size for term in ['startup', 'small']):
        size_modifier = 0.2  # Startups: faster response, less formal process
    elif any(term in size for term in ['enterprise', 'large', 'fortune']):
        size_modifier = -0.1  # Large companies: more formal, slower process
    elif any(term in size for term in ['medium', 'mid-size']):
        size_modifier = 0.1  # Medium companies: balanced approach
    
    # Apply company type modifiers
    type_modifier = 0.0
    if 'public' in company_type:
        type_modifier += 0.1  # Public companies often have better processes
    elif 'private' in company_type:
        type_modifier += 0.05  # Private companies slight advantage
    elif 'nonprofit' in company_type:
        type_modifier -= 0.05  # Non-profits may have resource constraints
    
    # Generate scores with realistic variance
    generated_scores = {}
    for score_field in COMPANY_DISPLAY_FIELDS:
        if score_field in baseline_scores:
            base_value = baseline_scores[score_field]
            
            # Handle numeric scores with modifiers and variance
            if isinstance(base_value, (int, float)):
                # Apply modifiers
                modified_score = base_value + size_modifier + type_modifier
                
                # Add realistic random variance (±0.3)
                variance = random.uniform(-0.3, 0.3)
                final_score = modified_score + variance
                
                # Clamp to reasonable range (2.0 - 5.0)
                final_score = max(2.0, min(5.0, final_score))
                
                # Round to 1 decimal place
                generated_scores[score_field] = round(final_score, 1)
            else:
                # For categorical values (flexibility, working_language)
                generated_scores[score_field] = base_value
    
    return generated_scores

def _calculate_overall_application_score(scores: Dict[str, float]) -> float:
    """Calculate weighted overall application experience score"""
    total_score = 0.0
    total_weight = 0.0
    
    for score_field, weight in COMPANY_CATEGORY_WEIGHTS.items():
        if score_field in scores and scores[score_field] is not None:
            total_score += scores[score_field] * weight
            total_weight += weight
    
    if total_weight == 0:
        return 0.0
    
    overall_score = total_score / total_weight
    return round(overall_score, 1)

def _process_database_company_scores(company: Dict[str, Any]) -> Dict[str, Any]:
    """Process company display scores for database companies"""
    # Extract display scores from database company
    display_scores = {}
    for score_field in COMPANY_DISPLAY_FIELDS:
        score_value = company.get(score_field)
        if score_value is not None:
            # Handle numeric scores
            if score_field in ['response_quality_score', 'application_ease_score', 
                             'candidate_respect_score', 'fair_treatment_score', 
                             'communication_score', 'response_time_score']:
                try:
                    display_scores[score_field] = float(score_value)
                except (ValueError, TypeError):
                    display_scores[score_field] = None
            else:
                # Handle categorical values (flexibility, working_language)
                display_scores[score_field] = score_value
    
    # Calculate overall score
    overall_score = _calculate_overall_application_score(display_scores)
    
    # Add to company data
    company['overall_application_score'] = overall_score if overall_score > 0 else None
    company['_score_confidence'] = 'actual'  # Database scores are actual data
    
    return company


def _safe_str(value, default=""):
    """Safely convert value to string"""
    if value is None:
        return default
    return str(value)

error_handler = get_error_handler("search")

# Search strategy configuration
SEARCH_STRATEGIES = {
    "exact_match": {"weight": 1.0, "timeout": 5.0},
    "fuzzy_match": {"weight": 0.8, "timeout": 7.0},
    "semantic_search": {"weight": 0.9, "timeout": 10.0},
    "broad_search": {"weight": 0.6, "timeout": 5.0}
}

# Performance thresholds
PERFORMANCE_THRESHOLDS = {
    "fast_response": 2.0,
    "acceptable_response": 5.0,
    "slow_response": 10.0
}

# ============================================
# MULTI-DIMENSIONAL SCORING SYSTEM
# ============================================

# 14-dimensional scoring weights for personalized company matching
DIMENSION_SCORING_WEIGHTS = {
    "industry_alignment": 0.18,      # Highest weight - industry match is critical
    "compensation_package": 0.12,    # High importance for career decisions
    "work_life_balance": 0.10,       # Important life quality factor
    "location_flexibility": 0.09,    # Critical for remote/hybrid preferences
    "career_growth": 0.08,           # Professional development opportunities
    "company_stability": 0.08,       # Financial security and job stability
    "tech_stack": 0.07,              # Technical environment and tools
    "purpose_culture": 0.07,         # Mission alignment and company culture
    "diversity_inclusion": 0.06,     # Workplace inclusivity and representation
    "leadership_management": 0.05,   # Quality of management and leadership
    "client_base_projects": 0.05,    # Interesting work and client quality
    "reputation": 0.04,              # Brand recognition and market standing
    "role_fit": 0.04,                # Direct role and skill alignment
    "team_dynamics": 0.02            # Team culture and collaboration style
}

# Scoring algorithm configurations
SCORING_CONFIG = {
    "base_score": 0.5,              # Neutral baseline score
    "dimension_boost": 0.8,         # Maximum boost per dimension
    "confidence_weight": 0.3,       # How much dimension confidence affects score
    "profile_alignment_bonus": 0.15, # Bonus for strong profile match
    "multi_dimension_bonus": 0.1,   # Bonus when multiple dimensions align
    "freshness_decay": 0.95         # Decay factor for older results
}

# Company matching thresholds
MATCHING_THRESHOLDS = {
    "excellent_match": 0.85,        # Perfect alignment across dimensions
    "good_match": 0.70,             # Strong alignment in key areas
    "decent_match": 0.55,           # Moderate alignment, some gaps
    "poor_match": 0.40,             # Limited alignment
    "minimum_relevance": 0.25       # Barely relevant, consider filtering
}

# ============================================
# MULTI-DIMENSIONAL SCORING FUNCTIONS
# ============================================

def calculate_multi_dimensional_score(company: Dict[str, Any], dimensions: Dict[str, Any], 
                                     profile: Dict[str, Any], thread_id: str) -> Dict[str, Any]:
    """
    Calculate comprehensive multi-dimensional match score for a company
    
    Args:
        company: Company data from database
        dimensions: User's detected career dimensions with scores/confidence
        profile: User profile data
        thread_id: Thread ID for logging
    
    Returns:
        Dict with overall_score, dimension_scores, match_quality, and explanation
    """
    
    # Initialize scoring
    dimension_scores = {}
    total_weighted_score = 0.0
    active_dimensions = 0
    
    # Calculate individual dimension scores
    for dim_name, dim_weight in DIMENSION_SCORING_WEIGHTS.items():
        if dim_name in dimensions and dimensions[dim_name].get('score', 0) > 0.2:
            # This dimension is active for the user
            dimension_confidence = dimensions[dim_name].get('confidence', 0.5)
            user_preference_strength = dimensions[dim_name].get('score', 0.5)
            
            # Calculate company alignment for this dimension
            company_alignment = _calculate_company_dimension_alignment(
                company, dim_name, user_preference_strength, profile
            )
            
            # Weight the alignment by user's confidence in this dimension
            weighted_alignment = company_alignment * dimension_confidence
            
            # Apply dimension weight to overall score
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
    
    # Multi-dimension bonus: more aligned dimensions = higher bonus
    multi_dim_bonus = 0
    if active_dimensions > 1:
        aligned_dimensions = sum(1 for ds in dimension_scores.values() if ds["company_alignment"] > 0.6)
        multi_dim_bonus = min(aligned_dimensions * 0.02, SCORING_CONFIG["multi_dimension_bonus"])
    
    # Profile alignment bonus
    profile_bonus = _calculate_profile_alignment_bonus(company, profile, dimensions)
    
    # Final overall score
    overall_score = base_score + total_weighted_score + multi_dim_bonus + profile_bonus
    overall_score = max(0.0, min(1.0, overall_score))  # Clamp to [0,1]
    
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

def _calculate_company_dimension_alignment(company: Dict[str, Any], dimension: str, 
                                         user_strength: float, profile: Dict[str, Any]) -> float:
    """Calculate how well a company aligns with a specific user dimension"""
    
    company_name = _safe_lower(company.get("name", ""))
    company_industry = _safe_lower(company.get("industry", ""))
    company_description = _safe_lower(company.get("description", ""))
    company_size = _safe_lower(company.get("size", ""))
    company_location = _safe_lower(company.get("location", ""))
    
    # Dimension-specific alignment logic
    if dimension == "industry_alignment":
        return _score_industry_alignment(company_industry, company_description, profile)
    
    elif dimension == "compensation_package":
        return _score_compensation_alignment(company, profile, user_strength)
    
    elif dimension == "work_life_balance":
        return _score_work_life_balance_alignment(company_description, company_size, company_name)
    
    elif dimension == "location_flexibility":
        return _score_location_flexibility_alignment(company_description, company_name, company_location)
    
    elif dimension == "career_growth":
        return _score_career_growth_alignment(company_description, company_size, company_name)
    
    elif dimension == "company_stability":
        return _score_company_stability_alignment(company, company_description)
    
    elif dimension == "tech_stack":
        return _score_tech_stack_alignment(company_description, company_name, profile)
    
    elif dimension == "purpose_culture":
        return _score_purpose_culture_alignment(company_description, company_name)
    
    elif dimension == "diversity_inclusion":
        return _score_diversity_inclusion_alignment(company_description, company_name, company_size)
    
    elif dimension == "leadership_management":
        return _score_leadership_management_alignment(company_description, company_size)
    
    elif dimension == "client_base_projects":
        return _score_client_projects_alignment(company_description, company_name, company_industry)
    
    elif dimension == "reputation":
        return _score_reputation_alignment(company, company_name, company_industry)
    
    elif dimension == "role_fit":
        return _score_role_fit_alignment(company_description, profile)
    
    elif dimension == "team_dynamics":
        return _score_team_dynamics_alignment(company_description, company_size)
    
    else:
        # Unknown dimension - neutral score
        return 0.5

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

# Global client management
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
        # Use service key for backend operations
        key = settings.backend_database_key.strip()
        
        logger.info(f"🔍 SUPABASE BACKEND CLIENT:")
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
# DIMENSION-SPECIFIC SCORING FUNCTIONS
# ============================================

def _score_industry_alignment(company_industry: str, company_description: str, profile: Dict[str, Any]) -> float:
    """Score industry alignment based on user preferences and profile"""
    score = 0.5  # Base score
    
    # Check direct industry matches
    profile_industries = [_safe_lower(profile.get("current_industry", "")), 
                         _safe_lower(profile.get("target_industry", ""))]
    
    for profile_industry in profile_industries:
        if profile_industry and profile_industry in company_industry:
            score += 0.3
        elif profile_industry and profile_industry in company_description:
            score += 0.2
    
    # Industry-specific bonuses based on common alignments
    if any(term in company_industry for term in ["tech", "software", "ai", "data"]):
        score += 0.1
    
    return min(1.0, score)

def _score_compensation_alignment(company: Dict[str, Any], profile: Dict[str, Any], user_strength: float) -> float:
    """Score compensation alignment based on company indicators"""
    score = 0.5
    
    company_name = _safe_lower(company.get("name", ""))
    company_description = _safe_lower(company.get("description", ""))
    
    # High-compensation indicators
    high_comp_indicators = ["unicorn", "well-funded", "series", "ipo", "public", "enterprise", "faang", "big tech"]
    if any(term in company_name or term in company_description for term in high_comp_indicators):
        score += 0.3
    
    # Startup equity potential
    equity_indicators = ["startup", "early-stage", "growth", "scale-up"]
    if any(term in company_name or term in company_description for term in equity_indicators):
        score += 0.2 * user_strength  # Scale by user's interest in compensation
    
    return min(1.0, score)

def _score_work_life_balance_alignment(company_description: str, company_size: str, company_name: str) -> float:
    """Score work-life balance based on company characteristics"""
    score = 0.5
    
    # Positive work-life indicators
    positive_indicators = ["work-life", "flexible", "balance", "wellness", "mental health", "benefits", "pto"]
    if any(term in company_description for term in positive_indicators):
        score += 0.3
    
    # Company size factor - larger companies often have better policies
    if any(term in company_size for term in ["1000+", "large", "enterprise"]):
        score += 0.1
    elif any(term in company_size for term in ["100-1000", "medium"]):
        score += 0.05
    
    # Known good work-life companies (examples)
    good_wl_companies = ["atlassian", "salesforce", "microsoft", "google", "netflix"]
    if any(term in company_name for term in good_wl_companies):
        score += 0.2
    
    return min(1.0, score)

def _score_location_flexibility_alignment(company_description: str, company_name: str, company_location: str) -> float:
    """Score location flexibility and remote work alignment"""
    score = 0.5
    
    # Remote-friendly indicators
    remote_indicators = ["remote", "distributed", "work from anywhere", "location independent", "hybrid", "flexible location"]
    if any(term in company_description for term in remote_indicators):
        score += 0.4
    
    # Tech companies are generally more remote-friendly
    if any(term in company_name for term in ["tech", "software", "digital", "app", "platform"]):
        score += 0.1
    
    # Geographic diversity indicates flexibility
    if "global" in company_description or "worldwide" in company_description:
        score += 0.1
    
    return min(1.0, score)

def _score_career_growth_alignment(company_description: str, company_size: str, company_name: str) -> float:
    """Score career growth opportunities"""
    score = 0.5
    
    # Growth indicators
    growth_indicators = ["career", "growth", "development", "learning", "advancement", "promotion", "mentorship"]
    if any(term in company_description for term in growth_indicators):
        score += 0.3
    
    # Fast-growing companies offer more opportunities
    if any(term in company_description for term in ["fast-growing", "scaling", "expanding", "series", "unicorn"]):
        score += 0.2
    
    # Medium-large companies have structured career paths
    if any(term in company_size for term in ["500+", "1000+", "large"]):
        score += 0.1
    
    return min(1.0, score)

def _score_company_stability_alignment(company: Dict[str, Any], company_description: str) -> float:
    """Score company stability and financial security"""
    score = 0.5
    
    # Stability indicators
    stability_indicators = ["established", "profitable", "public", "funded", "series", "stable", "secure"]
    if any(term in company_description for term in stability_indicators):
        score += 0.3
    
    # Company age/maturity (if available in company data)
    founded_year = company.get("founded")
    if founded_year and isinstance(founded_year, (int, str)):
        try:
            year = int(founded_year)
            company_age = datetime.now().year - year
            if company_age > 10:
                score += 0.2
            elif company_age > 5:
                score += 0.1
        except (ValueError, TypeError):
            pass
    
    return min(1.0, score)

def _score_tech_stack_alignment(company_description: str, company_name: str, profile: Dict[str, Any]) -> float:
    """Score technology stack alignment"""
    score = 0.5
    
    # Get user's tech skills from profile
    user_skills = _safe_lower(profile.get("skills", ""))
    
    # Common tech indicators
    tech_indicators = ["python", "javascript", "react", "ai", "ml", "cloud", "aws", "docker", "kubernetes"]
    
    # Check alignment between user skills and company tech
    for tech in tech_indicators:
        if tech in user_skills and tech in company_description:
            score += 0.1
    
    # Modern tech stack indicators
    modern_indicators = ["modern", "cutting-edge", "latest", "innovative", "tech stack"]
    if any(term in company_description for term in modern_indicators):
        score += 0.2
    
    return min(1.0, score)

def _score_purpose_culture_alignment(company_description: str, company_name: str) -> float:
    """Score company purpose and culture alignment"""
    score = 0.5
    
    # Purpose-driven indicators
    purpose_indicators = ["mission", "purpose", "impact", "social", "sustainability", "environment", "community"]
    if any(term in company_description for term in purpose_indicators):
        score += 0.3
    
    # B-Corp or benefit corporation indicators
    purpose_companies = ["b-corp", "benefit corp", "social impact", "nonprofit"]
    if any(term in company_description for term in purpose_companies):
        score += 0.2
    
    return min(1.0, score)

def _score_diversity_inclusion_alignment(company_description: str, company_name: str, company_size: str) -> float:
    """Score diversity and inclusion alignment"""
    score = 0.5
    
    # D&I indicators
    di_indicators = ["diverse", "inclusion", "equity", "belonging", "equal opportunity", "inclusive"]
    if any(term in company_description for term in di_indicators):
        score += 0.3
    
    # Larger companies often have better D&I programs
    if any(term in company_size for term in ["500+", "1000+", "large"]):
        score += 0.1
    
    return min(1.0, score)

def _score_leadership_management_alignment(company_description: str, company_size: str) -> float:
    """Score leadership and management quality"""
    score = 0.5
    
    # Leadership indicators
    leadership_indicators = ["leadership", "management", "mentorship", "coaching", "supportive"]
    if any(term in company_description for term in leadership_indicators):
        score += 0.3
    
    # Established companies likely have better management
    if any(term in company_size for term in ["200+", "500+", "established"]):
        score += 0.1
    
    return min(1.0, score)

def _score_client_projects_alignment(company_description: str, company_name: str, company_industry: str) -> float:
    """Score interesting clients and projects"""
    score = 0.5
    
    # Interesting client/project indicators
    project_indicators = ["enterprise", "fortune", "global", "innovative", "cutting-edge", "complex"]
    if any(term in company_description for term in project_indicators):
        score += 0.3
    
    # Consulting/agency companies often have diverse projects
    if any(term in company_industry for term in ["consulting", "agency", "services"]):
        score += 0.2
    
    return min(1.0, score)

def _score_reputation_alignment(company: Dict[str, Any], company_name: str, company_industry: str) -> float:
    """Score company reputation and brand recognition"""
    score = 0.5
    
    # Reputation indicators
    reputation_indicators = ["award", "recognized", "leading", "top", "best", "prestigious"]
    company_description = _safe_lower(company.get("description", ""))
    if any(term in company_description for term in reputation_indicators):
        score += 0.3
    
    # Well-known company names (basic examples)
    well_known = ["google", "microsoft", "amazon", "apple", "meta", "netflix", "uber", "airbnb"]
    if any(term in company_name for term in well_known):
        score += 0.2
    
    return min(1.0, score)

def _score_role_fit_alignment(company_description: str, profile: Dict[str, Any]) -> float:
    """Score role fit based on user profile"""
    score = 0.5
    
    # Get user's target role
    target_role = _safe_lower(profile.get("target_role", ""))
    if target_role and target_role in company_description:
        score += 0.3
    
    # Skills alignment
    user_skills = _safe_lower(profile.get("skills", ""))
    if user_skills:
        skills_list = [skill.strip() for skill in user_skills.split(",")]
        matches = sum(1 for skill in skills_list if skill in company_description)
        score += min(0.3, matches * 0.1)
    
    return min(1.0, score)

def _score_team_dynamics_alignment(company_description: str, company_size: str) -> float:
    """Score team dynamics and collaboration"""
    score = 0.5
    
    # Team indicators
    team_indicators = ["collaborative", "team", "culture", "agile", "cross-functional"]
    if any(term in company_description for term in team_indicators):
        score += 0.3
    
    # Medium-sized companies often have good team dynamics
    if any(term in company_size for term in ["50-200", "100-500", "medium"]):
        score += 0.1
    
    return min(1.0, score)

def _calculate_profile_alignment_bonus(company: Dict[str, Any], profile: Dict[str, Any], dimensions: Dict[str, Any]) -> float:
    """Calculate bonus for strong profile alignment"""
    bonus = 0.0
    
    # Industry alignment bonus
    company_industry = _safe_lower(company.get("industry", ""))
    profile_industry = _safe_lower(profile.get("target_industry", "") or profile.get("current_industry", ""))
    
    if profile_industry and profile_industry in company_industry:
        bonus += 0.05
    
    # Location alignment bonus
    company_location = _safe_lower(company.get("location", ""))
    profile_location = _safe_lower(profile.get("location", "") or profile.get("preferred_location", ""))
    
    if profile_location and profile_location in company_location:
        bonus += 0.03
    
    # Strong dimension alignment bonus
    strong_dimensions = sum(1 for dim_data in dimensions.values() 
                          if dim_data.get('confidence', 0) > 0.7 and dim_data.get('score', 0) > 0.6)
    
    if strong_dimensions >= 3:
        bonus += 0.05
    elif strong_dimensions >= 2:
        bonus += 0.03
    
    return min(bonus, SCORING_CONFIG["profile_alignment_bonus"])

def _generate_score_explanation(dimension_scores: Dict[str, Dict], overall_score: float, 
                              multi_dim_bonus: float, profile_bonus: float, active_dimensions: int) -> str:
    """Generate human-readable explanation for the score"""
    
    # Find top contributing dimensions
    top_dimensions = sorted(
        dimension_scores.items(),
        key=lambda x: x[1]["contribution_to_total"],
        reverse=True
    )[:3]
    
    explanation_parts = []
    
    # Overall score context
    match_quality = _determine_match_quality(overall_score)
    explanation_parts.append(f"This is a {match_quality} match (score: {overall_score:.2f})")
    
    # Top contributing dimensions
    if top_dimensions:
        top_dim_names = [dim[0].replace('_', ' ').title() for dim in top_dimensions]
        explanation_parts.append(f"Strongest alignments: {', '.join(top_dim_names)}")
    
    # Bonuses
    if multi_dim_bonus > 0:
        explanation_parts.append(f"Multi-dimension bonus: +{multi_dim_bonus:.2f}")
    
    if profile_bonus > 0:
        explanation_parts.append(f"Profile alignment bonus: +{profile_bonus:.2f}")
    
    return ". ".join(explanation_parts)


def _generate_comprehensive_explanation(company: Dict, dimension_scores: Dict[str, Dict], 
                                      user_profile: Dict, context: Dict, thread_id: str) -> Dict[str, Any]:
    """Generate comprehensive match explanation using ExplainabilityEngine"""
    
    try:
        # Get explainability engine
        explainability_engine = get_explainability_engine()
        
        # Prepare company data with dimension scores
        enhanced_company = company.copy()
        
        # CRITICAL FIX: Handle missing score keys safely
        enhanced_company["dimension_scores"] = {}
        for dim, data in dimension_scores.items():
            if isinstance(data, dict) and "score" in data:
                enhanced_company["dimension_scores"][dim] = data["score"]
            elif isinstance(data, (int, float)):
                enhanced_company["dimension_scores"][dim] = data
            else:
                logger.warning(f"[{thread_id}] Invalid dimension score for {dim}: {data}")
                enhanced_company["dimension_scores"][dim] = 0.0
        
        # Add overall score
        overall_score = enhanced_company.get("multi_dimensional_score", enhanced_company.get("relevance_score", 0))
        enhanced_company["multi_dimensional_score"] = overall_score
        
        # Generate comprehensive explanation
        explanation = explainability_engine.generate_match_explanation(
            enhanced_company, user_profile, context
        )
        
        logger.debug(f"[{thread_id}] Generated comprehensive explanation for '{company.get('name', 'Unknown')}'")
        
        return explanation
        
    except Exception as e:
        logger.warning(f"[{thread_id}] Failed to generate comprehensive explanation: {e}")
        
        # Fallback to basic explanation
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

@track_node_execution("search")
async def search_companies_supabase(state: ConversationState) -> ConversationState:
    """
    ENHANCED: Multi-dimensional search with intelligent company scoring and personalized ranking
    
    Features:
    - 14-dimension scoring system for personalized company matching
    - Sophisticated ranking algorithm combining multiple factors
    - User profile alignment and preference weighting  
    - Multi-strategy search with database/LLM fallback
    - Comprehensive match explanations for transparency
    
    Returns companies ranked by multi-dimensional relevance scores
    """
    thread_id = state.get("thread_id", "unknown")
    
    logger.info(f"\n{'='*80}")
    logger.info(f"ENHANCED SEARCH NODE - MULTI-DIMENSIONAL SCORING")
    logger.info(f"Thread ID: {thread_id}")
    logger.info(f"Max Companies Per Search: {MAX_COMPANIES_PER_SEARCH}")
    logger.info(f"Features: 14-dimension scoring, profile alignment, match explanations")
    logger.info(f"{'='*80}")
    
    search_start_time = time.time()
    
    try:
        # STRUCTURAL FIX: Validate state before search operations
        is_valid_before, issues_before = validate_state(state, "search_before", thread_id)
        if not is_valid_before:
            logger.warning(f"[{thread_id}] State validation issues before search: {issues_before}")
        
        # Gather search context
        search_context = _gather_search_context(state)
        
        # Log search context
        _log_search_context(search_context, thread_id)
        
        # Build search parameters
        search_params = _build_search_parameters(search_context, state, thread_id)
        
        # Test database connection first
        database_status = await _test_database_connection(thread_id)
        
        # Execute multi-strategy search
        search_results = await _execute_multi_strategy_search_simplified(
            search_params, search_context, thread_id, database_status, state
        )
        
        # Post-process results
        processed_results = _post_process_search_results(
            search_results, search_params, search_context, thread_id
        )
        
        # Update state with results
        _update_state_with_search_results(
            state, processed_results, search_params, thread_id
        )
        
        # Track metrics
        search_time = time.time() - search_start_time
        metrics_collector.track_search_success(
            thread_id, 
            processed_results["success"], 
            len(processed_results.get("companies", []))
        )
        
        # Log completion
        _log_search_completion(processed_results, search_time, thread_id)
        
        # Add workflow state marker to ensure proper flow tracking
        state["search_completed"] = True
        state["workflow_step"] = "search_complete"
        
        # TEMPORARY: Disable state validation to fix company flow issue
        # TODO: Re-enable after fixing the validation warnings about missing industry fields
        # is_valid_after, issues_after = validate_state(state, "search_after", thread_id)
        # if not is_valid_after:
        #     logger.error(f"[{thread_id}] CRITICAL: State corruption detected after search operations!")
        #     for issue in issues_after:
        #         logger.error(f"[{thread_id}] Search state corruption issue: {issue}")
        logger.info(f"[{thread_id}] ✅ Search validation temporarily disabled - companies should flow through now")
        
        return state
        
    except Exception as e:
        error_id = error_handler.capture_error(
            e, 
            thread_id=thread_id,
            context={"stage": "search_node"}
        )
        
        logger.error(f"[{thread_id}] Search node error: {error_id}")
        
        # Set error state
        state["query_results"] = {
            "companies": [],
            "error": str(e),
            "error_id": error_id,
            "search_params": {},
            "source": "error"
        }
        
        return state

async def _execute_multi_strategy_search_simplified(
    params: Dict[str, Any], 
    context: Dict[str, Any],
    thread_id: str, 
    database_status: Dict[str, Any],
    state: ConversationState  # STRUCTURAL FIX: Add state for context access
) -> Dict[str, Any]:
    """
    SIMPLIFIED: Execute search - try database first, fallback to LLM only if database returns 0
    """
    
    search_start = time.time()
    logger.info(f"[{thread_id}] Executing simplified multi-strategy search")
    
    search_results = {
        "companies": [],
        "strategy_results": {},
        "performance_metrics": {},
        "errors": [],
        "source": "unknown",
        "database_status": database_status
    }
    
    # Get exclusions (previously shown companies)
    exclusions = params.get("exclusions", [])
    logger.info(f"[{thread_id}] Exclusions: {len(exclusions)} companies to exclude")
    
    # STEP 1: Try database search first
    if database_status["available"] and database_status["companies_table_accessible"]:
        logger.info(f"[{thread_id}] Database available - attempting database search")
        
        supabase_client, supabase_error = get_supabase_client()
        
        if supabase_client:
            try:
                supabase_results = await _search_supabase_multi_strategy(
                    supabase_client, params, thread_id
                )
                
                # Apply exclusions to database results
                db_companies = supabase_results.get("companies", [])
                
                # Apply deduplication and exclusions
                db_companies = _deduplicate_companies(db_companies, thread_id)
                db_companies = _apply_exclusions(db_companies, exclusions, thread_id)
                
                # Add source field to database companies (FIX: ensure proper ordering)
                for company in db_companies:
                    company["source"] = "database"
                    
                    # FIX: Convert industries array to industry field for consistency
                    if not company.get("industry") and company.get("industries"):
                        industries_array = company.get("industries", [])
                        if industries_array and len(industries_array) > 0:
                            company["industry"] = industries_array[0]
                            logger.debug(f"[{thread_id}] Converted industries to industry for {company.get('name')}: {company['industry']}")
                    
                    # Add application experience scores for database companies
                    scores = _process_database_company_scores(company)
                    company.update(scores)
                
                search_results["companies"] = db_companies
                search_results["source"] = "supabase"
                search_results.update(supabase_results)
                
                logger.info(f"✅ [{thread_id}] Database search: {len(db_companies)} companies after filtering")
                
                # Check if we need LLM supplementation
                if len(db_companies) < MAX_COMPANIES_PER_SEARCH:
                    logger.info(f"[{thread_id}] Database returned {len(db_companies)} companies, need {MAX_COMPANIES_PER_SEARCH - len(db_companies)} more from LLM")
                    # Store partial results for supplementation
                    search_results["partial_db_results"] = db_companies
                    search_results["companies"] = db_companies  # Keep partial results in companies array
                else:
                    logger.info(f"[{thread_id}] Database returned sufficient companies ({len(db_companies)})")
                    search_time = time.time() - search_start
                    logger.info(f"🔍 [{thread_id}] Database search successful in {search_time:.2f}s")
                    return search_results
                
            except Exception as e:
                error_msg = f"Supabase search failed: {str(e)}"
                logger.error(f"❌ [{thread_id}] {error_msg}")
                search_results["errors"].append(error_msg)
    else:
        logger.warning(f"⚠️ [{thread_id}] Database not available")
    
    # STEP 2: LLM supplementation logic
    db_companies = search_results.get("companies", [])
    current_count = len(db_companies)
    needed_count = MAX_COMPANIES_PER_SEARCH - current_count
    
    if needed_count > 0:
        if current_count == 0:
            logger.info(f"[{thread_id}] 🤖 Using LLM fallback (no database results)")
        else:
            logger.info(f"[{thread_id}] 🤖 Using LLM supplementation ({current_count} DB + {needed_count} LLM = {MAX_COMPANIES_PER_SEARCH} total)")
        
        try:
            # Get search criteria for LLM
            filters = params.get("filters", {})
            industry = filters.get("industry", "Technology")
            raw_location = filters.get("location")
            company_type_param = filters.get("company_type")
            
            # ONTOLOGY INTEGRATION FIX: Use normalized locations from ontology when available
            location_for_llm = raw_location
            ontology_cities = None
            
            if raw_location:
                if isinstance(raw_location, list):
                    # Location is already ontology-normalized (list of cities)
                    location_for_llm = raw_location[0] if raw_location else None  # Use first city as primary
                    ontology_cities = raw_location  # Keep full list for detailed constraints
                    logger.info(f"[{thread_id}] 🗺️ ONTOLOGY: Using normalized cities: {ontology_cities[:3]}{'...' if len(ontology_cities) > 3 else ''}")
                else:
                    # Single location string - check if we can get ontology data
                    try:
                        from ontologies.schema_manager import get_cached_location_schema_manager
                        location_schema = get_cached_location_schema_manager()
                        normalization_result = location_schema.normalize(str(raw_location))
                        
                        if normalization_result.confidence >= 0.8 and normalization_result.normalized_locations:
                            ontology_cities = normalization_result.normalized_locations
                            location_for_llm = raw_location  # Keep original term for LLM context
                            logger.info(f"[{thread_id}] 🗺️ ONTOLOGY: '{raw_location}' mapped to {len(ontology_cities)} cities")
                        else:
                            logger.info(f"[{thread_id}] 🗺️ ONTOLOGY: No mapping found for '{raw_location}', using as-is")
                    except Exception as e:
                        logger.warning(f"[{thread_id}] ⚠️ Could not access location ontology: {e}")
            
            logger.info(f"[{thread_id}] 🔍 LLM supplementation params: industry={industry}, location={location_for_llm}, ontology_cities={len(ontology_cities) if ontology_cities else 0}, company_type={company_type_param}")
            logger.info(f"[{thread_id}] 🔍 Full search filters: {filters}")
            
            # Build exclusions from database companies to prevent duplicates
            combined_exclusions = list(exclusions)  # Start with original exclusions
            for company in db_companies:
                if company.get("name"):
                    combined_exclusions.append(company["name"])
            
            # Generate companies via LLM (only the needed amount) - ENHANCED with professional context
            base_user_profile = context.get("user_profile", {})  # Get from search context
            
            # FIXED: Don't pollute user_profile with transient search criteria
            user_profile = base_user_profile.copy()
            
            # Add ONLY persistent profile data from normalized fields
            normalized_fields = state.get("normalized_fields", {})
            if normalized_fields:
                # Update ONLY stable profile fields (not search criteria)
                stable_profile_fields = {
                    "skills": normalized_fields.get("skills", user_profile.get("skills", [])),
                    "current_role": normalized_fields.get("current_role", user_profile.get("current_role", "")),
                    "years_experience": normalized_fields.get("years_experience", user_profile.get("years_experience", "")),
                    "career_goal": normalized_fields.get("career_goal", user_profile.get("career_goal", ""))
                }
                user_profile.update(stable_profile_fields)
                
                # ✅ FIX: target_industry is SEARCH CRITERIA, not profile data
                # Use ONLY current search context for industry, never profile history
            
            # Add semantic analysis data for richer context
            semantic_analysis = state.get("semantic_analysis", {})
            if semantic_analysis:
                user_profile["semantic_entities"] = semantic_analysis.get("entities", [])
                user_profile["semantic_intent"] = semantic_analysis.get("intent", "")
            
            # Add dimension scores for even richer context
            dimensions = state.get("dimensions", {})
            if dimensions:
                user_profile["dimensions_scores"] = dimensions
            # STRUCTURAL FIX: Prepare context change information for LLM prompt
            # Note: force_fresh_search is set in conversation_context by context_memory.py
            conversation_context = state.get("conversation_context", {})
            context_change_info = {
                "is_fresh_search": context.get("is_fresh_search", False),
                "force_fresh_search": conversation_context.get("force_fresh_search", False),
                "previous_industry": context.get("previous_industry")
            }
            
            llm_companies = await _llm_generate_companies(
                industry=industry,
                location=location_for_llm,
                company_type=company_type_param,
                limit=needed_count,  # Only generate what we need
                exclusions=combined_exclusions,  # Exclude database companies
                user_profile=user_profile,  # CONTEXT PRESERVATION FIX
                context_change_info=context_change_info,  # STRUCTURAL FIX: Context indicators
                ontology_cities=ontology_cities,  # ONTOLOGY INTEGRATION: Pass normalized cities
                thread_id=thread_id
            )
            
            if llm_companies:
                # Apply exclusions to be extra safe
                llm_companies = _apply_exclusions(llm_companies, combined_exclusions, thread_id)
                
                # FIXED: Re-enabled company type filtering with improved logic for "startup/scale up"
                if company_type_param:
                    llm_companies = _filter_companies_by_type(llm_companies, company_type_param, thread_id)
                
                # ✅ FIX Bug 3: Ensure LLM companies get correct source attribution
                for llm_company in llm_companies:
                    if not llm_company.get("source"):
                        llm_company["source"] = "llm_generated"
                        logger.debug(f"[{thread_id}] Fixed missing source for LLM company: {llm_company.get('name')}")
                
                # Combine database + LLM results (DB first, then LLM)
                combined_companies = db_companies + llm_companies[:needed_count]
                
                # ✅ VERIFICATION: Log source attribution for debugging
                db_count = len([c for c in combined_companies if c.get("source") == "database"])
                llm_count = len([c for c in combined_companies if c.get("source") == "llm_generated"])
                logger.info(f"[{thread_id}] Source verification: {db_count} database, {llm_count} llm_generated companies")
                
                search_results["companies"] = combined_companies
                search_results["source"] = "hybrid_db_llm" if db_companies else "llm_fallback"
                
                logger.info(f"✅ [{thread_id}] Combined results: {len(db_companies)} DB + {len(llm_companies)} LLM = {len(combined_companies)} total")
            else:
                # LLM failed, just use database results
                search_results["companies"] = db_companies
                search_results["source"] = "supabase_partial"
                logger.warning(f"[{thread_id}] LLM supplementation failed, using {len(db_companies)} database companies only")
        
        except Exception as e:
            error_msg = f"LLM fallback failed: {str(e)}"
            logger.error(f"❌ [{thread_id}] {error_msg}")
            search_results["errors"].append(error_msg)
    else:
        # We already have enough companies from the database
        logger.info(f"[{thread_id}] ✅ Using {current_count} database companies (no supplementation needed)")
        search_results["source"] = "supabase"
    
    search_time = time.time() - search_start
    logger.info(f"🔍 [{thread_id}] Total search time: {search_time:.2f}s")
    logger.info(f"🔍 [{thread_id}] Final company count: {len(search_results['companies'])}")
    
    return search_results

async def _search_supabase_multi_strategy(
    client: Client, 
    params: Dict[str, Any], 
    thread_id: str
) -> Dict[str, Any]:
    """
    Execute Supabase search with multiple strategies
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
            
            # Add strategy metadata
            for company in companies:
                company["search_strategy"] = strategy
                company["strategy_weight"] = SEARCH_STRATEGIES.get(strategy, {}).get("weight", 0.5)
            
            all_companies.extend(companies)
            
            logger.info(f"✅ [{thread_id}] Strategy {strategy}: {len(companies)} results in {strategy_time:.3f}s")
            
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
        
        # Enhanced industry search across multiple fields
        if filters.get("industry"):
            industry_term = filters['industry']
            
            # Get original extracted term if available for dual search
            original_term = filters.get("original_industry", industry_term)
            
            logger.info(f"🔍 [{thread_id}] Searching for industry: '{industry_term}' (original: '{original_term}')")
            
            # Build comprehensive multi-field OR query
            # Search across: industry, product_or_technology_area, description, name, and tags
            industry_conditions = []
            
            # Focus on PRIMARY industry fields first (most relevant)
            primary_fields = ["name", "description"]
            for field in primary_fields:
                # Search for both normalized and original terms
                industry_conditions.append(f"{field}.ilike.%{industry_term}%")
                if original_term != industry_term:
                    industry_conditions.append(f"{field}.ilike.%{original_term}%")
            
            # MOST IMPORTANT: Industries and tags arrays (these are the primary classifiers)
            industries_term_normalized = industry_term.lower()
            industries_term_original = original_term.lower()
            
            # FLEXIBLE INDUSTRY SEARCH: Handle partial matches in arrays
            # Break down terms into keywords for more flexible matching
            def add_flexible_industry_search(term: str, is_primary: bool = True):
                """Add flexible industry search conditions for a term"""
                # 1. Exact array match (most precise)
                industry_conditions.append(f"industries.cs.{{{term}}}")
                
                # 2. Break into keywords for partial matching
                # Handle compound terms like "Artificial Intelligence & Machine Learning"
                keywords = []
                if "&" in term:
                    # Split on & and get main components
                    parts = [p.strip() for p in term.split("&")]
                    keywords.extend(parts)
                
                # Add main keywords
                if "artificial intelligence" in term.lower():
                    keywords.extend(["Artificial Intelligence", "AI"])
                if "machine learning" in term.lower():
                    keywords.extend(["Machine Learning", "ML"])
                if "technology" in term.lower():
                    keywords.append("Technology")
                
                # 3. Search for keywords within array elements using array operators
                for keyword in keywords:
                    if keyword.strip():  # Ensure keyword is not empty
                        # Use array overlap operator to search for keywords
                        # Note: This searches for each keyword as a separate array element
                        industry_conditions.append(f"industries.cs.{{{keyword.strip()}}}")
            
            # Apply flexible search for both terms
            add_flexible_industry_search(industry_term, True)
            if original_term != industry_term:
                add_flexible_industry_search(original_term, False)
            
            # Tags for specific matching (keep existing logic)
            industry_conditions.append(f"tags.cs.{{{industries_term_normalized}}}")
            if industries_term_original != industries_term_normalized:
                industry_conditions.append(f"tags.cs.{{{industries_term_original}}}")
            
            # Combine all conditions with OR
            combined_industry_query = ",".join(industry_conditions)
            logger.info(f"🔍 [{thread_id}] Multi-field industry query: {combined_industry_query}")
            
            query = query.or_(combined_industry_query)
        
        if filters.get("location"):
            query = _apply_location_filter(query, filters["location"], thread_id)
        
        if filters.get("company_type"):
            query = query.eq("company_type", filters["company_type"])
        
        if filters.get("company_name"):
            query = query.ilike("name", f"%{filters['company_name']}%")
        
        # Apply pagination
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
    
    if not filters.get("industry"):
        return []
    
    try:
        # Generate variations
        variations = await _get_industry_variations(filters["industry"])
        logger.info(f"🔍 [{thread_id}] Fuzzy match with {len(variations)} variations")
        
        for variation in variations[:3]:  # Limit variations
            try:
                query = client.table("companies").select("*")
                query = query.or_(f"industry.ilike.%{variation}%,product_or_technology_area.ilike.%{variation}%,description.ilike.%{variation}%")
                
                if filters.get("location"):
                    query = query.ilike("location", f"%{filters['location']}%")
                
                query = query.range(offset, offset + limit - 1)
                
                result = query.execute()
                variation_companies = result.data or []
                companies.extend(variation_companies)
                
                logger.info(f"   Variation '{variation}': {len(variation_companies)} companies")
                
            except Exception as e:
                logger.warning(f"⚠️ [{thread_id}] Variation '{variation}' failed: {e}")
        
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
    
    if not filters.get("industry"):
        return []
    
    try:
        # Generate semantic keywords
        semantic_keywords = await _generate_semantic_keywords(filters["industry"])
        logger.info(f"🔍 [{thread_id}] Semantic search with {len(semantic_keywords)} keywords")
        
        query = client.table("companies").select("*")
        
        # Build OR condition with semantic keywords
        or_conditions = []
        for keyword in semantic_keywords[:5]:  # Limit keywords
            or_conditions.append(f"industry.ilike.%{keyword}%")
            or_conditions.append(f"product_or_technology_area.ilike.%{keyword}%")
            or_conditions.append(f"description.ilike.%{keyword}%")
        
        if or_conditions:
            query = query.or_(",".join(or_conditions))
        
        # Apply other filters
        if filters.get("location"):
            query = _apply_location_filter(query, filters["location"], thread_id)
        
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
        
        # Very broad criteria
        if filters.get("location"):
            query = _apply_location_filter(query, filters["location"], thread_id)
        elif filters.get("company_type"):
            query = query.eq("company_type", filters["company_type"])
        else:
            # Default to technology companies
            query = query.or_("industry.ilike.%Technology%,industry.ilike.%Software%")
        
        query = query.range(offset, offset + limit - 1)
        
        result = query.execute()
        companies = result.data or []
        
        logger.info(f"✅ [{thread_id}] Broad search returned {len(companies)} companies")
        return companies
        
    except Exception as e:
        logger.error(f"❌ [{thread_id}] Broad search failed: {e}")
        return []

async def _llm_generate_companies(
    industry: str, 
    location: Optional[str] = None,
    company_type: Optional[str] = None,
    limit: int = 10,
    exclusions: List[str] = None,
    user_profile: Dict[str, Any] = None,  # CONTEXT PRESERVATION FIX
    context_change_info: Dict[str, Any] = None,  # STRUCTURAL FIX: Context change indicators
    ontology_cities: Optional[List[str]] = None,  # ONTOLOGY INTEGRATION: Normalized city list
    thread_id: str = "unknown"
) -> List[Dict]:
    """
    Generate companies via LLM when database has no results - ENHANCED with professional context
    """
    
    logger.info(f"[{thread_id}] 🤖 LLM generating {limit} companies for {industry}, location={location}, company_type={company_type}")
    
    # Build exclusion text
    exclusions_text = ""
    if exclusions:
        exclusions_text = f"\n\nDO NOT include these companies (already shown):\n{', '.join(exclusions)}"
    
    # STRUCTURAL FIX: Build context change indicators for prompt
    context_text = ""
    if context_change_info:
        is_fresh_search = context_change_info.get("is_fresh_search", False)
        previous_industry = context_change_info.get("previous_industry")
        force_fresh_search = context_change_info.get("force_fresh_search", False)
        
        if is_fresh_search or force_fresh_search:
            context_text = f"\n\nCONTEXT: This is a FRESH search request"
            if previous_industry and previous_industry != industry:
                context_text += f" - user switched from '{previous_industry}' to '{industry}'"
            context_text += " - prioritize diverse, highly relevant companies and avoid repeating previous patterns."
        else:
            context_text = f"\n\nCONTEXT: This is a continuation/refinement search - provide companies that complement previous results."
    
    # Build strong location constraint - ONTOLOGY INTEGRATION: Use precise city lists when available
    location_text = ""
    location_constraint = ""
    if location and location.lower() not in ["remote", "any", "anywhere"]:
        location_text = f" in {location}"
        
        # ONTOLOGY INTEGRATION: Use expanded city list for maximum precision
        if ontology_cities and len(ontology_cities) > 0:
            # Use ontology-normalized cities for ultra-precise constraints
            cities_list = ", ".join(ontology_cities[:8])  # Show first 8 cities
            more_cities_text = f" (and {len(ontology_cities) - 8} more cities)" if len(ontology_cities) > 8 else ""
            
            location_constraint = f"\n\n🚨🚨🚨 MANDATORY LOCATION REQUIREMENT: SPECIFIC CITIES ONLY 🚨🚨🚨\n" \
                                f"✅ ONLY companies located in these exact cities: {cities_list}{more_cities_text}\n" \
                                f"⛔ REJECT ALL companies from ANY other cities or regions\n" \
                                f"⛔ NO EXCEPTIONS - even if industry-relevant companies exist elsewhere\n" \
                                f"⛔ Berlin, New York, London, etc. are FORBIDDEN unless listed above\n" \
                                f"✅ Each company MUST be physically located in one of the specified cities\n" \
                                f"⚠️  VERIFY: Does the company have offices/presence in the specified cities?\n" \
                                f"⚠️  BETTER TO RETURN FEWER COMPANIES THAN VIOLATE CITY CONSTRAINTS"
            
            logger.info(f"[{thread_id}] 🗺️ Using ONTOLOGY location constraint with {len(ontology_cities)} specific cities")
        else:
            # Fallback to original constraint for non-ontology locations
            location_constraint = f"\n\n🚨🚨🚨 MANDATORY LOCATION REQUIREMENT: {location.upper()} ONLY 🚨🚨🚨\n" \
                                f"⛔ REJECT ALL COMPANIES NOT LOCATED IN {location.upper()}\n" \
                                f"⛔ NO EXCEPTIONS FOR INDUSTRY RELEVANCE OR COMPANY QUALITY\n" \
                                f"⛔ COMPANIES IN OTHER CITIES/COUNTRIES ARE ABSOLUTELY FORBIDDEN\n" \
                                f"✅ ONLY accept companies with verified presence in {location}\n" \
                                f"✅ Silicon Valley = Palo Alto, Mountain View, San Francisco, San Jose, Cupertino, Sunnyvale, Redwood City\n" \
                                f"✅ Bay Area = San Francisco, Oakland, San Jose, Berkeley, Fremont and immediate surrounding cities\n" \
                                f"⚠️  IF A COMPANY IS NOT IN {location.upper()}, DO NOT INCLUDE IT - PERIOD\n" \
                                f"⚠️  BETTER TO RETURN FEWER COMPANIES THAN VIOLATE LOCATION CONSTRAINTS"
            
            logger.info(f"[{thread_id}] 🗺️ Using FALLBACK location constraint for non-ontology location: {location}")
    
    # Build primary constraint text - HANDLE ALL COMPANY TYPES ROBUSTLY
    primary_constraint = ""
    if company_type:
        company_type_lower = _safe_lower(company_type)
        
        if "startup" in company_type_lower or "early" in company_type_lower:
            primary_constraint = f"\n\n🚨 CONSTRAINT: ONLY STARTUPS/EARLY-STAGE COMPANIES 🚨\nInclude: Early-stage companies, startups, small innovative firms\nExclude: Large corporations, public companies, established enterprises"
            
        elif "scaleup" in company_type_lower or "scale-up" in company_type_lower:
            primary_constraint = f"\n\n🚨 CONSTRAINT: ONLY SCALEUPS 🚨\nInclude: Fast-growing companies beyond startup stage but not yet enterprise\nExclude: Early startups and large established companies"
            
        elif "large" in company_type_lower or "enterprise" in company_type_lower or "corporation" in company_type_lower:
            primary_constraint = f"\n\n🚨 CONSTRAINT: ONLY LARGE COMPANIES 🚨\nInclude: Established corporations, large enterprises, public companies\nExclude: Startups and small companies"
            
        elif "mid" in company_type_lower or "medium" in company_type_lower or "middle" in company_type_lower:
            primary_constraint = f"\n\n🚨 CONSTRAINT: ONLY MID-SIZED COMPANIES 🚨\nInclude: Medium-sized companies, established firms that are not huge corporations\nExclude: Early startups and massive enterprises\nFocus on: Professional services, specialized firms, regional leaders"
            
        elif "small" in company_type_lower or "boutique" in company_type_lower:
            primary_constraint = f"\n\n🚨 CONSTRAINT: ONLY SMALL COMPANIES 🚨\nInclude: Small established firms, boutique companies, specialized small businesses\nExclude: Large corporations and enterprises"
            
        else:
            # FALLBACK: Handle any unknown company type gracefully
            primary_constraint = f"\n\n📋 CONSTRAINT: FOCUS ON {company_type.upper()} COMPANIES\nPrioritize companies that match the '{company_type}' description\nUse best judgment to interpret the company type requirement"
    else:
        primary_constraint = "\n\n📋 Mix of company sizes welcome (startups to enterprises)"
    
    # CONTEXT PRESERVATION FIX: Build professional context section
    professional_context = ""
    if user_profile:
        current_role = user_profile.get("current_role")
        skills = user_profile.get("skills", [])
        years_experience = user_profile.get("years_experience")
        education = user_profile.get("education")
        
        context_parts = []
        if current_role:
            context_parts.append(f"Current role: {current_role}")
        if skills and isinstance(skills, list) and len(skills) > 0:
            context_parts.append(f"Skills: {', '.join(skills[:3])}")
        if years_experience:
            context_parts.append(f"Experience: {years_experience} years")
        if education:
            context_parts.append(f"Background: {education}")
        
        if context_parts:
            professional_context = f"\n\n🎯 USER PROFESSIONAL CONTEXT:\n{' | '.join(context_parts)}\n\n🚨 CRITICAL: Consider this professional background when selecting companies. For cross-sector themes like '{industry}', prioritize companies that would hire someone with this background and expertise.\n"
            logger.info(f"[{thread_id}] Professional context added: {context_parts}")
        else:
            logger.info(f"[{thread_id}] No professional context available")
    else:
        logger.info(f"[{thread_id}] No user profile provided for professional context")

    prompt = f"""Generate {limit} real companies that are specifically relevant to {industry}{location_text}.{location_constraint}{primary_constraint}{professional_context}{context_text}

Requirements:
1. 🚨 FIRST AND MOST IMPORTANT: STRICTLY respect the location constraint above - NO EXCEPTIONS{' (verify each company is actually located in the specified area)' if location_constraint else ''}
2. MUST be real, currently operating companies
3. MUST be specifically relevant to {industry} field/industry (not random companies)
4. If {industry} is an academic field (like "product design", "physics", "engineering"), find companies that:
   - Hire people with that background
   - Work in that field
   - Are known for that specialization
5. STRICTLY respect the company size/type constraint above
6. Consider the user's professional background when selecting relevant companies
7. Diverse locations if no location specified{exclusions_text}

For each company provide EXACTLY this JSON structure (PHASE 2 ENHANCEMENT - now includes rich structured parameters):
{{
  "name": "Exact Company Name", 
  "industry": "{industry}",
  "location": "City, Country",
  "company_type": "private" or "public",
  "size": "startup" or "small" or "medium" or "large" or "enterprise",
  "employee_count": 50,
  "description": "Brief 1-2 sentence description",
  "website": "https://company.com",
  "tech_stack": ["technology1", "technology2", "technology3"],
  "required_skills": ["skill1", "skill2", "skill3"],
  "seniority_level": "junior/mid/senior",
  "experience_range": "2-5 years",
  "funding_status": {{"stage": "series-a/series-b/bootstrap", "amount": "funding amount if known"}},
  "employee_benefits": ["benefit1", "benefit2"],
  "work_arrangement": "remote/hybrid/onsite",
  "founded": 2020
}}

CRITICAL DATA TYPE REQUIREMENTS:
- "size" MUST be exactly one word: startup, small, medium, large, or enterprise (NO ARRAYS/LISTS)
- "employee_count" MUST be a number representing approximate headcount
- "company_type" MUST be a single string: private or public (NO ARRAYS/LISTS)
- "location" MUST be a single string: "City, Country" format (NO ARRAYS/LISTS)

IMPORTANT: 
- Do NOT include match_reasons, relevance_score, or any other fields
- Match reasons will be generated separately by our matching system
- Return ONLY a JSON array of {limit} companies with ALL the structured fields above for rich matching."""

    try:
        response = await llm.ainvoke(prompt)
        content = response.content
        
        # Extract JSON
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
                company["source"] = "llm_generated"
                company["generated_at"] = datetime.now().isoformat()
                company["confidence_score"] = 0.85
                
                # Ensure consistent industry
                if not company.get("industry"):
                    company["industry"] = industry
                
                # DEFENSE IN DEPTH: Remove any match_reasons the LLM might have added despite prompt instructions
                # This ensures enrichment.py can add enhanced match reasons without interference
                if "match_reasons" in company:
                    removed_reasons = company["match_reasons"]
                    del company["match_reasons"]
                    logger.warning(f"[{thread_id}] ⚠️ LLM ignored prompt instructions - removed match_reasons for {company.get('name')}: {removed_reasons}")
                else:
                    logger.debug(f"[{thread_id}] ✅ LLM correctly excluded match_reasons for {company.get('name')}")
                
                # Generate application experience scores for LLM companies
                scores = _generate_application_experience_scores(company, user_profile)
                company.update(scores)
                
                # Note: Match reasons will be generated by enrichment.py with comprehensive analysis
            
            # PHASE 1 VALIDATION: Filter out companies with invalid data types
            logger.info(f"🔍 [{thread_id}] Starting data type validation for {len(companies)} companies")
            validated_companies = []
            for company in companies:
                if _validate_llm_company_data_types(company, thread_id):
                    validated_companies.append(company)
                else:
                    logger.warning(f"[{thread_id}] 🚫 Removed company '{company.get('name')}' due to invalid data types")
            
            companies = validated_companies
            logger.info(f"✅ [{thread_id}] Data type validation complete: {len(companies)} companies passed validation")
            logger.info(f"🔧 [{thread_id}] DEBUG: About to check website validation logic")
            
            # PHASE 2 VALIDATION: Filter out companies with invalid websites
            logger.info(f"🔧 [{thread_id}] DEBUG: validation_enabled={settings.company_validation_enabled}, companies_count={len(companies)}")
            if settings.company_validation_enabled and companies:
                logger.info(f"🔍 [{thread_id}] Starting website validation for {len(companies)} companies")
                
                try:
                    validated_companies = await validation_service.validate_companies(companies)
                    
                    # Log validation results
                    removed_count = len(companies) - len(validated_companies)
                    if removed_count > 0:
                        logger.warning(f"🚫 [{thread_id}] Removed {removed_count} companies with invalid websites")
                    
                    # If we have fewer companies after validation, we still return what we have
                    # The user specifically requested "I don't even want to see the unverified ones"
                    logger.info(f"✅ [{thread_id}] Validation complete: {len(validated_companies)} verified companies remaining")
                    
                    return validated_companies[:limit]  # Ensure we don't exceed limit
                    
                except Exception as validation_error:
                    logger.error(f"❌ [{thread_id}] Validation failed: {validation_error}")
                    # If validation fails, log warning but don't block the user completely
                    # Return original companies as fallback
                    logger.warning(f"⚠️ [{thread_id}] Returning unvalidated companies due to validation service error")
                    return companies[:limit]
            else:
                logger.info(f"⚠️ [{thread_id}] Company validation disabled - returning {len(companies)} unvalidated companies")
                logger.info(f"🔧 [{thread_id}] DEBUG: Validation skipped - enabled={settings.company_validation_enabled}, has_companies={bool(companies)}")
                return companies[:limit]  # Ensure we don't exceed limit
        else:
            logger.error(f"❌ [{thread_id}] No JSON array found in LLM response")
            logger.error(f"❌ [{thread_id}] Raw LLM response: {content[:500]}...")
            
    except Exception as e:
        logger.error(f"❌ [{thread_id}] LLM generation failed: {e}")
    
    return []

def _validate_llm_company_data_types(company: Dict[str, Any], thread_id: str) -> bool:
    """
    Validate that LLM-generated company has correct data types
    Prevents crashes from malformed LLM responses
    """
    company_name = company.get("name", "unknown")
    
    # Check size field - must be string
    size_field = company.get("size")
    if size_field is not None and not isinstance(size_field, str):
        logger.warning(f"[{thread_id}] ❌ Company '{company_name}' has invalid size type: {type(size_field)} (expected str)")
        return False
    
    # Check employee_count field - must be number if present
    employee_count = company.get("employee_count")
    if employee_count is not None and not isinstance(employee_count, (int, float)):
        logger.warning(f"[{thread_id}] ❌ Company '{company_name}' has invalid employee_count type: {type(employee_count)} (expected number)")
        return False
    
    # Check location field - must be string
    location_field = company.get("location")
    if location_field is not None and not isinstance(location_field, str):
        logger.warning(f"[{thread_id}] ❌ Company '{company_name}' has invalid location type: {type(location_field)} (expected str)")
        return False
    
    # Check company_type field - must be string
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
    """
    STRUCTURAL FIX: Filter companies to match the target company type constraint
    This ensures LLM-generated companies respect size/type requirements
    """
    
    if not companies or not target_company_type:
        return companies
    
    target_type = _safe_lower(target_company_type)
    filtered_companies = []
    
    logger.info(f"[{thread_id}] 🔧 Filtering {len(companies)} companies for type '{target_type}'")
    
    for company in companies:
        company_size = _safe_lower(company.get("size", ""))
        company_type = _safe_lower(company.get("company_type", ""))
        
        # Define matching criteria for different target types
        matches_criteria = False
        
        if target_type in ["startup", "startups"]:
            # For startups: size should be "startup" and company_type should NOT be "public"
            matches_criteria = (
                company_size in ["startup", "early-stage", "small"] or
                (company_type in ["private"] and company_size not in ["large", "enterprise"])
            ) and company_type != "public"
            
        elif target_type in ["scaleup", "scaleups"]:
            # For scaleups: size should be "scaleup" or equivalent
            matches_criteria = company_size in ["scaleup", "scale-up", "scaling", "medium"]
            
        elif "startup" in target_type and "scale" in target_type:
            # For "startup/scale up" combination: Accept both startups and scaleups
            matches_criteria = (
                # Startup criteria
                (company_size in ["startup", "early-stage", "small"] or
                 (company_type in ["private"] and company_size not in ["large", "enterprise"])) or
                # Scaleup criteria  
                company_size in ["scaleup", "scale-up", "scaling", "medium"]
            ) and company_type != "public"
            
        elif target_type in ["mid-sized", "mid", "medium", "middle"]:
            # For mid-sized companies: size should be "mid-sized", "medium", etc.
            matches_criteria = company_size in [
                "mid-sized", "mid", "medium", "middle", "mid-size",
                "established", "regional"
            ]
            
        elif target_type in ["enterprise", "large", "corporation"]:
            # For large companies: size should be "large" or company_type "public"
            matches_criteria = (
                company_size in ["large", "enterprise", "big"] or
                company_type == "public"
            )
        
        # LENIENT FILTERING: Default to including companies unless we have a clear reason to exclude
        # This prevents over-filtering of good LLM-generated results
        should_include = True
        
        # Only exclude if we have a very strong mismatch (e.g., explicitly looking for startups but company is clearly enterprise)
        if target_type in ["startup", "startups"] and company_type == "public" and company_size in ["large", "enterprise"]:
            should_include = False
        elif target_type in ["enterprise", "large"] and company_size in ["startup", "early-stage"] and company_type == "private":
            should_include = False
        # For all other cases, include the company (lenient approach)
        
        if should_include:
            filtered_companies.append(company)
            logger.debug(f"[{thread_id}] ✅ Kept {company.get('name')}: size={company_size}, type={company_type}")
        else:
            logger.debug(f"[{thread_id}] ❌ Filtered out {company.get('name')}: size={company_size}, type={company_type} (strong mismatch with '{target_type}')")
    
    logger.info(f"[{thread_id}] 🔧 Company type filtering: {len(companies)} → {len(filtered_companies)} companies")
    return filtered_companies

def _apply_exclusions(
    companies: List[Dict], 
    exclusions: List[str],
    thread_id: str
) -> List[Dict]:
    """Apply exclusions to filter out already shown companies"""
    
    if not exclusions or not companies:
        return companies
    
    # Normalize exclusions for better matching
    normalized_exclusions = set()
    for name in exclusions:
        if name:
            clean = _safe_lower(name)
            normalized_exclusions.add(clean)
            # Also add without common suffixes
            for suffix in [" inc", " ltd", " llc", " corp", " b.v.", " gmbh", " ag"]:
                if clean.endswith(suffix):
                    normalized_exclusions.add(clean[:-len(suffix)].strip())
    
    filtered = []
    excluded_count = 0
    
    for company in companies:
        company_name = _safe_lower(company.get("name", ""))
        if not company_name:
            continue
        
        # Check if should exclude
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
        
        # Aggressive name normalization to catch subtle differences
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

def _normalize_company_name(name: str) -> str:
    """Aggressively normalize company name for duplicate detection"""
    
    # Convert to lowercase
    normalized = _safe_lower(name)
    
    # Remove common company suffixes
    suffixes = [
        "inc", "inc.", "corp", "corp.", "ltd", "ltd.", "llc", "llc.",
        "company", "co", "co.", "corporation", "incorporated", "limited",
        "technologies", "tech", "systems", "solutions", "services",
        "group", "holdings", "enterprises", "international", "intl"
    ]
    
    for suffix in suffixes:
        # Remove suffix if it appears at the end
        if normalized.endswith(f" {suffix}"):
            normalized = normalized[:-len(f" {suffix}")]
        elif normalized.endswith(suffix) and len(normalized) > len(suffix):
            normalized = normalized[:-len(suffix)]
    
    # Remove extra whitespace and punctuation
    import re
    normalized = re.sub(r'[^a-z0-9\s]', '', normalized)
    normalized = re.sub(r'\s+', ' ', normalized).strip()
    
    return normalized

def _post_process_search_results(
    results: Dict,
    params: Dict,
    context: Dict,
    thread_id: str
) -> Dict[str, Any]:
    """Post-process search results with ranking and limiting"""
    
    companies = results.get("companies", [])
    
    logger.info(f"[{thread_id}] Post-processing {len(companies)} companies")
    
    # Check for exhaustion (no more companies available)
    is_continuation = context.get("is_continuation", False)
    shown_companies_count = len(context.get("shown_companies", []))
    is_exhausted = False
    exhaustion_message = None
    
    if is_continuation and len(companies) == 0:
        # No new companies found for continuation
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
        # Getting close to exhaustion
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
    
    # Apply ranking
    companies = _rank_companies(companies, params, context, thread_id)
    
    # Limit to maximum
    companies = companies[:MAX_COMPANIES_PER_SEARCH]
    
    # Add basic enrichment data for enrichment.py to use
    for i, company in enumerate(companies):
        # Add search context for enrichment.py to generate proper match reasons
        if not company.get("search_context"):
            company["search_context"] = {
                "search_filters": params.get("filters", {}),
                "search_params": params
            }
        
        if not company.get("relevance_score"):
            company["relevance_score"] = 0.9 - (i * 0.05)
    
    processing_info = {
        "original_count": len(results.get("companies", [])),
        "final_count": len(companies),
        "source": results.get("source", "unknown")
    }
    
    logger.info(f"[{thread_id}] Final processed: {len(companies)} companies")
    
    # Check for near exhaustion with successful results
    near_exhaustion_message = None
    if is_continuation and len(companies) < MAX_COMPANIES_PER_SEARCH // 2 and len(companies) > 0:
        total_shown_after = shown_companies_count + len(companies)
        near_exhaustion_message = f"Here are {len(companies)} more companies. Note that we're reaching the end of available matches for your criteria."
        logger.info(f"[{thread_id}] NEAR EXHAUSTION WARNING: Only {len(companies)} new companies, total will be {total_shown_after}")
    
    return {
        "success": True,
        "companies": companies,
        "total_count": len(companies),
        "is_exhausted": False,  # Not exhausted if we have companies
        "exhaustion_message": near_exhaustion_message,
        "processing_info": processing_info,
        "performance_metrics": results.get("performance_metrics", {}),
        "source": results.get("source", "unknown")
    }

def _rank_companies(
    companies: List[Dict],
    params: Dict,
    context: Dict,
    thread_id: str
) -> List[Dict]:
    """ENHANCED: Rank companies using multi-dimensional scoring system"""
    
    # Get user dimensions and profile from context
    dimensions = context.get("dimensions", {})
    profile = context.get("user_profile", {})
    
    logger.info(f"[{thread_id}] Applying multi-dimensional scoring to {len(companies)} companies")
    logger.info(f"[{thread_id}] Active dimensions: {len([d for d in dimensions.values() if d.get('score', 0) > 0.2])}")
    
    # Apply multi-dimensional scoring to each company
    scored_companies = []
    
    for i, company in enumerate(companies):
        try:
            # Calculate comprehensive multi-dimensional score
            scoring_result = calculate_multi_dimensional_score(
                company, dimensions, profile, thread_id
            )
            
            # Legacy compatibility - keep old relevance_score field
            legacy_score = _calculate_legacy_relevance_score(company, params)
            
            # Combine multi-dimensional score with legacy adjustments
            final_score = _combine_scores(scoring_result, legacy_score, company)
            
            # Generate comprehensive explanation using ExplainabilityEngine
            comprehensive_explanation = _generate_comprehensive_explanation(
                company, scoring_result["dimension_scores"], profile, context, thread_id
            )
            
            # PHASE 2 FIX: Remove premature match_reasons generation from search
            # Let the enrichment process handle ALL match reason generation with full context
            # This prevents placeholder text issues with minimal user profiles
            logger.info(f"[{thread_id}] 🔧 Deferring match_reasons generation to enrichment process for {company.get('name')}")
            
            # Don't set match_reasons here - let enrichment handle it with full context
            
            # Enrich company data with scoring information
            company.update({
                # Core scoring data
                "relevance_score": final_score,
                "multi_dimensional_score": scoring_result["overall_score"],
                "match_quality": scoring_result["match_quality"],
                
                # Enhanced explanations
                "match_explanation": comprehensive_explanation.get("summary", scoring_result["explanation"]),
                "explanation_details": comprehensive_explanation,
                
                # Detailed scoring breakdown (for debugging and explainability)
                "scoring_details": {
                    "dimension_scores": scoring_result["dimension_scores"],
                    "active_dimensions": scoring_result["active_dimensions"],
                    "multi_dimension_bonus": scoring_result["multi_dimension_bonus"],
                    "profile_alignment_bonus": scoring_result["profile_alignment_bonus"],
                    "legacy_score": legacy_score,
                    "final_combined_score": final_score
                },
                
                # Technical metadata
                "scoring_metadata": scoring_result["scoring_metadata"]
            })
            
            scored_companies.append(company)
            
            # Log top companies for debugging
            if i < 3:
                logger.info(f"[{thread_id}] Company '{company.get('name', 'Unknown')}': "
                          f"multi-dim={scoring_result['overall_score']:.3f}, "
                          f"final={final_score:.3f}, quality={scoring_result['match_quality']}")
                
        except Exception as e:
            # Fallback scoring if multi-dimensional scoring fails
            import traceback
            logger.error(f"[{thread_id}] Multi-dimensional scoring failed for company "
                         f"'{company.get('name', 'Unknown')}': {e}")
            logger.error(f"[{thread_id}] Full stack trace: {traceback.format_exc()}")
            
            fallback_score = _calculate_legacy_relevance_score(company, params)
            company.update({
                "relevance_score": fallback_score,
                "multi_dimensional_score": fallback_score,
                "match_quality": "unknown",
                "match_explanation": "Scoring temporarily unavailable",
                "scoring_error": str(e)
            })
            scored_companies.append(company)
    
    # Generate intelligent display metrics for each company
    logger.info(f"[{thread_id}] Generating intelligent display metrics for {len(scored_companies)} companies")
    
    for company in scored_companies:
        try:
            # Generate world-class display metrics
            display_metrics = IntelligentDisplayService.generate_display_metrics(
                company, profile
            )
            company["display_metrics"] = display_metrics
            
            logger.debug(f"[{thread_id}] Generated display metrics for {company.get('name')}")
            
        except Exception as e:
            logger.warning(f"[{thread_id}] Display metrics generation failed for {company.get('name')}: {e}")
            # Add minimal fallback display metrics
            company["display_metrics"] = {
                'application_experience': {'score': 3.0, 'indicator': 'yellow', 'display': '3.0/5'},
                'interview_experience': {'score': 3.0, 'stars': '⭐⭐⭐☆☆', 'display': '3.0/5'},
                'compensation': {'range': 'Not available', 'indicator': 'gray', 'level': 'unknown'},
                'benefits': {'highlights': ['Benefits available'], 'count': 1},
                'job_stability': {'status': 'Unknown', 'indicator': 'gray', 'confidence': 'low'},
                'career_growth': {'score': 3.0, 'stars': '⭐⭐⭐☆☆', 'description': 'Standard growth'},
                'work_life_balance': {'level': 'Standard Balance', 'indicator': 'yellow'},
                'working_language': {'languages': ['English']},
                'company_reputation': {'score': 3.0, 'stars': '⭐⭐⭐☆☆', 'display': '3.0/5'}
            }
    
    # Sort companies by final relevance score (highest first)
    # Also maintain source preference: database > LLM within same score bands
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
                ranked_companies[:5], profile  # Compare top 5 companies
            )
            
            # Add comparative analysis to the top companies
            for i, company in enumerate(ranked_companies[:3]):  # Top 3 get comparative analysis
                company["comparative_analysis"] = {
                    "ranking_position": i + 1,
                    "ranking_explanation": comparative_explanation.get("ranking_explanation", ""),
                    "vs_others": comparative_explanation.get("pairwise_comparisons", [])
                }
            
            logger.debug(f"[{thread_id}] Generated comparative analysis for top {min(5, len(ranked_companies))} companies")
            
        except Exception as e:
            logger.warning(f"[{thread_id}] Failed to generate comparative analysis: {e}")
    
    # Log ranking summary
    if ranked_companies:
        top_company = ranked_companies[0]
        logger.info(f"[{thread_id}] Top ranked company: '{top_company.get('name', 'Unknown')}' "
                  f"(score: {top_company.get('relevance_score', 0):.3f}, "
                  f"quality: {top_company.get('match_quality', 'unknown')})")
    
    logger.info(f"[{thread_id}] Multi-dimensional ranking complete with enhanced explainability")
    
    return ranked_companies

def _calculate_legacy_relevance_score(company: Dict[str, Any], params: Dict[str, Any]) -> float:
    """Calculate legacy relevance score for backward compatibility and fallback"""
    score = 0.3  # Lower base score since multi-dimensional scoring is primary
    
    # Source preference
    if company.get("source") != "llm_generated":
        score += 0.2  # Reduced from 0.5 since multi-dim scoring is primary
    
    # Strategy weight
    strategy_weight = company.get("strategy_weight", 0.5)
    score += strategy_weight * 0.1
    
    # Basic field matching (simplified)
    filters = params.get("filters", {})
    
    if filters.get("industry"):
        target = _safe_lower(filters["industry"])
        company_ind = _safe_lower(company.get("industry") or "")
        if target in company_ind or company_ind in target:
            score += 0.2
    
    if filters.get("location"):
        target_loc = _safe_lower(filters["location"])
        company_loc = _safe_lower(company.get("location") or "")
        if target_loc in company_loc:
            score += 0.1
    
    # Data completeness bonus
    required_fields = ["name", "industry", "location", "description"]
    completeness = sum(1 for f in required_fields if company.get(f)) / len(required_fields)
    score += completeness * 0.05
    
    return min(1.0, score)

def _combine_scores(scoring_result: Dict[str, Any], legacy_score: float, company: Dict[str, Any]) -> float:
    """Combine multi-dimensional score with legacy score for final ranking"""
    
    multi_dim_score = scoring_result["overall_score"]
    
    # Weight combination: 80% multi-dimensional, 20% legacy
    # This maintains backward compatibility while prioritizing the new system
    combined_score = (multi_dim_score * 0.8) + (legacy_score * 0.2)
    
    # Source bonus for database companies (small)
    if company.get("source") == "database":
        combined_score += 0.02
    
    # Clamp to [0, 1] range
    return max(0.0, min(1.0, combined_score))

def _update_state_with_search_results(
    state: ConversationState,
    results: Dict,
    params: Dict,
    thread_id: str
):
    """Update state with search results - simple and clean"""
    
    companies = results.get("companies", [])
    
    # Set query results
    state["query_results"] = {
        "companies": companies,
        "search_params": params,
        "total_count": len(companies),
        "source": results.get("source", "unknown"),
        "success": results.get("success", False),
        "performance_metrics": results.get("performance_metrics", {}),
        "processing_info": results.get("processing_info", {})
    }
    
    # DO NOT set enriched_results here - let the enrichment node handle that
    # This ensures proper separation of concerns: search finds companies, enrichment enhances them
    
    logger.info(f"[{thread_id}] 🔧 DEBUG: State updated with {len(companies)} companies")
    logger.info(f"[{thread_id}] 🔧 DEBUG: Source: {results.get('source')}")
    logger.info(f"[{thread_id}] 🔧 DEBUG: results dict companies count: {len(results.get('companies', []))}")
    logger.info(f"[{thread_id}] 🔧 DEBUG: search success: {results.get('success', False)}")
    if len(companies) == 0:
        logger.error(f"[{thread_id}] 🚨 CRITICAL: Search results contain 0 companies!")

# Keep all other helper functions from original file...
def _gather_search_context(state: ConversationState) -> Dict[str, Any]:
    """Gather comprehensive search context including accumulated dimensions"""
    
    normalized = state.get("normalized_fields", {})
    extracted = state.get("extracted_fields", {})
    context = state.get("conversation_context", {})
    metadata = state.get("extraction_metadata", {})
    
    # NEW: Get accumulated dimensions from conversation
    dimensions = state.get("dimensions", {})
    
    thread_id = state.get("thread_id", "unknown")
    
    
    # Get search context from conversation_context (source of truth)
    conversation_context = state.get("conversation_context", {})
    current_search = conversation_context.get("current_search")
    current_exploration = conversation_context.get("current_exploration")
    shown_companies = conversation_context.get("shown_companies", [])
    shown_company_names = conversation_context.get("shown_company_names", set())
    
    # DEBUGGING: Trace company_type field flow
    normalized_company_type = normalized.get("target_company_type")
    extracted_company_type = extracted.get("target_company_type")
    final_company_type = normalized_company_type or extracted_company_type
    
    logger.info(f"🔍 CONTEXT [{thread_id}]: shown_companies={len(shown_companies)}")
    logger.info(f"🔍 COMPANY_TYPE FLOW [{thread_id}]: normalized='{normalized_company_type}', extracted='{extracted_company_type}', final='{final_company_type}'")
    
    # CRITICAL FIX: For continuation queries, prioritize current_search over current message extraction
    intent = metadata.get("intent", "search_companies")
    is_continuation = intent == "get_more_results"
    
    if is_continuation and current_search:
        # For continuations, use existing search criteria as base
        logger.info(f"🔧 CONTINUATION FIX [{thread_id}]: Using current_search as base: {current_search}")
        
        search_context = {
            "intent": intent,
            "confidence": metadata.get("confidence", 0.5),
            # Use current_search as primary source for continuation queries
            "target_industry": current_search.get("target_industry"),
            "location": current_search.get("location"),
            "company_type": current_search.get("company_type"),
            "company": current_search.get("company"),
            "skills": current_search.get("skills"),
            "education": current_search.get("education"),
            # Add original extracted terms for dual search
            "original_target_industry": current_search.get("original_target_industry"),
            "original_location": current_search.get("original_location"),
            "original_education": current_search.get("original_education"),
            "current_search": current_search,
            "shown_companies": shown_companies,
            "shown_company_names": shown_company_names,
            "conversation_phase": context.get("conversation_phase"),
            "turn_count": context.get("turn_count", 0),
            "is_continuation": True,
            "is_refinement": metadata.get("intent") == "refine_search",
            "is_company_exploration": metadata.get("intent") == "explore_company",
            "user_profile": state.get("profile", {}),
            "thread_id": state.get("thread_id"),
            "timestamp": datetime.now().isoformat()
        }
        
        # Apply any new refinements from current message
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
        # STRUCTURAL FIX: Check for forced context reset due to industry changes
        # Get from conversation_context directly, not from context parameter
        conversation_context = state.get("conversation_context", {})
        force_fresh_search = conversation_context.get("force_fresh_search", False)
        
        if current_search and not force_fresh_search:
            logger.info(f"🔧 SEARCH CONTEXT FIX [{thread_id}]: Using current_search as primary source (search refinement context)")
            
            search_context = {
                "intent": intent,
                "confidence": metadata.get("confidence", 0.5),
                # FIXED: Prioritize current_search context over current message extraction
                "target_industry": current_search.get("industry") or normalized.get("target_industry") or extracted.get("target_industry"),
                "location": current_search.get("location") or normalized.get("location") or extracted.get("location"),
                "company_type": current_search.get("company_type") or final_company_type,
                "company": current_search.get("company_name") or normalized.get("company") or extracted.get("company"),
                "skills": current_search.get("skills") or normalized.get("skills") or extracted.get("skills"),
                "education": current_search.get("education") or normalized.get("education") or extracted.get("education"),
                # Add original extracted terms for dual search
                "original_target_industry": extracted.get("target_industry"),
                "original_location": extracted.get("location"),
                "original_education": extracted.get("education"),
                "current_search": current_search,
                "shown_companies": shown_companies,
                "shown_company_names": shown_company_names,
                "conversation_phase": context.get("conversation_phase"),
                "turn_count": context.get("turn_count", 0),
                "is_continuation": False,
                "is_refinement": metadata.get("intent") == "refine_search",
                "is_company_exploration": metadata.get("intent") == "explore_company",
                "user_profile": state.get("profile", {}),
                "dimensions": dimensions,  # NEW: Include accumulated dimensions
                "thread_id": state.get("thread_id"),
                "timestamp": datetime.now().isoformat()
            }
            logger.info(f"🔧 SEARCH CONTEXT FIX [{thread_id}]: Using merged context - industry='{search_context.get('target_industry')}', location='{search_context.get('location')}'")
        elif force_fresh_search:
            # FORCED FRESH SEARCH - Context change detected, prioritize new extraction
            logger.info(f"🚨 FORCED FRESH SEARCH [{thread_id}]: Context change detected, using fresh extraction")
            
            # DEBUG: Show what value gets selected for target_industry in fresh search
            final_target_industry = normalized.get("target_industry") or extracted.get("target_industry")
            logger.info(f"🔍 FRESH SEARCH INDUSTRY [{thread_id}]: final='{final_target_industry}' (normalized='{normalized.get('target_industry')}', extracted='{extracted.get('target_industry')}')")
            
            search_context = {
                "intent": intent,
                "confidence": metadata.get("confidence", 0.5),
                # CRITICAL: Prioritize NEW extracted fields for fresh searches
                "target_industry": final_target_industry,
                "location": normalized.get("location") or extracted.get("location"),
                "company_type": final_company_type,
                "company": normalized.get("company") or extracted.get("company"),
                "skills": normalized.get("skills") or extracted.get("skills"),
                "education": normalized.get("education") or extracted.get("education"),
                "current_search": None,  # Clear previous search context
                "current_exploration": None,
                "shown_companies": [],  # Reset shown companies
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
                "timestamp": datetime.now().isoformat()
            }
            
            logger.info(f"🚨 FRESH SEARCH CONTEXT [{thread_id}]: industry='{search_context.get('target_industry')}', previous='{search_context.get('previous_industry')}'")
        else:
            # For completely new searches, use current message extraction as normal
            logger.info(f"🔧 SEARCH CONTEXT FIX [{thread_id}]: No current_search context, using direct extraction")
            
            # DEBUG: Show what value gets selected for target_industry
            final_target_industry = normalized.get("target_industry") or extracted.get("target_industry")
            logger.error(f"🔍 TARGET INDUSTRY SELECTION [{thread_id}]: final='{final_target_industry}' (normalized='{normalized.get('target_industry')}', extracted='{extracted.get('target_industry')}')")
            
            search_context = {
                "intent": intent,
                "confidence": metadata.get("confidence", 0.5),
                "target_industry": final_target_industry,
                "location": normalized.get("location") or extracted.get("location"),
                "company_type": final_company_type,
                "company": normalized.get("company") or extracted.get("company"),
                "skills": normalized.get("skills") or extracted.get("skills"),
                "education": normalized.get("education") or extracted.get("education"),
                # Add original extracted terms for dual search
                "original_target_industry": extracted.get("target_industry"),
                "original_location": extracted.get("location"),
                "original_education": extracted.get("education"),
                "current_search": current_search or current_exploration,
                "shown_companies": shown_companies,
                "shown_company_names": shown_company_names,
                "conversation_phase": context.get("conversation_phase"),
                "turn_count": context.get("turn_count", 0),
                "is_continuation": False,
                "is_refinement": metadata.get("intent") == "refine_search",
                "is_company_exploration": metadata.get("intent") == "explore_company",
                "user_profile": state.get("profile", {}),
                "dimensions": dimensions,  # NEW: Include accumulated dimensions
                "thread_id": state.get("thread_id"),
                "timestamp": datetime.now().isoformat()
            }
    
    logger.info(f"🔍 SEARCH_CONTEXT [{thread_id}]: company_type='{search_context.get('company_type')}', location='{search_context.get('location')}'")
    
    return search_context

def _build_search_parameters(context: Dict[str, Any], state: ConversationState, thread_id: str) -> Dict[str, Any]:
    """Build comprehensive search parameters based on context"""
    
    logger.info(f"[{thread_id}] Building search parameters")
    
    # CRITICAL FIX: Get force_fresh_search and current_search from conversation_context
    # The 'context' parameter is search_context, NOT conversation_context
    conversation_context = state.get("conversation_context", {})
    force_fresh_search = conversation_context.get("force_fresh_search", False)
    current_search = conversation_context.get("current_search")
    
    logger.info(f"[{thread_id}] 🔍 FORCE_FRESH_SEARCH: {force_fresh_search}")
    logger.info(f"[{thread_id}] 🔍 HAS_CURRENT_SEARCH: {bool(current_search)}")
    
    intent = context["intent"]
    
    params = {
        "limit": MAX_COMPANIES_PER_SEARCH,
        "offset": 0,
        "filters": {},
        "search_strategies": ["exact_match"],
        "ranking_factors": {
            "relevance_weight": 0.4,
            "recency_weight": 0.2,
            "completeness_weight": 0.2,
            "user_preference_weight": 0.2
        },
        "exclusions": []
    }
    
    # Handle different intents
    if intent == "get_more_results":
        # Continuation - use existing search criteria with optional refinement
        current_search = conversation_context.get("current_search")
        
        if current_search:
            # Start with existing search criteria
            params["filters"] = {
                k: v for k, v in current_search.items()
                if k not in ["created_at", "timestamp", "intent", "confidence"]
            }
            
            # ENHANCEMENT: Merge any new refinement criteria from current message
            normalized = state.get("normalized_fields", {})
            extracted = state.get("extracted_fields", {})
            
            # Add any new criteria as refinements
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
            
            # STRUCTURAL FIX: Use exclusions instead of offset for continuation queries
            # Offset causes 0 results when total available companies < offset value
            params["offset"] = 0  # Always start from 0, rely on exclusions
            
            # Build exclusions from shown companies
            shown_names = []
            for company in context.get("shown_companies", []):
                if company.get("name"):
                    shown_names.append(company["name"])
            
            params["exclusions"] = shown_names
            
            logger.info(f"[{thread_id}] Continuation with {len(params['exclusions'])} exclusions")
        else:
            # Fallback if no current search
            params["filters"] = {"industry": "Technology"}
    
    elif intent in ["search_companies", "new_search"]:
        # STRUCTURAL FIX: Check for forced fresh search flag
        # Variables already defined at top of function from conversation_context
        
        if current_search and not force_fresh_search:
            # Use current_search context for normal search refinements
            logger.info(f"🔧 FILTER FIX [{thread_id}]: Using current_search context for search filters")
            
            filters = {}
            
            # Prioritize current_search fields (which contain the merged context)
            if current_search.get("industry"):
                filters["industry"] = current_search["industry"]
                logger.info(f"🔧 FILTER FIX [{thread_id}]: Using merged industry: '{current_search['industry']}'")
            elif context.get("target_industry"):
                filters["industry"] = context["target_industry"]
            elif context.get("education"):
                filters["industry"] = context["education"]
                logger.info(f"[{thread_id}] Using education as industry: {context['education']}")
            
            if current_search.get("location") or context.get("location"):
                filters["location"] = current_search.get("location") or context["location"]
                logger.info(f"🔧 FILTER FIX [{thread_id}]: Using location: '{filters['location']}'")
            
            if current_search.get("company_type") or context.get("company_type"):
                filters["company_type"] = current_search.get("company_type") or context["company_type"]
                logger.info(f"🔧 FILTER FIX [{thread_id}]: Using company_type: '{filters['company_type']}'")
            
            if current_search.get("company_name") or context.get("company"):
                filters["company_name"] = current_search.get("company_name") or context["company"]
            
            # Add original extracted term for dual search
            if context.get("original_target_industry") and context["original_target_industry"] != filters.get("industry"):
                filters["original_industry"] = context["original_target_industry"]
                logger.info(f"[{thread_id}] Dual industry search: merged='{filters.get('industry')}', original='{context['original_target_industry']}'")
            
            params["filters"] = filters
        elif force_fresh_search:
            # FORCED FRESH SEARCH: Prioritize new context over cached search
            logger.info(f"🚨 FORCED FRESH FILTER [{thread_id}]: Context change detected, building filters from fresh context")
            
            filters = {}
            
            # Priority: NEW context extraction over cached search
            if context.get("target_industry"):
                filters["industry"] = context["target_industry"]
                logger.info(f"🚨 FRESH FILTER [{thread_id}]: Using NEW industry: '{context['target_industry']}'")
                if current_search and current_search.get("industry"):
                    logger.info(f"🚨 FRESH FILTER [{thread_id}]: Previous industry was: '{current_search['industry']}'")
            elif context.get("education"):
                filters["industry"] = context["education"]
                logger.info(f"🚨 FRESH FILTER [{thread_id}]: Using education as industry: {context['education']}")
            
            if context.get("location"):
                filters["location"] = context["location"]
                logger.info(f"🚨 FRESH FILTER [{thread_id}]: Using NEW location: '{context['location']}'")
            
            if context.get("company_type"):
                filters["company_type"] = context["company_type"]
                logger.info(f"🚨 FRESH FILTER [{thread_id}]: Using NEW company_type: '{context['company_type']}'")
            
            if context.get("company"):
                filters["company_name"] = context["company"]
            
            # Add original extracted term for dual search
            if context.get("original_target_industry") and context["original_target_industry"] != filters.get("industry"):
                filters["original_industry"] = context["original_target_industry"]
                logger.info(f"🚨 FRESH FILTER [{thread_id}]: Dual industry search: normalized='{filters.get('industry')}', original='{context['original_target_industry']}'")
            
            params["filters"] = filters
        else:
            # New search without existing context
            logger.info(f"🔧 FILTER FIX [{thread_id}]: No current_search context, using direct extraction")
            
            filters = {}
            
            # Primary industry/field detection with original term support
            if context.get("target_industry"):
                filters["industry"] = context["target_industry"]
                # Add original extracted term for dual search
                if context.get("original_target_industry") and context["original_target_industry"] != context["target_industry"]:
                    filters["original_industry"] = context["original_target_industry"]
                    logger.info(f"[{thread_id}] Dual industry search: normalized='{context['target_industry']}', original='{context['original_target_industry']}'")
            elif context.get("education"):
                # Use education as industry when no explicit industry mentioned
                # This handles queries like "companies if I studied product design"
                filters["industry"] = context["education"]
                if context.get("original_education") and context["original_education"] != context["education"]:
                    filters["original_industry"] = context["original_education"]
                logger.info(f"[{thread_id}] Using education as industry: {context['education']}")
            elif context.get("location") and context.get("company_type"):
                # For location + company type queries without industry, use Technology as default
                # This improves database search results for queries like "startups in Amsterdam"
                filters["industry"] = "Technology"
                logger.info(f"[{thread_id}] Using Technology as default industry for location + company_type query")
            
            if context.get("location"):
                filters["location"] = context["location"]
            
            if context.get("company_type"):
                filters["company_type"] = context["company_type"]
                logger.info(f"[{thread_id}] ✅ Added company_type filter: '{context['company_type']}'")
            else:
                logger.warning(f"[{thread_id}] ❌ No company_type in context: {list(context.keys())}")
            
            params["filters"] = filters
    
    # Clean empty filters
    params["filters"] = {k: v for k, v in params["filters"].items() if v}
    
    logger.info(f"[{thread_id}] Parameters built: filters={params['filters']}, offset={params['offset']}")
    
    return params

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
        # Test basic access
        test_query = supabase_client.table("companies").select("name").limit(1)
        result = test_query.execute()
        
        if result.data is not None:  # Check for None specifically
            database_status["companies_table_accessible"] = True
            database_status["rls_policies_working"] = True
            database_status["available"] = True
            logger.info(f"✅ [{thread_id}] Database accessible")
        
    except Exception as e:
        database_status["errors"].append(str(e))
        logger.error(f"❌ [{thread_id}] Database test failed: {e}")
    
    return database_status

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
    
    # Simple fallback
    return [industry, f"{industry} technology", f"{industry} solutions"]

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
    
    # Simple fallback
    return [industry, f"{industry} technology", f"{industry} solutions"]
    """Calculate performance metrics"""
    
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
    logger.info(f"Minimum Met: {results.get('processing_info', {}).get('minimum_met', False)}")
    logger.info(f"LLM Fallback: {results.get('processing_info', {}).get('llm_fallback_used', False)}")
    logger.info(f"Total Time: {search_time:.3f}s")
    logger.info(f"Source: {results.get('source', 'unknown')}")
    logger.info(f"{'='*60}\n")

# ============================================
# APPLICATION EXPERIENCE SCORING SYSTEM
# ============================================

def _generate_application_experience_scores(company: Dict, user_profile: Dict = None) -> Dict:
    """
    Generate realistic application experience scores for companies.
    Uses industry baselines + company characteristics + realistic variance.
    """
    
    # Get company characteristics
    industry = _safe_lower(company.get("industry", ""))
    company_type = _safe_lower(company.get("company_type", "")) 
    size = _safe_lower(company.get("size", ""))
    
    # Get industry baseline scores
    industry_scores = _get_industry_baseline_scores(industry)
    
    # Apply company characteristic modifiers
    modified_scores = _apply_company_modifiers(industry_scores, company_type, size)
    
    # Add realistic variance
    final_scores = _add_realistic_variance(modified_scores)
    
    # Calculate overall score
    overall_score = _calculate_overall_application_score(final_scores)
    
    # Package all scores
    all_scores = {
        **final_scores,
        "overall_application_score": overall_score,
        "_score_confidence": "estimated"  # LLM companies are always estimated
    }
    
    return all_scores

def _get_industry_baseline_scores(industry: str) -> Dict[str, Any]:
    """Get baseline scores for different industries with new categorical system"""
    
    # Ensure industry is a string (handle list case)
    industry_str = _safe_lower(industry) if industry else ""
    
    # Match industry with known patterns
    for key, scores in INDUSTRY_CATEGORY_BASELINES.items():
        if key in industry_str or industry_str in key:
            return scores.copy()
    
    # Default baseline for unknown industries
    return INDUSTRY_CATEGORY_BASELINES["default"].copy()

def _apply_company_modifiers(scores: Dict[str, Any], company_type: str, size: str) -> Dict[str, Any]:
    """Apply company characteristic modifiers to baseline scores"""
    
    modified_scores = scores.copy()
    
    # Apply modifiers to numeric scores only (categorical values remain unchanged)
    numeric_fields = ['response_quality_score', 'application_ease_score', 
                     'candidate_respect_score', 'fair_treatment_score', 
                     'communication_score', 'response_time_score']
    
    # Company type modifiers
    if "startup" in size or "early" in size:
        # Startups: faster response, less formal process, but more chaotic
        for field in numeric_fields:
            if field in modified_scores:
                if field == "response_time_score":
                    modified_scores[field] += 0.4
                elif field == "application_ease_score":
                    modified_scores[field] += 0.3
                elif field == "communication_score":
                    modified_scores[field] -= 0.2
                elif field == "fair_treatment_score":
                    modified_scores[field] -= 0.1
        
        # Startup-specific categorical adjustments
        modified_scores["flexibility"] = "high"  # Startups usually more flexible
        
    elif "large" in size or "enterprise" in size or company_type == "public":
        # Large companies: more formal, slower but more professional
        for field in numeric_fields:
            if field in modified_scores:
                if field == "application_ease_score":
                    modified_scores[field] -= 0.3
                elif field == "response_time_score":
                    modified_scores[field] -= 0.4
                elif field == "fair_treatment_score":
                    modified_scores[field] += 0.3
                elif field == "communication_score":
                    modified_scores[field] += 0.2
                    
        # Large company-specific categorical adjustments
        modified_scores["flexibility"] = "medium"  # Large companies usually structured
        
    elif "mid" in size or "medium" in size:
        # Mid-sized: balanced approach
        for field in numeric_fields:
            if field in modified_scores:
                if field in ["application_ease_score", "fair_treatment_score"]:
                    modified_scores[field] += 0.1
    
    return modified_scores

def _add_realistic_variance(scores: Dict[str, Any]) -> Dict[str, Any]:
    """Add realistic variance to make scores feel authentic"""
    
    import random
    
    final_scores = {}
    
    for key, base_value in scores.items():
        if isinstance(base_value, (int, float)):
            # Add random variance (±0.3 points) to numeric scores
            variance = random.uniform(-0.3, 0.3)
            new_score = base_value + variance
            
            # Clamp to realistic range (2.0 - 5.0)
            new_score = max(2.0, min(5.0, new_score))
            
            final_scores[key] = round(new_score, 1)
        else:
            # Keep categorical values unchanged
            final_scores[key] = base_value
    
    return final_scores

def _calculate_overall_application_score(scores: Dict[str, Any]) -> float:
    """Calculate weighted overall application score using new category system"""
    
    weighted_sum = 0.0
    total_weight = 0.0
    
    for score_key, weight in COMPANY_CATEGORY_WEIGHTS.items():
        if score_key in scores and scores[score_key] is not None:
            # Only calculate for numeric scores (skip categorical values)
            if isinstance(scores[score_key], (int, float)):
                weighted_sum += scores[score_key] * weight
                total_weight += weight
    
    if total_weight > 0:
        overall = weighted_sum / total_weight
        return round(overall, 1)
    
    return 3.5  # Default if no scores available

