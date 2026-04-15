"""
Career Intelligence Service

Provides career intelligence computations using ontology data:
- Skill gap analysis
- Career path projection
- Industry fit scoring

This service uses pure data lookups (no LLM calls) for fast, deterministic results.

Usage:
    from services.intelligence.career_intelligence_service import compute_full_intelligence

    result = compute_full_intelligence(user_profile, company, target_role)
"""

import logging
from typing import Dict, List, Any, Optional, Tuple

import httpx
from postgrest.exceptions import APIError as PostgrestAPIError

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
    return str(value).lower().strip().replace(" ", "_").replace("-", "_")


def _normalize_for_comparison(value: str) -> str:
    """
    Normalize a string for comparison (more lenient).

    Example: "Product Manager" -> "product manager"
    """
    if not value:
        return ""
    return str(value).lower().strip()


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

    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; compute_* should only fall back on expected transport/shape errors.
        logger.exception("Error computing skill gap")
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

    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; compute_* should only fall back on expected transport/shape errors.
        logger.exception("Error computing career path")
        return default_response


def _infer_career_level(
    role: str,
    years_exp: Optional[int],
    track_code: str
) -> str:
    """Infer career level from role title and experience"""
    role_lower = str(role or "").lower()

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
        except (ValueError, TypeError, IndexError):
            # TD1-2: Duration parsing should only fall back on malformed values.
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

    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; compute_* should only fall back on expected transport/shape errors.
        logger.exception("Error computing industry fit")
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

    # CA.12: Prefer ontology canonical-key comparison over hardcoded variations.
    # Direct dict lookup (no semantic/BERT fallback) so we don't pay the BERT
    # memory cost. Falls back to the hardcoded variations dict below if
    # ontology isn't loaded or a term is unknown.
    try:
        from core.ontology_cache import get_ontology_cache
        oc = get_ontology_cache()
        syn = getattr(oc, "_industry_synonyms", {})
        e1 = syn.get(ind1_lower)
        e2 = syn.get(ind2_lower)
        if e1 and e2 and e1.get("key") == e2.get("key"):
            return True
    except (ImportError, AttributeError, RuntimeError):
        pass

    # Fallback: hardcoded variations for terms not in ontology yet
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
    user_skills = user_profile.get("resume_skills", []) or []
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
            except (ValueError, TypeError, IndexError):
                # TD1-2: Range parsing should only fall back on malformed values.
                pass

        if "+" in years_exp_raw:
            try:
                return int(years_exp_raw.replace("+", "").strip())
            except (ValueError, TypeError):
                # TD1-2: Plus-suffix parsing should only fall back on malformed values.
                pass

        try:
            return int(years_exp_raw)
        except (ValueError, TypeError):
            # TD1-2: Numeric parsing should only fall back on malformed values.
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


# ═══════════════════════════════════════════════════════════════════════════════
# PHASE 3: ENHANCED SKILL GAP FOR CHATBOT (Skill Gap "Killer Feature")
# Returns: missing skills + HOW to prove them (projects, certs, internship tasks)
# ═══════════════════════════════════════════════════════════════════════════════

# Mapping of common skills to actionable proof methods
SKILL_PROOF_SUGGESTIONS = {
    # Technical skills
    "python": {
        "projects": ["Build a data pipeline with pandas/numpy", "Create a REST API with FastAPI"],
        "certifications": ["Google Professional Data Engineer", "Python Institute PCEP"],
        "quick_wins": ["Contribute to open source Python project", "Build automation scripts on GitHub"]
    },
    "javascript": {
        "projects": ["Build a React/Vue app with state management", "Create a full-stack project with Node.js"],
        "certifications": ["Meta Front-End Developer Certificate"],
        "quick_wins": ["Create interactive portfolio site", "Build a browser extension"]
    },
    "sql": {
        "projects": ["Design a normalized database schema", "Build data analysis dashboards"],
        "certifications": ["Oracle SQL Certification", "Mode Analytics SQL Certificate"],
        "quick_wins": ["Complete SQL challenges on HackerRank", "Analyze public datasets on Kaggle"]
    },
    "data visualization": {
        "projects": ["Create interactive Tableau/Power BI dashboard", "Build D3.js visualization"],
        "certifications": ["Tableau Desktop Specialist", "Google Data Analytics Certificate"],
        "quick_wins": ["Publish visualizations on Tableau Public", "Create GitHub portfolio with charts"]
    },
    "machine learning": {
        "projects": ["Build end-to-end ML pipeline", "Deploy ML model with MLOps"],
        "certifications": ["AWS ML Specialty", "Google ML Engineer Certificate"],
        "quick_wins": ["Compete on Kaggle", "Write technical blog post explaining ML concept"]
    },
    "system design": {
        "projects": ["Design scalable system architecture", "Document distributed system design"],
        "certifications": ["AWS Solutions Architect", "Google Cloud Architect"],
        "quick_wins": ["Write system design case studies", "Create architecture diagrams on GitHub"]
    },
    "docker": {
        "projects": ["Containerize multi-service application", "Set up CI/CD with Docker"],
        "certifications": ["Docker Certified Associate"],
        "quick_wins": ["Publish Docker images to Docker Hub", "Create docker-compose examples"]
    },
    "kubernetes": {
        "projects": ["Deploy app on Kubernetes cluster", "Set up monitoring with Prometheus/Grafana"],
        "certifications": ["Certified Kubernetes Administrator (CKA)", "CKAD"],
        "quick_wins": ["Complete Kubernetes interactive tutorials", "Set up local minikube environment"]
    },
    "aws": {
        "projects": ["Build serverless application", "Design multi-region architecture"],
        "certifications": ["AWS Solutions Architect Associate", "AWS Developer Associate"],
        "quick_wins": ["Use AWS Free Tier for projects", "Get AWS Cloud Practitioner cert"]
    },
    # Soft/business skills
    "product strategy": {
        "projects": ["Create product roadmap for side project", "Write PRD for new feature"],
        "certifications": ["Product Management Certificate (Pragmatic Institute)"],
        "quick_wins": ["Case study analysis on Product Hunt apps", "Write product tear-downs on Medium"]
    },
    "roadmap planning": {
        "projects": ["Create quarterly roadmap for open source project", "Document prioritization framework"],
        "certifications": ["Pragmatic Marketing Certification"],
        "quick_wins": ["Use Notion/Linear to create public roadmap", "Write about roadmap prioritization"]
    },
    "stakeholder management": {
        "projects": ["Lead cross-functional initiative", "Run stakeholder alignment workshop"],
        "certifications": ["PMP Certification", "Scrum Product Owner"],
        "quick_wins": ["Volunteer to lead team meetings", "Document communication strategies"]
    },
    "communication": {
        "projects": ["Present at meetup or conference", "Write technical documentation"],
        "certifications": ["Toastmasters Competent Communicator"],
        "quick_wins": ["Start technical blog", "Record explanatory videos"]
    },
    "problem solving": {
        "projects": ["Document problem-solving case study", "Create decision framework"],
        "certifications": ["McKinsey Problem Solving certification"],
        "quick_wins": ["Complete case study exercises", "Practice on LeetCode/HackerRank"]
    },
    "statistics": {
        "projects": ["Conduct A/B test analysis", "Build statistical model for real data"],
        "certifications": ["Google Data Analytics Certificate", "SAS Statistical Business Analyst"],
        "quick_wins": ["Complete statistics course on Coursera", "Analyze public datasets"]
    },
    "git": {
        "projects": ["Manage complex branching strategy", "Set up Git hooks and automation"],
        "certifications": ["GitHub Foundations Certification"],
        "quick_wins": ["Contribute to open source", "Create well-documented public repos"]
    },
    "typescript": {
        "projects": ["Build type-safe full-stack app", "Migrate JavaScript project to TypeScript"],
        "certifications": ["Microsoft TypeScript certification"],
        "quick_wins": ["Add TypeScript to existing project", "Create typed library"]
    },
    # Default for unmapped skills
    "default": {
        "projects": ["Build portfolio project demonstrating this skill"],
        "certifications": ["Search for relevant industry certifications"],
        "quick_wins": ["Complete online courses", "Practice with real-world exercises"]
    }
}


def compute_skill_gap_for_chatbot(
    user_skills: List[str],
    target_role: str,
    career_level: Optional[str] = None,
    include_proof_suggestions: bool = True
) -> Dict[str, Any]:
    """
    Enhanced skill gap analysis formatted for chatbot responses.

    This is the "killer feature" for Gen Z grads - personalized, concrete,
    and actionable skill gap analysis with proof suggestions.

    Args:
        user_skills: List of user's current skills (from profile)
        target_role: Target role name (e.g., "Product Manager")
        career_level: Optional career level (e.g., "IC1", "IC2")
        include_proof_suggestions: Whether to include ways to prove skills

    Returns:
        Dict with:
        - missing_critical: List[Dict] - Critical skills with proof methods
        - missing_nice_to_have: List[Dict] - Nice-to-have skills
        - skill_coverage: float - 0.0 to 1.0
        - summary: str - Human-readable summary for chatbot
        - action_items: List[str] - Immediate next steps
        - time_to_ready_heuristic: str - Time estimate to close gap (heuristic, not data-driven)

    Example output:
        {
            "missing_critical": [
                {
                    "skill": "Roadmap Planning",
                    "importance": "critical",
                    "proof_methods": {
                        "projects": ["Create quarterly roadmap..."],
                        "certifications": ["Pragmatic Marketing..."],
                        "quick_wins": ["Use Notion to create public roadmap"]
                    }
                }
            ],
            "skill_coverage": 0.67,
            "summary": "You have 67% of the skills...",
            "action_items": ["Complete Python course", "Build portfolio project"],
            "time_to_ready_heuristic": "2-4 months"
        }
    """
    # Get base skill gap analysis
    base_gap = compute_skill_gap(user_skills, target_role, career_level)

    missing_required = base_gap.get("missing_required", [])
    missing_preferred = base_gap.get("missing_preferred", [])
    skill_match = base_gap.get("skill_match_percentage", 0.5)

    # Build enhanced response with proof suggestions
    missing_critical_enhanced = []
    for skill in missing_required[:3]:  # Top 3 critical skills
        skill_lower = skill.lower()
        proof = SKILL_PROOF_SUGGESTIONS.get(skill_lower, SKILL_PROOF_SUGGESTIONS["default"])

        missing_critical_enhanced.append({
            "skill": skill,
            "importance": "critical",
            "proof_methods": {
                "projects": proof["projects"][:2] if include_proof_suggestions else [],
                "certifications": proof["certifications"][:1] if include_proof_suggestions else [],
                "quick_wins": proof["quick_wins"][:2] if include_proof_suggestions else []
            }
        })

    missing_nice_to_have = []
    for skill in missing_preferred[:2]:  # Top 2 nice-to-have
        skill_lower = skill.lower()
        proof = SKILL_PROOF_SUGGESTIONS.get(skill_lower, SKILL_PROOF_SUGGESTIONS["default"])

        missing_nice_to_have.append({
            "skill": skill,
            "importance": "nice_to_have",
            "proof_methods": {
                "quick_wins": proof["quick_wins"][:1] if include_proof_suggestions else []
            }
        })

    # Generate action items (immediate next steps)
    action_items = []
    if missing_critical_enhanced:
        first_skill = missing_critical_enhanced[0]
        quick_wins = first_skill["proof_methods"].get("quick_wins", [])
        if quick_wins:
            action_items.append(f"Start with: {quick_wins[0]}")

        projects = first_skill["proof_methods"].get("projects", [])
        if projects:
            action_items.append(f"Build: {projects[0]}")

        certs = first_skill["proof_methods"].get("certifications", [])
        if certs:
            action_items.append(f"Consider: {certs[0]}")

    # Estimate time to ready
    if skill_match >= 0.8:
        time_estimate = "You're almost ready! 2-4 weeks of focused practice."
    elif skill_match >= 0.6:
        time_estimate = "2-3 months with consistent learning"
    elif skill_match >= 0.4:
        time_estimate = "4-6 months with dedicated skill building"
    else:
        time_estimate = "6-12 months of learning and project work"

    # Generate chatbot-friendly summary
    has_skills = base_gap.get("has_skills", [])
    has_count = len(has_skills)
    missing_count = len(missing_required)

    if skill_match >= 0.8:
        summary = f"Great news! You already have {has_count} of the key skills for {target_role}."
        if missing_required:
            summary += f" Just focus on {', '.join(missing_required[:2])} to be fully ready."
    elif skill_match >= 0.5:
        summary = f"You have a solid foundation with {has_count} relevant skills."
        summary += f" Key gaps: {', '.join(missing_required[:3])}."
    else:
        summary = f"This is a growth opportunity! You have {has_count} skills that transfer."
        summary += f" Priority skills to build: {', '.join(missing_required[:3])}."

    return {
        "target_role": target_role,
        "career_level": career_level or "IC2",
        "skills_you_have": has_skills[:5],
        "missing_critical": missing_critical_enhanced,
        "missing_nice_to_have": missing_nice_to_have,
        "skill_coverage": skill_match,
        "summary": summary,
        "action_items": action_items[:3],
        "time_to_ready_heuristic": time_estimate,  # HEURISTIC: Not data-driven, simple skill coverage threshold
        # Include base analysis for completeness
        "base_analysis": {
            "has_skills": has_skills,
            "missing_required": missing_required,
            "missing_preferred": missing_preferred,
            "skill_match_percentage": skill_match
        }
    }


# ═══════════════════════════════════════════════════════════════════════════════
# PHASE 3: CAREER GPS - Top 3 Next Roles with Probabilities
# Single-hop transition recommendations using existing ontology data
# ═══════════════════════════════════════════════════════════════════════════════

def compute_career_transitions(
    current_role: str,
    current_industry: Optional[str] = None,
    user_skills: Optional[List[str]] = None
) -> Dict[str, Any]:
    """
    Compute top 3 career transition recommendations using ontology data.

    This is the "Career GPS" feature - not multi-hop pathfinding,
    just a single intelligent hop using:
    1. Skill overlap (from skill_profession_mappings)
    2. Industry opportunity weight (from industry_to_professions)
    3. Employment share confidence (from profession_to_industries)

    Args:
        current_role: User's current role (e.g., "Software Engineer")
        current_industry: Optional current industry (e.g., "Information Technology")
        user_skills: Optional list of user's skills for better matching

    Returns:
        Dict with:
        - current_role: str - The input role
        - top_transitions: List[Dict] - Top 3 recommended transitions
        - methodology: str - How recommendations were computed
        - confidence: float - Overall confidence in recommendations

    Example:
        >>> compute_career_transitions("Software Engineer", "Information Technology")
        {
            "current_role": "Software Engineer",
            "top_transitions": [
                {
                    "role": "Technical Lead",
                    "transition_score": 0.85,
                    "skill_overlap": 0.90,
                    "industry_opportunity": 0.75,
                    "salary_change_heuristic": "+15-25%",
                    "transition_difficulty": "moderate",
                    "key_skills_to_develop": ["Leadership", "Architecture"],
                    "explanation": "Natural progression with high skill overlap"
                },
                ...
            ]
        }
    """
    default_response = {
        "current_role": current_role,
        "current_industry": current_industry,
        "top_transitions": [],
        "methodology": "Unable to compute - role not found in ontology",
        "confidence": 0.0
    }

    if not current_role:
        return default_response

    try:
        ontology = _get_ontology()

        # Get required data from ontology
        skill_mappings = ontology.get_skill_profession_mappings()
        profession_requirements = skill_mappings.get("profession_skill_requirements", {}) if skill_mappings else {}

        industry_to_prof = ontology.industry_to_profession
        # REMOVED (2025-12): prof_to_industry was declared but never used (dead code)

        if not profession_requirements:
            return default_response

        # Normalize current role for lookup
        current_role_key = _normalize_key(current_role)

        # Get current role's skills
        current_role_data = profession_requirements.get(current_role_key)
        if not current_role_data:
            current_role_data = _fuzzy_match_role(current_role, profession_requirements)

        if not current_role_data:
            return {
                **default_response,
                "methodology": f"Role '{current_role}' not found in ontology"
            }

        # Extract current role's skills (all levels combined)
        current_skills = set()
        for level_data in current_role_data.get("career_levels", {}).values():
            current_skills.update(_extract_skill_names(level_data.get("required_skills", [])))
            current_skills.update(_extract_skill_names(level_data.get("preferred_skills", [])))

        # Add user's actual skills if provided
        if user_skills:
            current_skills.update(s.lower() for s in user_skills)

        current_skills_normalized = set(_normalize_for_comparison(s) for s in current_skills)

        # Calculate transitions to all other roles
        transition_candidates = []

        for role_key, role_data in profession_requirements.items():
            if role_key == current_role_key:
                continue  # Skip current role

            # Get target role's skills
            target_skills = set()
            for level_data in role_data.get("career_levels", {}).values():
                target_skills.update(_extract_skill_names(level_data.get("required_skills", [])))
                target_skills.update(_extract_skill_names(level_data.get("preferred_skills", [])))

            target_skills_normalized = set(_normalize_for_comparison(s) for s in target_skills)

            if not target_skills_normalized:
                continue

            # Calculate skill overlap
            overlap = current_skills_normalized & target_skills_normalized
            skill_overlap_score = len(overlap) / len(target_skills_normalized) if target_skills_normalized else 0

            # Get industry opportunity score if industry is provided
            industry_opportunity_score = 0.5  # Default neutral
            if current_industry:
                industry_fit = _calculate_industry_opportunity(
                    role_key, current_industry, industry_to_prof
                )
                industry_opportunity_score = industry_fit.get("score", 0.5)

            # Calculate composite transition score
            # Weight: 60% skill overlap, 40% industry opportunity
            transition_score = (skill_overlap_score * 0.6) + (industry_opportunity_score * 0.4)

            # Determine transition difficulty
            if skill_overlap_score >= 0.7:
                difficulty = "low"
                difficulty_desc = "Natural progression"
            elif skill_overlap_score >= 0.4:
                difficulty = "moderate"
                difficulty_desc = "Achievable with upskilling"
            else:
                difficulty = "high"
                difficulty_desc = "Significant skill development needed"

            # Get skills to develop
            skills_to_develop = list(target_skills_normalized - current_skills_normalized)[:3]
            # Convert back to proper case
            skills_to_develop_display = [
                s for s in target_skills
                if _normalize_for_comparison(s) in (target_skills_normalized - current_skills_normalized)
            ][:3]

            # Get canonical name
            canonical_name = role_data.get("canonical_name", role_key.replace("_", " ").title())

            transition_candidates.append({
                "role": canonical_name,
                "role_key": role_key,
                "transition_score": round(transition_score, 2),
                "skill_overlap": round(skill_overlap_score, 2),
                "industry_opportunity": round(industry_opportunity_score, 2),
                "transition_difficulty": difficulty,
                "difficulty_description": difficulty_desc,
                "key_skills_to_develop": skills_to_develop_display,
                "skills_you_transfer": [s for s in target_skills if _normalize_for_comparison(s) in overlap][:3],
                "salary_change_heuristic": _estimate_salary_change_heuristic(current_role_key, role_key),
                "explanation": _generate_transition_explanation(
                    current_role, canonical_name, skill_overlap_score, industry_opportunity_score
                )
            })

        # Sort by transition score and take top 3
        transition_candidates.sort(key=lambda x: x["transition_score"], reverse=True)
        top_3 = transition_candidates[:3]

        # Calculate overall confidence
        overall_confidence = sum(t["transition_score"] for t in top_3) / 3 if top_3 else 0

        return {
            "current_role": current_role,
            "current_industry": current_industry,
            "top_transitions": top_3,
            "total_roles_analyzed": len(transition_candidates),
            "methodology": "Single-hop analysis using skill overlap (60%) + industry opportunity (40%)",
            "confidence": round(overall_confidence, 2),
            "data_sources": [
                "skill_profession_mappings.json",
                "industry_to_professions.json",
                "profession_to_industries.json"
            ]
        }

    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; compute_* should only fall back on expected transport/shape errors.
        logger.exception("Error computing career transitions")
        return {
            **default_response,
            "methodology": f"Error: {str(e)}"
        }


def _calculate_industry_opportunity(
    role_key: str,
    industry: str,
    industry_to_prof: Dict
) -> Dict[str, Any]:
    """
    Calculate how much opportunity exists for a role in a given industry.

    FIXED (2025-12): Uses exact canonical key matching instead of substring matching
    to prevent false positives (e.g., "data" matching "data_scientist" and "database_admin").
    """
    try:
        mappings = industry_to_prof.get("mappings", {})

        # Normalize industry for lookup
        industry_key = _normalize_key(industry)

        # Try to find industry data - exact key match first
        industry_data = mappings.get(industry_key)

        # FIXED: If not found, try normalized canonical name match (exact, not substring)
        if not industry_data:
            for key, data in mappings.items():
                canonical = data.get("canonical_name", "")
                # Compare normalized keys, not substrings
                if _normalize_key(canonical) == industry_key:
                    industry_data = data
                    break

        if not industry_data:
            return {"score": 0.5, "found": False, "match_type": "no_industry_match"}

        # Look for this role in profession_opportunities
        profession_opps = industry_data.get("profession_opportunities", {})

        for category_data in profession_opps.values():
            if not isinstance(category_data, dict):
                continue
            professions = category_data.get("professions", [])
            for prof in professions:
                prof_name = prof.get("profession", "")
                prof_normalized_key = _normalize_key(prof_name)

                # FIXED: Exact key match only - no substring matching
                # This prevents "data" from matching "data_scientist", "database_admin", etc.
                if prof_normalized_key == role_key:
                    # Found the role in this industry
                    employment_share = prof.get("employment_share", 0.1)
                    demand_level = prof.get("demand_level", "medium")

                    # Convert demand level to score
                    demand_scores = {"very_high": 0.95, "high": 0.8, "moderate": 0.6, "low": 0.3}
                    demand_score = demand_scores.get(demand_level, 0.5)

                    # Composite: employment share + demand level
                    score = (employment_share * 2) + (demand_score * 0.5)  # Weight employment share more
                    return {
                        "score": min(1.0, score),
                        "found": True,
                        "demand_level": demand_level,
                        "match_type": "exact_key"
                    }

        return {"score": 0.3, "found": False, "match_type": "no_role_match"}  # Role not found in this industry

    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; degrade gracefully on expected transport/shape errors.
        logger.warning(f"Error calculating industry opportunity: {e}")
        return {"score": 0.5, "found": False, "match_type": "error"}


def _estimate_salary_change_heuristic(from_role: str, to_role: str) -> str:
    """
    Estimate salary change for a career transition.

    HEURISTIC: This is a simplified keyword-based estimate, NOT ontology-driven.
    Uses title keywords (senior, lead, manager, etc.) to infer salary direction.
    Should be replaced with ontology salary_range data when available.
    """
    # Senior/Lead/Manager roles typically pay more
    senior_keywords = ["senior", "lead", "principal", "staff", "manager", "director", "head", "chief", "vp"]
    junior_keywords = ["junior", "associate", "assistant", "entry"]

    from_senior = any(kw in from_role.lower() for kw in senior_keywords)
    to_senior = any(kw in to_role.lower() for kw in senior_keywords)
    from_junior = any(kw in from_role.lower() for kw in junior_keywords)
    to_junior = any(kw in to_role.lower() for kw in junior_keywords)

    if to_senior and not from_senior:
        return "+15-30%"
    elif from_junior and not to_junior:
        return "+10-20%"
    elif to_junior and not from_junior:
        return "-10-20%"
    elif from_senior and not to_senior:
        return "-5-15%"
    else:
        return "+/-5%"  # Lateral move


def _generate_transition_explanation(
    from_role: str,
    to_role: str,
    skill_overlap: float,
    industry_opp: float
) -> str:
    """Generate a human-readable explanation for the transition recommendation"""
    if skill_overlap >= 0.7 and industry_opp >= 0.6:
        return f"Strong fit: High skill overlap ({skill_overlap*100:.0f}%) and good industry demand."
    elif skill_overlap >= 0.7:
        return f"Skills transfer well ({skill_overlap*100:.0f}% overlap). Industry demand is moderate."
    elif industry_opp >= 0.7:
        return f"High industry demand. Focus on building {100-skill_overlap*100:.0f}% new skills needed."
    elif skill_overlap >= 0.4:
        return f"Achievable transition with some upskilling. {skill_overlap*100:.0f}% of your skills transfer."
    else:
        return f"Career pivot opportunity. Significant skill development needed but could be rewarding."


# ═══════════════════════════════════════════════════════════════════════════════
# TIER C CAREER INTELLIGENCE (Career Intelligence Matching - 2026-01-15)
# ═══════════════════════════════════════════════════════════════════════════════
# Generates career intelligence reasons for companies in Tier C
# (no direct job match, but relevant via industry/adjacency)
#
# Industry adjacency is determined using the ONTOLOGY's lookup_term API:
# 1. Same parent industry (siblings) = adjacent
# 2. Parent-child relationship = adjacent
# 3. Shared NAICS/NACE codes = adjacent
# 4. Semantic embedding fallback for novel terms
#
# Architecture (2026-01-15): Uses ontology.lookup_term() which:
# - Returns canonical, key, parent_key, synonyms, method, confidence
# - Falls back to semantic embedding search if exact match fails
# - NO HARDCODED MAPPINGS - all relationships from ontology data
# ═══════════════════════════════════════════════════════════════════════════════


def get_career_intelligence_reason(
    company_industry: Optional[str],
    target_industry: Optional[str],
    target_role: Optional[str] = None,
    company_data: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """
    Generate career intelligence reason for Tier C companies.

    CAREER INTELLIGENCE MATCHING (2026-01-15): This function explains WHY a company
    is worth exploring even without direct job matches. It feeds Tier C, not Tier A.

    Relevance reasons (priority order):
    1. Adjacent industry to user's target
    2. Has transferable roles (related to target_role)
    3. Growth signals (if available)
    4. Generic industry match

    Args:
        company_industry: Company's primary industry
        target_industry: User's target industry (from profile)
        target_role: User's target role (optional, for transferable role analysis)
        company_data: Optional full company data for growth signals

    Returns:
        Dict with:
        - reason: str - Human-readable reason for relevance
        - relevance_type: str - "adjacent_industry", "transferable_roles", "growth", "industry"
        - confidence: float - 0.0 to 1.0
        - details: Dict - Additional details based on relevance type

    Example:
        >>> get_career_intelligence_reason("Battery Technology", "EV Charging", "QA Engineer")
        {
            "reason": "Adjacent industry to EV Charging",
            "relevance_type": "adjacent_industry",
            "confidence": 0.8,
            "details": {"adjacent_to": "EV Charging", "relationship": "supplier/partner"}
        }
    """
    # Default response
    result = {
        "reason": "Interesting company in your space",
        "relevance_type": "general",
        "confidence": 0.3,
        "details": {}
    }

    if not company_industry:
        return result

    # Priority 1: Adjacent industry to user's target (using ontology)
    if target_industry:
        if is_industry_adjacent(target_industry, company_industry):
            relationship = _get_industry_relationship(target_industry, company_industry)
            result = {
                "reason": f"Adjacent to {target_industry}",
                "relevance_type": "adjacent_industry",
                "confidence": 0.8,
                "details": {
                    "adjacent_to": target_industry,
                    "company_industry": company_industry,
                    "relationship": relationship
                }
            }
            return result

    # Priority 2: Transferable roles (if target_role provided)
    if target_role:
        try:
            transitions = compute_career_transitions(target_role, company_industry)
            if transitions.get("top_transitions"):
                top = transitions["top_transitions"][0]
                if top.get("transition_score", 0) >= 0.5:
                    result = {
                        "reason": f"Has {top['role']} roles (related to {target_role})",
                        "relevance_type": "transferable_roles",
                        "confidence": top["transition_score"],
                        "details": {
                            "related_role": top["role"],
                            "skill_overlap": top.get("skill_overlap", 0),
                            "transition_difficulty": top.get("transition_difficulty", "unknown")
                        }
                    }
                    return result
        except (KeyError, TypeError, ValueError) as e:
            # TD1-2: Lookup is best-effort; suppress expected shape/parse failures.
            logger.debug(f"Career transitions lookup failed: {e}")

    # Priority 3: Growth signals (if company data provided)
    if company_data:
        # Check for growth indicators
        is_growing = (
            company_data.get("is_growing") or
            company_data.get("funding_round") in ["Series B", "Series C", "Series D"] or
            company_data.get("growth_rate", 0) > 20
        )
        if is_growing:
            funding = company_data.get("funding_round", "")
            growth_text = f" (recently raised {funding})" if funding else ""
            result = {
                "reason": f"Fast-growing, may open relevant roles soon{growth_text}",
                "relevance_type": "growth",
                "confidence": 0.6,
                "details": {
                    "growth_indicator": funding or "high growth rate",
                    "company_industry": company_industry
                }
            }
            return result

    # Priority 4: Direct industry match (partial string match)
    if target_industry:
        target_lower = target_industry.lower().strip()
        company_lower = company_industry.lower().strip()
        if target_lower in company_lower or company_lower in target_lower:
            result = {
                "reason": f"Company in {company_industry}",
                "relevance_type": "industry",
                "confidence": 0.5,
                "details": {"industry": company_industry}
            }
            return result

    # Fallback: Generic relevance
    if company_industry:
        result = {
            "reason": f"Interesting company in {company_industry}",
            "relevance_type": "general",
            "confidence": 0.3,
            "details": {"industry": company_industry}
        }

    return result


def _get_industry_relationship(target: str, company: str) -> str:
    """
    Get the relationship type between two industries using the ontology's lookup_term API.

    Uses ontology.lookup_term() which returns entry with parent_key for hierarchy.
    This is the PROPER way to query ontology - no custom parsing of taxonomy.

    Determines relationship based on:
    1. Parent-child relationship (subcategory)
    2. Sibling relationship (same parent)
    3. Shared NAICS sector (related sector)
    """
    try:
        ontology = _get_ontology()

        # Use ontology's lookup_term API - the proper way to query
        entry1 = ontology.lookup_term(target, ontology_type='industry')
        entry2 = ontology.lookup_term(company, ontology_type='industry')

        if not entry1 or not entry2:
            return "related sector"

        key1 = entry1.get('key')
        key2 = entry2.get('key')
        parent1 = entry1.get('parent_key')
        parent2 = entry2.get('parent_key')

        # Check parent-child relationship
        if parent2 == key1:
            return "subcategory"
        if parent1 == key2:
            return "parent sector"

        # Check sibling relationship (same parent)
        if parent1 and parent1 == parent2:
            # Get parent canonical name for display
            parent_entry = ontology.lookup_term(parent1, ontology_type='industry')
            parent_name = parent_entry.get('canonical', 'same sector') if parent_entry else 'same sector'
            return f"both in {parent_name}"

        # Check NAICS relationship via full taxonomy lookup (for NAICS codes)
        industry_taxonomy = ontology.get_industry_taxonomy()
        if industry_taxonomy:
            industries = industry_taxonomy.get('industries', {})
            full_entry1 = industries.get(key1, {})
            full_entry2 = industries.get(key2, {})

            naics1 = full_entry1.get('naics_codes', [])
            naics2 = full_entry2.get('naics_codes', [])

            if naics1 and naics2:
                # Same 2-digit NAICS = same sector
                prefix1 = str(naics1[0])[:2] if naics1 else ''
                prefix2 = str(naics2[0])[:2] if naics2 else ''
                if prefix1 == prefix2:
                    return "same NAICS sector"

        return "related sector"

    except (KeyError, TypeError, ValueError) as e:
        # TD1-2: Relationship lookup is best-effort; suppress expected shape/parse failures.
        logger.debug(f"Error getting industry relationship: {e}")
        return "related sector"


def is_industry_adjacent(industry1: str, industry2: str) -> bool:
    """
    Check if two industries are adjacent (related) using the ONTOLOGY.

    Uses ontology.lookup_term() API which is the SINGLE SOURCE OF TRUTH
    for industry lookups. Returns entry with parent_key for hierarchy.

    Adjacency is determined by:
    1. Direct match (same industry, case-insensitive)
    2. Parent-child relationship in taxonomy (via parent_key)
    3. Sibling relationship (same parent_key)
    4. Shared NAICS/NACE codes (first 2 digits = same sector)
    5. Semantic embedding fallback (for novel terms not in ontology)

    Args:
        industry1: First industry
        industry2: Second industry

    Returns:
        True if industries are adjacent
    """
    if not industry1 or not industry2:
        return False

    ind1_lower = industry1.lower().strip()
    ind2_lower = industry2.lower().strip()

    # 1. Direct match
    if ind1_lower == ind2_lower:
        return True

    # Partial match (one contains the other)
    if ind1_lower in ind2_lower or ind2_lower in ind1_lower:
        return True

    try:
        ontology = _get_ontology()

        # Use ontology's lookup_term API - the PROPER way to query
        # This handles: exact matches, synonyms, keywords, and semantic fallback
        entry1 = ontology.lookup_term(industry1, ontology_type='industry')
        entry2 = ontology.lookup_term(industry2, ontology_type='industry')

        if not entry1 or not entry2:
            # One or both industries not found even with semantic fallback
            logger.debug(f"Industry lookup failed: {industry1}={entry1 is not None}, {industry2}={entry2 is not None}")
            return False

        key1 = entry1.get('key')
        key2 = entry2.get('key')
        parent1 = entry1.get('parent_key')
        parent2 = entry2.get('parent_key')

        # 2. Same industry (resolved to same canonical)
        if key1 == key2:
            return True

        # 3. Parent-child relationship
        if parent2 == key1:  # entry2's parent is entry1
            return True
        if parent1 == key2:  # entry1's parent is entry2
            return True

        # 4. Sibling relationship (same parent)
        if parent1 and parent1 == parent2:
            return True

        # 5. Shared NAICS/NACE codes (first 2 digits = same sector)
        # Need to get full entry from taxonomy for NAICS codes
        industry_taxonomy = ontology.get_industry_taxonomy()
        if industry_taxonomy:
            industries = industry_taxonomy.get('industries', {})
            full_entry1 = industries.get(key1, {})
            full_entry2 = industries.get(key2, {})

            naics1 = set(full_entry1.get('naics_codes', []))
            naics2 = set(full_entry2.get('naics_codes', []))

            # Check if any NAICS codes share the same 2-digit prefix (same sector)
            for code1 in naics1:
                prefix1 = str(code1)[:2]
                for code2 in naics2:
                    prefix2 = str(code2)[:2]
                    if prefix1 == prefix2:
                        return True

        return False

    except (KeyError, TypeError, ValueError) as e:
        # TD1-2: Adjacency check is best-effort; suppress expected shape/parse failures.
        logger.debug(f"Error checking industry adjacency: {e}")
        return False
