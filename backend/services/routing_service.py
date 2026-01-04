# backend/services/routing_service.py
"""
Routing Service - Stateless Routing Decision Making

Provides a clean stateless interface for semantic analysis, action inference,
reference resolution, and hybrid routing. Designed to be called by workflow nodes.

Architecture:
- Service: Takes explicit inputs, returns typed results (stateless)
- Node: Handles state mutation using service results

Current Implementation:
- Delegates to domains/conversation for actual logic (bridge pattern)
- Future: Refactor logic to be fully stateless

Usage:
    service = RoutingService()
    result = await service.decide_route(
        current_message="Show me more AI companies",
        extraction_metadata={},
        conversation_context={},
        normalized_fields={},
        shown_companies=[],
        thread_id="abc123"
    )
"""

from dataclasses import dataclass, field
from typing import Dict, Any, List, Optional
import logging

logger = logging.getLogger(__name__)


@dataclass
class SemanticAnalysisResult:
    """Result from semantic context analysis."""
    success: bool
    suggested_action: str = "unknown"
    action_signals: Dict[str, Any] = field(default_factory=dict)
    semantic_markers: List[str] = field(default_factory=list)
    confidence: float = 0.0


@dataclass
class ActionInferenceResult:
    """Result from action trajectory inference."""
    success: bool
    inferred_action: str = "unknown"
    trajectory_context: Dict[str, Any] = field(default_factory=dict)
    confidence: float = 0.0


@dataclass
class ReferenceResolutionResult:
    """Result from reference resolution."""
    success: bool
    has_references: bool = False
    resolved_references: List[Dict[str, Any]] = field(default_factory=list)
    target_company_id: Optional[str] = None
    target_company_name: Optional[str] = None


@dataclass
class RoutingDecisionResult:
    """Final routing decision result."""
    success: bool
    route: str = "response_generation"
    method: str = "hybrid"
    confidence: float = 0.0
    contributing_factors: Dict[str, Any] = field(default_factory=dict)

    # Intermediate results (for debugging/logging)
    semantic_analysis: Dict[str, Any] = field(default_factory=dict)
    action_inference: Dict[str, Any] = field(default_factory=dict)
    reference_resolution: Dict[str, Any] = field(default_factory=dict)

    error_id: Optional[str] = None


class RoutingService:
    """
    Stateless routing service.

    Provides semantic analysis, action inference, reference resolution,
    and hybrid routing without mutating any external state. All inputs
    are explicit parameters, and results are typed dataclass objects.

    Current Implementation Note:
    Currently delegates to existing functions in domains/conversation which
    still operate on state. This service wraps them to provide a cleaner
    interface. Future refactoring will make the underlying implementation
    fully stateless.
    """

    async def decide_route(
        self,
        current_message: str,
        extraction_metadata: Dict[str, Any],
        conversation_context: Dict[str, Any],
        normalized_fields: Dict[str, Any],
        extracted_fields: Dict[str, Any],
        shown_companies: List[Dict[str, Any]],
        messages: List[Any],
        profile: Dict[str, Any],
        query_results: Dict[str, Any],
        thread_id: str = "unknown"
    ) -> RoutingDecisionResult:
        """
        Make a complete routing decision.

        This is the main entry point that runs all 4 routing phases:
        1. Semantic analysis (pattern matching)
        2. Action inference (trajectory analysis)
        3. Reference resolution (company references)
        4. Hybrid routing (final decision)

        Args:
            current_message: User's message
            extraction_metadata: Extraction metadata (intent, confidence)
            conversation_context: Conversation context
            normalized_fields: Normalized fields
            extracted_fields: Extracted fields
            shown_companies: Companies shown to user
            messages: Conversation history
            profile: User profile
            query_results: Query results if any
            thread_id: Thread ID for logging

        Returns:
            RoutingDecisionResult with final route and intermediate results
        """
        logger.info(f"[{thread_id}] RoutingService.decide_route called")

        # Import here to avoid circular dependency
        from domains.conversation import (
            analyze_semantic_context,
            infer_action_from_trajectory,
            resolve_references,
            hybrid_intelligent_routing,
        )

        # Build temporary state dict for existing functions
        temp_state = {
            "current_message": current_message or "",
            "extraction_metadata": extraction_metadata or {},
            "conversation_context": conversation_context or {},
            "normalized_fields": normalized_fields or {},
            "extracted_fields": extracted_fields or {},
            "messages": messages or [],
            "profile": profile or {},
            "query_results": query_results or {},
            "thread_id": thread_id,
        }

        # Add shown_companies to conversation_context
        if "conversation_context" not in temp_state or temp_state["conversation_context"] is None:
            temp_state["conversation_context"] = {}
        temp_state["conversation_context"]["shown_companies"] = shown_companies or []

        try:
            # Step 1: Semantic analysis
            temp_state = await analyze_semantic_context(temp_state)
            semantic = temp_state.get("semantic_analysis", {})

            # Step 2: Action inference
            temp_state = await infer_action_from_trajectory(temp_state)
            action_inf = temp_state.get("action_inference", {})

            # Step 3: Reference resolution
            temp_state = await resolve_references(temp_state)
            ref_res = temp_state.get("reference_resolution", {})

            # Step 4: Hybrid routing
            temp_state = await hybrid_intelligent_routing(temp_state)
            routing = temp_state.get("routing_decision", {})

            return RoutingDecisionResult(
                success=True,
                route=routing.get("route", "response_generation"),
                method=routing.get("method", "hybrid"),
                confidence=routing.get("confidence", 0.0),
                contributing_factors=routing.get("contributing_factors", {}),
                semantic_analysis=semantic,
                action_inference=action_inf,
                reference_resolution=ref_res,
            )

        except Exception as e:
            logger.error(f"[{thread_id}] RoutingService.decide_route failed: {e}")
            return RoutingDecisionResult(
                success=False,
                route="response_generation",
                method="error_fallback",
                confidence=0.2,
                error_id=str(e),
            )


# Singleton instance for convenience
_routing_service: Optional[RoutingService] = None


def get_routing_service() -> RoutingService:
    """Get or create the routing service singleton."""
    global _routing_service
    if _routing_service is None:
        _routing_service = RoutingService()
    return _routing_service
