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

PHASE 3 ENHANCEMENT (2025-12): Added ontology-powered bonuses:
- Employment-share bonus: Uses profession→industry weights from ontology
- Confidence-weighted synonym bonus: Weights search matches by normalization confidence
"""

from typing import Dict, Any, Optional, List
from datetime import datetime
import logging

from graph.nodes.search.config import MATCHING_THRESHOLDS
from graph.nodes.search.utils import safe_lower

logger = logging.getLogger(__name__)


# ============================================
# P0 ANCHOR FIX: REFINEMENT KEYWORD SCORING
# ============================================

# Stoplist for generic terms that shouldn't contribute to refinement bonus
REFINEMENT_STOPLIST = {
    "engineer", "engineering", "developer", "manager", "lead", "senior", "junior",
    "job", "jobs", "role", "roles", "position", "positions", "company", "companies",
    "work", "working", "looking", "hiring", "team", "opportunity", "remote", "hybrid"
}


# ============================================
# ONTOLOGY-POWERED SCORING HELPERS
# ============================================

def _get_ontology_cache():
    """Lazy import to avoid circular dependencies"""
    try:
        from core.ontology_cache import get_ontology_cache
        return get_ontology_cache()
    except Exception as e:
        logger.warning(f"Could not load ontology cache for scoring: {e}")
        return None


def _normalize_to_industry_key(industry_name: str) -> str:
    """
    Normalize an industry name to a canonical key format.

    Matches the key format used in ontology JSON files:
    "Professional, Scientific & Technical Services" → "professional_scientific_technical_services"
    "Finance & Insurance" → "finance_insurance"
    "Information" → "information"
    """
    if not industry_name:
        return ""
    # Remove special characters, convert to lowercase, replace spaces with underscores
    key = industry_name.lower()
    # Remove common punctuation
    for char in [",", "&", "/", "-", "."]:
        key = key.replace(char, " ")
    # Collapse multiple spaces and convert to underscores
    key = "_".join(key.split())
    return key


def _calculate_employment_share_bonus(
    company: Dict[str, Any],
    profile: Dict[str, Any],
    ontology_cache: Any
) -> float:
    """
    Calculate employment-share bonus based on profession→industry mapping.

    Uses real employment distribution data to boost companies in industries
    where the user's profession is commonly employed.

    Max bonus: 0.15 (significant but not dominant)

    FIXED (2025-12): Uses canonical key comparison instead of substring matching
    to prevent false positives (e.g., "IT" matching "Hospitality").

    Example: If user is "Mechanical Engineer" and company is in "Manufacturing":
    - Manufacturing has 35% employment share for Mech Eng → bonus = 0.35 * 0.15 = 0.0525
    - If company is in "Professional Services" (25% share) → bonus = 0.25 * 0.15 = 0.0375
    """
    if not ontology_cache:
        return 0.0

    # Get user's profession (current role)
    user_profession = profile.get("current_role") or profile.get("profession")
    if not user_profession:
        return 0.0

    # Get company's industry
    company_industry = company.get("industry", "")
    if not company_industry:
        return 0.0

    try:
        # Normalize profession to lookup key
        prof_lookup = ontology_cache.lookup_term(user_profession, "profession")
        if not prof_lookup:
            return 0.0

        prof_key = prof_lookup.get("key", "")
        if not prof_key:
            return 0.0

        # FIXED: Normalize company industry to canonical key via ontology lookup
        # This prevents false positives from substring matching
        company_ind_lookup = ontology_cache.lookup_term(company_industry, "industry")
        if company_ind_lookup:
            company_ind_key = company_ind_lookup.get("key", "")
        else:
            # Fallback: normalize directly if not found in ontology
            company_ind_key = _normalize_to_industry_key(company_industry)

        if not company_ind_key:
            return 0.0

        # Get profession→industry mappings
        mappings = ontology_cache.profession_to_industry.get("mappings", {})
        prof_mapping = mappings.get(prof_key)

        if not prof_mapping:
            return 0.0

        industry_distribution = prof_mapping.get("industry_distribution", {})

        # Check primary industries (higher weight)
        primary_industries = industry_distribution.get("primary_industries", [])
        for ind in primary_industries:
            ind_name = ind.get("industry", "")
            # FIXED: Use canonical key comparison instead of substring matching
            ind_key = _normalize_to_industry_key(ind_name)

            if ind_key and ind_key == company_ind_key:
                employment_share = ind.get("employment_share", 0.0)
                confidence = ind.get("confidence", 0.8)
                # Bonus = employment_share * confidence * max_bonus
                bonus = employment_share * confidence * 0.15
                logger.debug(f"Employment bonus for {prof_key} in {company_industry} (key={company_ind_key}): "
                           f"{bonus:.4f} (share={employment_share}, confidence={confidence})")
                return bonus

        # Check secondary industries (lower tier)
        secondary_industries = industry_distribution.get("secondary_industries", [])
        for ind in secondary_industries:
            ind_name = ind.get("industry", "")
            # FIXED: Use canonical key comparison instead of substring matching
            ind_key = _normalize_to_industry_key(ind_name)

            if ind_key and ind_key == company_ind_key:
                employment_share = ind.get("employment_share", 0.0)
                confidence = ind.get("confidence", 0.7)
                # Secondary industries get 80% of the bonus calculation
                bonus = employment_share * confidence * 0.15 * 0.8
                logger.debug(f"Employment bonus (secondary) for {prof_key} in {company_industry} (key={company_ind_key}): "
                           f"{bonus:.4f}")
                return bonus

    except Exception as e:
        logger.warning(f"Error calculating employment share bonus: {e}")

    return 0.0


def _calculate_confidence_weighted_bonus(
    company: Dict[str, Any],
    profile: Dict[str, Any],
    normalization_metadata: Optional[Dict[str, Any]] = None
) -> float:
    """
    Calculate bonus based on normalization confidence.

    When a search term was normalized with high confidence, matches
    against that term should score higher than ambiguous normalizations.

    Max bonus: 0.08

    This rewards:
    - Exact ontology matches (confidence 0.95) → higher bonus
    - Fuzzy/LLM matches (confidence 0.70) → lower bonus
    """
    if not normalization_metadata:
        return 0.0

    field_results = normalization_metadata.get("field_results", {})
    if not field_results:
        return 0.0

    total_bonus = 0.0
    matched_fields = 0

    # Check industry match confidence
    industry_result = field_results.get("target_industry", {})
    if industry_result.get("success"):
        confidence = industry_result.get("confidence", 0.5)
        canonical = industry_result.get("canonical", "")
        company_industry = safe_lower(company.get("industry", ""))

        if canonical and safe_lower(canonical) in company_industry:
            # High confidence matches get full bonus, low confidence get partial
            field_bonus = confidence * 0.04  # Max 0.04 per field
            total_bonus += field_bonus
            matched_fields += 1

    # Check location match confidence
    location_result = field_results.get("location", {})
    if location_result.get("success"):
        confidence = location_result.get("confidence", 0.5)
        canonical = location_result.get("canonical", "")
        company_location = safe_lower(company.get("location", ""))

        if canonical and safe_lower(canonical) in company_location:
            field_bonus = confidence * 0.04  # Max 0.04 per field
            total_bonus += field_bonus
            matched_fields += 1

    # Cap total bonus at 0.08
    return min(0.08, total_bonus)


# ============================================
# KEY-BASED SCORING (TIER 1 - PRIMARY)
# ============================================

def _calculate_key_based_bonus(
    company: Dict[str, Any],
    normalized_keys: Optional[Dict[str, Any]] = None,
    constraint_modifiers: Optional[Dict[str, str]] = None,
    constraint_strength: Optional[Dict[str, Dict]] = None  # NEW: Layer-aware constraints
) -> Dict[str, float]:
    """
    Calculate bonus based on normalized key matches.

    TIER 1 (PRIMARY) - Key-based signals are prioritized over text matching.
    These use exact key comparisons for precise matching.

    Priority-ordered bonuses (max 0.62 total base with industry, +0.31 prefer boosts):
    - industry_key match:      +0.20 base (+0.10 prefer boost = 0.30 max) [NEW - when PREFER]
    - location_key match:      +0.12 base (+0.06 prefer boost = 0.18 max)
    - career_level_key match:  +0.10 base (+0.05 prefer boost = 0.15 max)
    - profession_keys overlap: +0.08 base (+0.04 prefer boost = 0.12 max)
    - language_keys overlap:   +0.06 base (+0.03 prefer boost = 0.09 max)
    - skill_ids overlap:       +0.06 base (+0.03 prefer boost = 0.09 max)

    NEW: Uses constraint_strength {strength, layer, value} for layer-aware PREFER handling.
    Industry PREFER bonus is critical - when industry is not hard-filtered, we need to
    rank by industry match in scoring.

    P0.5: When constraint_modifiers indicates "prefer" for a field, apply extra
    ranking boost (~50%) when that field matches. This ensures user preferences
    like "prefer backend engineers" or "Boston preferred" rank higher.

    Args:
        company: Company data with key columns
        normalized_keys: Normalized keys from extraction (location, career_level, profession, language, skills)
        constraint_modifiers: Dict mapping field names to "must" or "prefer" strictness (legacy)
        constraint_strength: Dict mapping field names to {strength, layer, value} (new layer-aware)

    Returns:
        Dict with individual bonuses, prefer boosts, and total
    """
    bonuses = {
        "industry_key_bonus": 0.0,  # NEW: Industry bonus when PREFER
        "location_key_bonus": 0.0,
        "career_level_key_bonus": 0.0,
        "profession_keys_bonus": 0.0,
        "language_keys_bonus": 0.0,
        "skill_ids_bonus": 0.0,
        # Track prefer boosts separately for transparency
        "industry_prefer_boost": 0.0,  # NEW
        "location_prefer_boost": 0.0,
        "career_level_prefer_boost": 0.0,
        "profession_prefer_boost": 0.0,
        "language_prefer_boost": 0.0,
        "skills_prefer_boost": 0.0,
        "total": 0.0,
        "prefer_boost_total": 0.0
    }

    if not normalized_keys:
        return bonuses

    # P0.5: Get constraint modifiers (default to empty dict)
    modifiers = constraint_modifiers or {}
    cs = constraint_strength or {}

    # Helper to check if a field is PREFER (works with both old and new systems)
    def is_prefer(field: str) -> bool:
        # New system: constraint_strength[field].strength == "PREFER"
        if cs.get(field, {}).get("strength") == "PREFER":
            return True
        # Also check with "target_" prefix for industry
        if cs.get(f"target_{field}", {}).get("strength") == "PREFER":
            return True
        # Legacy fallback: constraint_modifiers[field] == "prefer"
        return modifiers.get(field) == "prefer"

    # NEW: Industry match (+0.20 base, +0.10 prefer boost)
    # CRITICAL: When industry is PREFER (not hard-filtered), we MUST rank by industry match
    ind_constraint = cs.get("target_industry", {}) or cs.get("industry", {})
    industry_key = normalized_keys.get("target_industry")
    if ind_constraint.get("strength") == "PREFER" and industry_key:
        # Industry is PREFER → not hard-filtered, so we need to score it
        if company.get("industry_key") == industry_key:
            bonuses["industry_key_bonus"] = 0.20  # Strong match bonus
            bonuses["industry_prefer_boost"] = 0.10  # Extra PREFER boost
            logger.debug(f"Key bonus: industry_key PREFER match ({industry_key}) +0.30 total")

    # 1. Location match (+0.12 base, +0.06 prefer boost)
    location_key = normalized_keys.get("location")
    if location_key and company.get("location_key") == location_key:
        bonuses["location_key_bonus"] = 0.12
        logger.debug(f"Key bonus: location_key match ({location_key}) +0.12")
        # Apply prefer boost if user expressed preference
        if is_prefer("location"):
            bonuses["location_prefer_boost"] = 0.06
            logger.debug(f"PREFER BOOST: location +0.06 (total 0.18)")

    # 2. Career level match (+0.10 base, +0.05 prefer boost)
    career_level = normalized_keys.get("career_level")
    if career_level and company.get("career_level_key") == career_level:
        bonuses["career_level_key_bonus"] = 0.10
        logger.debug(f"Key bonus: career_level_key match ({career_level}) +0.10")
        # P0.5: Apply prefer boost
        if modifiers.get("career_level") == "prefer":
            bonuses["career_level_prefer_boost"] = 0.05
            logger.debug(f"P0.5 PREFER BOOST: career_level +0.05 (total 0.15)")

    # 3. Profession overlap (+0.08 base, +0.04 prefer boost)
    prof_keys = normalized_keys.get("profession")
    if prof_keys:
        if isinstance(prof_keys, str):
            prof_keys = [prof_keys]
        company_profs = company.get("profession_keys") or []
        if company_profs and any(p in company_profs for p in prof_keys):
            bonuses["profession_keys_bonus"] = 0.08
            logger.debug(f"Key bonus: profession_keys overlap ({prof_keys} ∩ {company_profs}) +0.08")
            # P0.5: Apply prefer boost (target_role maps to profession)
            if modifiers.get("target_role") == "prefer":
                bonuses["profession_prefer_boost"] = 0.04
                logger.debug(f"P0.5 PREFER BOOST: profession +0.04 (total 0.12)")

    # 4. Language overlap (+0.06 base, +0.03 prefer boost)
    lang_keys = normalized_keys.get("language")
    if lang_keys:
        if isinstance(lang_keys, str):
            lang_keys = [lang_keys]
        company_langs = company.get("language_keys") or []
        if company_langs and any(l in company_langs for l in lang_keys):
            bonuses["language_keys_bonus"] = 0.06
            logger.debug(f"Key bonus: language_keys overlap ({lang_keys} ∩ {company_langs}) +0.06")
            # P0.5: Apply prefer boost (working_language maps to language)
            if modifiers.get("working_language") == "prefer":
                bonuses["language_prefer_boost"] = 0.03
                logger.debug(f"P0.5 PREFER BOOST: language +0.03 (total 0.09)")

    # 5. Skills overlap (+0.06 base, +0.03 prefer boost)
    skill_ids = normalized_keys.get("skills")
    if skill_ids:
        if isinstance(skill_ids, str):
            skill_ids = [skill_ids]
        company_skills = company.get("skill_ids") or []
        if company_skills and any(s in company_skills for s in skill_ids):
            bonuses["skill_ids_bonus"] = 0.06
            logger.debug(f"Key bonus: skill_ids overlap ({skill_ids} ∩ {company_skills}) +0.06")
            # P0.5: Apply prefer boost
            if modifiers.get("skills") == "prefer":
                bonuses["skills_prefer_boost"] = 0.03
                logger.debug(f"P0.5 PREFER BOOST: skills +0.03 (total 0.09)")

    # Calculate prefer boost total
    bonuses["prefer_boost_total"] = (
        bonuses["industry_prefer_boost"] +  # NEW
        bonuses["location_prefer_boost"] +
        bonuses["career_level_prefer_boost"] +
        bonuses["profession_prefer_boost"] +
        bonuses["language_prefer_boost"] +
        bonuses["skills_prefer_boost"]
    )

    # Calculate total (base bonuses + prefer boosts)
    bonuses["total"] = (
        bonuses["industry_key_bonus"] +  # NEW
        bonuses["location_key_bonus"] +
        bonuses["career_level_key_bonus"] +
        bonuses["profession_keys_bonus"] +
        bonuses["language_keys_bonus"] +
        bonuses["skill_ids_bonus"] +
        bonuses["prefer_boost_total"]
    )

    return bonuses


# ============================================
# SIMPLE SCORING SYSTEM
# ============================================

def calculate_simple_score(
    company: Dict[str, Any],
    profile: Dict[str, Any],
    thread_id: str,
    normalization_metadata: Optional[Dict[str, Any]] = None,
    normalized_keys: Optional[Dict[str, Any]] = None,
    constraint_modifiers: Optional[Dict[str, str]] = None,
    refinement_keywords: Optional[List[str]] = None,
    constraint_strength: Optional[Dict[str, Dict]] = None  # NEW: Layer-aware constraints
) -> Dict[str, Any]:
    """
    Calculate company match score based on REAL data fields.

    TIER 1 - KEY-BASED BONUSES (PRIMARY, max 0.62 base + 0.31 prefer boosts):
    - industry_key match:      +0.20 base (+0.10 prefer boost) [NEW - when PREFER]
    - location_key match:      +0.12 base (+0.06 prefer boost)
    - career_level_key match:  +0.10 base (+0.05 prefer boost)
    - profession_keys overlap: +0.08 base (+0.04 prefer boost)
    - language_keys overlap:   +0.06 base (+0.03 prefer boost)
    - skill_ids overlap:       +0.06 base (+0.03 prefer boost)

    TIER 2 - TEXT/LEGACY SCORING (SECONDARY, max 1.03):
    - Industry match: +0.25
    - Location match: +0.15
    - Tech stack overlap: +0.15
    - Review scores: +0.10
    - Work environment match: +0.10
    - Company maturity: +0.05
    - Base score: 0.20

    ONTOLOGY BONUSES:
    - Employment share bonus: +0.15 max (profession→industry weights)
    - Confidence weighted bonus: +0.08 max (normalization quality)

    NEW: Uses constraint_strength {strength, layer, value} for layer-aware PREFER handling.
    Industry PREFER bonus is critical when industry is not hard-filtered.

    P0.5: When constraint_modifiers contains "prefer" for a field, apply
    extra ranking boosts to companies that match those preferences.

    Args:
        company: Company data dict
        profile: User profile dict
        thread_id: Thread ID for logging
        normalization_metadata: Metadata about normalization confidence
        normalized_keys: Normalized keys from extraction (location, career_level, profession, language, skills)
        constraint_modifiers: Dict mapping field names to "must" or "prefer" strictness (legacy)
        constraint_strength: Dict mapping field names to {strength, layer, value} (new layer-aware)

    Returns dict with overall_score, dimension_scores, match_quality, explanation
    """
    score = 0.20  # Base score
    score_breakdown = {}
    ontology_bonuses = {}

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

    # ============================================
    # PHASE 3: ONTOLOGY-POWERED BONUSES
    # ============================================

    # 7. Employment share bonus (+0.15 max)
    # Uses profession→industry weights from ontology to boost companies
    # in industries where user's profession is commonly employed
    ontology_cache = _get_ontology_cache()
    employment_bonus = _calculate_employment_share_bonus(company, profile, ontology_cache)
    score += employment_bonus
    ontology_bonuses["employment_share_bonus"] = employment_bonus

    # 8. Confidence weighted bonus (+0.08 max)
    # Rewards high-confidence normalization matches over ambiguous ones
    confidence_bonus = _calculate_confidence_weighted_bonus(company, profile, normalization_metadata)
    score += confidence_bonus
    ontology_bonuses["confidence_bonus"] = confidence_bonus

    # ============================================
    # TIER 1: KEY-BASED BONUSES (PRIMARY)
    # ============================================
    # These use exact key matches and are prioritized over text matching
    # Pass constraint_strength for layer-aware PREFER handling (industry bonus)
    # Also pass legacy constraint_modifiers for backward compatibility
    key_match_bonuses = _calculate_key_based_bonus(
        company, normalized_keys, constraint_modifiers, constraint_strength
    )
    score += key_match_bonuses["total"]

    # ============================================
    # P0 ANCHOR FIX: REFINEMENT KEYWORD BONUS
    # ============================================
    # Boost companies that match user's refinement keywords (rejected industry terms like "python")
    refinement_bonus = 0.0
    if refinement_keywords:
        # Filter out stoplist words and short tokens
        valid_keywords = [
            kw for kw in refinement_keywords
            if len(kw) >= 3 and kw.lower() not in REFINEMENT_STOPLIST
        ]

        if valid_keywords:
            company_text = f"{company.get('description', '')} {' '.join(company.get('tech_stack', []) or [])} {' '.join(company.get('skills', []) or [])}".lower()
            keyword_matches = sum(1 for kw in valid_keywords if kw.lower() in company_text)
            if keyword_matches > 0:
                refinement_bonus = min(0.15, keyword_matches * 0.05)  # Cap at 0.15
                score += refinement_bonus
                logger.debug(f"[{thread_id}] Refinement keyword bonus: +{refinement_bonus:.2f} for {keyword_matches} matches ({valid_keywords})")
        score_breakdown["refinement_keyword_bonus"] = refinement_bonus

    # Cap at 1.0
    overall_score = min(1.0, max(0.0, score))

    # Determine match quality
    match_quality = determine_match_quality(overall_score)

    # Generate explanation (include all bonuses)
    all_scores = {**score_breakdown, **ontology_bonuses, **{k: v for k, v in key_match_bonuses.items() if k != "total"}}
    explanation = generate_score_explanation(all_scores, overall_score)

    # Return compatible structure
    return {
        "overall_score": overall_score,
        "dimension_scores": score_breakdown,
        "ontology_bonuses": ontology_bonuses,
        "key_match_bonuses": key_match_bonuses,  # Tier 1 key-based bonuses
        "active_dimensions": len([s for s in score_breakdown.values() if s > 0]),
        "ontology_bonus_total": employment_bonus + confidence_bonus,
        "key_bonus_total": key_match_bonuses["total"],  # Total key bonus (base + prefer)
        "prefer_boost_total": key_match_bonuses.get("prefer_boost_total", 0.0),  # P0.5: Prefer boosts
        "multi_dimension_bonus": 0.0,  # Deprecated
        "profile_alignment_bonus": 0.0,  # Deprecated
        "match_quality": match_quality,
        "explanation": explanation,
        "scoring_metadata": {
            "thread_id": thread_id,
            "timestamp": datetime.now().isoformat(),
            "scoring_version": "simple_v4_prefer",  # P0.5: Updated with prefer boosts
            "base_score": 0.20,
            "ontology_enabled": True,
            "key_scoring_enabled": True,
            "prefer_boost_enabled": bool(constraint_modifiers)  # P0.5: Track if prefer active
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
