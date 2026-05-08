# backend/graph/nodes/normalization/normalization_completion.py
"""
Phase 2 field completion and raw extraction processing.

Handles:
- Raw extraction to canonical form conversion
- Missing field inference from profession/education
- Field validation
"""

import json
import logging
import os
import re
from typing import Dict, Any, List, Tuple, Optional

import httpx

from graph.components.normalization.normalization_llm import llm_resolve_to_ontology

logger = logging.getLogger(__name__)


# =====================================================
# PREPROCESSING FOR ONTOLOGY LOOKUP
# =====================================================

# Noise words that should never be returned as candidates
NOISE_WORDS = {'the', 'a', 'an', 'in', 'of', 'for', 'to', 'and', 'or'}


def preprocess_for_lookup_candidates(value: str) -> List[str]:
    """
    Prepare lookup candidates for ontology matching.

    For ontology lookup only - not for display or other purposes.
    Cleans noise, splits multi-values, caps at 5 candidates.

    Returns list of candidates to try in order.
    - Splits on: comma, and, or, slash (NOT & to preserve "R&D", "Finance & Insurance")
    - Strips: companies, industry, sector, jobs, roles, field, firms
    - Lowercases for matching
    - NEVER returns empty strings or pure noise words
    """
    if not value:
        return []

    # Split on common separators
    # NOTE: Do NOT split on & - would mangle "R&D", "Sales & Marketing", "Finance & Insurance"
    parts = re.split(r'\s*[,/]\s*|\s+and\s+|\s+or\s+', value, flags=re.IGNORECASE)

    candidates = []
    noise_suffixes = [' companies', ' company', ' sector', ' industry', ' field',
                      ' firms', ' jobs', ' roles', ' positions', ' opportunities']
    noise_prefixes = ['the ', 'a ']

    for part in parts:
        cleaned = part.lower().strip()
        if not cleaned:
            continue

        # Strip trailing noise
        for suffix in noise_suffixes:
            if cleaned.endswith(suffix):
                cleaned = cleaned[:-len(suffix)].strip()
                break

        # Strip leading noise
        for prefix in noise_prefixes:
            if cleaned.startswith(prefix):
                cleaned = cleaned[len(prefix):]
                break

        # SAFETY: Never return empty or pure noise words
        if cleaned and cleaned not in NOISE_WORDS and cleaned not in candidates:
            candidates.append(cleaned)

    return candidates


def determine_field_name(type_hint: str, field_hint: str) -> str:
    """
    Determine the state field name based on type and context hints.

    Args:
        type_hint: 'industry', 'profession', 'education', 'location'
        field_hint: 'current', 'target', 'general'

    Returns:
        State field name like 'target_industry', 'current_role', etc.
    """
    if type_hint == 'industry':
        if field_hint == 'current':
            return 'current_industry'
        else:
            return 'target_industry'
    elif type_hint == 'profession':
        if field_hint == 'current':
            return 'current_role'
        else:
            return 'target_role'
    elif type_hint == 'education':
        return 'education'
    elif type_hint == 'location':
        return 'location'
    else:
        # Default to target_industry for unknown types
        return 'target_industry'


async def normalize_raw_extractions(
    raw_extractions: List[Dict[str, Any]],
    ontology_cache,
    thread_id: str
) -> Tuple[Dict[str, str], Dict[str, Any]]:
    """
    Convert raw extractions from extraction node to canonical forms.

    CLEAN SEPARATION ARCHITECTURE (2024-11-29):
    - Extraction node outputs raw terms in raw_extractions
    - This function converts them to canonical forms
    - This is the ONLY place where raw->canonical conversion should happen

    Args:
        raw_extractions: List of {term, type_hint, field_hint, position, detection_method, confidence}
        ontology_cache: OntologyCache instance for lookups
        thread_id: For logging

    Returns:
        (normalized_fields, normalization_metadata)
        - normalized_fields: {field_name: canonical_value}
        - normalization_metadata: {field_name: {raw_input, canonical, method, confidence, synonyms}}
    """
    normalized_fields = {}
    normalization_metadata = {}

    if not raw_extractions:
        logger.debug(f"[{thread_id}] No raw extractions to normalize")
        return normalized_fields, normalization_metadata

    logger.info(f"[{thread_id}] CLEAN SEPARATION: Normalizing {len(raw_extractions)} raw extractions")

    for raw in raw_extractions:
        term = raw.get('term', '')
        type_hint = raw.get('type_hint', '')
        field_hint = raw.get('field_hint', 'target')
        detection_method = raw.get('detection_method', 'unknown')
        confidence = raw.get('confidence', 0.5)

        if not term:
            continue

        # Determine the target state field based on type_hint and field_hint
        if type_hint == 'specialized':
            # Specialized terms (company types, work arrangements) have explicit field
            field_name = field_hint
            # Use the stored value for specialized terms
            canonical = raw.get('_specialized_value', term.title())
            synonyms = []
        else:
            # Industry/profession/education terms
            field_name = determine_field_name(type_hint, field_hint)

            # =====================================================
            # PREPROCESSING CONTRACT (2024-12-20)
            # =====================================================
            # We preserve surface forms in extraction, but run
            # lightweight cleanup before ontology lookup:
            # - Split on: comma, and, or, slash
            # - Strip noise suffixes: companies, industry, sector
            # - Cap at 5 candidates (performance guard)
            # - First valid match wins
            # =====================================================

            # Look up canonical form in ontology
            if ontology_cache and ontology_cache.is_loaded():
                # Preprocess and try candidates in order (max 5 to prevent slowdowns)
                candidates = preprocess_for_lookup_candidates(term)[:5]
                lookup_result = None

                for candidate in candidates:
                    result = ontology_cache.lookup_term(candidate, type_hint)
                    # IMPORTANT: Check success explicitly - lookup_term may return dict on miss
                    if result and result.get('canonical'):
                        lookup_result = result
                        break  # First successful match wins

                # Fallback only if no candidates were generated (empty input edge case)
                if not lookup_result and not candidates and term:
                    lookup_result = ontology_cache.lookup_term(term.lower().strip(), type_hint)

                if lookup_result:
                    canonical = lookup_result['canonical']
                    # Get synonyms for query expansion
                    synonyms = lookup_result.get('synonyms', [])
                else:
                    # No match in ontology — try LLM fallback for profession/industry
                    canonical = None
                    synonyms = []

                    if type_hint in ('profession', 'industry'):
                        resolved = await llm_resolve_to_ontology(
                            term, ontology_cache, type_hint, thread_id
                        )
                        if resolved:
                            # Re-lookup to get full synonyms from the now-cached entry
                            re_lookup = ontology_cache.lookup_term(term.lower().strip(), type_hint)
                            if re_lookup and re_lookup.get('canonical'):
                                canonical = re_lookup['canonical']
                                synonyms = re_lookup.get('synonyms', [])
                            else:
                                canonical = resolved
                            logger.info(
                                f"[{thread_id}] LLM_FALLBACK_HIT: "
                                f"term='{term}' -> canonical='{canonical}' type={type_hint}"
                            )

                    if canonical is None:
                        logger.info(
                            f"[{thread_id}] NORMALIZATION_MISS: "
                            f"term='{term}' candidates={candidates} type={type_hint}"
                        )
                        canonical = term.title()
            else:
                canonical = term.title()
                synonyms = []

        # Only set if not already set (first match wins for each field)
        if field_name not in normalized_fields:
            normalized_fields[field_name] = canonical

            # ============================================
            # KNOWLEDGE GRAPH READINESS: Add standard codes, relationships, provenance
            # This data enables export to Neo4j/RDF and external system integration
            # Added as part of architecture audit (2024-11-29)
            # ============================================

            # Get standard codes (NAICS, NACE, ISCO) for interoperability
            standard_codes = {}
            relationships = []
            provenance = {}
            ontology_key = None

            if ontology_cache and ontology_cache.is_loaded() and type_hint not in ['specialized', '']:
                # Get standard classification codes
                standard_codes = ontology_cache.get_standard_codes(term, type_hint)

                # Get relationships for knowledge graph edges
                relationships = ontology_cache.get_relationships(term, type_hint)

                # Get provenance for audit trail
                provenance = ontology_cache.get_provenance(type_hint)

                # Get the ontology key for the term
                full_entry = ontology_cache.get_full_entry(term, type_hint)
                if full_entry:
                    ontology_key = full_entry.get('ontology_key')

            # Store detailed metadata for this normalization
            # STRUCTURE FIX (2024-11-29): Match the format expected by search.py
            # Search expects: field_results[field_name].metadata.synonyms
            # So we wrap synonyms in a 'metadata' sub-dict for compatibility
            normalization_metadata[field_name] = {
                'success': True,
                'normalized_value': canonical,
                'raw_input': term,
                'canonical': canonical,
                'normalized_key': ontology_key,  # Use normalized_key for consistency with batch processing
                'type_hint': type_hint,
                'field_hint': field_hint,
                'detection_method': detection_method,
                'confidence': confidence,
                'normalized_by': 'raw_extraction_pipeline',
                # CRITICAL: 'metadata' sub-dict for search.py compatibility
                # search.py reads: field_results[field].metadata.synonyms
                'metadata': {
                    'method': 'raw_extraction_pipeline',
                    'synonyms': synonyms,
                    'standard_codes': standard_codes,
                    'relationships': relationships,
                    'provenance': provenance
                },
                # Also keep flat synonyms_for_search for backward compatibility
                'synonyms_for_search': synonyms
            }

            logger.info(
                f"[{thread_id}] RAW->CANONICAL: '{term}' -> '{canonical}' "
                f"(type: {type_hint}, field: {field_name}, codes: {bool(standard_codes)})"
            )

    return normalized_fields, normalization_metadata


def fill_missing_industry_from_profession(normalized_fields: Dict[str, Any], thread_id: str) -> Optional[str]:
    """
    Fill target_industry using profession_to_industries.json

    Priority: Uses industry with highest employment_share from primary_industries
    """
    current_role = normalized_fields.get("current_role")
    if not current_role:
        logger.debug(f"[{thread_id}] Phase 2: No current_role to derive industry from")
        return None

    try:
        # Load profession_to_industries.json
        ontology_path = os.path.join(os.path.dirname(__file__), "../../ontologies/profession_to_industries.json")
        with open(ontology_path, 'r') as f:
            data = json.load(f)

        # Handle both nested and flat structures gracefully
        mappings = data.get("mappings", data) if "mappings" in data else data

        # Try multiple key variations (plural/singular, with/without underscores)
        role_key = current_role.lower().replace(" ", "_")
        role_key_variations = [
            role_key,
            role_key + "s",  # plural
            role_key.rstrip("s"),  # singular
            current_role.lower(),  # original with spaces
        ]

        profession_data = None
        matched_key = None
        for variation in role_key_variations:
            if variation in mappings:
                profession_data = mappings[variation]
                matched_key = variation
                break

        if not profession_data:
            logger.debug(f"[{thread_id}] Phase 2: No mapping found for profession '{current_role}' (tried: {role_key_variations})")
            return None

        # Extract primary industries
        industry_dist = profession_data.get("industry_distribution", {})
        primary_industries = industry_dist.get("primary_industries", [])

        if not primary_industries:
            logger.debug(f"[{thread_id}] Phase 2: No primary industries for profession '{current_role}'")
            return None

        # Find industry with highest employment_share
        best_industry = max(primary_industries, key=lambda x: x.get("employment_share", 0))
        industry_name = best_industry.get("industry")
        employment_share = best_industry.get("employment_share", 0)

        if industry_name:
            logger.info(f"[{thread_id}] Phase 2: Filled target_industry='{industry_name}' from profession '{current_role}' (employment_share: {employment_share:.2%})")
            return industry_name

        return None

    except FileNotFoundError:
        logger.warning(f"[{thread_id}] Phase 2: profession_to_industries.json not found")
        return None
    except (FileNotFoundError, json.JSONDecodeError, OSError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; ontology-driven fill is best-effort.
        logger.error(f"[{thread_id}] Phase 2: Error filling industry from profession: {e}")
        return None


def fill_missing_industry_from_education(normalized_fields: Dict[str, Any], thread_id: str) -> Optional[str]:
    """
    Fill target_industry using education_to_industries.json

    Priority: Uses industry with highest employment_share
    """
    education = normalized_fields.get("education")
    if not education:
        logger.debug(f"[{thread_id}] Phase 2: No education to derive industry from")
        return None

    try:
        # Load education_to_industries.json
        ontology_path = os.path.join(os.path.dirname(__file__), "../../ontologies/education_to_industries.json")
        with open(ontology_path, 'r') as f:
            data = json.load(f)

        # Handle both nested and flat structures gracefully
        mappings = data.get("mappings", data) if "mappings" in data else data

        # Try multiple key variations
        edu_key = education.lower().replace(" ", "_")
        edu_key_variations = [
            edu_key,
            education.lower(),
            edu_key.replace("_engineering", ""),  # Handle "mechanical_engineering" -> "mechanical"
        ]

        education_data = None
        matched_key = None
        for variation in edu_key_variations:
            if variation in mappings:
                education_data = mappings[variation]
                matched_key = variation
                break

        if not education_data:
            logger.debug(f"[{thread_id}] Phase 2: No mapping found for education '{education}' (tried: {edu_key_variations})")
            return None

        # Extract industries
        industries = education_data.get("industries", [])

        if not industries:
            logger.debug(f"[{thread_id}] Phase 2: No industries for education '{education}'")
            return None

        # Find industry with highest employment_share
        best_industry = max(industries, key=lambda x: x.get("employment_share", 0))
        industry_name = best_industry.get("industry")
        employment_share = best_industry.get("employment_share", 0)

        if industry_name:
            logger.info(f"[{thread_id}] Phase 2: Filled target_industry='{industry_name}' from education '{education}' (employment_share: {employment_share:.2%})")
            return industry_name

        return None

    except FileNotFoundError:
        logger.warning(f"[{thread_id}] Phase 2: education_to_industries.json not found")
        return None
    except (FileNotFoundError, json.JSONDecodeError, OSError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; ontology-driven fill is best-effort.
        logger.error(f"[{thread_id}] Phase 2: Error filling industry from education: {e}")
        return None


def fill_missing_profession_from_education(normalized_fields: Dict[str, Any], thread_id: str) -> Optional[str]:
    """
    Fill current_role using education_to_professions.json

    Priority: Uses profession with highest employment_share
    """
    education = normalized_fields.get("education")
    if not education:
        logger.debug(f"[{thread_id}] Phase 2: No education to derive profession from")
        return None

    try:
        # Load education_to_professions.json
        ontology_path = os.path.join(os.path.dirname(__file__), "../../ontologies/education_to_professions.json")
        with open(ontology_path, 'r') as f:
            data = json.load(f)

        # Handle both nested and flat structures gracefully
        mappings = data.get("mappings", data) if "mappings" in data else data

        # Try multiple key variations
        edu_key = education.lower().replace(" ", "_")
        edu_key_variations = [
            edu_key,
            education.lower(),
        ]

        education_data = None
        matched_key = None
        for variation in edu_key_variations:
            if variation in mappings:
                education_data = mappings[variation]
                matched_key = variation
                break

        if not education_data:
            logger.debug(f"[{thread_id}] Phase 2: No mapping found for education '{education}' (tried: {edu_key_variations})")
            return None

        # Extract professions
        professions = education_data.get("professions", [])

        if not professions:
            logger.debug(f"[{thread_id}] Phase 2: No professions for education '{education}'")
            return None

        # Find profession with highest employment_share
        best_profession = max(professions, key=lambda x: x.get("employment_share", 0))
        profession_name = best_profession.get("profession")
        employment_share = best_profession.get("employment_share", 0)

        if profession_name:
            logger.info(f"[{thread_id}] Phase 2: Filled current_role='{profession_name}' from education '{education}' (employment_share: {employment_share:.2%})")
            return profession_name

        return None

    except FileNotFoundError:
        logger.warning(f"[{thread_id}] Phase 2: education_to_professions.json not found")
        return None
    except (FileNotFoundError, json.JSONDecodeError, OSError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; ontology-driven fill is best-effort.
        logger.error(f"[{thread_id}] Phase 2: Error filling profession from education: {e}")
        return None


def validate_normalized_fields_phase2(normalized_fields: Dict[str, Any], thread_id: str) -> bool:
    """
    Validate that Phase 2 filled fields make sense

    HARDENING: Enhanced validation for inferred fields
    Checks:
    1. Filled fields exist in taxonomies
    2. No over-generalization (e.g., "lawyer" shouldn't become "Technology")
    3. Fields are logically consistent
    4. NEW: Semantic consistency between inferred industry and source profession
    5. NEW: Reject top-level umbrella industries from inference (too generic)
    """
    try:
        # Get ontology cache for validation
        from graph.components.normalization.normalization_cached import _get_cached_ontologies
        ontology_cache = _get_cached_ontologies()
        if not ontology_cache or not ontology_cache.is_loaded():
            logger.debug(f"[{thread_id}] Phase 2 validation: Ontology cache not available, skipping validation")
            return True

        validation_passed = True
        validation_warnings = []

        # HARDENING: Umbrella industries that are too generic for inference
        # These should never be inferred from profession/education
        umbrella_industries = {
            "technology", "business services", "professional services",
            "finance", "healthcare", "manufacturing", "retail",
            "other", "general", "various"
        }

        # Validate target_industry if filled
        if normalized_fields.get("target_industry"):
            industry = normalized_fields["target_industry"]
            industry_lower = industry.lower()
            industry_taxonomy = ontology_cache.get_industry_taxonomy()
            industries = industry_taxonomy.get('industries', {})

            # Check 1: Industry exists in taxonomy
            industry_exists = any(
                data.get('canonical_name', '').lower() == industry_lower
                for data in industries.values()
            )

            if not industry_exists:
                validation_warnings.append(f"Industry '{industry}' not found in taxonomy")
                validation_passed = False

            # HARDENING Check 2: Reject umbrella industries from inference
            if industry_lower in umbrella_industries:
                validation_warnings.append(f"Industry '{industry}' is too generic for inference")
                validation_passed = False
                logger.warning(f"[{thread_id}] Phase 2 HARDENING: Rejected umbrella industry '{industry}'")

            # HARDENING Check 3: Semantic consistency with profession (if both exist)
            profession = normalized_fields.get("current_role")
            if profession and industry:
                # Use ontology to check if profession typically works in this industry
                # Get industries associated with this profession
                _, prof_meta = ontology_cache.normalize_term(profession, "profession")
                associated_industries = prof_meta.get("industries", [])

                if associated_industries:
                    # Check if inferred industry is in the list of associated industries
                    industry_key = None
                    _, ind_meta = ontology_cache.normalize_term(industry, "industry")
                    industry_key = ind_meta.get("key")

                    if industry_key and industry_key not in associated_industries:
                        logger.info(f"[{thread_id}] Phase 2 validation: Industry '{industry}' (key={industry_key}) not in profession's industries: {associated_industries}")
                        # This is a soft warning, not a hard failure
                        validation_warnings.append(f"Industry '{industry}' may not align with profession '{profession}'")

        # Validate current_role if filled
        if normalized_fields.get("current_role"):
            role = normalized_fields["current_role"]
            profession_taxonomy = ontology_cache.get_profession_taxonomy()
            professions = profession_taxonomy.get('professions', {})

            # Check if profession exists in taxonomy
            profession_exists = any(
                data.get('canonical_name', '').lower() == role.lower()
                for data in professions.values()
            )

            if not profession_exists:
                validation_warnings.append(f"Profession '{role}' not found in taxonomy")
                validation_passed = False

        # Log validation results
        if validation_warnings:
            for warning in validation_warnings:
                logger.warning(f"[{thread_id}] Phase 2 validation: {warning}")
        else:
            logger.debug(f"[{thread_id}] Phase 2 validation: All filled fields are valid")

        return validation_passed

    except (ImportError, AttributeError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; phase2 validation should degrade on expected dependency/shape errors.
        logger.error(f"[{thread_id}] Phase 2 validation error: {e}")
        return True  # Don't fail normalization on validation error


__all__ = [
    'determine_field_name',
    'normalize_raw_extractions',
    'fill_missing_industry_from_profession',
    'fill_missing_industry_from_education',
    'fill_missing_profession_from_education',
    'validate_normalized_fields_phase2',
]
