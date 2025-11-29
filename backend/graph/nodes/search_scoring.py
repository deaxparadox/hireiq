# backend/graph/nodes/search_scoring.py
"""
Search Scoring Functions

Multi-dimensional company scoring and match quality calculation:
- 14-dimension scoring (industry alignment, compensation, work-life balance, etc.)
- Priority-based weight adjustment
- Enriched data scoring (Supabase schema)
- Profile alignment bonuses
- Match explanation generation

EXTRACTED FROM: search.py (Phase: Break up search.py into modular files)
"""

from typing import Dict, Any, List, Optional
from datetime import datetime
import logging

from graph.nodes.search_config import (
    DIMENSION_SCORING_WEIGHTS,
    DIMENSION_SCORING_CONFIG,
    SCORING_CONFIG,
    MATCHING_THRESHOLDS
)
from graph.nodes.search_utils import safe_lower

logger = logging.getLogger(__name__)


# ============================================
# WEIGHT ADJUSTMENT
# ============================================

def adjust_weights_by_priorities(profile: Dict[str, Any]) -> Dict[str, float]:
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


# ============================================
# ENRICHED DATA SCORING
# ============================================

def calculate_enriched_score(company: Dict[str, Any], dimension: str, config: Dict[str, Any]) -> Optional[float]:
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

        # Note: profile is not passed to this function, so we skip user_skills match
        # This will be handled in calculate_dimension_alignment

        if tech_stack and len(tech_stack) > 0:
            # Has tech stack data = positive
            score += 0.3 * enriched_scoring.get("tech_stack_weight", 0.5)
            weights_used.append("tech_stack")

        if eng_culture and len(eng_culture) > 0:
            # Modern practices = bonus
            modern_practices = ["agile", "devops", "ci/cd", "tdd", "code-review"]
            culture_matches = sum(1 for practice in eng_culture if any(mp in safe_lower(practice) for mp in modern_practices))
            if culture_matches > 0:
                score += min(culture_matches / 3.0, 1.0) * 0.3 * enriched_scoring.get("engineering_culture_weight", 0.3)
                weights_used.append("eng_culture")

        if skills_fp and isinstance(skills_fp, dict) and skills_fp:
            # Has detailed skill requirements = positive
            score += 0.15 * enriched_scoring.get("skills_fingerprint_weight", 0.2)
            weights_used.append("skills_fp")

    # Only return score if we actually used enriched data
    if weights_used:
        logger.debug(f"[{dimension}] Enriched scoring used: {', '.join(weights_used)} → {score:.3f}")
        return min(score, 1.0)  # Cap at 1.0

    return None  # Fallback to heuristic


# ============================================
# DIMENSION ALIGNMENT CALCULATION
# ============================================

def calculate_dimension_alignment(company: Dict[str, Any], dimension: str,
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
    enriched_score = calculate_enriched_score(company, dimension, config)
    if enriched_score is not None:
        # Successfully scored using enriched data
        return min(enriched_score, 1.0)

    # FALLBACK TO HEURISTIC SCORING (legacy behavior)
    score = 0.5  # Base score

    # Extract company fields for matching
    company_texts = []
    for field in config.get("company_fields", []):
        value = company.get(field, "")
        company_texts.append(safe_lower(value))
    combined_text = " ".join(company_texts)

    # INDUSTRY ALIGNMENT (Enhanced with role-industry ontology compatibility)
    if dimension == "industry_alignment":
        # Existing exact/partial industry matching
        for profile_field in config.get("profile_fields", []):
            if profile_field in ["current_industry", "target_industry"]:  # Skip current_role for this loop
                profile_value = safe_lower(profile.get(profile_field, ""))
                if profile_value:
                    if profile_value in combined_text:
                        score += config.get("match_bonus", 0.3)
                    elif any(profile_value in text for text in company_texts):
                        score += config.get("partial_match_bonus", 0.2)

        # Role-industry compatibility using ontology-based scoring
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

                        company_industry_lower = safe_lower(company_industry)
                        min_employment_share = config.get("minimum_employment_share", 0.05)

                        for industry_data in all_industries:
                            ontology_industry = safe_lower(industry_data.get("industry", ""))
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

        size = safe_lower(company.get("size", ""))
        if any(term in size for term in ["1000+", "large", "enterprise"]):
            score += config.get("size_bonus_large", 0.1)
        elif any(term in size for term in ["100-1000", "medium"]):
            score += config.get("size_bonus_medium", 0.05)

        company_name = safe_lower(company.get("name", ""))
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

        company_name = safe_lower(company.get("name", ""))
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

        size = safe_lower(company.get("size", ""))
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
        user_skills = safe_lower(profile.get("skills", ""))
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

        size = safe_lower(company.get("size", ""))
        if any(term in size for term in ["500+", "1000+", "large"]):
            score += config.get("size_bonus", 0.1)

    # LEADERSHIP MANAGEMENT
    elif dimension == "leadership_management":
        for indicator in config.get("leadership_indicators", []):
            if indicator in combined_text:
                score += config.get("indicator_bonus", 0.3)
                break

        size = safe_lower(company.get("size", ""))
        if any(term in size for term in ["200+", "500+", "established"]):
            score += config.get("size_bonus", 0.1)

    # CLIENT BASE PROJECTS
    elif dimension == "client_base_projects":
        for indicator in config.get("project_indicators", []):
            if indicator in combined_text:
                score += config.get("indicator_bonus", 0.3)
                break

        industry = safe_lower(company.get("industry", ""))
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

        company_name = safe_lower(company.get("name", ""))
        for well_known in config.get("well_known_companies", []):
            if well_known in company_name:
                score += config.get("well_known_bonus", 0.2)
                break

    # ROLE FIT
    elif dimension == "role_fit":
        target_role = safe_lower(profile.get("target_role", ""))
        if target_role and target_role in combined_text:
            score += config.get("role_match_bonus", 0.3)

        user_skills = safe_lower(profile.get("skills", ""))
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

        size = safe_lower(company.get("size", ""))
        if any(term in size for term in ["50-200", "100-500", "medium"]):
            score += config.get("medium_size_bonus", 0.1)

    return min(1.0, score)


# ============================================
# MULTI-DIMENSIONAL SCORING
# ============================================

def calculate_multi_dimensional_score(company: Dict[str, Any], dimensions: Dict[str, Any],
                                     profile: Dict[str, Any], thread_id: str) -> Dict[str, Any]:
    """
    Calculate comprehensive multi-dimensional match score for a company

    Uses data-driven dimension configuration for cleaner, maintainable scoring
    """

    # Adjust dimension weights based on user priorities
    dimension_weights = adjust_weights_by_priorities(profile)

    dimension_scores = {}
    total_weighted_score = 0.0
    active_dimensions = 0

    # Calculate individual dimension scores using data-driven approach
    for dim_name, dim_weight in dimension_weights.items():
        if dim_name in dimensions and dimensions[dim_name].get('score', 0) > 0.2:
            dimension_confidence = dimensions[dim_name].get('confidence', 0.5)
            user_preference_strength = dimensions[dim_name].get('score', 0.5)

            # Calculate company alignment for this dimension
            company_alignment = calculate_dimension_alignment(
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
    profile_bonus = calculate_profile_alignment_bonus(company, profile, dimensions)

    # Final overall score
    overall_score = base_score + total_weighted_score + multi_dim_bonus + profile_bonus
    overall_score = max(0.0, min(1.0, overall_score))

    # Determine match quality
    match_quality = determine_match_quality(overall_score)

    # Generate explanation
    explanation = generate_score_explanation(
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


# ============================================
# BONUS CALCULATIONS
# ============================================

def calculate_profile_alignment_bonus(company: Dict[str, Any], profile: Dict[str, Any], dimensions: Dict[str, Any]) -> float:
    """Calculate bonus for strong profile alignment"""
    bonus = 0.0

    company_industry = safe_lower(company.get("industry", ""))
    profile_industry = safe_lower(profile.get("target_industry", "") or profile.get("current_industry", ""))

    if profile_industry and profile_industry in company_industry:
        bonus += 0.05

    company_location = safe_lower(company.get("location", ""))
    profile_location = safe_lower(profile.get("location", "") or profile.get("preferred_location", ""))

    if profile_location and profile_location in company_location:
        bonus += 0.03

    strong_dimensions = sum(1 for dim_data in dimensions.values()
                          if dim_data.get('confidence', 0) > 0.7 and dim_data.get('score', 0) > 0.6)

    if strong_dimensions >= 3:
        bonus += 0.05
    elif strong_dimensions >= 2:
        bonus += 0.03

    return min(bonus, SCORING_CONFIG["profile_alignment_bonus"])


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


def generate_score_explanation(dimension_scores: Dict[str, Dict], overall_score: float,
                              multi_dim_bonus: float, profile_bonus: float, active_dimensions: int) -> str:
    """Generate human-readable explanation for the score"""

    top_dimensions = sorted(
        dimension_scores.items(),
        key=lambda x: x[1]["contribution_to_total"],
        reverse=True
    )[:3]

    explanation_parts = []

    match_quality = determine_match_quality(overall_score)
    explanation_parts.append(f"This is a {match_quality} match (score: {overall_score:.2f})")

    if top_dimensions:
        top_dim_names = [dim[0].replace('_', ' ').title() for dim in top_dimensions]
        explanation_parts.append(f"Strongest alignments: {', '.join(top_dim_names)}")

    if multi_dim_bonus > 0:
        explanation_parts.append(f"Multi-dimension bonus: +{multi_dim_bonus:.2f}")

    if profile_bonus > 0:
        explanation_parts.append(f"Profile alignment bonus: +{profile_bonus:.2f}")

    return ". ".join(explanation_parts)


def generate_comprehensive_explanation(company: Dict, dimension_scores: Dict[str, Dict],
                                      user_profile: Dict, context: Dict, thread_id: str) -> Dict[str, Any]:
    """Generate comprehensive match explanation using ExplainabilityEngine"""

    try:
        from services.explainability_service import get_explainability_engine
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

        basic_explanation = generate_score_explanation(
            dimension_scores,
            company.get("multi_dimensional_score", 0.5),
            0, 0, len(dimension_scores)
        )

        return {
            "summary": basic_explanation,
            "match_quality": determine_match_quality(company.get("multi_dimensional_score", 0.5)),
            "primary_reasons": [],
            "fallback": True
        }
