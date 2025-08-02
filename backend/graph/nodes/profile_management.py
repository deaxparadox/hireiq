# backend/graph/nodes/profile_management.py
"""
Profile Management Node - Core Logic for Intent-Based Profile Updates
Implements sophisticated profile management with confirmation workflows
"""

from graph.state import ConversationState
from core.metrics import track_node_execution
from middleware.error_handler import get_error_handler
from typing import Dict, Any, List, Optional
import logging
from datetime import datetime

logger = logging.getLogger(__name__)
error_handler = get_error_handler("profile_management")

# Intent categorization for profile management
STABLE_PROFILE_INTENTS = {"share_info", "greeting"}
EXPLORATORY_INTENTS = {"search_companies", "refine_search", "get_more_results", "explore_company"}
CONFIRMATION_REQUIRED_INTENTS = {"ask_question"}

# Profile field stability mapping
STABLE_FIELDS = {
    "name", "current_role", "career_goal", "years_experience", 
    "skills", "education", "company", "work_preferences"
}
CONTEXTUAL_FIELDS = {
    "target_industry", "location", "target_company_type", "specific_company"
}

# Confidence thresholds for updates
CONFIDENCE_THRESHOLDS = {
    "stable_field_update": 0.8,
    "exploratory_confirmation": 0.7,
    "high_confidence": 0.9
}

class ProfileUpdateStrategy:
    """Strategy for profile updates based on intent and context"""
    
    def __init__(self, intent: str, extracted_fields: Dict, confidence: float):
        self.intent = intent
        self.extracted_fields = extracted_fields
        self.confidence = confidence
        self.stable_updates = {}
        self.contextual_updates = {}
        self.confirmations_needed = []
        self.exploration_detected = False
        self.reasoning = []

@track_node_execution("profile_management")
async def manage_user_profile(state: ConversationState) -> ConversationState:
    """
    Enhanced profile management with intent-based updates and confirmation logic
    
    Features:
    - Intent-driven field separation (stable vs contextual)
    - Exploration detection and confirmation workflows
    - Multi-faceted profile management
    - Cross-session behavioral consistency
    - Comprehensive audit trail
    """
    thread_id = state.get("thread_id", "unknown")
    
    logger.info(f"\n{'='*80}")
    logger.info(f"PROFILE MANAGEMENT NODE")
    logger.info(f"Thread ID: {thread_id}")
    logger.info(f"{'='*80}")
    
    try:
        # Gather profile management context
        management_context = _gather_profile_context(state)
        
        # Load cross-session behavioral data if available
        behavioral_context = await _load_behavioral_context(state, thread_id)
        
        # Determine profile update strategy
        update_strategy = _determine_profile_strategy(
            management_context, behavioral_context, thread_id
        )
        
        # Execute profile updates based on strategy
        updated_state = _execute_profile_updates(state, update_strategy, thread_id)
        
        # Handle confirmation requirements
        confirmation_state = _handle_profile_confirmations(
            updated_state, update_strategy, thread_id
        )
        
        # Update exploration tracking
        exploration_state = _update_exploration_tracking(
            confirmation_state, update_strategy, behavioral_context, thread_id
        )
        
        # Log profile management completion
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
    """Gather comprehensive context for profile management decisions"""
    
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
    """Load cross-session behavioral context for informed decisions"""
    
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

def _determine_profile_strategy(
    context: Dict[str, Any], 
    behavioral_context: Dict[str, Any], 
    thread_id: str
) -> ProfileUpdateStrategy:
    """Determine the appropriate profile update strategy with behavioral insights"""
    
    intent = context["intent"]
    extracted = context["extracted_fields"]
    confidence = context["confidence"]
    current_profile = context["current_profile"]
    
    logger.info(f"[{thread_id}] Determining profile strategy - Intent: {intent}, Confidence: {confidence:.3f}")
    
    strategy = ProfileUpdateStrategy(intent, extracted, confidence)
    
    # Get behavioral insights
    behavioral_patterns = behavioral_context.get("patterns", {})
    user_type = behavioral_patterns.get("exploration_behavior", {}).get("behavior_type", "unknown")
    
    if intent in STABLE_PROFILE_INTENTS:
        # STABLE PROFILE UPDATES - Direct profile sharing
        logger.info(f"[{thread_id}] STABLE PROFILE UPDATE - High confidence profile sharing")
        strategy.reasoning.append("Direct profile sharing intent")
        
        for field, value in extracted.items():
            if field in STABLE_FIELDS and value:
                strategy.stable_updates[field] = value
                logger.info(f"[{thread_id}] Stable update: {field} = {value}")
        
        # Contextual fields go to session context even for share_info
        for field, value in extracted.items():
            if field in CONTEXTUAL_FIELDS and value:
                strategy.contextual_updates[field] = value
                logger.info(f"[{thread_id}] Contextual update: {field} = {value}")
    
    elif intent in EXPLORATORY_INTENTS:
        # EXPLORATORY UPDATES - Session-only with exploration detection
        logger.info(f"[{thread_id}] EXPLORATORY UPDATE - Session context with exploration detection")
        strategy.reasoning.append("Exploratory search intent")
        
        for field, value in extracted.items():
            if field in CONTEXTUAL_FIELDS and value:
                # Check if this differs from stable profile
                current_value = current_profile.get(field)
                
                if current_value and current_value.lower() != value.lower():
                    strategy.exploration_detected = True
                    strategy.reasoning.append(f"Exploration: {field} {current_value} → {value}")
                    logger.info(f"[{thread_id}] Exploration detected: {field} {current_value} → {value}")
                
                strategy.contextual_updates[field] = value
        
        # Handle stable fields with behavioral context
        for field, value in extracted.items():
            if field in STABLE_FIELDS and value and confidence >= CONFIDENCE_THRESHOLDS["stable_field_update"]:
                current_value = current_profile.get(field)
                
                # Use behavioral insights to make smarter decisions
                if _should_confirm_stable_update(
                    field, value, current_value, user_type, behavioral_patterns, thread_id
                ):
                    strategy.confirmations_needed.append({
                        "field": field,
                        "new_value": value,
                        "current_value": current_value,
                        "reason": "extracted_from_exploratory_intent",
                        "confidence": confidence,
                        "user_type": user_type
                    })
                    logger.info(f"[{thread_id}] Confirmation needed: {field} = {value}")
                else:
                    # High confidence or consistent with behavioral patterns
                    strategy.stable_updates[field] = value
                    strategy.reasoning.append(f"Auto-approved: {field} (confidence: {confidence:.2f})")
                    logger.info(f"[{thread_id}] Auto-approved stable update: {field} = {value}")
    
    else:
        # OTHER INTENTS - Cautious updates
        logger.info(f"[{thread_id}] CAUTIOUS UPDATE - Lower confidence handling")
        strategy.reasoning.append("Cautious intent-based update")
        
        for field, value in extracted.items():
            if field in CONTEXTUAL_FIELDS:
                strategy.contextual_updates[field] = value
            elif field in STABLE_FIELDS and confidence >= CONFIDENCE_THRESHOLDS["high_confidence"]:
                strategy.stable_updates[field] = value
                strategy.reasoning.append(f"High confidence update: {field}")
    
    return strategy

def _should_confirm_stable_update(
    field: str, 
    new_value: str, 
    current_value: Optional[str], 
    user_type: str, 
    behavioral_patterns: Dict, 
    thread_id: str
) -> bool:
    """Determine if a stable field update requires confirmation using behavioral insights"""
    
    # Always confirm if no current value and it's a major field
    if not current_value and field in ["current_role", "career_goal"]:
        logger.info(f"[{thread_id}] Confirmation required: New {field}")
        return True
    
    # Don't confirm skills updates (they merge)
    if field == "skills":
        return False
    
    # Use behavioral patterns to make smarter decisions
    if user_type == "explorer":
        # Explorers tend to search widely - be more cautious
        logger.info(f"[{thread_id}] Explorer user type - confirming {field} update")
        return True
    
    elif user_type == "focused":
        # Focused users are more deliberate - trust more
        primary_interest = behavioral_patterns.get("industry_interests", {}).get("primary_interest")
        if primary_interest and field == "target_industry":
            # Check if new value aligns with historical pattern
            if new_value.lower() in primary_interest.lower() or primary_interest.lower() in new_value.lower():
                logger.info(f"[{thread_id}] Focused user, consistent industry - auto-approving")
                return False
    
    # Default to confirmation for significant changes
    return True

def _execute_profile_updates(
    state: ConversationState, 
    strategy: ProfileUpdateStrategy, 
    thread_id: str
) -> ConversationState:
    """Execute profile updates based on strategy"""
    
    profile = state.get("profile", {}).copy()
    context = state.get("conversation_context", {})
    
    # Apply stable profile updates
    if strategy.stable_updates:
        logger.info(f"[{thread_id}] Applying {len(strategy.stable_updates)} stable updates")
        
        for field, value in strategy.stable_updates.items():
            if field == "skills":
                # Merge skills lists
                existing_skills = set(profile.get("skills", []))
                new_skills = set(value if isinstance(value, list) else [value])
                profile["skills"] = list(existing_skills | new_skills)
                logger.info(f"[{thread_id}] Merged skills: {profile['skills']}")
            else:
                profile[field] = value
                logger.info(f"[{thread_id}] Updated profile.{field} = {value}")
    
    # Apply contextual updates to session
    if strategy.contextual_updates:
        logger.info(f"[{thread_id}] Applying {len(strategy.contextual_updates)} contextual updates")
        
        if "current_exploration" not in context:
            context["current_exploration"] = {}
        
        context["current_exploration"].update(strategy.contextual_updates)
        context["current_exploration"]["timestamp"] = datetime.now().isoformat()
        context["current_exploration"]["intent"] = strategy.intent
        context["current_exploration"]["confidence"] = strategy.confidence
        
        if strategy.exploration_detected:
            context["current_exploration"]["exploration_type"] = "different_from_profile"
            context["current_exploration"]["reasoning"] = strategy.reasoning
            logger.info(f"[{thread_id}] Marked as exploration different from stable profile")
        
        # Track exploration history
        if "exploration_history" not in context:
            context["exploration_history"] = []
        
        context["exploration_history"].append({
            "updates": strategy.contextual_updates,
            "timestamp": datetime.now().isoformat(),
            "intent": strategy.intent,
            "exploration_detected": strategy.exploration_detected
        })
        
        # Keep only recent exploration history
        context["exploration_history"] = context["exploration_history"][-10:]
    
    # Store pending confirmations
    if strategy.confirmations_needed:
        if "pending_confirmations" not in context:
            context["pending_confirmations"] = []
        
        context["pending_confirmations"].extend(strategy.confirmations_needed)
        logger.info(f"[{thread_id}] Added {len(strategy.confirmations_needed)} pending confirmations")
    
    # Update state
    state["profile"] = profile
    state["conversation_context"] = context
    state["profile_strategy"] = {
        "intent": strategy.intent,
        "stable_updates_count": len(strategy.stable_updates),
        "contextual_updates_count": len(strategy.contextual_updates),
        "confirmations_count": len(strategy.confirmations_needed),
        "exploration_detected": strategy.exploration_detected,
        "reasoning": strategy.reasoning
    }
    
    return state

def _handle_profile_confirmations(
    state: ConversationState, 
    strategy: ProfileUpdateStrategy, 
    thread_id: str
) -> ConversationState:
    """Handle profile confirmation requirements"""
    
    context = state.get("conversation_context", {})
    pending_confirmations = context.get("pending_confirmations", [])
    
    if pending_confirmations:
        logger.info(f"[{thread_id}] Processing {len(pending_confirmations)} pending confirmations")
        
        # Set flag for response generation to include confirmation
        state["profile_confirmation_needed"] = True
        state["pending_profile_changes"] = pending_confirmations[:3]  # Limit to 3 for UI
        
        # Add confirmation context for response generation
        state["confirmation_context"] = {
            "exploration_detected": strategy.exploration_detected,
            "user_behavior_context": context.get("user_behavior_context", {}),
            "confirmation_reason": "smart_profile_management"
        }
        
        logger.info(f"[{thread_id}] Marked for profile confirmation in response")
    
    return state

def _update_exploration_tracking(
    state: ConversationState,
    strategy: ProfileUpdateStrategy,
    behavioral_context: Dict[str, Any],
    thread_id: str
) -> ConversationState:
    """Update exploration tracking for future behavioral analysis"""
    
    context = state.get("conversation_context", {})
    
    # Track exploration patterns
    if "exploration_metadata" not in context:
        context["exploration_metadata"] = []
    
    exploration_record = {
        "timestamp": datetime.now().isoformat(),
        "intent": strategy.intent,
        "exploration_detected": strategy.exploration_detected,
        "stable_updates": len(strategy.stable_updates),
        "contextual_updates": len(strategy.contextual_updates),
        "confirmations_needed": len(strategy.confirmations_needed),
        "behavioral_type": behavioral_context.get("patterns", {}).get("exploration_behavior", {}).get("behavior_type"),
        "reasoning": strategy.reasoning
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
    """Log comprehensive profile management completion"""
    
    profile_strategy = state.get("profile_strategy", {})
    
    logger.info(f"\n{'='*60}")
    logger.info(f"PROFILE MANAGEMENT SUMMARY")
    logger.info(f"Thread ID: {thread_id}")
    logger.info(f"Intent: {strategy.intent}")
    logger.info(f"Confidence: {strategy.confidence:.3f}")
    logger.info(f"Stable Updates: {profile_strategy.get('stable_updates_count', 0)}")
    logger.info(f"Contextual Updates: {profile_strategy.get('contextual_updates_count', 0)}")
    logger.info(f"Confirmations Needed: {profile_strategy.get('confirmations_count', 0)}")
    logger.info(f"Exploration Detected: {profile_strategy.get('exploration_detected', False)}")
    
    reasoning = profile_strategy.get('reasoning', [])
    if reasoning:
        logger.info(f"Reasoning: {'; '.join(reasoning)}")
    
    # Log profile changes
    profile = state.get("profile", {})
    if profile:
        logger.info(f"Current Profile Fields: {list(profile.keys())}")
    
    # Log session context
    current_exploration = state.get("conversation_context", {}).get("current_exploration", {})
    if current_exploration:
        exploration_fields = [k for k in current_exploration.keys() if k not in ["timestamp", "intent", "confidence"]]
        logger.info(f"Current Exploration: {exploration_fields}")
    
    logger.info(f"{'='*60}\n")