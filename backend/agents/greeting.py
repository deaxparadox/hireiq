"""
Greeting logic for the Akira voice agent.

Generates the opening message based on user type:
  - NEW: first-time user, no profile
  - CV_PREFILL: uploaded CV but never had a voice session
  - RETURNING: has had voice sessions before
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from agents.conversation_state import ConversationState


def _new_user_greeting() -> str:
    return (
        "Hey! Akira here from Trajectry. "
        "So -- are you actively looking right now, or more just keeping an eye out?"
    )


def _cv_prefill_greeting(ctx: dict) -> str:
    current_role = ctx.get("current_role") or "your background"

    return (
        f"Hey, Akira from Trajectry -- I had a look at your CV, "
        f"{current_role} background, nice. "
        f"So what's actually got you thinking about making a move right now?"
    )


def _returning_greeting(ctx: dict) -> str:
    first_name = ctx.get("first_name") or ""
    target_role = ctx.get("target_role") or ""
    target_industry = ctx.get("target_industry") or ""
    is_complete = ctx.get("is_complete", False)

    name_part = f", {first_name}" if first_name else ""

    # Brief reference to last session for personalisation
    if target_role and target_industry:
        last_session_part = f"Last time we were talking about {target_role} roles in {target_industry}."
    elif target_role:
        last_session_part = f"Last time we were talking about {target_role} roles."
    else:
        last_session_part = ""

    if is_complete:
        parts = [
            f"Hey{name_part}, good to hear from you!",
            last_session_part,
            "How's everything going?",
        ]
    else:
        parts = [
            f"Hey{name_part}, good to hear from you!",
            last_session_part,
            "Want to pick up where we left off, or is there something on your mind?",
        ]

    return " ".join(p for p in parts if p)


def build_greeting(state: ConversationState) -> str:
    """Build the greeting message based on session mode and profile state."""
    from agents.conversation_state import SessionMode

    ctx = state.get_greeting_context()

    if state.session_mode == SessionMode.NEW:
        return _new_user_greeting()
    elif state.session_mode == SessionMode.CV_PREFILL:
        return _cv_prefill_greeting(ctx)
    else:
        return _returning_greeting(ctx)
