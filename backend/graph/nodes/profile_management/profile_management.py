# backend/graph/nodes/profile_management.py
"""
Profile Management Node - Simplified Logic for All 27 Fields
SIMPLIFIED: All extracted fields become pending suggestions for user approval
PRESERVED: All behavioral analysis and intelligent processing
"""

from graph.state import ConversationState
from core.metrics import track_node_execution
from middleware.error_handler import get_error_handler
from typing import Dict, Any, List, Optional
import logging
from datetime import datetime

logger = logging.getLogger(__name__)
error_handler = get_error_handler("profile_management")

# REMOVED: STABLE_FIELDS vs CONTEXTUAL_FIELDS differentiation
# NEW APPROACH: Everything extracted becomes a pending suggestion

# Intent categorization for different processing paths (PRESERVED)
STABLE_PROFILE_INTENTS = {"share_info", "greeting"}
EXPLORATORY_INTENTS = {"search_companies", "refine_search", "get_more_results", "explore_company"}
CONFIRMATION_REQUIRED_INTENTS = {"ask_question"}

# Confidence thresholds for suggestions (PRESERVED)
CONFIDENCE_THRESHOLDS = {
    "high_confidence": 0.9,
    "medium_confidence": 0.7,
    "low_confidence": 0.5
}

# Fields that should be treated as search context (for session tracking)
SEARCH_CONTEXT_FIELDS = {
    "target_industry", "location", "target_company_type", "target_company", 
    "target_role"
}

class ProfileUpdateStrategy:
    """Strategy for profile updates - SIMPLIFIED for suggestions-only approach"""
    
    def __init__(self, intent: str, extracted_fields: Dict, confidence: float):
        self.intent = intent
        self.extracted_fields = extracted_fields
        self.confidence = confidence
        self.suggestions_to_create = {}  # NEW: All extracted fields become suggestions
        self.search_context_updates = {}  # NEW: Fields for session search context
        self.exploration_detected = False
        self.reasoning = []

@track_node_execution("profile_management")
async def manage_user_profile(state: ConversationState) -> ConversationState:
    """
    SIMPLIFIED: Profile management with suggestions-only approach
    
    NEW LOGIC:
    - All extracted fields → pending suggestions
    - Search context fields → session context (for search functionality)
    - User approves suggestions → database updates
    
    PRESERVED:
    - Intent classification and behavioral analysis
    - Exploration detection and tracking
    - Comprehensive debugging and logging
    - Cross-session context management
    """
    thread_id = state.get("thread_id", "unknown")
    
    logger.info(f"\n{'='*80}")
    logger.info(f"PROFILE MANAGEMENT NODE - SIMPLIFIED SUGGESTIONS-ONLY MODE")
    logger.info(f"Thread ID: {thread_id}")
    logger.info(f"{'='*80}")
    
    try:
        # Gather profile management context (PRESERVED)
        management_context = _gather_profile_context(state)
        
        # Load cross-session behavioral data if available (PRESERVED)
        behavioral_context = await _load_behavioral_context(state, thread_id)
        
        # Determine profile update strategy (SIMPLIFIED)
        update_strategy = _determine_simplified_strategy(
            management_context, behavioral_context, thread_id
        )
        
        # Create pending suggestions for all extracted fields (NEW)
        updated_state = _create_suggestions_for_all_fields(state, update_strategy, thread_id)
        
        # Update search context for session (PRESERVED - needed for search functionality)
        context_updated_state = _update_search_context(
            updated_state, update_strategy, thread_id
        )
        
        # Update exploration tracking (PRESERVED)
        exploration_state = _update_exploration_tracking(
            context_updated_state, update_strategy, behavioral_context, thread_id
        )
        
        # Log profile management completion (ENHANCED)
        _log_profile_management(exploration_state, update_strategy, thread_id)
        
        return exploration_state
        
    except Exception as e:
        error_id = error_handler.capture_error(
            e, 
            thread_id=thread_id,
            context={"stage": "profile_management"}
        )
        logger.error(f"[{thread_id}] Profile management error: {error_id}")
        # Graceful fallback - don't break the workflow
        return state

def _gather_profile_context(state: ConversationState) -> Dict[str, Any]:
    """Gather comprehensive context for profile management decisions (PRESERVED)"""
    
    extracted = state.get("extracted_fields", {})
    metadata = state.get("extraction_metadata", {})
    context = state.get("conversation_context", {})
    profile = state.get("profile", {})
    
    return {
        "intent": metadata.get("intent", "unclear"),
        "confidence": metadata.get("confidence", 0.0),
        "extracted_fields": extracted,
        "current_profile": profile,
        "session_context": context,
        "turn_count": context.get("turn_count", 0),
        "user_id": state.get("user_id"),
        "authenticated": state.get("authenticated", False),
        "current_message": state.get("current_message", "")
    }

async def _load_behavioral_context(state: ConversationState, thread_id: str) -> Dict[str, Any]:
    """Load cross-session behavioral context for informed decisions (PRESERVED)"""
    
    user_id = state.get("user_id")
    
    if not user_id:
        logger.info(f"[{thread_id}] No user_id - skipping behavioral context loading")
        return {"available": False}
    
    try:
        # Import here to avoid circular dependencies
        from utils.behavioral_analysis import behavior_analyzer
        
        # Analyze user patterns
        patterns = await behavior_analyzer.analyze_user_patterns(user_id)
        
        if patterns.get("available"):
            logger.info(f"[{thread_id}] Loaded behavioral patterns: {patterns.get('interactions', 0)} interactions")
            return patterns
        else:
            logger.info(f"[{thread_id}] Behavioral analysis not available")
            return {"available": False}
            
    except Exception as e:
        logger.warning(f"[{thread_id}] Failed to load behavioral context: {e}")
        return {"available": False}

def _determine_simplified_strategy(
    context: Dict[str, Any], 
    behavioral_context: Dict[str, Any], 
    thread_id: str
) -> ProfileUpdateStrategy:
    """
    SIMPLIFIED: Determine strategy for suggestions-only approach
    PRESERVED: All behavioral analysis and intent classification
    """
    
    intent = context["intent"]
    extracted = context["extracted_fields"]
    confidence = context["confidence"]
    current_profile = context["current_profile"]
    
    logger.info(f"[{thread_id}] Simplified strategy - Intent: {intent}, Confidence: {confidence:.3f}, Fields: {len(extracted)}")
    
    strategy = ProfileUpdateStrategy(intent, extracted, confidence)
    
    # Get behavioral insights (PRESERVED)
    behavioral_patterns = behavioral_context.get("patterns", {})
    user_type = behavioral_patterns.get("exploration_behavior", {}).get("behavior_type", "unknown")
    
    # SIMPLIFIED LOGIC: All extracted fields become suggestions
    if extracted:
        logger.info(f"[{thread_id}] Creating suggestions for all {len(extracted)} extracted fields")
        strategy.reasoning.append(f"All extracted fields become suggestions: {list(extracted.keys())}")
        
        for field, value in extracted.items():
            # All fields become suggestions - no complex categorization
            strategy.suggestions_to_create[field] = value
            
            # Additionally, search context fields update session for search functionality
            if field in SEARCH_CONTEXT_FIELDS:
                strategy.search_context_updates[field] = value
                
                # Check if this differs from profile for exploration detection
                current_value = current_profile.get(field)
                if current_value and current_value.lower() != str(value).lower():
                    strategy.exploration_detected = True
                    strategy.reasoning.append(f"Exploration: {field} {current_value} → {value}")
                    logger.info(f"[{thread_id}] Exploration detected: {field} {current_value} → {value}")
        
        # Behavioral insight for suggestion presentation
        if user_type == "explorer":
            strategy.reasoning.append("Explorer user - likely to have diverse suggestions")
        elif user_type == "focused":
            strategy.reasoning.append("Focused user - suggestions likely aligned with goals")
        
    else:
        logger.info(f"[{thread_id}] No fields extracted - no suggestions to create")
        strategy.reasoning.append("No extractable fields found")
    
    return strategy

def _create_suggestions_for_all_fields(
    state: ConversationState, 
    strategy: ProfileUpdateStrategy, 
    thread_id: str
) -> ConversationState:
    """
    NEW: Create pending suggestions for all extracted fields
    ENHANCED: Prevent duplicate suggestions for the same field
    """
    
    # Get existing suggestions (preserve across turns)
    pending_suggestions = state.get("pending_profile_suggestions", [])
    
    # Create a set of fields that already have suggestions
    existing_suggestion_fields = set()
    for suggestion in pending_suggestions:
        existing_suggestion_fields.add(suggestion.get('field'))
    
    # Create suggestions for all extracted fields
    suggestions_created = 0
    
    if strategy.suggestions_to_create:
        logger.info(f"[{thread_id}] Creating suggestions for {len(strategy.suggestions_to_create)} fields")
        
        current_profile = state.get("profile", {})
        
        for field, value in strategy.suggestions_to_create.items():
            # ENHANCED: Skip if we already have a suggestion for this field
            if field in existing_suggestion_fields:
                logger.info(f"[{thread_id}] Skipping duplicate suggestion for {field} - already exists")
                continue
                
            current_value = current_profile.get(field)
            
            # Handle array fields (skills, languages, portfolio_links)
            if field in ["skills", "languages", "portfolio_links"] and isinstance(value, list):
                if current_value and isinstance(current_value, list):
                    # Merge arrays for suggestion
                    existing_items = set(current_value)
                    new_items = set(value)
                    suggested_value = list(existing_items | new_items)
                    merge_info = f"Merge existing {len(existing_items)} with new {len(new_items)}"
                else:
                    suggested_value = value
                    merge_info = f"New {field} list with {len(value)} items"
            else:
                suggested_value = value
                merge_info = f"Update {field}"
            
            # Create suggestion with comprehensive metadata
            suggestion = {
                "id": f"{field}_{datetime.now().timestamp()}",
                "field": field,
                "current_value": current_value,
                "suggested_value": suggested_value,
                "suggestion_type": "extracted",  # All are extracted suggestions
                "confidence": strategy.confidence,
                "reasoning": merge_info,
                "intent": strategy.intent,
                "timestamp": datetime.now().isoformat(),
                "requires_approval": True,
                "source": "conversation_extraction"
            }
            
            # Add behavioral context if available
            behavioral_patterns = state.get("conversation_context", {}).get("user_behavior_context", {})
            if behavioral_patterns:
                suggestion["behavioral_context"] = {
                    "user_type": behavioral_patterns.get("behavior_type", "unknown"),
                    "confidence_level": "high" if strategy.confidence >= CONFIDENCE_THRESHOLDS["high_confidence"] else "medium"
                }
            
            pending_suggestions.append(suggestion)
            suggestions_created += 1
            
            logger.info(f"[{thread_id}] Created suggestion: {field} = {suggested_value}")
    
    # Update state with all suggestions
    state["pending_profile_suggestions"] = pending_suggestions
    
    # Update strategy metadata
    state["profile_strategy"] = {
        "name": "simplified_suggestions",
        "intent": strategy.intent,
        "extracted_fields_count": len(strategy.suggestions_to_create),
        "suggestions_created": suggestions_created,
        "search_context_updates": len(strategy.search_context_updates),
        "exploration_detected": strategy.exploration_detected,
        "reasoning": strategy.reasoning,
        "approach": "all_fields_become_suggestions"
    }
    
    logger.info(f"[{thread_id}] Created {suggestions_created} suggestions, {len(pending_suggestions)} total pending")
    
    return state

def _update_search_context(
    state: ConversationState, 
    strategy: ProfileUpdateStrategy, 
    thread_id: str
) -> ConversationState:
    """
    Update session search context for search functionality
    PRESERVED: This is needed for the search engine to work properly
    """
    
    context = state.get("conversation_context", {})
    
    # Apply search context updates to session (needed for search to work)
    if strategy.search_context_updates:
        logger.info(f"[{thread_id}] Updating search context with {len(strategy.search_context_updates)} fields")
        
        if "current_exploration" not in context:
            context["current_exploration"] = {}
        
        context["current_exploration"].update(strategy.search_context_updates)
        context["current_exploration"]["timestamp"] = datetime.now().isoformat()
        context["current_exploration"]["intent"] = strategy.intent
        context["current_exploration"]["confidence"] = strategy.confidence
        
        if strategy.exploration_detected:
            context["current_exploration"]["exploration_type"] = "different_from_profile"
            context["current_exploration"]["reasoning"] = strategy.reasoning
            logger.info(f"[{thread_id}] Marked as exploration different from stable profile")
        
        # Track exploration history (PRESERVED)
        if "exploration_history" not in context:
            context["exploration_history"] = []
        
        context["exploration_history"].append({
            "updates": strategy.search_context_updates,
            "timestamp": datetime.now().isoformat(),
            "intent": strategy.intent,
            "exploration_detected": strategy.exploration_detected
        })
        
        # Keep only recent exploration history
        context["exploration_history"] = context["exploration_history"][-10:]
        
        logger.info(f"[{thread_id}] Updated search context: {list(strategy.search_context_updates.keys())}")
    
    state["conversation_context"] = context
    return state

def _update_exploration_tracking(
    state: ConversationState,
    strategy: ProfileUpdateStrategy,
    behavioral_context: Dict[str, Any],
    thread_id: str
) -> ConversationState:
    """Update exploration tracking for future behavioral analysis (PRESERVED)"""
    
    context = state.get("conversation_context", {})
    
    # Track exploration patterns
    if "exploration_metadata" not in context:
        context["exploration_metadata"] = []
    
    exploration_record = {
        "timestamp": datetime.now().isoformat(),
        "intent": strategy.intent,
        "exploration_detected": strategy.exploration_detected,
        "suggestions_created": len(strategy.suggestions_to_create),
        "search_context_updates": len(strategy.search_context_updates),
        "behavioral_type": behavioral_context.get("patterns", {}).get("exploration_behavior", {}).get("behavior_type"),
        "reasoning": strategy.reasoning,
        "approach": "simplified_suggestions"
    }
    
    context["exploration_metadata"].append(exploration_record)
    
    # Keep only recent exploration metadata
    context["exploration_metadata"] = context["exploration_metadata"][-20:]
    
    state["conversation_context"] = context
    
    logger.info(f"[{thread_id}] Updated exploration tracking")
    
    return state

def _log_profile_management(
    state: ConversationState, 
    strategy: ProfileUpdateStrategy, 
    thread_id: str
):
    """Log comprehensive profile management completion (ENHANCED for simplified approach)"""
    
    profile_strategy = state.get("profile_strategy", {})
    pending_suggestions = state.get("pending_profile_suggestions", [])
    
    logger.info(f"\n{'='*60}")
    logger.info(f"PROFILE MANAGEMENT SUMMARY - SIMPLIFIED SUGGESTIONS MODE")
    logger.info(f"Thread ID: {thread_id}")
    logger.info(f"Intent: {strategy.intent}")
    logger.info(f"Confidence: {strategy.confidence:.3f}")
    logger.info(f"Approach: All extracted fields → pending suggestions")
    logger.info(f"Extracted Fields: {profile_strategy.get('extracted_fields_count', 0)}")
    logger.info(f"Suggestions Created This Turn: {profile_strategy.get('suggestions_created', 0)}")
    logger.info(f"Total Pending Suggestions: {len(pending_suggestions)}")
    logger.info(f"Search Context Updates: {profile_strategy.get('search_context_updates', 0)}")
    logger.info(f"Exploration Detected: {profile_strategy.get('exploration_detected', False)}")
    
    # Log individual suggestions created this turn
    new_suggestions = [s for s in pending_suggestions if s.get('intent') == strategy.intent]
    if new_suggestions:
        logger.info(f"NEW SUGGESTIONS THIS TURN:")
        for i, suggestion in enumerate(new_suggestions[:5]):  # Show first 5
            field = suggestion.get('field', 'unknown')
            suggested_value = suggestion.get('suggested_value', 'unknown')
            if isinstance(suggested_value, list):
                value_preview = f"[{len(suggested_value)} items]"
            else:
                value_preview = str(suggested_value)[:50] + "..." if len(str(suggested_value)) > 50 else str(suggested_value)
            logger.info(f"  {i+1}. {field} → {value_preview}")
    
    reasoning = profile_strategy.get('reasoning', [])
    if reasoning:
        logger.info(f"Key Reasoning:")
        for reason in reasoning[:3]:  # Show first 3 reasons
            logger.info(f"  - {reason}")
    
    # Log session context updates
    current_exploration = state.get("conversation_context", {}).get("current_exploration", {})
    if current_exploration:
        exploration_fields = [k for k in current_exploration.keys() if k not in ["timestamp", "intent", "confidence"]]
        if exploration_fields:
            logger.info(f"Search Context Updated: {exploration_fields}")
    
    logger.info(f"{'='*60}\n")