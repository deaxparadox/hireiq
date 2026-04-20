"""
SC-13: Labor Market Research Service

Generate labor market research for a user profile using ontology P->I edge weights.
Determines which industries have the best odds for this candidate's profession.
Persists result to user_profiles.labor_market_research (JSONB).

Usage:
    from services.intelligence.labor_market_research_service import generate_and_persist_lmr
    lmr = await generate_and_persist_lmr(user_id, profile)
"""

import logging
from datetime import datetime, timezone
from typing import Dict, Any, List, Optional

from core.ontology_cache import get_ontology_cache
from utils.db_auth import db_auth_manager

logger = logging.getLogger(__name__)


def _profession_entries(cache: Any) -> Dict[str, Any]:
    return getattr(cache, "profession_taxonomy", {}).get("professions", {})


def _industry_entries(cache: Any) -> Dict[str, Any]:
    return getattr(cache, "industry_taxonomy", {}).get("industries", {})


async def generate_labor_market_research(
    profile: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Compute labor market research for a user profile.

    Uses ontology P->I edge weights to find industries where this
    profession has the highest employment share.

    Args:
        profile: User profile dict with target_role, target_industry, resume_skills

    Returns:
        {
            "top_industries": [
                {
                    "name": "Financial Services",
                    "employment_share": 0.35,
                    "fit_score": 0.85,
                    "reasoning": "35% of Software Developers work in Financial Services"
                },
                ...
            ],
            "recommended_categories": ["software_development", "engineering", "finance"],
            "generated_at": "2026-04-01T12:00:00Z"
        }
    """
    cache = get_ontology_cache()
    target_role = profile.get("target_role", "")
    target_industry = profile.get("target_industry", "")

    if not cache:
        logger.warning("LMR: Ontology cache not available")
        return {
            "top_industries": [],
            "recommended_categories": [],
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }

    # Find profession key from target_role
    profession_key = None
    if target_role:
        # Normalize role name for lookup
        normalized_role = target_role.lower().strip().replace(" ", "_").replace("-", "_")
        
        # Try to find profession in ontology
        professions = _profession_entries(cache)
        if normalized_role in professions:
            profession_key = normalized_role
        else:
            # Try fuzzy match
            for key in professions.keys():
                if normalized_role in key or key in normalized_role:
                    profession_key = key
                    break

    if not profession_key:
        logger.warning(f"LMR: Could not find profession for role '{target_role}'")
        return {
            "top_industries": [],
            "recommended_categories": [],
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }

    # Get P->I edge weights from profession_to_industries.json (not professions.json)
    p2i_mappings = cache.profession_to_industry.get("mappings", {})
    p2i_data = p2i_mappings.get(profession_key, {})
    distribution = p2i_data.get("industry_distribution", {})
    primary = distribution.get("primary_industries", [])
    secondary = distribution.get("secondary_industries", [])
    industry_weights = {
        entry["to_key"]: entry.get("employment_share", 0)
        for entry in primary + secondary
        if entry.get("to_key")
    }

    if not industry_weights:
        logger.warning(f"LMR: No industry weights for profession '{profession_key}'")
        return {
            "top_industries": [],
            "recommended_categories": [],
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }

    # Sort by employment share and take top 5
    sorted_industries = sorted(
        industry_weights.items(),
        key=lambda x: x[1],
        reverse=True,
    )[:5]

    top_industries = []
    recommended_categories = set()

    industries = _industry_entries(cache)

    for industry_key, weight in sorted_industries:
        # Get industry display name
        industry_data = industries.get(industry_key, {})
        industry_name = industry_data.get("name", industry_key.replace("_", " ").title())
        
        fit_score = weight  # Employment share IS the fit score

        # Boost if user's target_industry matches
        if target_industry:
            normalized_target = target_industry.lower().strip()
            normalized_key = industry_key.lower().strip()
            if normalized_target in normalized_key or normalized_key in normalized_target:
                fit_score = min(1.0, fit_score + 0.15)

        top_industries.append({
            "name": industry_name,
            "employment_share": round(weight, 3),
            "fit_score": round(fit_score, 3),
            "reasoning": f"{round(weight * 100)}% of {target_role}s work in {industry_name}",
        })

        # Get recommended categories for this industry (for search boost)
        # These would be PredictLeads category strings
        # For now, just use the industry key as a category
        recommended_categories.add(industry_key)

    return {
        "top_industries": top_industries,
        "recommended_categories": list(recommended_categories),
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }


async def persist_labor_market_research(
    user_id: str,
    lmr_data: Dict[str, Any],
) -> bool:
    """
    Persist labor market research to user_profiles.labor_market_research.

    Args:
        user_id: User ID
        lmr_data: Labor market research data (from generate_labor_market_research)

    Returns:
        True if successful, False otherwise
    """
    if not db_auth_manager.is_available():
        logger.warning("LMR: Database not available, cannot persist")
        return False

    try:
        db_auth_manager.supabase.table("user_profiles").update({
            "labor_market_research": lmr_data
        }).eq("user_id", user_id).execute()

        logger.info(f"✅ LMR: Persisted for user {user_id[:8]}... ({len(lmr_data.get('top_industries', []))} industries)")
        return True

    except Exception as e:
        logger.error(f"❌ LMR: Failed to persist for user {user_id[:8]}...: {e}")
        return False


async def generate_and_persist_lmr(
    user_id: str,
    profile: Dict[str, Any],
) -> Optional[Dict[str, Any]]:
    """
    Generate and persist labor market research for a user.

    Convenience function that combines generation and persistence.

    Args:
        user_id: User ID
        profile: User profile dict

    Returns:
        LMR data if successful, None otherwise
    """
    lmr_data = await generate_labor_market_research(profile)
    
    if not lmr_data.get("top_industries"):
        logger.warning(f"LMR: No industries found for user {user_id[:8]}...")
        return None

    success = await persist_labor_market_research(user_id, lmr_data)
    
    if success:
        return lmr_data
    return None
