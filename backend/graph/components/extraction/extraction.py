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
        # Check if this token is also a location or a job title — if so, don't force the LLM
        _skip_hint = False
        try:
            from core.ontology_cache import get_ontology_cache
            _ont = get_ontology_cache()
            if _ont.lookup_term(raw_token, "location"):
                _skip_hint = True
                logger.info(f"[{thread_id}] Skipping industry hint for '{raw_token}' (also a known location)")
            elif _ont.lookup_term(raw_token, "profession"):
                _skip_hint = True
                logger.info(f"[{thread_id}] Skipping industry hint for '{raw_token}' (is a job title — let LLM disambiguate)")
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
MULTI-TURN QUERY RESOLUTION (READ THIS FIRST)
================================================================================

This is a CONVERSATIONAL search. The user's message may be INCOMPLETE because they
expect you to understand it in context. Mentally REWRITE the message into a complete,
standalone query before extracting.

STEP 1: Check if PREVIOUS SEARCH CRITERIA exists in the context above.
STEP 2: If the current message is SHORT or ELLIPTICAL, mentally expand it:

ELLIPTICAL QUERY PATTERNS:
- "What about X?" / "How about X?" → SWITCH to X (replace the relevant field)
- "Only startups" → ADD/FILTER by startups
- "In Berlin" → SWITCH location to Berlin
- "Show me more" → MORE of same search (no new extraction needed)

EXAMPLE RESOLUTIONS:
• Previous: industry=AI, location=London → Message: "What about fintech?"
  Extract: target_industry="fintech" (location inherited, don't re-extract)
• Previous: industry=healthcare, location=Berlin → Message: "How about Amsterdam?"
  Extract: location="Amsterdam" (industry inherited, don't re-extract)

CRITICAL RULE: When user changes ONE field, ONLY extract that ONE field.
Do NOT re-extract unchanged fields — they will be inherited from context.

TOPIC SWITCH DETECTION:
If the user mentions a new industry, location, or role that differs from previous turns,
ALWAYS extract the new value. The user is changing topics — do NOT carry forward old values.
Example: "now fintech in Amsterdam" → target_industry="fintech", location="Amsterdam".

================================================================================
FIELD RULES
================================================================================

target_role is a SINGLE JOB TITLE (e.g. "Software Engineer", "Data Scientist").
target_industry is a BUSINESS SECTOR (e.g. "Healthcare", "Fintech", "Manufacturing").
Never put a job title in target_industry. Never put an industry in target_role.
If the user mentions multiple roles, pick the PRIMARY target role — the one they want NEXT.

target_industry and target_role are STRINGS, not arrays.
If multiple industries mentioned: pick the PRIMARY one or comma-separate at most 2-3.
If multiple roles mentioned: pick the ONE the user wants most.

EXTRACTION RULES:
- "Show me companies in X" → extract X as target_industry ONLY if X is a business sector (not a job title)
- "companies in Y" (where Y is a location) → extract Y as location
- "X startups" or "X companies" → X is target_industry, extract company type separately
- target_company_type is ONLY company SIZE/STAGE: startup, scaleup, mid-sized, large, enterprise

ROLE vs INDUSTRY DISAMBIGUATION (HIGHEST PRIORITY — overrides all other extraction rules):
A JOB TITLE describes WHAT SOMEONE DOES (e.g. Software Engineer, Data Scientist, Product Manager).
An INDUSTRY describes WHAT A COMPANY DOES (e.g. Healthcare, Fintech, Manufacturing, Staffing).
When the user's search target is a JOB TITLE, ALWAYS extract it as target_role, NEVER as target_industry.
- "software engineer in NL" → target_role="Software Engineer", location="Netherlands", target_industry=null
- "data science roles" → target_role="Data Scientist", target_industry=null
- "I want to try product management" → target_role="Product Manager", target_industry=null
- "mechanical engineer in Netherlands" → target_role="Mechanical Engineer", target_industry=null
Common job titles: Software Engineer, Data Scientist, Product Manager, Mechanical Engineer,
Quality Engineer, DevOps Engineer, Frontend Developer, Backend Developer, ML Engineer,
UX Designer, Product Designer, Business Analyst, Project Manager, Consultant.
If unsure, ask: "Would someone put this on their business card as their title?" If yes → target_role.

PREFERENCE TERMS — NOT INDUSTRIES (do NOT extract as target_industry):
• "visa sponsorship" / "work permit" → visa_sponsorship: "yes"
• "remote work" / "work from home" → work preference, NOT target_industry
• "Dutch/English/German language" → working_language, NOT target_industry
If the query ONLY contains preference terms and no actual industry, set target_industry to null.

================================================================================
INTENT CLASSIFICATION
================================================================================

- search_companies: User provides at least ONE criterion (industry, location, role, company type)
- unclear: Mentions "companies"/"jobs" but ZERO specific criteria
- get_more_results: "show me more", "other options", "what else"
- share_info: Sharing background WITHOUT requesting action
- ask_information: Asking questions, portfolio/profile requests, help requests
- conversation_flow: Greetings, thanks, corrections

CRITICAL: If user mentions "companies" or "opportunities" but provides ZERO criteria, it is ALWAYS "unclear".
CRITICAL: If user provides background AND expresses search intent, prioritize the search action → "search_companies".
CRITICAL: Messages starting with Hi/Hello/Hey/Thanks → "conversation_flow".
CRITICAL: Refinements like "filter", "just", "only", "narrow down" with context → "search_companies".

================================================================================
PROFESSION-TO-INDUSTRY INFERENCE
================================================================================

When user mentions their profession + search intent, distinguish:

SPECIFIC INDUSTRIES (extract both current_role AND target_industry):
• architect → "Architecture", doctor → "Healthcare", lawyer → "Legal Services", teacher → "Education"

CROSS-INDUSTRY CAPABILITIES (extract ONLY current_role, NO target_industry):
• Industrial Designer, Product Designer, UX Designer, Mechanical Engineer,
  Data Scientist, Product Manager, Software Engineer
These roles exist across MULTIPLE industries — let cross-industry discovery work.

================================================================================
CAREER TRANSITION DETECTION
================================================================================

When users say "transition/switch/move/pivot from X to Y", extract BOTH:
• current_role: X (what they are now)
• target_role: Y (what they want to become)
The target_role drives the company search. Do NOT confuse target_role with target_industry.

================================================================================
JSON SCHEMA
================================================================================

{{
    "intent": "string (one of: search_companies, get_more_results, share_info, ask_information, conversation_flow, unclear)",
    "confidence": "number (0.0-1.0)",
    "entities": {{
        "target_industry": "string or null",
        "location": "string or null",
        "target_company_type": "string or null (size/stage only: startup, scaleup, mid-sized, large, enterprise)",
        "current_role": "string or null (user's CURRENT job title)",
        "target_role": "string or null (user's DESIRED job title — ONE title, not a list)",
        "years_experience": "string or null",
        "skills": "array of strings or null",
        "education": "string or null",
        "current_company": "string or null",
        "company": "string or null (specific company mentioned)",
        "visa_sponsorship": "string or null (yes/no)",
        "min_salary": "number or null",
        "working_language": "string or null",
        "culture_priority": "string or null (high/medium/low)",
        "diversity_priority": "string or null (high/medium/low)",
        "work_life_priority": "string or null (high/medium/low)"
    }}
}}

RETURN ONLY VALID JSON. No markdown, no explanations, no code blocks.

================================================================================
EXAMPLES (6 categories)
================================================================================

1. Simple search:
"Show me companies in AI" → {{
    "intent": "search_companies",
    "confidence": 0.9,
    "entities": {{ "target_industry": "AI" }}
}}

2. Industry switch (elliptical):
"What about fintech?" → {{
    "intent": "search_companies",
    "confidence": 0.95,
    "entities": {{ "target_industry": "fintech" }}
}}

2b. Role search:
"software engineer in Netherlands" → {{
    "intent": "search_companies",
    "confidence": 0.9,
    "entities": {{ "target_role": "Software Engineer", "location": "Netherlands" }}
}}

2c. Role search (exploratory):
"I want to try data science roles" → {{
    "intent": "search_companies",
    "confidence": 0.85,
    "entities": {{ "target_role": "Data Scientist" }}
}}

2d. Role + industry:
"product manager in fintech in Amsterdam" → {{
    "intent": "search_companies",
    "confidence": 0.9,
    "entities": {{ "target_role": "Product Manager", "target_industry": "fintech", "location": "Amsterdam" }}
}}

3. Career transition:
"I want to transition from backend developer to ML engineer" → {{
    "intent": "search_companies",
    "confidence": 0.9,
    "entities": {{ "current_role": "Backend Developer", "target_role": "ML Engineer" }}
}}

4. Vague/unclear:
"I want to find some companies" → {{
    "intent": "unclear",
    "confidence": 0.9,
    "entities": {{}}
}}

5. Share info (no action request):
"I'm a software engineer with 6 years of experience" → {{
    "intent": "share_info",
    "confidence": 0.9,
    "entities": {{ "current_role": "Software Engineer", "years_experience": "6" }}
}}

6. Greeting:
"Hi, I'm looking for a new job" → {{
    "intent": "conversation_flow",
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
