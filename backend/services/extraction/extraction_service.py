# backend/services/extraction_service.py
"""
Extraction Service - Stateless Entity Extraction

Provides a clean stateless interface for extracting intent and entities
from user messages. Designed to be called by workflow nodes.

Architecture:
- Service: Takes explicit inputs, returns typed results (stateless)
- Node: Handles state mutation using service results

Current Implementation:
- Delegates to graph/nodes/extraction for actual extraction logic
- Future: Refactor extraction logic to be fully stateless

Usage:
    service = ExtractionService()
    result = await service.extract(
        message="Show me AI companies in London",
        context={"turn_count": 1},
        profile={},
        messages=[]
    )
    # result.success, result.intent, result.extracted_fields, etc.
"""

from dataclasses import dataclass, field
from typing import Dict, Any, List, Optional
import logging

import httpx
from postgrest.exceptions import APIError as PostgrestAPIError
logger = logging.getLogger(__name__)


@dataclass
class ExtractionResult:
    """
    Typed result from extraction service.

    Provides a clean contract for extraction output that workflow nodes
    can use to update state.
    """
    success: bool
    intent: str
    confidence: float
    extracted_fields: Dict[str, Any] = field(default_factory=dict)
    raw_extractions: List[Dict[str, Any]] = field(default_factory=list)

    # Metadata
    quality: str = "unknown"
    method: str = "llm"
    agreement: str = "unknown"

    # Turn classification (from turn_utils)
    turn_type: str = "new_search"
    preserve_context: bool = False
    # Full turn classification signals (for anchor_switch support)
    # Contains switched_fields when turn_type is anchor_switch
    turn_signals: Dict[str, Any] = field(default_factory=dict)

    # Constraint modifiers (must vs prefer)
    constraint_modifiers: Dict[str, str] = field(default_factory=dict)

    # Explicit fields (mentioned vs inferred)
    explicit_fields: List[str] = field(default_factory=list)

    # Error handling
    error_id: Optional[str] = None
    validation_errors: List[str] = field(default_factory=list)
    fallback_used: bool = False

    # Dimensions mapping
    dimensions: Dict[str, Any] = field(default_factory=dict)

    # Processing metadata
    gemini_calls: int = 0
    processing_time: float = 0.0


class ExtractionService:
    """
    Stateless extraction service.

    Extracts intent and entities from user messages without mutating
    any external state. All inputs are explicit parameters, and the
    result is a typed ExtractionResult object.

    Current Implementation Note:
    Currently delegates to the existing extract_with_gemini function
    which still operates on state. This service wraps that to provide
    a cleaner interface. Future refactoring will make the underlying
    implementation fully stateless.
    """

    async def extract(
        self,
        message: str,
        context: Dict[str, Any],
        profile: Dict[str, Any],
        messages: List[Dict[str, Any]],
        thread_id: str = "unknown",
        query_rewrite_metadata: Optional[Dict[str, Any]] = None
    ) -> ExtractionResult:
        """
        Extract intent and entities from a user message.

        Args:
            message: The user's message to extract from
            context: Conversation context (turn_count, current_search, etc.)
            profile: User's profile data
            messages: Conversation history
            thread_id: Thread ID for logging
            query_rewrite_metadata: Metadata from query rewriting (switched_field, etc.)

        Returns:
            ExtractionResult with extracted intent, entities, and metadata
        """
        logger.info(f"[{thread_id}] ExtractionService.extract called")

        # Import here to avoid circular dependency
        from graph.components.extraction import extract_with_gemini

        # Build temporary state dict for existing extraction function
        # This is a bridge until extract_with_gemini is refactored to be stateless
        temp_state = {
            "current_message": message,
            "conversation_context": context,
            "profile": profile,
            "messages": messages,
            "thread_id": thread_id,
            "turn_count": context.get("turn_count", 0),
            # PR1 fix: Pass query_rewrite_metadata so extraction knows which field was switched
            # This prevents context preservation from overwriting the new value
            "query_rewrite_metadata": query_rewrite_metadata or {},
        }

        try:
            # Call existing extraction (mutates temp_state)
            result_state = await extract_with_gemini(temp_state)

            # Extract results from mutated state
            metadata = result_state.get("extraction_metadata", {})
            extracted = result_state.get("extracted_fields", {})
            raw = result_state.get("raw_extractions", [])
            dimensions = result_state.get("dimensions", {})

            return ExtractionResult(
                success=metadata.get("success", False),
                intent=metadata.get("intent", "unclear"),
                confidence=metadata.get("confidence", 0.0),
                extracted_fields=extracted,
                raw_extractions=raw,
                quality=metadata.get("quality", "unknown"),
                method=metadata.get("method", "llm"),
                agreement=metadata.get("agreement", "unknown"),
                turn_type=metadata.get("turn_classification", {}).get("turn_type", "new_search"),
                preserve_context=metadata.get("turn_classification", {}).get("preserve_context", False),
                # Include full signals dict for anchor_switch support
                turn_signals=metadata.get("turn_classification", {}).get("signals", {}),
                constraint_modifiers=metadata.get("constraint_modifiers", {}),
                explicit_fields=metadata.get("explicit_fields", []),
                dimensions=dimensions,
                gemini_calls=metadata.get("gemini_calls", 1),
                processing_time=metadata.get("processing_time", 0.0),
                fallback_used=metadata.get("fallback_used", False),
                validation_errors=metadata.get("validation_errors", []),
            )

        except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; extraction should degrade on expected transport/state errors.
            logger.error(f"[{thread_id}] ExtractionService.extract failed: {e}")
            return ExtractionResult(
                success=False,
                intent="error",
                confidence=0.0,
                error_id=str(e),
                validation_errors=[str(e)],
            )


# Singleton instance for convenience
_extraction_service: Optional[ExtractionService] = None


def get_extraction_service() -> ExtractionService:
    """Get or create the extraction service singleton."""
    global _extraction_service
    if _extraction_service is None:
        _extraction_service = ExtractionService()
    return _extraction_service
