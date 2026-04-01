# backend/graph/nodes/extraction_utils/extraction_validate.py
"""
Validation module for extraction pipeline.

Handles:
- Extraction result validation (validate_extraction)
- Entity enhancement based on intent (enhance_entity_extraction)
- Ambiguity detection for clarification

These functions ensure extraction quality by:
1. Validating that extracted entities appear in the user message
2. Enhancing entities based on intent context
3. Detecting ambiguous terms that need clarification

Phase 2 Hardening (2024-12):
- Extended validation to 6 critical fields (V2 fix)
- Added ontology-based validation for location and role
- Added enum validation for company_type, work_env_type, visa_sponsorship
"""

import re
import logging
from typing import Dict, Any, List, Optional, Tuple

logger = logging.getLogger(__name__)


# ============================================================================
# PHASE 2 HARDENING: MULTI-FIELD VALIDATION CONFIGURATION
# V2 Fix: Validate ALL critical fields, not just industry
# ============================================================================

# Validation configuration for each field
VALIDATION_CONFIG = {
    "target_industry": {
        "validator": "ontology_check",
        "ontology_type": "industry",
        "fallback": "preserve_raw",  # Keep raw value if validation fails
        "required": False,
    },
    "location": {
        "validator": "ontology_check",
        "ontology_type": "location",
        "fallback": "preserve_raw",
        "required": False,
    },
    "target_role": {
        "validator": "ontology_check",
        "ontology_type": "profession",
        "fallback": "preserve_raw",
        "required": False,
    },
    "current_role": {
        "validator": "ontology_check",
        "ontology_type": "profession",
        "fallback": "preserve_raw",
        "required": False,
    },
    "target_company_type": {
        "validator": "enum_check",
        "valid_values": [
            "startup", "scaleup", "enterprise", "mid-sized", "large", "small",
            "agency", "nonprofit", "public", "private", "fortune 500",
            "series a", "series b", "series c", "seed", "pre-seed",
            "bootstrapped", "vc-backed", "pe-backed"
        ],
        "fallback": None,  # Remove if invalid
        "required": False,
    },
    "work_arrangement": {
        "validator": "enum_check",
        "valid_values": ["remote", "hybrid", "onsite", "flexible", "work from home"],
        "fallback": None,
        "required": False,
    },
    "visa_sponsorship": {
        "validator": "boolean_check",
        "valid_values": ["yes", "no", "true", "false", "required", "not required"],
        "fallback": None,
        "required": False,
    },
}


def _validate_against_ontology(value: str, ontology_type: str, message: str) -> Tuple[bool, float, str]:
    """
    Validate a value against the ontology cache.

    Phase 2 Hardening: Ontology-based validation for industry, location, role.

    ALIGNED with original validate_extraction() - uses same 5 strategy approach:
    1. Word match
    2. Stem matching
    3. Acronym matching
    4. Hardcoded synonyms fallback
    5. Ontology cache synonyms

    Args:
        value: The extracted value to validate
        ontology_type: Type of ontology ('industry', 'location', 'profession')
        message: Original user message for context matching

    Returns:
        Tuple of (is_valid, confidence, reason)
    """
    if not value:
        return True, 1.0, "empty_value"

    value_lower = str(value).lower().strip()
    message_lower = message.lower()

    # Strategy 1: Direct word match in message
    value_words = [w for w in value_lower.split() if len(w) > 2]
    if value_words:
        matches = sum(1 for word in value_words if word in message_lower)
        if matches > 0:
            confidence = matches / len(value_words)
            return True, confidence, "word_match"

    # Strategy 2: Stem matching (handles bank→banking, tech→technology)
    def simple_stem(word: str) -> str:
        if len(word) <= 3:
            return word
        for suffix in ['ing', 'ed', 'er', 's', 'ly', 'tion', 'ness', 'ment']:
            if word.endswith(suffix):
                return word[:-len(suffix)]
        return word

    if value_words:
        value_stems = {simple_stem(w) for w in value_words}
        message_words = [w for w in message_lower.split() if len(w) > 2]
        message_stems = {simple_stem(w) for w in message_words}

        if value_stems & message_stems:
            return True, 0.85, "stem_match"

    # Strategy 3: Acronym matching (AI→Artificial Intelligence, PM→Product Manager)
    try:
        from graph.components.extraction.extraction_predetect import KNOWN_ACRONYMS
        for acronym, acronym_data in KNOWN_ACRONYMS.items():
            full_name = acronym_data.get('value', '')
            if full_name.lower() == value_lower and acronym.lower() in message_lower:
                return True, 1.0, f"acronym_match_{acronym}"
    except ImportError:
        pass

    # Strategy 4: Hardcoded synonyms fallback (for common cases)
    hardcoded_synonyms = {
        # Industries
        'technology': ['tech', 'software', 'digital', 'it'],
        'artificial intelligence': ['ai', 'machine learning', 'ml', 'deep learning'],
        'artificial intelligence & machine learning': ['ai', 'machine learning', 'ml'],
        'financial technology': ['fintech', 'finance tech'],
        'finance & insurance': ['fintech', 'banking', 'finance', 'financial'],
        'healthcare': ['health', 'medical', 'healthtech'],
        'e-commerce': ['ecommerce', 'online retail', 'retail tech'],
        # Locations
        'london, uk': ['london', 'uk', 'united kingdom'],
        'new york': ['nyc', 'ny', 'new york city'],
        'san francisco': ['sf', 'bay area', 'silicon valley'],
        'los angeles': ['la', 'socal'],
        # Professions
        'software developer': ['developer', 'programmer', 'coder', 'software engineer'],
        'product manager': ['pm', 'product lead'],
        'data scientist': ['data science', 'ml engineer'],
        'ux designer': ['ux', 'user experience', 'ui/ux'],
    }

    synonyms = hardcoded_synonyms.get(value_lower, [])
    for synonym in synonyms:
        if synonym in message_lower:
            return True, 0.8, f"hardcoded_synonym_{synonym}"

    # Strategy 5: Check ontology cache for dynamic synonyms
    try:
        from core.ontology_cache import get_ontology_cache
        ontology = get_ontology_cache()

        # Get synonyms for this value from ontology
        ontology_synonyms = ontology.get_synonyms_for_term(value, ontology_type)

        for synonym in ontology_synonyms:
            if synonym.lower() in message_lower:
                logger.debug(f"Ontology synonym match: '{synonym}' for {ontology_type}='{value}'")
                return True, 0.9, f"ontology_synonym_{synonym}"

        # Also check if any known term in the message maps to this value
        detected_terms = ontology.detect_terms_in_message(message, detect_types=[ontology_type])
        for term in detected_terms:
            if hasattr(term, 'canonical') and term.canonical.lower() == value_lower:
                return True, getattr(term, 'confidence', 0.9), "ontology_detected"

    except (ImportError, AttributeError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; ontology validation is best-effort.
        logger.debug(f"Ontology validation failed for {ontology_type}: {e}")

    # Validation failed
    return False, 0.0, f"{ontology_type}_not_in_message"


def _validate_enum(value: str, valid_values: List[str]) -> Tuple[bool, float, str]:
    """
    Validate a value against a list of valid enum values.

    Phase 2 Hardening: Enum validation for company_type, work_arrangement.

    Args:
        value: The extracted value to validate
        valid_values: List of acceptable values

    Returns:
        Tuple of (is_valid, confidence, reason)
    """
    if not value:
        return True, 1.0, "empty_value"

    value_lower = str(value).lower().strip()

    # Direct match
    if value_lower in [v.lower() for v in valid_values]:
        return True, 1.0, "enum_match"

    # Partial match (check if any valid value is contained)
    for valid in valid_values:
        if valid.lower() in value_lower or value_lower in valid.lower():
            return True, 0.8, f"partial_match_{valid}"

    return False, 0.0, "enum_invalid"


def _validate_boolean(value: Any) -> Tuple[bool, float, str]:
    """
    Validate a boolean-like value.

    Phase 2 Hardening: Boolean validation for visa_sponsorship.

    Args:
        value: The extracted value to validate

    Returns:
        Tuple of (is_valid, confidence, reason)
    """
    if value is None:
        return True, 1.0, "empty_value"

    if isinstance(value, bool):
        return True, 1.0, "boolean_type"

    value_str = str(value).lower().strip()
    valid_boolean_strings = ["yes", "no", "true", "false", "required", "not required", "needed", "not needed"]

    if value_str in valid_boolean_strings:
        return True, 1.0, "boolean_string"

    return False, 0.0, "boolean_invalid"


def validate_all_fields(extracted_fields: Dict, message: str, thread_id: str,
                        continuation_metadata: Dict = None) -> Dict[str, Dict[str, Any]]:
    """
    Validate ALL critical extracted fields against their respective validators.

    Phase 2 Hardening (V2 fix): Extends validation beyond just industry.

    Args:
        extracted_fields: All fields extracted by LLM
        message: Original user message
        thread_id: Thread ID for logging
        continuation_metadata: Optional metadata about continuation context

    Returns:
        Dict of field_name -> validation_result for each validated field
    """
    # Get preserved fields from continuation metadata
    preserved_fields = set()
    if continuation_metadata and continuation_metadata.get('is_continuation'):
        preserved_fields = set(continuation_metadata.get('preserve_context', []))

    validation_results = {}

    for field_name, config in VALIDATION_CONFIG.items():
        value = extracted_fields.get(field_name)

        # Skip if field not present
        if value is None:
            continue

        # Skip validation for preserved fields
        if field_name in preserved_fields:
            logger.debug(f"[{thread_id}] Skipping validation for preserved field: {field_name}")
            validation_results[field_name] = {
                "valid": True,
                "confidence": 1.0,
                "reason": "preserved_from_context",
                "value": value
            }
            continue

        # Apply appropriate validator
        validator = config["validator"]

        if validator == "ontology_check":
            is_valid, confidence, reason = _validate_against_ontology(
                value, config["ontology_type"], message
            )
        elif validator == "enum_check":
            is_valid, confidence, reason = _validate_enum(
                value, config["valid_values"]
            )
        elif validator == "boolean_check":
            is_valid, confidence, reason = _validate_boolean(value)
        else:
            # Unknown validator - pass through
            is_valid, confidence, reason = True, 1.0, "unknown_validator"

        validation_results[field_name] = {
            "valid": is_valid,
            "confidence": confidence,
            "reason": reason,
            "value": value,
            "fallback": config.get("fallback")
        }

        if not is_valid:
            logger.warning(f"[{thread_id}] ❌ Field validation failed: {field_name}='{value}' ({reason})")
        else:
            logger.debug(f"[{thread_id}] ✅ Field validated: {field_name}='{value}' ({reason}, conf={confidence:.2f})")

    return validation_results

# Import known acronyms for validation
# These are imported lazily to avoid circular imports
KNOWN_ACRONYMS = None


def _get_known_acronyms():
    """Lazily load known acronyms to avoid circular imports."""
    global KNOWN_ACRONYMS
    if KNOWN_ACRONYMS is None:
        try:
            from graph.components.extraction.extraction_predetect import KNOWN_ACRONYMS as KA
            KNOWN_ACRONYMS = KA
        except ImportError:
            # Fallback empty dict
            KNOWN_ACRONYMS = {}
    return KNOWN_ACRONYMS


def validate_extraction(extracted_fields: Dict, message: str, thread_id: str, continuation_metadata: Dict = None) -> Dict[str, Any]:
    """
    Validate that extracted industry actually appears in user's message.
    Skip validation for fields preserved from continuation context.
    This catches cases where LLM hallucinates or uses profile fallback incorrectly.

    Args:
        extracted_fields: Fields extracted by LLM
        message: Original user message
        thread_id: Thread ID for logging
        continuation_metadata: Optional metadata about continuation context

    Returns:
        Validation result with 'valid' boolean and metadata
    """
    # Get preserved fields from continuation metadata
    preserved_fields = set()
    if continuation_metadata and continuation_metadata.get('is_continuation'):
        preserved_fields = set(continuation_metadata.get('preserve_context', []))

    industry = extracted_fields.get('target_industry')
    if not industry:
        return {"valid": True, "reason": "no_industry_extracted"}

    # Use centralized sanitization for list-to-string conversion
    from graph.components.extraction.sanitize import sanitize_single_field
    industry = sanitize_single_field('target_industry', industry)
    if not industry:
        return {"valid": True, "reason": "no_industry_extracted"}

    # CRITICAL: Skip validation if this field is preserved from context
    if 'target_industry' in preserved_fields:
        logger.info(f"[{thread_id}] Skipping validation for preserved field: target_industry='{industry}'")
        return {"valid": True, "confidence": 1.0, "reason": "preserved_from_context"}

    message_lower = message.lower()
    industry_lower = str(industry).lower()

    # Strategy 1: Check if any word from industry appears in message
    industry_words = [w for w in industry_lower.split() if len(w) > 2]
    matches = sum(1 for word in industry_words if word in message_lower)

    if matches > 0:
        confidence = matches / len(industry_words) if industry_words else 0
        return {"valid": True, "confidence": confidence, "reason": "industry_words_match"}

    # Strategy 2: Stem matching (handles bank→banking, tech→technology, etc.)
    try:
        # Use simple suffix-based stemming (avoids nltk dependency)
        def simple_stem(word: str) -> str:
            """Simple stemming by removing common suffixes"""
            if len(word) <= 3:
                return word
            # Remove common suffixes
            for suffix in ['ing', 'ed', 'er', 's', 'ly', 'tion', 'ness', 'ment']:
                if word.endswith(suffix):
                    return word[:-len(suffix)]
            return word

        # Stem the industry words
        industry_stems = {simple_stem(w) for w in industry_words}

        # Stem message words
        message_words = [w for w in message_lower.split() if len(w) > 2]
        message_stems = {simple_stem(w) for w in message_words}

        # Check for stem intersection
        if industry_stems & message_stems:  # Set intersection
            logger.info(f"[{thread_id}] Validation passed via stem match: {industry_stems & message_stems}")
            return {"valid": True, "confidence": 0.85, "reason": "stem_match"}
    except (RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; stemming should degrade on expected input/shape errors.
        logger.warning(f"[{thread_id}] Stem matching failed: {e}")

    # Strategy 3: Check if message contains the acronym for this industry
    known_acronyms = _get_known_acronyms()
    for acronym, acronym_data in known_acronyms.items():
        full_name = acronym_data['value']
        if full_name.lower() == industry_lower and acronym in message_lower:
            return {"valid": True, "confidence": 1.0, "reason": "matched_acronym", "acronym": acronym}

    # Strategy 4: Check common synonyms (hardcoded)
    industry_synonyms = {
        'technology': ['tech', 'software', 'digital'],
        'artificial intelligence': ['ai', 'machine learning', 'ml'],
        'financial technology': ['fintech', 'finance'],
    }

    synonyms = industry_synonyms.get(industry_lower, [])
    for synonym in synonyms:
        if synonym in message_lower:
            return {"valid": True, "confidence": 0.8, "reason": "synonym_match", "synonym": synonym}

    # Strategy 5: Check ontology cache synonyms (dynamic - handles semiconductor, etc.)
    try:
        from core.ontology_cache import get_ontology_cache
        ontology = get_ontology_cache()

        # Get all synonyms for this canonical industry from the ontology
        ontology_synonyms = ontology.get_synonyms_for_term(industry, 'industry')

        for synonym in ontology_synonyms:
            if synonym.lower() in message_lower:
                logger.info(f"[{thread_id}] Ontology synonym match: '{synonym}' found in message for industry '{industry}'")
                return {"valid": True, "confidence": 0.9, "reason": "ontology_synonym_match", "synonym": synonym}
    except (ImportError, AttributeError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; ontology synonym checks are best-effort.
        logger.warning(f"[{thread_id}] Could not check ontology synonyms: {e}")

    # Validation failed
    logger.warning(f"[{thread_id}] Validation FAILED: industry '{industry}' not found in message '{message}'")
    return {
        "valid": False,
        "reason": "industry_not_in_message",
        "confidence": 0.0,
        "extracted_industry": industry,
        "message_preview": message[:100]
    }


def enhance_entity_extraction(entities: Dict[str, Any], message: str, intent: str, continuation_metadata: Dict[str, Any] = None) -> Dict[str, Any]:
    """
    Structural entity extraction enhancement based on intent context.
    Adds missing entities and improves extraction quality.
    Respects continuation context to preserve fields when needed.
    """
    message_lower = message.lower()
    enhanced_entities = entities.copy()

    # Check if we need to respect continuation context
    preserve_fields = set()
    if continuation_metadata and continuation_metadata.get('is_continuation'):
        preserve_fields = set(continuation_metadata.get('preserve_context', []))
        if preserve_fields:
            logger.info(f"Pre-detection respecting continuation preserve_context: {preserve_fields}")

    # Intent-specific entity enhancement
    if intent == "generate_portfolio":
        # Extract portfolio-specific entities
        if not enhanced_entities.get("portfolio_type"):
            portfolio_indicators = {
                "interview": "interview_focused",
                "startup": "startup_optimized",
                "corporate": "corporate_formal",
                "creative": "creative_portfolio",
                "technical": "technical_portfolio"
            }
            for indicator, portfolio_type in portfolio_indicators.items():
                if indicator in message_lower:
                    enhanced_entities["portfolio_type"] = portfolio_type
                    break

        if not enhanced_entities.get("document_purpose"):
            if any(term in message_lower for term in ["interview", "application", "apply"]):
                enhanced_entities["document_purpose"] = "job_application"

    elif intent == "update_preferences":
        # Extract preference changes
        preference_changes = {}

        # Location changes
        if any(term in message_lower for term in ["relocate", "move to", "willing to"]):
            location_match = re.search(r'(?:to|relocate to|move to)\s+([\w\s,]+?)(?:\s+(?:too|if|for|but)|$)', message_lower)
            if location_match:
                preference_changes["location"] = location_match.group(1).strip()

        # Work arrangement changes
        if "remote" in message_lower:
            if any(term in message_lower for term in ["forget", "no longer", "not just"]):
                preference_changes["work_arrangement"] = "not_remote_only"
            elif "remote" in message_lower and "friendly" in message_lower:
                preference_changes["work_arrangement"] = "remote_friendly"

        if preference_changes:
            enhanced_entities["preference_changes"] = preference_changes

    elif intent == "ask_clarification":
        # Extract clarification topic
        clarification_topics = {
            "series": "company_funding_stages",
            "culture": "company_culture",
            "product-market fit": "business_concepts",
            "difference": "concept_comparison",
            "engineering culture": "technical_culture"
        }

        for topic_key, topic_value in clarification_topics.items():
            if topic_key in message_lower:
                enhanced_entities["clarification_topic"] = topic_value
                break

    elif intent == "general_help":
        # Extract help area
        help_areas = {
            "career change": "career_transition",
            "stuck": "career_advancement",
            "best fit": "company_matching",
            "torn between": "decision_making",
            "europe": "location_guidance"
        }

        for help_key, help_value in help_areas.items():
            if help_key in message_lower:
                enhanced_entities["help_area"] = help_value
                break

    # Universal entity enhancements

    # Company size extraction - use target_company_type for consistency
    if not enhanced_entities.get("target_company_type") and not enhanced_entities.get("company_size"):
        size_patterns = {
            r'(\d+)[-\+]\s*(?:employees|people)': 'specific_size',
            r'startup|early.?stage': 'startup',
            r'scale.?up|series [abc]': 'scaleup',
            r'big tech|large|enterprise': 'large',
            r'mid.?sized|medium': 'medium',
            r'small|boutique': 'small'
        }

        for pattern, size_type in size_patterns.items():
            match = re.search(pattern, message_lower)
            if match:
                enhanced_entities["target_company_type"] = size_type
                if size_type == 'specific_size' and match.group(1):
                    enhanced_entities["company_size_number"] = match.group(1)
                break

    # Work arrangement extraction
    if not enhanced_entities.get("work_arrangement"):
        work_arrangements = {
            "remote": "remote",
            "hybrid": "hybrid",
            "office": "onsite",
            "flexible": "flexible",
            "work from home": "remote"
        }

        for arrangement_key, arrangement_value in work_arrangements.items():
            if arrangement_key in message_lower:
                enhanced_entities["work_arrangement"] = arrangement_value
                break

    return enhanced_entities


def detect_ambiguities(extracted_fields: Dict[str, Any], thread_id: str) -> List[Dict[str, Any]]:
    """
    Detect ambiguous terms in extracted fields and suggest clarifications.
    Returns list of ambiguity objects for downstream handling.
    """
    # Import from LLM module to avoid duplication
    from graph.components.extraction.extraction_llm import (
        AMBIGUOUS_ROLES,
        AMBIGUOUS_INDUSTRIES
    )

    ambiguities = []

    # Check role ambiguity
    current_role = extracted_fields.get("current_role", "")
    if current_role and isinstance(current_role, str):
        role_lower = current_role.lower().strip()
        if role_lower in AMBIGUOUS_ROLES:
            ambiguities.append({
                "field": "current_role",
                "ambiguous_value": current_role,
                "possible_values": AMBIGUOUS_ROLES[role_lower],
                "clarification_needed": f"What type of {role_lower} are you?",
                "strategy": "role_disambiguation"
            })

    # Check industry ambiguity
    target_industry = extracted_fields.get("target_industry", "")
    if target_industry and isinstance(target_industry, str):
        industry_lower = target_industry.lower().strip()
        if industry_lower in AMBIGUOUS_INDUSTRIES:
            ambiguities.append({
                "field": "target_industry",
                "ambiguous_value": target_industry,
                "possible_values": AMBIGUOUS_INDUSTRIES[industry_lower],
                "clarification_needed": f"Which specific area of {industry_lower}?",
                "strategy": "industry_disambiguation"
            })

    # Check for missing context (role without industry inference)
    if current_role and not target_industry and extracted_fields.get("intent") == "search_companies":
        ambiguities.append({
            "field": "target_industry",
            "ambiguous_value": None,
            "context": f"Role '{current_role}' mentioned but no industry inferred",
            "clarification_needed": f"What industry are you looking for companies in as a {current_role}?",
            "strategy": "missing_industry_inference"
        })

    if ambiguities:
        logger.debug(f"[{thread_id}] Detected ambiguities: {[a['field'] + ':' + str(a['ambiguous_value']) for a in ambiguities]}")

    return ambiguities


__all__ = [
    # Original functions
    'validate_extraction',
    'enhance_entity_extraction',
    'detect_ambiguities',
    # Phase 2 Hardening additions
    'validate_all_fields',
    'VALIDATION_CONFIG',
]
