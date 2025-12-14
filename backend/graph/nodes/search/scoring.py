# backend/graph/nodes/search/scoring.py
"""
Simple Company Scoring

Scores companies based on REAL data fields that exist in the database:
- Industry match
- Location match
- Tech stack overlap
- Review scores
- Work environment match
- Company maturity

PHASE 2 REFACTOR: Replaced 14-dimension scoring system with simple scoring
based on fields that actually exist in the database.
"""

from typing import Dict, Any, List, Optional
from datetime import datetime
import logging

from graph.nodes.search.config import MATCHING_THRESHOLDS
from graph.nodes.search.utils import safe_lower

logger = logging.getLogger(__name__)


# ============================================
# SIMPLE SCORING SYSTEM
# ============================================

def calculate_simple_score(
    company: Dict[str, Any],
    profile: Dict[str, Any],
    thread_id: str
) -> Dict[str, Any]:
    """
    Calculate company match score based on REAL data fields.

    Scoring breakdown (max 1.0):
    - Industry match: +0.25
    - Location match: +0.15
    - Tech stack overlap: +0.15
    - Review scores: +0.10
    - Work environment match: +0.10
    - Company maturity: +0.05
    - Base score: 0.20

    Returns dict with overall_score, dimension_scores, match_quality, explanation
    """
    score = 0.20  # Base score
    score_breakdown = {}

    # 1. Industry match (+0.25)
    industry_score = _calculate_industry_match(company, profile)
    score += industry_score
    score_breakdown["industry_match"] = industry_score

    # 2. Location match (+0.15)
    location_score = _calculate_location_match(company, profile)
    score += location_score
    score_breakdown["location_match"] = location_score

    # 3. Tech stack overlap (+0.15)
    tech_score = _calculate_tech_overlap(company, profile)
    score += tech_score
    score_breakdown["tech_stack_overlap"] = tech_score

    # 4. Review scores (+0.10)
    review_score = _calculate_review_bonus(company)
    score += review_score
    score_breakdown["review_scores"] = review_score

    # 5. Work environment match (+0.10)
    work_env_score = _calculate_work_env_match(company, profile)
    score += work_env_score
    score_breakdown["work_env_match"] = work_env_score

    # 6. Company maturity (+0.05)
    maturity_score = _calculate_maturity_bonus(company)
    score += maturity_score
    score_breakdown["company_maturity"] = maturity_score

    # Cap at 1.0
    overall_score = min(1.0, max(0.0, score))

    # Determine match quality
    match_quality = determine_match_quality(overall_score)

    # Generate explanation
    explanation = generate_score_explanation(score_breakdown, overall_score)

    # Return compatible structure
    return {
        "overall_score": overall_score,
        "dimension_scores": score_breakdown,
        "active_dimensions": len([s for s in score_breakdown.values() if s > 0]),
        "multi_dimension_bonus": 0.0,  # Deprecated
        "profile_alignment_bonus": 0.0,  # Deprecated
        "match_quality": match_quality,
        "explanation": explanation,
        "scoring_metadata": {
            "thread_id": thread_id,
            "timestamp": datetime.now().isoformat(),
            "scoring_version": "simple_v1",
            "base_score": 0.20
        }
    }


# ============================================
# SCORING HELPER FUNCTIONS
# ============================================

def _calculate_industry_match(company: Dict, profile: Dict) -> float:
    """Calculate industry match score (max 0.25)"""
    company_industry = safe_lower(company.get("industry", ""))
    target_industry = safe_lower(profile.get("target_industry", ""))
    current_industry = safe_lower(profile.get("current_industry", ""))

    if not company_industry:
        return 0.0

    # Exact match with target industry
    if target_industry and target_industry in company_industry:
        return 0.25

    # Exact match with current industry
    if current_industry and current_industry in company_industry:
        return 0.20

    # Partial match
    if target_industry:
        target_words = set(target_industry.split())
        company_words = set(company_industry.split())
        if target_words & company_words:
            return 0.15

    return 0.0


def _calculate_location_match(company: Dict, profile: Dict) -> float:
    """Calculate location match score (max 0.15)"""
    company_location = safe_lower(company.get("location", ""))
    preferred_location = safe_lower(profile.get("preferred_location", "") or profile.get("location", ""))

    if not company_location or not preferred_location:
        return 0.0

    # Check for city/country match
    if preferred_location in company_location:
        return 0.15

    # Check for partial match (country or region)
    pref_parts = preferred_location.replace(",", " ").split()
    company_parts = company_location.replace(",", " ").split()

    for part in pref_parts:
        if len(part) > 2 and part in company_parts:
            return 0.10

    return 0.0


def _calculate_tech_overlap(company: Dict, profile: Dict) -> float:
    """Calculate tech stack overlap score (max 0.15)"""
    company_tech = company.get("tech_stack", [])
    user_skills = profile.get("skills", "")

    if not company_tech:
        return 0.0

    # Handle skills as string or list
    if isinstance(user_skills, str):
        user_skills = [s.strip().lower() for s in user_skills.split(",") if s.strip()]
    elif isinstance(user_skills, list):
        user_skills = [safe_lower(s) for s in user_skills]
    else:
        return 0.0

    if not user_skills:
        return 0.0

    # Normalize company tech
    company_tech_lower = [safe_lower(t) for t in company_tech]

    # Count matches
    matches = sum(1 for skill in user_skills if skill in company_tech_lower)

    if matches >= 3:
        return 0.15
    elif matches >= 2:
        return 0.10
    elif matches >= 1:
        return 0.05

    return 0.0


def _calculate_review_bonus(company: Dict) -> float:
    """Calculate bonus from review scores (max 0.10)"""
    review_scores = company.get("review_scores", {})

    if not review_scores or not isinstance(review_scores, dict):
        return 0.0

    # Try to get overall rating
    overall = review_scores.get("overall", review_scores.get("overall_rating"))

    if overall:
        try:
            rating = float(overall)
            # Scale: 4.0+ = 0.10, 3.5+ = 0.07, 3.0+ = 0.03
            if rating >= 4.0:
                return 0.10
            elif rating >= 3.5:
                return 0.07
            elif rating >= 3.0:
                return 0.03
        except (ValueError, TypeError):
            pass

    # Fallback: if there are any review scores, give small bonus
    if review_scores:
        return 0.03

    return 0.0


def _calculate_work_env_match(company: Dict, profile: Dict) -> float:
    """Calculate work environment match score (max 0.10)"""
    work_env = safe_lower(company.get("work_env_type", ""))
    work_preference = safe_lower(profile.get("work_preference", "") or profile.get("preferred_work_env", ""))

    if not work_env:
        return 0.0

    # If user has preference, match against it
    if work_preference:
        if work_preference in work_env or work_env in work_preference:
            return 0.10
        # Partial match (e.g., "remote" preference matches "hybrid")
        if "remote" in work_preference and "hybrid" in work_env:
            return 0.05
    else:
        # No preference - give bonus for flexible options
        if "remote" in work_env or "hybrid" in work_env:
            return 0.05

    return 0.0


def _calculate_maturity_bonus(company: Dict) -> float:
    """Calculate bonus based on company maturity (max 0.05)"""
    founded = company.get("founded")

    if not founded:
        return 0.0

    try:
        founded_year = int(founded)
        current_year = datetime.now().year
        age = current_year - founded_year

        # Established companies (10+ years) - stable
        if age >= 10:
            return 0.05
        # Growing companies (5-10 years)
        elif age >= 5:
            return 0.03
        # Young companies (2-5 years)
        elif age >= 2:
            return 0.02

    except (ValueError, TypeError):
        pass

    return 0.0


# ============================================
# MATCH QUALITY & EXPLANATIONS
# ============================================

def determine_match_quality(overall_score: float) -> str:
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


def generate_score_explanation(score_breakdown: Dict[str, float], overall_score: float) -> str:
    """Generate human-readable explanation for the score"""
    match_quality = determine_match_quality(overall_score)

    # Find top scoring factors
    sorted_factors = sorted(
        [(k, v) for k, v in score_breakdown.items() if v > 0],
        key=lambda x: x[1],
        reverse=True
    )[:3]

    explanation_parts = [f"This is a {match_quality} match (score: {overall_score:.2f})"]

    if sorted_factors:
        factor_names = [f[0].replace('_', ' ').title() for f in sorted_factors]
        explanation_parts.append(f"Strongest factors: {', '.join(factor_names)}")

    return ". ".join(explanation_parts)




def generate_comprehensive_explanation(
    company: Dict,
    dimension_scores: Dict[str, Any],
    user_profile: Dict,
    context: Dict,
    thread_id: str
) -> Dict[str, Any]:
    """
    Generate comprehensive match explanation.
    Simplified version that doesn't rely on complex explainability service.
    """
    overall_score = company.get("multi_dimensional_score", company.get("relevance_score", 0.5))
    match_quality = determine_match_quality(overall_score)

    # Build simple explanation
    summary = generate_score_explanation(dimension_scores, overall_score)

    # Identify primary reasons
    primary_reasons = []
    if dimension_scores.get("industry_match", 0) > 0.1:
        primary_reasons.append("Strong industry alignment")
    if dimension_scores.get("location_match", 0) > 0.1:
        primary_reasons.append("Location matches your preference")
    if dimension_scores.get("tech_stack_overlap", 0) > 0.1:
        primary_reasons.append("Tech stack matches your skills")
    if dimension_scores.get("work_env_match", 0) > 0.05:
        primary_reasons.append("Work environment fits your preference")

    return {
        "summary": summary,
        "match_quality": match_quality,
        "primary_reasons": primary_reasons,
        "overall_score": overall_score,
        "scoring_version": "simple_v1"
    }
