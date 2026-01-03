# backend/graph/nodes_v3/extract_and_normalize.py
"""
Composite Node 2: EXTRACT AND NORMALIZE

Extract intent/entities, normalize via ontology, update SearchContext.

Merges: extraction + normalization + context_memory
LLM: Gemini Flash (for extraction only)

Orchestration Only - thin wrapper that calls services.

Architecture (2025-01-04):
- ExtractionService: Stateless extraction (services/extraction_service.py)
- normalize_fields: Ontology normalization (graph/nodes/normalization)
- update_context_memory: Context management (domains/conversation)
"""

from graph.state import ConversationState
from typing import Dict, Any
import logging

# Service imports (stateless business logic)
from services.extraction_service import get_extraction_service

# Direct imports (to be migrated to services in future PRs)
from graph.nodes.normalization import normalize_fields
from domains.conversation import update_context_memory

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

        # Step 1: Extraction via ExtractionService (stateless)
        extraction_service = get_extraction_service()
        extraction_result = await extraction_service.extract(
            message=message,
            context=context,
            profile=profile,
            messages=messages,
            thread_id=thread_id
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

        # Step 2: Normalization (ontology lookup, no LLM)
        state = await normalize_fields(state)

        normalized_fields = state.get("normalized_fields", {})
        logger.info(f"[{thread_id}]   Normalized: {len(normalized_fields)} fields")

        # Step 3: Context memory update (no LLM)
        state = await update_context_memory(state)

        context = state.get("conversation_context", {})
        logger.info(f"[{thread_id}]   Context updated: turn={context.get('turn_count', 0)}")

        logger.info(f"[{thread_id}] EXTRACT_AND_NORMALIZE: Complete")

        if node_tracker:
            node_tracker.track_node_end("extract_and_normalize", True, thread_id, state)

        return state

    except Exception as e:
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
