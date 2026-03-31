# backend/graph/nodes/feedback.py
"""
Enhanced feedback processing with comprehensive learning

INCLUDES:
- Message summarization for bounded conversation history
- Interaction data collection
- Profile finalization
- State cleanup
"""

from graph.state import ConversationState, ConversationPhase
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from core.metrics import track_node_execution
from middleware.error_handler import get_error_handler
import logging
from typing import Dict, Any, List
from datetime import datetime

import httpx
logger = logging.getLogger(__name__)
error_handler = get_error_handler("feedback")

# ============================================
# MESSAGE SUMMARIZATION CONFIGURATION
# ============================================

# Maximum messages to keep in full before triggering summarization
MAX_MESSAGES_BEFORE_SUMMARIZATION = 20

# Number of recent messages to always keep in full (for immediate context)
MESSAGES_TO_KEEP_FULL = 6

# Number of messages to summarize at a time (oldest messages)
MESSAGES_TO_SUMMARIZE = 10

@track_node_execution("feedback")
async def process_feedback(state: ConversationState) -> ConversationState:
    """Enhanced feedback processing with comprehensive state management"""

    thread_id = state.get("thread_id", "unknown")

    logger.info(f"[{thread_id}] Processing interaction feedback")

    try:
        # Gather interaction data
        interaction_data = _gather_interaction_data(state, thread_id)

        # Process and store feedback
        state["interaction_feedback"] = interaction_data

        # Add response to messages
        if state.get("response"):
            state["messages"].append(AIMessage(content=state["response"]))

        # ============================================
        # MESSAGE SUMMARIZATION (2024-11-29)
        # Prevent unbounded message growth by summarizing old messages
        # ============================================
        state = await _manage_message_history(state, thread_id)

        # Update profile with accumulated information
        _finalize_profile_updates(state)

        # Clean up temporary state
        _cleanup_temporary_state(state)

        # Log interaction completion
        _log_interaction_completion(interaction_data, thread_id)

        return state

    except (httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; feedback processing should degrade on expected transport/shape errors.
        error_id = error_handler.capture_error(e, thread_id=thread_id)
        logger.error(f"[{thread_id}] Feedback processing error: {error_id}")

        # Minimal cleanup
        if state.get("response"):
            state["messages"].append(AIMessage(content=state["response"]))

        return state


# ============================================
# MESSAGE SUMMARIZATION FUNCTIONS
# ============================================

async def _manage_message_history(state: ConversationState, thread_id: str) -> ConversationState:
    """
    Manage message history to prevent unbounded growth.

    Strategy:
    1. If messages exceed MAX_MESSAGES_BEFORE_SUMMARIZATION
    2. Summarize the oldest MESSAGES_TO_SUMMARIZE messages
    3. Keep the summary as a SystemMessage at the start
    4. Keep recent MESSAGES_TO_KEEP_FULL messages in full

    This follows LangGraph best practices for long conversations:
    https://docs.langchain.com/oss/python/langgraph/memory
    """
    messages = state.get("messages", [])

    if len(messages) <= MAX_MESSAGES_BEFORE_SUMMARIZATION:
        logger.debug(f"[{thread_id}] Message count ({len(messages)}) within limit, no summarization needed")
        return state

    logger.info(f"[{thread_id}] 📝 MESSAGE SUMMARIZATION: {len(messages)} messages exceeds limit of {MAX_MESSAGES_BEFORE_SUMMARIZATION}")

    try:
        # Check if we already have a summary message at the start
        existing_summary = None
        summary_index = -1
        for i, msg in enumerate(messages):
            if isinstance(msg, SystemMessage) and hasattr(msg, 'content') and msg.content.startswith("[CONVERSATION SUMMARY"):
                existing_summary = msg
                summary_index = i
                break

        # Determine which messages to summarize
        # Skip the existing summary if present
        start_index = summary_index + 1 if summary_index >= 0 else 0

        # Messages to summarize: from start_index to (end - MESSAGES_TO_KEEP_FULL)
        end_summarize_index = len(messages) - MESSAGES_TO_KEEP_FULL

        if end_summarize_index <= start_index:
            logger.debug(f"[{thread_id}] Not enough messages to summarize after keeping {MESSAGES_TO_KEEP_FULL} recent")
            return state

        messages_to_summarize = messages[start_index:end_summarize_index]
        messages_to_keep = messages[end_summarize_index:]

        if len(messages_to_summarize) < 4:  # Don't summarize tiny batches
            logger.debug(f"[{thread_id}] Only {len(messages_to_summarize)} messages to summarize, skipping")
            return state

        logger.info(f"[{thread_id}] Summarizing {len(messages_to_summarize)} messages, keeping {len(messages_to_keep)} recent")

        # Generate summary
        summary_text = await _generate_message_summary(messages_to_summarize, existing_summary, thread_id)

        # Create new summary message
        summary_message = SystemMessage(content=summary_text)

        # Reconstruct message list: [summary] + [recent messages]
        new_messages = [summary_message] + messages_to_keep

        # Update state
        state["messages"] = new_messages

        # Track summarization in context
        context = state.get("conversation_context", {})
        context["last_summarization"] = {
            "timestamp": datetime.now().isoformat(),
            "messages_summarized": len(messages_to_summarize),
            "messages_kept": len(messages_to_keep),
            "previous_total": len(messages),
            "new_total": len(new_messages)
        }
        state["conversation_context"] = context

        logger.info(f"[{thread_id}] ✅ Summarization complete: {len(messages)} → {len(new_messages)} messages")

        return state

    except (RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; summarization is best-effort.
        logger.error(f"[{thread_id}] ❌ Summarization failed: {e} - keeping original messages")
        # Don't modify messages if summarization fails
        return state


async def _generate_message_summary(
    messages_to_summarize: List,
    existing_summary: SystemMessage,
    thread_id: str
) -> str:
    """
    Generate a summary of the conversation messages.

    Uses LLM to create a concise summary that captures:
    - Key topics discussed
    - User preferences/requirements mentioned
    - Search criteria used
    - Companies or results discussed
    """
    from core.llm import llm

    # Build conversation text for summarization
    conversation_parts = []

    # Include existing summary context if present
    if existing_summary:
        # Extract the summary content (remove the header)
        existing_content = existing_summary.content
        if "---\n" in existing_content:
            existing_content = existing_content.split("---\n", 1)[1]
        conversation_parts.append(f"Previous context: {existing_content}")

    # Add messages to summarize
    for msg in messages_to_summarize:
        role = "User" if isinstance(msg, HumanMessage) else "Assistant"
        content = msg.content if hasattr(msg, 'content') else str(msg)
        # Truncate very long messages
        if len(content) > 500:
            content = content[:500] + "..."
        conversation_parts.append(f"{role}: {content}")

    conversation_text = "\n".join(conversation_parts)

    # Generate summary using LLM
    summary_prompt = f"""Summarize this conversation excerpt concisely. Focus on:
1. What the user is looking for (industries, roles, locations, company types)
2. Key preferences mentioned (remote work, company size, etc.)
3. Any companies or search results discussed
4. Current state of the conversation

Keep the summary under 200 words. Be factual and specific.

Conversation:
{conversation_text}

Summary:"""

    try:
        response = await llm.ainvoke(summary_prompt)
        summary_content = response.content if hasattr(response, 'content') else str(response)

        # Format as a system message with clear marking
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")
        formatted_summary = f"""[CONVERSATION SUMMARY - Updated {timestamp}]
---
{summary_content.strip()}
---
[End of summary - {len(messages_to_summarize)} messages condensed]"""

        logger.info(f"[{thread_id}] Generated summary: {len(summary_content)} chars")
        return formatted_summary

    except (httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; LLM summarization fallback should be explicit.
        logger.error(f"[{thread_id}] LLM summarization failed: {e}")
        # Fallback to a simple extraction-based summary
        return _generate_fallback_summary(messages_to_summarize, existing_summary)


def _generate_fallback_summary(messages_to_summarize: List, existing_summary: SystemMessage) -> str:
    """Generate a simple fallback summary without LLM"""

    # Extract key patterns from messages
    user_messages = []
    for msg in messages_to_summarize:
        if isinstance(msg, HumanMessage):
            content = msg.content if hasattr(msg, 'content') else str(msg)
            if len(content) < 200:
                user_messages.append(content)

    # Build simple summary
    parts = []
    if existing_summary:
        parts.append("Previous context preserved.")

    if user_messages:
        parts.append(f"User queries included: {'; '.join(user_messages[:5])}")

    parts.append(f"({len(messages_to_summarize)} messages summarized)")

    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    return f"""[CONVERSATION SUMMARY - Updated {timestamp}]
---
{' '.join(parts)}
---
[End of summary]"""

def _gather_interaction_data(state: ConversationState, thread_id: str) -> Dict[str, Any]:
    """Gather comprehensive interaction data"""
    
    phase = state.get("conversation_phase", ConversationPhase.GREETING)
    phase_value = phase.value if hasattr(phase, 'value') else str(phase)
    
    metadata = state.get("extraction_metadata", {})
    query_results = state.get("query_results", {})
    
    return {
        "thread_id": thread_id,
        "timestamp": datetime.now().isoformat(),
        "turn_count": state.get("conversation_context", {}).get("turn_count", 0),
        "conversation_phase": phase_value,
        "intent": metadata.get("intent"),
        "extraction_success": metadata.get("success", False),
        "extraction_confidence": metadata.get("confidence", 0.0),
        "response_type": state.get("response_type"),
        "companies_shown": len(state.get("enriched_results", [])),
        "search_success": query_results.get("success", False),
        "search_source": query_results.get("source"),
        "profile_fields_count": len(state.get("profile", {})),
        "routing_confidence": state.get("routing_confidence", 0.0),
        "processing_times": {
            "extraction": metadata.get("processing_time", 0.0),
            "normalization": state.get("normalization_metadata", {}).get("processing_time", 0.0),
            "search": query_results.get("performance_metrics", {}).get("total_execution_time", 0.0)
        }
    }

def _finalize_profile_updates(state: ConversationState):
    """Finalize profile updates with accumulated information"""
    
    context = state.get("conversation_context", {})
    current_profile = state.get("profile", {})
    
    # Get any accumulated profile info from context
    accumulated = context.get("accumulated_profile", {})
    
    for field, value in accumulated.items():
        if field not in current_profile and value:
            current_profile[field] = value
    
    state["profile"] = current_profile

def _cleanup_temporary_state(state: ConversationState):
    """Clean up temporary state variables"""
    
    # Remove single-turn temporary variables
    temp_vars = [
        "current_message",
        "user_greeting", 
        "clarification_needed",
        "response_type"
    ]
    
    for var in temp_vars:
        state.pop(var, None)

def _log_interaction_completion(interaction_data: Dict[str, Any], thread_id: str):
    """Log interaction completion"""
    
    logger.info(f"[{thread_id}] Interaction completed:")
    logger.info(f"  Turn: {interaction_data['turn_count']}")
    logger.info(f"  Phase: {interaction_data['conversation_phase']}")
    logger.info(f"  Intent: {interaction_data['intent']}")
    logger.info(f"  Companies Shown: {interaction_data['companies_shown']}")
    logger.info(f"  Extraction Success: {interaction_data['extraction_success']}")
    logger.info(f"  Search Success: {interaction_data['search_success']}")
    
    processing_times = interaction_data.get("processing_times", {})
    total_time = sum(processing_times.values())
    logger.info(f"  Total Processing Time: {total_time:.3f}s")