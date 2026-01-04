# backend/services/response_service.py
"""
Response Service - Stateless Response Generation

Provides a clean stateless interface for enriching results, generating
responses, and processing feedback. Designed to be called by workflow nodes.

Architecture:
- Service: Takes explicit inputs, returns typed results (stateless)
- Node: Handles state mutation using service results

Current Implementation:
- Delegates to domains/response for actual logic (bridge pattern)
- Future: Refactor response logic to be fully stateless

Usage:
    service = ResponseService()

    # Enrich results
    enrich_result = await service.enrich_results(
        companies=[...],
        normalized_fields={},
        profile={},
        thread_id="abc123"
    )

    # Generate response
    response_result = await service.generate_response(
        enriched_results=[...],
        extraction_metadata={},
        conversation_context={},
        thread_id="abc123"
    )

    # Process feedback
    feedback_result = await service.process_feedback(
        response="...",
        conversation_context={},
        thread_id="abc123"
    )
"""

from dataclasses import dataclass, field
from typing import Dict, Any, List, Optional
import logging

logger = logging.getLogger(__name__)


@dataclass
class EnrichmentResult:
    """Typed result from enrichment service."""
    success: bool
    enriched_results: List[Dict[str, Any]] = field(default_factory=list)
    enrichment_metadata: Dict[str, Any] = field(default_factory=dict)
    processing_time: float = 0.0
    error_id: Optional[str] = None


@dataclass
class ResponseGenerationResult:
    """Typed result from response generation service."""
    success: bool
    response: str = ""
    response_type: str = "generated"
    panel_data: Dict[str, Any] = field(default_factory=dict)
    processing_time: float = 0.0
    llm_calls: int = 0
    error_id: Optional[str] = None


@dataclass
class FeedbackResult:
    """Typed result from feedback processing service."""
    success: bool
    feedback_processed: bool = False
    metrics_collected: bool = False
    processing_time: float = 0.0
    error_id: Optional[str] = None


@dataclass
class ClarificationResult:
    """Typed result from clarification service."""
    success: bool
    response: str = ""
    response_type: str = "clarification"
    clarification_metadata: Dict[str, Any] = field(default_factory=dict)
    processing_time: float = 0.0
    error_id: Optional[str] = None


class ResponseService:
    """
    Stateless response service.

    Provides enrichment, response generation, and feedback processing
    without mutating any external state. All inputs are explicit parameters,
    and results are typed dataclass objects.

    Current Implementation Note:
    Currently delegates to existing functions in domains/response which
    still operate on state. This service wraps them to provide a cleaner
    interface. Future refactoring will make the underlying implementation
    fully stateless.
    """

    async def enrich_results(
        self,
        companies: List[Dict[str, Any]],
        normalized_fields: Dict[str, Any],
        profile: Dict[str, Any],
        extraction_metadata: Dict[str, Any],
        conversation_context: Dict[str, Any],
        query_results: Dict[str, Any],
        thread_id: str = "unknown"
    ) -> EnrichmentResult:
        """
        Enrich company results with match reasons and scoring.

        Args:
            companies: List of companies from search
            normalized_fields: Normalized fields for matching
            profile: User profile data
            extraction_metadata: Extraction metadata
            conversation_context: Conversation context
            query_results: Full query results
            thread_id: Thread ID for logging

        Returns:
            EnrichmentResult with enriched companies
        """
        logger.info(f"[{thread_id}] ResponseService.enrich_results called")

        # Import here to avoid circular dependency
        from domains.response import enrich_results

        # Build temporary state dict for existing function
        temp_state = {
            "query_results": query_results or {"companies": companies},
            "normalized_fields": normalized_fields or {},
            "profile": profile or {},
            "extraction_metadata": extraction_metadata or {},
            "conversation_context": conversation_context or {},
            "thread_id": thread_id,
        }

        try:
            result_state = await enrich_results(temp_state)

            enriched = result_state.get("enriched_results", [])
            metadata = result_state.get("enrichment_metadata", {})

            return EnrichmentResult(
                success=True,
                enriched_results=enriched,
                enrichment_metadata=metadata,
                processing_time=metadata.get("processing_time", 0.0),
            )

        except Exception as e:
            logger.error(f"[{thread_id}] ResponseService.enrich_results failed: {e}")
            return EnrichmentResult(
                success=False,
                enriched_results=companies,  # Fallback to original
                error_id=str(e),
            )

    async def generate_response(
        self,
        enriched_results: List[Dict[str, Any]],
        extraction_metadata: Dict[str, Any],
        conversation_context: Dict[str, Any],
        normalized_fields: Dict[str, Any],
        profile: Dict[str, Any],
        current_message: str,
        messages: List[Any],
        query_results: Dict[str, Any],
        thread_id: str = "unknown"
    ) -> ResponseGenerationResult:
        """
        Generate contextual response with panel data.

        Args:
            enriched_results: Enriched company results
            extraction_metadata: Extraction metadata (intent, etc.)
            conversation_context: Conversation context
            normalized_fields: Normalized fields
            profile: User profile
            current_message: User's message
            messages: Conversation history
            query_results: Query results
            thread_id: Thread ID for logging

        Returns:
            ResponseGenerationResult with response and panel_data
        """
        logger.info(f"[{thread_id}] ResponseService.generate_response called")

        # Import here to avoid circular dependency
        from domains.response import generate_contextual_response

        # Build temporary state dict for existing function
        temp_state = {
            "enriched_results": enriched_results or [],
            "extraction_metadata": extraction_metadata or {},
            "conversation_context": conversation_context or {},
            "normalized_fields": normalized_fields or {},
            "profile": profile or {},
            "current_message": current_message or "",
            "messages": messages or [],
            "query_results": query_results or {},
            "thread_id": thread_id,
        }

        try:
            result_state = await generate_contextual_response(temp_state)

            response = result_state.get("response", "")
            response_type = result_state.get("response_type", "generated")
            panel_data = result_state.get("panel_data", {})
            response_metadata = result_state.get("response_metadata", {})

            return ResponseGenerationResult(
                success=True,
                response=response,
                response_type=response_type,
                panel_data=panel_data,
                processing_time=response_metadata.get("processing_time", 0.0),
                llm_calls=response_metadata.get("llm_calls", 1),
            )

        except Exception as e:
            logger.error(f"[{thread_id}] ResponseService.generate_response failed: {e}")
            return ResponseGenerationResult(
                success=False,
                response="I'm here to help you discover great companies and opportunities! What would you like to explore?",
                response_type="error_fallback",
                error_id=str(e),
            )

    async def process_feedback(
        self,
        response: str,
        response_type: str,
        conversation_context: Dict[str, Any],
        extraction_metadata: Dict[str, Any],
        query_results: Dict[str, Any],
        thread_id: str = "unknown"
    ) -> FeedbackResult:
        """
        Process feedback and collect metrics.

        Args:
            response: Generated response
            response_type: Type of response
            conversation_context: Conversation context
            extraction_metadata: Extraction metadata
            query_results: Query results
            thread_id: Thread ID for logging

        Returns:
            FeedbackResult with processing status
        """
        logger.info(f"[{thread_id}] ResponseService.process_feedback called")

        # Import here to avoid circular dependency
        from domains.response import process_feedback

        # Build temporary state dict for existing function
        temp_state = {
            "response": response or "",
            "response_type": response_type or "generated",
            "conversation_context": conversation_context or {},
            "extraction_metadata": extraction_metadata or {},
            "query_results": query_results or {},
            "thread_id": thread_id,
        }

        try:
            result_state = await process_feedback(temp_state)

            return FeedbackResult(
                success=True,
                feedback_processed=True,
                metrics_collected=True,
            )

        except Exception as e:
            logger.error(f"[{thread_id}] ResponseService.process_feedback failed: {e}")
            return FeedbackResult(
                success=False,
                error_id=str(e),
            )

    async def generate_clarification(
        self,
        clarification_needed: str,
        extraction_metadata: Dict[str, Any],
        conversation_context: Dict[str, Any],
        profile: Dict[str, Any],
        current_message: str,
        extracted_fields: Dict[str, Any],
        pending_clarifications: List[Dict[str, Any]],
        turn_count: int,
        thread_id: str = "unknown"
    ) -> ClarificationResult:
        """
        Generate clarification questions for ambiguous intent.

        Args:
            clarification_needed: Type of clarification needed
            extraction_metadata: Extraction metadata (intent, needs_clarification, etc.)
            conversation_context: Conversation context
            profile: User profile
            current_message: User's message
            extracted_fields: Extracted fields from message
            pending_clarifications: List of pending clarification questions
            turn_count: Current turn count
            thread_id: Thread ID for logging

        Returns:
            ClarificationResult with clarification response
        """
        logger.info(f"[{thread_id}] ResponseService.generate_clarification called")

        # Import here to avoid circular dependency
        from domains.response import generate_clarification

        # Build temporary state dict for existing function
        temp_state = {
            "clarification_needed": clarification_needed or "general",
            "extraction_metadata": extraction_metadata or {},
            "conversation_context": conversation_context or {},
            "profile": profile or {},
            "current_message": current_message or "",
            "extracted_fields": extracted_fields or {},
            "pending_clarifications": pending_clarifications or [],
            "turn_count": turn_count or 0,
            "thread_id": thread_id,
        }

        try:
            result_state = await generate_clarification(temp_state)

            response = result_state.get("response", "")
            response_type = result_state.get("response_type", "clarification")
            clarification_metadata = result_state.get("clarification_metadata", {})

            return ClarificationResult(
                success=True,
                response=response,
                response_type=response_type,
                clarification_metadata=clarification_metadata,
            )

        except Exception as e:
            logger.error(f"[{thread_id}] ResponseService.generate_clarification failed: {e}")
            return ClarificationResult(
                success=False,
                response="What would you like to explore? I can help you find companies and opportunities.",
                response_type="clarification",
                error_id=str(e),
            )


# Singleton instance for convenience
_response_service: Optional[ResponseService] = None


def get_response_service() -> ResponseService:
    """Get or create the response service singleton."""
    global _response_service
    if _response_service is None:
        _response_service = ResponseService()
    return _response_service
