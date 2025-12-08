"""
Career Intelligence Service

Provides career intelligence computations using ontology data:
- Skill gap analysis
- Career path projection
- Industry fit scoring

This service uses pure data lookups (no LLM calls) for fast, deterministic results.

Usage:
    from services.career_intelligence_service import compute_full_intelligence

    result = compute_full_intelligence(user_profile, company, target_role)
"""

import logging
from typing import Dict, List, Any, Optional, Tuple

logger = logging.getLogger(__name__)


# ═══════════════════════════════════════════════════════════════════════════════
# HELPER: Get OntologyCache (lazy import to avoid circular dependencies)
# ═══════════════════════════════════════════════════════════════════════════════

def _get_ontology():
    """Get OntologyCache instance (lazy import)"""
    from core.ontology_cache import get_ontology_cache
    return get_ontology_cache()


# ═══════════════════════════════════════════════════════════════════════════════
# HELPER: Normalize role/industry names for lookup
# ═══════════════════════════════════════════════════════════════════════════════

def _normalize_key(value: str) -> str:
    """
    Normalize a string for ontology lookup.

    Example: "Product Manager" -> "product_manager"
    """
    if not value:
        return ""
    return value.lower().strip().replace(" ", "_").replace("-", "_")


def _normalize_for_comparison(value: str) -> str:
    """
    Normalize a string for comparison (more lenient).

    Example: "Product Manager" -> "product manager"
    """
    if not value:
        return ""
    return value.lower().strip()


# ═══════════════════════════════════════════════════════════════════════════════
# SKILL GAP ANALYSIS
# Data source: skill_profession_mappings.json
# ═══════════════════════════════════════════════════════════════════════════════

def compute_skill_gap(
    user_skills: List[str],
    target_role: str,
    career_level: Optional[str] = None
) -> Dict[str, Any]:
    """
    Compute skill gap between user's skills and target role requirements.

    Args:
        user_skills: List of user's current skills (from profile)
        target_role: Target role name (e.g., "Product Manager", "Software Engineer")
        career_level: Optional career level (e.g., "IC1", "IC2", "IC3")

    Returns:
        Dict with:
        - has_skills: List[str] - Skills user already has
        - missing_required: List[str] - Critical skills to learn
        - missing_preferred: List[str] - Nice-to-have skills
        - skill_match_percentage: float - 0.0 to 1.0
        - priority_skills_to_learn: List[str] - Top skills to focus on
        - recommendation: str - Human-readable recommendation

    Example:
        >>> compute_skill_gap(["Python", "SQL"], "Data Analyst", "IC2")
        {
            "has_skills": ["Python", "SQL"],
            "missing_required": ["Statistics", "Data Visualization"],
            "missing_preferred": ["Machine Learning"],
            "skill_match_percentage": 0.67,
            "priority_skills_to_learn": ["Statistics", "Data Visualization"],
            "recommendation": "Strong foundation. Focus on Statistics and Data Visualization."
        }
    """
    # Default response for missing data
    default_response = {
        "has_skills": [],
        "missing_required": [],
        "missing_preferred": [],
        "skill_match_percentage": 0.5,  # Neutral
        "priority_skills_to_learn": [],
        "recommendation": "Unable to analyze skill gap - role not found in database"
    }

    if not target_role:
        return default_response

    try:
        ontology = _get_ontology()
        mappings = ontology.get_skill_profession_mappings()

        if not mappings:
            logger.warning("skill_profession_mappings not loaded")
            return default_response

        # Get profession skill requirements
        profession_requirements = mappings.get("profession_skill_requirements", {})

        # Normalize role for lookup
        role_key = _normalize_key(target_role)

        # Try exact match first
        role_data = profession_requirements.get(role_key)

        # Try fuzzy match if exact match fails
        if not role_data:
            role_data = _fuzzy_match_role(target_role, profession_requirements)

        if not role_data:
            logger.debug(f"No skill data found for role: {target_role}")
            return default_response

        # Get level-specific skills or default to general role skills
        career_levels = role_data.get("career_levels", {})

        # Determine which level to use
        level_to_use = career_level or _infer_default_level(career_levels)
        level_data = career_levels.get(level_to_use, {})

        # If no level data, try to get skills from any available level
        if not level_data and career_levels:
            # Use first available level
            first_level = list(career_levels.keys())[0]
            level_data = career_levels.get(first_level, {})

        # Extract skill lists
        required_skills = _extract_skill_names(level_data.get("required_skills", []))
        preferred_skills = _extract_skill_names(level_data.get("preferred_skills", []))
        nice_to_have = _extract_skill_names(level_data.get("nice_to_have_skills", []))

        # Normalize user skills for comparison
        user_skills_normalized = set(_normalize_for_comparison(s) for s in user_skills if s)
        required_normalized = set(_normalize_for_comparison(s) for s in required_skills)
        preferred_normalized = set(_normalize_for_comparison(s) for s in preferred_skills)

        # Calculate matches and gaps
        has_required = user_skills_normalized & required_normalized
        has_preferred = user_skills_normalized & preferred_normalized
        missing_required = required_normalized - user_skills_normalized
        missing_preferred = preferred_normalized - user_skills_normalized

        # Calculate match percentage (based on required skills)
        if required_normalized:
            match_pct = len(has_required) / len(required_normalized)
        else:
            match_pct = 1.0  # No required skills = automatic match

        # Get original case versions of skills for display
        has_skills_display = [s for s in required_skills + preferred_skills
                             if _normalize_for_comparison(s) in (has_required | has_preferred)]
        missing_required_display = [s for s in required_skills
                                    if _normalize_for_comparison(s) in missing_required]
        missing_preferred_display = [s for s in preferred_skills
                                     if _normalize_for_comparison(s) in missing_preferred]

        # Priority skills: required first, then preferred
        priority_skills = missing_required_display[:3] + missing_preferred_display[:2]

        # Generate recommendation
        recommendation = _generate_skill_recommendation(
            match_pct, missing_required_display, missing_preferred_display
        )

        return {
            "has_skills": has_skills_display[:10],  # Limit to 10 for readability
            "missing_required": missing_required_display[:5],
            "missing_preferred": missing_preferred_display[:5],
            "skill_match_percentage": round(match_pct, 2),
            "priority_skills_to_learn": priority_skills[:5],
            "recommendation": recommendation
        }

    except Exception as e:
        logger.error(f"Error computing skill gap: {e}")
        return default_response


def _extract_skill_names(skill_list: List) -> List[str]:
    """Extract skill names from skill objects or strings"""
    names = []
    for skill in skill_list:
        if isinstance(skill, dict):
            names.append(skill.get("skill_name", skill.get("name", "")))
        elif isinstance(skill, str):
            names.append(skill)
    return [n for n in names if n]


def _fuzzy_match_role(role: str, profession_requirements: Dict) -> Optional[Dict]:
    """Fuzzy match role name to profession requirements"""
    role_lower = _normalize_for_comparison(role)

    for key, data in profession_requirements.items():
        # Check canonical name
        canonical = data.get("canonical_name", "")
        if role_lower in _normalize_for_comparison(canonical):
            return data
        if _normalize_for_comparison(canonical) in role_lower:
            return data

        # Check key itself
        if role_lower in key.lower() or key.lower() in role_lower:
            return data

    return None


def _infer_default_level(career_levels: Dict) -> str:
    """Infer a default career level to use"""
    # Prefer IC2 (mid-level) as a reasonable default
    if "IC2" in career_levels:
        return "IC2"
    if "IC1" in career_levels:
        return "IC1"
    if career_levels:
        return list(career_levels.keys())[0]
    return "IC2"


def _generate_skill_recommendation(
    match_pct: float,
    missing_required: List[str],
    missing_preferred: List[str]
) -> str:
    """Generate human-readable skill recommendation"""
    if match_pct >= 0.9:
        return "Excellent skill match! You're well-positioned for this role."
    elif match_pct >= 0.75:
        if missing_required:
            skills = ", ".join(missing_required[:2])
            return f"Strong foundation. Consider developing: {skills}"
        return "Strong skill match for this role."
    elif match_pct >= 0.5:
        if missing_required:
            skills = ", ".join(missing_required[:3])
            return f"Good potential. Key skills to develop: {skills}"
        return "Moderate skill match - some upskilling recommended."
    else:
        if missing_required:
            skills = ", ".join(missing_required[:3])
            return f"Growth opportunity. Focus on building: {skills}"
        return "This role requires significant skill development."


# ═══════════════════════════════════════════════════════════════════════════════
# CAREER PATH PROJECTION
# Data source: career_levels.json
# ═══════════════════════════════════════════════════════════════════════════════

def compute_career_path(
    current_role: str,
    years_experience: Optional[int] = None,
    target_track: str = "ic"  # "ic" or "management"
) -> Dict[str, Any]:
    """
    Project career progression from current position.

    Args:
        current_role: User's current role title
        years_experience: Years of experience (used to infer current level)
        target_track: "ic" for individual contributor, "management" for manager track

    Returns:
        Dict with:
        - current_level: str - Current level code (IC1, IC2, etc.)
        - current_level_name: str - Human-readable level name
        - next_level: str - Next level code
        - next_level_name: str - Human-readable next level name
        - years_to_next_level: str - Typical time to promotion
        - progression_criteria: List[str] - What's needed to advance
        - long_term_path: List[Dict] - Future progression steps
        - can_switch_to_management: bool - Whether management track is available

    Example:
        >>> compute_career_path("Software Engineer", years_experience=3)
        {
            "current_level": "IC2",
            "current_level_name": "Software Engineer",
            "next_level": "IC3",
            "next_level_name": "Senior Software Engineer",
            "years_to_next_level": "2-3 years",
            "progression_criteria": ["Technical leadership", "Mentoring"],
            "long_term_path": [...],
            "can_switch_to_management": True
        }
    """
    default_response = {
        "current_level": "IC2",
        "current_level_name": "Mid-Level",
        "next_level": "IC3",
        "next_level_name": "Senior",
        "years_to_next_level": "2-3 years",
        "progression_criteria": [],
        "long_term_path": [],
        "can_switch_to_management": True
    }

    try:
        ontology = _get_ontology()
        career_levels_data = ontology.get_career_levels()

        if not career_levels_data:
            logger.warning("career_levels not loaded")
            return default_response

        career_tracks = career_levels_data.get("career_tracks", {})

        # Determine track
        if target_track.lower() == "management":
            track_data = career_tracks.get("management", {})
            track_code = "M"
        else:
            track_data = career_tracks.get("individual_contributor", {})
            track_code = "IC"

        levels = track_data.get("levels", {})

        if not levels:
            return default_response

        # Infer current level from role title and experience
        current_level = _infer_career_level(current_role, years_experience, track_code)

        # Get current level data
        current_level_data = levels.get(current_level, {})
        current_level_name = current_level_data.get("canonical_name", current_level)

        # Determine next level
        next_level = _get_next_level(current_level, track_code)
        next_level_data = levels.get(next_level, {})
        next_level_name = next_level_data.get("canonical_name", next_level)

        # Get progression info
        progression_req = next_level_data.get("progression_requirements", {})
        years_to_next = progression_req.get("typical_duration", "2-3 years")
        criteria = progression_req.get("criteria", [])

        # Extract criteria text
        criteria_text = []
        for c in criteria[:5]:
            if isinstance(c, dict):
                criteria_text.append(c.get("description", c.get("name", "")))
            elif isinstance(c, str):
                criteria_text.append(c)

        # Build long-term path
        long_term_path = _build_long_term_path(current_level, track_code, levels)

        # Check management track availability (IC3+ can typically switch)
        level_num = int(current_level[2:]) if len(current_level) > 2 else 2
        can_switch = level_num >= 3 or track_code == "M"

        return {
            "current_level": current_level,
            "current_level_name": current_level_name,
            "next_level": next_level,
            "next_level_name": next_level_name,
            "years_to_next_level": years_to_next,
            "progression_criteria": criteria_text,
            "long_term_path": long_term_path,
            "can_switch_to_management": can_switch
        }

    except Exception as e:
        logger.error(f"Error computing career path: {e}")
        return default_response


def _infer_career_level(
    role: str,
    years_exp: Optional[int],
    track_code: str
) -> str:
    """Infer career level from role title and experience"""
    role_lower = (role or "").lower()

    # Title-based inference (takes priority)
    if any(x in role_lower for x in ["intern", "trainee"]):
        return f"{track_code}0" if track_code == "IC" else "M1"
    elif any(x in role_lower for x in ["junior", "associate", "entry", "jr.", "jr "]):
        return f"{track_code}1"
    elif any(x in role_lower for x in ["senior", "sr.", "sr ", "lead"]):
        return f"{track_code}3"
    elif any(x in role_lower for x in ["staff", "principal"]):
        return f"{track_code}4"
    elif any(x in role_lower for x in ["distinguished", "fellow"]):
        return f"{track_code}5"
    elif any(x in role_lower for x in ["director", "vp", "vice president", "head of"]):
        return "M3"
    elif any(x in role_lower for x in ["chief", "cto", "ceo", "cfo", "coo"]):
        return "M5"
    elif any(x in role_lower for x in ["manager"]):
        return "M1"

    # Experience-based fallback
    if years_exp is not None:
        if years_exp < 2:
            return f"{track_code}1"
        elif years_exp < 5:
            return f"{track_code}2"
        elif years_exp < 8:
            return f"{track_code}3"
        elif years_exp < 12:
            return f"{track_code}4"
        else:
            return f"{track_code}5"

    # Default to mid-level
    return f"{track_code}2"


def _get_next_level(current_level: str, track_code: str) -> str:
    """Get the next level in progression"""
    ic_progression = ["IC0", "IC1", "IC2", "IC3", "IC4", "IC5", "IC6"]
    mgmt_progression = ["M1", "M2", "M3", "M4", "M5", "M6"]

    progression = mgmt_progression if track_code == "M" else ic_progression

    try:
        current_idx = progression.index(current_level)
        if current_idx < len(progression) - 1:
            return progression[current_idx + 1]
    except ValueError:
        pass

    return current_level  # Already at top or not found


def _build_long_term_path(
    current_level: str,
    track_code: str,
    levels: Dict
) -> List[Dict[str, Any]]:
    """Build long-term career progression path"""
    path = []

    if track_code == "M":
        progression = ["M1", "M2", "M3", "M4", "M5", "M6"]
    else:
        progression = ["IC1", "IC2", "IC3", "IC4", "IC5", "IC6"]

    try:
        start_idx = progression.index(current_level) + 1
    except ValueError:
        start_idx = 0

    years_accumulated = 0

    for level in progression[start_idx:start_idx + 4]:  # Next 4 levels
        level_data = levels.get(level, {})
        progression_req = level_data.get("progression_requirements", {})
        duration = progression_req.get("typical_duration", "2-3 years")

        # Parse duration for accumulation
        try:
            years = int(duration.split("-")[0])
        except:
            years = 2

        years_accumulated += years

        path.append({
            "level": level,
            "title": level_data.get("canonical_name", level),
            "years_from_now": f"~{years_accumulated} years",
            "typical_duration": duration
        })

    return path


# ═══════════════════════════════════════════════════════════════════════════════
# INDUSTRY FIT SCORING
# Data source: profession_to_industries.json
# ═══════════════════════════════════════════════════════════════════════════════

def compute_industry_fit(
    user_role: str,
    company_industry: str
) -> Dict[str, Any]:
    """
    Calculate how well user's role fits company's industry.

    Args:
        user_role: User's current or target role
        company_industry: Company's primary industry

    Returns:
        Dict with:
        - fit_category: str - "primary", "secondary", or "cross_industry"
        - fit_score: float - 0.0 to 1.0
        - employment_share: float - What % of this profession works in this industry
        - confidence: float - Confidence in the assessment
        - explanation: str - Human-readable explanation

    Example:
        >>> compute_industry_fit("Software Engineer", "Information Technology")
        {
            "fit_category": "primary",
            "fit_score": 0.85,
            "employment_share": 0.45,
            "confidence": 0.95,
            "explanation": "Software Engineers commonly work in IT (45% of professionals)"
        }
    """
    default_response = {
        "fit_category": "unknown",
        "fit_score": 0.5,  # Neutral
        "employment_share": 0.0,
        "confidence": 0.5,
        "explanation": "Unable to assess industry fit - limited data available"
    }

    if not user_role or not company_industry:
        return default_response

    try:
        ontology = _get_ontology()
        mappings_data = ontology.get_profession_to_industry_mappings()

        if not mappings_data:
            logger.warning("profession_to_industry_mappings not loaded")
            return default_response

        mappings = mappings_data.get("mappings", {})

        # Normalize role for lookup
        role_key = _normalize_key(user_role)

        # Try exact match first
        role_mapping = mappings.get(role_key)

        # Try fuzzy match if exact match fails
        if not role_mapping:
            role_mapping = _fuzzy_match_profession(user_role, mappings)

        if not role_mapping:
            logger.debug(f"No industry mapping found for role: {user_role}")
            return default_response

        # Get industry distribution
        industry_dist = role_mapping.get("industry_distribution", {})
        primary_industries = industry_dist.get("primary_industries", [])
        secondary_industries = industry_dist.get("secondary_industries", [])

        # Normalize company industry for comparison
        company_ind_normalized = _normalize_for_comparison(company_industry)

        # Check primary industries
        for ind in primary_industries:
            ind_name = ind.get("industry", "")
            if _industries_match(ind_name, company_industry):
                share = ind.get("employment_share", 0.3)
                confidence = ind.get("confidence", 0.9)
                canonical_name = role_mapping.get("canonical_name", user_role)

                return {
                    "fit_category": "primary",
                    "fit_score": min(1.0, 0.5 + share),  # 0.5 base + employment share
                    "employment_share": share,
                    "confidence": confidence,
                    "explanation": f"{canonical_name} commonly work in {company_industry} ({share*100:.0f}% of professionals)"
                }

        # Check secondary industries
        for ind in secondary_industries:
            ind_name = ind.get("industry", "")
            if _industries_match(ind_name, company_industry):
                share = ind.get("employment_share", 0.1)
                confidence = ind.get("confidence", 0.8)
                canonical_name = role_mapping.get("canonical_name", user_role)

                return {
                    "fit_category": "secondary",
                    "fit_score": min(0.7, 0.3 + share),  # Lower base for secondary
                    "employment_share": share,
                    "confidence": confidence,
                    "explanation": f"{company_industry} is a growing field for {canonical_name}"
                }

        # Cross-industry (not typical but possible)
        canonical_name = role_mapping.get("canonical_name", user_role)
        return {
            "fit_category": "cross_industry",
            "fit_score": 0.4,
            "employment_share": 0.0,
            "confidence": 0.6,
            "explanation": f"{company_industry} is not typical for {canonical_name}, but cross-industry moves are possible with transferable skills"
        }

    except Exception as e:
        logger.error(f"Error computing industry fit: {e}")
        return default_response


def _fuzzy_match_profession(role: str, mappings: Dict) -> Optional[Dict]:
    """Fuzzy match profession to mappings"""
    role_lower = _normalize_for_comparison(role)

    for key, data in mappings.items():
        canonical = data.get("canonical_name", "")
        if role_lower in _normalize_for_comparison(canonical):
            return data
        if _normalize_for_comparison(canonical) in role_lower:
            return data
        if role_lower in key.lower() or key.lower() in role_lower:
            return data

    return None


def _industries_match(ind1: str, ind2: str) -> bool:
    """Check if two industry names match (handles variations)"""
    ind1_lower = _normalize_for_comparison(ind1)
    ind2_lower = _normalize_for_comparison(ind2)

    if ind1_lower == ind2_lower:
        return True
    if ind1_lower in ind2_lower or ind2_lower in ind1_lower:
        return True

    # Common variations
    variations = {
        "financial technology": ["fintech", "fin-tech", "financial tech"],
        "banking & financial services": ["banking", "financial services", "finance", "banking and financial services"],
        "information": ["technology", "tech", "it", "software", "information technology"],
        "artificial intelligence": ["ai", "machine learning", "ml", "ai/ml"],
        "professional services": ["consulting", "professional, scientific & technical services"],
    }

    for canonical, synonyms in variations.items():
        group = [canonical] + synonyms
        group_lower = [_normalize_for_comparison(g) for g in group]
        if ind1_lower in group_lower and ind2_lower in group_lower:
            return True
        # Also check partial matches
        for g in group_lower:
            if (ind1_lower in g or g in ind1_lower) and (ind2_lower in g or g in ind2_lower):
                return True

    return False


# ═══════════════════════════════════════════════════════════════════════════════
# COMBINED INTELLIGENCE
# ═══════════════════════════════════════════════════════════════════════════════

def compute_full_intelligence(
    user_profile: Dict[str, Any],
    company: Dict[str, Any],
    target_role: Optional[str] = None
) -> Dict[str, Any]:
    """
    Compute complete career intelligence for a user-company pair.

    This is the main entry point to be called from enrichment.py

    Args:
        user_profile: User's profile dict with current_role, skills, years_experience
        company: Company dict with name, industry
        target_role: Optional target role (uses profile's target_role or current_role if not provided)

    Returns:
        Dict with:
        - skill_gap: SkillGapAnalysis dict
        - career_path: CareerPath dict
        - industry_fit: IndustryFit dict
        - overall_match_score: float - Weighted composite score (0.0 to 1.0)
        - key_insights: List[str] - Top 3 insights for the user

    Example:
        >>> profile = {"current_role": "Product Manager", "skills": ["Agile", "SQL"]}
        >>> company = {"name": "Adyen", "industry": "Financial Technology"}
        >>> compute_full_intelligence(profile, company)
        {
            "skill_gap": {...},
            "career_path": {...},
            "industry_fit": {...},
            "overall_match_score": 0.72,
            "key_insights": [
                "Strong industry fit (72%) - PMs commonly work in fintech",
                "Consider developing: A/B Testing, Data Analysis",
                "Next step: Senior PM (typical: 2-3 years)"
            ]
        }
    """
    # Extract user data with safe defaults
    current_role = user_profile.get("current_role", "") or ""
    user_skills = user_profile.get("skills", []) or []
    years_exp_raw = user_profile.get("years_experience", "")

    # Parse years_experience (could be string like "5-7" or int)
    years_exp = _parse_years_experience(years_exp_raw)

    # Determine target role
    effective_target_role = target_role or user_profile.get("target_role") or current_role

    # Extract company data
    company_industry = company.get("industry", "") or ""
    company_name = company.get("name", "") or "this company"

    # Compute each component
    skill_gap = compute_skill_gap(
        user_skills=user_skills,
        target_role=effective_target_role,
        career_level=None  # Could infer from years_exp if needed
    )

    career_path = compute_career_path(
        current_role=current_role,
        years_experience=years_exp
    )

    industry_fit = compute_industry_fit(
        user_role=current_role or effective_target_role,
        company_industry=company_industry
    )

    # Calculate overall match score (weighted average)
    overall_score = _calculate_overall_score(skill_gap, industry_fit)

    # Generate key insights
    key_insights = _generate_key_insights(
        skill_gap, career_path, industry_fit, company_name
    )

    return {
        "skill_gap": skill_gap,
        "career_path": career_path,
        "industry_fit": industry_fit,
        "overall_match_score": round(overall_score, 2),
        "key_insights": key_insights
    }


def _parse_years_experience(years_exp_raw) -> Optional[int]:
    """Parse years of experience from various formats"""
    if years_exp_raw is None:
        return None

    if isinstance(years_exp_raw, int):
        return years_exp_raw

    if isinstance(years_exp_raw, str):
        # Handle ranges like "5-7", "5-7 years"
        years_exp_raw = years_exp_raw.lower().replace("years", "").strip()

        if "-" in years_exp_raw:
            parts = years_exp_raw.split("-")
            try:
                # Return midpoint of range
                low = int(parts[0].strip())
                high = int(parts[1].strip())
                return (low + high) // 2
            except:
                pass

        if "+" in years_exp_raw:
            try:
                return int(years_exp_raw.replace("+", "").strip())
            except:
                pass

        try:
            return int(years_exp_raw)
        except:
            pass

    return None


def _calculate_overall_score(
    skill_gap: Dict[str, Any],
    industry_fit: Dict[str, Any]
) -> float:
    """Calculate weighted overall match score"""
    weights = {
        "skill": 0.5,
        "industry": 0.5
    }

    skill_score = skill_gap.get("skill_match_percentage", 0.5)
    industry_score = industry_fit.get("fit_score", 0.5)

    overall = (
        skill_score * weights["skill"] +
        industry_score * weights["industry"]
    )

    return overall


def _generate_key_insights(
    skill_gap: Dict[str, Any],
    career_path: Dict[str, Any],
    industry_fit: Dict[str, Any],
    company_name: str
) -> List[str]:
    """Generate 2-3 key insights for the user"""
    insights = []

    # Skill insight
    skill_pct = skill_gap.get("skill_match_percentage", 0.5)
    if skill_pct >= 0.8:
        insights.append(f"Strong skill match ({skill_pct*100:.0f}%) - well-qualified for this role")
    elif skill_pct >= 0.5:
        priority_skills = skill_gap.get("priority_skills_to_learn", [])
        if priority_skills:
            skills_text = ", ".join(priority_skills[:2])
            insights.append(f"Consider developing: {skills_text}")
    else:
        insights.append(skill_gap.get("recommendation", "Skill development recommended"))

    # Industry insight
    fit_category = industry_fit.get("fit_category", "unknown")
    if fit_category == "primary":
        insights.append(industry_fit.get("explanation", "Good industry fit"))
    elif fit_category == "cross_industry":
        insights.append("Cross-industry move - highlight transferable skills")

    # Career path insight
    next_level = career_path.get("next_level_name", "")
    timeline = career_path.get("years_to_next_level", "")
    if next_level and timeline:
        insights.append(f"Next step: {next_level} (typical: {timeline})")

    return insights[:3]
