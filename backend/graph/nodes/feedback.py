# backend/graph/nodes/feedback.py
"""
Enhanced feedback processing with comprehensive learning
"""

from graph.state import ConversationState, ConversationPhase
from langchain_core.messages import AIMessage
from core.metrics import track_node_execution
from middleware.error_handler import get_error_handler
import logging
from typing import Dict, Any
from datetime import datetime

logger = logging.getLogger(__name__)
error_handler = get_error_handler("feedback")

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
        
        # Update profile with accumulated information
        _finalize_profile_updates(state)
        
        # Clean up temporary state
        _cleanup_temporary_state(state)
        
        # Log interaction completion
        _log_interaction_completion(interaction_data, thread_id)
        
        return state
        
    except Exception as e:
        error_id = error_handler.capture_error(e, thread_id=thread_id)
        logger.error(f"[{thread_id}] Feedback processing error: {error_id}")
        
        # Minimal cleanup
        if state.get("response"):
            state["messages"].append(AIMessage(content=state["response"]))
        
        return state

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