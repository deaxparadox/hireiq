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
        "Welcome to Trajectry! I'm Akira, your career advisor. "
        "I'm here to understand what you're looking for so we can match you "
        "with the right companies and roles. "
        "Let's start -- what do you currently do for work?"
    )


def _cv_prefill_greeting(ctx: dict) -> str:
    current_role = ctx.get("current_role") or "your field"
    skills_summary = ctx.get("skills_summary") or ""

    role_part = f"I can see you're a {current_role}"
    if skills_summary:
        role_part += f" with experience in {skills_summary}"

    return (
        f"Welcome to Trajectry! I'm Akira, your career advisor. "
        f"I've had a look at your CV -- {role_part}. "
        f"Now I'd like to understand what you're looking for next. "
        f"What kind of role are you targeting?"
    )


def _returning_greeting(ctx: dict) -> str:
    first_name = ctx.get("first_name") or ""
    target_role = ctx.get("target_role") or ""
    target_industry = ctx.get("target_industry") or ""
    missing_display = ctx.get("missing_display") or []
    is_complete = ctx.get("is_complete", False)

    # Name greeting
    name_part = f", {first_name}" if first_name else ""

    # What we discussed
    if target_role and target_industry:
        context_part = f"Last time we discussed {target_role} roles in {target_industry}."
    elif target_role:
        context_part = f"Last time we discussed {target_role} roles."
    else:
        context_part = "We've spoken before."

    # Missing fields or complete
    if is_complete:
        status_part = "Your profile looks complete."
    elif missing_display:
        if len(missing_display) <= 3:
            fields_text = ", ".join(missing_display)
        else:
            fields_text = f"{', '.join(missing_display[:3])}, and a few more things"
        status_part = f"We still need your {fields_text} to get you fully matched."
    else:
        status_part = ""

    parts = [
        f"Welcome back{name_part}!",
        context_part,
        status_part,
        "What would you like to talk about today?",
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
