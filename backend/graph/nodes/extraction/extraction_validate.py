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
"""

import re
import logging
from typing import Dict, Any, List

logger = logging.getLogger(__name__)

# Import known acronyms for validation
# These are imported lazily to avoid circular imports
KNOWN_ACRONYMS = None


def _get_known_acronyms():
    """Lazily load known acronyms to avoid circular imports."""
    global KNOWN_ACRONYMS
    if KNOWN_ACRONYMS is None:
        try:
            from graph.nodes.extraction.extraction_predetect import KNOWN_ACRONYMS as KA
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
    from graph.nodes.extraction.sanitize import sanitize_single_field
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
    except Exception as e:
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
    except Exception as e:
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
    from graph.nodes.extraction.extraction_llm import (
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
    'validate_extraction',
    'enhance_entity_extraction',
    'detect_ambiguities',
]
