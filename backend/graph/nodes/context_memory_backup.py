# backend/graph/nodes/context_memory.py
"""
Enhanced context management with intelligent state tracking and context pollution prevention
Implements sophisticated memory management with full observability
"""

from graph.state import ConversationState, ConversationPhase
from core.metrics import metrics_collector, track_node_execution
from middleware.error_handler import get_error_handler
from utils.state_validation import validate_state, StateCorruptionError
from typing import Dict, Any, List, Optional, Set
import logging
import json
from datetime import datetime, timedelta
from copy import deepcopy

# Configure detailed logging
logger = logging.getLogger(__name__)
error_handler = get_error_handler("context_memory")

# Context management configuration
CONTEXT_RETENTION_POLICIES = {
    "search_context": {
        "max_age_turns": 10,
        "max_history_size": 5,
        "auto_cleanup": True
    },
    "user_profile": {
        "persistent": True,
        "merge_strategy": "accumulative",
        "validation": True
    },
    "conversation_flow": {
        "max_turn_history": 20,
        "phase_transition_tracking": True,
        "anomaly_detection": True
    }
}

# Profile field priorities for conflict resolution
PROFILE_FIELD_PRIORITIES = {
    "name": 10,
    "current_role": 9,
    "career_goal": 9,
    "years_experience": 8,
    "skills": 7,
    "location": 6,
    "work_preferences": 5,
    "company": 4,
    "education": 3
}

@track_node_execution("context_memory")
async def update_context_memory(state: ConversationState) -> ConversationState:
    """
    Enhanced context memory management with intelligent state tracking
    
    Features:
    - Intent-based context separation
    - Intelligent search context management
    - Profile accumulation with conflict resolution
    - Conversation flow tracking
    - Context pollution prevention
    - Memory optimization
    - Comprehensive audit trail
    """
    thread_id = state.get("thread_id", "unknown")

    # DEBUG: Check if we're being called
    print(f"🔍 CONTEXT MEMORY DEBUG: Called for thread {thread_id}")
    print(f"🔍 Current state keys: {list(state.keys())}")
    
    
    logger.info(f"\n{'='*80}")
    logger.info(f"CONTEXT MEMORY NODE - INTELLIGENT STATE MANAGEMENT")
    logger.info(f"Thread ID: {thread_id}")
    logger.info(f"{'='*80}")
    
    memory_start_time = datetime.now()
    
    try:
        # STRUCTURAL FIX: Validate state before context updates
        is_valid_before, issues_before = validate_state(state, "context_memory_before", thread_id)
        if not is_valid_before:
            logger.warning(f"[{thread_id}] State validation issues before context memory: {issues_before}")
        
        # Initialize context if needed
        if not state.get("conversation_context"):
            state["conversation_context"] = _initialize_conversation_context()

        context = state["conversation_context"]
        
        # 🔧 CRITICAL FIX: Ensure context migration for existing contexts
        context = _ensure_context_migration(context, thread_id)
        
        # Gather memory update inputs
        memory_inputs = _gather_memory_inputs(state)
        
        # Log memory inputs
        _log_memory_inputs(memory_inputs, thread_id)
        
        # Update conversation metadata
        context = _update_conversation_metadata(context, memory_inputs, thread_id)
        
        # Update conversation phase
        new_phase = _determine_conversation_phase(state, context, thread_id)
        context["conversation_phase"] = _serialize_conversation_phase(new_phase)
        
        # Handle search context based on intent
        context = await _manage_search_context(context, memory_inputs, thread_id)
        
        # Update user profile with conflict resolution
        profile = await _update_user_profile(
            state.get("profile", {}), memory_inputs, context, thread_id
        )
        
        # Update dimensions with additive merging
        # Get existing persistent dimensions from conversation context
        existing_dimensions = context.get("persistent_dimensions", {})
        dimensions = _update_dimensions(
            existing_dimensions, memory_inputs, context, thread_id
        )
        
        # Track conversation flow and detect anomalies
        context = _track_conversation_flow(context, memory_inputs, thread_id)
        
        # Optimize and cleanup context
        context = _optimize_context_memory(context, thread_id)
        
        # Calculate memory statistics
        memory_stats = _calculate_memory_statistics(context, profile, thread_id)
        
        # Save persistent dimensions back to context
        context["persistent_dimensions"] = dimensions
        
        # Update state
        state["conversation_context"] = context
        state["profile"] = profile
        state["dimensions"] = dimensions
        state["memory_metadata"] = {
            "processing_time": (datetime.now() - memory_start_time).total_seconds(),
            "context_size": len(json.dumps(context)),
            "profile_size": len(json.dumps(profile)),
            "statistics": memory_stats,
            "phase_transition": memory_inputs.get("phase_changed", False),
            "search_context_updated": memory_inputs.get("search_updated", False)
        }
        
        # Log memory update completion
        _log_memory_completion(context, profile, memory_stats, thread_id)
        
        # STRUCTURAL FIX: Validate state after context updates
        is_valid_after, issues_after = validate_state(state, "context_memory_after", thread_id)
        if not is_valid_after:
            logger.error(f"[{thread_id}] CRITICAL: State corruption detected after context memory updates!")
            for issue in issues_after:
                logger.error(f"[{thread_id}] State corruption issue: {issue}")
            
            # Log corruption details for debugging
            corruption_details = {
                "issues_before": issues_before,
                "issues_after": issues_after,
                "context_keys": list(context.keys()),
                "current_search": context.get("current_search"),
                "force_fresh_search": context.get("force_fresh_search"),
                "extracted_fields": state.get("extracted_fields"),
                "normalized_fields": state.get("normalized_fields")
            }
            logger.error(f"[{thread_id}] Corruption details: {json.dumps(corruption_details, indent=2)}")
        
        return state
        
    except Exception as e:
        error_id = error_handler.capture_error(
            e, 
            thread_id=thread_id,
            context={"stage": "context_memory"}
        )
        
        logger.error(f"[{thread_id}] Context memory error: {error_id}")
        
        # Minimal state update to prevent total failure
        context = state.get("conversation_context")
        if context is None:
            context = _initialize_conversation_context()
            state["conversation_context"] = context
        
        return state

def _ensure_context_migration(context: Dict[str, Any], thread_id: str) -> Dict[str, Any]:
    """
    🔧 CRITICAL FIX: Ensure context has all required keys for backward compatibility
    This handles contexts created before user_engagement and other keys were added
    """
    migration_applied = []
    
    # Ensure user_engagement exists (the main fix for KeyError)
    if "user_engagement" not in context:
        context["user_engagement"] = {
            "questions_asked": 0,
            "searches_performed": 0,
            "companies_explored": 0,
            "profile_fields_shared": 0
        }
        migration_applied.append("user_engagement")
    
    # Ensure other critical keys exist
    required_keys = {
        "turn_count": 0,
        "conversation_start": datetime.now().isoformat(),
        "last_update": datetime.now().isoformat(),
        "search_history": [],
        "current_search": None,
        "shown_companies": [],
        "shown_company_names": set(),
        "search_context_age": 0,
        "conversation_phase": ConversationPhase.GREETING,
        "phase_history": [],
        "intent_sequence": [],
        "routing_decisions": [],
        "memory_version": "1.0",
        "last_cleanup": datetime.now().isoformat(),
        "context_warnings": []
    }
    
    for key, default_value in required_keys.items():
        if key not in context:
            context[key] = default_value
            migration_applied.append(key)
    
    if migration_applied:
        logger.info(f"[{thread_id}] Context migration applied for keys: {migration_applied}")
        print(f"🔧 Context migration applied: {migration_applied}")
    
    return context

def _initialize_conversation_context() -> Dict[str, Any]:
    """Initialize a new conversation context with proper structure"""
    
    return {
        # Basic metadata
        "turn_count": 0,
        "conversation_start": datetime.now().isoformat(),
        "last_update": datetime.now().isoformat(),
        
        # Search management
        "search_history": [],
        "current_search": None,
        "shown_companies": [],
        "shown_company_names": set(),
        "search_context_age": 0,
        
        # Conversation flow
        "conversation_phase": ConversationPhase.GREETING,
        "phase_history": [],
        "intent_sequence": [],
        "routing_decisions": [],
        
        # User interaction tracking
        "user_engagement": {
            "questions_asked": 0,
            "searches_performed": 0,
            "companies_explored": 0,
            "profile_fields_shared": 0
        },
        
        # Memory optimization
        "memory_version": "1.0",
        "last_cleanup": datetime.now().isoformat(),
        "context_warnings": []
    }


def _gather_memory_inputs(state: ConversationState) -> Dict[str, Any]:
    """Gather all inputs needed for memory update - with None safety"""
    
    # Safely get state components with defaults
    extracted = state.get("extracted_fields") or {}
    normalized = state.get("normalized_fields") or {}
    metadata = state.get("extraction_metadata") or {}
    query_results = state.get("query_results") or {}
    
    return {
        # Current turn information
        "current_message": state.get("current_message") or "",
        "intent": metadata.get("intent") or "unclear",
        "confidence": metadata.get("confidence") or 0.0,
        "extraction_success": metadata.get("success") or False,
        
        # Extracted information
        "extracted_fields": extracted,
        "normalized_fields": normalized,
        
        # NEW: Dimension information
        "new_dimensions": state.get("dimensions") or {},  # Dimensions from current extraction
        
        # Search results
        "search_performed": bool(query_results.get("companies")),
        "search_results": query_results.get("companies") or [],
        "search_success": query_results.get("success") or False,
        "search_params": query_results.get("search_params") or {},
        
        # System state
        "timestamp": datetime.now().isoformat(),
        "thread_id": state.get("thread_id") or "unknown"
    }

def _serialize_conversation_phase(phase):
    """Convert ConversationPhase to JSON-serializable format"""
    if hasattr(phase, 'value'):
        return phase.value
    return str(phase)

def _update_conversation_metadata(context: Dict[str, Any], inputs: Dict[str, Any], thread_id: str) -> Dict[str, Any]:
    """Update basic conversation metadata"""
    # Increment turn count
    if context is None:
        context = {}
    context["turn_count"] = context.get("turn_count", 0) + 1
    context["last_update"] = inputs["timestamp"]
    
    # Track intent sequence
    intent = inputs["intent"]
    current_message = inputs.get("current_message", "")
    
    # ✅ DEBUG: Log intent to understand flow
    logger.info(f"[{thread_id}] 🔍 CONTEXT MEMORY - Intent: '{intent}', Message: '{current_message[:50]}'...")
    
    intent_sequence = context.get("intent_sequence", [])
    intent_sequence.append({
        "intent": intent,
        "turn": context["turn_count"],
        "confidence": inputs["confidence"],
        "timestamp": inputs["timestamp"]
    })
    
    # Keep only recent intents
    context["intent_sequence"] = intent_sequence[-10:]

    return context


def _determine_conversation_phase(state: ConversationState, context: Dict[str, Any], thread_id: str) -> ConversationPhase:
    """Intelligently determine current conversation phase"""
    
    current_phase = context.get("conversation_phase", ConversationPhase.GREETING)
    turn_count = context["turn_count"]
    intent = state.get("extraction_metadata", {}).get("intent", "unclear")
    has_profile = len(state.get("profile", {})) > 0
    has_searched = len(context.get("search_history", [])) > 0
    shown_companies = len(context.get("shown_companies", []))
    
    # Phase determination logic
    new_phase = current_phase
    
    if turn_count <= 1:
        new_phase = ConversationPhase.GREETING
    
    elif intent == "share_info" and not has_profile:
        new_phase = ConversationPhase.GATHERING_INFO
    
    elif intent in ["search_companies", "get_more_results", "refine_search"]:
        if shown_companies > 0:
            new_phase = ConversationPhase.EXPLORING_DETAILS
        else:
            new_phase = ConversationPhase.SEARCHING
    
    elif intent == "explore_company" and shown_companies > 0:
        new_phase = ConversationPhase.EXPLORING_DETAILS
    
    elif has_searched and shown_companies > 0:
        new_phase = ConversationPhase.EXPLORING_DETAILS
    
    elif intent == "ask_question" and has_searched:
        new_phase = ConversationPhase.FOLLOW_UP
    
    # Track phase transitions
    if new_phase != current_phase:
        phase_history = context.get("phase_history", [])
        phase_history.append({
            "from_phase": current_phase.value if hasattr(current_phase, 'value') else str(current_phase),
            "to_phase": new_phase.value if hasattr(new_phase, 'value') else str(new_phase),
            "turn": turn_count,
            "trigger_intent": intent,
            "timestamp": datetime.now().isoformat()
        })
        context["phase_history"] = phase_history[-5:]  # Keep recent transitions
        
        logger.info(f"[{thread_id}] Phase transition: {current_phase} → {new_phase} (triggered by {intent})")
    
    return new_phase

# Fix in backend/graph/nodes/context_memory.py
# Update the _manage_search_context function:

async def _manage_search_context(context: Dict[str, Any], inputs: Dict[str, Any], thread_id: str) -> Dict[str, Any]:
    """Intelligently manage search context to prevent pollution"""
    
    intent = inputs["intent"]
    extracted = inputs["extracted_fields"]
    normalized = inputs["normalized_fields"]
    search_performed = inputs["search_performed"]
    search_results = inputs["search_results"]
    current_message = inputs.get("current_message", "").lower()

    # DEBUG: Check what we're working with
    print(f"🔍 SEARCH CONTEXT DEBUG:")
    print(f"   Intent: {intent}")
    print(f"   Extracted: {extracted}")
    print(f"   Normalized: {normalized}")
    print(f"   Current context keys: {list(context.keys()) if context else 'None'}")
    
    logger.debug(f"[{thread_id}] Managing search context for intent: {intent}")
    
    # NEW: Handle "new search" intent specifically
    if intent == "new_search" or any(phrase in current_message for phrase in ["new search", "start over", "fresh search", "different search"]):
        # CLEAR ALL PREVIOUS SEARCH CONTEXT
        logger.info(f"[{thread_id}] NEW SEARCH REQUEST - Clearing all previous search context")
        
        print(f"🔍 Clearing previous search context for new search...")
        
        # Clear current search and reset state
        context["current_search"] = None
        context["shown_companies"] = []
        context["shown_company_names"] = set()
        context["search_context_age"] = 0
        
        # Add to search history for tracking but mark as cleared
        search_history = context.get("search_history", [])
        search_history.append({
            "search_context": {"cleared": True, "reason": "new_search_requested"},
            "timestamp": inputs["timestamp"],
            "turn": context["turn_count"],
            "results_count": 0
        })
        context["search_history"] = search_history[-CONTEXT_RETENTION_POLICIES["search_context"]["max_history_size"]:]
        
        print(f"🔍 Search context cleared for new search")
        
    elif intent == "search_companies":
        # CHECK FOR CLARIFICATION RESPONSE - If user is responding to previous clarification, treat as refinement
        previous_search = context.get("current_search", {})
        last_routing_decision = context.get("last_routing_decision", {})
        
        # ENHANCED CONTEXT PRESERVATION: Detect both clarification responses AND search refinements
        debug_info = f"""
🔍 REFINEMENT DEBUG - Thread: {thread_id}
🔍 previous_search: {previous_search}
🔍 last_routing_decision: {last_routing_decision}  
🔍 extracted: {extracted}
🔍 len(extracted): {len(extracted)}
🔍 extracted.get('target_industry'): {extracted.get('target_industry')}
"""
        print(debug_info)
        logger.info(debug_info)
        
        # CRITICAL FIX: Detect refinement vs new search
        is_search_refinement = _is_context_refinement(
            current_message, previous_search, extracted, normalized, intent, thread_id
        )
        
        if is_search_refinement:
            # SEARCH REFINEMENT - Merge with existing context
            logger.info(f"[{thread_id}] SEARCH REFINEMENT DETECTED - Merging with existing search context")
            logger.info(f"[{thread_id}] Previous search context: {previous_search}")
            logger.info(f"[{thread_id}] New criteria from user: {extracted}")
            
            # Merge with existing search using preservation rules
            merged_search = _merge_search_criteria_with_preservation(
                previous_search, normalized, extracted, current_message, thread_id
            )
            context["current_search"] = merged_search
            
            logger.info(f"[{thread_id}] ✅ Merged search context: {merged_search}")
            
            # Reset shown companies for refined search
            context["shown_companies"] = []
            context["shown_company_names"] = set()
            context["search_context_age"] = 0
            
        else:
            # NEW SEARCH - Check if this is a context change
            logger.info(f"[{thread_id}] NEW SEARCH - Analyzing search context")
            
            context_changed = _detect_search_context_change(previous_search, normalized, extracted, thread_id)
            
            # Set force_fresh_search flag when context changes
            if context_changed:
                context["force_fresh_search"] = True
                logger.info(f"[{thread_id}] CONTEXT CHANGE DETECTED - Setting force_fresh_search=True")
            else:
                context["force_fresh_search"] = False
            
            search_context = _create_search_context(normalized, extracted, previous_search)
            force_context_change = False
            if message_industry_keywords and previous_industry:
                # Check if the message contains industry terms that are different from previous search
                # FIXED: Handle case where previous_industry might be a list
                if isinstance(previous_industry, list):
                    previous_industry_str = " ".join(str(item) for item in previous_industry)
                else:
                    previous_industry_str = str(previous_industry)
                prev_keywords = set(previous_industry_str.lower().replace(" and ", " ").replace(" & ", " ").split())
                msg_keywords = set(message_industry_keywords)
                
                # If message has specific industry terms that don't overlap with previous, force change
                if msg_keywords and not (msg_keywords & prev_keywords):
                    force_context_change = True
                    logger.info(f"[{thread_id}] 🚨 FORCED CONTEXT CHANGE: Message '{current_message}' indicates different industry")
                    logger.info(f"[{thread_id}] Previous industry keywords: {prev_keywords}")
                    logger.info(f"[{thread_id}] Message industry keywords: {msg_keywords}")
            
            # Use state-based context change detection
            context_changed = _detect_search_context_change(previous_search, normalized, extracted, thread_id)
            
            # DIAGNOSTIC LOGGING: Track where context is lost
            logger.error(f"🔍 CONTEXT DEBUG:")
            logger.error(f"  Previous search: {previous_search}")
            logger.error(f"  New extracted: {extracted}")
            logger.error(f"  Context changed: {context_changed}")
            logger.error(f"  Is refinement: {is_search_refinement}")
            
            # Override context change if we detected semantic change
            if force_context_change:
                context_changed = True
            
            # STRUCTURAL FIX: Set force_fresh_search flag when context changes are detected
            if context_changed:
                context["force_fresh_search"] = True
                logger.info(f"🚨 CONTEXT CHANGE DETECTED [{thread_id}]: Setting force_fresh_search=True")
            else:
                # Ensure flag is cleared when no context change
                context["force_fresh_search"] = False
            
            print(f"🔍 Creating new search context...")
            # ✅ FIX: Use smart preservation for better context management
            if context_changed:
                search_context = _create_search_context_with_smart_preservation(normalized, extracted, previous_search, thread_id)
            else:
                search_context = _create_search_context(normalized, extracted, previous_search)
            print(f"🔍 Created search_context: {search_context}")
            logger.error(f"  Final search context: {search_context}")
            
            # Add to search history
            search_history = context.get("search_history", [])
            search_history.append({
                "search_context": search_context.copy(),
                "timestamp": inputs["timestamp"],
                "turn": context["turn_count"],
                "results_count": len(search_results) if search_performed else 0,
                "context_change": context_changed,
                "forced_change": force_context_change
            })
            print(f"🔍 Search history length: {len(search_history)}")
            
            # Keep only recent search history
            context["search_history"] = search_history[-CONTEXT_RETENTION_POLICIES["search_context"]["max_history_size"]:]
            context["current_search"] = search_context
            print(f"🔍 Set current_search: {context['current_search']}")
            
            # PROPER FIX: Reset shown companies if context changed
            if context_changed:
                logger.info(f"[{thread_id}] Context change detected - Resetting shown companies")
                print(f"🔍 Resetting shown companies due to context change")
                context["shown_companies"] = []
                context["shown_company_names"] = set()
            else:
                logger.info(f"[{thread_id}] Same search context - Preserving shown companies")
                print(f"🔍 Same search context - Preserving {len(context.get('shown_companies', []))} shown companies")
            
            context["search_context_age"] = 0
        
    elif intent == "get_more_results":
        # CONTINUATION - Keep existing search context
        logger.info(f"[{thread_id}] CONTINUATION - Preserving search context")
        
        if not context.get("current_search"):
            logger.warning(f"[{thread_id}] No current search for continuation - creating fallback")
            context["current_search"] = _create_fallback_search_context()
        
        # Age the search context
        context["search_context_age"] = context.get("search_context_age", 0) + 1
        
    elif intent == "refine_search":
        # REFINEMENT - Merge new criteria with existing
        logger.info(f"[{thread_id}] REFINEMENT - Merging search criteria")
        
        current_search = context.get("current_search", {})
        if current_search:
            # Merge with existing search
            merged_search = _merge_search_criteria_with_preservation(current_search, normalized, extracted, current_message, thread_id)
            context["current_search"] = merged_search
            
            # Reset shown companies for refined search
            context["shown_companies"] = []
            context["shown_company_names"] = set()
            context["search_context_age"] = 0
        else:
            # No existing search - treat as new (no previous context to merge)
            context["current_search"] = _create_search_context(normalized, extracted)
    
    elif intent == "explore_company":
        # COMPANY EXPLORATION - Don't change search context
        logger.debug(f"[{thread_id}] COMPANY EXPLORATION - Preserving search context")
        
    elif intent == "share_info":
        # CRITICAL FIX: EXPLICIT HANDLING FOR share_info INTENT
        logger.info(f"[{thread_id}] SHARE_INFO INTENT - Checking for company search context")
        
        # Check if share_info contains company search criteria
        has_company_search_criteria = (
            extracted.get("target_industry") or 
            extracted.get("location") or 
            extracted.get("target_company_type") or
            extracted.get("company_type") or
            extracted.get("skills") or
            normalized.get("target_industry") or
            normalized.get("location") or
            normalized.get("target_company_type") or
            normalized.get("company_type") or
            normalized.get("skills")
        )
        
        if has_company_search_criteria:
            # share_info contains search criteria - create search context
            logger.info(f"[{thread_id}] share_info contains company search criteria - creating search context")
            
            # Check for context change and detect if force fresh search is needed
            previous_search = context.get("current_search", {})
            context_changed = _detect_search_context_change(previous_search, normalized, extracted, thread_id)
            
            # ✅ ENHANCED: For share_info intent, always allow context change (no refinement logic)
            if context_changed:
                context["force_fresh_search"] = True
                logger.info(f"🚨 CONTEXT CHANGE DETECTED [{thread_id}]: Setting force_fresh_search=True")
            else:
                # Ensure flag is cleared when no context change
                context["force_fresh_search"] = False
            
            # Create new search context
            search_context = _create_search_context(normalized, extracted, previous_search)
            
            # Add to search history
            search_history = context.get("search_history", [])
            search_history.append({
                "search_context": search_context.copy(),
                "timestamp": inputs["timestamp"],
                "turn": context["turn_count"],
                "results_count": 0,  # No search performed yet
                "context_change": context_changed,
                "intent": "share_info_with_search"
            })
            
            context["search_history"] = search_history[-CONTEXT_RETENTION_POLICIES["search_context"]["max_history_size"]:]
            context["current_search"] = search_context
            
            # Reset shown companies if context changed
            if context_changed:
                logger.info(f"[{thread_id}] share_info context change detected - Resetting shown companies")
                context["shown_companies"] = []
                context["shown_company_names"] = set()
            
            context["search_context_age"] = 0
        else:
            # share_info without search criteria - preserve existing context
            logger.info(f"[{thread_id}] share_info without search criteria - preserving existing context")
            # Age the search context slightly
            context["search_context_age"] = context.get("search_context_age", 0) + 1
    
    # Update shown companies if we have new results
    if search_performed and search_results:
        _update_shown_companies(context, search_results, thread_id)
    
    # Cleanup old search contexts
    if context.get("search_context_age", 0) > CONTEXT_RETENTION_POLICIES["search_context"]["max_age_turns"]:
        logger.info(f"[{thread_id}] Search context aged out - marking for cleanup")
        context["context_warnings"].append("search_context_aged")
    
    return context

def _is_context_refinement(message: str, previous_search: Dict, extracted: Dict, 
                          normalized: Dict, intent: str, thread_id: str) -> bool:
    
    print(f"🚀🚀🚀 REFINEMENT CHECK: message='{message}', previous_search={previous_search}")
    
    """
    Intelligent refinement detection - determines if user is refining vs. starting new search
    
    Refinement indicators:
    - Adding location: "in Netherlands", "only in SF"
    - Adding size: "only startups", "mid-sized ones"
    - Adding constraints: "with AI focus", "funded companies"
    - Industry switch phrases: "what about X", "how about Y"
    """
    
    # ✅ DEBUG: Log all parameters to understand what's happening
    logger.info(f"[{thread_id}] 🔍 REFINEMENT DEBUG:")
    logger.info(f"[{thread_id}]   message: '{message}'")
    logger.info(f"[{thread_id}]   previous_search: {previous_search}")
    logger.info(f"[{thread_id}]   extracted: {extracted}")
    logger.info(f"[{thread_id}]   intent: {intent}")
    
    if not previous_search:
        logger.info(f"[{thread_id}] ❌ No previous_search - returning False")
        return False
    
    if intent == "refine_search":
        return True
    
    # Refinement phrases
    refinement_phrases = [
        "only in", "in ", "only ", "just ", "specifically ",
        "with ", "that have", "which have", "that are",
        "mid-sized", "startup", "large", "small", "enterprise"
    ]
    
    # ✅ CRITICAL FIX: Case-insensitive phrase matching  
    message_lower = message.lower()
    if any(phrase in message_lower for phrase in refinement_phrases):
        logger.info(f"[{thread_id}] Refinement detected by phrase: {message[:50]}")
        return True
    
    # ✅ ENHANCED: Industry switch phrases that should preserve other criteria
    industry_switch_phrases = [
        "what about", "how about", "show me", "what if",
        "instead of", "rather than", "now show", "try ",
        "switch to", "change to", "look at", "explore"
    ]
    
    print(f"🚨 CHECKING industry_switch_phrases: {industry_switch_phrases}")
    for phrase in industry_switch_phrases:
        if phrase in message_lower:
            print(f"🚨 MATCH FOUND: '{phrase}' in '{message_lower}'")
            break
    else:
        print(f"🚨 NO MATCH: None of {industry_switch_phrases} found in '{message_lower}'")
    
    if any(phrase in message_lower for phrase in industry_switch_phrases):
        # If user uses switch phrase AND we have previous location/size context,
        # always treat as refinement to preserve those filters
        print(f"🔍🔍 DEBUG: Found industry switch phrase in '{message_lower}', previous_search: {previous_search}")
        if previous_search and (previous_search.get("location") or previous_search.get("company_type")):
            print(f"🔍🔍 DEBUG: REFINEMENT DETECTED - preserving location/size")
            logger.info(f"[{thread_id}] Industry switch with context - preserving location/size")
            return True
        else:
            print(f"🔍🔍 DEBUG: No previous context to preserve")
    else:
        print(f"🔍🔍 DEBUG: No industry switch phrase found in '{message_lower}'")
    
    # Single field additions (location, size) without industry
    extracted_fields = set(extracted.keys())
    has_only_additive_fields = extracted_fields.issubset({
        'location', 'target_company_type', 'company_size', 
        'work_preferences', 'skills'
    })
    
    if has_only_additive_fields and len(extracted) <= 2:
        logger.info(f"[{thread_id}] Additive refinement detected: {extracted_fields}")
        return True  # ✅ This fixes Bug 2
    
    return False

def _create_search_context_with_smart_preservation(normalized: Dict, extracted: Dict, 
                                                   previous_search: Dict, thread_id: str) -> Dict[str, Any]:
    """
    Create search context with smart preservation of compatible criteria
    
    Key logic:
    - New industry: preserve location/size if not explicitly changed
    - New location: preserve industry/size if not explicitly changed
    - Explicit fields override preserved fields
    """
    
    # Start fresh
    search_context = {}
    
    # Get new values
    new_industry = normalized.get("target_industry") or extracted.get("target_industry")
    new_location = normalized.get("location") or extracted.get("location")
    new_company_type = normalized.get("target_company_type") or extracted.get("target_company_type")
    new_company_size = normalized.get("company_size") or extracted.get("company_size")
    
    # ✅ FIX: Preserve compatible criteria from previous search
    if previous_search:
        # Preserve location if not explicitly changed
        if not new_location and previous_search.get("location"):
            search_context["location"] = previous_search["location"]
            logger.info(f"[{thread_id}] Preserved location: {previous_search['location']}")
        
        # Preserve size/type if not explicitly changed
        if not new_company_type and not new_company_size:
            if previous_search.get("company_type"):
                search_context["company_type"] = previous_search["company_type"]
                logger.info(f"[{thread_id}] Preserved company_type: {previous_search['company_type']}")
            if previous_search.get("size_filter"):
                search_context["size_filter"] = previous_search["size_filter"]
    
    # Apply new values (overrides preserved)
    if new_industry:
        search_context["industry"] = new_industry
    
    if new_location:
        search_context["location"] = new_location
    
    if new_company_type:
        search_context["company_type"] = new_company_type
    
    if new_company_size:
        search_context["company_type"] = new_company_size
        search_context["size_filter"] = new_company_size
    
    # Metadata
    search_context["created_at"] = datetime.now().isoformat()
    search_context["last_updated"] = datetime.now().isoformat()
    search_context["search_type"] = "smart_preservation"
    
    return search_context

def _create_search_context(normalized: Dict, extracted: Dict, previous_context: Dict = None) -> Dict[str, Any]:
    """Create a new search context from normalized and extracted fields, with additive merging for multi-turn context"""
    
    # Start with previous context if available, otherwise empty
    search_context = previous_context.copy() if previous_context else {}
    
    # CRITICAL FIX: Additive context merging - only update fields that have new values
    # This preserves existing context from previous turns
    for field in ["target_industry", "location", "target_company_type", "company", "skills", "company_size"]:
        value = normalized.get(field) or extracted.get(field)
        if value:
            # Map to search-friendly field names
            if field == "target_industry":
                search_context["industry"] = value
            elif field == "target_company_type":
                search_context["company_type"] = value
            elif field == "company":
                search_context["company_name"] = value
            elif field == "company_size":
                # Map company_size to company_type for filtering
                search_context["company_type"] = value
                search_context["size_filter"] = value  # Also keep original for reference
            elif field == "skills":
                # SPECIAL HANDLING: Merge skills additively
                existing_skills = search_context.get("skills", [])
                new_skills = value if isinstance(value, list) else [value]
                if isinstance(existing_skills, list):
                    # Merge and deduplicate skills
                    merged_skills = list(set(existing_skills + new_skills))
                    search_context["skills"] = merged_skills
                else:
                    search_context["skills"] = new_skills
            else:
                search_context[field] = value
    
    # Update metadata (preserve created_at if it exists)
    if "created_at" not in search_context:
        search_context["created_at"] = datetime.now().isoformat()
    search_context["last_updated"] = datetime.now().isoformat()
    search_context["search_type"] = "user_initiated" if not previous_context else "refined"
    
    return search_context

def _create_fallback_search_context() -> Dict[str, Any]:
    """Create a fallback search context when none exists"""
    
    return {
        "industry": "Technology",  # Safe default
        "search_type": "fallback",
        "created_at": datetime.now().isoformat()
    }

def _extract_industry_from_message(message: str) -> List[str]:
    """Extract industry keywords from the message text"""
    
    # ✅ ENHANCED: Industry keyword mapping with BESS and energy keywords
    industry_keywords = {
        "ai": ["ai", "artificial intelligence", "machine learning", "ml", "neural", "deep learning"],
        "bess": ["bess", "battery energy storage", "energy storage", "battery storage", "grid storage"],
        "fintech": ["fintech", "financial", "banking", "payments", "crypto", "blockchain", "finance"],
        "healthtech": ["healthtech", "health", "medical", "healthcare", "biotech", "pharma"],
        "edtech": ["edtech", "education", "learning", "teaching", "academic"],
        "gaming": ["gaming", "games", "esports", "entertainment"],
        "social": ["social", "social media", "networking", "community"],
        "ecommerce": ["ecommerce", "e-commerce", "retail", "shopping", "marketplace"],
        "enterprise": ["enterprise", "b2b", "business", "saas", "software"],
        "web3": ["web3", "blockchain", "crypto", "defi", "nft", "decentralized"],
        "music": ["music", "audio", "streaming", "spotify", "entertainment"],
        "travel": ["travel", "booking", "hotel", "flight", "tourism"],
        "food": ["food", "delivery", "restaurant", "dining"],
        "transportation": ["transportation", "mobility", "ride", "logistics", "shipping"]
    }
    
    message_lower = message.lower()
    found_industries = []
    
    for industry, keywords in industry_keywords.items():
        if any(keyword in message_lower for keyword in keywords):
            found_industries.append(industry)
    
    return found_industries

def _merge_search_criteria_with_preservation(existing: Dict, normalized: Dict, extracted: Dict, 
                                             message: str, thread_id: str) -> Dict[str, Any]:
    """
    ENHANCED: Merge search criteria with intelligent preservation rules
    
    Key logic:
    - Industry switch: PRESERVE location and company_type
    - Location change: PRESERVE industry and company_type  
    - Size change: PRESERVE industry and location
    """
    
    print(f"🔥 MERGE DEBUG: existing={existing}")
    print(f"🔥 MERGE DEBUG: normalized={normalized}")
    print(f"🔥 MERGE DEBUG: extracted={extracted}")
    print(f"🔥 MERGE DEBUG: message='{message}'")
    
    merged = existing.copy()
    
    # Detect what type of change is happening
    new_industry = normalized.get("target_industry") or extracted.get("target_industry")
    new_location = normalized.get("location") or extracted.get("location")
    new_company_type = normalized.get("target_company_type") or extracted.get("target_company_type")
    
    message_lower = message.lower()
    industry_switch_phrases = ["what about", "how about", "show me", "instead of"]
    is_industry_switch = any(phrase in message_lower for phrase in industry_switch_phrases)
    
    # RULE 1: Industry switch - PRESERVE location and size
    if is_industry_switch and new_industry:
        logger.info(f"[{thread_id}] INDUSTRY SWITCH - Preserving location and size")
        
        # Set new industry
        merged["industry"] = new_industry
        
        # PRESERVE existing location if not explicitly changed
        if not new_location and existing.get("location"):
            merged["location"] = existing["location"]
            logger.info(f"[{thread_id}]   ✅ Preserved location: {existing['location']}")
        elif new_location:
            merged["location"] = new_location
            logger.info(f"[{thread_id}]   ⚠️ Location explicitly changed to: {new_location}")
        
        # PRESERVE existing company_type/size if not explicitly changed
        if not new_company_type:
            if existing.get("company_type"):
                merged["company_type"] = existing["company_type"]
                logger.info(f"[{thread_id}]   ✅ Preserved company_type: {existing['company_type']}")
            if existing.get("size_filter"):
                merged["size_filter"] = existing["size_filter"]
        else:
            merged["company_type"] = new_company_type
            merged["size_filter"] = new_company_type
            logger.info(f"[{thread_id}]   ⚠️ Size explicitly changed to: {new_company_type}")
    
    # RULE 2: Location change - PRESERVE industry and size
    elif new_location and not new_industry:
        logger.info(f"[{thread_id}] LOCATION CHANGE - Preserving industry and size")
        
        merged["location"] = new_location
        
        # PRESERVE existing industry
        if existing.get("industry"):
            merged["industry"] = existing["industry"]
            logger.info(f"[{thread_id}]   ✅ Preserved industry: {existing['industry']}")
        
        # PRESERVE existing size
        if existing.get("company_type"):
            merged["company_type"] = existing["company_type"]
        if existing.get("size_filter"):
            merged["size_filter"] = existing["size_filter"]
    
    # RULE 3: Size change - PRESERVE industry and location
    elif new_company_type and not new_industry and not new_location:
        logger.info(f"[{thread_id}] SIZE CHANGE - Preserving industry and location")
        
        merged["company_type"] = new_company_type
        merged["size_filter"] = new_company_type
        
        # PRESERVE existing industry and location
        if existing.get("industry"):
            merged["industry"] = existing["industry"]
        if existing.get("location"):
            merged["location"] = existing["location"]
    
    # RULE 4: Multiple fields changed - merge intelligently
    else:
        logger.info(f"[{thread_id}] COMPLEX MERGE - Merging multiple fields")
        
        if new_industry:
            merged["industry"] = new_industry
        elif not merged.get("industry") and existing.get("industry"):
            merged["industry"] = existing["industry"]
        
        if new_location:
            merged["location"] = new_location
        elif not merged.get("location") and existing.get("location"):
            merged["location"] = existing["location"]
        
        if new_company_type:
            merged["company_type"] = new_company_type
            merged["size_filter"] = new_company_type
        elif not merged.get("company_type") and existing.get("company_type"):
            merged["company_type"] = existing["company_type"]
    
    # Handle skills specially (always merge)
    new_skills = normalized.get("skills") or extracted.get("skills")
    if new_skills:
        existing_skills = merged.get("skills", [])
        if isinstance(existing_skills, list) and isinstance(new_skills, list):
            merged["skills"] = list(set(existing_skills + new_skills))
        else:
            merged["skills"] = new_skills
    
    # Update metadata
    merged["last_updated"] = datetime.now().isoformat()
    merged["search_type"] = "refined"
    
    logger.info(f"[{thread_id}] Final merged context: {merged}")
    
    return merged

def _detect_search_context_change(previous_search: Dict, normalized_fields: Dict, extracted_fields: Dict, thread_id: str) -> bool:
    """Detect if the new search represents a context change"""
    
    if not previous_search:
        return True
    
    new_industry = normalized_fields.get("target_industry") or extracted_fields.get("target_industry")
    new_location = normalized_fields.get("location") or extracted_fields.get("location")
    new_company_type = normalized_fields.get("target_company_type") or extracted_fields.get("target_company_type")
    
    previous_industry = previous_search.get("industry")
    previous_location = previous_search.get("location")
    previous_company_type = previous_search.get("company_type")
    
    context_changed = False
    change_reasons = []
    
    # Industry change detection
    if new_industry and previous_industry:
        if _safe_lower(new_industry) != _safe_lower(previous_industry):
            context_changed = True
            change_reasons.append(f"industry: '{previous_industry}' → '{new_industry}'")
    
    # Location change detection
    if new_location and previous_location:
        if _safe_lower(new_location) != _safe_lower(previous_location):
            context_changed = True
            change_reasons.append(f"location: '{previous_location}' → '{new_location}'")
    
    # Company type change detection
    if new_company_type and previous_company_type:
        if _safe_lower(new_company_type) != _safe_lower(previous_company_type):
            context_changed = True
            change_reasons.append(f"company_type: '{previous_company_type}' → '{new_company_type}'")
    
    if context_changed:
        logger.info(f"[{thread_id}] Search context change detected: {', '.join(change_reasons)}")
    
    return context_changed

def _safe_lower(value):
    """Safely convert value to lowercase string"""
    if value is None:
        return ""
    if isinstance(value, list):
        return " ".join(str(item) for item in value).lower().strip()
    return str(value).lower().strip()

def _merge_search_criteria(existing: Dict, normalized: Dict, extracted: Dict) -> Dict[str, Any]:
    """Intelligently merge new search criteria with existing - PRESERVES existing criteria unless explicitly overridden"""
    
    # ✅ FIX: Start with existing criteria to preserve context
    merged = existing.copy()
    
    # Only override with new criteria if explicitly provided
    new_criteria = {
        "industry": normalized.get("target_industry") or extracted.get("target_industry"),
        "location": normalized.get("location") or extracted.get("location"),
        "company_type": normalized.get("target_company_type") or extracted.get("target_company_type"),
        "company_name": normalized.get("company") or extracted.get("company")
    }
    
    # ✅ CRITICAL FIX: Only override existing values if new value is provided
    # This preserves location/size when doing industry switches
    for key, value in new_criteria.items():
        if value:  # Only override if new value exists
            merged[key] = value
        # ✅ If no new value, keep existing value (this was the missing piece)
    
    # Handle skills specially (merge lists)
    new_skills = normalized.get("skills") or extracted.get("skills")
    if new_skills:
        existing_skills = merged.get("skills", [])
        if isinstance(existing_skills, list) and isinstance(new_skills, list):
            merged["skills"] = list(set(existing_skills + new_skills))
        else:
            merged["skills"] = new_skills
    
    merged["last_updated"] = datetime.now().isoformat()
    merged["search_type"] = "refined"
    
    return merged

def _detect_search_context_change(previous_search: Dict, normalized_fields: Dict, extracted_fields: Dict, thread_id: str) -> bool:
    """Detect if the new search represents a context change based on normalized field comparison"""
    
    if not previous_search:
        return True  # First search is always a context change
    
    # Get the new search criteria (same logic as _create_search_context)
    new_industry = normalized_fields.get("target_industry") or extracted_fields.get("target_industry")
    new_location = normalized_fields.get("location") or extracted_fields.get("location")
    new_company_type = normalized_fields.get("target_company_type") or extracted_fields.get("target_company_type")
    new_company_name = normalized_fields.get("company") or extracted_fields.get("company")
    
    # Compare with previous search context
    previous_industry = previous_search.get("industry")
    previous_location = previous_search.get("location")
    previous_company_type = previous_search.get("company_type")
    previous_company_name = previous_search.get("company_name")
    
    # Context change detection based on normalized field comparison
    context_changed = False
    change_reasons = []
    
    # ENHANCED Industry change detection - More aggressive detection of industry changes
    if new_industry and previous_industry:
        # Normalize for comparison - handle lists safely
        if isinstance(new_industry, list):
            new_industry_norm = " ".join(str(item) for item in new_industry).lower().strip()
        else:
            new_industry_norm = str(new_industry).lower().strip()
            
        if isinstance(previous_industry, list):
            previous_industry_norm = " ".join(str(item) for item in previous_industry).lower().strip()
        else:
            previous_industry_norm = str(previous_industry).lower().strip()
        
        # Exact match check first
        if new_industry_norm != previous_industry_norm:
            context_changed = True
            change_reasons.append(f"industry: '{previous_industry}' → '{new_industry}'")
        else:
            # Check for semantic differences even if strings are similar
            industry_keywords_new = set(new_industry_norm.replace(" and ", " ").replace(" & ", " ").split())
            industry_keywords_prev = set(previous_industry_norm.replace(" and ", " ").replace(" & ", " ").split())
            
            # If the core industry focus has changed (e.g., "AI and Web3" vs "AI")
            if len(industry_keywords_new.symmetric_difference(industry_keywords_prev)) > 0:
                # Allow some flexibility but detect major differences
                overlap_ratio = len(industry_keywords_new & industry_keywords_prev) / max(len(industry_keywords_new), len(industry_keywords_prev))
                if overlap_ratio < 0.8:  # Less than 80% overlap = context change
                    context_changed = True
                    change_reasons.append(f"industry focus change: '{previous_industry}' → '{new_industry}' (overlap: {overlap_ratio:.2f})")
    elif new_industry and not previous_industry:
        # NEW industry specified where there was none before
        context_changed = True
        change_reasons.append(f"industry added: None → '{new_industry}'")
    elif previous_industry and not new_industry:
        # This is NOT a context change - it means "keep existing industry"
        logger.debug(f"[{thread_id}] Industry not mentioned - keeping existing: '{previous_industry}'")

    # ENHANCED: Dramatic profession/industry context switch detection
    current_role = normalized_fields.get("current_role") or extracted_fields.get("current_role")
    career_goal = normalized_fields.get("career_goal") or extracted_fields.get("career_goal")
    
    if current_role or career_goal:
        # Detect major career field switches
        dramatic_switches = _detect_dramatic_career_switch(
            previous_industry, new_industry, current_role, career_goal, thread_id
        )
        if dramatic_switches:
            context_changed = True
            change_reasons.extend(dramatic_switches)
    
    # Location change detection - FIXED: Only trigger on actual value changes, not None  
    if new_location and previous_location:
        # Handle lists safely
        new_loc_str = " ".join(str(item) for item in new_location) if isinstance(new_location, list) else str(new_location)
        prev_loc_str = " ".join(str(item) for item in previous_location) if isinstance(previous_location, list) else str(previous_location)
        if new_loc_str.lower().strip() != prev_loc_str.lower().strip():
            context_changed = True
            change_reasons.append(f"location: '{previous_location}' → '{new_location}'")
    elif new_location and not previous_location:
        # NEW location specified where there was none before
        context_changed = True
        change_reasons.append(f"location added: None → '{new_location}'")
    elif previous_location and not new_location:
        # This is NOT a context change - it means "keep existing location"
        logger.debug(f"[{thread_id}] Location not mentioned - keeping existing: '{previous_location}'")
    
    # Company type change detection - FIXED: Only trigger on actual value changes, not None
    if new_company_type and previous_company_type:
        # Handle lists safely
        new_type_str = " ".join(str(item) for item in new_company_type) if isinstance(new_company_type, list) else str(new_company_type)
        prev_type_str = " ".join(str(item) for item in previous_company_type) if isinstance(previous_company_type, list) else str(previous_company_type)
        if new_type_str.lower().strip() != prev_type_str.lower().strip():
            context_changed = True
            change_reasons.append(f"company_type: '{previous_company_type}' → '{new_company_type}'")
    elif new_company_type and not previous_company_type:
        # NEW company type specified where there was none before
        context_changed = True
        change_reasons.append(f"company_type added: None → '{new_company_type}'")
    elif previous_company_type and not new_company_type:
        # This is NOT a context change - it means "keep existing company type"
        logger.debug(f"[{thread_id}] Company type not mentioned - keeping existing: '{previous_company_type}'")
    
    # Specific company search change - FIXED: Only trigger on actual value changes, not None
    if new_company_name and previous_company_name:
        # Handle lists safely
        new_name_str = " ".join(str(item) for item in new_company_name) if isinstance(new_company_name, list) else str(new_company_name)
        prev_name_str = " ".join(str(item) for item in previous_company_name) if isinstance(previous_company_name, list) else str(previous_company_name)
        if new_name_str.lower().strip() != prev_name_str.lower().strip():
            context_changed = True
            change_reasons.append(f"company_name: '{previous_company_name}' → '{new_company_name}'")
    elif new_company_name and not previous_company_name:
        # NEW company name specified where there was none before
        context_changed = True
        change_reasons.append(f"company_name added: None → '{new_company_name}'")
    elif previous_company_name and not new_company_name:
        # This is NOT a context change - it means "keep existing company name"
        logger.debug(f"[{thread_id}] Company name not mentioned - keeping existing: '{previous_company_name}'")
    
    if context_changed:
        logger.info(f"[{thread_id}] Search context change detected: {', '.join(change_reasons)}")
    else:
        logger.info(f"[{thread_id}] No significant search context change detected")
    
    return context_changed



def _update_shown_companies(context: Dict[str, Any], new_companies: List[Dict], thread_id: str):
    """Update the list of shown companies with deduplication"""
    
    shown_companies = context.get("shown_companies", [])
    shown_names = context.get("shown_company_names", set())
    
    # Convert set to actual set if it's been serialized as list
    if isinstance(shown_names, list):
        shown_names = set(shown_names)
    
    new_count = 0
    for company in new_companies:
        # Handle company name safely
        raw_name = company.get("name", "")
        if isinstance(raw_name, list):
            name = " ".join(str(item) for item in raw_name).lower()
        else:
            name = str(raw_name).lower()
        if name and name not in shown_names:
            shown_companies.append(company)
            shown_names.add(name)
            new_count += 1
    
    context["shown_companies"] = shown_companies
    context["shown_company_names"] = shown_names
    
    logger.debug(f"[{thread_id}] Updated shown companies: +{new_count} new, {len(shown_companies)} total")

async def _update_user_profile(current_profile: Dict, inputs: Dict[str, Any], context: Dict[str, Any], thread_id: str) -> Dict[str, Any]:
    """Update user profile with intelligent conflict resolution"""
    
    extracted = inputs["extracted_fields"]
    normalized = inputs["normalized_fields"]
    
    if not extracted and not normalized:
        return current_profile
    
    logger.debug(f"[{thread_id}] Updating user profile with {len(extracted)} extracted + {len(normalized)} normalized fields")
    
    updated_profile = current_profile.copy()
    
    # Profile fields that should be accumulated (not search criteria)
    profile_fields = {
        "current_role": normalized.get("current_role") or extracted.get("current_role"),
        "career_goal": normalized.get("career_goal") or extracted.get("career_goal"),
        "years_experience": normalized.get("years_experience") or extracted.get("years_experience"),
        "company": normalized.get("company") or extracted.get("company"),
        "education": normalized.get("education") or extracted.get("education"),
        "work_preferences": normalized.get("work_preferences") or extracted.get("work_preferences"),
        "name": normalized.get("name") or extracted.get("name")
    }
    
    # Handle skills specially (merge lists)
    new_skills = normalized.get("skills") or extracted.get("skills")
    if new_skills:
        existing_skills = updated_profile.get("skills", [])
        if isinstance(existing_skills, list) and isinstance(new_skills, list):
            merged_skills = list(set(existing_skills + new_skills))
            profile_fields["skills"] = merged_skills
        else:
            profile_fields["skills"] = new_skills if isinstance(new_skills, list) else [new_skills]
    
    # Update profile with conflict resolution
    conflicts_resolved = []
    
    for field, new_value in profile_fields.items():
        if not new_value:
            continue
            
        existing_value = updated_profile.get(field)
        
        if existing_value and existing_value != new_value:
            # Conflict resolution based on field priority and confidence
            field_priority = PROFILE_FIELD_PRIORITIES.get(field, 5)
            confidence = inputs.get("confidence", 0.5)
            
            # Higher priority fields and higher confidence win
            if field_priority >= 7 and confidence >= 0.8:
                updated_profile[field] = new_value
                conflicts_resolved.append(f"{field}: {existing_value} → {new_value}")
            elif field_priority < 7:
                # Lower priority - keep existing unless very confident
                if confidence >= 0.9:
                    updated_profile[field] = new_value
                    conflicts_resolved.append(f"{field}: {existing_value} → {new_value}")
        else:
            # No conflict - add new value
            updated_profile[field] = new_value
    
    # Add profile update metadata
    if conflicts_resolved:
        logger.info(f"[{thread_id}] Profile conflicts resolved: {conflicts_resolved}")
    
    # Track profile completeness
    profile_completeness = len([v for v in updated_profile.values() if v])
    context["user_engagement"]["profile_completeness"] = profile_completeness
    
    return updated_profile

def _update_dimensions(current_dimensions: Dict, inputs: Dict[str, Any], context: Dict[str, Any], thread_id: str) -> Dict[str, Any]:
    """Update dimensions with additive merging across conversation turns"""
    
    # Get new dimensions from current turn (if extraction was successful)
    new_dimensions = inputs.get("new_dimensions", {})
    
    if not new_dimensions:
        # No new dimensions from this turn, return existing
        return current_dimensions
    
    logger.debug(f"[{thread_id}] Merging dimensions: {len(current_dimensions)} existing + {len(new_dimensions)} new")
    
    # Start with existing dimensions
    merged_dimensions = current_dimensions.copy()
    
    # Merge new dimensions additively
    for dimension_name, dimension_data in new_dimensions.items():
        if dimension_name in merged_dimensions:
            # Dimension already exists - merge with higher confidence/score
            existing_data = merged_dimensions[dimension_name]
            
            # Defensive type checking for scores - ensure they are floats
            new_score_raw = dimension_data.get('score', 0.0)
            existing_score_raw = existing_data.get('score', 0.0)
            
            # Convert to float, handle dict/object cases
            try:
                new_score = float(new_score_raw) if not isinstance(new_score_raw, dict) else 0.0
                existing_score = float(existing_score_raw) if not isinstance(existing_score_raw, dict) else 0.0
            except (ValueError, TypeError):
                logger.warning(f"[{thread_id}] Invalid score types for dimension '{dimension_name}': existing={type(existing_score_raw)}, new={type(new_score_raw)}")
                new_score = 0.0
                existing_score = 0.0
            
            # Use additive scoring - combine confidence across turns
            if new_score > 0.0:
                # Additive confidence: combine scores but cap at 1.0
                combined_score = min(1.0, existing_score + (new_score * 0.5))  # 50% weight for new evidence
                
                # Update with combined data  
                # Defensive type checking for confidence values too
                try:
                    existing_conf = float(existing_data.get('confidence', 0.0))
                    new_conf = float(dimension_data.get('confidence', 0.0))
                    max_confidence = max(existing_conf, new_conf)
                except (ValueError, TypeError):
                    max_confidence = 0.5  # Default confidence
                
                merged_dimensions[dimension_name] = {
                    'score': combined_score,
                    'confidence': max_confidence,
                    'weight': dimension_data.get('weight', existing_data.get('weight', 1.0)),
                    'triggers': list(set(
                        existing_data.get('triggers', []) + dimension_data.get('triggers', [])
                    )),
                    'field_triggers': list(set(
                        existing_data.get('field_triggers', []) + dimension_data.get('field_triggers', [])
                    )),
                    'pattern_matches': list(set(
                        existing_data.get('pattern_matches', []) + dimension_data.get('pattern_matches', [])
                    )),
                    'accumulated_turns': existing_data.get('accumulated_turns', 1) + 1,
                    'last_updated': datetime.now().isoformat()
                }
                
                logger.debug(f"[{thread_id}] Merged dimension '{dimension_name}': {existing_score:.3f} + {new_score:.3f} = {combined_score:.3f}")
        else:
            # New dimension - add it directly
            merged_dimensions[dimension_name] = dimension_data.copy()
            merged_dimensions[dimension_name]['accumulated_turns'] = 1
            merged_dimensions[dimension_name]['last_updated'] = datetime.now().isoformat()
            
            logger.debug(f"[{thread_id}] Added new dimension '{dimension_name}': score={dimension_data.get('score', 0.0):.3f}")
    
    # Log final merged state
    dimension_summary = {name: data.get('score', 0.0) for name, data in merged_dimensions.items()}
    logger.info(f"[{thread_id}] Final merged dimensions: {dimension_summary}")
    
    return merged_dimensions

def _track_conversation_flow(context: Dict[str, Any], inputs: Dict[str, Any], thread_id: str) -> Dict[str, Any]:
    """Track conversation flow and detect anomalies"""
    
    intent = inputs["intent"]
    confidence = inputs["confidence"]
    turn_count = context["turn_count"]
    
    # Track routing decisions
    routing_decisions = context.get("routing_decisions", [])
    routing_decisions.append({
        "turn": turn_count,
        "intent": intent,
        "confidence": confidence,
        "timestamp": inputs["timestamp"]
    })
    context["routing_decisions"] = routing_decisions[-10:]  # Keep recent decisions
    
    # Anomaly detection
    anomalies = []
    
    # Check for repeated low-confidence extractions
    recent_confidences = [d["confidence"] for d in routing_decisions[-3:]]
    if len(recent_confidences) >= 3 and all(c < 0.5 for c in recent_confidences):
        anomalies.append("repeated_low_confidence")
    
    # Check for conversation loops
    recent_intents = [d["intent"] for d in routing_decisions[-5:]]
    if len(recent_intents) >= 4 and len(set(recent_intents)) <= 2:
        anomalies.append("conversation_loop")
    
    # Check for excessive clarifications
    clarification_count = sum(1 for d in routing_decisions[-5:] if d["intent"] == "unclear")
    if clarification_count >= 3:
        anomalies.append("excessive_clarifications")
    
    if anomalies:
        context["context_warnings"].extend(anomalies)
        logger.warning(f"[{thread_id}] Conversation anomalies detected: {anomalies}")
    
    return context

def _optimize_context_memory(context: Dict[str, Any], thread_id: str) -> Dict[str, Any]:
    """Optimize context memory by cleaning up old/unnecessary data"""
    
    optimizations_applied = []
    
    # Convert sets to lists for JSON serialization
    if isinstance(context.get("shown_company_names"), set):
        context["shown_company_names"] = list(context["shown_company_names"])
        optimizations_applied.append("serialized_sets")
    
    # Clean up old phase history
    phase_history = context.get("phase_history", [])
    if len(phase_history) > 5:
        context["phase_history"] = phase_history[-5:]
        optimizations_applied.append("trimmed_phase_history")
    
    # Clean up old warnings
    warnings = context.get("context_warnings", [])
    if len(warnings) > 10:
        context["context_warnings"] = warnings[-10:]
        optimizations_applied.append("trimmed_warnings")
    
    # Update cleanup timestamp
    context["last_cleanup"] = datetime.now().isoformat()
    
    if optimizations_applied:
        logger.debug(f"[{thread_id}] Context optimizations applied: {optimizations_applied}")
    
    return context

def _calculate_memory_statistics(context: Dict[str, Any], profile: Dict[str, Any], thread_id: str) -> Dict[str, Any]:
    """Calculate comprehensive memory statistics"""
    
    return {
        "context_size_bytes": len(json.dumps(context)),
        "profile_size_bytes": len(json.dumps(profile)),
        "turn_count": context.get("turn_count", 0),
        "search_history_size": len(context.get("search_history", [])),
        "shown_companies_count": len(context.get("shown_companies", [])),
        "profile_completeness": len([v for v in profile.values() if v]),
        "conversation_age_turns": context.get("turn_count", 0),
        "phase_transitions": len(context.get("phase_history", [])),
        "warnings_count": len(context.get("context_warnings", [])),
        "memory_health_score": _calculate_memory_health_score(context, profile)
    }

def _calculate_memory_health_score(context: Dict[str, Any], profile: Dict[str, Any]) -> float:
    """Calculate overall memory health score"""
    
    score = 1.0
    
    # Penalize excessive warnings
    warnings = len(context.get("context_warnings", []))
    if warnings > 5:
        score -= 0.1 * (warnings - 5)
    
    # Penalize very large context
    context_size = len(json.dumps(context))
    if context_size > 10000:  # 10KB threshold
        score -= 0.2
    
    # Bonus for profile completeness
    profile_fields = len([v for v in profile.values() if v])
    if profile_fields >= 5:
        score += 0.1
    
    # Penalize conversation loops
    if "conversation_loop" in context.get("context_warnings", []):
        score -= 0.3
    
    return max(0.0, min(1.0, score))

def _log_memory_inputs(inputs: Dict[str, Any], thread_id: str):
    """Log memory update inputs"""
    
    logger.info(f"[{thread_id}] MEMORY UPDATE INPUTS:")
    logger.info(f"  Intent: {inputs['intent']} (confidence: {inputs['confidence']:.3f})")
    logger.info(f"  Extraction Success: {inputs['extraction_success']}")
    logger.info(f"  Search Performed: {inputs['search_performed']}")
    
    if inputs['extracted_fields']:
        logger.info(f"  Extracted Fields: {list(inputs['extracted_fields'].keys())}")
    
    if inputs['search_performed']:
        logger.info(f"  Search Results: {len(inputs['search_results'])} companies")

def _log_memory_completion(context: Dict[str, Any], profile: Dict[str, Any], stats: Dict[str, Any], thread_id: str):
    """Log memory update completion"""
    
    current_phase = context.get("conversation_phase")
    phase_name = current_phase.value if hasattr(current_phase, 'value') else str(current_phase)
    
    logger.info(f"\n{'='*60}")
    logger.info(f"CONTEXT MEMORY UPDATE SUMMARY")
    logger.info(f"Thread ID: {thread_id}")
    logger.info(f"Turn Count: {stats['turn_count']}")
    logger.info(f"Conversation Phase: {phase_name}")
    logger.info(f"Profile Completeness: {stats['profile_completeness']} fields")
    logger.info(f"Search History: {stats['search_history_size']} searches")
    logger.info(f"Shown Companies: {stats['shown_companies_count']}")
    logger.info(f"Memory Health Score: {stats['memory_health_score']:.2f}")
    
    if context.get("context_warnings"):
        logger.warning(f"Context Warnings: {context['context_warnings']}")
    
    current_search = context.get("current_search")
    if current_search:
        search_criteria = [k for k, v in current_search.items() if v and k != "created_at"]
        logger.info(f"Current Search Criteria: {search_criteria}")
    
    logger.info(f"{'='*60}\n")


def _detect_dramatic_career_switch(previous_industry: str, new_industry: str, 
                                 current_role: str, career_goal: str, thread_id: str) -> List[str]:
    """Detect dramatic career field switches that represent complete context changes across all major industries"""
    
    dramatic_switches = []
    
    # Comprehensive career field categories based on expanded ontology
    career_field_categories = {
        # Technology & Digital
        "technology": ["technology", "tech", "software", "it", "programming", "development", "data", "ai", "ml", "cloud", "devops", "cybersecurity", "blockchain", "web3"],
        "web3_blockchain": ["blockchain", "crypto", "defi", "nft", "web3", "cryptocurrency", "smart contract", "decentralized"],
        "creator_economy": ["content creator", "youtuber", "streamer", "influencer", "tiktoker", "podcaster", "social media", "creator"],
        "immersive_technology": ["vr", "ar", "virtual reality", "augmented reality", "metaverse", "mixed reality", "immersive"],
        
        # Traditional Industries  
        "healthcare": ["healthcare", "medical", "doctor", "nurse", "therapy", "clinical", "pharma", "health", "hospital", "patient care"],
        "finance": ["finance", "banking", "investment", "accounting", "fintech", "economic", "wealth management", "insurance", "trading"],
        "manufacturing": ["manufacturing", "production", "industrial", "factory", "assembly", "operations", "supply chain", "quality control"],
        "construction": ["construction", "building", "civil engineering", "architecture", "contractor", "real estate", "infrastructure"],
        "retail": ["retail", "sales", "customer service", "merchandising", "e-commerce", "store management", "consumer goods"],
        
        # Creative & Cultural
        "arts_entertainment": ["arts", "entertainment", "acting", "theater", "theatre", "drama", "performing", "music", "dance", "film", "media"],
        "design": ["design", "ux", "ui", "graphic", "creative", "visual", "industrial design", "fashion", "interior"],
        
        # Professional Services
        "education": ["education", "teaching", "academic", "university", "school", "instructor", "training", "tutoring", "educational"],
        "legal": ["legal", "law", "lawyer", "attorney", "judicial", "compliance", "paralegal", "legal services"],
        "consulting": ["consulting", "advisory", "strategy", "management consulting", "business consulting", "professional services"],
        "marketing": ["marketing", "advertising", "branding", "communications", "pr", "digital marketing", "content marketing"],
        
        # Specialized Fields
        "sustainability_climate": ["sustainability", "environmental", "climate", "renewable energy", "green tech", "esg", "carbon", "solar", "wind"],
        "artificial_intelligence": ["artificial intelligence", "machine learning", "deep learning", "neural network", "ai research", "llm", "nlp"],
        "public_administration": ["government", "public service", "policy", "civil service", "public administration", "regulatory"],
        "agriculture": ["agriculture", "farming", "agricultural", "agtech", "food production", "livestock", "crop", "rural"],
        "transportation": ["transportation", "logistics", "shipping", "aviation", "automotive", "supply chain", "trucking", "maritime"],
        "hospitality_tourism": ["hospitality", "tourism", "hotel", "restaurant", "travel", "food service", "events", "recreation"],
        
        # Emerging Fields
        "remote_services": ["remote work", "virtual assistant", "digital nomad", "freelance", "gig economy", "distributed work"],
        "personal_services": ["personal care", "wellness", "fitness", "beauty", "lifestyle", "coaching", "self-care"]
    }
    
    # Define dramatic switch patterns - fields that represent major context changes
    dramatic_switch_matrix = {
        # Technology/Digital → Traditional Industries
        ("technology", "healthcare"): "high",
        ("technology", "finance"): "medium", 
        ("technology", "manufacturing"): "high",
        ("technology", "construction"): "high",
        ("technology", "retail"): "medium",
        ("technology", "arts_entertainment"): "very_high",
        ("technology", "education"): "medium",
        ("technology", "legal"): "high",
        ("technology", "sustainability_climate"): "medium",
        
        # Web3/Creator Economy → Traditional
        ("web3_blockchain", "healthcare"): "very_high",
        ("web3_blockchain", "education"): "very_high", 
        ("web3_blockchain", "manufacturing"): "very_high",
        ("creator_economy", "finance"): "very_high",
        ("creator_economy", "healthcare"): "very_high",
        ("creator_economy", "legal"): "very_high",
        
        # Arts/Entertainment → Other Fields
        ("arts_entertainment", "technology"): "very_high",
        ("arts_entertainment", "finance"): "very_high",
        ("arts_entertainment", "healthcare"): "very_high",
        ("arts_entertainment", "manufacturing"): "very_high",
        ("arts_entertainment", "legal"): "very_high",
        
        # Healthcare → Non-Healthcare
        ("healthcare", "technology"): "high",
        ("healthcare", "arts_entertainment"): "very_high",
        ("healthcare", "manufacturing"): "very_high",
        ("healthcare", "retail"): "very_high",
        ("healthcare", "creator_economy"): "very_high",
        
        # Finance → Creative/Non-Business
        ("finance", "arts_entertainment"): "very_high",
        ("finance", "creator_economy"): "very_high",
        ("finance", "immersive_technology"): "high",
        ("finance", "healthcare"): "high",
        ("finance", "education"): "medium",
        
        # Traditional → Emerging Digital
        ("manufacturing", "creator_economy"): "very_high",
        ("construction", "web3_blockchain"): "very_high",
        ("retail", "artificial_intelligence"): "high",
        ("legal", "immersive_technology"): "very_high",
        
        # Cross-cultural switches
        ("public_administration", "creator_economy"): "very_high",
        ("agriculture", "technology"): "high",
        ("hospitality_tourism", "artificial_intelligence"): "very_high",
        
        # Reverse patterns (bidirectional)
        ("healthcare", "creator_economy"): "very_high",
        ("education", "web3_blockchain"): "very_high",
        ("consulting", "immersive_technology"): "high"
    }
    
    def get_career_field(text: str) -> str:
        """Get the career field category from text with comprehensive matching"""
        if not text:
            return ""
        
        text_lower = text.lower()
        # Try exact field matching first
        for field, keywords in career_field_categories.items():
            if any(keyword in text_lower for keyword in keywords):
                return field
        return "other"
    
    def get_switch_intensity(field1: str, field2: str) -> str:
        """Get the intensity level of a career field switch"""
        if field1 == field2:
            return "none"
        
        # Check direct mapping
        switch_key = (field1, field2)
        if switch_key in dramatic_switch_matrix:
            return dramatic_switch_matrix[switch_key]
        
        # Check reverse mapping
        reverse_key = (field2, field1)
        if reverse_key in dramatic_switch_matrix:
            return dramatic_switch_matrix[reverse_key]
        
        # Default intensity based on field types
        if field1 in ["creator_economy", "web3_blockchain", "immersive_technology"] or field2 in ["creator_economy", "web3_blockchain", "immersive_technology"]:
            return "high"  # Emerging fields are generally dramatic switches
        
        return "medium"  # All other cross-field switches are at least medium
    
    # Analyze current role field switch
    if current_role:
        role_field = get_career_field(current_role)
        previous_field = get_career_field(previous_industry) if previous_industry else ""
        
        if role_field and previous_field and role_field != previous_field:
            intensity = get_switch_intensity(previous_field, role_field)
            
            if intensity in ["high", "very_high"]:
                dramatic_switches.append(f"dramatic_career_switch_{intensity}: {previous_field} → {role_field} (role: {current_role})")
                logger.info(f"[{thread_id}] DRAMATIC CAREER SWITCH ({intensity}): {previous_field} → {role_field}")
    
    # Analyze career goal field switch
    if career_goal:
        goal_field = get_career_field(career_goal)
        previous_field = get_career_field(previous_industry) if previous_industry else ""
        
        if goal_field and previous_field and goal_field != previous_field:
            intensity = get_switch_intensity(previous_field, goal_field)
            
            if intensity in ["high", "very_high"]:
                dramatic_switches.append(f"dramatic_goal_switch_{intensity}: {previous_field} → {goal_field} (goal: {career_goal})")
                logger.info(f"[{thread_id}] DRAMATIC GOAL SWITCH ({intensity}): {previous_field} → {goal_field}")
    
    # Analyze industry-to-industry switches
    if new_industry and previous_industry:
        new_field = get_career_field(new_industry)
        previous_field = get_career_field(previous_industry)
        
        if new_field and previous_field and new_field != previous_field:
            intensity = get_switch_intensity(previous_field, new_field)
            
            if intensity in ["high", "very_high"]:
                dramatic_switches.append(f"dramatic_industry_switch_{intensity}: {previous_field} → {new_field} (industry: {previous_industry} → {new_industry})")
                logger.info(f"[{thread_id}] DRAMATIC INDUSTRY SWITCH ({intensity}): {previous_field} → {new_field}")
    
    # Special detection patterns for emerging career combinations
    special_patterns = [
        # Traditional → Creator Economy
        {"from": ["finance", "healthcare", "legal", "manufacturing"], "to": "creator_economy", "triggers": ["content creator", "influencer", "youtuber", "streamer"]},
        # Corporate → Web3
        {"from": ["finance", "consulting", "technology"], "to": "web3_blockchain", "triggers": ["crypto", "blockchain", "defi", "nft"]},
        # Any → Sustainability
        {"from": ["technology", "finance", "manufacturing"], "to": "sustainability_climate", "triggers": ["sustainability", "climate", "renewable", "green"]},
        # Traditional → AI
        {"from": ["healthcare", "finance", "legal", "education"], "to": "artificial_intelligence", "triggers": ["ai", "machine learning", "artificial intelligence"]},
        # Any → Remote/Digital Nomad
        {"from": ["manufacturing", "retail", "construction"], "to": "remote_services", "triggers": ["remote work", "digital nomad", "virtual"]}
    ]
    
    for pattern in special_patterns:
        current_text = f"{current_role} {career_goal}".lower()
        previous_field = get_career_field(previous_industry) if previous_industry else ""
        
        if previous_field in pattern["from"] and any(trigger in current_text for trigger in pattern["triggers"]):
            dramatic_switches.append(f"emerging_career_switch_very_high: {previous_field} → {pattern['to']} (pattern: {pattern['triggers']})")
            logger.info(f"[{thread_id}] EMERGING CAREER SWITCH: {previous_field} → {pattern['to']}")
    
    return dramatic_switches