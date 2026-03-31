# graph/nodes/user_check/__init__.py
"""
User identity and status management.

This node checks if a user is new or returning, and generates appropriate
personalized greetings based on profile data and search history.

Exports:
    check_user_status: Check user status and generate appropriate greeting

Service: services/user_service.py
"""

from graph.state import ConversationState
from core.metrics import track_node_execution
from middleware.error_handler import get_error_handler
from typing import Dict, Any
import logging

logger = logging.getLogger(__name__)
error_handler = get_error_handler("user_check")


@track_node_execution("user_check")
async def check_user_status(state: ConversationState) -> ConversationState:
    """
    Enhanced user status check with session analysis.

    This wrapper:
    1. Extracts inputs from state
    2. Calls stateless service
    3. Applies service result to state (state mutation happens here, not in service)

    Args:
        state: Current conversation state

    Returns:
        Updated state with user status and greeting
    """
    thread_id = state.get("thread_id", "unknown")

    logger.info(f"\n{'='*60}")
    logger.info(f"USER CHECK NODE (delegating to UserService)")
    logger.info(f"Thread ID: {thread_id}")
    logger.info(f"{'='*60}")

    try:
        # Import service (avoid circular import at module level)
        from services.user.user_service import get_user_service

        service = get_user_service()

        # Clear any previous greeting
        state.pop("user_greeting", None)

        # Call service with explicit inputs extracted from state
        result = await service.check_user_status(
            current_message=state.get("current_message", ""),
            profile=state.get("profile", {}),
            messages=state.get("messages", []),
            conversation_context=state.get("conversation_context", {}),
            thread_id=thread_id,
        )

        # Apply results to state (state mutation happens here, not in service)
        state["is_returning_user"] = result.is_returning_user
        if result.user_greeting:
            state["user_greeting"] = result.user_greeting

        return state

    except (ImportError, AttributeError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; user check wrapper should degrade on expected dependency/shape errors.
        error_id = error_handler.capture_error(e, thread_id=thread_id)
        logger.error(f"[{thread_id}] User check error: {error_id}")

        # Safe fallback
        state["is_returning_user"] = False
        state["user_greeting"] = (
            "Hey! I'm Akira, your Netherlands job search companion\n\n"
            "I find companies that sponsor visas and actually match your vibe.\n\n"
            "Try: \"Fintech companies in Amsterdam\" or tell me about your background."
        )

        return state


__all__ = ['check_user_status']
