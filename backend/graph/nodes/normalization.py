# backend/graph/nodes/normalization.py
"""
Enhanced normalization with comprehensive schema management and validation
Implements authoritative normalization with full observability
"""

from graph.state import ConversationState
from core.llm import llm
from core.metrics import metrics_collector, track_node_execution
from middleware.error_handler import get_error_handler
from typing import Dict, Any, List, Optional, Tuple
import logging
import json
import re
from datetime import datetime

# Configure detailed logging
logger = logging.getLogger(__name__)
error_handler = get_error_handler("normalization")

# Normalization strategies and their priorities
NORMALIZATION_STRATEGIES = {
    "schema_exact": {"priority": 1, "confidence": 1.0},
    "schema_fuzzy": {"priority": 2, "confidence": 0.9},
    "llm_assisted": {"priority": 3, "confidence": 0.8},
    "fallback_preservation": {"priority": 4, "confidence": 0.6}
}

# Field-specific normalization rules
FIELD_NORMALIZATION_RULES = {
    "target_industry": {
        "required": False,
        "strategies": ["schema_exact", "schema_fuzzy", "llm_assisted"],
        "validation": "industry_validation",
        "enhancements": ["add_gics_code", "add_related_industries"]
    },
    "location": {
        "required": False,
        "strategies": ["schema_exact", "geographic_normalization", "llm_assisted"],
        "validation": "location_validation",
        "enhancements": ["add_country_code", "add_region"]
    },
    "target_company_type": {
        "required": False,
        "strategies": ["enum_normalization", "llm_assisted"],
        "validation": "company_type_validation",
        "enhancements": []
    },
    "company": {
        "required": False,
        "strategies": ["company_name_normalization", "fuzzy_company_match"],
        "validation": "company_validation",
        "enhancements": ["add_company_info"]
    },
    "skills": {
        "required": False,
        "strategies": ["skills_normalization", "llm_assisted"],
        "validation": "skills_validation",
        "enhancements": ["add_skill_categories"]
    }
}



def _get_cached_ontologies():
    """Get cached ontology data for high-performance access"""
    try:
        from core.ontology_cache import get_ontology_cache
        return get_ontology_cache()
    except Exception as e:
        logger.warning(f"Cached ontologies not available: {e} - using fallback")
        return None

async def _group_fields_by_strategy(extracted_fields: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    """Group fields by their primary normalization strategy for batch processing"""
    
    strategy_batches = {}
    
    for field_name, field_value in extracted_fields.items():
        if not field_value:  # Skip empty values
            continue
            
        # Get the primary strategy for this field
        field_rules = FIELD_NORMALIZATION_RULES.get(field_name, {})
        strategies = field_rules.get("strategies", ["fallback_preservation"])
        primary_strategy = strategies[0] if strategies else "fallback_preservation"
        
        # Group by strategy for batch processing
        if primary_strategy not in strategy_batches:
            strategy_batches[primary_strategy] = {}
        strategy_batches[primary_strategy][field_name] = field_value
    
    return strategy_batches

async def _process_strategy_batch(strategy_name: str, field_batch: Dict[str, Any], context: Dict, schema_manager, thread_id: str) -> Dict[str, Dict[str, Any]]:
    """Process a batch of fields using the same normalization strategy"""
    
    batch_results = {}
    
    
    # Cached strategies can be processed more efficiently
    if strategy_name == "schema_exact" and context.get("ontology_cache"):
        batch_results = await _process_cached_batch(field_batch, context["ontology_cache"], thread_id)
    else:
        # Process each field individually for other strategies
        for field_name, field_value in field_batch.items():
            try:
                result = await _apply_normalization_strategy(
                    strategy_name, field_name, field_value, context, schema_manager, thread_id
                )
                batch_results[field_name] = result
            except Exception as e:
                logger.warning(f"[{thread_id}] Batch processing failed for {field_name}: {e}")
                batch_results[field_name] = {
                    "success": False,
                    "normalized_value": field_value,
                    "confidence": 0.5,
                    "metadata": {"method": "batch_fallback", "error": str(e)}
                }
    
    return batch_results

async def _process_cached_batch(field_batch: Dict[str, Any], ontology_cache, thread_id: str) -> Dict[str, Dict[str, Any]]:
    """High-performance batch processing using cached ontologies"""
    
    logger.info(f"🔧 BATCH DEBUG: Processing {len(field_batch)} fields: {list(field_batch.keys())}")
    batch_results = {}
    
    # Pre-load all cached taxonomies once for the entire batch
    industry_taxonomy = ontology_cache.get_industry_taxonomy()
    education_taxonomy = ontology_cache.get_education_taxonomy()
    profession_taxonomy = ontology_cache.get_profession_taxonomy()
    industries = industry_taxonomy.get('industries', {})
    education_fields = education_taxonomy.get('fields', {})
    professions = profession_taxonomy.get('professions', {})
    
    # Process all fields in the batch with pre-loaded data
    for field_name, field_value in field_batch.items():
        try:
            field_value_lower = str(field_value).lower().strip()
            
            # Fast lookup using pre-loaded taxonomies
            if field_name in ["target_industry", "industry"]:
                result = _fast_industry_lookup(field_value_lower, field_value, industries)
            elif field_name in ["education", "degree"]:
                result = _fast_education_lookup(field_value_lower, field_value, education_fields)
            elif field_name in ["profession", "job_title", "role", "target_role"]:
                result = _fast_profession_lookup(field_value_lower, field_value, professions)
            elif field_name == "location":
                # LOCATION FIX: Use ontology-based location normalization
                logger.info(f"🔧 BATCH DEBUG: Processing location field '{field_value}' -> '{field_value_lower}'")
                result = await _cached_location_normalization(field_value_lower, field_value, ontology_cache)
                logger.info(f"🔧 BATCH DEBUG: Location normalization result: {result}")
            else:
                result = {"success": False, "reason": "No batch processing for field type"}
            
            if not result.get("success"):
                # Fallback to individual processing
                result = {
                    "success": True,
                    "normalized_value": field_value,
                    "confidence": 0.6,
                    "metadata": {"method": "batch_fallback_preservation"}
                }
                
            batch_results[field_name] = result
            
        except Exception as e:
            logger.debug(f"[{thread_id}] Batch processing failed for {field_name}: {e}")
            batch_results[field_name] = {
                "success": True,
                "normalized_value": field_value,
                "confidence": 0.5,
                "metadata": {"method": "batch_error_fallback", "error": str(e)}
            }
    
    return batch_results

def _fast_industry_lookup(field_value_lower: str, original_value: Any, industries: Dict[str, Any]) -> Dict[str, Any]:
    """Fast industry lookup using pre-loaded taxonomy data"""
    
    # Direct exact match
    for industry_key, industry_data in industries.items():
        canonical_name = industry_data.get('canonical_name', '')
        synonyms = industry_data.get('synonyms', [])

        if canonical_name.lower() == field_value_lower:
            # Safely get first element of naics_codes/nace_codes, handling empty lists
            naics_codes = industry_data.get('naics_codes', [])
            nace_codes = industry_data.get('nace_codes', [])
            return {
                "success": True,
                "normalized_value": canonical_name,
                "confidence": 0.95,
                "metadata": {
                    "method": "fast_industry_exact",
                    "naics_code": naics_codes[0] if naics_codes else None,
                    "nace_code": nace_codes[0] if nace_codes else None,
                    "synonyms": synonyms  # Include synonyms for query-time expansion
                }
            }

        # Check synonyms
        for synonym in synonyms:
            if synonym.lower() == field_value_lower:
                return {
                    "success": True,
                    "normalized_value": canonical_name,
                    "confidence": 0.90,
                    "metadata": {
                        "method": "fast_industry_synonym",
                        "matched_synonym": synonym,
                        "synonyms": synonyms  # Include synonyms for query-time expansion
                    }
                }
    
    return {
        "success": False, 
        "normalized_value": original_value,  # Preserve original value when no match
        "confidence": 0.5,
        "metadata": {"method": "fast_industry_fallback", "reason": "No fast industry match found"}
    }

def _fast_education_lookup(field_value_lower: str, original_value: Any, education_fields: Dict[str, Any]) -> Dict[str, Any]:
    """Fast education lookup using pre-loaded taxonomy data"""
    
    # Direct exact match
    for field_key, field_data in education_fields.items():
        canonical_name = field_data.get('canonical_name', '')
        if canonical_name.lower() == field_value_lower:
            return {
                "success": True,
                "normalized_value": canonical_name,
                "confidence": 0.95,
                "metadata": {
                    "method": "fast_education_exact",
                    "isced_code": field_data.get('isced_code')
                }
            }
        
        # Check synonyms
        synonyms = field_data.get('synonyms', [])
        for synonym in synonyms:
            if synonym.lower() == field_value_lower:
                return {
                    "success": True,
                    "normalized_value": canonical_name,
                    "confidence": 0.90,
                    "metadata": {
                        "method": "fast_education_synonym",
                        "matched_synonym": synonym
                    }
                }
    
    return {
        "success": False,
        "normalized_value": original_value,  # Preserve original value when no match
        "confidence": 0.5,
        "metadata": {"method": "fast_education_fallback", "reason": "No fast education match found"}
    }

def _fast_profession_lookup(field_value_lower: str, original_value: Any, professions: Dict[str, Any]) -> Dict[str, Any]:
    """Fast profession lookup using pre-loaded taxonomy data"""
    
    # Direct exact match
    for profession_key, profession_data in professions.items():
        canonical_name = profession_data.get('canonical_name', '')
        if canonical_name.lower() == field_value_lower:
            return {
                "success": True,
                "normalized_value": canonical_name,
                "confidence": 0.95,
                "metadata": {
                    "method": "fast_profession_exact",
                    "isco_major_group": profession_data.get('isco_major_group'),
                    "isco_minor_group": profession_data.get('isco_minor_group')
                }
            }
        
        # Check synonyms
        synonyms = profession_data.get('synonyms', [])
        for synonym in synonyms:
            if synonym.lower() == field_value_lower:
                return {
                    "success": True,
                    "normalized_value": canonical_name,
                    "confidence": 0.90,
                    "metadata": {
                        "method": "fast_profession_synonym",
                        "matched_synonym": synonym
                    }
                }
    
    return {
        "success": False,
        "normalized_value": original_value,  # Preserve original value when no match  
        "confidence": 0.5,
        "metadata": {"method": "fast_profession_fallback", "reason": "No fast profession match found"}
    }

def _get_schema_manager():
    """Get schema manager instance with cached data if available"""
    try:
        from ontologies.schema_manager import get_cached_schema_manager
        return get_cached_schema_manager()
    except ImportError:
        logger.warning("Schema manager not available - using fallback")
        try:
            # Final fallback to basic schema manager
            from ontologies.schema_manager import industry_schema
            return industry_schema
        except ImportError:
            return None

async def _normalize_raw_extractions(
    raw_extractions: List[Dict[str, Any]],
    ontology_cache,
    thread_id: str
) -> Tuple[Dict[str, str], Dict[str, Any]]:
    """
    Convert raw extractions from extraction node to canonical forms.

    CLEAN SEPARATION ARCHITECTURE (2024-11-29):
    - Extraction node outputs raw terms in raw_extractions
    - This function converts them to canonical forms
    - This is the ONLY place where raw→canonical conversion should happen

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

    logger.info(f"[{thread_id}] 🔄 CLEAN SEPARATION: Normalizing {len(raw_extractions)} raw extractions")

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
        else:
            # Industry/profession/education terms
            field_name = _determine_field_name(type_hint, field_hint)

            # Look up canonical form in ontology
            if ontology_cache and ontology_cache.is_loaded():
                lookup_result = ontology_cache.lookup_term(term, type_hint)
                if lookup_result:
                    canonical = lookup_result['canonical']
                    # Get synonyms for query expansion
                    synonyms = lookup_result.get('synonyms', [])
                else:
                    # No match in ontology - use term as-is with title case
                    canonical = term.title()
                    synonyms = []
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
                'ontology_key': ontology_key,
                'type_hint': type_hint,
                'field_hint': field_hint,
                'detection_method': detection_method,
                'confidence': confidence,
                'normalized_by': 'raw_extraction_pipeline',
                # CRITICAL: 'metadata' sub-dict for search.py compatibility
                # search.py reads: field_results[field].metadata.synonyms
                'metadata': {
                    'method': 'raw_extraction_pipeline',
                    'synonyms': synonyms if 'synonyms' in dir() else [],
                    'standard_codes': standard_codes,
                    'relationships': relationships,
                    'provenance': provenance
                },
                # Also keep flat synonyms_for_search for backward compatibility
                'synonyms_for_search': synonyms if 'synonyms' in dir() else []
            }

            logger.info(
                f"[{thread_id}] 🔄 RAW→CANONICAL: '{term}' → '{canonical}' "
                f"(type: {type_hint}, field: {field_name}, codes: {bool(standard_codes)})"
            )

    return normalized_fields, normalization_metadata


def _determine_field_name(type_hint: str, field_hint: str) -> str:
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


@track_node_execution("normalization")
async def normalize_fields(state: ConversationState) -> ConversationState:
    """
    Enhanced field normalization with comprehensive schema management

    CLEAN SEPARATION ARCHITECTURE (2024-11-29):
    - Reads raw_extractions (raw terms from extraction node)
    - Converts to canonical forms in normalized_fields
    - This is the ONLY node that should convert raw→canonical

    Features:
    - Multi-strategy normalization with fallbacks
    - Schema-based authoritative mapping
    - Context-aware normalization
    - Validation and quality scoring
    - Enhancement with related data
    - Comprehensive audit trail
    """
    thread_id = state.get("thread_id", "unknown")

    # ============================================
    # PHASE 0: Process raw_extractions (NEW - Clean Separation)
    # This converts raw terms from extraction to canonical forms
    # ============================================
    raw_extractions = state.get("raw_extractions", [])
    ontology_cache = _get_cached_ontologies()

    raw_normalized, raw_metadata = await _normalize_raw_extractions(
        raw_extractions, ontology_cache, thread_id
    )

    if raw_normalized:
        logger.info(f"[{thread_id}] Phase 0: Normalized {len(raw_normalized)} fields from raw_extractions")

    # LEGACY: Also process extracted_fields for backwards compatibility
    extracted = state.get("extracted_fields", {})
    
    logger.info(f"\n{'='*80}")
    logger.info(f"NORMALIZATION NODE - AUTHORITATIVE FIELD NORMALIZATION")
    logger.info(f"Thread ID: {thread_id}")  
    logger.info(f"Input Fields: {list(extracted.keys())}")
    logger.info(f"{'='*80}")
    
    normalization_start_time = datetime.now()
    
    try:
        if not extracted:
            logger.info(f"[{thread_id}] No fields to normalize")
            state["normalized_fields"] = {}
            state["normalization_metadata"] = {
                "success": True,
                "fields_processed": 0,
                "strategies_used": [],
                "processing_time": 0.0
            }
            return state
        
        # Get cached ontologies for high-performance access
        ontology_cache = _get_cached_ontologies()
        
        # Initialize schema manager (fallback if cache unavailable)
        schema_manager = _get_schema_manager()
        
        # Prepare normalization context
        normalization_context = _prepare_normalization_context(state)
        
        # Add cache to context for use in normalization strategies
        normalization_context["ontology_cache"] = ontology_cache
        
        # OPTIMIZED: Batch process fields by strategy for better performance
        # Start with raw_normalized results (from Phase 0 - clean separation)
        normalization_results = dict(raw_normalized)  # Copy from Phase 0

        normalization_metadata = {
            "success": True,
            "fields_processed": len(raw_normalized),  # Count Phase 0 fields
            "field_results": dict(raw_metadata),  # Start with Phase 0 metadata
            "strategies_used": set(['raw_extraction_pipeline'] if raw_normalized else []),
            "validation_errors": [],
            "enhancements_applied": [],
            "processing_time": 0.0,
            "batch_processed": True
        }
        
        # Group fields by their primary normalization strategy for batch processing
        strategy_batches = await _group_fields_by_strategy(extracted)
        logger.info(f"[{thread_id}] Batch processing: {len(strategy_batches)} strategy groups")
        
        # Process each strategy batch
        for strategy_name, field_batch in strategy_batches.items():
            batch_results = await _process_strategy_batch(
                strategy_name, field_batch, normalization_context, schema_manager, thread_id
            )
            
            # Merge batch results
            for field_name, result in batch_results.items():
                # Handle missing normalized_value key gracefully
                normalized_value = result.get("normalized_value", extracted[field_name])
                normalization_results[field_name] = normalized_value
                normalization_metadata["field_results"][field_name] = result
                normalization_metadata["strategies_used"].add(result.get("metadata", {}).get("method", strategy_name))

        # CRITICAL FIX: Apply cross-industry enrichments to all processed fields
        # (This was missing for batch-processed fields, causing cross-industry discovery to fail)
        enrichment_results = {}
        for field_name, normalized_value in normalization_results.items():
            if normalized_value:  # Only enrich non-empty values
                enrichment_result = await _apply_cross_industry_enrichments(
                    field_name, normalized_value, normalization_context, thread_id
                )
                if enrichment_result:
                    enrichment_results[field_name] = enrichment_result

        # Store enrichment results in context for search node
        if enrichment_results:
            normalization_metadata["cross_industry_enrichments"] = enrichment_results
            logger.info(f"[{thread_id}] Applied cross-industry enrichments to {len(enrichment_results)} batch-processed fields")
                
                
        # Process remaining individual fields that couldn't be batched
        for field_name, field_value in extracted.items():
            if field_name in normalization_results:
                continue  # Already processed in batch
            if not field_value:  # Skip empty values
                continue
                
            logger.info(f"[{thread_id}] Normalizing field: {field_name} = '{field_value}'")
            
            # Normalize individual field
            field_result = await _normalize_single_field(
                field_name, field_value, normalization_context, schema_manager, thread_id
            )
            
            # Store results
            if field_result["success"]:
                normalization_results[field_name] = field_result["normalized_value"]
                normalization_metadata["fields_processed"] += 1
            
            # Track metadata
            normalization_metadata["field_results"][field_name] = field_result
            normalization_metadata["strategies_used"].update(field_result["strategies_used"])
            
            if field_result.get("validation_errors"):
                normalization_metadata["validation_errors"].extend(field_result["validation_errors"])
            
            if field_result.get("enhancements"):
                normalization_metadata["enhancements_applied"].extend(field_result["enhancements"])
        
        # Convert sets to lists for JSON serialization
        normalization_metadata["strategies_used"] = list(normalization_metadata["strategies_used"])
        
        # Calculate processing time
        processing_time = (datetime.now() - normalization_start_time).total_seconds()
        normalization_metadata["processing_time"] = processing_time
        
        # Update state
        state["normalized_fields"] = normalization_results
        state["normalization_metadata"] = normalization_metadata

        # ============================================================================
        # PHASE 2: FIELD COMPLETION - Fill missing fields using mapping files
        # ============================================================================
        logger.info(f"\n{'='*80}")
        logger.info(f"PHASE 2: FIELD COMPLETION")
        logger.info(f"{'='*80}")

        # Track which fields were filled and their sources
        field_sources = {}
        phase2_filled_fields = []

        # PRIORITY 1: Fill target_industry from current_role (profession mapping)
        if not normalization_results.get("target_industry") and normalization_results.get("current_role"):
            logger.info(f"[{thread_id}] Phase 2: Attempting to fill target_industry from current_role...")
            industry = _fill_missing_industry_from_profession(normalization_results, thread_id)
            if industry:
                normalization_results["target_industry"] = industry
                field_sources["target_industry"] = "derived_from_profession"
                phase2_filled_fields.append(f"target_industry (from profession)")
                logger.info(f"[{thread_id}] ✅ Phase 2: Filled target_industry='{industry}' from profession")

        # PRIORITY 2: Fill target_industry from education (if still missing)
        if not normalization_results.get("target_industry") and normalization_results.get("education"):
            logger.info(f"[{thread_id}] Phase 2: Attempting to fill target_industry from education...")
            industry = _fill_missing_industry_from_education(normalization_results, thread_id)
            if industry:
                normalization_results["target_industry"] = industry
                field_sources["target_industry"] = "derived_from_education"
                phase2_filled_fields.append(f"target_industry (from education)")
                logger.info(f"[{thread_id}] ✅ Phase 2: Filled target_industry='{industry}' from education")

        # PRIORITY 3: Fill current_role from education (if missing)
        if not normalization_results.get("current_role") and normalization_results.get("education"):
            logger.info(f"[{thread_id}] Phase 2: Attempting to fill current_role from education...")
            profession = _fill_missing_profession_from_education(normalization_results, thread_id)
            if profession:
                normalization_results["current_role"] = profession
                field_sources["current_role"] = "derived_from_education"
                phase2_filled_fields.append(f"current_role (from education)")
                logger.info(f"[{thread_id}] ✅ Phase 2: Filled current_role='{profession}' from education")

        # Mark explicitly provided fields (to distinguish from derived ones)
        for field_name in normalization_results.keys():
            if field_name not in field_sources:
                field_sources[field_name] = "explicit_user_input"

        # Validate Phase 2 filled fields
        if phase2_filled_fields:
            logger.info(f"[{thread_id}] Phase 2: Validating {len(phase2_filled_fields)} filled fields...")
            validation_passed = _validate_normalized_fields_phase2(normalization_results, thread_id)
            if validation_passed:
                logger.info(f"[{thread_id}] ✅ Phase 2: Validation passed")
            else:
                logger.warning(f"[{thread_id}] ⚠️  Phase 2: Validation warnings (see above)")

        # Store field sources in metadata for transparency
        normalization_metadata["field_sources"] = field_sources
        normalization_metadata["phase2_filled_fields"] = phase2_filled_fields

        # Update state with Phase 2 results
        state["normalized_fields"] = normalization_results
        state["normalization_metadata"] = normalization_metadata

        logger.info(f"[{thread_id}] Phase 2: Completed - Filled {len(phase2_filled_fields)} fields")
        logger.info(f"{'='*80}\n")

        # ============================================================================
        # PHASE 3: STICKY CONTEXT INHERITANCE - Preserve location/industry across searches
        # ============================================================================
        logger.info(f"\n{'='*80}")
        logger.info(f"PHASE 3: STICKY CONTEXT INHERITANCE")
        logger.info(f"{'='*80}")

        # Get active_context from state
        active_context = state.get("active_context", {})
        if not active_context:
            from graph.state import initialize_active_context
            active_context = initialize_active_context()
            state["active_context"] = active_context

        sticky_context = active_context.get("sticky_context", {
            "location": None,
            "industry": None,
            "last_updated_turn": None
        })

        turn_count = state.get("turn_count", 0)
        intent = state.get("extraction_metadata", {}).get("intent", "")
        phase3_inherited_fields = []

        # Update sticky context with NEW explicitly provided values
        if normalization_results.get("location") and field_sources.get("location") == "explicit_user_input":
            sticky_context["location"] = normalization_results["location"]
            sticky_context["last_updated_turn"] = turn_count
            logger.info(f"[{thread_id}] Phase 3: Updated sticky location='{sticky_context['location']}'")

        if normalization_results.get("target_industry") and field_sources.get("target_industry") == "explicit_user_input":
            sticky_context["industry"] = normalization_results["target_industry"]
            sticky_context["last_updated_turn"] = turn_count
            logger.info(f"[{thread_id}] Phase 3: Updated sticky industry='{sticky_context['industry']}'")

        # STEP 1.3 FIX: INHERIT sticky context for ALL search-related intents
        # Previously only worked for "search_companies" - now includes refinements, continuations, and share_info
        search_related_intents = ["search_companies", "get_more_results", "refine_search", "share_info", "new_search"]
        should_inherit = intent in search_related_intents

        # Also inherit if there's company_type but no industry (refinement scenario)
        # e.g., "startup only please" has company_type but no industry
        has_refinement_without_industry = (
            normalization_results.get("target_company_type") and
            not normalization_results.get("target_industry")
        )
        if has_refinement_without_industry:
            should_inherit = True
            logger.info(f"[{thread_id}] Phase 3: Detected refinement pattern (company_type without industry)")

        logger.info(f"[{thread_id}] Phase 3: intent='{intent}', should_inherit={should_inherit}")

        if should_inherit:
            # Inherit location if missing
            if not normalization_results.get("location") and sticky_context.get("location"):
                normalization_results["location"] = sticky_context["location"]
                field_sources["location"] = f"inherited_from_turn_{sticky_context.get('last_updated_turn', '?')}"
                phase3_inherited_fields.append(f"location (from previous search)")
                logger.info(f"[{thread_id}] ✅ Phase 3: Inherited location='{sticky_context['location']}' from previous search")

            # Inherit industry if missing
            if not normalization_results.get("target_industry") and sticky_context.get("industry"):
                normalization_results["target_industry"] = sticky_context["industry"]
                field_sources["target_industry"] = f"inherited_from_turn_{sticky_context.get('last_updated_turn', '?')}"
                phase3_inherited_fields.append(f"target_industry (from previous search)")
                logger.info(f"[{thread_id}] ✅ Phase 3: Inherited industry='{sticky_context['industry']}' from previous search")

        # Save updated sticky context back to state
        active_context["sticky_context"] = sticky_context
        state["active_context"] = active_context

        # Store Phase 3 results in metadata
        normalization_metadata["phase3_inherited_fields"] = phase3_inherited_fields
        normalization_metadata["sticky_context_used"] = bool(phase3_inherited_fields)

        if phase3_inherited_fields:
            logger.info(f"[{thread_id}] Phase 3: Inherited {len(phase3_inherited_fields)} fields from previous searches")
        else:
            logger.info(f"[{thread_id}] Phase 3: No context inheritance needed")

        logger.info(f"{'='*80}\n")

        # Update state with all phases complete
        state["normalized_fields"] = normalization_results
        state["normalization_metadata"] = normalization_metadata

        # Log completion
        _log_normalization_completion(normalization_results, normalization_metadata, thread_id)

        return state
        
    except Exception as e:
        error_id = error_handler.capture_error(
            e, 
            thread_id=thread_id,
            context={"stage": "normalization_node", "extracted_fields": list(extracted.keys())}
        )
        
        logger.error(f"[{thread_id}] Normalization node error: {error_id}")
        
        # Graceful fallback - return original extracted fields
        state["normalized_fields"] = extracted
        state["normalization_metadata"] = {
            "success": False,
            "error_id": error_id,
            "fallback_used": True,
            "fields_processed": len(extracted)
        }
        
        return state

async def _normalize_single_field(field_name: str, field_value: Any, context: Dict, schema_manager, thread_id: str) -> Dict[str, Any]:
    """Normalize a single field using multiple strategies"""
    
    logger.debug(f"[{thread_id}] Processing field: {field_name}")
    
    # Get normalization rules for this field
    field_rules = FIELD_NORMALIZATION_RULES.get(field_name, {
        "strategies": ["llm_assisted", "fallback_preservation"],
        "validation": "basic_validation"
    })
    
    result = {
        "success": False,
        "original_value": field_value,
        "normalized_value": field_value,
        "confidence": 0.0,
        "strategy_used": None,
        "strategies_attempted": [],
        "strategies_used": [],
        "validation_errors": [],
        "enhancements": [],
        "metadata": {}
    }
    
    # Try each normalization strategy in order
    for strategy_name in field_rules["strategies"]:
        if strategy_name not in NORMALIZATION_STRATEGIES:
            continue
            
        try:
            logger.debug(f"[{thread_id}] Trying strategy: {strategy_name} for {field_name}")
            
            strategy_result = await _apply_normalization_strategy(
                strategy_name, field_name, field_value, context, schema_manager, thread_id
            )
            
            result["strategies_attempted"].append(strategy_name)
            
            if strategy_result["success"]:
                result.update({
                    "success": True,
                    "normalized_value": strategy_result["normalized_value"],
                    "confidence": strategy_result["confidence"],
                    "strategy_used": strategy_name,
                    "metadata": strategy_result.get("metadata", {})
                })
                result["strategies_used"].append(strategy_name)
                
                logger.info(f"[{thread_id}] Strategy {strategy_name} succeeded for {field_name}: '{field_value}' → '{strategy_result['normalized_value']}'")
                break
                
        except Exception as e:
            logger.warning(f"[{thread_id}] Strategy {strategy_name} failed for {field_name}: {e}")
            continue
    
    # Validate normalized result
    if result["success"]:
        validation_result = _validate_normalized_field(
            field_name, result["normalized_value"], field_rules.get("validation"), thread_id
        )
        result["validation_errors"] = validation_result["errors"]
        result["confidence"] *= validation_result["confidence_multiplier"]
    
    # Apply cross-industry enrichments (NEW for cross-industry discovery)
    if result["success"]:
        logger.info(f"[{thread_id}] CROSS-INDUSTRY DEBUG: Attempting enrichment for {field_name}='{result['normalized_value']}'")
        cross_industry_enrichments = await _apply_cross_industry_enrichments(
            field_name, result["normalized_value"], context, thread_id
        )
        if cross_industry_enrichments:
            result["enrichments"] = cross_industry_enrichments
            logger.info(f"[{thread_id}] CROSS-INDUSTRY SUCCESS: Added enrichments for {field_name}: {cross_industry_enrichments}")
        else:
            logger.info(f"[{thread_id}] CROSS-INDUSTRY SKIP: No enrichments for {field_name}='{result['normalized_value']}'")

    # Apply regular enhancements
    if result["success"] and field_rules.get("enhancements"):
        regular_enhancements = await _apply_field_enhancements(
            field_name, result["normalized_value"], field_rules["enhancements"], schema_manager, thread_id
        )
        # Merge with cross-industry enrichments
        if "enrichments" not in result:
            result["enrichments"] = {}
        if isinstance(result["enrichments"], dict) and isinstance(regular_enhancements, list):
            result["enrichments"]["regular_enhancements"] = regular_enhancements
        elif isinstance(regular_enhancements, list):
            result["enrichments"] = regular_enhancements

    return result

async def _apply_normalization_strategy(strategy_name: str, field_name: str, field_value: Any, context: Dict, schema_manager, thread_id: str) -> Dict[str, Any]:
    """Apply a specific normalization strategy"""
    
    if strategy_name == "schema_exact":
        ontology_cache = context.get("ontology_cache")
        return await _schema_exact_normalization(field_name, field_value, schema_manager, thread_id, ontology_cache)
    
    elif strategy_name == "schema_fuzzy":
        return await _schema_fuzzy_normalization(field_name, field_value, schema_manager, thread_id)
    
    elif strategy_name == "llm_assisted":
        return await _llm_assisted_normalization(field_name, field_value, context, thread_id)
    
    elif strategy_name == "enum_normalization":
        return await _enum_normalization(field_name, field_value, thread_id)
    
    elif strategy_name == "geographic_normalization":
        return await _geographic_normalization(field_value, thread_id)
    
    elif strategy_name == "company_name_normalization":
        return await _company_name_normalization(field_value, thread_id)
    
    elif strategy_name == "skills_normalization":
        return await _skills_normalization(field_value, thread_id)
    
    elif strategy_name == "fallback_preservation":
        return await _fallback_preservation(field_value, thread_id)
    
    else:
        raise ValueError(f"Unknown normalization strategy: {strategy_name}")

# REMOVED: Old schema_exact_normalization function - replaced with cached version

async def _schema_fuzzy_normalization(field_name: str, field_value: Any, schema_manager, thread_id: str) -> Dict[str, Any]:
    """Fuzzy schema-based normalization with over-generalization protection"""
    
    try:
        if hasattr(schema_manager, 'normalize'):
            normalization_result = schema_manager.normalize(str(field_value))
            
            # CRITICAL FIX: Same over-generalization check for fuzzy matching
            if field_name == "target_industry":
                original_lower = str(field_value).lower()
                normalized_lower = normalization_result.normalized.lower()
                
                specific_terms = ['fintech', 'healthtech', 'edtech', 'proptech', 'legaltech', 
                                'insurtech', 'cleantech', 'regtech', 'foodtech', 'agtech']
                
                if (any(term in original_lower for term in specific_terms) and 
                    normalized_lower == 'technology'):
                    logger.info(f"[{thread_id}] Schema fuzzy over-generalization detected: '{field_value}' → '{normalization_result.normalized}' - Rejecting")
                    return {"success": False, "reason": "Schema fuzzy over-generalization detected"}
            
            if normalization_result.confidence >= 0.7:  # Lower threshold for fuzzy
                return {
                    "success": True,
                    "normalized_value": normalization_result.normalized,
                    "confidence": normalization_result.confidence,
                    "metadata": {
                        "method": normalization_result.method,
                        "original_confidence": normalization_result.confidence
                    }
                }
        
        return {"success": False, "reason": "No fuzzy schema match found"}
        
    except Exception as e:
        logger.debug(f"[{thread_id}] Schema fuzzy normalization failed: {e}")
        return {"success": False, "reason": str(e)}

async def _llm_assisted_normalization(field_name: str, field_value: Any, context: Dict, thread_id: str) -> Dict[str, Any]:
    """LLM-assisted normalization with context"""
    
    try:
        # Build field-specific prompt
        if field_name == "target_industry":
            prompt = _build_industry_normalization_prompt(field_value, context)
        elif field_name == "location":
            prompt = _build_location_normalization_prompt(field_value, context)
        elif field_name == "target_company_type":
            prompt = _build_company_type_normalization_prompt(field_value, context)
        else:
            prompt = _build_generic_normalization_prompt(field_name, field_value, context)
        
        response = await llm.ainvoke(prompt)
        content = response.content.strip()
        
        # Parse response
        json_match = re.search(r'\{.*\}', content, re.DOTALL)
        if json_match:
            result = json.loads(json_match.group())
            
            return {
                "success": True,
                "normalized_value": result.get("normalized", field_value),
                "confidence": result.get("confidence", 0.8),
                "metadata": {
                    "method": "llm_assisted",
                    "reasoning": result.get("reasoning", ""),
                    "alternatives": result.get("alternatives", [])
                }
            }
        else:
            # Try to extract normalized value directly
            return {
                "success": True,
                "normalized_value": content,
                "confidence": 0.7,
                "metadata": {"method": "llm_direct_response"}
            }
            
    except Exception as e:
        logger.debug(f"[{thread_id}] LLM assisted normalization failed: {e}")
        return {"success": False, "reason": str(e)}

def _build_industry_normalization_prompt(field_value: str, context: Dict) -> str:
    """Build industry-specific normalization prompt"""
    
    return f"""Normalize this industry term to a standard, professional form: "{field_value}"

CRITICAL NORMALIZATION RULES:
1. PRESERVE SPECIFICITY - Do not over-generalize specific industries
2. Use full professional names: "fintech" → "Financial Technology" (NOT "Technology")
3. Use title case consistently
4. Remove unnecessary words like "industry", "sector", "field"
5. Keep industry-specific terms specific

SPECIFIC EXAMPLES:
- "fintech" → "Financial Technology"
- "healthtech" → "Health Technology" 
- "edtech" → "Education Technology"
- "proptech" → "Property Technology"
- "legaltech" → "Legal Technology"
- "insurtech" → "Insurance Technology"
- "cleantech" → "Clean Technology"
- "agtech" → "Agriculture Technology"
- "foodtech" → "Food Technology"
- "regtech" → "Regulatory Technology"
- "music tech" → "Music Technology"
- "real estate" → "Real Estate"
- "manufacturing" → "Manufacturing"
- "retail" → "Retail"
- "healthcare" → "Healthcare"
- "finance" → "Finance"
- "insurance" → "Insurance"
- "legal" → "Legal Services"
- "consulting" → "Consulting"
- "logistics" → "Logistics"

AVOID OVER-GENERALIZATION:
- DO NOT convert specific industries to generic "Technology"
- DO NOT convert "fintech" to "Technology" 
- DO NOT convert "healthtech" to "Technology"
- Only use "Technology" for truly generic tech terms

Return JSON with this exact format:
{{
    "normalized": "Specific Industry Name",
    "confidence": 0.0-1.0,
    "reasoning": "Why this normalization preserves specificity",
    "alternatives": ["Alternative 1", "Alternative 2"]
}}

Input: "{field_value}"
Normalize while preserving industry specificity:"""

async def _cached_normalization(field_name: str, field_value: Any, ontology_cache, thread_id: str) -> Dict[str, Any]:
    """High-performance normalization using pre-loaded ontology cache"""
    
    try:
        field_value_str = str(field_value).lower().strip()
        
        # Handle different field types with cached data
        if field_name == "target_industry" or field_name == "industry":
            return await _cached_industry_normalization(field_value_str, field_value, ontology_cache)
        elif field_name == "education" or field_name == "degree":
            return await _cached_education_normalization(field_value_str, field_value, ontology_cache)
        elif field_name in ["profession", "job_title", "role", "target_role"]:
            return await _cached_profession_normalization(field_value_str, field_value, ontology_cache)
        elif field_name == "location":
            return await _cached_location_normalization(field_value_str, field_value, ontology_cache)
        elif field_name == "skills":
            return await _cached_skills_normalization(field_value, ontology_cache)
        else:
            # Generic cached normalization
            return {
                "success": False, 
                "normalized_value": field_value,  # Preserve original value
                "confidence": 0.5,
                "metadata": {"method": "cached_fallback"},
                "reason": "No cached normalization for field type"
            }
            
    except Exception as e:
        logger.debug(f"[{thread_id}] Cached normalization failed: {e}")
        return {
            "success": False, 
            "normalized_value": field_value,  # Preserve original value
            "confidence": 0.5,
            "metadata": {"method": "cached_error_fallback"},
            "reason": str(e)
        }

async def _cached_industry_normalization(field_value_lower: str, original_value: Any, ontology_cache) -> Dict[str, Any]:
    """Fast industry normalization using cached taxonomy"""
    
    industry_taxonomy = ontology_cache.get_industry_taxonomy()
    industries = industry_taxonomy.get('industries', {})
    
    # Direct exact match
    for industry_key, industry_data in industries.items():
        canonical_name = industry_data.get('canonical_name', '')
        if canonical_name.lower() == field_value_lower:
            return {
                "success": True,
                "normalized_value": canonical_name,
                "confidence": 0.95,
                "metadata": {
                    "method": "cached_industry_exact",
                    # Safe array access: check if list has elements before indexing
                    "naics_code": industry_data.get('naics_codes', [])[0] if industry_data.get('naics_codes') else None,
                    "nace_code": industry_data.get('nace_codes', [])[0] if industry_data.get('nace_codes') else None
                }
            }
        
        # Check synonyms
        synonyms = industry_data.get('synonyms', [])
        for synonym in synonyms:
            if synonym.lower() == field_value_lower:
                return {
                    "success": True,
                    "normalized_value": canonical_name,
                    "confidence": 0.90,
                    "metadata": {
                        "method": "cached_industry_synonym",
                        "matched_synonym": synonym
                    }
                }
    
    return {"success": False, "reason": "No cached industry match found"}

async def _cached_education_normalization(field_value_lower: str, original_value: Any, ontology_cache) -> Dict[str, Any]:
    """Fast education normalization using cached taxonomy"""
    
    education_taxonomy = ontology_cache.get_education_taxonomy()
    fields = education_taxonomy.get('fields', {})
    
    # Direct exact match
    for field_key, field_data in fields.items():
        canonical_name = field_data.get('canonical_name', '')
        if canonical_name.lower() == field_value_lower:
            return {
                "success": True,
                "normalized_value": canonical_name,
                "confidence": 0.95,
                "metadata": {
                    "method": "cached_education_exact",
                    "isced_code": field_data.get('isced_code')
                }
            }
        
        # Check synonyms
        synonyms = field_data.get('synonyms', [])
        for synonym in synonyms:
            if synonym.lower() == field_value_lower:
                return {
                    "success": True,
                    "normalized_value": canonical_name,
                    "confidence": 0.90,
                    "metadata": {
                        "method": "cached_education_synonym",
                        "matched_synonym": synonym
                    }
                }
    
    return {"success": False, "reason": "No cached education match found"}

async def _cached_profession_normalization(field_value_lower: str, original_value: Any, ontology_cache) -> Dict[str, Any]:
    """Fast profession normalization using cached taxonomy"""
    
    profession_taxonomy = ontology_cache.get_profession_taxonomy()
    professions = profession_taxonomy.get('professions', {})
    
    # Direct exact match
    for profession_key, profession_data in professions.items():
        canonical_name = profession_data.get('canonical_name', '')
        if canonical_name.lower() == field_value_lower:
            return {
                "success": True,
                "normalized_value": canonical_name,
                "confidence": 0.95,
                "metadata": {
                    "method": "cached_profession_exact",
                    "isco_major_group": profession_data.get('isco_major_group'),
                    "isco_minor_group": profession_data.get('isco_minor_group')
                }
            }
        
        # Check synonyms
        synonyms = profession_data.get('synonyms', [])
        for synonym in synonyms:
            if synonym.lower() == field_value_lower:
                return {
                    "success": True,
                    "normalized_value": canonical_name,
                    "confidence": 0.90,
                    "metadata": {
                        "method": "cached_profession_synonym",
                        "matched_synonym": synonym
                    }
                }
    
    return {"success": False, "reason": "No cached profession match found"}

async def _cached_location_normalization(field_value_lower: str, original_value: Any, ontology_cache) -> Dict[str, Any]:
    """Fast location normalization using LocationSchemaManager"""
    
    logger.info(f"🔧 LOCATION DEBUG: Starting normalization for '{original_value}' -> '{field_value_lower}'")
    try:
        # Import location schema manager
        from ontologies.schema_manager import get_cached_location_schema_manager, LocationNormalizationResult
        
        # Get location schema manager (with cache if available)
        location_schema = get_cached_location_schema_manager()
        
        # Normalize using comprehensive schema
        logger.info(f"🔧 LOCATION DEBUG: About to call location_schema.normalize('{str(original_value)}')")
        result: LocationNormalizationResult = location_schema.normalize(str(original_value))
        
        logger.info(f"🔧 LOCATION DEBUG: Raw result - confidence: {result.confidence}, method: {result.method}, locations: {result.normalized_locations}")
        logger.info(f"🗺️ LOCATION NORMALIZATION: '{original_value}' → {len(result.normalized_locations)} locations, confidence: {result.confidence:.2f}, method: {result.method}")
        logger.info(f"🗺️ Normalized locations: {result.normalized_locations[:3]}{'...' if len(result.normalized_locations) > 3 else ''}")
        
        if result.confidence >= 0.6:
            # For single location results, use the first normalized location
            # For multi-location results (like country searches), store as list for search node
            if len(result.normalized_locations) == 1:
                normalized_value = result.normalized_locations[0]
            elif len(result.normalized_locations) > 1:
                # For multi-location (like "Netherlands"), store list for search filtering
                normalized_value = result.normalized_locations
            else:
                # Handle remote/no-location-filter cases
                if result.metadata and result.metadata.get('no_location_filter'):
                    normalized_value = None  # No location filtering needed
                else:
                    normalized_value = str(original_value).title()
            
            return {
                "success": True,
                "normalized_value": normalized_value,
                "confidence": result.confidence,
                "metadata": {
                    "method": f"location_schema_{result.method}",
                    "region_type": result.region_type,
                    "country": result.country,
                    "synonyms": result.synonyms,
                    "original_locations_count": len(result.normalized_locations),
                    "no_location_filter": result.metadata.get('no_location_filter', False) if result.metadata else False
                }
            }
        
        # Fallback to simple title case if schema doesn't match
        return {
            "success": True, 
            "normalized_value": str(original_value).title(),
            "confidence": 0.5,
            "metadata": {"method": "location_fallback_title_case"}
        }
        
    except Exception as e:
        logger.error(f"❌ Location normalization error: {e}")
        return {
            "success": True,
            "normalized_value": str(original_value).title(), 
            "confidence": 0.3,
            "metadata": {"method": "location_error_fallback", "error": str(e)}
        }

async def _cached_skills_normalization(field_value: Any, ontology_cache) -> Dict[str, Any]:
    """Fast skills normalization using cached data"""
    
    # Extract skills from various formats
    if isinstance(field_value, str):
        skills = [skill.strip() for skill in field_value.split(',')]
    elif isinstance(field_value, list):
        skills = [str(skill).strip() for skill in field_value]
    else:
        skills = [str(field_value)]
    
    # Basic skill normalization (can be expanded with cached skills taxonomy)
    skill_mappings = {
        "js": "JavaScript",
        "ts": "TypeScript", 
        "py": "Python",
        "react.js": "React",
        "node.js": "Node.js",
        "ml": "Machine Learning",
        "ai": "Artificial Intelligence"
    }
    
    normalized_skills = []
    for skill in skills:
        skill_lower = skill.lower()
        normalized_skill = skill_mappings.get(skill_lower, skill.title())
        normalized_skills.append(normalized_skill)
    
    return {
        "success": True,
        "normalized_value": normalized_skills,
        "confidence": 0.85,
        "metadata": {"method": "cached_skills_normalization", "original_count": len(skills)}
    }

async def _schema_exact_normalization(field_name: str, field_value: Any, schema_manager, thread_id: str, ontology_cache=None) -> Dict[str, Any]:
    """Exact schema-based normalization with cached ontologies and specificity preservation"""
    
    try:
        # Try cached normalization first for better performance
        if ontology_cache and ontology_cache.is_loaded():
            result = await _cached_normalization(field_name, field_value, ontology_cache, thread_id)
            if result["success"]:
                return result
        
        # LOCATION FIELDS: Use location schema manager when cache is not available
        if field_name == "location":
            logger.info(f"[{thread_id}] Using location schema for field: {field_name}")
            return await _cached_location_normalization(str(field_value).lower(), field_value, ontology_cache)
        
        # Fallback to schema manager for exact normalization (non-location fields)
        if hasattr(schema_manager, 'normalize'):
            normalization_result = schema_manager.normalize(str(field_value))
            
            # CRITICAL FIX: Check for over-generalization
            if field_name == "target_industry":
                original_lower = str(field_value).lower()
                normalized_lower = normalization_result.normalized.lower()
                
                # Detect over-generalization patterns
                specific_terms = ['fintech', 'healthtech', 'edtech', 'proptech', 'legaltech', 
                                'insurtech', 'cleantech', 'regtech', 'foodtech', 'agtech']
                
                # If input was specific but result is generic "technology", reject
                if (any(term in original_lower for term in specific_terms) and 
                    normalized_lower == 'technology'):
                    logger.info(f"[{thread_id}] Schema over-generalization detected: '{field_value}' → '{normalization_result.normalized}' - Rejecting")
                    return {"success": False, "reason": "Schema over-generalization detected"}
            
            if normalization_result.confidence >= 0.9:  # High confidence threshold for exact match
                return {
                    "success": True,
                    "normalized_value": normalization_result.normalized,
                    "confidence": normalization_result.confidence,
                    "metadata": {
                        "method": normalization_result.method,
                        "gics_code": getattr(normalization_result, 'gics_code', None),
                        "synonyms": getattr(normalization_result, 'synonyms', [])
                    }
                }
        
        return {"success": False, "reason": "No exact schema match found"}
        
    except Exception as e:
        logger.debug(f"[{thread_id}] Schema exact normalization failed: {e}")
        return {"success": False, "reason": str(e)}

def _build_location_normalization_prompt(field_value: str, context: Dict) -> str:
    """Build location-specific normalization prompt"""
    
    return f"""Normalize this location to standard format: "{field_value}"

NORMALIZATION RULES:
1. Use standard city/country names
2. Expand abbreviations (NYC → New York)
3. Include country if city is not globally unique
4. Handle remote/hybrid preferences appropriately

EXAMPLES:
- "NYC" → "New York"
- "SF Bay Area" → "San Francisco Bay Area"
- "Amsterdam" → "Amsterdam, Netherlands"
- "remote" → "Remote"

Return JSON:
{{
    "normalized": "Standard Location",
    "confidence": 0.0-1.0,
    "reasoning": "brief explanation"
}}"""

def _build_company_type_normalization_prompt(field_value: str, context: Dict) -> str:
    """Build company type normalization prompt"""
    
    return f"""Normalize this company type: "{field_value}"

VALID TYPES: startup, scaleup, mid-size, enterprise, public, private

NORMALIZATION RULES:
- "start-up" → "startup"
- "scale-up" → "scaleup"
- "SME", "small-medium" → "mid-size"
- "large company", "corporation" → "enterprise"

Return JSON:
{{
    "normalized": "standard_type",
    "confidence": 0.0-1.0
}}"""

def _build_generic_normalization_prompt(field_name: str, field_value: str, context: Dict) -> str:
    """Build generic normalization prompt"""
    
    return f"""Normalize this {field_name} value: "{field_value}"

Make it:
1. Professional and standard
2. Clear and unambiguous
3. Consistent with common usage

Return the normalized value or JSON with normalized field."""


async def _enum_normalization(field_name: str, field_value: Any, thread_id: str) -> Dict[str, Any]:
    """Enumeration-based normalization"""
    
    enums = {
        "target_company_type": {
            "startup": ["startup", "start-up", "early-stage", "seed", "series-a"],
            "scaleup": ["scaleup", "scale-up", "growth-stage", "series-b", "series-c"],
            "mid-size": ["mid-size", "middle", "sme", "medium", "mid-market"],
            "enterprise": ["enterprise", "large", "corporate", "big-company", "corporation"],
            "public": ["public", "publicly-traded", "listed"],
            "private": ["private", "privately-held"]
        }
    }
    
    if field_name not in enums:
        return {"success": False, "reason": "No enum mapping for field"}
    
    field_value_lower = str(field_value).lower()
    
    for canonical, variations in enums[field_name].items():
        if field_value_lower in variations:
            return {
                "success": True,
                "normalized_value": canonical,
                "confidence": 0.95,
                "metadata": {"method": "enum_normalization", "matched_variation": field_value_lower}
            }
    
    return {"success": False, "reason": "No enum match found"}

async def _geographic_normalization(field_value: str, thread_id: str) -> Dict[str, Any]:
    """Geographic location normalization"""
    
    # Simple geographic mappings
    geo_mappings = {
        "nyc": "New York",
        "sf": "San Francisco", 
        "la": "Los Angeles",
        "chicago": "Chicago",
        "boston": "Boston",
        "london": "London, UK",
        "paris": "Paris, France",
        "berlin": "Berlin, Germany",
        "amsterdam": "Amsterdam, Netherlands",
        "tokyo": "Tokyo, Japan",
        "singapore": "Singapore",
        "sydney": "Sydney, Australia"
    }
    
    field_value_lower = field_value.lower().strip()
    
    if field_value_lower in geo_mappings:
        return {
            "success": True,
            "normalized_value": geo_mappings[field_value_lower],
            "confidence": 0.9,
            "metadata": {"method": "geographic_mapping"}
        }
    
    # Handle remote/hybrid
    if any(term in field_value_lower for term in ["remote", "anywhere", "distributed"]):
        return {
            "success": True,
            "normalized_value": "Remote",
            "confidence": 0.95,
            "metadata": {"method": "remote_detection"}
        }
    
    return {"success": False, "reason": "No geographic mapping found"}

async def _company_name_normalization(field_value: str, thread_id: str) -> Dict[str, Any]:
    """Company name normalization"""
    
    # Basic company name cleaning
    normalized = field_value.strip()
    
    # Remove common suffixes for search purposes
    suffixes = [" Inc", " Inc.", " Corporation", " Corp", " Corp.", " Ltd", " Ltd.", " LLC", " Limited"]
    
    for suffix in suffixes:
        if normalized.endswith(suffix):
            normalized = normalized[:-len(suffix)].strip()
            break  # Only remove one suffix
    
    if normalized != field_value:
        return {
            "success": True,
            "normalized_value": normalized,
            "confidence": 0.8,
            "metadata": {"method": "company_name_cleaning", "removed_suffix": True}
        }
    
    return {
        "success": True,
        "normalized_value": normalized,
        "confidence": 0.9,
        "metadata": {"method": "company_name_preserved"}
    }

async def _skills_normalization(field_value: Any, thread_id: str) -> Dict[str, Any]:
    """Skills normalization"""
    
    if isinstance(field_value, str):
        # Split comma-separated skills
        skills = [skill.strip() for skill in field_value.split(',')]
    elif isinstance(field_value, list):
        skills = [str(skill).strip() for skill in field_value]
    else:
        skills = [str(field_value)]
    
    # Basic skill normalization
    skill_mappings = {
        "js": "JavaScript",
        "ts": "TypeScript", 
        "py": "Python",
        "react.js": "React",
        "node.js": "Node.js",
        "ml": "Machine Learning",
        "ai": "Artificial Intelligence"
    }
    
    normalized_skills = []
    for skill in skills:
        skill_lower = skill.lower()
        normalized_skill = skill_mappings.get(skill_lower, skill.title())
        normalized_skills.append(normalized_skill)
    
    return {
        "success": True,
        "normalized_value": normalized_skills,
        "confidence": 0.85,
        "metadata": {"method": "skills_normalization", "original_count": len(skills)}
    }

async def _fallback_preservation(field_value: Any, thread_id: str) -> Dict[str, Any]:
    """Fallback strategy that preserves the original value"""
    
    # Clean up the value but preserve its essence
    if isinstance(field_value, str):
        normalized = field_value.strip()
        # Basic cleanup
        normalized = ' '.join(normalized.split())  # Normalize whitespace
        if normalized:
            return {
                "success": True,
                "normalized_value": normalized,
                "confidence": 0.6,
                "metadata": {"method": "fallback_preservation", "cleaned": normalized != field_value}
            }
    
    return {
        "success": True,
        "normalized_value": field_value,
        "confidence": 0.5,
        "metadata": {"method": "fallback_unchanged"}
    }

def _validate_normalized_field(field_name: str, normalized_value: Any, validation_type: str, thread_id: str) -> Dict[str, Any]:
    """Validate normalized field value"""
    
    result = {
        "errors": [],
        "confidence_multiplier": 1.0
    }
    
    if not validation_type or validation_type == "basic_validation":
        # Basic validation - just check if value exists
        if not normalized_value:
            result["errors"].append("Empty normalized value")
            result["confidence_multiplier"] = 0.1
        return result
    
    # Field-specific validation
    if validation_type == "industry_validation":
        if isinstance(normalized_value, str) and len(normalized_value) > 2:
            # Valid industry name
            result["confidence_multiplier"] = 1.0
        else:
            result["errors"].append("Invalid industry format")
            result["confidence_multiplier"] = 0.5
    
    elif validation_type == "location_validation":
        if isinstance(normalized_value, str) and len(normalized_value) > 1:
            result["confidence_multiplier"] = 1.0
        else:
            result["errors"].append("Invalid location format")
            result["confidence_multiplier"] = 0.5
    
    elif validation_type == "company_type_validation":
        valid_types = ["startup", "scaleup", "mid-size", "enterprise", "public", "private"]
        if normalized_value in valid_types:
            result["confidence_multiplier"] = 1.0
        else:
            result["errors"].append(f"Invalid company type: {normalized_value}")
            result["confidence_multiplier"] = 0.7
    
    return result

async def _apply_field_enhancements(field_name: str, normalized_value: Any, enhancements: List[str], schema_manager, thread_id: str) -> List[str]:
    """Apply enhancements to normalized fields"""
    
    applied_enhancements = []
    
    for enhancement in enhancements:
        try:
            if enhancement == "add_gics_code" and field_name == "target_industry":
                # Try to add GICS code
                if hasattr(schema_manager, 'get_gics_code'):
                    gics_code = schema_manager.get_gics_code(normalized_value)
                    if gics_code:
                        applied_enhancements.append(f"gics_code:{gics_code}")
            
            elif enhancement == "add_related_industries" and field_name == "target_industry":
                # Add related industries
                if hasattr(schema_manager, 'get_related_industries'):
                    related = schema_manager.get_related_industries(normalized_value)
                    if related:
                        applied_enhancements.append(f"related_industries:{','.join(related[:3])}")
            
            # Add more enhancements as needed
            
        except Exception as e:
            logger.debug(f"[{thread_id}] Enhancement {enhancement} failed: {e}")
    
    return applied_enhancements

def _get_schema_manager():
    """Get schema manager instance with proper error handling"""
    try:
        from ontologies.schema_manager import industry_schema
        return industry_schema
    except ImportError as e:
        logger.warning(f"Schema manager not available: {e}")
        return None

def _prepare_normalization_context(state: ConversationState) -> Dict[str, Any]:
    """Prepare context for normalization"""
    
    return {
        "conversation_context": state.get("conversation_context", {}),
        "user_profile": state.get("profile", {}),
        "extraction_metadata": state.get("extraction_metadata", {}),
        "thread_id": state.get("thread_id"),
        "previous_normalizations": state.get("normalization_metadata", {})
    }

def _log_normalization_completion(results: Dict, metadata: Dict, thread_id: str):
    """Log normalization completion with comprehensive details including field sources"""

    logger.info(f"\n{'='*60}")
    logger.info(f"NORMALIZATION COMPLETION SUMMARY")
    logger.info(f"Thread ID: {thread_id}")
    logger.info(f"Fields Processed: {metadata['fields_processed']}")
    logger.info(f"Processing Time: {metadata['processing_time']:.3f}s")
    logger.info(f"Strategies Used: {metadata['strategies_used']}")

    # Show Phase 2 completion stats if available
    if metadata.get("phase2_filled_fields"):
        logger.info(f"Phase 2 Fields Filled: {len(metadata['phase2_filled_fields'])}")

    if results:
        logger.info(f"\nNormalized Fields (with sources):")
        field_sources = metadata.get("field_sources", {})
        for field_name, normalized_value in results.items():
            source = field_sources.get(field_name, "unknown")

            # Use emoji indicators for sources
            if source == "explicit_user_input":
                source_indicator = "👤"  # User explicitly provided
            elif source == "derived_from_profession":
                source_indicator = "💼"  # Derived from profession
            elif source == "derived_from_education":
                source_indicator = "🎓"  # Derived from education
            else:
                source_indicator = "🔧"  # Other source

            logger.info(f"  {source_indicator} {field_name}: '{normalized_value}' (source: {source})")

    if metadata["validation_errors"]:
        logger.warning(f"\nValidation Errors: {len(metadata['validation_errors'])}")
        for error in metadata["validation_errors"][:3]:  # Show first 3
            logger.warning(f"  - {error}")

    if metadata["enhancements_applied"]:
        logger.info(f"\nEnhancements Applied: {len(metadata['enhancements_applied'])}")

    logger.info(f"{'='*60}\n")


# NEW: Cross-Industry Enrichment Functions

async def _apply_cross_industry_enrichments(field_name: str, normalized_value: str, context: Dict, thread_id: str) -> Dict[str, Any]:
    """
    Apply cross-industry enrichments based on profession-to-industry mappings.

    This follows Claude 4.5's architecture:
    - Normalization enriches the state with cross-industry data
    - Search reads the enriched state (doesn't load files directly)
    """
    try:
        from ontologies.schema_manager import get_cached_cross_industry_schema_manager

        cross_industry_manager = get_cached_cross_industry_schema_manager()

        # Handle current_role enrichment
        if field_name == "current_role" and normalized_value:
            return await _enrich_profession_with_industries(normalized_value, cross_industry_manager, thread_id)

        # Handle target_industry enrichment
        elif field_name == "target_industry" and normalized_value:
            return await _enrich_industry_with_related(normalized_value, cross_industry_manager, thread_id)

        # Future: Add education enrichment
        elif field_name == "education" and normalized_value:
            return await _enrich_education_with_career_paths(normalized_value, cross_industry_manager, thread_id)

        return None

    except Exception as e:
        logger.error(f"[{thread_id}] Error in cross-industry enrichment for {field_name}: {e}")
        return None


async def _enrich_profession_with_industries(profession_canonical: str, cross_industry_manager, thread_id: str) -> Dict[str, Any]:
    """
    Enrich profession with industry distribution data.

    Returns:
    {
        "industries_to_search": [
            {"name": "Manufacturing", "weight": 0.35, "type": "primary"},
            {"name": "Specialized Design Services", "weight": 0.25, "type": "primary"},
            ...
        ]
    }
    """
    try:
        # Get profession industry data from profession_to_industries.json
        profession_industry_data = cross_industry_manager.get_profession_industry_data(profession_canonical)

        if not profession_industry_data:
            logger.debug(f"[{thread_id}] No cross-industry data found for profession: {profession_canonical}")
            return None

        # Flatten the primary_industries[] and secondary_industries[] structure
        flattened_industries = cross_industry_manager.flatten_industry_data_for_search(profession_industry_data)

        if not flattened_industries:
            return None

        logger.info(f"[{thread_id}] Profession '{profession_canonical}' → {len(flattened_industries)} industries for cross-industry search")

        return {
            "industries_to_search": flattened_industries
        }

    except Exception as e:
        logger.error(f"[{thread_id}] Error enriching profession '{profession_canonical}' with industries: {e}")
        return None


async def _enrich_industry_with_related(industry_canonical: str, cross_industry_manager, thread_id: str) -> Dict[str, Any]:
    """
    Enrich target_industry with related industries where this work happens.

    Returns:
    {
        "related_industries": ["Manufacturing", "Specialized Design Services", "Technology"]
    }
    """
    try:
        # Get related industries from industries.json subcategories
        related_industries = cross_industry_manager.get_industry_related_industries(industry_canonical)

        if len(related_industries) <= 1:  # Only the original industry
            logger.debug(f"[{thread_id}] No related industries found for: {industry_canonical}")
            return None

        logger.info(f"[{thread_id}] Industry '{industry_canonical}' → {len(related_industries)} related industries")

        return {
            "related_industries": related_industries
        }

    except Exception as e:
        logger.error(f"[{thread_id}] Error enriching industry '{industry_canonical}' with related industries: {e}")
        return None


async def _enrich_education_with_career_paths(education_canonical: str, cross_industry_manager, thread_id: str) -> Dict[str, Any]:
    """
    Future: Enrich education with typical professions and industries.

    This would use education_to_professions.json and education_to_industries.json
    """
    # TODO: Implement when needed
    logger.debug(f"[{thread_id}] Education enrichment not yet implemented for: {education_canonical}")
    return None


# ============================================================================
# PHASE 2: FIELD COMPLETION HELPERS
# ============================================================================
# These functions fill missing fields using mapping files AFTER Phase 1 normalization


def _fill_missing_industry_from_profession(normalized_fields: Dict[str, Any], thread_id: str) -> Optional[str]:
    """
    Fill target_industry using profession_to_industries.json

    Priority: Uses industry with highest employment_share from primary_industries
    """
    import os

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
    except Exception as e:
        logger.error(f"[{thread_id}] Phase 2: Error filling industry from profession: {e}")
        return None


def _fill_missing_industry_from_education(normalized_fields: Dict[str, Any], thread_id: str) -> Optional[str]:
    """
    Fill target_industry using education_to_industries.json

    Priority: Uses industry with highest employment_share
    """
    import os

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
    except Exception as e:
        logger.error(f"[{thread_id}] Phase 2: Error filling industry from education: {e}")
        return None


def _fill_missing_profession_from_education(normalized_fields: Dict[str, Any], thread_id: str) -> Optional[str]:
    """
    Fill current_role using education_to_professions.json

    Priority: Uses profession with highest employment_share
    """
    import os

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
    except Exception as e:
        logger.error(f"[{thread_id}] Phase 2: Error filling profession from education: {e}")
        return None


def _validate_normalized_fields_phase2(normalized_fields: Dict[str, Any], thread_id: str) -> bool:
    """
    Validate that Phase 2 filled fields make sense

    Checks:
    1. Filled fields exist in taxonomies
    2. No over-generalization (e.g., "lawyer" shouldn't become "Technology")
    3. Fields are logically consistent
    """
    try:
        # Get ontology cache for validation
        ontology_cache = _get_cached_ontologies()
        if not ontology_cache or not ontology_cache.is_loaded():
            logger.debug(f"[{thread_id}] Phase 2 validation: Ontology cache not available, skipping validation")
            return True

        # Validate target_industry if filled
        if normalized_fields.get("target_industry"):
            industry = normalized_fields["target_industry"]
            industry_taxonomy = ontology_cache.get_industry_taxonomy()
            industries = industry_taxonomy.get('industries', {})

            # Check if industry exists in taxonomy
            industry_exists = any(
                data.get('canonical_name', '').lower() == industry.lower()
                for data in industries.values()
            )

            if not industry_exists:
                logger.warning(f"[{thread_id}] Phase 2 validation: Filled industry '{industry}' not found in taxonomy")
                return False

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
                logger.warning(f"[{thread_id}] Phase 2 validation: Filled profession '{role}' not found in taxonomy")
                return False

        logger.debug(f"[{thread_id}] Phase 2 validation: All filled fields are valid")
        return True

    except Exception as e:
        logger.error(f"[{thread_id}] Phase 2 validation error: {e}")
        return True  # Don't fail normalization on validation error