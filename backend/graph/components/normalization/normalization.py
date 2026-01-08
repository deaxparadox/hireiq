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
from datetime import datetime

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

# Phase 1 Hardening: Anchor management with single decision point
from graph.components.normalization.normalization_anchor import (
    AnchorManager,
    AnchorDecision,
    get_or_recover_active_context,
)

logger = logging.getLogger(__name__)
error_handler = get_error_handler("normalization")


# ============================================================================
# ANCHOR-CHANGE GATING: Industry AND Location anchor protection
# ============================================================================

# STRICT SWITCH PATTERNS - reused for both industry and location
# Only explicit switch language - narrow set to avoid false positives
ANCHOR_SWITCH_PATTERNS = [
    r'\bswitch\s+to\b',                 # "switch to"
    r'\bchange\s+to\b',                 # "change to"
    r'\binstead\b',                     # "instead" or "instead of"
]

# Industry-specific switch patterns
INDUSTRY_SWITCH_PATTERNS = ANCHOR_SWITCH_PATTERNS + [
    r'\bchange\s+industry\s+to\b',      # "change industry to"
    r'\bdifferent\s+industr',           # "different industry"
]

# Location-specific switch patterns
LOCATION_SWITCH_PATTERNS = ANCHOR_SWITCH_PATTERNS + [
    r'\bchange\s+location\s+to\b',      # "change location to"
    r'\bmove\s+to\b',                   # "move to" (explicit relocation)
    r'\bdifferent\s+(?:city|country|region|location)',  # "different city/country"
]

# Work mode terms - these are NOT locations, should be extracted as work_mode
# If extraction misclassifies, ontology will reject (no valid location key)
WORK_MODE_TERMS = {'remote', 'hybrid', 'on-site', 'onsite', 'in-office', 'wfh'}


# ============================================================================
# STICKY CONTEXT UPDATE HELPER (AC2 Compliance)
# Critical: explicit_when_set is ONLY written when anchor VALUE changes
# ============================================================================

def update_sticky_context(
    sticky_context: Dict[str, Any],
    field: str,
    value: Any,
    is_explicit: bool,
    turn_count: int,
    thread_id: str = "unknown"
) -> bool:
    """
    Update sticky context and track explicitness at time of setting.

    AC2 COMPLIANCE:
    - explicit_when_set is ONLY updated when VALUE changes
    - If value unchanged or None, DO NOT touch explicit_when_set
    - This preserves the original explicitness across turns

    Args:
        sticky_context: The sticky context dict to update
        field: Field name ("location" or "industry")
        value: New value for the field
        is_explicit: Whether the field was explicit in current turn
        turn_count: Current turn count
        thread_id: For logging

    Returns:
        True if anchor was updated, False otherwise
    """
    # Map extraction field names to sticky_context field names
    field_mapping = {
        "target_industry": "industry",
        "location": "location",
    }
    sticky_field = field_mapping.get(field, field)

    previous_value = sticky_context.get(sticky_field)

    # Initialize explicit_when_set if not present
    if "explicit_when_set" not in sticky_context:
        sticky_context["explicit_when_set"] = {
            "location": False,
            "industry": False,
        }

    # ONLY update explicit_when_set when VALUE changes
    if value and value != previous_value:
        # New anchor being set - record if it was explicit
        sticky_context[sticky_field] = value
        sticky_context["explicit_when_set"][sticky_field] = is_explicit
        sticky_context["last_updated_turn"] = turn_count
        logger.info(
            f"[{thread_id}] Anchor set: {sticky_field}='{value}', "
            f"explicit_when_set={is_explicit} (previous was '{previous_value}')"
        )
        return True
    elif value == previous_value:
        # Same value - preserve original explicitness (DO NOT overwrite)
        logger.debug(
            f"[{thread_id}] Anchor unchanged: {sticky_field}='{value}', "
            f"preserving explicit_when_set={sticky_context['explicit_when_set'].get(sticky_field, False)}"
        )
        return False
    else:
        # Value is None or empty - don't update
        return False


def get_explicit_when_anchored(sticky_context: Dict[str, Any], field: str) -> bool:
    """
    Get whether a field was explicit when its anchor was originally set.

    Args:
        sticky_context: The sticky context dict
        field: Field name ("location", "industry", or extraction field names)

    Returns:
        True if the field was explicit when anchored, False otherwise
    """
    # Map extraction field names to sticky_context field names
    field_mapping = {
        "target_industry": "industry",
        "location": "location",
    }
    sticky_field = field_mapping.get(field, field)

    explicit_when_set = sticky_context.get("explicit_when_set", {})
    return explicit_when_set.get(sticky_field, False)


# ============================================================================
# CONSTRAINT STRENGTH - REMOVED (2024-12-30)
# Replaced by data-aware filtering in core/field_coverage.py
# - No more MUST/PREFER/PENDING_RETRIEVAL_CHECK gates
# - All constraints become scoring boosts based on field coverage
# - explicit_fields preserved for boost weighting
# ============================================================================


def has_explicit_industry_switch(message: str) -> bool:
    """Check if user explicitly signals industry switch."""
    if not message:
        return False
    message_lower = message.lower()
    return any(re.search(pattern, message_lower) for pattern in INDUSTRY_SWITCH_PATTERNS)


def has_explicit_location_switch(message: str) -> bool:
    """Check if user explicitly signals location switch."""
    if not message:
        return False
    message_lower = message.lower()
    return any(re.search(pattern, message_lower) for pattern in LOCATION_SWITCH_PATTERNS)


def validate_industry_candidate(term: str, thread_id: str) -> dict:
    """
    Validate if extracted term is a legitimate industry using ontology.

    Returns:
        {
            "is_valid_industry": bool,
            "industry_key": str or None,
            "confidence": float,
            "rejection_reason": str or None
        }
    """
    if not term:
        return {
            "is_valid_industry": False,
            "industry_key": None,
            "confidence": 0.0,
            "rejection_reason": "Empty term"
        }

    from core.ontology_cache import get_ontology_cache
    ontology = get_ontology_cache()

    # Try to normalize as industry
    normalized, meta = ontology.normalize_term(term, "industry")
    industry_key = meta.get("key")
    confidence = meta.get("confidence", 0.0)

    # Rejection criteria:
    # 1. No key found (doesn't exist in industry ontology)
    # 2. Low confidence normalization

    if not industry_key:
        # Check if it's actually a skill (skills use "id", not "key")
        skill_norm, skill_meta = ontology.normalize_term(term, "skill")
        if skill_meta.get("id"):  # Skills return SK### IDs
            return {
                "is_valid_industry": False,
                "industry_key": None,
                "confidence": 0.0,
                "rejection_reason": f"Term '{term}' is a skill (id={skill_meta.get('id')}), not industry"
            }
        return {
            "is_valid_industry": False,
            "industry_key": None,
            "confidence": confidence,
            "rejection_reason": f"Term '{term}' not found in industry ontology"
        }

    if confidence < 0.5:
        return {
            "is_valid_industry": False,
            "industry_key": None,  # Don't return usable key when rejecting
            "confidence": confidence,
            "rejection_reason": f"Low confidence ({confidence:.2f}) for industry '{term}'"
        }

    return {
        "is_valid_industry": True,
        "industry_key": industry_key,
        "confidence": confidence,
        "rejection_reason": None
    }


def compute_anchor_locks(
    current_message: str,
    previous_industry_key: str | None,
    previous_location_key: str | None,
    extracted_industry: str | None,
    extracted_location: str | None
) -> dict:
    """
    Compute INITIAL anchor lock state BEFORE normalization.

    This is conservative - locks anchors if previous exists and no explicit switch.
    The "both anchors changed" detection happens POST-normalization using ontology keys.

    Returns dict with intent, locks, and blocked candidates.
    """
    result = {
        "intent": "new_search",
        "industry_locked": False,
        "location_locked": False,
        "blocked_industry": None,
        "blocked_location": None,
        "previous_industry_key": previous_industry_key,
        "previous_location_key": previous_location_key
    }

    # Check for explicit switch signals
    industry_switch = has_explicit_industry_switch(current_message) if previous_industry_key else False
    location_switch = has_explicit_location_switch(current_message) if previous_location_key else False

    # Industry anchor logic
    if previous_industry_key:
        if industry_switch:
            result["intent"] = "switch_anchor"
        else:
            result["industry_locked"] = True
            result["blocked_industry"] = extracted_industry

    # Location anchor logic
    if previous_location_key:
        if location_switch:
            result["intent"] = "switch_anchor"
        else:
            result["location_locked"] = True
            result["blocked_location"] = extracted_location

    # Determine final intent
    if previous_industry_key or previous_location_key:
        if result["intent"] != "switch_anchor":
            result["intent"] = "refine_search"

    return result


def check_new_search_post_normalization(
    previous_industry_key: str | None,
    previous_location_key: str | None,
    new_industry_key: str | None,
    new_location_key: str | None
) -> bool:
    """
    Check if this is a new search AFTER ontology normalization.

    Only returns True if:
    1. Both previous anchors existed
    2. Both new keys are valid (ontology-approved)
    3. Both keys actually CHANGED vs previous

    This prevents raw strings like "remote" or "DACH" from triggering new_search.
    """
    if not (previous_industry_key and previous_location_key):
        return False

    if not (new_industry_key and new_location_key):
        return False

    industry_changed = new_industry_key != previous_industry_key
    location_changed = new_location_key != previous_location_key

    return industry_changed and location_changed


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

    normalization_start_time = datetime.now()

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

        # ============================================================================
        # CAPTURE PREVIOUS ANCHORS FROM STICKY_CONTEXT (before any phase updates them)
        # Anchors: target_industry, location
        # ============================================================================
        active_context = state.get("active_context", {}) or {}
        sticky_context_snapshot = active_context.get("sticky_context", {}) or {}
        sticky_normalized_keys = sticky_context_snapshot.get("normalized_keys", {}) or {}

        # Industry anchor
        previous_anchor_industry = sticky_context_snapshot.get("industry")
        previous_anchor_industry_key = sticky_normalized_keys.get("target_industry")
        if not previous_anchor_industry_key:
            previous_anchor_industry_key = (state.get("normalized_keys") or {}).get("target_industry")

        # Location anchor
        previous_anchor_location = sticky_context_snapshot.get("location")
        previous_anchor_location_key = sticky_normalized_keys.get("location")
        if not previous_anchor_location_key:
            previous_anchor_location_key = (state.get("normalized_keys") or {}).get("location")

        logger.info(f"[{thread_id}] 🔒 ANCHOR SNAPSHOT: industry='{previous_anchor_industry}' (key={previous_anchor_industry_key}), location='{previous_anchor_location}' (key={previous_anchor_location_key})")

        # ============================================================================
        # PHASE 1 HARDENING: Initialize AnchorManager (single decision point)
        # All anchor decisions now flow through AnchorManager.should_update_anchor()
        # ============================================================================
        extraction_metadata = state.get("extraction_metadata", {})
        explicit_fields = extraction_metadata.get("explicit_fields", {})
        # Get turn classification for anchor_switch support
        # This allows AnchorManager to respect upstream turn classification decisions
        turn_classification = extraction_metadata.get("turn_classification", {})

        # ============================================================================
        # PR1 FIX: Inject query_rewrite switched_field into turn_classification
        # AnchorManager already respects switched_fields - we just need to provide it
        # When query rewriting detects a field switch (e.g., "What about fintech?"),
        # we inject that signal so AnchorManager treats it as an explicit switch.
        # ============================================================================
        query_rewrite_meta = state.get("query_rewrite_metadata", {})
        switched_field = query_rewrite_meta.get("switched_field")

        if switched_field and query_rewrite_meta.get("is_elliptical"):
            # Merge into turn_classification signals so AnchorManager respects it
            if "signals" not in turn_classification:
                turn_classification["signals"] = {}
            existing_switched = set(turn_classification["signals"].get("switched_fields", []))
            existing_switched.add(switched_field)
            turn_classification["signals"]["switched_fields"] = list(existing_switched)
            # Set turn_type to anchor_switch so AnchorManager checks switched_fields
            turn_classification["turn_type"] = "anchor_switch"
            logger.info(
                f"[{thread_id}] 🔄 PR1: Injected switched_field='{switched_field}' into turn_classification "
                f"(signals.switched_fields={turn_classification['signals']['switched_fields']})"
            )

        anchor_manager = AnchorManager(
            previous_anchors=sticky_context_snapshot,
            previous_keys=state.get("normalized_keys", {}),
            explicit_fields=explicit_fields,
            thread_id=thread_id,
            turn_classification=turn_classification
        )
        # Store for use in later phases
        normalization_context["anchor_manager"] = anchor_manager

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

        # ============================================================================
        # ANCHOR LOCKS (single decision point for industry AND location protection)
        # Computes locks BEFORE any state mutation.
        # Core invariant: Anchor changes require explicit user intent.
        # ============================================================================
        extracted_industry = extracted.get("target_industry")
        extracted_location = extracted.get("location")

        anchor_locks = compute_anchor_locks(
            current_message=state.get("current_message", ""),
            previous_industry_key=previous_anchor_industry_key,
            previous_location_key=previous_anchor_location_key,
            extracted_industry=extracted_industry,
            extracted_location=extracted_location
        )

        # ============================================================================
        # PR1 FIX: Override anchor_locks when query rewrite detected a field switch
        # compute_anchor_locks() uses pattern detection on the original message,
        # but query_rewrite already detected the switch pattern. We need to propagate
        # that signal to anchor_locks for the legacy fallback code path.
        # ============================================================================
        if switched_field and query_rewrite_meta.get("is_elliptical"):
            if switched_field == "industry":
                anchor_locks["industry_locked"] = False
                anchor_locks["intent"] = "switch_anchor"
                logger.info(f"[{thread_id}] 🔄 PR1: Overriding anchor_locks.industry_locked=False (query rewrite switch)")
            if switched_field == "location":
                anchor_locks["location_locked"] = False
                anchor_locks["intent"] = "switch_anchor"
                logger.info(f"[{thread_id}] 🔄 PR1: Overriding anchor_locks.location_locked=False (query rewrite switch)")

        # NOTE: We do NOT block extracted values here.
        # Let normalization produce ontology-validated keys first.
        # Then check for new_search (both keys changed) post-normalization.
        # Final invariant enforcement will force previous anchor if locked.

        # Store anchor decision in metadata (NOT in state)
        normalization_metadata["anchor_locks"] = anchor_locks
        # Backward compat: also store as intent_decision for existing code
        normalization_metadata["intent_decision"] = {
            "intent": anchor_locks["intent"],
            "anchor_locked": anchor_locks["industry_locked"],  # legacy field
            "blocked_industry_candidate": anchor_locks["blocked_industry"],
            "previous_anchor": previous_anchor_industry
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

                # NOTE: We write all normalized values here.
                # Final invariant enforcement will overwrite if anchor is locked.
                normalization_results[field_name] = normalized_value
                normalization_metadata["field_results"][field_name] = result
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
        processing_time = (datetime.now() - normalization_start_time).total_seconds()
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
            # Store key even if None - preserves visibility of failed mappings
            normalized_keys[field_name] = result.get("normalized_key")

        # ALIGNMENT FIX: Also set "profession" key for scoring.py compatibility
        # scoring.py looks for normalized_keys.get("profession"), but extraction uses
        # "current_role" or "target_role" as field names
        profession_key = normalized_keys.get("current_role") or normalized_keys.get("target_role")
        if profession_key:
            normalized_keys["profession"] = profession_key
            logger.info(f"[{thread_id}] 🔑 PROFESSION KEY ALIGNMENT: Set normalized_keys['profession'] = '{profession_key}'")

        # ============================================================================
        # PHASE 1.5 HARDENING: Make anchor decisions using AnchorManager
        # This is the SINGLE DECISION POINT for all anchor updates.
        # Decisions are made AFTER ontology normalization, using validated keys.
        # ============================================================================
        current_message = state.get("current_message", "")

        # Get ontology confidence for normalized values
        industry_result = normalization_metadata["field_results"].get("target_industry", {})
        industry_confidence = industry_result.get("metadata", {}).get("confidence", 0.5)
        is_industry_ontology_hit = industry_result.get("success", False) and industry_result.get("normalized_key") is not None

        location_result = normalization_metadata["field_results"].get("location", {})
        location_confidence = location_result.get("metadata", {}).get("confidence", 0.5)
        is_location_ontology_hit = location_result.get("success", False) and location_result.get("normalized_key") is not None

        # Make anchor decisions via AnchorManager (single decision point)
        industry_decision = anchor_manager.should_update_anchor(
            field="target_industry",
            new_value=normalization_results.get("target_industry"),
            new_key=normalized_keys.get("target_industry"),
            confidence=industry_confidence,
            message=current_message,
            is_ontology_hit=is_industry_ontology_hit
        )

        location_decision = anchor_manager.should_update_anchor(
            field="location",
            new_value=normalization_results.get("location"),
            new_key=normalized_keys.get("location"),
            confidence=location_confidence,
            message=current_message,
            is_ontology_hit=is_location_ontology_hit
        )

        # Store anchor decisions in metadata for Phase 4b and final invariant
        normalization_metadata["anchor_decisions"] = {
            "industry": {
                "should_update": industry_decision.should_update,
                "final_value": industry_decision.final_value,
                "final_key": industry_decision.final_key,
                "state": industry_decision.state.value,
                "reason": industry_decision.reason,
                "confidence": industry_decision.confidence
            },
            "location": {
                "should_update": location_decision.should_update,
                "final_value": location_decision.final_value,
                "final_key": location_decision.final_key,
                "state": location_decision.state.value,
                "reason": location_decision.reason,
                "confidence": location_decision.confidence
            }
        }

        logger.info(f"[{thread_id}] 🔐 ANCHOR DECISIONS: industry={industry_decision.reason}, location={location_decision.reason}")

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

        # ============================================================================
        # CRITICAL: Respect anchor decisions in Phase 2
        # HARDENING: Use AnchorManager decisions instead of raw anchor_locks
        # INVARIANT: Phase 2 must never change anchors when LOCKED state.
        # The industry/location may be "missing" because anchor lock blocked it - don't bypass.
        # ============================================================================
        # Use anchor_decisions from AnchorManager (Phase 1.5 Hardening)
        anchor_decisions = normalization_metadata.get("anchor_decisions", {})
        industry_state = anchor_decisions.get("industry", {}).get("state", "unset")
        location_state = anchor_decisions.get("location", {}).get("state", "unset")

        # Anchor is considered locked if state is "locked" (not switching, not unset)
        industry_locked = industry_state == "locked"
        location_locked = location_state == "locked"

        # Also check legacy anchor_locks for backward compatibility during transition
        if not industry_locked:
            industry_locked = anchor_locks.get("industry_locked", False)
        if not location_locked:
            location_locked = anchor_locks.get("location_locked", False)

        # PRIORITY 1: Fill target_industry from current_role (profession mapping)
        # SKIP if anchor is locked (preserving previous anchor)
        if not normalization_results.get("target_industry") and normalization_results.get("current_role"):
            if industry_locked and previous_anchor_industry:
                logger.info(f"[{thread_id}] Phase 2: SKIPPED industry inference - anchor locked (state={industry_state}), preserving '{previous_anchor_industry}'")
            else:
                logger.info(f"[{thread_id}] Phase 2: Attempting to fill target_industry from current_role...")
                industry = fill_missing_industry_from_profession(normalization_results, thread_id)
                if industry:
                    normalization_results["target_industry"] = industry
                    field_sources["target_industry"] = "derived_from_profession"
                    phase2_filled_fields.append(f"target_industry (from profession)")
                    logger.info(f"[{thread_id}] Phase 2: Filled target_industry='{industry}' from profession")

        # PRIORITY 2: Fill target_industry from education (if still missing)
        # SKIP if anchor is locked (preserving previous anchor)
        if not normalization_results.get("target_industry") and normalization_results.get("education"):
            if industry_locked and previous_anchor_industry:
                logger.info(f"[{thread_id}] Phase 2: SKIPPED industry inference from education - anchor locked (state={industry_state}), preserving '{previous_anchor_industry}'")
            else:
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

        # HARDENING: Use get_or_recover_active_context() to prevent anchor loss
        # This function guarantees we NEVER lose anchors due to state corruption
        # If active_context is missing, it recovers from normalized_fields/normalized_keys
        active_context = get_or_recover_active_context(state, thread_id)
        state["active_context"] = active_context

        sticky_context = active_context.get("sticky_context", {
            "location": None,
            "industry": None,
            "last_updated_turn": None,
            "constraint_modifiers": {},  # P0: Persist must/prefer across turns
            "explicit_when_set": {  # NEW: Track whether field was explicit when anchor was set
                "location": False,
                "industry": False,
            }
        })
        # Ensure explicit_when_set exists (for backward compatibility with older states)
        if "explicit_when_set" not in sticky_context:
            sticky_context["explicit_when_set"] = {
                "location": False,
                "industry": False,
            }

        turn_count = state.get("turn_count", 0)
        intent = state.get("extraction_metadata", {}).get("intent", "")
        phase3_inherited_fields = []

        # Update sticky context with NEW explicitly provided values
        # FIX: Accept multiple valid sources, not just "explicit_user_input"
        # Profile data comes as "profile_inference", LLM extraction as "llm_extraction"
        # Without this fix, sticky_context never gets populated when user provides profile info
        valid_sources_for_sticky = ["explicit_user_input", "profile_inference", "llm_extraction", "ontology_match"]

        # Get explicit_fields from extraction_metadata for AC2 compliance
        explicit_fields = state.get("extraction_metadata", {}).get("explicit_fields", {})

        if normalization_results.get("location") and field_sources.get("location") in valid_sources_for_sticky:
            # Use update_sticky_context helper for AC2 compliance
            # This ensures explicit_when_set is ONLY updated when VALUE changes
            location_is_explicit = explicit_fields.get("location", False)
            update_sticky_context(
                sticky_context=sticky_context,
                field="location",
                value=normalization_results["location"],
                is_explicit=location_is_explicit,
                turn_count=turn_count,
                thread_id=thread_id
            )
            logger.info(f"[{thread_id}] Phase 3: Updated sticky location='{sticky_context['location']}' (source: {field_sources.get('location')}, explicit={location_is_explicit})")

        # NOTE: Industry update REMOVED from Phase 3
        # Industry anchor updates are now handled in Phase 4b AFTER gating
        # This prevents premature updates that bypass anchor protection
        if normalization_results.get("target_industry") and field_sources.get("target_industry") in valid_sources_for_sticky:
            logger.info(f"[{thread_id}] Phase 3: Deferring industry update to Phase 4b (pending anchor gating)")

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
                    # ============================================================================
                    # CRITICAL: When anchor is locked, use PREVIOUS KEY directly
                    # Don't re-normalize - that can return a different key and bypass anchor lock
                    # ============================================================================
                    previous_anchor_key = sticky_context.get("normalized_keys", {}).get("target_industry")
                    if anchor_locks["industry_locked"] and previous_anchor_key:
                        normalized_keys["target_industry"] = previous_anchor_key
                        logger.info(f"[{thread_id}] Phase 4: Anchor locked - using previous key='{previous_anchor_key}'")
                    else:
                        _, industry_meta = ontology_cache.normalize_term(
                            normalization_results["target_industry"], "industry"
                        )
                        industry_key = industry_meta.get("key")
                        if industry_key:
                            normalized_keys["target_industry"] = industry_key
                            logger.info(f"[{thread_id}] Phase 4: Synced inherited industry → key='{industry_key}'")

                if "location" in inherited_field and normalization_results.get("location"):
                    # P0 FIX: Handle location as either string or list
                    # Location can be inherited as a list (e.g., ['San Francisco, CA', 'San Jose, CA'])
                    # normalize_term expects a string, so extract first element if list
                    location_value = normalization_results["location"]
                    if isinstance(location_value, list):
                        location_value = location_value[0] if location_value else None
                    if location_value:
                        _, location_meta = ontology_cache.normalize_term(
                            location_value, "location"
                        )
                        location_key = location_meta.get("key")
                        if location_key:
                            normalized_keys["location"] = location_key
                            logger.info(f"[{thread_id}] Phase 4: Synced inherited location → key='{location_key}'")

        # STEP 2: Inherit keys directly from previous state when extraction didn't mention them
        # This catches cases where extraction returned None for a field the user didn't mention
        # Note: raw_extractions is a List[Dict], where each dict has "field" and "value" keys
        extracted_field_names = set()
        if isinstance(raw_extractions, list):
            for item in raw_extractions:
                if isinstance(item, dict):
                    extracted_field_names.add(item.get("field"))

        anchor_keys = ["target_industry", "location"]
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

        # ============================================================================
        # PHASE 4b: ANCHOR PRESERVATION (simplified after intent precedence)
        # GUARD 2 (explicit switch check) is now handled by intent precedence above.
        # Only GUARD 1 remains: preserve anchor when current is None.
        # ============================================================================
        logger.info(f"\n{'='*80}")
        logger.info(f"PHASE 4b: ANCHOR PRESERVATION")
        logger.info(f"{'='*80}")

        previous_industry_key = previous_anchor_industry_key
        current_industry_key = normalized_keys.get("target_industry")

        logger.info(f"[{thread_id}] Phase 4b: previous_anchor='{previous_industry_key}', current='{current_industry_key}'")

        # GUARD 1: Never clear an existing anchor (if previous exists and current is None)
        if previous_industry_key and current_industry_key is None:
            normalized_keys["target_industry"] = previous_industry_key
            logger.info(f"[{thread_id}] Phase 4b: ANCHOR PRESERVED (current was None) - keeping '{previous_industry_key}'")
        else:
            logger.info(f"[{thread_id}] Phase 4b: No anchor preservation needed")

        # ============================================================================
        # POST-NORMALIZATION NEW SEARCH DETECTION
        # HARDENING: Use AnchorManager.detect_new_search() for consistent logic
        # If BOTH ontology-validated keys changed vs previous, treat as new_search.
        # This only fires when both keys are valid AND actually different.
        # ============================================================================
        new_industry_key = normalized_keys.get("target_industry")
        new_location_key = normalized_keys.get("location")

        # Use AnchorManager for consistent new_search detection
        is_new_search = anchor_manager.detect_new_search(
            new_industry_key=new_industry_key,
            new_location_key=new_location_key
        )

        if is_new_search:
            # Unlock both anchors - user is starting fresh
            anchor_locks["industry_locked"] = False
            anchor_locks["location_locked"] = False
            anchor_locks["intent"] = "new_search"
            # Update anchor_decisions to reflect new_search state
            normalization_metadata["anchor_decisions"]["industry"]["state"] = "set"
            normalization_metadata["anchor_decisions"]["location"]["state"] = "set"
            logger.info(f"[{thread_id}] NEW SEARCH DETECTED (via AnchorManager): both anchors changed, unlocking")

        # ============================================================================
        # FINAL INVARIANT ENFORCEMENT: AnchorManager decisions are authoritative
        # HARDENING: Use AnchorDecision.final_key/final_value from Phase 1.5
        # If anchor state is LOCKED, the key/value MUST equal what AnchorManager decided.
        # This is the single structural gate - all upstream mutations are irrelevant.
        # ============================================================================
        anchor_decisions = normalization_metadata.get("anchor_decisions", {})

        # Industry anchor enforcement
        industry_decision = anchor_decisions.get("industry", {})
        if industry_decision.get("state") == "locked" and industry_decision.get("final_key"):
            normalized_keys["target_industry"] = industry_decision["final_key"]
            normalization_results["target_industry"] = industry_decision["final_value"]
            logger.info(f"[{thread_id}] 🔐 ANCHOR ENFORCED (industry): key='{industry_decision['final_key']}' [{industry_decision.get('reason', 'locked')}]")
        elif anchor_locks.get("industry_locked") and previous_anchor_industry_key:
            # Fallback to legacy anchor_locks during transition
            normalized_keys["target_industry"] = previous_anchor_industry_key
            normalization_results["target_industry"] = previous_anchor_industry
            logger.info(f"[{thread_id}] 🔐 ANCHOR ENFORCED (industry, legacy): key='{previous_anchor_industry_key}'")

        # Location anchor enforcement
        location_decision = anchor_decisions.get("location", {})
        if location_decision.get("state") == "locked" and location_decision.get("final_key"):
            normalized_keys["location"] = location_decision["final_key"]
            normalization_results["location"] = location_decision["final_value"]
            logger.info(f"[{thread_id}] 🔐 ANCHOR ENFORCED (location): key='{location_decision['final_key']}' [{location_decision.get('reason', 'locked')}]")
        elif anchor_locks.get("location_locked") and previous_anchor_location_key:
            # Fallback to legacy anchor_locks during transition
            normalized_keys["location"] = previous_anchor_location_key
            normalization_results["location"] = previous_anchor_location
            logger.info(f"[{thread_id}] 🔐 ANCHOR ENFORCED (location, legacy): key='{previous_anchor_location_key}'")

        # Update state with final normalized_keys
        state["normalized_keys"] = normalized_keys

        # ============================================================================
        # PERSIST ANCHORS TO STICKY_CONTEXT for next turn
        # ============================================================================
        active_context = state.get("active_context", {}) or {}
        sticky_context = active_context.get("sticky_context", {}) or {}

        # Store normalized_keys for next turn's anchor gating
        sticky_context["normalized_keys"] = normalized_keys

        # Update sticky_context with GATED values
        # Use update_sticky_context helper for AC2 compliance
        final_industry = normalization_results.get("target_industry")
        if final_industry:
            industry_is_explicit = explicit_fields.get("target_industry", False)
            update_sticky_context(
                sticky_context=sticky_context,
                field="target_industry",
                value=final_industry,
                is_explicit=industry_is_explicit,
                turn_count=state.get("turn_count", 0),
                thread_id=thread_id
            )
            logger.info(f"[{thread_id}] Persisted industry anchor='{final_industry}' (explicit={industry_is_explicit})")

        final_location = normalization_results.get("location")
        if final_location:
            location_is_explicit = explicit_fields.get("location", False)
            update_sticky_context(
                sticky_context=sticky_context,
                field="location",
                value=final_location,
                is_explicit=location_is_explicit,
                turn_count=state.get("turn_count", 0),
                thread_id=thread_id
            )
            logger.info(f"[{thread_id}] Persisted location anchor='{final_location}' (explicit={location_is_explicit})")

        active_context["sticky_context"] = sticky_context
        state["active_context"] = active_context
        logger.info(f"{'='*80}\n")

        # ============================================================================
        # PHASE 5: REMOVED - constraint_strength computation
        # Replaced by data-aware filtering in core/field_coverage.py
        # explicit_fields is preserved in normalization_metadata for scoring boosts
        # ============================================================================
        logger.info(f"[{thread_id}] Phase 5: constraint_strength REMOVED - using data-aware filtering")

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
