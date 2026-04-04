# backend/graph/nodes_v3/extract_and_normalize.py
"""
Composite Node 2: EXTRACT AND NORMALIZE

Extract intent/entities, normalize via ontology, update SearchContext.

Merges: extraction + normalization + context_memory
LLM: Gemini Flash (for extraction only)

Orchestration Only - thin wrapper that calls services.

Architecture (2025-01-07):
- QueryRewriteService: Transforms elliptical queries into standalone queries (PR1)
- ExtractionService: Stateless extraction (services/extraction_service.py)
- NormalizationService: Stateless ontology normalization (services/normalization_service.py)
- ContextMemoryService: Stateless context management (services/context_memory_service.py)

Flow:
1. Read SearchContext (SSOT for previous criteria)
2. Rewrite query if elliptical (e.g., "What about fintech?" → "Show me fintech in London")
3. Extract entities from rewritten query
4. Normalize extracted fields
5. Update context memory
"""

from graph.state import ConversationState
from typing import Dict, Any
import logging
import httpx
from postgrest.exceptions import APIError as PostgrestAPIError

# Service imports (stateless business logic)
from services.extraction.extraction_service import get_extraction_service
from services.extraction.normalization_service import get_normalization_service
from services.conversation.context_memory_service import get_context_memory_service

# Query rewriting for multi-turn support (PR1)
from services.extraction.query_rewrite_service import rewrite_query, RewrittenQuery
from core.search_context import get_search_context

# Import error handling
from middleware.error_handler import global_error_handler

logger = logging.getLogger(__name__)


async def extract_and_normalize_node(
    state: ConversationState,
    node_tracker: Any = None
) -> ConversationState:
    """
    Composite Node 2: Extract intent/entities, normalize via ontology, update SearchContext.

    Flow:
    1. Extract intent and entities using Gemini (LLM call)
    2. Normalize extracted fields using ontology cache (no LLM)
    3. Update SearchContext and conversation_context (no LLM)
    4. Classify turn type (via turn_utils)

    Args:
        state: Current conversation state
        node_tracker: Optional NodeTracker instance for execution tracking

    Returns:
        Updated state with extracted and normalized fields
    """
    thread_id = state.get("thread_id", "unknown")

    if node_tracker:
        node_tracker.track_node_start("extract_and_normalize", thread_id)

    try:
        message = state.get("current_message", "")
        context = state.get("conversation_context", {})
        profile = state.get("profile", {})
        messages = state.get("messages", [])
        logger.info(f"[{thread_id}] EXTRACT_AND_NORMALIZE: Processing '{message[:50]}...'")

        # =====================================================================
        # Step 0: Query Rewriting (PR1 - multi-turn support)
        # Transforms elliptical queries using SearchContext as SSOT
        # e.g., "What about fintech?" → "Show me fintech companies in London"
        # =====================================================================
        search_ctx = get_search_context(state)
        rewritten = rewrite_query(message, search_ctx, thread_id)

        # Store rewrite metadata for debugging/audit
        state["query_rewrite_metadata"] = {
            "original": rewritten.original,
            "rewritten": rewritten.rewritten,
            "is_elliptical": rewritten.is_elliptical,
            "ellipsis_type": rewritten.ellipsis_type.value,
            "inferred_fields": rewritten.inferred_fields,
            "switched_field": rewritten.switched_field,
            "switched_value": rewritten.switched_value,
            "confidence": rewritten.confidence,
        }

        # Use rewritten query for extraction if elliptical, otherwise use original
        extraction_message = rewritten.rewritten if rewritten.is_elliptical else message

        if rewritten.is_elliptical:
            logger.info(
                f"[{thread_id}] QUERY_REWRITE: '{message}' → '{rewritten.rewritten}' "
                f"(type={rewritten.ellipsis_type.value})"
            )

        # =====================================================================
        # Step 1: Extraction via ExtractionService (stateless)
        # NOTE: Uses rewritten query for better entity extraction
        # =====================================================================
        extraction_service = get_extraction_service()
        extraction_result = await extraction_service.extract(
            message=extraction_message,  # KEY: Use rewritten query
            context=context,
            profile=profile,
            messages=messages,
            thread_id=thread_id,
            # PR1 fix: Pass query_rewrite_metadata so extraction knows which field was switched
            # This tells extraction to NOT preserve the switched field from SearchContext
            query_rewrite_metadata=state.get("query_rewrite_metadata")
        )

        # Update state with extraction results
        state["extracted_fields"] = extraction_result.extracted_fields
        state["raw_extractions"] = extraction_result.raw_extractions
        state["extraction_metadata"] = {
            "success": extraction_result.success,
            "intent": extraction_result.intent,
            "confidence": extraction_result.confidence,
            "quality": extraction_result.quality,
            "method": extraction_result.method,
            "turn_classification": {
                "turn_type": extraction_result.turn_type,
                "preserve_context": extraction_result.preserve_context,
                # Include full signals for anchor_switch support
                # This allows AnchorManager to know which fields to switch
                "signals": extraction_result.turn_signals,
            },
            "constraint_modifiers": extraction_result.constraint_modifiers,
            "explicit_fields": extraction_result.explicit_fields,
            "gemini_calls": extraction_result.gemini_calls,
            "processing_time": extraction_result.processing_time,
            "fallback_used": extraction_result.fallback_used,
        }
        state["dimensions"] = extraction_result.dimensions

        extracted_fields = state.get("extracted_fields", {})
        metadata = state.get("extraction_metadata", {})
        logger.info(
            f"[{thread_id}]   Extracted: {list(extracted_fields.keys())}, "
            f"Intent: {metadata.get('intent', 'unknown')}"
        )

        # Step 2: Normalization via NormalizationService (stateless)
        normalization_service = get_normalization_service()
        normalization_result = await normalization_service.normalize(
            extracted_fields=state.get("extracted_fields", {}),
            raw_extractions=state.get("raw_extractions", []),
            conversation_context=state.get("conversation_context", {}),
            active_context=state.get("active_context", {}),
            extraction_metadata=state.get("extraction_metadata", {}),
            profile=state.get("profile", {}),
            normalized_keys=state.get("normalized_keys", {}),
            turn_count=state.get("turn_count", 0),
            thread_id=thread_id,
            # PR1: Pass query_rewrite_metadata for field switch detection in normalization
            query_rewrite_metadata=state.get("query_rewrite_metadata")
        )

        # Update state with normalization results
        state["normalized_fields"] = normalization_result.normalized_fields
        state["normalized_keys"] = normalization_result.normalized_keys
        state["normalization_metadata"] = {
            "success": normalization_result.success,
            "fields_processed": normalization_result.fields_processed,
            "strategies_used": normalization_result.strategies_used,
            "processing_time": normalization_result.processing_time,
            "field_results": normalization_result.field_results,
            "field_sources": normalization_result.field_sources,
            "anchor_decisions": normalization_result.anchor_decisions,
            "anchor_locks": normalization_result.anchor_locks,
            "phase2_filled_fields": normalization_result.phase2_filled_fields,
            "phase3_inherited_fields": normalization_result.phase3_inherited_fields,
            "phase4_inherited_keys": normalization_result.phase4_inherited_keys,
            "constraint_modifiers": normalization_result.constraint_modifiers,
            "enhancements_applied": normalization_result.enhancements_applied,
            "cross_industry_enrichments": normalization_result.cross_industry_enrichments,
            "validation_errors": normalization_result.validation_errors,
            "fallback_used": normalization_result.fallback_used,
            "fields_using_fallback": normalization_result.fields_using_fallback,
        }
        # CRITICAL: Update active_context with sticky_context for multi-turn
        state["active_context"] = normalization_result.updated_active_context

        normalized_fields = state.get("normalized_fields", {})
        logger.info(f"[{thread_id}]   Normalized: {len(normalized_fields)} fields")

        # Step 3: Context memory update via ContextMemoryService (stateless)
        context_memory_service = get_context_memory_service()
        context_result = await context_memory_service.update_context(
            conversation_context=state.get("conversation_context", {}),
            extracted_fields=state.get("extracted_fields", {}),
            normalized_fields=state.get("normalized_fields", {}),
            extraction_metadata=state.get("extraction_metadata", {}),
            query_results=state.get("query_results", {}),
            profile=state.get("profile", {}),
            active_context=state.get("active_context", {}),
            dimensions=state.get("dimensions", {}),
            current_message=state.get("current_message", ""),
            search_context=state.get("search_context"),
            thread_id=thread_id
        )

        # Update state with context memory results
        state["conversation_context"] = context_result.conversation_context
        state["profile"] = context_result.profile
        state["dimensions"] = context_result.dimensions
        # CRITICAL: Persist search_context to state for returning user detection
        # This ensures search parameters survive browser close/reopen
        if context_result.search_context:
            state["search_context"] = context_result.search_context
            logger.debug(f"[{thread_id}] search_context written to state")
        state["memory_metadata"] = {
            "success": context_result.success,
            "processing_time": context_result.processing_time,
            "context_size": context_result.context_size,
            "profile_size": context_result.profile_size,
            "conversation_phase": context_result.conversation_phase,
            "phase_changed": context_result.phase_changed,
            "search_context_updated": context_result.search_context_updated,
            "turn_count": context_result.turn_count,
            "shown_companies_count": context_result.shown_companies_count,
            "memory_health_score": context_result.memory_health_score,
        }

        context = state.get("conversation_context", {})
        logger.info(f"[{thread_id}]   Context updated: turn={context.get('turn_count', 0)}")

        # =====================================================================
        # CI-1: Extract implicit preferences from user message
        # Runs after main extraction to capture career preferences
        # =====================================================================
        if state.get("user_id") and state.get("current_message"):
            try:
                from services.conversation.preference_extractor import extract_preferences
                from services.conversation.preference_store import store_preferences

                preferences = await extract_preferences(
                    user_message=state["current_message"],
                    conversation_context=state.get("conversation_context", {}),
                    existing_profile=state.get("profile", {}),
                )
                if preferences:
                    stored_count = await store_preferences(
                        user_id=state["user_id"],
                        preferences=preferences,
                        session_id=state.get("thread_id"),
                    )
                    logger.info(f"[{thread_id}] CI-1: Extracted and stored {stored_count} preference(s)")
            except Exception as e:
                logger.warning(f"[{thread_id}] Preference extraction skipped: {e}")

        logger.info(f"[{thread_id}] EXTRACT_AND_NORMALIZE: Complete")

        if node_tracker:
            node_tracker.track_node_end("extract_and_normalize", True, thread_id, state)

        return state

    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; extract_and_normalize should only fall back on expected transport/state errors.
        error_id = global_error_handler.capture_error(
            e, node_name="extract_and_normalize", thread_id=thread_id
        )
        logger.error(f"[{thread_id}] EXTRACT_AND_NORMALIZE FAILED: {error_id} - {e}")

        if node_tracker:
            node_tracker.track_node_end("extract_and_normalize", False, thread_id)

        # Preserve extraction_metadata if extraction succeeded (don't overwrite good data)
        existing_metadata = state.get("extraction_metadata", {})
        if not existing_metadata.get("success"):
            # Only set error metadata if extraction didn't already succeed
            state["extraction_metadata"] = {
                "success": False,
                "intent": "error",
                "confidence": 0.0,
                "error_id": error_id
            }
        else:
            # Extraction succeeded, just log the post-extraction failure
            logger.warning(f"[{thread_id}] Post-extraction step failed, but extraction preserved: {existing_metadata.get('intent')}")

        # Set fallback for other fields if not present
        if "extracted_fields" not in state:
            state["extracted_fields"] = {}
        if "normalized_fields" not in state:
            state["normalized_fields"] = {}
        if "conversation_context" not in state:
            state["conversation_context"] = {"turn_count": 1}

        return state
