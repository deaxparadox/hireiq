# backend/graph/nodes/context_memory.py
"""
Enhanced context management with intelligent state tracking and context pollution prevention
Implements sophisticated memory management with full observability

CONTEXT-AWARE CHATBOT REQUIREMENTS:
✅ Session context: Captures ongoing conversation (user questions, intents, entities, bot answers)
✅ User context: Models user profile (skills, work history, preferences, goals, location)
✅ Task/contextual intent: Job search phase, extracted entities, disambiguation flags
✅ Short-term memory: Session state persistence within current conversation
✅ Long-term memory: User history, preference learning, cross-session recall
✅ Context retrieval: Fast, reliable state management without race conditions
✅ Dynamic use: Context-aware search, ranking, filtering based on user context
✅ Corrections handling: Efficient updating when user contradicts or changes info
"""

from graph.state import ConversationState, ConversationPhase
from core.metrics import track_node_execution
from middleware.error_handler import get_error_handler
from utils.state_validation import validate_state
from core.search_context import SearchContext, set_search_context, get_search_context
from typing import Dict, Any, List
import logging
import json
from datetime import datetime

import httpx
from postgrest.exceptions import APIError as PostgrestAPIError
# Configure detailed logging
logger = logging.getLogger(__name__)
error_handler = get_error_handler("context_memory")

# ============================================
# CONTEXT CONFIGURATION
# ============================================

# Context retention policies for different data types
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
    # "career_goal": 9,  # DEPRECATED - using target_role instead
    "years_experience": 8,
    "skills": 7,
    "location": 6,
    "work_preferences": 5,
    "company": 4,
    "education": 3
}

# Context preservation rules for search refinements
CONTEXT_PRESERVATION_RULES = {
    "industry_switch": {
        "preserve": ["location", "company_type", "size_filter"],
        "merge": ["skills"],
        "override": ["industry"]
    },
    "location_change": {
        "preserve": ["industry", "company_type", "skills"],
        "merge": [],
        "override": ["location"]
    },
    "size_filter_change": {
        "preserve": ["industry", "location", "skills"],
        "merge": [],
        "override": ["company_type", "size_filter"]
    }
}

# ============================================
# MAIN CONTEXT MEMORY NODE
# ============================================

@track_node_execution("context_memory")
async def update_context_memory(state: ConversationState) -> ConversationState:
    """
    Enhanced context memory management with intelligent state tracking
    
    Features:
    - Intent-based context separation
    - Intelligent search context management with preservation rules
    - Profile accumulation with conflict resolution
    - Conversation flow tracking
    - Context pollution prevention
    - Memory optimization
    - Comprehensive audit trail
    """
    thread_id = state.get("thread_id", "unknown")
    
    logger.info(f"\n{'='*80}")
    logger.info(f"CONTEXT MEMORY NODE - INTELLIGENT STATE MANAGEMENT")
    logger.info(f"Thread ID: {thread_id}")
    logger.info(f"{'='*80}")
    
    memory_start_time = datetime.now()
    
    try:
        # Validate state before context updates
        is_valid_before, issues_before = validate_state(state, "context_memory_before", thread_id)
        if not is_valid_before:
            logger.warning(f"[{thread_id}] State validation issues before context memory: {issues_before}")
        
        # Initialize context if needed
        if not state.get("conversation_context"):
            state["conversation_context"] = _initialize_conversation_context()

        context = state["conversation_context"]
        
        # Ensure context migration for existing contexts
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
        
        # Handle search context based on intent - FIXED FOR CONTEXT PRESERVATION
        # STEP 1.2: Pass state to access active_context.sticky_context
        context = await _manage_search_context(context, memory_inputs, thread_id, state)
        
        # Update user profile with conflict resolution
        profile = await _update_user_profile(
            state.get("profile", {}), memory_inputs, context, thread_id
        )
        
        # Update dimensions with additive merging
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

        # CRITICAL: Log context_memory EXIT
        current_search_exit = context.get("current_search", {})
        logger.error(f"🟢 CONTEXT_MEMORY EXIT: current_search = {current_search_exit}")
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
        
        # Validate state after context updates
        is_valid_after, issues_after = validate_state(state, "context_memory_after", thread_id)
        if not is_valid_after:
            logger.error(f"[{thread_id}] CRITICAL: State corruption detected after context memory updates!")
            for issue in issues_after:
                logger.error(f"[{thread_id}] State corruption issue: {issue}")
        
        return state
        
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; context memory should degrade on expected transport/state errors.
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

# ============================================
# CONTEXT INITIALIZATION & MIGRATION
# ============================================

def _ensure_context_migration(context: Dict[str, Any], thread_id: str) -> Dict[str, Any]:
    """
    Ensure context has all required keys for backward compatibility
    Handles contexts created before new keys were added
    """
    migration_applied = []
    
    # Ensure user_engagement exists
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
        "shown_company_names": [],  # Changed from set() to list for JSON serialization
        "search_context_age": 0,
        "conversation_phase": ConversationPhase.GREETING,
        "phase_history": [],
        "intent_sequence": [],
        "routing_decisions": [],
        "memory_version": "2.0",
        "last_cleanup": datetime.now().isoformat(),
        "context_warnings": []
    }

    for key, default_value in required_keys.items():
        if key not in context:
            context[key] = default_value
            migration_applied.append(key)
    
    if migration_applied:
        logger.info(f"[{thread_id}] Context migration applied for keys: {migration_applied}")
    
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
        "shown_company_names": [],  # Changed from set() to list for JSON serialization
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
        "memory_version": "2.0",
        "last_cleanup": datetime.now().isoformat(),
        "context_warnings": []
    }

# ============================================
# MEMORY INPUT GATHERING
# ============================================

def _gather_memory_inputs(state: ConversationState) -> Dict[str, Any]:
    """Gather all inputs needed for memory update - with None safety"""
    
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

        # P0-2 REFACTOR: Removed continuation_metadata - turn_classification is now
        # the SINGLE SOURCE OF TRUTH for context preservation decisions.
        # See: state["extraction_metadata"]["turn_classification"]

        # Dimension information
        "new_dimensions": state.get("dimensions") or {},
        
        # Search results
        "search_performed": bool(query_results.get("companies")),
        "search_results": query_results.get("companies") or [],
        "search_success": query_results.get("success") or False,
        "search_params": query_results.get("search_params") or {},
        
        # System state
        "timestamp": datetime.now().isoformat(),
        "thread_id": state.get("thread_id") or "unknown"
    }

# ============================================
# CONVERSATION METADATA MANAGEMENT
# ============================================

def _serialize_conversation_phase(phase):
    """Convert ConversationPhase to JSON-serializable format"""
    if hasattr(phase, 'value'):
        return phase.value
    return str(phase)

def _update_conversation_metadata(context: Dict[str, Any], inputs: Dict[str, Any], thread_id: str) -> Dict[str, Any]:
    """Update basic conversation metadata"""
    if context is None:
        context = {}
    
    context["turn_count"] = context.get("turn_count", 0) + 1
    context["last_update"] = inputs["timestamp"]
    
    # Track intent sequence
    intent = inputs["intent"]
    intent_sequence = context.get("intent_sequence", [])
    intent_sequence.append({
        "intent": intent,
        "turn": context["turn_count"],
        "confidence": inputs["confidence"],
        "timestamp": inputs["timestamp"]
    })
    
    # Keep only recent intents
    context["intent_sequence"] = intent_sequence[-10:]
    
    logger.info(f"[{thread_id}] Intent: '{intent}', Turn: {context['turn_count']}")
    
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
        context["phase_history"] = phase_history[-5:]
        
        logger.info(f"[{thread_id}] Phase transition: {current_phase} → {new_phase} (triggered by {intent})")
    
    return new_phase

# ============================================
# SEARCH CONTEXT MANAGEMENT - FIXED
# ============================================

async def _manage_search_context(context: Dict[str, Any], inputs: Dict[str, Any], thread_id: str, state: ConversationState = None) -> Dict[str, Any]:
    """
    Intelligently manage search context to prevent pollution
    FIXED: Proper context preservation during industry switches

    STEP 1.2: Added state parameter to access active_context.sticky_context
    This ensures current_search is populated with sticky values when extraction is sparse
    """

    intent = inputs["intent"]
    extracted = inputs["extracted_fields"]
    normalized = inputs["normalized_fields"]
    search_performed = inputs["search_performed"]
    search_results = inputs["search_results"]
    current_message = inputs.get("current_message", "").lower()

    # STEP 1.2: Get sticky_context for multi-turn context preservation
    sticky_context = {}
    if state:
        active_context = state.get("active_context", {})
        sticky_context = active_context.get("sticky_context", {})
        logger.info(f"🔄 [{thread_id}] STICKY_CONTEXT available: industry='{sticky_context.get('industry')}', location='{sticky_context.get('location')}'")

    logger.debug(f"[{thread_id}] Managing search context for intent: {intent}")
    
    # Handle "new search" intent specifically
    if intent == "new_search" or any(phrase in current_message for phrase in ["new search", "start over", "fresh search", "different search"]):
        logger.info(f"[{thread_id}] NEW SEARCH REQUEST - Clearing all previous search context")

        # Clear both legacy and canonical locations for consistency
        context["current_search"] = None
        if state:
            state["search_context"] = None
        context["shown_companies"] = []
        context["shown_company_names"] = []  # Changed from set() to list for JSON serialization
        context["search_context_age"] = 0

        search_history = context.get("search_history", [])
        search_history.append({
            "search_context": {"cleared": True, "reason": "new_search_requested"},
            "timestamp": inputs["timestamp"],
            "turn": context["turn_count"],
            "results_count": 0
        })
        context["search_history"] = search_history[-CONTEXT_RETENTION_POLICIES["search_context"]["max_history_size"]:]
        
    elif intent == "search_companies":
        previous_search = context.get("current_search") or {}

        # CRITICAL DEBUGGING: Check if previous context is actually passed
        # FIXED: Changed from logger.error to logger.debug (was incorrectly using ERROR level for debug output)
        logger.debug(f"🔍 [{thread_id}] PREVIOUS_SEARCH at start: {previous_search}")
        logger.debug(f"🔍 [{thread_id}] FULL CONTEXT KEYS: {list(context.keys())}")
        logger.debug(f"🔍 [{thread_id}] CURRENT_MESSAGE: '{inputs.get('current_message', 'NONE')}')")

        # REFACTORED: Read turn_classification from extraction_metadata
        # This is the SINGLE SOURCE OF TRUTH - no duplicate pattern matching here
        from graph.components.turn_utils import is_refinement, is_continuation

        extraction_metadata = state.get("extraction_metadata", {}) if state else {}
        turn_classification = extraction_metadata.get("turn_classification", {})
        turn_type = turn_classification.get("turn_type", "other")
        preserve_context = turn_classification.get("preserve_context", False)

        # Use turn_classification as SINGLE SOURCE OF TRUTH
        # P0-2 REFACTOR: Removed legacy continuation_metadata fallback to prevent
        # disagreement between two systems causing incorrect context preservation.
        is_search_refinement = is_refinement(turn_classification)
        is_continuation_result = is_continuation(turn_classification)

        # Decision based ONLY on turn_classification (no legacy fallback)
        should_merge = is_search_refinement or is_continuation_result

        # Bug fix: industry change during a "refinement" is actually a new search.
        # E.g. "software engineer roles" → "staffing companies" is NOT refining.
        if should_merge and previous_search:
            new_industry = _safe_lower(
                normalized.get("target_industry") or extracted.get("target_industry")
            )
            old_industry = _safe_lower(previous_search.get("industry"))
            if new_industry and old_industry and new_industry != old_industry:
                should_merge = False
                logger.info(
                    f"[{thread_id}] Industry changed '{old_industry}' -> '{new_industry}' "
                    f"during {turn_type} — overriding to new_search"
                )

        # Log the decision for debugging
        logger.debug(f"🔧 [{thread_id}] REFINEMENT DECISIONS (turn_classification ONLY):")
        logger.debug(f"   turn_type from extraction: {turn_type}")
        logger.debug(f"   preserve_context: {preserve_context}")
        logger.debug(f"   is_refinement: {is_search_refinement}")
        logger.debug(f"   is_continuation: {is_continuation_result}")
        logger.debug(f"   final decision: {should_merge}")

        if should_merge:
            # SEARCH REFINEMENT - Merge with existing context
            # FIXED: Changed from logger.error to logger.debug (was incorrectly using ERROR level for debug output)
            logger.debug(f"✅ [{thread_id}] MERGING - Previous: {previous_search}")
            logger.debug(f"✅ [{thread_id}] MERGING - New: {extracted}")
            
            # Merge with existing search using preservation rules (with continuation metadata)
            continuation_metadata = inputs.get("continuation_metadata", {})
            merged_search = _merge_search_criteria_with_preservation(
                previous_search, normalized, extracted, current_message, thread_id, continuation_metadata
            )

            # Write through set_search_context() for canonical location
            if state:
                search_ctx = SearchContext(
                    industry=merged_search.get("industry"),
                    location=merged_search.get("location"),
                    role=merged_search.get("role"),
                    company_type=merged_search.get("company_type"),
                    company_name=merged_search.get("company_name"),
                    remote_friendly=merged_search.get("remote_friendly"),
                    skills=merged_search.get("skills", []),
                    turn_number=context["turn_count"],
                    source=intent
                )
                set_search_context(state, search_ctx)
            else:
                # Fallback: direct write when state not available (legacy paths)
                context["current_search"] = merged_search

            # FIXED: Changed from logger.error to logger.debug (was incorrectly using ERROR level for debug output)
            logger.debug(f"🎯 [{thread_id}] MERGE RESULT: {merged_search}")
            logger.debug(f"🎯 [{thread_id}] CONTEXT UPDATED: current_search = {context.get('current_search')}")

            # Update active task for multi-turn tracking (refinement case)
            _update_active_task(state, merged_search, intent, context["turn_count"])

            # CRITICAL FIX: For refinements, ensure search node uses merged context
            context["force_fresh_search"] = False
            logger.info(f"[{thread_id}] ✅ Set force_fresh_search=False to ensure search uses merged context")

            # Reset shown companies for refined search
            context["shown_companies"] = []
            context["shown_company_names"] = []  # Changed from set() to list for JSON serialization
            context["search_context_age"] = 0

        else:
            # NEW SEARCH - Check if this is a context change
            # FIXED: Changed from logger.error to logger.debug (was incorrectly using ERROR level for debug output)
            logger.debug(f"❌ [{thread_id}] NOT MERGING - Creating new context")
            logger.debug(f"❌ [{thread_id}] Previous: {previous_search}")
            logger.debug(f"❌ [{thread_id}] New: {extracted}")
            
            context_changed = _detect_search_context_change(previous_search, normalized, extracted, thread_id)
            
            # Set force_fresh_search flag when context changes
            if context_changed:
                context["force_fresh_search"] = True
                logger.info(f"[{thread_id}] CONTEXT CHANGE DETECTED - Setting force_fresh_search=True")
            else:
                context["force_fresh_search"] = False
            
            # REFACTORED: Use SearchContext single source of truth
            # When force_fresh_search, don't inherit old sticky industry —
            # if extraction produced nothing, industry should be None, not stale.
            # Location sticky fallback is kept (location persists across topic changes).
            _sticky_industry = None if context.get("force_fresh_search") else sticky_context.get("industry")
            search_ctx = SearchContext(
                industry=normalized.get("target_industry") or extracted.get("target_industry") or _sticky_industry,
                location=normalized.get("location") or extracted.get("location") or sticky_context.get("location"),
                role=normalized.get("current_role") or extracted.get("current_role"),
                company_type=normalized.get("target_company_type") or extracted.get("target_company_type"),
                company_name=normalized.get("company") or extracted.get("company"),
                remote_friendly=normalized.get("remote_friendly") or extracted.get("remote_friendly"),
                skills=normalized.get("target_skills", []) or extracted.get("target_skills", []),
                turn_number=context["turn_count"],
                source=intent
            )

            # Save SearchContext to state (dual-writes to legacy locations)
            set_search_context(state, search_ctx)

            # Add to search history (keep legacy format for history)
            search_history = context.get("search_history", [])
            search_history.append({
                "search_context": search_ctx.to_dict(),
                "timestamp": inputs["timestamp"],
                "turn": context["turn_count"],
                "results_count": len(search_results) if search_performed else 0,
                "context_change": context_changed
            })

            context["search_history"] = search_history[-CONTEXT_RETENTION_POLICIES["search_context"]["max_history_size"]:]

            # Legacy: current_search is already set by set_search_context()
            # context["current_search"] = search_context  # REMOVED - handled by set_search_context()

            # Update active task for multi-turn tracking
            _update_active_task(state, search_ctx.to_dict(), intent, context["turn_count"])

            # Reset shown companies if context changed
            if context_changed:
                logger.info(f"[{thread_id}] Context change detected - Resetting shown companies")
                context["shown_companies"] = []
                context["shown_company_names"] = []  # Changed from set() to list for JSON serialization

            context["search_context_age"] = 0
        
    elif intent == "get_more_results":
        # CONTINUATION - Keep existing search context
        logger.info(f"[{thread_id}] CONTINUATION - Preserving search context")

        # REFACTORED: Read existing SearchContext and write it back to ensure consistency
        search_ctx = get_search_context(state)

        if search_ctx.is_empty():
            logger.warning(f"[{thread_id}] No current search for continuation - creating fallback")
            # Create fallback SearchContext from whatever we can find
            search_ctx = SearchContext(
                industry=normalized.get("target_industry") or extracted.get("target_industry") or sticky_context.get("industry"),
                location=normalized.get("location") or extracted.get("location") or sticky_context.get("location"),
                role=normalized.get("current_role") or extracted.get("current_role"),
                company_type=normalized.get("target_company_type") or extracted.get("target_company_type"),
                turn_number=context["turn_count"],
                source="get_more_results"
            )

        # Write SearchContext (dual-writes to current_search)
        set_search_context(state, search_ctx)

        context["search_context_age"] = context.get("search_context_age", 0) + 1
        
    elif intent == "refine_search":
        # REFINEMENT - Merge new criteria with existing
        logger.info(f"[{thread_id}] REFINEMENT - Merging search criteria")
        
        current_search = context.get("current_search", {})
        if current_search:
            continuation_metadata = inputs.get("continuation_metadata", {})
            merged_search = _merge_search_criteria_with_preservation(
                current_search, normalized, extracted, current_message, thread_id, continuation_metadata
            )
            # Note: set_search_context() below handles dual-write to both locations
            search_ctx = SearchContext(
                industry=merged_search.get("industry"),
                location=merged_search.get("location"),
                role=merged_search.get("role"),
                company_type=merged_search.get("company_type"),
                company_name=merged_search.get("company_name"),
                remote_friendly=merged_search.get("remote_friendly"),
                skills=merged_search.get("skills", []),
                turn_number=context["turn_count"],
                source=intent
            )
            set_search_context(state, search_ctx)

            context["shown_companies"] = []
            context["shown_company_names"] = []  # Changed from set() to list for JSON serialization
            context["search_context_age"] = 0
        else:
            # REFACTORED: Use SearchContext for refinement fallback
            search_ctx = SearchContext(
                industry=normalized.get("target_industry") or extracted.get("target_industry") or sticky_context.get("industry"),
                location=normalized.get("location") or extracted.get("location") or sticky_context.get("location"),
                role=normalized.get("current_role") or extracted.get("current_role"),
                company_type=normalized.get("target_company_type") or extracted.get("target_company_type"),
                company_name=normalized.get("company") or extracted.get("company"),
                remote_friendly=normalized.get("remote_friendly") or extracted.get("remote_friendly"),
                skills=normalized.get("target_skills", []) or extracted.get("target_skills", []),
                turn_number=context["turn_count"],
                source=intent
            )
            set_search_context(state, search_ctx)

    elif intent == "share_info":
        # Handle share_info containing company search criteria
        has_company_search_criteria = (
            extracted.get("target_industry") or 
            extracted.get("location") or 
            extracted.get("target_company_type") or
            normalized.get("target_industry") or 
            normalized.get("location") or 
            normalized.get("target_company_type")
        )
        
        if has_company_search_criteria:
            logger.info(f"[{thread_id}] share_info contains company search criteria - creating search context")
            
            previous_search = context.get("current_search") or {}
            context_changed = _detect_search_context_change(previous_search, normalized, extracted, thread_id)
            
            if context_changed:
                context["force_fresh_search"] = True
                logger.info(f"[{thread_id}] CONTEXT CHANGE DETECTED - Setting force_fresh_search=True")
            else:
                context["force_fresh_search"] = False
            
            # REFACTORED: Use SearchContext for share_info with search criteria
            search_ctx = SearchContext(
                industry=normalized.get("target_industry") or extracted.get("target_industry") or sticky_context.get("industry"),
                location=normalized.get("location") or extracted.get("location") or sticky_context.get("location"),
                role=normalized.get("current_role") or extracted.get("current_role"),
                company_type=normalized.get("target_company_type") or extracted.get("target_company_type"),
                company_name=normalized.get("company") or extracted.get("company"),
                remote_friendly=normalized.get("remote_friendly") or extracted.get("remote_friendly"),
                skills=normalized.get("target_skills", []) or extracted.get("target_skills", []),
                turn_number=context["turn_count"],
                source=intent
            )

            # Save SearchContext
            set_search_context(state, search_ctx)

            # Add to search history (keep legacy format)
            search_history = context.get("search_history", [])
            search_history.append({
                "search_context": search_ctx.to_dict(),
                "timestamp": inputs["timestamp"],
                "turn": context["turn_count"],
                "results_count": 0,
                "context_change": context_changed,
                "intent": "share_info_with_search"
            })

            context["search_history"] = search_history[-CONTEXT_RETENTION_POLICIES["search_context"]["max_history_size"]:]
            # context["current_search"] = search_context  # REMOVED - handled by set_search_context()
            
            if context_changed:
                context["shown_companies"] = []
                context["shown_company_names"] = []  # Changed from set() to list for JSON serialization

            context["search_context_age"] = 0
    
    # Update shown companies if we have new results
    if search_performed and search_results:
        _update_shown_companies(context, search_results, thread_id)
    
    # Cleanup old search contexts
    if context.get("search_context_age", 0) > CONTEXT_RETENTION_POLICIES["search_context"]["max_age_turns"]:
        logger.info(f"[{thread_id}] Search context aged out - marking for cleanup")
        context["context_warnings"].append("search_context_aged")
    
    return context

# ============================================
# CONTEXT REFINEMENT DETECTION - REMOVED
# ============================================
# NOTE: _is_context_refinement() was removed as part of architectural refactor.
# Turn classification is now done in extraction.py using turn_utils.classify_turn_structural()
# which provides a SINGLE SOURCE OF TRUTH.
#
# context_memory.py now reads from state["extraction_metadata"]["turn_classification"]
# and uses helper functions like is_refinement_turn(), is_continuation_turn(), etc.
#
# See: graph/nodes/turn_utils.py for turn classification logic.
# ============================================

# ============================================
# CONTEXT PRESERVATION DURING MERGES - NEW
# ============================================

def _merge_search_criteria_with_preservation(existing: Dict, normalized: Dict, extracted: Dict,
                                             message: str, thread_id: str, continuation_metadata: Dict = None) -> Dict[str, Any]:
    """
    ENHANCED: Merge search criteria with intelligent preservation rules and continuation context

    Key logic:
    - Industry switch: PRESERVE location and company_type
    - Location change: PRESERVE industry and company_type
    - Size change: PRESERVE industry and location
    - Continuation logic: Use metadata to guide preservation strategy
    """

    # Handle continuation metadata for sequential context management
    if continuation_metadata and continuation_metadata.get('is_continuation'):
        return _merge_with_continuation_metadata(existing, normalized, extracted, message, thread_id, continuation_metadata)

    merged = (existing or {}).copy()
    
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

        # NOTE: Recruiter reset removed - caller should handle state side effects
        # This function is now pure: takes inputs, returns merged dict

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

        # NOTE: Recruiter reset removed - caller should handle state side effects
        # This function is now pure: takes inputs, returns merged dict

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

        # FIX: Add other additive fields (salary, visa, language) for multi-turn accumulation
        ADDITIVE_FIELDS = ["min_salary", "max_salary", "visa_sponsorship", "working_language", "remote_friendly"]
        for field in ADDITIVE_FIELDS:
            new_val = normalized.get(field) or extracted.get(field)
            if new_val:
                merged[field] = new_val
                logger.info(f"[{thread_id}]   ✅ Added {field}: {new_val}")
            elif existing.get(field):
                merged[field] = existing[field]
                logger.info(f"[{thread_id}]   ✅ Preserved {field}: {existing[field]}")
    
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
            merged["size_filter"] = existing["company_type"]

        # FIX: Add other additive fields (salary, visa, language) for multi-turn accumulation
        ADDITIVE_FIELDS = ["min_salary", "max_salary", "visa_sponsorship", "working_language", "remote_friendly"]
        for field in ADDITIVE_FIELDS:
            new_val = normalized.get(field) or extracted.get(field)
            if new_val:
                merged[field] = new_val
                logger.info(f"[{thread_id}]   ✅ Added {field}: {new_val}")
            elif not merged.get(field) and existing.get(field):
                merged[field] = existing[field]
                logger.info(f"[{thread_id}]   ✅ Preserved {field}: {existing[field]}")
    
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

# ============================================
# HELPER FUNCTIONS (KEEP ALL EXISTING)
# ============================================

def _create_search_context(normalized: Dict, extracted: Dict, previous_context: Dict = None, sticky_context: Dict = None) -> Dict[str, Any]:
    """
    Create a new search context from normalized and extracted fields

    STEP 1.2: Added sticky_context parameter for multi-turn context preservation
    Priority order: normalized > extracted > sticky_context > previous_context
    """

    search_context = previous_context.copy() if previous_context else {}

    # STEP 1.2: Get sticky values for fallback
    sticky = sticky_context or {}

    for field in ["target_industry", "location", "target_company_type", "company", "skills", "company_size"]:
        # Priority: normalized > extracted > sticky_context
        value = normalized.get(field) or extracted.get(field)

        # STEP 1.2: Fallback to sticky_context for industry/location
        if not value and field == "target_industry" and sticky.get("industry"):
            value = sticky["industry"]
            logger.info(f"🔄 STICKY_CONTEXT: Using sticky industry '{value}' for current_search")
        elif not value and field == "location" and sticky.get("location"):
            value = sticky["location"]
            logger.info(f"🔄 STICKY_CONTEXT: Using sticky location '{value}' for current_search")

        if value:
            if field == "target_industry":
                search_context["industry"] = value
            elif field == "target_company_type":
                search_context["company_type"] = value
            elif field == "company":
                search_context["company_name"] = value
            elif field == "company_size":
                search_context["company_type"] = value
                search_context["size_filter"] = value
            elif field == "skills":
                existing_skills = search_context.get("skills", [])
                new_skills = value if isinstance(value, list) else [value]
                if isinstance(existing_skills, list):
                    merged_skills = list(set(existing_skills + new_skills))
                    search_context["skills"] = merged_skills
                else:
                    search_context["skills"] = new_skills
            else:
                search_context[field] = value

    if "created_at" not in search_context:
        search_context["created_at"] = datetime.now().isoformat()
    search_context["last_updated"] = datetime.now().isoformat()
    search_context["search_type"] = "user_initiated" if not previous_context else "refined"

    return search_context

def _create_fallback_search_context() -> Dict[str, Any]:
    """Create a fallback search context when none exists"""
    return {
        "industry": "Technology",
        "search_type": "fallback",
        "created_at": datetime.now().isoformat()
    }

def _detect_search_context_change(previous_search: Dict, normalized_fields: Dict, extracted_fields: Dict, thread_id: str) -> bool:
    """
    Detect if the new search represents a MAJOR context change (industry or location change).

    NOTE: Adding filters like company_type (e.g., "startup only") is NOT a context change.
    Sticky context should preserve industry/location while allowing filter refinements.
    """

    if not previous_search:
        return True

    new_industry = normalized_fields.get("target_industry") or extracted_fields.get("target_industry")
    new_location = normalized_fields.get("location") or extracted_fields.get("location")

    previous_industry = previous_search.get("industry")
    previous_location = previous_search.get("location")

    context_changed = False
    change_reasons = []

    # ✅ FIXED: Only detect MAJOR context changes (industry or location)
    # Adding filters (company_type) is NOT a context change

    # Industry change detection - only if EXPLICITLY provided AND different
    if new_industry and previous_industry:
        if _safe_lower(new_industry) != _safe_lower(previous_industry):
            context_changed = True
            change_reasons.append(f"industry: '{previous_industry}' → '{new_industry}'")

    # Location change detection - only if EXPLICITLY provided AND different
    if new_location and previous_location:
        if _safe_lower(new_location) != _safe_lower(previous_location):
            context_changed = True
            change_reasons.append(f"location: '{previous_location}' → '{new_location}'")

    # ❌ REMOVED: Company type changes are refinements, not context changes
    # This allows "startup only please" to ADD a filter without clearing industry context

    if context_changed:
        logger.info(f"[{thread_id}] Search context change detected: {', '.join(change_reasons)}")
    else:
        logger.info(f"[{thread_id}] No major context change - preserving sticky context")

    return context_changed

def _safe_lower(value):
    """Safely convert value to lowercase string"""
    if value is None:
        return ""
    if isinstance(value, list):
        return " ".join(str(item) for item in value).lower().strip()
    return str(value).lower().strip()

def _update_shown_companies(context: Dict[str, Any], new_companies: List[Dict], thread_id: str):
    """Update the list of shown companies with deduplication"""

    shown_companies = context.get("shown_companies", [])
    # Load as list (JSON-serializable), convert to set for deduplication
    shown_names_list = context.get("shown_company_names", [])
    shown_names = set(shown_names_list) if isinstance(shown_names_list, list) else set()

    new_count = 0
    for company in new_companies:
        name = _safe_lower(company.get("name", ""))
        if name and name not in shown_names:
            shown_companies.append(company)
            shown_names.add(name)
            new_count += 1

    context["shown_companies"] = shown_companies
    # Store as list for JSON serialization (set() is not JSON-serializable)
    context["shown_company_names"] = list(shown_names)
    
    logger.debug(f"[{thread_id}] Updated shown companies: +{new_count} new, {len(shown_companies)} total")

# ============================================
# USER PROFILE & DIMENSIONS
# ============================================

async def _update_user_profile(current_profile: Dict, inputs: Dict[str, Any], context: Dict[str, Any], thread_id: str) -> Dict[str, Any]:
    """Update user profile with intelligent conflict resolution"""
    
    extracted = inputs["extracted_fields"]
    normalized = inputs["normalized_fields"]
    
    if not extracted and not normalized:
        return current_profile
    
    logger.debug(f"[{thread_id}] Updating user profile")
    
    updated_profile = current_profile.copy()
    
    profile_fields = {
        "current_role": normalized.get("current_role") or extracted.get("current_role"),
        # "career_goal" removed - deprecated, using target_role instead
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
            field_priority = PROFILE_FIELD_PRIORITIES.get(field, 5)
            confidence = inputs.get("confidence", 0.5)
            
            if field_priority >= 7 and confidence >= 0.8:
                updated_profile[field] = new_value
                conflicts_resolved.append(f"{field}: {existing_value} → {new_value}")
            elif field_priority < 7 and confidence >= 0.9:
                updated_profile[field] = new_value
                conflicts_resolved.append(f"{field}: {existing_value} → {new_value}")
        else:
            updated_profile[field] = new_value
    
    if conflicts_resolved:
        logger.info(f"[{thread_id}] Profile conflicts resolved: {conflicts_resolved}")
    
    profile_completeness = len([v for v in updated_profile.values() if v])
    context["user_engagement"]["profile_completeness"] = profile_completeness
    
    return updated_profile

def _update_dimensions(current_dimensions: Dict, inputs: Dict[str, Any], context: Dict[str, Any], thread_id: str) -> Dict[str, Any]:
    """Update dimensions with additive merging"""
    
    new_dimensions = inputs.get("new_dimensions", {})
    
    if not new_dimensions:
        return current_dimensions
    
    logger.debug(f"[{thread_id}] Merging dimensions")
    
    merged_dimensions = current_dimensions.copy()
    
    for dimension_name, dimension_data in new_dimensions.items():
        if dimension_name in merged_dimensions:
            existing_data = merged_dimensions[dimension_name]
            
            try:
                new_score = float(dimension_data.get('score', 0.0)) if not isinstance(dimension_data.get('score', 0.0), dict) else 0.0
                existing_score = float(existing_data.get('score', 0.0)) if not isinstance(existing_data.get('score', 0.0), dict) else 0.0
            except (ValueError, TypeError):
                new_score = 0.0
                existing_score = 0.0
            
            if new_score > 0.0:
                combined_score = min(1.0, existing_score + (new_score * 0.5))
                
                try:
                    existing_conf = float(existing_data.get('confidence', 0.0))
                    new_conf = float(dimension_data.get('confidence', 0.0))
                    max_confidence = max(existing_conf, new_conf)
                except (ValueError, TypeError):
                    max_confidence = 0.5
                
                merged_dimensions[dimension_name] = {
                    'score': combined_score,
                    'confidence': max_confidence,
                    'weight': dimension_data.get('weight', existing_data.get('weight', 1.0)),
                    'triggers': list(set(existing_data.get('triggers', []) + dimension_data.get('triggers', []))),
                    'accumulated_turns': existing_data.get('accumulated_turns', 1) + 1,
                    'last_updated': datetime.now().isoformat()
                }
        else:
            merged_dimensions[dimension_name] = dimension_data.copy()
            merged_dimensions[dimension_name]['accumulated_turns'] = 1
            merged_dimensions[dimension_name]['last_updated'] = datetime.now().isoformat()
    
    return merged_dimensions

# ============================================
# FLOW TRACKING & OPTIMIZATION
# ============================================

def _track_conversation_flow(context: Dict[str, Any], inputs: Dict[str, Any], thread_id: str) -> Dict[str, Any]:
    """Track conversation flow and detect anomalies"""
    
    intent = inputs["intent"]
    confidence = inputs["confidence"]
    turn_count = context["turn_count"]
    
    routing_decisions = context.get("routing_decisions", [])
    routing_decisions.append({
        "turn": turn_count,
        "intent": intent,
        "confidence": confidence,
        "timestamp": inputs["timestamp"]
    })
    context["routing_decisions"] = routing_decisions[-10:]
    
    # Anomaly detection
    anomalies = []
    
    recent_confidences = [d["confidence"] for d in routing_decisions[-3:]]
    if len(recent_confidences) >= 3 and all(c < 0.5 for c in recent_confidences):
        anomalies.append("repeated_low_confidence")
    
    recent_intents = [d["intent"] for d in routing_decisions[-5:]]
    if len(recent_intents) >= 4 and len(set(recent_intents)) <= 2:
        anomalies.append("conversation_loop")
    
    if anomalies:
        context["context_warnings"].extend(anomalies)
        logger.warning(f"[{thread_id}] Conversation anomalies detected: {anomalies}")
    
    return context

def _optimize_context_memory(context: Dict[str, Any], thread_id: str) -> Dict[str, Any]:
    """Optimize context memory by cleaning up old data"""
    
    optimizations_applied = []
    
    if isinstance(context.get("shown_company_names"), set):
        context["shown_company_names"] = list(context["shown_company_names"])
        optimizations_applied.append("serialized_sets")
    
    phase_history = context.get("phase_history", [])
    if len(phase_history) > 5:
        context["phase_history"] = phase_history[-5:]
        optimizations_applied.append("trimmed_phase_history")
    
    warnings = context.get("context_warnings", [])
    if len(warnings) > 10:
        context["context_warnings"] = warnings[-10:]
        optimizations_applied.append("trimmed_warnings")
    
    context["last_cleanup"] = datetime.now().isoformat()
    
    if optimizations_applied:
        logger.debug(f"[{thread_id}] Context optimizations: {optimizations_applied}")
    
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
        "memory_health_score": _calculate_memory_health_score(context, profile)
    }

def _calculate_memory_health_score(context: Dict[str, Any], profile: Dict[str, Any]) -> float:
    """Calculate overall memory health score"""
    
    score = 1.0
    
    warnings = len(context.get("context_warnings", []))
    if warnings > 5:
        score -= 0.1 * (warnings - 5)
    
    context_size = len(json.dumps(context))
    if context_size > 10000:
        score -= 0.2
    
    profile_fields = len([v for v in profile.values() if v])
    if profile_fields >= 5:
        score += 0.1
    
    if "conversation_loop" in context.get("context_warnings", []):
        score -= 0.3
    
    return max(0.0, min(1.0, score))

# ============================================
# LOGGING FUNCTIONS
# ============================================

def _log_memory_inputs(inputs: Dict[str, Any], thread_id: str):
    """Log memory update inputs"""
    
    logger.info(f"[{thread_id}] MEMORY UPDATE:")
    logger.info(f"  Intent: {inputs['intent']} (confidence: {inputs['confidence']:.3f})")
    logger.info(f"  Extraction: {inputs['extraction_success']}")
    logger.info(f"  Search: {inputs['search_performed']}")

def _merge_with_continuation_metadata(existing: Dict, normalized: Dict, extracted: Dict,
                                      message: str, thread_id: str, continuation_metadata: Dict) -> Dict[str, Any]:
    """
    Merge search criteria using continuation metadata to guide preservation strategy.
    Implements Sonnet 4.5's sequential context solution.
    """
    merged = (existing or {}).copy()
    continuation_type = continuation_metadata.get('continuation_type')
    preserve_context = continuation_metadata.get('preserve_context', [])
    merge_strategy = continuation_metadata.get('merge_strategy', 'replace')

    logger.info(f"🔄 [{thread_id}] Applying continuation merge: {continuation_type} (strategy: {merge_strategy})")
    logger.info(f"🔄 [{thread_id}] Preserving context: {preserve_context}")

    if continuation_type == 'role_addition':
        # Preserve industry, location, company_size - only add role
        extracted_role = continuation_metadata.get('extracted_role')
        if extracted_role:
            merged['target_role'] = extracted_role
            logger.info(f"🔄 [{thread_id}] Added target_role: {extracted_role}")

    elif continuation_type == 'location_refinement':
        # Preserve industry, role, company_size - override location
        extracted_location = continuation_metadata.get('extracted_location')
        if extracted_location:
            merged['location'] = extracted_location
            logger.info(f"🔄 [{thread_id}] Overrode location: {extracted_location}")

    elif continuation_type == 'size_refinement':
        # Preserve industry, role, location - add size filters
        for field in ['target_company_type', 'company_size']:
            new_value = normalized.get(field) or extracted.get(field)
            if new_value:
                merged[field] = new_value
                logger.info(f"🔄 [{thread_id}] Updated {field}: {new_value}")

    elif continuation_type == 'industry_switch':
        # Only preserve role - switch industry context
        extracted_industry = continuation_metadata.get('extracted_industry')
        if extracted_industry:
            merged['target_industry'] = extracted_industry
            # Clear location and company_size for fresh industry context
            merged.pop('location', None)
            merged.pop('target_company_type', None)
            logger.info(f"🔄 [{thread_id}] Switched industry: {extracted_industry} (cleared location/size)")

    # Apply any additional extracted/normalized fields not covered by continuation logic
    for field, value in {**normalized, **extracted}.items():
        if field not in merged and value:
            merged[field] = value
            logger.info(f"🔄 [{thread_id}] Added additional field: {field} = {value}")

    # Set continuation flag for downstream nodes
    merged['is_continuation'] = True
    merged['continuation_metadata'] = continuation_metadata

    # Update timestamp
    merged['last_updated'] = datetime.now().isoformat()

    logger.info(f"🔄 [{thread_id}] Final merged search context: {merged}")
    return merged

def _log_memory_completion(context: Dict[str, Any], profile: Dict[str, Any], stats: Dict[str, Any], thread_id: str):
    """Log memory update completion"""
    
    current_phase = context.get("conversation_phase")
    phase_name = current_phase.value if hasattr(current_phase, 'value') else str(current_phase)
    
    logger.info(f"\n{'='*60}")
    logger.info(f"CONTEXT MEMORY SUMMARY")
    logger.info(f"Thread: {thread_id}")
    logger.info(f"Turn: {stats['turn_count']}")
    logger.info(f"Phase: {phase_name}")
    logger.info(f"Profile: {stats['profile_completeness']} fields")
    logger.info(f"Shown: {stats['shown_companies_count']} companies")
    logger.info(f"Health: {stats['memory_health_score']:.2f}")
    
    current_search = context.get("current_search")
    if current_search:
        logger.info(f"Search: {[k for k, v in current_search.items() if v and k not in ['created_at', 'last_updated']]}")

    logger.info(f"{'='*60}\n")


def _update_active_task(state: ConversationState, search_params: Dict[str, Any],
                       intent: str, turn: int):
    """
    Update active task with current search params for multi-turn tracking

    This enables ChatGPT-style task continuation:
    - New search → creates new task
    - Refinement/continuation → updates existing task
    - Task survives multiple turns for "show me more", "only remote ones", etc.

    Reference: IMPLEMENTATION_PLAN.md Target 2
    """
    thread_id = state.get("thread_id", "unknown")

    if intent not in ["search_companies", "get_more_results"]:
        return

    existing_task = state.get("active_task", {})

    if intent == "search_companies" or not existing_task:
        # New search task
        state["active_task"] = {
            "task_type": "search",
            "params": search_params.copy(),
            "status": "in_progress",
            "created_turn": turn,
            "last_updated": turn
        }
        logger.info(f"[{thread_id}] Created new active task: search at turn {turn}")
    else:
        # Update existing task (refinement/continuation)
        existing_task["params"].update(search_params)
        existing_task["last_updated"] = turn
        state["active_task"] = existing_task
        logger.info(f"[{thread_id}] Updated active task at turn {turn} (created at turn {existing_task.get('created_turn')})")