# backend/services/user_service.py
"""
User Service - Stateless User Identity and State Lifecycle

Provides a clean stateless interface for user status checking and
turn-scoped state management. Designed to be called by workflow nodes.

Architecture:
- Service: Takes explicit inputs, returns typed results (stateless)
- Node: Handles state mutation using service results

Current Implementation:
- Delegates to domains/conversation for actual logic (bridge pattern)
- Future: Refactor logic to be fully stateless

Usage:
    service = UserService()

    # Check user status
    result = await service.check_user_status(
        current_message="",
        profile={},
        messages=[],
        conversation_context={},
        thread_id="abc123"
    )

    # Clear turn state
    result = await service.clear_turn_state(
        routing_decision={},
        extraction_metadata={},
        enriched_results=[],
        thread_id="abc123"
    )
"""

from dataclasses import dataclass, field
from typing import Dict, Any, List, Optional
import logging

logger = logging.getLogger(__name__)


@dataclass
class UserStatusResult:
    """Typed result from user status check."""
    success: bool
    is_returning_user: bool = False
    user_greeting: Optional[str] = None
    skip_to_response: bool = False
    error_id: Optional[str] = None


@dataclass
class ClearTurnStateResult:
    """Typed result from turn state clearing."""
    success: bool
    fields_cleared: List[str] = field(default_factory=list)
    state_preserved: bool = False
    preserve_reason: Optional[str] = None
    error_id: Optional[str] = None

    # Cleared field values (to apply to state)
    enriched_results: List[Dict[str, Any]] = field(default_factory=list)
    query_results: Optional[Dict[str, Any]] = None
    panel_data: Optional[Dict[str, Any]] = None
    response: str = ""
    clarification_needed: Optional[Dict[str, Any]] = None


class UserService:
    """
    Stateless user service.

    Provides user status checking and turn-scoped state management
    without mutating any external state. All inputs are explicit parameters,
    and results are typed dataclass objects.

    Current Implementation Note:
    Currently delegates to existing functions in domains/conversation which
    still operate on state. This service wraps them to provide a cleaner
    interface. Future refactoring will make the underlying implementation
    fully stateless.
    """

    async def check_user_status(
        self,
        current_message: str,
        profile: Dict[str, Any],
        messages: List[Any],
        conversation_context: Dict[str, Any],
        thread_id: str = "unknown"
    ) -> UserStatusResult:
        """
        Check user status and generate appropriate greeting.

        Args:
            current_message: Current user message (empty for initialization)
            profile: User profile data
            messages: Conversation history
            conversation_context: Conversation context with search history
            thread_id: Thread ID for logging

        Returns:
            UserStatusResult with user status and greeting
        """
        logger.info(f"[{thread_id}] UserService.check_user_status called")

        # Import here to avoid circular dependency
        from domains.conversation import check_user_status

        # Build temporary state dict for existing function
        temp_state = {
            "current_message": current_message,
            "profile": profile or {},
            "messages": messages or [],
            "conversation_context": conversation_context or {},
            "thread_id": thread_id,
        }

        try:
            result_state = await check_user_status(temp_state)

            is_returning = result_state.get("is_returning_user", False)
            greeting = result_state.get("user_greeting")
            skip_to_response = bool(greeting)  # If greeting exists, skip to response

            return UserStatusResult(
                success=True,
                is_returning_user=is_returning,
                user_greeting=greeting,
                skip_to_response=skip_to_response,
            )

        except Exception as e:
            logger.error(f"[{thread_id}] UserService.check_user_status failed: {e}")
            return UserStatusResult(
                success=False,
                is_returning_user=False,
                user_greeting="Hey! I'm Akira, your Netherlands job search companion. What industry are you interested in?",
                skip_to_response=True,
                error_id=str(e),
            )

    async def clear_turn_state(
        self,
        routing_decision: Dict[str, Any],
        extraction_metadata: Dict[str, Any],
        enriched_results: List[Dict[str, Any]],
        query_results: Optional[Dict[str, Any]],
        panel_data: Optional[Dict[str, Any]],
        response: str,
        clarification_needed: Optional[Dict[str, Any]],
        thread_id: str = "unknown"
    ) -> ClearTurnStateResult:
        """
        Clear turn-scoped state fields unless continuing search flow.

        Args:
            routing_decision: Last routing decision
            extraction_metadata: Last extraction metadata
            enriched_results: Current enriched results
            query_results: Current query results
            panel_data: Current panel data
            response: Current response
            clarification_needed: Current clarification state
            thread_id: Thread ID for logging

        Returns:
            ClearTurnStateResult with cleared/preserved field info
        """
        logger.info(f"[{thread_id}] UserService.clear_turn_state called")

        # Import here to avoid circular dependency
        from domains.conversation import clear_turn_state

        # Build temporary state dict for existing function
        temp_state = {
            "routing_decision": routing_decision or {},
            "extraction_metadata": extraction_metadata or {},
            "enriched_results": enriched_results or [],
            "query_results": query_results,
            "panel_data": panel_data,
            "response": response or "",
            "clarification_needed": clarification_needed,
            "thread_id": thread_id,
        }

        try:
            result_state = await clear_turn_state(temp_state)

            # Determine what was cleared/preserved
            last_route = routing_decision.get("route") if routing_decision else None
            current_intent = extraction_metadata.get("intent") if extraction_metadata else None

            search_routes = ["search", "context_filter", "enrichment"]
            continuation_intents = ["get_more_results", "search_companies"]

            should_preserve = (
                last_route in search_routes or
                current_intent in continuation_intents
            )

            if should_preserve:
                return ClearTurnStateResult(
                    success=True,
                    fields_cleared=[],
                    state_preserved=True,
                    preserve_reason=f"last_route={last_route}, intent={current_intent}",
                    enriched_results=enriched_results or [],
                    query_results=query_results,
                    panel_data=panel_data,
                    response=response or "",
                    clarification_needed=clarification_needed,
                )
            else:
                return ClearTurnStateResult(
                    success=True,
                    fields_cleared=["enriched_results", "query_results", "panel_data", "response", "clarification_needed"],
                    state_preserved=False,
                    enriched_results=[],
                    query_results=None,
                    panel_data=None,
                    response="",
                    clarification_needed=None,
                )

        except Exception as e:
            logger.error(f"[{thread_id}] UserService.clear_turn_state failed: {e}")
            return ClearTurnStateResult(
                success=False,
                error_id=str(e),
            )


# Singleton instance for convenience
_user_service: Optional[UserService] = None


def get_user_service() -> UserService:
    """Get or create the user service singleton."""
    global _user_service
    if _user_service is None:
        _user_service = UserService()
    return _user_service
