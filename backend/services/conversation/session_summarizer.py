"""
Generate structured summaries of conversation sessions.

Called when a session ends (timeout or user closes chat).
Stores summary in conversation_sessions.conversation_summary.

Created in M0b Sprint CI-3.
"""

import logging
from typing import Dict, Any, List, Optional

from core.llm import llm
from utils.db_auth import db_auth_manager

logger = logging.getLogger(__name__)


async def summarize_session(
    thread_id: str,
    messages: List[Dict[str, Any]],
    user_id: Optional[str] = None,
) -> Optional[str]:
    """
    Generate a structured summary of a conversation session.

    This summary captures:
    - Companies/roles discussed and user reactions
    - Career preferences expressed (industry, salary, location, work arrangement)
    - Decisions made or next steps
    - Key questions the user had

    Args:
        thread_id: Conversation thread ID
        messages: List of message dicts with 'role' and 'content'
        user_id: Optional user ID for logging

    Returns:
        Summary text, or None on failure
    """
    if not messages or len(messages) < 3:
        logger.debug(f"Session {thread_id} too short to summarize ({len(messages)} messages)")
        return None  # Too short to summarize

    # Build conversation text for summarization (last 30 messages max)
    conversation_text = "\n".join(
        f"{m.get('role', 'user')}: {m.get('content', '')[:500]}"
        for m in messages[-30:]
    )

    prompt = f"""Summarize this career advising conversation. Be concise and structured.

Include:
- Companies or roles discussed (and user's reaction: interested/rejected/why)
- Career preferences expressed (industry, salary, location, work arrangement)
- Decisions made or next steps agreed on
- Key questions the user had

Conversation:
{conversation_text}

Write a structured summary in 3-5 bullet points. Focus on information that would be useful context for the next conversation."""

    try:
        result = await llm.ainvoke(prompt)
        summary = result.content if hasattr(result, "content") else str(result)

        # Store in conversation_sessions
        if thread_id and db_auth_manager.supabase:
            db_auth_manager.supabase.table("conversation_sessions").update(
                {"conversation_summary": summary}
            ).eq("thread_id", thread_id).execute()
            logger.info(f"✅ Session summary stored for thread {thread_id}")
        else:
            logger.warning(f"Cannot store summary - database unavailable for thread {thread_id}")

        return summary
    except Exception as e:
        logger.warning(f"Session summarization failed for {thread_id}: {e}")
        return None
