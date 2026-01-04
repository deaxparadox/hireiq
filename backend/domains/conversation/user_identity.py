# backend/domains/conversation/user_identity.py
"""
User identity and status management.

DEPRECATED: Logic has been migrated to services/user_service.py
This file now delegates to UserService for backwards compatibility.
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

    DEPRECATED: Delegates to services/user_service.py
    """
    thread_id = state.get("thread_id", "unknown")

    logger.info(f"\n{'='*60}")
    logger.info(f"USER CHECK NODE (delegating to UserService)")
    logger.info(f"Thread ID: {thread_id}")
    logger.info(f"{'='*60}")

    try:
        # Import service (avoid circular import at module level)
        from services.user_service import get_user_service

        service = get_user_service()

        # Clear any previous greeting
        state.pop("user_greeting", None)

        # Call service with explicit inputs
        result = await service.check_user_status(
            current_message=state.get("current_message", ""),
            profile=state.get("profile", {}),
            messages=state.get("messages", []),
            conversation_context=state.get("conversation_context", {}),
            thread_id=thread_id,
        )

        # Apply results to state
        state["is_returning_user"] = result.is_returning_user
        if result.user_greeting:
            state["user_greeting"] = result.user_greeting

        return state

    except Exception as e:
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
