# backend/graph/nodes/normalization/__init__.py
"""
Normalization Module - Single directory for all normalization-related code.

Structure:
- normalization.py: Main orchestrator (normalize_fields entry point)
- normalization_types.py: Constants and type definitions
- normalization_cached.py: High-performance cached lookups
- normalization_strategies.py: Strategy application and field processing
- normalization_llm.py: LLM-assisted normalization
- normalization_enrichment.py: Cross-industry enrichment
- normalization_completion.py: Phase 2 field completion and raw extraction processing
- normalization_anchor.py: Anchor management for multi-turn context (NEW)
"""

# Main entry point - same signature as original
from graph.components.normalization.normalization import normalize_fields

# Constants
from graph.components.normalization.normalization_types import (
    NORMALIZATION_STRATEGIES,
    FIELD_NORMALIZATION_RULES,
)

# Cached lookups
from graph.components.normalization.normalization_cached import (
    _get_cached_ontologies,
    process_cached_batch,
    fast_industry_lookup,
    fast_education_lookup,
    fast_profession_lookup,
    cached_location_normalization,
    cached_industry_normalization,
    cached_education_normalization,
    cached_profession_normalization,
    cached_skills_normalization,
    cached_normalization,
)

# Strategy functions
from graph.components.normalization.normalization_strategies import (
    _get_schema_manager,
    group_fields_by_strategy,
    process_strategy_batch,
    apply_normalization_strategy,
    schema_exact_normalization,
    schema_fuzzy_normalization,
    enum_normalization,
    geographic_normalization,
    company_name_normalization,
    skills_normalization,
    fallback_preservation,
    validate_normalized_field,
    apply_field_enhancements,
    normalize_single_field,
)

# LLM functions
from graph.components.normalization.normalization_llm import (
    llm_assisted_normalization,
    build_industry_normalization_prompt,
    build_location_normalization_prompt,
    build_company_type_normalization_prompt,
    build_generic_normalization_prompt,
)

# Enrichment functions
from graph.components.normalization.normalization_enrichment import (
    apply_cross_industry_enrichments,
    enrich_profession_with_industries,
    enrich_industry_with_related,
    enrich_education_with_career_paths,
)

# Completion functions
from graph.components.normalization.normalization_completion import (
    determine_field_name,
    normalize_raw_extractions,
    fill_missing_industry_from_profession,
    fill_missing_industry_from_education,
    fill_missing_profession_from_education,
    validate_normalized_fields_phase2,
)

# Anchor management (NEW - Phase 1 Hardening)
from graph.components.normalization.normalization_anchor import (
    AnchorState,
    AnchorDecision,
    AnchorManager,
    get_or_recover_active_context,
    INDUSTRY_SWITCH_PATTERNS,
    LOCATION_SWITCH_PATTERNS,
    ONTOLOGY_CONFIDENCE_THRESHOLD,
)


__all__ = [
    # Main entry point
    'normalize_fields',

    # Constants
    'NORMALIZATION_STRATEGIES',
    'FIELD_NORMALIZATION_RULES',

    # Cached lookups
    '_get_cached_ontologies',
    'process_cached_batch',
    'fast_industry_lookup',
    'fast_education_lookup',
    'fast_profession_lookup',
    'cached_location_normalization',
    'cached_industry_normalization',
    'cached_education_normalization',
    'cached_profession_normalization',
    'cached_skills_normalization',
    'cached_normalization',

    # Strategy functions
    '_get_schema_manager',
    'group_fields_by_strategy',
    'process_strategy_batch',
    'apply_normalization_strategy',
    'schema_exact_normalization',
    'schema_fuzzy_normalization',
    'enum_normalization',
    'geographic_normalization',
    'company_name_normalization',
    'skills_normalization',
    'fallback_preservation',
    'validate_normalized_field',
    'apply_field_enhancements',
    'normalize_single_field',

    # LLM functions
    'llm_assisted_normalization',
    'build_industry_normalization_prompt',
    'build_location_normalization_prompt',
    'build_company_type_normalization_prompt',
    'build_generic_normalization_prompt',

    # Enrichment functions
    'apply_cross_industry_enrichments',
    'enrich_profession_with_industries',
    'enrich_industry_with_related',
    'enrich_education_with_career_paths',

    # Completion functions
    'determine_field_name',
    'normalize_raw_extractions',
    'fill_missing_industry_from_profession',
    'fill_missing_industry_from_education',
    'fill_missing_profession_from_education',
    'validate_normalized_fields_phase2',

    # Anchor management (NEW)
    'AnchorState',
    'AnchorDecision',
    'AnchorManager',
    'get_or_recover_active_context',
    'INDUSTRY_SWITCH_PATTERNS',
    'LOCATION_SWITCH_PATTERNS',
    'ONTOLOGY_CONFIDENCE_THRESHOLD',
]
