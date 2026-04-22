# backend/graph/nodes/extraction/extraction.py
"""
Advanced Intent & Entity Extraction Engine with Cross-Industry Intelligence

REFACTORED ARCHITECTURE (2024-12):
This file is the main orchestrator. All implementation details are in sibling modules.

Module Structure (all in graph/nodes/extraction/):
- extraction.py: Main orchestrator (this file)
- extraction_predetect.py: Pre-detection (acronyms, ontology terms, raw extractions)
- extraction_context.py: Context management (continuation, context building)
- extraction_llm.py: LLM functions (intent patterns, confidence, JSON parsing)
- extraction_validate.py: Validation (extraction validation, entity enhancement)
- extraction_postprocess.py: Post-processing (field mapping, state updates)
- extraction_dimensions.py: Dimension mapping (10-dimension analysis)
- sanitize.py: Field sanitization utilities
- types.py: Type definitions

CAPABILITIES:
- Multi-Intent Detection: 5 core intents (search, share_info, greeting, clarification, portfolio)
- Comprehensive Entity Extraction: 27+ profile fields with semantic validation
- Cross-Industry Framework: Smart role-based vs industry-specific extraction
- Temporal Context Analysis: Career stages, transitions, aspirational goals
- Geographic Intelligence: Multi-location, remote work, location preferences
- Company Filtering: Size, type, funding stage, work arrangements

TECHNICAL FEATURES:
- Gemini 2.5 Flash integration with comprehensive error handling
- Real-time metrics collection and performance tracking
- Semantic fallback patterns for enhanced accuracy
- Clean verbose LLM response processing for downstream nodes
"""

from graph.state import ConversationState
from core.llm import llm
from core.metrics import metrics_collector
from middleware.error_handler import get_error_handler
import json
import logging
from typing import Dict, Any
import httpx
from postgrest.exceptions import APIError as PostgrestAPIError
from datetime import datetime

# Phase 1 Hardening: LLM retry with exponential backoff
from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception_type,
    before_sleep_log,
    RetryError
)

# ============================================================================
# MODULAR EXTRACTION PIPELINE IMPORTS
# All implementation functions are imported from sibling modules
# ============================================================================

# Pre-detection functions (acronym detection, ontology term detection)
from graph.components.extraction.extraction_predetect import (
    detect_known_acronyms,
    detect_terms_with_ontology,
    detect_raw_extractions,
    detect_career_transition,
    KNOWN_ACRONYMS,
    KNOWN_PHRASES,
    SPECIALIZED_TERMS,
)

# Context management functions (continuation detection, context building)
from graph.components.extraction.extraction_context import (
    detect_continuation_context,
    parse_conversation_context,
    build_extraction_context,
)

# LLM functions (intent patterns, confidence calibration, JSON parsing)
from graph.components.extraction.extraction_llm import (
    detect_intent_patterns,
    calibrate_llm_confidence,
    parse_and_validate_json,
    detect_constraint_modifiers,  # P0: must vs prefer classification
    INTENT_TAXONOMY,
    EXTRACTION_SCHEMA,
    CONFIDENCE_FACTORS,
    AMBIGUOUS_ROLES,
    AMBIGUOUS_INDUSTRIES,
)

# Validation functions (extraction validation, entity enhancement)
from graph.components.extraction.extraction_validate import (
    validate_extraction,
    validate_all_fields,  # Phase 2 Hardening: Multi-field validation
    enhance_entity_extraction,
    detect_ambiguities,
)

# Post-processing functions (field mapping, state updates, logging)
from graph.components.extraction.extraction_postprocess import (
    clean_llm_response_value,
    map_entities_to_standard_fields,
    post_process_extraction,
    update_state_with_results,
    handle_empty_message,
    log_extraction_results,
    check_pending_clarifications,
    detect_explicit_fields,  # NEW: For constraint strength tracking
    CONFIDENCE_THRESHOLDS,
    merge_extraction_results,  # Phase 3 Hardening: Confidence-weighted merge
)

# Dimension mapping functions (10-dimension mapping)
from graph.components.extraction.extraction_dimensions import (
    map_to_10_dimensions,
)

# Configure detailed logging
logger = logging.getLogger(__name__)
error_handler = get_error_handler("extraction")


# ============================================================================
# PHASE 1 HARDENING: LLM RETRY WITH EXPONENTIAL BACKOFF
# ============================================================================

# Retry configuration constants
LLM_MAX_RETRIES = 3
LLM_RETRY_MIN_WAIT = 1  # seconds
LLM_RETRY_MAX_WAIT = 10  # seconds


@retry(
    stop=stop_after_attempt(LLM_MAX_RETRIES),
    wait=wait_exponential(multiplier=1, min=LLM_RETRY_MIN_WAIT, max=LLM_RETRY_MAX_WAIT),
    retry=retry_if_exception_type((TimeoutError, ConnectionError, Exception)),
    before_sleep=before_sleep_log(logger, logging.WARNING),
    reraise=True
)
async def _call_llm_with_retry(prompt: str, thread_id: str) -> str:
    """
    Call LLM with retry logic for resilience.

    Phase 1 Hardening (V5 fix): Prevents single LLM failure from crashing extraction.
    Uses exponential backoff: 1s → 2s → 4s (max 10s)

    Args:
        prompt: The extraction prompt to send to LLM
        thread_id: For logging context

    Returns:
        Raw response content from LLM

    Raises:
        RetryError: If all retries exhausted
    """
    logger.debug(f"[{thread_id}] Calling LLM (with retry protection)")
    response = await llm.ainvoke(prompt)
    return response.content

# JSON Schema validation (optional)
try:
    import jsonschema
    from jsonschema import validate, ValidationError
    JSONSCHEMA_AVAILABLE = True
except ImportError:
    JSONSCHEMA_AVAILABLE = False
    logger.warning("jsonschema not available - install with 'pip install jsonschema' for enhanced validation")

# Import OntologyService for primary detection
try:
    from core.ontology_cache import get_ontology_cache, DetectedTerm
    ONTOLOGY_SERVICE_AVAILABLE = True
except ImportError:
    logger.warning("OntologyService not available, falling back to KNOWN_ACRONYMS")
    ONTOLOGY_SERVICE_AVAILABLE = False


# ============================================================================
# MAIN EXTRACTION ENTRY POINT
# ============================================================================

async def extract_with_gemini(state: ConversationState) -> ConversationState:
    """
    Enhanced Gemini-based extraction with full observability
    EXPANDED: Now extracts all 27 profile fields from conversation
    FIXED: Cleans verbose LLM responses before passing to profile management

    Features (PRESERVED):
    - Comprehensive input/output logging
    - Confidence scoring and validation
    - Context-aware extraction
    - Structured error handling
    - Metrics tracking
    - LangSmith integration
    """
    thread_id = state.get("thread_id", "unknown")
    message = state.get("current_message", "")
    context = state.get("conversation_context", {})
    turn = state.get("turn_count", 0)

    # Trace: extraction entry point
    logger.info(f"🔍 [{thread_id}] EXTRACT_WITH_GEMINI ENTRY - Message: '{message}'")

    # Trace: current_search from state (turn classification)
    # FIXED: Changed from logger.error to logger.debug (was incorrectly using ERROR level)
    current_search_from_state = context.get("current_search", {})
    logger.debug(f"[{thread_id}] EXTRACTION ENTRY - current_search from state: {current_search_from_state}")
    logger.debug(f"[{thread_id}] EXTRACTION ENTRY - conversation_context keys: {list(context.keys())}")
    profile = state.get("profile", {})
    messages = state.get("messages", [])

    # Check for pending clarifications (multi-turn slot filling)
    check_pending_clarifications(state)

    logger.info(f"\n{'='*80}")
    logger.info(f"EXTRACTION NODE - EXPANDED 27-FIELD EXTRACTION")
    logger.info(f"Thread ID: {thread_id}")
    logger.info(f"Turn Count: {context.get('turn_count', 0) + 1}")
    logger.info(f"Message Length: {len(message)} chars")
    logger.info(f"Previous Context: {list(context.keys())}")
    logger.info(f"Profile Completeness: {len(profile)} fields")
    logger.info(f"{'='*80}")

    # Initialize extraction results (PRESERVED)
    extraction_results = {
        "success": False,
        "intent": "unclear",
        "confidence": 0.0,
        "extracted_fields": {},
        "validation_errors": [],
        "processing_time": 0.0,
        "gemini_calls": 0,
        "fallback_used": False
    }

    start_time = datetime.now()

    try:
        # Input validation (PRESERVED)
        if not message or len(message.strip()) < 2:
            logger.warning(f"[{thread_id}] Empty or too short message: '{message}'")
            handle_empty_message(state, extraction_results)
            return state

        # Prepare extraction context
        # Pass state fields that contain previous search criteria for context building
        enriched_context = {
            **context,
            "normalized_fields": state.get("normalized_fields", {}),
            "sticky_context": state.get("sticky_context", {}),
            "search_context": state.get("search_context", {}),
            "current_search": state.get("current_search", {}),
            "turn_count": state.get("turn_count", 0),
        }
        extraction_context = build_extraction_context(messages, profile, enriched_context)
        logger.info(f"[{thread_id}] Built extraction context: {len(extraction_context)} chars")

        # DEPRECATED: Old pattern-based continuation detection (kept for backwards compatibility)
        # This is now neutered and returns neutral metadata
        continuation_metadata = detect_continuation_context(message, context)
        logger.info(f"[{thread_id}] DEPRECATED continuation check (ignored): {continuation_metadata}")

        # NEW: Get authoritative turn classification from turn_utils.py
        # This will be used after extraction to determine context preservation
        # Import is deferred to avoid circular dependency (extraction → turn_utils → extraction)
        from graph.components.turn_utils.turn_utils import classify_turn_with_fallback, get_preserve_fields

        # We'll call classify_turn_with_fallback AFTER extraction completes
        # to determine which fields to preserve from SearchContext

        # Primary extraction attempt (STRUCTURAL ENHANCEMENT)
        try:
            # Parse conversation context for pattern detection
            conversation_context = parse_conversation_context(context)

            # Step 1: Pattern-based intent detection (robust fallback)
            logger.info(f"[{thread_id}] Performing structural pattern-based intent detection")
            pattern_result = detect_intent_patterns(message, conversation_context)
            logger.info(f"[{thread_id}] Pattern detection: {pattern_result['top_intent']} (confidence: {pattern_result['confidence']:.2f})")

            # Step 2: LLM-based extraction (comprehensive entity extraction)
            logger.info(f"[{thread_id}] Performing LLM-based extraction")
            llm_result = await _perform_llm_extraction(
                message, extraction_context, thread_id, continuation_metadata
            )
            logger.info(f"[{thread_id}] LLM detection: {llm_result.get('intent')} (confidence: {llm_result.get('confidence', 0.5):.2f})")

            # Step 3: Multi-factor confidence calibration
            logger.info(f"[{thread_id}] Calibrating confidence with multi-factor analysis")
            calibrated_result = calibrate_llm_confidence(llm_result, pattern_result)
            logger.info(f"[{thread_id}] Calibrated result: {calibrated_result['intent']} (confidence: {calibrated_result['confidence']:.2f}, quality: {calibrated_result['quality']})")

            # Step 4: Enhanced entity extraction
            logger.info(f"[{thread_id}] Enhancing entity extraction structurally")
            enhanced_entities = enhance_entity_extraction(
                llm_result.get('extracted_fields', {}),
                message,
                calibrated_result['intent'],
                continuation_metadata
            )

            # Validate extraction to catch LLM hallucinations or false profile fallbacks
            # Legacy: Industry-only validation (kept for backwards compatibility)
            validation = validate_extraction(enhanced_entities, message, thread_id, continuation_metadata)
            if not validation["valid"]:
                logger.error(f"[{thread_id}] ❌ EXTRACTION VALIDATION FAILED: {validation['reason']}")
                logger.error(f"[{thread_id}] Extracted '{validation.get('extracted_industry')}' but not in message")
                # Clear the invalid extraction - downstream nodes will handle missing industry
                enhanced_entities.pop('target_industry', None)
            else:
                logger.info(f"[{thread_id}] ✅ Extraction validated (confidence: {validation.get('confidence', 1.0):.2f})")

            # Phase 2 Hardening (V2 fix): Validate ALL critical fields, not just industry
            all_field_validations = validate_all_fields(enhanced_entities, message, thread_id, continuation_metadata)
            invalid_fields = []
            for field_name, field_validation in all_field_validations.items():
                if not field_validation["valid"]:
                    fallback = field_validation.get("fallback")
                    if fallback is None:
                        # Remove invalid field entirely
                        enhanced_entities.pop(field_name, None)
                        invalid_fields.append(field_name)
                        logger.warning(f"[{thread_id}] Removed invalid field: {field_name}='{field_validation['value']}'")
                    # If fallback is "preserve_raw", keep the value as-is (logged but not removed)

            if invalid_fields:
                logger.info(f"[{thread_id}] Phase 2 validation removed {len(invalid_fields)} invalid fields: {invalid_fields}")

            # CRITICAL: Authoritative turn classification + context preservation using SearchContext
            # Step 1: Get turn classification from turn_utils.py (single source of truth)
            from core.search_context import get_search_context

            # Build minimal state dict for turn classification and SearchContext reading
            turn_state = {
                'conversation_context': context,
                'extracted_fields': enhanced_entities,
                'messages': messages
            }

            # Call classify_turn_with_fallback with correct parameters
            turn_classification = await classify_turn_with_fallback(
                message=message,
                intent=calibrated_result['intent'],
                extracted_fields=enhanced_entities,
                conversation_context=context,
                pending_clarifications=context.get('pending_clarifications', []),
                shown_companies=context.get('shown_companies', []),
                thread_id=thread_id
            )

            logger.info(f"🔍 [{thread_id}] Turn classification: {turn_classification['turn_type']} "
                       f"(preserve: {turn_classification.get('preserve_context', False)})")

            # Step 2: If turn classification says preserve context, merge from SearchContext
            if turn_classification.get('preserve_context', False):
                # Get fields to preserve based on turn type (refinement vs continuation)
                preserve_fields = get_preserve_fields(turn_classification)

                # PR1 FIX: Exclude switched_field from preservation
                # When query rewriting detects a field switch (e.g., "What about fintech?"),
                # we should NOT preserve that field from SearchContext - the new value should win
                query_rewrite_meta = state.get("query_rewrite_metadata", {})
                switched_field = query_rewrite_meta.get("switched_field")
                if switched_field and switched_field in preserve_fields:
                    preserve_fields = [f for f in preserve_fields if f != switched_field]
                    logger.info(f"🔄 [{thread_id}] FIELD SWITCH: Excluded '{switched_field}' from preservation (new value: {query_rewrite_meta.get('switched_value')})")

                logger.info(f"🔄 [{thread_id}] Preserving fields from SearchContext: {preserve_fields}")

                # Read values from SearchContext (single source of truth)
                search_ctx = get_search_context(turn_state)

                # Map SearchContext field names to extraction field names
                field_mapping = {
                    'industry': 'target_industry',
                    'location': 'location',
                    'role': 'current_role',
                    'company_type': 'target_company_type',
                    'company_name': 'company',
                    'skills': 'target_skills',
                    'remote_friendly': 'remote_friendly'
                }

                # Merge preserved fields
                # CRITICAL: For refinements, ALWAYS use SearchContext value (don't let LLM overwrite preserved fields)
                for sc_field in preserve_fields:
                    extraction_field = field_mapping.get(sc_field, sc_field)
                    sc_value = getattr(search_ctx, sc_field, None)

                    if sc_value:
                        # Always preserve from SearchContext (overwrite any LLM hallucination)
                        if extraction_field in enhanced_entities:
                            logger.info(f"🔄 [{thread_id}] Overwriting LLM extraction {extraction_field}={enhanced_entities[extraction_field]} → {sc_value} from SearchContext")
                        enhanced_entities[extraction_field] = sc_value
                        logger.info(f"✅ [{thread_id}] Preserved from SearchContext: {extraction_field}={sc_value}")
            else:
                logger.info(f"🆕 [{thread_id}] New search - no context preservation")

            # 🔍 DEBUG LOGGING: Critical Industry Change Detection (2024-12-02)
            # Log extraction results BEFORE any downstream processing to diagnose industry change bug
            logger.info(f"🔍 [{thread_id}] ========== EXTRACTION RESULTS DEBUG ==========")
            logger.info(f"🔍 [{thread_id}] User Message: '{message}'")
            logger.info(f"🔍 [{thread_id}] Detected Intent: {calibrated_result['intent']} (confidence: {calibrated_result['confidence']:.2f})")
            logger.info(f"🔍 [{thread_id}] EXTRACTED FIELDS:")
            logger.info(f"🔍 [{thread_id}]   - target_industry: {enhanced_entities.get('target_industry', 'NONE')}")
            logger.info(f"🔍 [{thread_id}]   - target_company_type: {enhanced_entities.get('target_company_type', 'NONE')}")
            logger.info(f"🔍 [{thread_id}]   - location: {enhanced_entities.get('location', 'NONE')}")
            logger.info(f"🔍 [{thread_id}]   - current_role: {enhanced_entities.get('current_role', 'NONE')}")
            logger.info(f"🔍 [{thread_id}]   - target_role: {enhanced_entities.get('target_role', 'NONE')}")
            logger.info(f"🔍 [{thread_id}] TURN CLASSIFICATION:")
            logger.info(f"🔍 [{thread_id}]   - Turn type: {turn_classification['turn_type']}")
            logger.info(f"🔍 [{thread_id}]   - Preserve context: {turn_classification.get('preserve_context', False)}")
            logger.info(f"🔍 [{thread_id}]   - Reasoning: {turn_classification.get('reasoning', 'N/A')}")
            if turn_classification.get('preserve_context', False):
                preserve_fields = get_preserve_fields(turn_classification)
                logger.info(f"🔍 [{thread_id}]   - Fields to preserve: {preserve_fields}")
            logger.info(f"🔍 [{thread_id}] ============================================")

            # P0: Detect constraint modifiers (must vs prefer) for each extracted entity
            constraint_modifiers = detect_constraint_modifiers(message, enhanced_entities)
            if constraint_modifiers:
                logger.info(f"🔍 [{thread_id}] Constraint modifiers detected: {constraint_modifiers}")

            # NEW: Detect which fields were EXPLICITLY mentioned vs inferred
            # This is critical for constraint strength computation in normalization
            explicit_fields = detect_explicit_fields(enhanced_entities, message, thread_id)
            logger.info(f"🔍 [{thread_id}] Explicit fields: {explicit_fields}")

            # Compile final results (include all required fields for update_state_with_results)
            extraction_results = {
                "success": True,
                "intent": calibrated_result['intent'],
                "confidence": calibrated_result['confidence'],
                "extracted_fields": enhanced_entities,
                "constraint_modifiers": constraint_modifiers,  # P0: must vs prefer for each field
                "explicit_fields": explicit_fields,  # NEW: Which fields were explicitly mentioned vs inferred
                "quality": calibrated_result['quality'],
                "method": calibrated_result['calibration_method'],
                "agreement": calibrated_result['agreement'],
                "pattern_analysis": pattern_result,
                "llm_analysis": llm_result,
                "confidence_factors": calibrated_result['factors'],
                "continuation_metadata": continuation_metadata,  # DEPRECATED - kept for backwards compatibility
                "turn_classification": turn_classification,  # NEW - authoritative turn classification from turn_utils.py
                "processing_metadata": {
                    "pattern_matches": pattern_result.get('pattern_matches', []),
                    "mixed_intents": pattern_result.get('mixed_intents', []),
                    "llm_fallback_used": llm_result.get('fallback_used', False)
                },
                # Required fields for update_state_with_results
                "gemini_calls": 1,  # LLM was called once
                "validation_errors": [],
                "processing_time": (datetime.now() - start_time).total_seconds(),
                "fallback_used": llm_result.get('fallback_used', False)
            }

            logger.info(f"[{thread_id}] ✅ Enhanced extraction complete: {extraction_results['intent']} (confidence: {extraction_results['confidence']:.3f}, quality: {extraction_results['quality']})")

            # Track extraction success with enhanced metrics
            metrics_collector.track_extraction_success(
                thread_id,
                extraction_results["success"],
                extraction_results["confidence"]
            )

            # Track additional quality metrics
            if hasattr(metrics_collector, 'track_intent_quality'):
                metrics_collector.track_intent_quality(
                    thread_id,
                    extraction_results["intent"],
                    extraction_results["quality"],
                    extraction_results["method"],
                    extraction_results["agreement"]
                )

        except (httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as extraction_error:
            # TD1-2: Avoid blind exception handling; primary extraction can fail for expected transport/runtime/shape errors.
            logger.error(f"[{thread_id}] Primary extraction failed: {extraction_error}")
            error_id = error_handler.capture_error(
                extraction_error,
                thread_id=thread_id,
                context={"message": message[:100], "stage": "primary_extraction"}
            )

            # Attempt fallback extraction (PRESERVED)
            extraction_results = await _perform_fallback_extraction(
                message, thread_id
            )
            extraction_results["fallback_used"] = True
            extraction_results["primary_error_id"] = error_id

        # Post-process and validate results (PRESERVED)
        extraction_results = post_process_extraction(
            extraction_results, message, context, thread_id
        )

        # Update state with comprehensive results (ENHANCED with turn classification)
        # NOTE: await needed because update_state_with_results now uses async LLM fallback
        await update_state_with_results(
            state,
            extraction_results,
            thread_id,
            message=message,
            conversation_context=conversation_context  # Pass parsed context for turn classification
        )

        # ADD DIMENSION MAPPING (Phase 1 Enhancement)
        # Map to 10 dimensions if extraction was successful (even with empty fields - pattern matching works)
        if extraction_results["success"]:
            dimensions = map_to_10_dimensions(
                extraction_results["extracted_fields"] or {},  # Handle None/empty case
                message,
                extraction_results["intent"]
            )
            state["dimensions"] = dimensions
            logger.info(f"[{thread_id}] Mapped to {len(dimensions)} dimensions")

        # ============================================
        # CLEAN SEPARATION: Populate raw_extractions
        # These are RAW terms (not normalized) for the normalization node to process
        # Architecture (2024-11-29): extraction outputs raw, normalization converts to canonical
        # ============================================
        raw_extractions = detect_raw_extractions(message)
        state["raw_extractions"] = raw_extractions
        logger.info(f"[{thread_id}] Raw extractions: {len(raw_extractions)} terms detected (no normalization yet)")

        # Log final results (ENHANCED)
        processing_time = (datetime.now() - start_time).total_seconds()
        extraction_results["processing_time"] = processing_time

        log_extraction_results(extraction_results, thread_id)

        return state

    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; extraction node should only fall back on expected transport/shape errors.
        # Handle catastrophic failure (PRESERVED)
        error_id = error_handler.capture_error(
            e,
            thread_id=thread_id,
            context={"message": message, "stage": "extraction_node"}
        )

        logger.error(f"[{thread_id}] Extraction node catastrophic failure: {error_id}")

        # Set minimal state for graceful degradation
        state["extracted_fields"] = {}
        state["raw_extractions"] = []  # Initialize raw_extractions even on error
        state["extraction_metadata"] = {
            "success": False,
            "intent": "error",
            "confidence": 0.0,
            "error_id": error_id,
            "error_type": "catastrophic_failure"
        }

        return state


# ============================================================================
# ORCHESTRATION FUNCTIONS
# These coordinate the extraction pipeline and handle LLM interactions
# ============================================================================

async def _perform_primary_extraction_with_context_fix(message: str, context: str, thread_id: str, continuation_metadata: Dict[str, Any] = None) -> Dict[str, Any]:
    """
    Enhanced extraction with context-aware intent detection
    """
    # First, get the base extraction (existing code)
    extraction_result = await _perform_primary_extraction(message, context, thread_id, continuation_metadata)

    # Parse conversation context for intent refinement
    try:
        context_lines = context.split('\n')
        conversation_context = {}

        for line in context_lines:
            if "CURRENT SEARCH:" in line:
                idx = line.index("CURRENT SEARCH:")
                search_json = line[idx + len("CURRENT SEARCH:"):].strip()
                if search_json and search_json != "None":
                    conversation_context["current_search"] = json.loads(search_json)
            elif "shown_companies" in line:
                # Extract shown companies count or list if available
                pass

        # Refine intent with context
        context_intent = await _detect_intent_with_context(
            message,
            conversation_context,
            extraction_result.get("extracted_fields", {})
        )

        # Override intent if context provides better understanding
        if context_intent["intent"] and context_intent["confidence"] > extraction_result["confidence"]:
            logger.info(f"[{thread_id}] Context-aware intent override: {extraction_result['intent']} → {context_intent['intent']}")
            extraction_result["intent"] = context_intent["intent"]
            extraction_result["confidence"] = context_intent["confidence"]
            extraction_result["context_aware"] = True

            if context_intent.get("needs_clarification"):
                extraction_result["needs_clarification"] = True
                extraction_result["clarification_context"] = {
                    "reason": context_intent.get("clarification_reason"),
                    "current": context_intent.get("current_context"),
                    "new": context_intent.get("new_context")
                }

    except (json.JSONDecodeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Context parsing/intent refinement is best-effort; suppress expected parse/shape failures.
        logger.warning(f"[{thread_id}] Context-aware intent detection failed: {e}")
        # Fall back to original extraction

    return extraction_result


async def _perform_llm_extraction(message: str, context: str, thread_id: str, continuation_metadata: Dict[str, Any] = None) -> Dict[str, Any]:
    """
    Renamed and enhanced version of the original _perform_primary_extraction.
    Focuses purely on LLM-based extraction without confidence override.
    """
    return await _perform_primary_extraction(message, context, thread_id, continuation_metadata)


async def _perform_fallback_extraction(message: str, thread_id: str) -> Dict[str, Any]:
    """Perform simple fallback extraction when primary method fails (PRESERVED)"""

    logger.warning(f"[{thread_id}] Performing fallback extraction")

    # Simple pattern-based extraction as fallback
    message_lower = message.lower()

    # Basic intent detection (PRESERVED)
    intent = "unclear"
    confidence = 0.3
    extracted_fields = {}

    # Simple patterns (PRESERVED)
    search_patterns = ["show", "find", "list", "search", "companies", "opportunities"]
    more_patterns = ["more", "continue", "next", "additional"]
    info_patterns = ["i am", "i'm", "my", "i have", "i work"]

    if any(pattern in message_lower for pattern in search_patterns):
        intent = "search_companies"
        confidence = 0.5
    elif any(pattern in message_lower for pattern in more_patterns):
        intent = "get_more_results"
        confidence = 0.6
    elif any(pattern in message_lower for pattern in info_patterns):
        intent = "share_info"
        confidence = 0.4

    return {
        "success": True,
        "intent": intent,
        "confidence": confidence,
        "extracted_fields": extracted_fields,
        "raw_entities": {},
        "reasoning": "Fallback pattern matching",
        "context_used": [],
        "ambiguities": ["Fallback extraction - limited accuracy"],
        "gemini_calls": 0,
        "validation_errors": ["Primary extraction failed"],
        "fallback_used": True
    }


async def _perform_primary_extraction(message: str, context: str, thread_id: str, continuation_metadata: Dict[str, Any] = None) -> Dict[str, Any]:
    """
    Perform primary Gemini extraction with expanded 27-field capability

    This function builds the comprehensive extraction prompt and calls the LLM.
    It contains the extensive prompt engineering for accurate entity extraction.
    """

    logger.info(f"[{thread_id}] Starting primary extraction")

    # Pre-detect known acronyms before LLM call
    pre_detected = detect_known_acronyms(message)
    acronym_hint = ""

    # Safe access - only add hint if we specifically detected an industry
    # BUT skip the hint if the raw token is also a known location (country/city).
    # The LLM has sentence-level context to decide which field it belongs to;
    # a forced hint would bias it toward the wrong field (e.g. "netherlands" as industry).
    detected_industry = pre_detected.get('target_industry')
    if detected_industry:
        raw_token = pre_detected.get('_raw_target_industry_token', detected_industry)
        # Check if this token is also a location — if so, don't force the LLM
        _skip_hint = False
        try:
            from core.ontology_cache import get_ontology_cache
            _ont = get_ontology_cache()
            if _ont.lookup_term(raw_token, "location"):
                _skip_hint = True
                logger.info(f"[{thread_id}] Skipping industry hint for '{raw_token}' (also a known location)")
        except (ImportError, RuntimeError):
            pass
        if not _skip_hint:
            acronym_hint = f"\n\n🔍 CRITICAL: Detected '{raw_token}' in query - MUST extract as target_industry"
            logger.info(f"[{thread_id}] Injecting acronym hint into LLM prompt: {raw_token}")

    # Pre-detect career transition patterns before LLM call
    # This helps ensure accurate extraction of both current_role and target_role
    career_transition = detect_career_transition(message)
    transition_hint = ""
    if career_transition:
        pre_detected.update(career_transition)  # Merge into pre_detected for later use
        current = career_transition.get('current_role', '')
        target = career_transition.get('target_role', '')
        transition_hint = f"\n\n🔄 CAREER TRANSITION DETECTED: User wants to transition from '{current}' to '{target}' - MUST extract current_role: '{current}' AND target_role: '{target}'"
        logger.info(f"[{thread_id}] Injecting career transition hint: {current} → {target}")

    # Build the extraction prompt
    prompt = f"""You are extracting search criteria from a multi-turn career search conversation.

CONTEXT:
{context[:800]}

CURRENT MESSAGE: "{message}"{acronym_hint}{transition_hint}

================================================================================
🚨 CRITICAL: MULTI-TURN QUERY RESOLUTION (READ THIS FIRST) 🚨
================================================================================

This is a CONVERSATIONAL search. The user's message may be INCOMPLETE because they
expect you to understand it in context. You MUST mentally REWRITE the message into
a complete, standalone query before extracting.

STEP 1: Check if PREVIOUS SEARCH CRITERIA exists in the context above.
STEP 2: If the current message is SHORT or ELLIPTICAL, mentally expand it:

ELLIPTICAL QUERY PATTERNS (user omits words understood from context):
- "What about X?" → User wants to SWITCH to X (replace the relevant field with X)
- "How about Y?" → User wants to SWITCH to Y
- "Or Z?" → User wants to SWITCH to Z
- "Only startups" → User wants to ADD/FILTER by startups
- "In Berlin" → User wants to SWITCH location to Berlin
- "Show me more" → User wants MORE of same search (no new extraction needed)

EXAMPLE RESOLUTIONS:
• Previous: industry=AI, location=London
  Message: "What about fintech?"
  Mental rewrite: "Show me fintech companies in London"
  Extract: target_industry="fintech" (location inherited, don't re-extract)

• Previous: industry=healthcare, location=Berlin
  Message: "How about Amsterdam?"
  Mental rewrite: "Show me healthcare companies in Amsterdam"
  Extract: location="Amsterdam" (industry inherited, don't re-extract)

• Previous: industry=fintech, location=London
  Message: "Only remote ones"
  Mental rewrite: "Show me remote fintech companies in London"
  Extract: work_env_type="remote" (other fields inherited)

CRITICAL RULE: When user changes ONE field, ONLY extract that ONE field.
Do NOT re-extract unchanged fields - they will be inherited from context.

🚨 TOPIC SWITCH DETECTION (HIGHEST PRIORITY):
If the user's current message mentions a new industry, location, or role that differs
from previous turns, ALWAYS extract the new value as the primary field. The user is
changing topics. Do NOT preserve previous turn values when the user explicitly names
something new.
Example: if previous turns discussed healthcare and the user now says
"now fintech in Amsterdam", extract target_industry="fintech" AND location="Amsterdam".
The old industry ("healthcare") is GONE — do NOT carry it forward.

================================================================================

EXTRACTION RULES:
- "Show me companies in X" → extract X as target_industry
- "companies in Y" (where Y is a location) → extract Y as location
- "AI" or "artificial intelligence" → target_industry: "AI"
- "Netherlands" or "Amsterdam" → location: "Netherlands" or "Amsterdam"

EDUCATIONAL BACKGROUND QUERIES:
- "companies if I studied X" → extract X as education field
- "tech companies if I studied physics" → target_industry: "technology", education: "physics"
- "companies for physics" → target_industry: "physics"
- If someone mentions studying a field, capture it as education
- If they want companies in that field, also set as target_industry

🚨🚨🚨 CRITICAL: INDUSTRY CHANGE DETECTION - HIGHEST PRIORITY 🚨🚨🚨
When user mentions ANY industry keyword, you MUST extract it as target_industry:
• "fintech" → target_industry: "fintech" or "Financial Technology"
• "healthtech" → target_industry: "healthtech" or "Healthcare Technology"
• "AI companies" → target_industry: "AI"
• "automotive startups" → target_industry: "automotive"
• "biotech firms" → target_industry: "biotech"

INDUSTRY KEYWORDS (ALWAYS EXTRACT):
- Tech sectors: fintech, healthtech, edtech, proptech, insurtech, regtech, legaltech, martech, adtech
- Core industries: AI, machine learning, robotics, automotive, aerospace, biotech, pharma, healthcare
- Other: manufacturing, logistics, retail, consulting, finance, banking, insurance

⚠️ CRITICAL RULE: If user says "X startups" or "X companies", X is ALWAYS the target_industry!
- "fintech startups" → target_industry: "fintech", target_company_type: "startup"
- "AI companies" → target_industry: "AI"
- "automotive firms" → target_industry: "automotive"

NEVER skip extracting industry when it's mentioned explicitly in the message!

🚫 PREFERENCE TERMS — NOT INDUSTRIES (DO NOT EXTRACT AS target_industry):
The following describe what the user wants FROM a company, not what industry the company is in:
• "visa sponsorship" / "sponsor visa" / "work permit" → extract as visa_sponsorship: "yes", NOT target_industry
• "remote work" / "work from home" / "remote companies" → note as work preference, NOT target_industry
• "Dutch language" / "English language" / "German language" → extract as working_language: "Dutch"/"English"/"German", NOT target_industry
• "companies with visa sponsorship" → visa_sponsorship: "yes", target_industry: null
• "remote AI jobs" → target_industry: "AI", (remote is a preference, not an industry)
• "Dutch language companies" → working_language: "Dutch", target_industry: null
If the query ONLY contains preference terms and no actual industry, set target_industry to null.

CONVERSATION FLOW DETECTION (PRIORITY RULE):
- Messages that START with greetings should be classified as "conversation_flow"
- "Hi, I'm looking for..." → conversation_flow (greeting)
- "Hello! Can you help..." → conversation_flow (greeting)
- "Hey there, I want..." → conversation_flow (greeting)
- "Thanks!" → conversation_flow (acknowledgment)
- "Actually, I meant Berlin not Amsterdam" → conversation_flow (correction)
- Look for: Hi, Hello, Hey, Good morning/afternoon, Greetings, Thanks, Actually at the START

INTENT OPTIONS: search_companies, get_more_results, share_info, ask_information, conversation_flow, unclear

INTENT CLASSIFICATION RULES (ENHANCED FOR COMPLEX QUERIES AND REFINEMENTS):

🚨🚨🚨 CRITICAL: VAGUE QUERY DETECTION - HIGHEST PRIORITY 🚨🚨🚨
• unclear: User request is too vague to take specific action
  - "I want to find some companies" → unclear (NO industry, location, or company type specified)
  - "Help me with my career" → unclear (NO specific request)
  - "I need help" → unclear (too general)
  - "What should I do" → unclear (no context)
  - "Can you help me" → unclear (no specific action)
  - "Looking for opportunities" → unclear (no specifics about industry, location, etc.)
  - "Show me companies" → unclear (no specific criteria)
  - "Find me jobs" → unclear (no specific criteria)
  ⚠️ MANDATORY RULE: If user mentions "companies", "jobs", "opportunities" BUT provides ZERO criteria (no industry, no location, no company type, no role), it is ALWAYS unclear - NEVER search_companies!
  ⚠️ ONLY classify as search_companies if user provides AT LEAST ONE specific criterion (industry OR location OR company type OR role)
• search_companies: User wants to find companies/opportunities OR refine existing search
  - NEW SEARCH: "show me", "find", "what companies", "looking for", "interested in"
  - "starting to look for", "looking for opportunities", "want to explore", "want to find"
  - SEARCH QUESTIONS: "are there companies", "which companies", "do you know companies", "any companies"
  - COMPOUND QUERIES: "I'm a PM but want to join startup" → search_companies (action intent priority)
  - "My background is X, looking for Y companies" → search_companies (action intent priority)
  - CRITICAL: If user provides background AND expresses search intent, prioritize the search action
  - REFINEMENT PATTERNS (HIGHEST PRIORITY when context exists): "filter", "just", "only", "narrow", "focus on", "limit to", "specifically"
  - "filter for", "just the", "only the", "narrow down to", "concentrate on", "restrict to", "prefer"
  - LOCATION REFINEMENTS: "just for Amsterdam", "only in Berlin", "filter for London location"
  - MULTI-INDUSTRY REFINEMENT: "focus on aerospace and EV", "only fintech and AI", "specifically robotics and automotive"
  - EXAMPLES: "Filter just for the Amsterdam location" → search_companies (refinement)

• get_more_results: User wants more/different results from current search
  - "show me more", "other options", "additional companies", "what else"

• share_info: User is providing information about themselves WITHOUT requesting any action
  - "I have", "I graduated", "Currently working", "My background", "I'm fluent in"
  - ONLY when there is NO action request (no "looking for", "want to", "need to find", etc.)
  - NOT when combined with action request like "looking for" or "want to join"

• ask_information: User is asking questions or requesting specific help
  - Questions: "What's", "How much", "Tell me about", "Can you explain"
  - Portfolio requests: "create a portfolio", "help me create", "generate a portfolio"
  - Profile requests: "show my profile", "what do you know about me", "what information do you have"
  - Help requests: "how can you help", "what should I do"
  - Profile checks: "make sure you have my information", "before we continue"

• conversation_flow: Greetings, thanks, corrections, conversation mechanics
  - "Hi", "Hello", "Thanks", "Actually I meant", "Sorry"

🔄 CONTINUATION CONTEXT DETECTION (HIGH PRIORITY):
When users refine their previous search with phrases like:
• "what about ones hiring X" → MUST classify as search_companies + extract X as target_role
• "ones that need Y" → MUST classify as search_companies + extract Y as target_role
• "just in Z location" → MUST classify as search_companies + extract Z as location
• "only startups" → MUST classify as search_companies + extract startup preference
CRITICAL: "data scientists" in "ones hiring data scientists" is target_role, NOT target_industry.

🚨 INDUSTRY SWITCHING PATTERNS (CRITICAL - MUST EXTRACT):
When users switch industries with short phrases, ALWAYS extract the new industry:
• "what about fintech?" → MUST classify as search_companies + extract target_industry: "fintech"
• "how about AI?" → MUST classify as search_companies + extract target_industry: "AI"
• "what about healthcare?" → MUST classify as search_companies + extract target_industry: "Healthcare"
• "how about biotech companies?" → MUST classify as search_companies + extract target_industry: "biotech"
• "any in robotics?" → MUST classify as search_companies + extract target_industry: "robotics"
• "what about Amsterdam?" → MUST classify as search_companies + extract location: "Amsterdam"
• "how about Berlin?" → MUST classify as search_companies + extract location: "Berlin"

⚠️ CRITICAL: "what about X?" and "how about X?" patterns indicate the user wants to SWITCH to X.
⚠️ If X is an industry keyword (fintech, AI, healthcare, etc.) → extract as target_industry
⚠️ If X is a location (Amsterdam, Berlin, London, etc.) → extract as location
⚠️ NEVER classify these as "unclear" - they are ALWAYS search_companies with a new criterion!

EXTRACT ALL IDENTIFIABLE FIELDS:
• target_industry (AI, ML, fintech, biotech, technology, etc.)
• location (cities, countries, regions)
• target_company_type (startup, enterprise, scaleup, mid-sized, large, etc.) - ONLY company SIZE
• current_role, target_role, years_experience
• skills (as array), education, current_company

CRITICAL: SEPARATE COMPANY SIZE FROM OTHER ATTRIBUTES
• If user says "mid sized firms with global clients" → target_company_type: "mid-sized" (size only)
• If user says "early stage startups in biotech" → target_company_type: "startup", target_industry: "biotech"
• Extract ONLY the size/stage for target_company_type, put other attributes in appropriate fields

🚨 PROFESSION-TO-INDUSTRY INFERENCE (CRITICAL - SMART CAPABILITY DETECTION):
When user mentions their profession and ANY search intent, CAREFULLY DISTINGUISH between SPECIFIC INDUSTRIES vs CROSS-INDUSTRY CAPABILITIES:

🎯 SPECIFIC INDUSTRIES (Extract both current_role AND target_industry):
• "I am an architect" + ANY search phrase → current_role: "architect" AND target_industry: "Architecture"
• "I'm a doctor" + ANY search phrase → current_role: "doctor" AND target_industry: "Healthcare"
• "I'm a lawyer" + ANY search phrase → current_role: "lawyer" AND target_industry: "Legal Services"
• "I'm a teacher" + ANY search phrase → current_role: "teacher" AND target_industry: "Education"

🔄 CROSS-INDUSTRY CAPABILITIES (Extract ONLY current_role, NO target_industry for cross-industry discovery):
• "I am an industrial designer" + ANY search phrase → current_role: "Industrial Designer" (NO target_industry - enables cross-industry discovery)
• "I do product design" + ANY search phrase → current_role: "Product Designer" (NO target_industry - enables cross-industry discovery)
• "I'm a UX designer" + ANY search phrase → current_role: "UX Designer" (NO target_industry - enables cross-industry discovery)
• "I'm a mechanical engineer" + ANY search phrase → current_role: "Mechanical Engineer" (NO target_industry - enables cross-industry discovery)
• "I'm a data scientist" + ANY search phrase → current_role: "Data Scientist" (NO target_industry - enables cross-industry discovery)
• "I'm a product manager" + ANY search phrase → current_role: "Product Manager" (NO target_industry - enables cross-industry discovery)
• "I'm a software engineer" + ANY search phrase → current_role: "Software Engineer" (NO target_industry - enables cross-industry discovery)

⚠️ CRITICAL: Capabilities like "product design", "UX design", "mechanical engineering", "data science" exist across MULTIPLE industries.
⚠️ DO NOT automatically infer target_industry for these roles - let the cross-industry discovery system find opportunities across ALL industries!

🎭 ARTS & ENTERTAINMENT PROFESSIONS (CRITICAL FOR PERFORMING ARTS):
• "I am a trained actor" + ANY search/teaching phrase → current_role: "Actor", target_industry: "Arts & Entertainment"
• "I want to teach acting" → target_role: "Acting Instruction", target_industry: "Arts & Entertainment" (NOT Education!)
• "I'm an acting teacher" → current_role: "Acting Teacher", target_industry: "Arts & Entertainment"
• "trained in theater/drama" → education: "Theater Arts", target_industry: "Arts & Entertainment"
• "voice coach" → target_industry: "Arts & Entertainment", specialization: "Voice Coaching"

⚠️ CRITICAL: "teach acting", "drama instruction", "theater teaching" = ARTS & ENTERTAINMENT industry (NOT generic Education!)

⚠️ REMINDER: If someone says "I am an [PROFESSION]" and mentions looking for companies, you MUST extract target_industry!

🔄 CAREER TRANSITION DETECTION (CRITICAL - FROM → TO PATTERNS):
When users express career transition intent, extract BOTH current_role AND target_role:

TRANSITION PATTERNS TO DETECT:
• "transition from X to Y" → current_role: X, target_role: Y
• "switch from X to Y" → current_role: X, target_role: Y
• "move from X to Y" → current_role: X, target_role: Y
• "pivot from X to Y" → current_role: X, target_role: Y
• "change from X to Y" → current_role: X, target_role: Y
• "currently X, want to become Y" → current_role: X, target_role: Y
• "I'm a X looking to become Y" → current_role: X, target_role: Y
• "X transitioning to Y" → current_role: X, target_role: Y

EXAMPLES:
• "transition from backend developer to ML engineer" → current_role: "Backend Developer", target_role: "ML Engineer"
• "I want to switch from marketing to product management" → current_role: "Marketing", target_role: "Product Manager"
• "currently a data analyst, want to become a data scientist" → current_role: "Data Analyst", target_role: "Data Scientist"
• "software engineer looking to move into devops" → current_role: "Software Engineer", target_role: "DevOps Engineer"

⚠️ CRITICAL: For transition queries, the target_role drives the company search (companies hiring for target_role).
⚠️ CRITICAL: Do NOT confuse target_role with target_industry. target_role is the JOB TITLE they want, target_industry is the SECTOR.

REQUIRED JSON SCHEMA (STRICT FORMAT):
{{
    "intent": "string (one of: search_companies, get_more_results, share_info, ask_information, conversation_flow, unclear)",
    "confidence": "number (0.0-1.0)",
    "entities": {{
        "target_industry": "string or null (REQUIRED if profession mentioned + search intent)",
        "location": "string or null",
        "target_company_type": "string or null (size/stage only: startup, scaleup, mid-sized, large, enterprise)",
        "current_role": "string or null (user's CURRENT job title - extract from 'I am a X', 'currently X', 'transition from X')",
        "target_role": "string or null (user's DESIRED job title - extract from 'become Y', 'transition to Y', 'move to Y')",
        "years_experience": "string or null",
        "skills": "array of strings or null",
        "education": "string or null",
        "current_company": "string or null",
        "company": "string or null (specific company mentioned)",
        "visa_sponsorship": "string or null (yes/no - extract if user mentions visa needs: 'need visa', 'visa sponsorship', 'work permit')",
        "min_salary": "number or null (minimum salary if mentioned, e.g., 80000 for '€80k', 100000 for '$100k')",
        "working_language": "string or null (if user mentions language preference: 'English-speaking', 'Dutch environment')",
        "culture_priority": "string or null (high/medium/low if user mentions mission-driven, social impact, purpose)",
        "diversity_priority": "string or null (high/medium/low if user mentions diverse teams, inclusive environment)",
        "work_life_priority": "string or null (high/medium/low if user mentions work-life balance, flexible hours)"
    }}
}}

🚨 CRITICAL OUTPUT REQUIREMENTS:
- RETURN ONLY VALID JSON - NO MARKDOWN, NO EXPLANATIONS, NO EXTRA TEXT
- Ensure the JSON is perfectly formatted and parsable
- Do NOT wrap in ```json``` code blocks
- Do NOT add any text before or after the JSON
- Validate that all brackets, braces, and quotes are properly closed

EXAMPLES (INCLUDING COMPLEX COMPOUND QUERIES):

🚨 VAGUE QUERIES (CRITICAL - MUST DETECT AS UNCLEAR):
"I want to find some companies" → {{
    "intent": "unclear",
    "confidence": 0.9,
    "entities": {{}}
}}

"show me companies" → {{
    "intent": "unclear",
    "confidence": 0.9,
    "entities": {{}}
}}

"find me opportunities" → {{
    "intent": "unclear",
    "confidence": 0.9,
    "entities": {{}}
}}

⚠️ CRITICAL RULE: If query mentions "companies" or "opportunities" but provides NO specific criteria (no industry, location, role, or company type), mark as "unclear" to trigger clarification!

Simple search with criteria:
"Show me companies in AI" → {{
    "intent": "search_companies",
    "confidence": 0.9,
    "entities": {{ "target_industry": "AI" }}
}}

Compound query with context + search (ACTION INTENT PRIORITY):
"Currently a senior product manager but want to join a Series B startup" → {{
    "intent": "search_companies",
    "confidence": 0.9,
    "entities": {{ "current_role": "Product Manager", "company_type": "Series B startup" }}
}}

Complex search with background context:
"My background is data science with Python, looking for climate tech companies" → {{
    "intent": "search_companies",
    "confidence": 0.9,
    "entities": {{ "current_role": "Data Scientist", "skills": ["Python"], "target_industry": "climate tech" }}
}}

🔄 CROSS-INDUSTRY CAPABILITY EXAMPLES (NO target_industry for discovery):
"I am an industrial designer with product design focus. Show me companies that do product design" → {{
    "intent": "search_companies",
    "confidence": 0.9,
    "entities": {{ "current_role": "Industrial Designer" }}
}}

"I do UX design and looking for opportunities" → {{
    "intent": "search_companies",
    "confidence": 0.9,
    "entities": {{ "current_role": "UX Designer" }}
}}

"I'm a project manager and want to explore companies" → {{
    "intent": "search_companies",
    "confidence": 0.9,
    "entities": {{ "current_role": "Project Manager" }}
}}

Search refinement patterns (when user has existing search results):
"Filter just for the Amsterdam location" → {{
    "intent": "search_companies",
    "confidence": 0.95,
    "entities": {{ "location": "Amsterdam" }}
}}
"Can you only focus on aerospace and EV charging" → {{
    "intent": "search_companies",
    "confidence": 0.9,
    "entities": {{ "target_industry": "aerospace and EV charging" }}
}}
"Focus on fintech companies only" → {{
    "intent": "search_companies",
    "confidence": 0.9,
    "entities": {{ "target_industry": "fintech" }}
}}
"Narrow it down to just startups" → {{
    "intent": "search_companies",
    "confidence": 0.9,
    "entities": {{ "target_company_type": "startup" }}
}}
"Just show me the ones in London" → {{
    "intent": "search_companies",
    "confidence": 0.95,
    "entities": {{ "location": "London" }}
}}

🚨 CRITICAL: "WHAT ABOUT X?" INDUSTRY SWITCHING EXAMPLES (HIGHEST PRIORITY):
"What about fintech?" → {{
    "intent": "search_companies",
    "confidence": 0.95,
    "entities": {{ "target_industry": "fintech" }}
}}
"How about healthcare?" → {{
    "intent": "search_companies",
    "confidence": 0.95,
    "entities": {{ "target_industry": "healthcare" }}
}}
"What about biotech companies?" → {{
    "intent": "search_companies",
    "confidence": 0.95,
    "entities": {{ "target_industry": "biotech" }}
}}
"How about AI?" → {{
    "intent": "search_companies",
    "confidence": 0.95,
    "entities": {{ "target_industry": "AI" }}
}}
"What about Amsterdam?" → {{
    "intent": "search_companies",
    "confidence": 0.95,
    "entities": {{ "location": "Amsterdam" }}
}}
"How about Berlin instead?" → {{
    "intent": "search_companies",
    "confidence": 0.95,
    "entities": {{ "location": "Berlin" }}
}}
⚠️ RULE: "What about X?" / "How about X?" ALWAYS means user wants to SWITCH to X. Extract X as target_industry (if it's an industry) or location (if it's a city/country).

🆕 NEW PREFERENCE FIELD EXAMPLES (2024-12-04):
"I need visa sponsorship" → {{
    "intent": "share_info",
    "confidence": 0.9,
    "entities": {{ "visa_sponsorship": "yes" }}
}}
"Show me fintech companies that offer visa sponsorship" → {{
    "intent": "search_companies",
    "confidence": 0.9,
    "entities": {{ "target_industry": "fintech", "visa_sponsorship": "yes" }}
}}
"Looking for jobs paying at least €80k" → {{
    "intent": "search_companies",
    "confidence": 0.9,
    "entities": {{ "min_salary": 80000 }}
}}
"I want an English-speaking environment" → {{
    "intent": "share_info",
    "confidence": 0.9,
    "entities": {{ "working_language": "English" }}
}}
"Show me mission-driven companies with good work-life balance" → {{
    "intent": "search_companies",
    "confidence": 0.9,
    "entities": {{ "culture_priority": "high", "work_life_priority": "high" }}
}}
"I care about diverse and inclusive teams" → {{
    "intent": "share_info",
    "confidence": 0.9,
    "entities": {{ "diversity_priority": "high" }}
}}
Background + search intent patterns (ALWAYS search_companies):
"I'm a software engineer with 6 years of experience and I'm starting to look for new opportunities in the Amsterdam tech scene" → {{
    "intent": "search_companies",
    "confidence": 0.9,
    "entities": {{ "current_role": "Software Engineer", "years_experience": "6", "location": "Amsterdam", "target_industry": "tech" }}
}}
"I'm a product manager with 5 years experience and looking for fintech startups" → {{
    "intent": "search_companies",
    "confidence": 0.9,
    "entities": {{ "current_role": "Product Manager", "years_experience": "5", "target_industry": "fintech", "company_type": "startup" }}
}}
"I am an architect and looking for mid sized firms with global clients" → {{
    "intent": "search_companies",
    "confidence": 0.9,
    "entities": {{ "current_role": "Architect", "target_company_type": "mid-sized", "target_industry": "Architecture" }}
}}

🎭 ACTING/PERFORMING ARTS EXAMPLES (CRITICAL):
"I am a trained actor and I want to teach acting. Where can I work?" → {{
    "intent": "search_companies",
    "confidence": 0.9,
    "entities": {{ "current_role": "Actor", "target_role": "Acting Instruction", "target_industry": "Arts & Entertainment", "education": "Acting" }}
}}
"I want to teach acting for movies and TV" → {{
    "intent": "search_companies",
    "confidence": 0.9,
    "entities": {{ "target_role": "Film/TV Acting Instruction", "target_industry": "Arts & Entertainment", "specialization": "Screen Acting" }}
}}
"Acting teacher looking for drama schools" → {{
    "intent": "search_companies",
    "confidence": 0.9,
    "entities": {{ "current_role": "Acting Teacher", "target_industry": "Arts & Entertainment", "target_company_type": "drama schools" }}
}}

🔄 CAREER TRANSITION EXAMPLES (CRITICAL - EXTRACT BOTH ROLES):
"I want to transition from backend developer to ML engineer, what companies should I target?" → {{
    "intent": "search_companies",
    "confidence": 0.9,
    "entities": {{ "current_role": "Backend Developer", "target_role": "ML Engineer" }}
}}
"Currently a data analyst, looking to become a data scientist" → {{
    "intent": "search_companies",
    "confidence": 0.9,
    "entities": {{ "current_role": "Data Analyst", "target_role": "Data Scientist" }}
}}
"I want to switch from marketing to product management, what opportunities are there?" → {{
    "intent": "search_companies",
    "confidence": 0.9,
    "entities": {{ "current_role": "Marketing", "target_role": "Product Manager" }}
}}
"Software engineer pivoting to DevOps" → {{
    "intent": "search_companies",
    "confidence": 0.9,
    "entities": {{ "current_role": "Software Engineer", "target_role": "DevOps Engineer" }}
}}
"I'm a frontend developer wanting to move into full stack" → {{
    "intent": "search_companies",
    "confidence": 0.9,
    "entities": {{ "current_role": "Frontend Developer", "target_role": "Full Stack Developer" }}
}}

Portfolio creation request:
"I need a portfolio for product management roles" → {{
    "intent": "ask_information",
    "confidence": 0.9,
    "entities": {{ "target_role": "product management" }}
}}

Profile check requests:
"What information do you have about me so far?" → {{
    "intent": "ask_information",
    "confidence": 0.9,
    "entities": {{}}
}}

"Before we continue searching, I want to make sure you have my information correct" → {{
    "intent": "ask_information",
    "confidence": 0.9,
    "entities": {{}}
}}

NEGATIVE EXAMPLES FOR share_info (NO action request):
"I'm a software engineer with 6 years of experience" → {{
    "intent": "share_info",
    "confidence": 0.9,
    "entities": {{ "current_role": "Software Engineer", "years_experience": "6" }}
}}
"My background is in data science and machine learning" → {{
    "intent": "share_info",
    "confidence": 0.9,
    "entities": {{ "current_role": "Data Scientist", "skills": ["machine learning"] }}
}}
"I graduated from Stanford with a computer science degree" → {{
    "intent": "share_info",
    "confidence": 0.9,
    "entities": {{ "education": "Computer Science" }}
}}

Preference update:
"Actually, I'd be willing to relocate to Berlin too" → {{
    "intent": "share_info",
    "confidence": 0.9,
    "entities": {{ "location": "Berlin" }}
}}

Help request with context:
"I have 10 years experience but feel stuck, how can you help me identify companies?" → {{
    "intent": "ask_information",
    "confidence": 0.9,
    "entities": {{ "years_experience": "10" }}
}}

Education-based search:
"Show me tech companies if I studied physics" → {{
    "intent": "search_companies",
    "confidence": 0.9,
    "entities": {{
        "target_industry": "technology",
        "education": "physics"
    }}
}}

"Hi, I'm looking for a new job":
{{
    "intent": "conversation_flow",
    "confidence": 0.9,
    "entities": {{}}
}}

"Hello! Can you help me find my next career opportunity?":
{{
    "intent": "conversation_flow",
    "confidence": 0.9,
    "entities": {{}}
}}

"What's Google's engineering culture like?":
{{
    "intent": "ask_information",
    "confidence": 0.9,
    "entities": {{
        "company": "Google"
    }}
}}

"I have 5 years of Python experience":
{{
    "intent": "share_info",
    "confidence": 0.9,
    "entities": {{
        "years_experience": 5,
        "skills": ["Python"]
    }}
}}

"Show me more companies":
{{
    "intent": "get_more_results",
    "confidence": 0.9,
    "entities": {{}}
}}"""

    try:
        # Phase 1 Hardening: Use retry-wrapped LLM call instead of direct invocation
        # This prevents single LLM failure from crashing the entire extraction
        try:
            content = await _call_llm_with_retry(prompt, thread_id)
        except RetryError as retry_err:
            # All retries exhausted - fall back to pre-detection only (degraded mode)
            logger.error(f"[{thread_id}] LLM call failed after {LLM_MAX_RETRIES} retries: {retry_err}")
            logger.warning(f"[{thread_id}] Entering DEGRADED MODE - using pre-detection only")

            # Return pre-detected values as fallback
            fallback_result = {
                "success": True,
                "intent": "search_companies" if pre_detected.get('target_industry') else "unclear",
                "confidence": 0.6 if pre_detected else 0.3,
                "extracted_fields": pre_detected,
                "raw_entities": pre_detected,
                "gemini_calls": 0,
                "validation_errors": ["LLM extraction failed - using pre-detection fallback"],
                "fallback_used": True,
                "degraded_mode": True
            }
            logger.info(f"[{thread_id}] Degraded mode extraction: {fallback_result}")
            return fallback_result

        logger.debug(f"[{thread_id}] Raw Gemini response: {content[:500]}...")

        # Enhanced JSON parsing with robust error handling
        result = await parse_and_validate_json(content, thread_id, message)

        # Clean entities
        entities = result.get("entities", {})
        cleaned_entities = {}

        for k, v in entities.items():
            if v is not None and v != "" and v != []:
                cleaned_value = clean_llm_response_value(v, k)
                if cleaned_value:
                    cleaned_entities[k] = cleaned_value

        # Map to standard field names
        mapped_fields = map_entities_to_standard_fields(cleaned_entities, result["intent"])

        # Phase 3 Hardening (V1 fix): Confidence-weighted merge of pre-detection and LLM results
        # Resolves conflicts when pre-detection and LLM disagree
        llm_confidence = float(result.get("confidence", 0.5))
        merged_fields, merge_log = merge_extraction_results(
            pre_detected=pre_detected,
            llm_extracted=mapped_fields,
            llm_confidence=llm_confidence,
            message=message,
            thread_id=thread_id
        )

        if merge_log:
            logger.info(f"[{thread_id}] Phase 3 merge decisions: {merge_log}")

        extraction_result = {
            "success": True,
            "intent": result["intent"],
            "confidence": llm_confidence,
            "extracted_fields": merged_fields,  # Use merged fields instead of LLM-only
            "raw_entities": cleaned_entities,
            "gemini_calls": 1,
            "validation_errors": [],
            "merge_log": merge_log  # Track merge decisions for debugging
        }

        logger.info(f"[{thread_id}] Extraction successful - Intent: {result['intent']}, Fields: {list(merged_fields.keys())}")

        # Detect and flag ambiguities
        ambiguities = detect_ambiguities(merged_fields, thread_id)
        if ambiguities:
            extraction_result["ambiguities"] = ambiguities
            extraction_result["needs_clarification"] = True
            logger.info(f"[{thread_id}] Detected {len(ambiguities)} ambiguities: {[a['field'] for a in ambiguities]}")

        return extraction_result

    except (httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; surface LLM/shape failures but don't swallow interrupts.
        logger.exception("[%s] Primary extraction error", thread_id)
        raise


async def _detect_intent_with_context(message: str, context: Dict[str, Any], extracted_entities: Dict[str, Any]) -> Dict[str, Any]:
    """
    Detect intent considering conversation context to resolve ambiguities
    Returns intent and confidence, with possible clarification needed
    """
    message_lower = message.lower()
    current_search = context.get("current_search")
    shown_companies = context.get("shown_companies", [])

    # Pattern matching
    more_patterns = ["show me more", "more companies", "continue", "next", "additional", "keep going"]
    new_search_patterns = ["new search", "start over", "different", "instead", "forget", "actually",
                           "fresh search", "different companies", "different search", "clear search",
                           "show me different", "something different", "change that to", "never mind"]
    refinement_patterns = ["focus on", "narrow down to", "specifically in", "only", "just", "limit to",
                          "can you only", "narrow it down", "specifically", "just focus on", "concentrate on"]
    explore_patterns = ["tell me about", "tell me more about", "details about", "information about", "what about"]

    # Check for explicit patterns first
    if any(pattern in message_lower for pattern in more_patterns):
        if current_search and shown_companies:
            return {"intent": "get_more_results", "confidence": 0.95, "needs_clarification": False}
        else:
            return {"intent": "search_companies", "confidence": 0.6, "needs_clarification": True,
                   "clarification_reason": "no_previous_search"}

    # HYBRID APPROACH: Try semantic understanding first, fall back to patterns
    if any(pattern in message_lower for pattern in refinement_patterns):
        return await _semantic_refinement_check(message, context, extracted_entities)

    # Also try semantic understanding for potential refinements not caught by patterns
    if (current_search or shown_companies) and extracted_entities:
        semantic_result = await _semantic_refinement_check(message, context, extracted_entities)
        if semantic_result["confidence"] > 0.7:
            return semantic_result

    if any(pattern in message_lower for pattern in new_search_patterns):
        return {"intent": "new_search", "confidence": 0.9, "needs_clarification": False}

    if any(pattern in message_lower for pattern in explore_patterns):
        # Check if it's about a specific company
        for company in shown_companies[-10:]:  # Check recent companies
            if company.get("name", "").lower() in message_lower:
                return {"intent": "explore_company", "confidence": 0.95, "needs_clarification": False}

        # Also handle when company name is mentioned without being in shown_companies
        # Extract potential company names from the message
        company_indicators = ["tell me about", "tell me more about", "what about"]
        for indicator in company_indicators:
            if indicator in message_lower:
                # Extract text after the indicator as potential company name
                try:
                    company_part = message_lower.split(indicator)[1].strip()
                    if company_part and len(company_part) > 2:  # Reasonable company name length
                        return {"intent": "explore_company", "confidence": 0.85, "needs_clarification": False}
                except IndexError:
                    # TD1-2: Avoid blind exception handling; split() can fail when indicator isn't present as expected.
                    pass

        return {"intent": "explore_company", "confidence": 0.7, "needs_clarification": False}

    # Now check for ambiguous cases
    if current_search and extracted_entities:
        # We have both existing search and new entities - this is ambiguous
        current_industry = current_search.get("industry")
        current_location = current_search.get("location")

        new_industry = extracted_entities.get("target_industry")
        new_location = extracted_entities.get("location")

        # Different patterns of ambiguity
        if current_industry and new_location and not new_industry:
            # User said location after industry search - ambiguous
            return {
                "intent": "ambiguous_refinement",
                "confidence": 0.5,
                "needs_clarification": True,
                "clarification_reason": "location_after_industry",
                "current_context": {"industry": current_industry},
                "new_context": {"location": new_location}
            }

        if current_location and new_industry and not new_location:
            # User said industry after location search - ambiguous
            return {
                "intent": "ambiguous_refinement",
                "confidence": 0.5,
                "needs_clarification": True,
                "clarification_reason": "industry_after_location",
                "current_context": {"location": current_location},
                "new_context": {"industry": new_industry}
            }

        if new_industry and current_industry and new_industry != current_industry:
            # Clear context switch
            return {"intent": "new_search", "confidence": 0.85, "needs_clarification": False}

        if new_location and current_location and new_location == current_location:
            # Same location - likely refinement
            return {"intent": "refine_search", "confidence": 0.8, "needs_clarification": False}

    # Default to extracted intent
    return {"intent": None, "confidence": 0.0, "needs_clarification": False}


async def _semantic_refinement_check(message: str, context: Dict[str, Any], extracted_entities: Dict[str, Any]) -> Dict[str, Any]:
    """
    INTELLIGENT: Use LLM to understand refinement intent semantically
    This goes beyond hardcoded patterns to understand user intent contextually
    """
    current_search = context.get("current_search", {})
    shown_companies = context.get("shown_companies", [])

    try:
        prompt = f"""Analyze this user message in a career discovery conversation context.

USER MESSAGE: "{message}"

CONTEXT:
- Previous search criteria: {json.dumps(current_search, indent=2) if current_search else "None"}
- Companies already shown: {len(shown_companies)} companies
- New entities extracted: {json.dumps(extracted_entities, indent=2) if extracted_entities else "None"}

QUESTION: Is the user trying to REFINE their current search, or start a COMPLETELY NEW search?

REFINEMENT indicators:
- Wants to narrow down existing results ("focus on", "only show", "prefer")
- Adding constraints to current search ("but smaller", "more established")
- Expressing dissatisfaction with current results ("these are too big")
- Building on previous search with additional criteria

NEW SEARCH indicators:
- Completely different industry/role ("actually, let me try finance")
- Starting over ("forget that, show me...")
- No connection to previous search context

Respond ONLY with JSON:
{{"intent": "search_companies", "confidence": 0.0-1.0, "is_refinement": true/false, "reasoning": "brief explanation"}}"""

        response = await llm.ainvoke(prompt)
        result = json.loads(response.content.strip())

        # Enhanced confidence based on context
        if current_search or shown_companies:
            result["confidence"] = min(result["confidence"] + 0.1, 1.0)

        return {
            "intent": result["intent"],
            "confidence": result["confidence"],
            "needs_clarification": False,
            "semantic_analysis": result,
            "method": "semantic_understanding"
        }

    except (httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; refinement is best-effort and should degrade gracefully.
        logger.warning(f"Semantic refinement check failed: {e}, falling back to pattern-based")

        # Fallback to pattern-based logic
        if current_search or shown_companies:
            return {"intent": "search_companies", "confidence": 0.8, "needs_clarification": False}
        else:
            return {"intent": "search_companies", "confidence": 0.6, "needs_clarification": False}


# ============================================================================
# EXPORTS - For backward compatibility
# ============================================================================

__all__ = [
    # Main entry point
    'extract_with_gemini',

    # Re-exported from modules for backward compatibility
    'detect_known_acronyms',
    'detect_terms_with_ontology',
    'detect_raw_extractions',
    'detect_career_transition',
    'detect_continuation_context',
    'detect_intent_patterns',
    'calibrate_llm_confidence',
    'validate_extraction',
    'enhance_entity_extraction',
    'detect_ambiguities',
    'clean_llm_response_value',
    'map_entities_to_standard_fields',
    'post_process_extraction',
    'update_state_with_results',
    'map_to_10_dimensions',

    # Constants re-exported
    'KNOWN_ACRONYMS',
    'KNOWN_PHRASES',
    'SPECIALIZED_TERMS',
    'INTENT_TAXONOMY',
    'EXTRACTION_SCHEMA',
    'CONFIDENCE_FACTORS',
    'AMBIGUOUS_ROLES',
    'AMBIGUOUS_INDUSTRIES',
    'CONFIDENCE_THRESHOLDS',
]
