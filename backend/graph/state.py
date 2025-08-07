# backend/graph/state.py
from typing import TypedDict, List, Dict, Any, Optional, Annotated
from langgraph.graph import add_messages
from langchain_core.messages import BaseMessage
from datetime import datetime
from enum import Enum

class ConversationPhase(Enum):
    """Conversation phases for better context understanding"""
    GREETING = "greeting"
    GATHERING_INFO = "gathering_info" 
    SEARCHING = "searching"
    REFINING_RESULTS = "refining_results"
    EXPLORING_DETAILS = "exploring_details"
    FOLLOW_UP = "follow_up"

class ConversationState(TypedDict):
    """Enhanced state for comprehensive discovery conversations"""
    # Conversation memory
    messages: Annotated[List[BaseMessage], add_messages]
    
    # Current turn information
    current_message: str
    
    # User profile
    profile: Dict[str, Any]
    profile_completion: Dict[str, int]
    
    # NEW: Pending profile suggestions (not auto-saved)
    pending_profile_suggestions: List[Dict[str, Any]]
    
    # Extraction results
    extracted_fields: Dict[str, Any]
    normalized_fields: Dict[str, Any]
    extraction_metadata: Dict[str, Any]
    
    # Context tracking
    conversation_context: Dict[str, Any]
    conversation_phase: ConversationPhase
    reference_resolution: Dict[str, Any]  # For "show me more" type queries
    
    # Search results
    query_results: Dict[str, Any]
    enriched_results: List[Dict[str, Any]]

    # NEW: Panel data for UI display
    panel_data: Optional[Dict[str, Any]]  # <-- ADD THIS LINE!
    
    # Response generation
    response: str
    response_type: str
    clarification_needed: Optional[str]
    
    # User management
    is_returning_user: bool
    user_greeting: Optional[str]
    
    # Conversation metadata
    thread_id: str
    turn_count: int
    last_interaction: Optional[datetime]
    
    # Routing decisions
    next_action: str
    routing_confidence: float
    
    # Feedback and learning
    interaction_feedback: Dict[str, Any]
    extraction_success: bool