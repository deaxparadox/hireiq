# backend/graph/nodes/normalization/normalization.py
"""
Main orchestrator for normalization module.

Entry point: normalize_fields(state) - maintains same signature as original.
"""

from graph.state import ConversationState
from core.metrics import track_node_execution
from middleware.error_handler import get_error_handler
from typing import Dict, Any, List, Optional
import logging
import re
from datetime import datetime, timezone

from graph.components.normalization.normalization_cached import (
    _get_cached_ontologies,
)
from graph.components.normalization.normalization_strategies import (
    _get_schema_manager,
    group_fields_by_strategy,
    process_strategy_batch,
    normalize_single_field,
)
from graph.components.normalization.normalization_enrichment import (
    apply_cross_industry_enrichments,
)
from graph.components.normalization.normalization_completion import (
    normalize_raw_extractions,
    fill_missing_industry_from_profession,
    fill_missing_industry_from_education,
    fill_missing_profession_from_education,
    validate_normalized_fields_phase2,
)


logger = logging.getLogger(__name__)
error_handler = get_error_handler("normalization")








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
        logger.info(f"\nNormalized Fields (with keys and sources):")
        field_sources = metadata.get("field_sources", {})
        field_results = metadata.get("field_results", {})
        for field_name, normalized_value in results.items():
            source = field_sources.get(field_name, "unknown")
            # Get the key from field_results
            field_result = field_results.get(field_name, {})
            normalized_key = field_result.get("normalized_key", "NO_KEY")

            # Use emoji indicators for sources
            if source == "explicit_user_input":
                source_indicator = "user"  # User explicitly provided
            elif source == "derived_from_profession":
                source_indicator = "profession"  # Derived from profession
            elif source == "derived_from_education":
                source_indicator = "education"  # Derived from education
            else:
                source_indicator = "other"  # Other source

            logger.info(f"  [{source_indicator}] {field_name}: '{normalized_value}' (key: {normalized_key}, source: {source})")

    if metadata["validation_errors"]:
        logger.warning(f"\nValidation Errors: {len(metadata['validation_errors'])}")
        for error in metadata["validation_errors"][:3]:  # Show first 3
            logger.warning(f"  - {error}")

    if metadata["enhancements_applied"]:
        logger.info(f"\nEnhancements Applied: {len(metadata['enhancements_applied'])}")

    logger.info(f"{'='*60}\n")


@track_node_execution("normalization")
async def normalize_fields(state: ConversationState) -> ConversationState:
    """
    Enhanced field normalization with comprehensive schema management

    CLEAN SEPARATION ARCHITECTURE (2024-11-29):
    - Reads raw_extractions (raw terms from extraction node)
    - Converts to canonical forms in normalized_fields
    - This is the ONLY node that should convert raw->canonical

    Features:
    - Multi-strategy normalization with fallbacks
    - Schema-based authoritative mapping
    - Context-aware normalization
    - Validation and quality scoring
    - Enhancement with related data
    - Comprehensive audit trail
    """
    thread_id = state.get("thread_id", "unknown")
    turn = state.get("turn_count", 0)

    # ============================================
    # PHASE 0: Process raw_extractions (NEW - Clean Separation)
    # This converts raw terms from extraction to canonical forms
    # ============================================
    raw_extractions = state.get("raw_extractions", [])
    ontology_cache = _get_cached_ontologies()

    raw_normalized, raw_metadata = await normalize_raw_extractions(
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

    normalization_start_time = datetime.now(timezone.utc)

    try:
        # ============================================================================
        # CONTINUATION FIX: For continuation turns (like "Show me more"), inherit from
        # sticky_context even when there are no new extractions. Don't return early.
        # ============================================================================
        extraction_metadata = state.get("extraction_metadata", {})
        turn_classification = extraction_metadata.get("turn_classification", {})
        turn_type = turn_classification.get("turn_type", "")
        intent = extraction_metadata.get("intent", "")

        # Check if this is a continuation turn that should inherit context
        is_continuation = turn_type == "continuation" or intent == "get_more_results"
        active_context = state.get("active_context", {}) or {}
        sticky_context = active_context.get("sticky_context", {}) or {}
        has_sticky_context = bool(sticky_context.get("industry") or sticky_context.get("location"))

        if not extracted and not raw_normalized:
            if is_continuation and has_sticky_context:
                # For continuation turns, inherit from sticky_context
                logger.info(f"[{thread_id}] 🔄 CONTINUATION: No new extractions, inheriting from sticky_context")

                inherited_fields = {}
                inherited_keys = {}

                # Inherit industry from sticky_context
                if sticky_context.get("industry"):
                    inherited_fields["target_industry"] = sticky_context["industry"]
                    if sticky_context.get("normalized_keys", {}).get("target_industry"):
                        inherited_keys["target_industry"] = sticky_context["normalized_keys"]["target_industry"]
                    logger.info(f"[{thread_id}]   Inherited industry: {sticky_context['industry']}")

                # Inherit location from sticky_context
                if sticky_context.get("location"):
                    inherited_fields["location"] = sticky_context["location"]
                    if sticky_context.get("normalized_keys", {}).get("location"):
                        inherited_keys["location"] = sticky_context["normalized_keys"]["location"]
                    logger.info(f"[{thread_id}]   Inherited location: {sticky_context['location']}")

                state["normalized_fields"] = inherited_fields
                state["normalized_keys"] = inherited_keys
                state["normalization_metadata"] = {
                    "success": True,
                    "fields_processed": len(inherited_fields),
                    "strategies_used": ["sticky_context_inheritance"],
                    "processing_time": 0.0,
                    "continuation_inheritance": True,
                }
                return state
            else:
                # No context to inherit - return empty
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
        strategy_batches = await group_fields_by_strategy(extracted)
        logger.info(f"[{thread_id}] Batch processing: {len(strategy_batches)} strategy groups")

        # Process each strategy batch
        for strategy_name, field_batch in strategy_batches.items():
            batch_results = await process_strategy_batch(
                strategy_name, field_batch, normalization_context, schema_manager, thread_id
            )

            # Merge batch results
            for field_name, result in batch_results.items():
                # Handle missing normalized_value key gracefully
                normalized_value = result.get("normalized_value", extracted[field_name])

                # ============================================================================
                # ONTOLOGY GATING: Industry is a CLOSED SET (type system enforcement)
                # If target_industry is NOT in the industry ontology, it CANNOT be industry.
                # Route to refinement_keywords instead.
                # This prevents anchor drift from LLM hallucinations like "Machine Learning".
                #
                # IMPORTANT: Only gate on definitive "no match" - not operational failures.
                # ============================================================================
                if field_name == "target_industry":
                    # Check reason at top level OR inside metadata (different strategies return differently)
                    reason = (result.get("reason", "") or result.get("metadata", {}).get("reason", "")).lower()
                    is_ontology_rejection = (
                        not result.get("success", False) and
                        ("no match" in reason or "fallback" in reason or "no cached" in reason)
                    )
                    if is_ontology_rejection:
                        original_value = extracted.get(field_name, normalized_value)
                        logger.warning(
                            f"[{thread_id}] ONTOLOGY GATE: '{original_value}' is NOT a valid industry. "
                            f"Discarding as target_industry, rerouting to refinement_keywords."
                        )
                        # Don't store as industry - add to refinement_keywords instead
                        if "refinement_keywords" not in normalization_results:
                            normalization_results["refinement_keywords"] = []
                        if isinstance(normalization_results["refinement_keywords"], list):
                            normalization_results["refinement_keywords"].append(original_value)
                        else:
                            normalization_results["refinement_keywords"] = [original_value]
                        # Track the gating in metadata
                        normalization_metadata["field_results"][field_name] = {
                            **result,
                            "ontology_gated": True,
                            "rerouted_to": "refinement_keywords",
                            "reason": "Term not in industry ontology - closed set enforcement"
                        }
                        continue  # Skip storing as target_industry

                normalization_results[field_name] = normalized_value
                existing = normalization_metadata["field_results"].get(field_name, {})
                phase0_raw_input = existing.get("raw_input") if isinstance(existing, dict) else None
                normalization_metadata["field_results"][field_name] = result
                if phase0_raw_input and "raw_input" not in result:
                    normalization_metadata["field_results"][field_name]["raw_input"] = phase0_raw_input
                normalization_metadata["strategies_used"].add(result.get("metadata", {}).get("method", strategy_name))

        # CRITICAL FIX: Apply cross-industry enrichments to all processed fields
        # (This was missing for batch-processed fields, causing cross-industry discovery to fail)
        enrichment_results = {}
        for field_name, normalized_value in normalization_results.items():
            if normalized_value:  # Only enrich non-empty values
                enrichment_result = await apply_cross_industry_enrichments(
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
            field_result = await normalize_single_field(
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

        # ============================================================================
        # HARDENING: Track fallback usage for observability
        # Detect when normalization used fallback strategies instead of ontology matches
        # ============================================================================
        fallback_methods = {
            "fallback_preservation", "fallback_unchanged", "batch_fallback",
            "fast_industry_fallback", "fast_education_fallback", "fast_profession_fallback",
            "location_fallback_title_case", "location_error_fallback", "cached_fallback",
            "cached_error_fallback", "batch_error_fallback", "batch_fallback_preservation"
        }

        fields_using_fallback = []
        for field_name, result in normalization_metadata["field_results"].items():
            method = result.get("metadata", {}).get("method", "")
            is_fallback = method in fallback_methods or "fallback" in method.lower()
            # Also check if success is False or normalized_key is None
            no_ontology_key = result.get("normalized_key") is None
            if is_fallback or (not result.get("success", True) and no_ontology_key):
                fields_using_fallback.append(field_name)
                # Mark in field result for transparency
                if "metadata" not in result:
                    result["metadata"] = {}
                result["metadata"]["fallback_used"] = True

        # Set top-level fallback_used flag
        normalization_metadata["fallback_used"] = len(fields_using_fallback) > 0
        normalization_metadata["fields_using_fallback"] = fields_using_fallback

        if fields_using_fallback:
            logger.warning(f"[{thread_id}] FALLBACK USED for fields: {fields_using_fallback}")

        # Calculate processing time
        processing_time = (datetime.now(timezone.utc) - normalization_start_time).total_seconds()
        normalization_metadata["processing_time"] = processing_time

        # 🔍 DEBUG LOGGING: Critical Industry Change Detection (2024-12-02)
        # Log normalization results to diagnose industry change bug
        logger.info(f"🔍 [{thread_id}] ========== NORMALIZATION RESULTS DEBUG ==========")
        logger.info(f"🔍 [{thread_id}] NORMALIZED FIELDS (before Phase 2):")
        logger.info(f"🔍 [{thread_id}]   - target_industry: {normalization_results.get('target_industry', 'NONE')}")
        logger.info(f"🔍 [{thread_id}]   - target_company_type: {normalization_results.get('target_company_type', 'NONE')}")
        logger.info(f"🔍 [{thread_id}]   - location: {normalization_results.get('location', 'NONE')}")
        logger.info(f"🔍 [{thread_id}]   - current_role: {normalization_results.get('current_role', 'NONE')}")
        logger.info(f"🔍 [{thread_id}] ================================================")

        # Build normalized_keys dict for graph joins
        # CRITICAL: Store None keys for traceability (don't filter them out)
        normalized_keys = {}
        for field_name, result in normalization_metadata["field_results"].items():
            # Story 4: keep only industry/profession keys; no location key in normalized_keys.
            if field_name != "location":
                # Store key even if None - preserves visibility of failed mappings
                normalized_keys[field_name] = result.get("normalized_key")

        # ALIGNMENT FIX: Also set "profession" key for scoring.py compatibility
        # scoring.py looks for normalized_keys.get("profession"), but extraction uses
        # "current_role" or "target_role" as field names
        profession_key = normalized_keys.get("current_role") or normalized_keys.get("target_role")
        if profession_key:
            normalized_keys["profession"] = profession_key
            logger.info(f"[{thread_id}] 🔑 PROFESSION KEY ALIGNMENT: Set normalized_keys['profession'] = '{profession_key}'")

        # Update state
        state["normalized_fields"] = normalization_results
        state["normalized_keys"] = normalized_keys  # Keys for guaranteed graph joins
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
            industry = fill_missing_industry_from_profession(normalization_results, thread_id)
            if industry:
                normalization_results["target_industry"] = industry
                field_sources["target_industry"] = "derived_from_profession"
                phase2_filled_fields.append(f"target_industry (from profession)")
                logger.info(f"[{thread_id}] Phase 2: Filled target_industry='{industry}' from profession")

        # PRIORITY 2: Fill target_industry from education (if still missing)
        if not normalization_results.get("target_industry") and normalization_results.get("education"):
            logger.info(f"[{thread_id}] Phase 2: Attempting to fill target_industry from education...")
            industry = fill_missing_industry_from_education(normalization_results, thread_id)
            if industry:
                normalization_results["target_industry"] = industry
                field_sources["target_industry"] = "derived_from_education"
                phase2_filled_fields.append(f"target_industry (from education)")
                logger.info(f"[{thread_id}] Phase 2: Filled target_industry='{industry}' from education")

        # PRIORITY 3: Fill current_role from education (if missing)
        if not normalization_results.get("current_role") and normalization_results.get("education"):
            logger.info(f"[{thread_id}] Phase 2: Attempting to fill current_role from education...")
            profession = fill_missing_profession_from_education(normalization_results, thread_id)
            if profession:
                normalization_results["current_role"] = profession
                field_sources["current_role"] = "derived_from_education"
                phase2_filled_fields.append(f"current_role (from education)")
                logger.info(f"[{thread_id}] Phase 2: Filled current_role='{profession}' from education")

        # Mark explicitly provided fields (to distinguish from derived ones)
        for field_name in normalization_results.keys():
            if field_name not in field_sources:
                field_sources[field_name] = "explicit_user_input"

        # Validate Phase 2 filled fields
        if phase2_filled_fields:
            logger.info(f"[{thread_id}] Phase 2: Validating {len(phase2_filled_fields)} filled fields...")
            validation_passed = validate_normalized_fields_phase2(normalization_results, thread_id)
            if validation_passed:
                logger.info(f"[{thread_id}] Phase 2: Validation passed")
            else:
                logger.warning(f"[{thread_id}] Phase 2: Validation warnings (see above)")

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

        active_context = state.get("active_context", {}) or {}
        if not active_context.get("sticky_context"):
            from graph.state import initialize_active_context
            active_context = initialize_active_context()
            if "sticky_context" not in active_context:
                active_context["sticky_context"] = {
                    "location": None,
                    "industry": None,
                    "last_updated_turn": None,
                    "constraint_modifiers": {},
                }
        state["active_context"] = active_context

        sticky_context = active_context.get("sticky_context", {
            "location": None,
            "industry": None,
            "last_updated_turn": None,
            "constraint_modifiers": {},
        })

        turn_count = state.get("turn_count", 0)
        intent = state.get("extraction_metadata", {}).get("intent", "")
        phase3_inherited_fields = []

        # Update sticky context with NEW explicitly provided values
        valid_sources_for_sticky = ["explicit_user_input", "profile_inference", "llm_extraction", "ontology_match"]

        if normalization_results.get("location") and field_sources.get("location") in valid_sources_for_sticky:
            sticky_context["location"] = normalization_results["location"]
            sticky_context["last_updated_turn"] = turn_count
            logger.info(f"[{thread_id}] Phase 3: Updated sticky location='{sticky_context['location']}'")

        if normalization_results.get("target_industry") and field_sources.get("target_industry") in valid_sources_for_sticky:
            sticky_context["industry"] = normalization_results["target_industry"]
            sticky_context["last_updated_turn"] = turn_count
            logger.info(f"[{thread_id}] Phase 3: Updated sticky industry='{sticky_context['industry']}'")


        # P0: Update sticky constraint_modifiers with new values from current turn
        new_constraint_modifiers = state.get("extraction_metadata", {}).get("constraint_modifiers", {})
        if new_constraint_modifiers:
            # Merge: new modifiers override existing ones (field by field)
            existing_modifiers = sticky_context.get("constraint_modifiers", {})
            merged_modifiers = {**existing_modifiers, **new_constraint_modifiers}
            sticky_context["constraint_modifiers"] = merged_modifiers
            sticky_context["last_updated_turn"] = turn_count
            logger.info(f"[{thread_id}] Phase 3: Updated constraint_modifiers: {merged_modifiers}")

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

        # P0 FIX: ALWAYS inherit when extraction doesn't have a new industry but sticky_context does
        # This catches preference refinements like "Prefer backend engineers" that don't set a new industry
        # Exclude only conversational intents that clearly don't need search context
        non_search_intents = ["greeting", "goodbye", "unclear", "help_request"]
        if (not normalization_results.get("target_industry") and
            sticky_context.get("industry") and
            intent not in non_search_intents):
            should_inherit = True
            logger.info(f"[{thread_id}] Phase 3: P0 FIX - No new industry, inheriting from sticky_context")

        logger.info(f"[{thread_id}] Phase 3: intent='{intent}', should_inherit={should_inherit}")

        if should_inherit:
            # Inherit location if missing
            if not normalization_results.get("location") and sticky_context.get("location"):
                normalization_results["location"] = sticky_context["location"]
                field_sources["location"] = f"inherited_from_turn_{sticky_context.get('last_updated_turn', '?')}"
                phase3_inherited_fields.append(f"location (from previous search)")
                logger.info(f"[{thread_id}] Phase 3: Inherited location='{sticky_context['location']}' from previous search")

            # Inherit industry if missing
            if not normalization_results.get("target_industry") and sticky_context.get("industry"):
                normalization_results["target_industry"] = sticky_context["industry"]
                field_sources["target_industry"] = f"inherited_from_turn_{sticky_context.get('last_updated_turn', '?')}"
                phase3_inherited_fields.append(f"target_industry (from previous search)")
                logger.info(f"[{thread_id}] Phase 3: Inherited industry='{sticky_context['industry']}' from previous search")

        # Save updated sticky context back to state
        active_context["sticky_context"] = sticky_context
        state["active_context"] = active_context

        # Store Phase 3 results in metadata
        normalization_metadata["phase3_inherited_fields"] = phase3_inherited_fields
        normalization_metadata["sticky_context_used"] = bool(phase3_inherited_fields)

        # P0: Store final merged constraint_modifiers for search to use
        # This includes both new modifiers from current turn and inherited from previous turns
        final_constraint_modifiers = sticky_context.get("constraint_modifiers", {})
        normalization_metadata["constraint_modifiers"] = final_constraint_modifiers
        if final_constraint_modifiers:
            logger.info(f"[{thread_id}] Phase 3: Final constraint_modifiers for search: {final_constraint_modifiers}")

        if phase3_inherited_fields:
            logger.info(f"[{thread_id}] Phase 3: Inherited {len(phase3_inherited_fields)} fields from previous searches")
        else:
            logger.info(f"[{thread_id}] Phase 3: No context inheritance needed")

        logger.info(f"{'='*80}\n")

        # ============================================================================
        # PHASE 4: NORMALIZED KEYS SYNC - Sync keys with inherited values
        # P0 FIX: Persist normalized_keys across turns when extraction doesn't mention them
        # ============================================================================
        logger.info(f"\n{'='*80}")
        logger.info(f"PHASE 4: NORMALIZED KEYS SYNC (P0 Intent Persistence)")
        logger.info(f"{'='*80}")

        # Get previous normalized_keys from state (persisted via LangGraph checkpointing)
        previous_normalized_keys = state.get("normalized_keys", {}) or {}
        raw_extractions = state.get("raw_extractions", {}) or {}
        phase4_inherited_keys = []

        # STEP 1: Sync normalized_keys with Phase 3 inherited normalization_results
        # If Phase 3 inherited a value, we need to re-normalize it to get the key
        from core.ontology_cache import get_ontology_cache
        ontology_cache = get_ontology_cache()

        if phase3_inherited_fields:
            for inherited_field in phase3_inherited_fields:
                if "target_industry" in inherited_field and normalization_results.get("target_industry"):
                    _, industry_meta = ontology_cache.normalize_term(
                        normalization_results["target_industry"], "industry"
                    )
                    industry_key = industry_meta.get("key")
                    if industry_key:
                        normalized_keys["target_industry"] = industry_key
                        logger.info(f"[{thread_id}] Phase 4: Synced inherited industry → key='{industry_key}'")

                # Story 4: location key sync removed.

        # STEP 2: Inherit keys directly from previous state when extraction didn't mention them
        # This catches cases where extraction returned None for a field the user didn't mention
        # Note: raw_extractions is a List[Dict], where each dict has "field" and "value" keys
        extracted_field_names = set()
        if isinstance(raw_extractions, list):
            for item in raw_extractions:
                if isinstance(item, dict):
                    extracted_field_names.add(item.get("field"))

        anchor_keys = ["target_industry"]
        for key in anchor_keys:
            current_key = normalized_keys.get(key)
            previous_key = previous_normalized_keys.get(key)
            extraction_mentioned = key in extracted_field_names

            # Inherit if: current is None, previous exists, and extraction didn't explicitly mention it
            if current_key is None and previous_key and not extraction_mentioned:
                normalized_keys[key] = previous_key
                phase4_inherited_keys.append(key)
                logger.info(f"[{thread_id}] Phase 4: 🔄 INHERITED {key}='{previous_key}' from previous turn (extraction didn't mention it)")

        # Update state with synced normalized_keys
        state["normalized_keys"] = normalized_keys

        if phase4_inherited_keys:
            logger.info(f"[{thread_id}] Phase 4: Inherited {len(phase4_inherited_keys)} keys from previous turn: {phase4_inherited_keys}")
        else:
            logger.info(f"[{thread_id}] Phase 4: No key inheritance needed")

        normalization_metadata["phase4_inherited_keys"] = phase4_inherited_keys
        logger.info(f"{'='*80}\n")

        # Story 4 invariant: normalized_keys must not carry location key.
        normalized_keys.pop("location", None)
        state["normalized_keys"] = normalized_keys

        # ============================================================================
        # PERSIST normalized_keys TO STICKY_CONTEXT for next turn's Phase 4 inheritance
        # Industry/location values already persisted by Phase 3 above.
        # ============================================================================
        active_context = state.get("active_context", {}) or {}
        sticky_context = active_context.get("sticky_context", {}) or {}
        sticky_context["normalized_keys"] = normalized_keys
        active_context["sticky_context"] = sticky_context
        state["active_context"] = active_context

        # Update state with all phases complete
        state["normalized_fields"] = normalization_results
        state["normalization_metadata"] = normalization_metadata

        # Log completion
        _log_normalization_completion(normalization_results, normalization_metadata, thread_id)

        return state

    except (RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; normalization node should only degrade on expected runtime/shape errors.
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
