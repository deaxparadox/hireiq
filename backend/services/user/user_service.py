# backend/services/user_service.py
"""
User Service - Stateless User Identity and State Lifecycle

Provides a clean stateless interface for user status checking and
turn-scoped state management. Designed to be called by workflow nodes.

Architecture:
- Service: Takes explicit inputs, returns typed results (stateless)
- Node: Handles state mutation using service results

Logic migrated from: domains/conversation/user_identity.py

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
import httpx
from postgrest.exceptions import APIError as PostgrestAPIError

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

    Logic migrated from: domains/conversation/user_identity.py
    """

    async def check_user_status(
        self,
        current_message: str,
        profile: Dict[str, Any],
        messages: List[Any],
        conversation_context: Dict[str, Any],
        thread_id: str = "unknown",
        search_context: Optional[Dict[str, Any]] = None
    ) -> UserStatusResult:
        """
        Check user status and generate appropriate greeting.

        Args:
            current_message: Current user message (empty for initialization)
            profile: User profile data
            messages: Conversation history
            conversation_context: Conversation context with search history
            thread_id: Thread ID for logging
            search_context: Canonical search context (v6.0) - used for returning user detection

        Returns:
            UserStatusResult with user status and greeting
        """
        logger.info(f"[{thread_id}] UserService.check_user_status called")

        try:
            profile = profile or {}
            messages = messages or []
            conversation_context = conversation_context or {}

            # Check if this is initialization (no current message)
            if not current_message:
                # Analyze user status - pass search_context for canonical detection
                user_analysis = self._analyze_user_status(
                    profile, messages, thread_id, conversation_context, search_context
                )

                if user_analysis["is_returning"] and (
                    user_analysis["has_meaningful_profile"] or
                    user_analysis["search_context"]["has_current_search"]
                ):
                    # Returning user with profile OR search history
                    greeting = self._generate_returning_user_greeting(profile, user_analysis)
                    is_returning = True
                    logger.info(
                        f"[{thread_id}] Returning user detected - "
                        f"Profile: {user_analysis['profile_completeness']} fields, "
                        f"Search context: {user_analysis['search_context']['has_current_search']}"
                    )
                else:
                    # New user or minimal context
                    greeting = self._generate_new_user_greeting(user_analysis)
                    is_returning = False
                    logger.info(f"[{thread_id}] New user detected")

                return UserStatusResult(
                    success=True,
                    is_returning_user=is_returning,
                    user_greeting=greeting,
                    skip_to_response=True,
                )
            else:
                # Regular message processing - no greeting needed
                logger.info(f"[{thread_id}] Processing regular message")
                return UserStatusResult(
                    success=True,
                    is_returning_user=bool(profile),
                    user_greeting=None,
                    skip_to_response=False,
                )

        except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; user status check should degrade only on expected transport/shape errors.
            logger.exception("[%s] UserService.check_user_status failed", thread_id)
            return UserStatusResult(
                success=False,
                is_returning_user=False,
                user_greeting="Hey! I'm Akira, your Netherlands job search companion. What industry are you interested in?",
                skip_to_response=True,
                error_id=str(e),
            )

    def _analyze_user_status(
        self,
        profile: Dict[str, Any],
        messages: List[Any],
        thread_id: str,
        conversation_context: Dict[str, Any],
        search_context_param: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Analyze user status and conversation history with search context.

        Args:
            search_context_param: Canonical search context (v6.0) - takes priority over
                                  conversation_context.current_search for returning user detection
        """
        profile_completeness = len([v for v in profile.values() if v])
        has_meaningful_profile = profile_completeness >= 3

        # Analyze conversation history
        conversation_depth = len(messages)
        has_conversation_history = conversation_depth > 2

        # Analyze search context - PRIORITY: search_context_param > conversation_context.current_search
        # search_context_param is the canonical location (v6.0) and is persisted to checkpoint
        if search_context_param:
            # Use canonical search_context (v6.0) - this is persisted and reliable
            current_search = search_context_param
            logger.info(f"[{thread_id}] Using canonical search_context for returning user detection: industry={search_context_param.get('industry')}, location={search_context_param.get('location')}")
        else:
            # Fallback to legacy conversation_context.current_search
            current_search = conversation_context.get("current_search", {}) if conversation_context else {}

        search_history = conversation_context.get("search_history", []) if conversation_context else []
        shown_companies = conversation_context.get("shown_companies", []) if conversation_context else []

        search_context = {
            "has_current_search": bool(current_search) and bool(current_search.get("industry") or current_search.get("location")),
            "current_search": current_search,
            "search_count": len(search_history),
            "companies_shown": len(shown_companies),
            "last_industry": current_search.get("industry") if current_search else None,
            "last_location": current_search.get("location") if current_search else None
        }

        # CRITICAL FIX: Include search_context in returning user detection
        # A user is returning if they have: meaningful profile, conversation history, OR search activity
        has_search_activity = search_context["has_current_search"] or len(shown_companies) > 0

        return {
            "is_returning": has_meaningful_profile or has_conversation_history or has_search_activity,
            "has_meaningful_profile": has_meaningful_profile,
            "profile_completeness": profile_completeness,
            "conversation_depth": conversation_depth,
            "key_profile_fields": list(profile.keys()) if profile else [],
            "search_context": search_context
        }

    def _generate_returning_user_greeting(
        self,
        profile: Dict[str, Any],
        analysis: Dict[str, Any]
    ) -> str:
        """Generate personalized greeting for returning user with search context."""
        name = profile.get("name", "")
        role = profile.get("current_role", "")
        # M0 TD1-1: canonical field is target_role; career_goal only for legacy rows
        goal = profile.get("target_role") or profile.get("career_goal") or ""
        search_context = analysis.get("search_context", {})

        # Start greeting
        greeting = f"Welcome back{' ' + name if name else ''}! "

        # Add search context if available
        if search_context.get("has_current_search"):
            last_industry = search_context.get("last_industry")
            last_location = search_context.get("last_location")
            companies_shown = search_context.get("companies_shown", 0)

            if last_industry:
                greeting += f"Last time you were exploring {last_industry} companies"
                if last_location:
                    greeting += f" in {last_location}"
                greeting += ". "

                if companies_shown > 0:
                    greeting += f"I showed you {companies_shown} companies. "
                    greeting += "Would you like to see more results or start a new search?"
                else:
                    greeting += "Would you like to continue that search or explore something different?"
            else:
                greeting += "Ready to continue exploring opportunities?"

        elif goal and goal != role:
            greeting += f"Ready to continue exploring {goal} opportunities? "
            greeting += "What would you like to discover today?"

        elif role:
            greeting += f"Let's find great opportunities that match your {role} experience. "
            greeting += "What would you like to explore?"

        else:
            greeting += "Ready to discover some amazing companies? "
            greeting += "What would you like to explore today?"

        return greeting

    def _generate_new_user_greeting(self, analysis: Dict[str, Any]) -> str:
        """Generate greeting for new user."""
        return (
            "Hey there! I'm Akira\n\n"
            "I find companies in the Netherlands where you can actually get hired - "
            "visa sponsorship, culture fit, the works. Save them, and I'll show you "
            "matching jobs and who to contact.\n\n"
            "What industry are you interested in?"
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

        This prevents state pollution by clearing transient fields between turns
        while preserving conversation-scoped data like search history.

        Logic migrated from: domains/conversation/state_lifecycle.py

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

        try:
            # Determine what was cleared/preserved
            last_route = routing_decision.get("route") if routing_decision else None
            current_intent = extraction_metadata.get("intent") if extraction_metadata else None

            # Routes that indicate active search flow (preserve search data)
            search_routes = ["search", "context_filter", "enrichment"]

            # Intents that indicate search continuation (preserve search data)
            continuation_intents = ["get_more_results", "search_companies"]

            should_preserve = (
                last_route in search_routes or
                current_intent in continuation_intents
            )

            if should_preserve:
                logger.info(
                    f"[{thread_id}] Preserved search state "
                    f"(last_route={last_route}, intent={current_intent})"
                )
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
                # Determine which fields are being cleared
                fields_cleared = []
                if enriched_results:
                    fields_cleared.append("enriched_results")
                if query_results:
                    fields_cleared.append("query_results")
                if panel_data:
                    fields_cleared.append("panel_data")
                if response:
                    fields_cleared.append("response")
                if clarification_needed:
                    fields_cleared.append("clarification_needed")

                if fields_cleared:
                    logger.info(
                        f"[{thread_id}] Cleared turn-scoped fields: {', '.join(fields_cleared)}"
                    )
                else:
                    logger.debug(f"[{thread_id}] No turn-scoped fields to clear")

                return ClearTurnStateResult(
                    success=True,
                    fields_cleared=fields_cleared,
                    state_preserved=False,
                    enriched_results=[],
                    query_results=None,
                    panel_data=None,
                    response="",
                    clarification_needed=None,
                )

        except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; clear_turn_state should degrade only on expected transport/shape errors.
            logger.exception("[%s] UserService.clear_turn_state failed", thread_id)
            return ClearTurnStateResult(
                success=False,
                error_id=str(e),
            )

    def get_turn_scoped_summary(
        self,
        enriched_results: List[Dict[str, Any]],
        query_results: Optional[Dict[str, Any]],
        panel_data: Optional[Dict[str, Any]],
        response: str,
        clarification_needed: Optional[Dict[str, Any]],
        routing_decision: Optional[Dict[str, Any]],
        extraction_metadata: Optional[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        Get summary of turn-scoped state for debugging.

        Logic migrated from: domains/conversation/state_lifecycle.py
        """
        return {
            "enriched_results_count": len(enriched_results or []),
            "has_query_results": bool(query_results),
            "has_panel_data": bool(panel_data),
            "has_response": bool(response),
            "has_clarification": bool(clarification_needed),
            "last_route": routing_decision.get("route") if routing_decision else None,
            "current_intent": extraction_metadata.get("intent") if extraction_metadata else None
        }


# Singleton instance for convenience
_user_service: Optional[UserService] = None


def get_user_service() -> UserService:
    """Get or create the user service singleton."""
    global _user_service
    if _user_service is None:
        _user_service = UserService()
    return _user_service
