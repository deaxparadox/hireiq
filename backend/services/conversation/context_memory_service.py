# backend/services/context_memory_service.py
"""
Context Memory Service - Stateless Context Management

Provides a clean stateless interface for updating conversation context
and memory. Designed to be called by workflow nodes.

Architecture:
- Service: Takes explicit inputs, returns typed results (stateless)
- Node: Handles state mutation using service results

Current Implementation:
- Delegates to domains/conversation/context_memory for actual logic
- Future: Refactor context_memory logic to be fully stateless

CRITICAL INVARIANTS (must preserve):
- SearchContext is canonical source of truth for search parameters
- Sticky context for multi-turn anchor preservation
- shown_companies tracking for context filtering
- Phase transitions and conversation flow

Usage:
    service = ContextMemoryService()
    result = await service.update_context(
        conversation_context={},
        extracted_fields={"target_industry": "AI"},
        normalized_fields={"target_industry": "Artificial Intelligence"},
        extraction_metadata={"intent": "search_companies"},
        query_results={},
        profile={},
        active_context={},
        current_message="Show me AI companies",
        thread_id="abc123"
    )
    # result.success, result.conversation_context, result.profile, etc.
"""

from dataclasses import dataclass, field
from typing import Dict, Any, List, Optional
import logging

import httpx
from postgrest.exceptions import APIError as PostgrestAPIError
logger = logging.getLogger(__name__)


@dataclass
class ContextMemoryResult:
    """
    Typed result from context memory service.

    Provides a clean contract for context memory output that workflow nodes
    can use to update state.
    """
    success: bool

    # Updated contexts
    conversation_context: Dict[str, Any] = field(default_factory=dict)
    profile: Dict[str, Any] = field(default_factory=dict)
    dimensions: Dict[str, Any] = field(default_factory=dict)

    # Search context - canonical location for search parameters (v6.0)
    # CRITICAL: This must be persisted to state for returning user detection
    search_context: Optional[Dict[str, Any]] = None

    # Memory metadata
    processing_time: float = 0.0
    context_size: int = 0
    profile_size: int = 0

    # Phase tracking
    conversation_phase: str = "greeting"
    phase_changed: bool = False

    # Search context tracking
    search_context_updated: bool = False
    force_fresh_search: bool = False

    # Statistics
    turn_count: int = 0
    shown_companies_count: int = 0
    memory_health_score: float = 1.0

    # Error handling
    error_id: Optional[str] = None
    context_warnings: List[str] = field(default_factory=list)


class ContextMemoryService:
    """
    Stateless context memory service.

    Updates conversation context and memory without mutating
    any external state. All inputs are explicit parameters, and the
    result is a typed ContextMemoryResult object.

    Current Implementation Note:
    Currently delegates to the existing update_context_memory function
    which still operates on state. This service wraps that to provide
    a cleaner interface. Future refactoring will make the underlying
    implementation fully stateless.

    CRITICAL: This service preserves all context management invariants
    required for multi-turn conversation handling.
    """

    async def update_context(
        self,
        conversation_context: Dict[str, Any],
        extracted_fields: Dict[str, Any],
        normalized_fields: Dict[str, Any],
        extraction_metadata: Dict[str, Any],
        query_results: Dict[str, Any],
        profile: Dict[str, Any],
        active_context: Dict[str, Any],
        dimensions: Dict[str, Any],
        current_message: str,
        search_context: Any = None,  # SearchContext object
        thread_id: str = "unknown"
    ) -> ContextMemoryResult:
        """
        Update conversation context and memory.

        Args:
            conversation_context: Current conversation context
            extracted_fields: Fields extracted from user message
            normalized_fields: Normalized fields from ontology
            extraction_metadata: Metadata from extraction (intent, confidence)
            query_results: Search results if any
            profile: User profile data
            active_context: Active context with sticky_context
            dimensions: Current dimensions
            current_message: The user's message
            search_context: Optional SearchContext object
            thread_id: Thread ID for logging

        Returns:
            ContextMemoryResult with updated contexts and metadata
        """
        logger.info(f"[{thread_id}] ContextMemoryService.update_context called")

        # Import the ACTUAL implementation, not the wrapper in __init__.py
        # The __init__.py wrapper calls THIS service, so importing from there
        # would create infinite recursion
        # PR1 FIX: This import path is critical - do NOT change to graph.components.context_memory
        from graph.components.context_memory.context_memory import update_context_memory

        # Build temporary state dict for existing context_memory function
        # This is a bridge until update_context_memory is refactored to be stateless
        temp_state = {
            "conversation_context": conversation_context or {},
            "extracted_fields": extracted_fields or {},
            "normalized_fields": normalized_fields or {},
            "extraction_metadata": extraction_metadata or {},
            "query_results": query_results or {},
            "profile": profile or {},
            "active_context": active_context or {},
            "dimensions": dimensions or {},
            "current_message": current_message,
            "thread_id": thread_id,
        }

        # Add search_context if provided (convert SearchContext object to dict if needed)
        if search_context is not None:
            # Ensure we store a dict, not a SearchContext object
            if hasattr(search_context, 'to_json_safe_dict'):
                temp_state["search_context"] = search_context.to_json_safe_dict()
            else:
                temp_state["search_context"] = search_context

        try:
            # Call existing context memory update (mutates temp_state)
            result_state = await update_context_memory(temp_state)

            # Extract results from mutated state
            updated_context = result_state.get("conversation_context", {})
            updated_profile = result_state.get("profile", {})
            updated_dimensions = result_state.get("dimensions", {})
            memory_metadata = result_state.get("memory_metadata", {})
            # CRITICAL: Extract search_context - this must be persisted for returning user detection
            raw_search_context = result_state.get("search_context")
            # Ensure we return a dict, not a SearchContext object
            if raw_search_context is not None and hasattr(raw_search_context, 'to_json_safe_dict'):
                updated_search_context = raw_search_context.to_json_safe_dict()
                logger.debug(f"[{thread_id}] Converted SearchContext object to dict")
            else:
                updated_search_context = raw_search_context

            return ContextMemoryResult(
                success=True,

                # Updated contexts
                conversation_context=updated_context,
                profile=updated_profile,
                dimensions=updated_dimensions,

                # Search context - canonical location (CRITICAL for returning user detection)
                search_context=updated_search_context,

                # Memory metadata
                processing_time=memory_metadata.get("processing_time", 0.0),
                context_size=memory_metadata.get("context_size", 0),
                profile_size=memory_metadata.get("profile_size", 0),

                # Phase tracking
                conversation_phase=self._serialize_phase(updated_context.get("conversation_phase", "greeting")),
                phase_changed=memory_metadata.get("phase_transition", False),

                # Search context tracking
                search_context_updated=memory_metadata.get("search_context_updated", False),
                force_fresh_search=updated_context.get("force_fresh_search", False),

                # Statistics
                turn_count=updated_context.get("turn_count", 0),
                shown_companies_count=len(updated_context.get("shown_companies", [])),
                memory_health_score=memory_metadata.get("statistics", {}).get("memory_health_score", 1.0),

                # Warnings
                context_warnings=updated_context.get("context_warnings", []),
            )

        except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; context memory update should degrade on expected transport/state errors.
            logger.error(f"[{thread_id}] ContextMemoryService.update_context failed: {e}")
            return ContextMemoryResult(
                success=False,
                conversation_context=conversation_context or {},
                profile=profile or {},
                dimensions=dimensions or {},
                error_id=str(e),
                context_warnings=[f"Context update failed: {str(e)}"],
            )

    def _serialize_phase(self, phase) -> str:
        """Convert ConversationPhase enum to string."""
        if hasattr(phase, 'value'):
            return phase.value
        return str(phase)


# Singleton instance for convenience
_context_memory_service: Optional[ContextMemoryService] = None


def get_context_memory_service() -> ContextMemoryService:
    """Get or create the context memory service singleton."""
    global _context_memory_service
    if _context_memory_service is None:
        _context_memory_service = ContextMemoryService()
    return _context_memory_service
