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

from graph.components.search.config import MATCHING_THRESHOLDS
from graph.components.search.utils import (
    safe_lower,
    calculate_semantic_similarity_batch,
    build_semantic_query,
    SEMANTIC_SIMILARITY_WEIGHT,
)
from core.field_coverage import DYNAMIC_FIELDS, get_boost_weight
from services.enrichment.explainability_service import get_explainability_engine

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
# SPARSE FIELD SCORING (DYNAMIC_FIELDS)
# Uses get_boost_weight() from field_coverage for data-aware boosting
# ============================================

def _calculate_sparse_field_bonuses(
    company: Dict[str, Any],
    profile: Dict[str, Any],
    normalized_keys: Optional[Dict[str, Any]] = None,
    explicit_fields: Optional[Dict[str, bool]] = None
) -> Dict[str, float]:
    """
    Calculate bonuses for sparse/dynamic fields using data-aware boost weights.

    For fields in DYNAMIC_FIELDS (work_env_type, visa_sponsorship, tech_stack):
    - If company has matching value, apply boost from get_boost_weight()
    - Higher boost for explicitly mentioned sparse fields (0.25 max)
    - This ensures "remote" or "visa" queries prioritize matching companies

    Args:
        company: Company data dict
        profile: User profile dict
        normalized_keys: Normalized keys from extraction
        explicit_fields: Dict mapping field names to True/False (was it explicit this turn)

    Returns:
        Dict with individual field bonuses and total
    """
    bonuses = {
        "work_env_type_boost": 0.0,
        "visa_sponsorship_boost": 0.0,
        "tech_stack_boost": 0.0,
        "sparse_field_total": 0.0
    }

    explicit = explicit_fields or {}
    norm_keys = normalized_keys or {}

    # ═══════════════════════════════════════════════════════════════
    # 1. Work Environment Type (remote/hybrid/onsite)
    # ═══════════════════════════════════════════════════════════════
    company_work_env = safe_lower(company.get("work_env_type", ""))
    user_work_pref = safe_lower(
        profile.get("work_preference", "") or
        profile.get("preferred_work_env", "") or
        norm_keys.get("work_env_type", "") or
        norm_keys.get("work_preference", "")
    )

    if company_work_env and user_work_pref:
        # Check for match (exact or partial like "remote" in "remote-first")
        if user_work_pref in company_work_env or company_work_env in user_work_pref:
            is_explicit = explicit.get("work_env_type") or explicit.get("work_preference", False)
            boost = get_boost_weight("work_env_type", is_explicit=is_explicit)
            bonuses["work_env_type_boost"] = boost
            logger.info(f"Applied sparse field boost: work_env_type +{boost:.2f} (explicit={is_explicit}, match='{user_work_pref}' in '{company_work_env}')")

    # ═══════════════════════════════════════════════════════════════
    # 2. Visa Sponsorship
    # ═══════════════════════════════════════════════════════════════
    company_visa = company.get("visa_sponsorship")
    user_needs_visa = (
        profile.get("needs_visa_sponsorship") or
        profile.get("visa_required") or
        norm_keys.get("visa_sponsorship") or
        norm_keys.get("needs_visa")
    )

    # Normalize to boolean/truthy check
    if user_needs_visa:
        # User wants visa sponsorship - boost companies that offer it
        if company_visa and str(company_visa).lower() in ("true", "yes", "1", "available"):
            is_explicit = explicit.get("visa_sponsorship") or explicit.get("needs_visa", False)
            boost = get_boost_weight("visa_sponsorship", is_explicit=is_explicit)
            bonuses["visa_sponsorship_boost"] = boost
            logger.info(f"Applied sparse field boost: visa_sponsorship +{boost:.2f} (explicit={is_explicit})")

    # ═══════════════════════════════════════════════════════════════
    # 3. Tech Stack
    # ═══════════════════════════════════════════════════════════════
    company_tech = company.get("tech_stack", [])
    if isinstance(company_tech, str):
        company_tech = [t.strip().lower() for t in company_tech.split(",") if t.strip()]
    elif isinstance(company_tech, list):
        company_tech = [safe_lower(t) for t in company_tech]
    else:
        company_tech = []

    user_tech = norm_keys.get("tech_stack") or profile.get("skills", "")
    if isinstance(user_tech, str):
        user_tech = [t.strip().lower() for t in user_tech.split(",") if t.strip()]
    elif isinstance(user_tech, list):
        user_tech = [safe_lower(t) for t in user_tech]
    else:
        user_tech = []

    if company_tech and user_tech:
        # Check for tech stack overlap
        overlap = set(company_tech) & set(user_tech)
        if overlap:
            is_explicit = explicit.get("tech_stack") or explicit.get("skills", False)
            boost = get_boost_weight("tech_stack", is_explicit=is_explicit)
            bonuses["tech_stack_boost"] = boost
            logger.info(f"Applied sparse field boost: tech_stack +{boost:.2f} (explicit={is_explicit}, overlap={list(overlap)[:3]})")

    # Calculate total
    bonuses["sparse_field_total"] = (
        bonuses["work_env_type_boost"] +
        bonuses["visa_sponsorship_boost"] +
        bonuses["tech_stack_boost"]
    )

    return bonuses


# ============================================
# MATCH PROVENANCE SYSTEM
# Determines if a match was via structured field or text search
# ============================================

# Provenance bonus constants
# - "field": Exact structured field match (full credit)
# - "text": Found via text search - uses field-weighted scoring for industry,
#           fallback to 0.5 for location/career (rarely happens, they're hard-filtered)
# - None: Field not queried (no bonus)
PROVENANCE_BONUS = {
    "field": 1.0,   # 100% of base bonus - exact structured match
    "text": 0.5,    # Fallback for non-industry fields (location/career are hard-filtered)
    None: 0.0       # Not queried
}

# ============================================
# FIELD-WEIGHTED TEXT SCORING (2024-12-31)
# Industry best practice: weight matches by where term appears
# Based on Elasticsearch field boosting patterns
# ============================================
TEXT_MATCH_WEIGHTS = {
    "name": 1.0,           # Term in company name → 100% (e.g., "AI Labs Inc")
    "industries": 0.8,     # Term in industries array → 80% (e.g., industries: ["AI"])
    "description_producer": 0.6,  # Description + producer signals → 60%
    "description_only": 0.3,      # Description mention only → 30%
}

# Producer signals indicate company BUILDS/CREATES the technology
PRODUCER_SIGNALS = {
    "develops", "develops", "builds", "creates", "manufactures",
    "produces", "pioneers", "specializes in", "leading provider",
    "maker of", "invents", "engineers", "designs", "innovates"
}

# User signals indicate company USES the technology
USER_SIGNALS = {
    "uses", "utilizes", "leverages", "integrates", "adopts",
    "deploys", "implements", "powered by", "runs on", "built on"
}


def get_field_weighted_text_score(
    company: Dict[str, Any],
    query_term: str
) -> float:
    """
    Calculate field-weighted text match score based on WHERE the term appears.

    Industry best practice (Elasticsearch, BM25F):
    - Different fields have different relevance weights
    - Matches in 'name' are more relevant than 'description'
    - Producer signals ("develops AI") > User signals ("uses AI")

    Args:
        company: Company dict with name, industries, description
        query_term: The search term (e.g., "ai", "artificial intelligence")

    Returns:
        Float 0.0-1.0 representing match quality (multiplier for base bonus)
    """
    if not query_term:
        return 0.0

    term_lower = query_term.lower()
    name = (company.get("name") or "").lower()
    industries = company.get("industries") or []
    if isinstance(industries, str):
        industries = [industries]
    industries_lower = " ".join((i or "").lower() for i in industries)
    description = (company.get("description") or "").lower()

    # Check 1: Term in company name (highest relevance)
    if term_lower in name:
        logger.debug(f"Field-weighted: '{query_term}' found in name '{company.get('name')}' → 1.0")
        return TEXT_MATCH_WEIGHTS["name"]

    # Check 2: Term in industries array
    if term_lower in industries_lower:
        logger.debug(f"Field-weighted: '{query_term}' found in industries {industries} → 0.8")
        return TEXT_MATCH_WEIGHTS["industries"]

    # Check 3: Term in description - check for producer vs user signals
    if term_lower in description:
        # Count producer vs user signals
        producer_count = sum(1 for sig in PRODUCER_SIGNALS if sig in description)
        user_count = sum(1 for sig in USER_SIGNALS if sig in description)

        if producer_count > user_count:
            logger.debug(f"Field-weighted: '{query_term}' in description with producer signals → 0.6")
            return TEXT_MATCH_WEIGHTS["description_producer"]
        else:
            logger.debug(f"Field-weighted: '{query_term}' in description only → 0.3")
            return TEXT_MATCH_WEIGHTS["description_only"]

    # No match found (shouldn't happen if company was retrieved via text search)
    return 0.0


def get_match_provenance(
    company_value: Optional[str],
    query_value: Optional[str]
) -> Optional[str]:
    """
    Determine how a company matched a query criterion.

    Logic:
    - If query didn't ask for this field → None (no bonus)
    - If company's field exactly matches query → "field" (full bonus)
    - If company is in results but field doesn't match → "text" (partial bonus)
      (The company was found via text search for this criterion)

    Args:
        company_value: Company's structured field value (e.g., industry_key)
        query_value: Normalized query value (e.g., target_industry)

    Returns:
        "field", "text", or None
    """
    # Field not queried → no provenance
    if query_value is None:
        return None

    # Normalize for comparison
    company_val = safe_lower(company_value) if company_value else None
    query_val = safe_lower(query_value) if query_value else None

    # Exact match → field provenance (full bonus)
    if company_val and company_val == query_val:
        return "field"

    # Company is in results but field doesn't match → text provenance
    # (It was found via text search for this criterion)
    return "text"


# ============================================
# KEY-BASED SCORING (TIER 1 - PRIMARY)
# SIMPLIFIED (2024-12-30): Uses explicit_fields instead of constraint_strength
# ENHANCED (2024-12-31): Uses match provenance for field vs text bonuses
# ============================================

def _calculate_key_based_bonus(
    company: Dict[str, Any],
    normalized_keys: Optional[Dict[str, Any]] = None,
    explicit_fields: Optional[Dict[str, bool]] = None,  # Replaces constraint_strength
    constraint_modifiers: Optional[Dict[str, str]] = None,  # Legacy support
    raw_user_term: Optional[str] = None  # For field-weighted text scoring
) -> Dict[str, float]:
    """
    Calculate bonus based on normalized key matches and explicit mentions.

    SIMPLIFIED (2024-12-30): Uses explicit_fields instead of constraint_strength.
    ENHANCED (2024-12-31): Uses MATCH PROVENANCE for field vs text bonuses.

    Match Provenance System:
    - "field" match: Company's structured field matches query → full bonus
    - "text" match: Company found via text search, field missing/wrong → 50% bonus
    - None: Field not queried → no bonus

    This ensures companies found via text search (like ElevenLabs for "AI")
    get partial credit even without matching structured metadata.

    Base bonuses (with provenance multiplier):
    - industry:     +0.20 base × provenance (field=1.0, text=0.5) + explicit boost
    - location:     +0.12 base × provenance (field=1.0, text=0.5) + explicit boost
    - career_level: +0.10 base × provenance (field=1.0, text=0.5) + explicit boost
    - profession:   +0.08 base (overlap check, no provenance)
    - language:     +0.06 base (overlap check, no provenance)
    - skills:       +0.06 base (overlap check, no provenance)

    Args:
        company: Company data with key columns
        normalized_keys: Normalized keys from extraction
        explicit_fields: Dict mapping field names to True/False (was it explicit this turn)
        constraint_modifiers: Legacy dict for "must"/"prefer" - kept for backward compat

    Returns:
        Dict with individual bonuses, explicit boosts, provenance info, and total
    """
    bonuses = {
        "industry_key_bonus": 0.0,
        "location_key_bonus": 0.0,
        "career_level_key_bonus": 0.0,
        "profession_keys_bonus": 0.0,
        "language_keys_bonus": 0.0,
        "skill_ids_bonus": 0.0,
        # Track explicit boosts separately for transparency
        "industry_explicit_boost": 0.0,
        "location_explicit_boost": 0.0,
        "career_level_explicit_boost": 0.0,
        "profession_explicit_boost": 0.0,
        "language_explicit_boost": 0.0,
        "skills_explicit_boost": 0.0,
        # Track match provenance for debugging
        "industry_provenance": None,
        "location_provenance": None,
        "career_level_provenance": None,
        "total": 0.0,
        "explicit_boost_total": 0.0
    }

    if not normalized_keys:
        return bonuses

    # Get explicit fields (default to empty dict)
    explicit = explicit_fields or {}
    modifiers = constraint_modifiers or {}

    # Helper to check if a field was explicit
    def is_explicit(field: str) -> bool:
        if explicit.get(field):
            return True
        # Also check with "target_" prefix
        if explicit.get(f"target_{field}"):
            return True
        return False

    # ═══════════════════════════════════════════════════════════════
    # 1. Industry match (+0.20 base × provenance multiplier)
    # Uses MATCH PROVENANCE: field match = full bonus
    # ENHANCED (2024-12-31): text matches use FIELD-WEIGHTED scoring
    # - Name match: 100%, Industries array: 80%, Desc+producer: 60%, Desc only: 30%
    # ═══════════════════════════════════════════════════════════════
    industry_key = normalized_keys.get("target_industry")
    industry_provenance = get_match_provenance(
        company.get("industry_key"),
        industry_key
    )
    bonuses["industry_provenance"] = industry_provenance

    if industry_provenance:
        base_bonus = 0.20

        if industry_provenance == "field":
            # Exact structured match → full bonus
            provenance_mult = 1.0
        else:
            # Text match → use field-weighted scoring for quality differentiation
            # Try raw_user_term first, fall back to industry_key-derived terms
            search_terms = []
            if raw_user_term:
                search_terms.append(raw_user_term)
            if industry_key:
                # Also try the normalized key (e.g., "artificial_intelligence" → "ai")
                search_terms.append(industry_key.replace("_", " "))
                # Common abbreviations
                if "artificial_intelligence" in industry_key:
                    search_terms.extend(["ai", "artificial intelligence", "machine learning"])

            # Get best field-weighted score across all terms
            provenance_mult = 0.0
            for term in search_terms:
                score = get_field_weighted_text_score(company, term)
                if score > provenance_mult:
                    provenance_mult = score
                    bonuses["industry_text_match_term"] = term

            # Fallback to default text bonus if no weighted match found
            if provenance_mult == 0.0:
                provenance_mult = PROVENANCE_BONUS.get("text", 0.5)

        bonuses["industry_text_weight"] = provenance_mult
        bonuses["industry_key_bonus"] = base_bonus * provenance_mult
        logger.debug(
            f"Key bonus: industry {industry_provenance} match "
            f"(query={industry_key}, company={company.get('industry_key')}) "
            f"weight={provenance_mult:.2f} → +{bonuses['industry_key_bonus']:.2f}"
        )
        if is_explicit("target_industry") or is_explicit("industry"):
            # Explicit boost is also scaled by provenance
            bonuses["industry_explicit_boost"] = 0.10 * provenance_mult
            logger.debug(
                f"EXPLICIT BOOST: industry +{bonuses['industry_explicit_boost']:.2f} "
                f"(total {bonuses['industry_key_bonus'] + bonuses['industry_explicit_boost']:.2f})"
            )

    # ═══════════════════════════════════════════════════════════════
    # 2. Location match (+0.12 base × provenance multiplier)
    # Location is typically hard-filtered, so most matches are "field"
    # But provenance still applies for consistency
    # ═══════════════════════════════════════════════════════════════
    location_key = normalized_keys.get("location")
    location_provenance = get_match_provenance(
        company.get("location_key"),
        location_key
    )
    bonuses["location_provenance"] = location_provenance

    if location_provenance:
        base_bonus = 0.12
        provenance_mult = PROVENANCE_BONUS.get(location_provenance, 0.0)
        bonuses["location_key_bonus"] = base_bonus * provenance_mult
        logger.debug(
            f"Key bonus: location {location_provenance} match "
            f"(query={location_key}, company={company.get('location_key')}) "
            f"+{bonuses['location_key_bonus']:.2f}"
        )
        if is_explicit("location"):
            bonuses["location_explicit_boost"] = 0.06 * provenance_mult
            logger.debug(
                f"EXPLICIT BOOST: location +{bonuses['location_explicit_boost']:.2f} "
                f"(total {bonuses['location_key_bonus'] + bonuses['location_explicit_boost']:.2f})"
            )

    # ═══════════════════════════════════════════════════════════════
    # 3. Career level match (+0.10 base × provenance multiplier)
    # ═══════════════════════════════════════════════════════════════
    career_level = normalized_keys.get("career_level")
    career_provenance = get_match_provenance(
        company.get("career_level_key"),
        career_level
    )
    bonuses["career_level_provenance"] = career_provenance

    if career_provenance:
        base_bonus = 0.10
        provenance_mult = PROVENANCE_BONUS.get(career_provenance, 0.0)
        bonuses["career_level_key_bonus"] = base_bonus * provenance_mult
        logger.debug(
            f"Key bonus: career_level {career_provenance} match "
            f"(query={career_level}, company={company.get('career_level_key')}) "
            f"+{bonuses['career_level_key_bonus']:.2f}"
        )
        if is_explicit("career_level"):
            bonuses["career_level_explicit_boost"] = 0.05 * provenance_mult
            logger.debug(
                f"EXPLICIT BOOST: career_level +{bonuses['career_level_explicit_boost']:.2f} "
                f"(total {bonuses['career_level_key_bonus'] + bonuses['career_level_explicit_boost']:.2f})"
            )

    # ═══════════════════════════════════════════════════════════════
    # 4. Profession overlap (+0.08 base, +0.04 explicit boost)
    # ═══════════════════════════════════════════════════════════════
    prof_keys = normalized_keys.get("profession")
    if prof_keys:
        if isinstance(prof_keys, str):
            prof_keys = [prof_keys]
        company_profs = company.get("profession_keys") or []
        if company_profs and any(p in company_profs for p in prof_keys):
            bonuses["profession_keys_bonus"] = 0.08
            logger.debug(f"Key bonus: profession_keys overlap ({prof_keys} ∩ {company_profs}) +0.08")
            if is_explicit("target_role") or is_explicit("profession"):
                bonuses["profession_explicit_boost"] = 0.04
                logger.debug(f"EXPLICIT BOOST: profession +0.04 (total 0.12)")

    # ═══════════════════════════════════════════════════════════════
    # 5. Language overlap (+0.06 base, +0.03 explicit boost)
    # ═══════════════════════════════════════════════════════════════
    lang_keys = normalized_keys.get("language") or normalized_keys.get("working_language")
    if lang_keys:
        if isinstance(lang_keys, str):
            lang_keys = [lang_keys]
        company_langs = company.get("language_keys") or company.get("working_languages") or []
        if company_langs and any(l in company_langs for l in lang_keys):
            bonuses["language_keys_bonus"] = 0.06
            logger.debug(f"Key bonus: language_keys overlap ({lang_keys} ∩ {company_langs}) +0.06")
            if is_explicit("working_language") or is_explicit("language"):
                bonuses["language_explicit_boost"] = 0.03
                logger.debug(f"EXPLICIT BOOST: language +0.03 (total 0.09)")

    # ═══════════════════════════════════════════════════════════════
    # 6. Skills overlap (+0.06 base, +0.03 explicit boost)
    # ═══════════════════════════════════════════════════════════════
    skill_ids = normalized_keys.get("skills") or normalized_keys.get("skill_ids")
    if skill_ids:
        if isinstance(skill_ids, str):
            skill_ids = [skill_ids]
        company_skills = company.get("skill_ids") or []
        if company_skills and any(s in company_skills for s in skill_ids):
            bonuses["skill_ids_bonus"] = 0.06
            logger.debug(f"Key bonus: skill_ids overlap ({skill_ids} ∩ {company_skills}) +0.06")
            if is_explicit("skills"):
                bonuses["skills_explicit_boost"] = 0.03
                logger.debug(f"EXPLICIT BOOST: skills +0.03 (total 0.09)")

    # Calculate explicit boost total
    bonuses["explicit_boost_total"] = (
        bonuses["industry_explicit_boost"] +
        bonuses["location_explicit_boost"] +
        bonuses["career_level_explicit_boost"] +
        bonuses["profession_explicit_boost"] +
        bonuses["language_explicit_boost"] +
        bonuses["skills_explicit_boost"]
    )

    # Calculate total (base bonuses + explicit boosts)
    bonuses["total"] = (
        bonuses["industry_key_bonus"] +
        bonuses["location_key_bonus"] +
        bonuses["career_level_key_bonus"] +
        bonuses["profession_keys_bonus"] +
        bonuses["language_keys_bonus"] +
        bonuses["skill_ids_bonus"] +
        bonuses["explicit_boost_total"]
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
    explicit_fields: Optional[Dict[str, bool]] = None,  # SIMPLIFIED: replaces constraint_strength
    raw_user_term: Optional[str] = None  # For field-weighted text scoring
) -> Dict[str, Any]:
    """
    Calculate company match score based on REAL data fields.

    SIMPLIFIED (2024-12-30): Uses explicit_fields instead of constraint_strength.
    Explicit mention = higher boost (1.5x multiplier).

    TIER 1 - KEY-BASED BONUSES (PRIMARY, max 0.72):
    - industry_key match:      +0.20 base (+0.10 explicit boost = 0.30 max)
    - location_key match:      +0.12 base (+0.06 explicit boost = 0.18 max)
    - career_level_key match:  +0.10 base (+0.05 explicit boost = 0.15 max)
    - profession_keys overlap: +0.08 base (+0.04 explicit boost = 0.12 max)
    - language_keys overlap:   +0.06 base (+0.03 explicit boost = 0.09 max)
    - skill_ids overlap:       +0.06 base (+0.03 explicit boost = 0.09 max)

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

    Args:
        company: Company data dict
        profile: User profile dict
        thread_id: Thread ID for logging
        normalization_metadata: Metadata about normalization confidence
        normalized_keys: Normalized keys from extraction
        constraint_modifiers: Legacy dict for backward compat
        refinement_keywords: Keywords for P0 anchor fix
        explicit_fields: Dict mapping field names to True/False (was it explicit this turn)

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
    # SIMPLIFIED (2024-12-30): Uses explicit_fields for boost weighting
    key_match_bonuses = _calculate_key_based_bonus(
        company, normalized_keys, explicit_fields, constraint_modifiers, raw_user_term
    )
    score += key_match_bonuses["total"]

    # ============================================
    # SPARSE FIELD BONUSES (DYNAMIC_FIELDS)
    # ============================================
    # Uses get_boost_weight() for data-aware boosting of sparse fields
    # (work_env_type, visa_sponsorship, tech_stack)
    sparse_field_bonuses = _calculate_sparse_field_bonuses(
        company, profile, normalized_keys, explicit_fields
    )
    score += sparse_field_bonuses["sparse_field_total"]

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
    all_scores = {
        **score_breakdown,
        **ontology_bonuses,
        **{k: v for k, v in key_match_bonuses.items() if k != "total"},
        **{k: v for k, v in sparse_field_bonuses.items() if k != "sparse_field_total"}
    }
    explanation = generate_score_explanation(all_scores, overall_score)

    # Return compatible structure
    return {
        "overall_score": overall_score,
        "dimension_scores": score_breakdown,
        "ontology_bonuses": ontology_bonuses,
        "key_match_bonuses": key_match_bonuses,  # Tier 1 key-based bonuses
        "sparse_field_bonuses": sparse_field_bonuses,  # Sparse/dynamic field bonuses
        "active_dimensions": len([s for s in score_breakdown.values() if s > 0]),
        "ontology_bonus_total": employment_bonus + confidence_bonus,
        "key_bonus_total": key_match_bonuses["total"],  # Total key bonus (base + prefer)
        "sparse_field_bonus_total": sparse_field_bonuses["sparse_field_total"],  # Sparse field bonus total
        "prefer_boost_total": key_match_bonuses.get("prefer_boost_total", 0.0),  # P0.5: Prefer boosts
        "multi_dimension_bonus": 0.0,  # Deprecated
        "profile_alignment_bonus": 0.0,  # Deprecated
        "match_quality": match_quality,
        "explanation": explanation,
        "scoring_metadata": {
            "thread_id": thread_id,
            "timestamp": datetime.now().isoformat(),
            "scoring_version": "simple_v5_sparse_boost",  # Updated with sparse field boosts
            "base_score": 0.20,
            "ontology_enabled": True,
            "key_scoring_enabled": True,
            "sparse_field_boost_enabled": True,  # Track sparse field boost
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

    # Find top scoring factors (filter out non-numeric values like provenance strings)
    sorted_factors = sorted(
        [(k, v) for k, v in score_breakdown.items()
         if isinstance(v, (int, float)) and v > 0],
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


# ============================================
# COMPREHENSIVE EXPLANATION (ADVANCED)
# Uses ExplainabilityEngine for rich explanations
# MOVED FROM legacy.py - Phase 5 refactor
# ============================================

def generate_comprehensive_explanation_advanced(
    company: Dict,
    dimension_scores: Dict[str, Dict],
    user_profile: Dict,
    context: Dict,
    thread_id: str
) -> Dict[str, Any]:
    """
    Generate comprehensive match explanation using ExplainabilityEngine.

    This is the advanced version that uses the explainability service
    for richer, more contextual explanations. Falls back to basic
    explanation on failure.

    MOVED FROM legacy.py - Phase 5 refactor
    """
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


# Backward compatibility alias
_generate_comprehensive_explanation = generate_comprehensive_explanation_advanced


# ============================================
# COMPANY RANKING
# MOVED FROM legacy.py - Phase 5 refactor
# ============================================

def rank_companies(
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

    MOVED FROM legacy.py - Phase 5 refactor
    """
    profile = context.get("user_profile", {})
    # PHASE 3 (2025-12): Get normalization metadata for ontology-powered scoring
    normalization_metadata = context.get("normalization_metadata", {})
    # P0.5: Get constraint_modifiers for prefer boosts, normalized_keys for key matching
    constraint_modifiers = normalization_metadata.get("constraint_modifiers", {})
    # PROVENANCE FIX (2024-12-31): normalized_keys is in params["filters"]["_normalized_keys"]
    # Fall back to context["normalized_keys"] for backward compatibility
    filters = params.get("filters", {})
    normalized_keys = filters.get("_normalized_keys") or context.get("normalized_keys", {})
    # P0 Anchor Fix: Get refinement_keywords for scoring bonus
    refinement_keywords = context.get("refinement_keywords", [])
    # FIELD-WEIGHTED SCORING (2024-12-31): Get raw_user_term for text match quality
    raw_user_term = params.get("raw_user_term")

    logger.info(f"[{thread_id}] Applying simple scoring to {len(companies)} companies")

    # NEW: Calculate semantic similarity scores for all companies in batch
    semantic_query = build_semantic_query(context, params)
    semantic_scores = {}
    if semantic_query and companies:
        semantic_scores = calculate_semantic_similarity_batch(semantic_query, companies, thread_id)
        logger.info(f"[{thread_id}] 🧠 Semantic similarity enabled with query: '{semantic_query[:80]}...'")

    scored_companies = []

    # SIMPLIFIED (2024-12-30): constraint_strength REMOVED - using data-aware filtering

    for i, company in enumerate(companies):
        try:
            # PHASE 3 (2025-12): Pass normalization_metadata for ontology-powered bonuses
            # P0.5: Pass normalized_keys and constraint_modifiers for key matching + prefer boosts
            # P0 Anchor Fix: Pass refinement_keywords for keyword bonus scoring
            scoring_result = calculate_simple_score(
                company, profile, thread_id, normalization_metadata,
                normalized_keys=normalized_keys,
                constraint_modifiers=constraint_modifiers,
                refinement_keywords=refinement_keywords,
                raw_user_term=raw_user_term  # For field-weighted text scoring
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
            comprehensive_explanation = generate_comprehensive_explanation_advanced(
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


# Backward compatibility alias
_rank_companies = rank_companies
