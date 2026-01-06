# backend/graph/nodes/extraction/__init__.py
"""
Extraction Module - Single directory for all extraction-related code.

Structure:
- extraction.py: Main orchestrator (extract_with_gemini entry point)
- extraction_predetect.py: Pre-detection (acronyms, ontology terms)
- extraction_context.py: Context management (continuation, context building)
- extraction_llm.py: LLM functions (intent patterns, confidence, JSON parsing)
- extraction_validate.py: Validation (extraction validation, entity enhancement)
- extraction_postprocess.py: Post-processing (field mapping, state updates)
- extraction_dimensions.py: Dimension mapping (10-dimension analysis)
- sanitize.py: Field sanitization utilities
- types.py: Type definitions
"""

# Main entry point
from graph.components.extraction.extraction import extract_with_gemini

# Sanitization utilities (commonly used by other modules)
from graph.components.extraction.sanitize import (
    sanitize_extraction,
    sanitize_single_field,
    STRING_FIELDS,
)

# Pre-detection functions
from graph.components.extraction.extraction_predetect import (
    detect_known_acronyms,
    detect_terms_with_ontology,
    detect_raw_extractions,
    detect_career_transition,
    KNOWN_ACRONYMS,
    KNOWN_PHRASES,
    SPECIALIZED_TERMS,
)

# Context management
from graph.components.extraction.extraction_context import (
    detect_continuation_context,
    parse_conversation_context,
    build_extraction_context,
)

# LLM functions
from graph.components.extraction.extraction_llm import (
    detect_intent_patterns,
    calibrate_llm_confidence,
    parse_and_validate_json,
    repair_json_with_llm,
    INTENT_TAXONOMY,
    EXTRACTION_SCHEMA,
    CONFIDENCE_FACTORS,
    AMBIGUOUS_ROLES,
    AMBIGUOUS_INDUSTRIES,
)

# Validation functions
from graph.components.extraction.extraction_validate import (
    validate_extraction,
    enhance_entity_extraction,
    detect_ambiguities,
)

# Post-processing functions
from graph.components.extraction.extraction_postprocess import (
    clean_llm_response_value,
    map_entities_to_standard_fields,
    post_process_extraction,
    update_state_with_results,
    handle_empty_message,
    log_extraction_results,
    check_pending_clarifications,
    CONFIDENCE_THRESHOLDS,
)

# Dimension mapping
from graph.components.extraction.extraction_dimensions import (
    map_to_10_dimensions,
)

__all__ = [
    # Main entry point
    'extract_with_gemini',

    # Sanitization
    'sanitize_extraction',
    'sanitize_single_field',
    'STRING_FIELDS',

    # Pre-detection
    'detect_known_acronyms',
    'detect_terms_with_ontology',
    'detect_raw_extractions',
    'detect_career_transition',
    'KNOWN_ACRONYMS',
    'KNOWN_PHRASES',
    'SPECIALIZED_TERMS',

    # Context
    'detect_continuation_context',
    'parse_conversation_context',
    'build_extraction_context',

    # LLM
    'detect_intent_patterns',
    'calibrate_llm_confidence',
    'parse_and_validate_json',
    'repair_json_with_llm',
    'INTENT_TAXONOMY',
    'EXTRACTION_SCHEMA',
    'CONFIDENCE_FACTORS',
    'AMBIGUOUS_ROLES',
    'AMBIGUOUS_INDUSTRIES',

    # Validation
    'validate_extraction',
    'enhance_entity_extraction',
    'detect_ambiguities',

    # Post-processing
    'clean_llm_response_value',
    'map_entities_to_standard_fields',
    'post_process_extraction',
    'update_state_with_results',
    'handle_empty_message',
    'log_extraction_results',
    'check_pending_clarifications',
    'CONFIDENCE_THRESHOLDS',

    # Dimensions
    'map_to_10_dimensions',
]
