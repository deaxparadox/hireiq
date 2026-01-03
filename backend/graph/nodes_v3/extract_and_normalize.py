# backend/graph/nodes_v3/extract_and_normalize.py
"""
Composite Node 2: EXTRACT AND NORMALIZE

Extract intent/entities, normalize via ontology, update SearchContext.

Merges: extraction + normalization + context_memory
LLM: Gemini Flash (for extraction only)

Orchestration Only - thin wrapper that calls domain functions.

Logic previously in:
- graph/nodes/extraction.py -> domains/nlu (extract_with_gemini)
- graph/nodes/normalization.py -> domains/nlu (normalize_fields)
- graph/nodes/context_memory.py -> domains/conversation (update_context_memory)
"""

from graph.state import ConversationState
from typing import Dict, Any
import logging

# Import directly from graph/nodes/ (removing domains/ facade indirection)
from graph.nodes.extraction import extract_with_gemini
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
        logger.info(f"[{thread_id}] EXTRACT_AND_NORMALIZE: Processing '{message[:50]}...'")

        # Step 1: Extraction (LLM call)
        state = await extract_with_gemini(state)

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
