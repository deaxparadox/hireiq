# backend/graph/nodes/routing.py
"""
Enhanced intelligent routing with comprehensive decision tracking and observability
Implements sophisticated routing logic with full audit trail
"""

from graph.state import ConversationState, ConversationPhase
from core.metrics import metrics_collector, track_node_execution
from middleware.error_handler import get_error_handler
from typing import Dict, Any, List, Tuple, Optional
import logging
import json
from datetime import datetime

# Configure detailed logging
logger = logging.getLogger(__name__)
error_handler = get_error_handler("routing")

# Routing decision thresholds
ROUTING_THRESHOLDS = {
    "high_confidence": 0.85,
    "medium_confidence": 0.65,
    "low_confidence": 0.45,
    "minimum_confidence": 0.25
}

# Intent-based routing rules
INTENT_ROUTING_RULES = {
    "search_companies": {
        "primary_route": "search",
        "requirements": ["has_search_criteria"],
        "fallback_route": "clarification",
        "clarification_type": "search_criteria"
    },
    # ADD THIS NEW RULE:
    "new_search": {
        "primary_route": "response_generation", 
        "requirements": [],  # No requirements needed
        "response_type": "new_search_acknowledgment"
    },
    "get_more_results": {
        "primary_route": "search",
        "requirements": ["has_previous_search"],
        "fallback_route": "response_generation",
        "response_type": "no_previous_search"
    },
    "refine_search": {
        "primary_route": "search",
        "requirements": ["has_previous_search", "has_refinement_criteria"],
        "fallback_route": "clarification",
        "clarification_type": "refinement_criteria"
    },
    "share_info": {
        "primary_route": "response_generation",
        "requirements": [],
        "response_type": "acknowledge_and_guide"
    },
    "ask_information": {
        "primary_route": "response_generation",
        "requirements": [],
        "response_type": "answer_question"
    },
    "conversation_flow": {
        "primary_route": "response_generation",
        "requirements": [],
        "response_type": "conversation_flow"
    },
    "unclear": {
        "primary_route": "clarification",
        "requirements": [],
        "clarification_type": "understand_intent"
    }
}

@track_node_execution("routing")
async def intelligent_routing(state: ConversationState) -> ConversationState:
    """
    Enhanced intelligent routing with comprehensive decision tracking
    
    Features:
    - Multi-factor routing decisions
    - Comprehensive audit trail
    - Confidence-based routing
    - Context-aware decision making
    - Fallback handling
    - Performance metrics
    """
    thread_id = state.get("thread_id", "unknown")
    
    logger.info(f"\n{'='*80}")
    logger.info(f"ROUTING NODE - INTELLIGENT DECISION ENGINE")
    logger.info(f"Thread ID: {thread_id}")
    logger.info(f"{'='*80}")
    
    try:
        # Gather routing inputs
        routing_context = _gather_routing_context(state)
        
        # Log routing context
        _log_routing_context(routing_context, thread_id)
        
        # Perform multi-factor routing analysis
        routing_decision = _perform_routing_analysis(routing_context, thread_id)
        
        # Validate routing decision
        validated_decision = _validate_routing_decision(routing_decision, routing_context, thread_id)
        
        # Apply routing decision to state
        _apply_routing_decision(state, validated_decision, thread_id)
        
        # Log final routing decision
        _log_routing_decision(validated_decision, thread_id)
        
        return state
        
    except Exception as e:
        error_id = error_handler.capture_error(
            e, 
            thread_id=thread_id,
            context={"stage": "routing_node"}
        )
        
        logger.error(f"[{thread_id}] Routing node error: {error_id}")
        
        # Graceful fallback
        state["next_action"] = "response_generation"
        state["routing_confidence"] = 0.0
        state["routing_decision"] = {
            "route": "response_generation",
            "reason": "error_fallback",
            "error_id": error_id
        }
        
        return state

def _gather_routing_context(state: ConversationState) -> Dict[str, Any]:
    """Gather comprehensive context for routing decisions"""
    
    metadata = state.get("extraction_metadata", {})
    extracted = state.get("extracted_fields", {})
    normalized = state.get("normalized_fields", {})
    context = state.get("conversation_context", {})
    profile = state.get("profile", {})

    # Check if this is a "new search" request
    current_message = state.get("current_message", "").lower()
    intent = metadata.get("intent", "unclear")
    
    # Override intent if user explicitly says "new search"
    if any(phrase in current_message for phrase in ["new search", "start over", "fresh search", "different search"]):
        intent = "new_search"
    
    return {
        # Extraction results
        "intent": intent,
        "confidence": metadata.get("confidence", 0.0),
        "confidence_level": metadata.get("confidence_level", "unknown"),
        "extraction_success": metadata.get("success", False),
        "reasoning": metadata.get("reasoning", ""),
        "ambiguities": metadata.get("ambiguities", []),
        "extraction_metadata": metadata,  # Pass full metadata for pattern detection
        
        # Entity information
        "extracted_fields": extracted,
        "normalized_fields": normalized,
        "has_search_criteria": _has_search_criteria(extracted, normalized),
        "has_company": _has_company(extracted, normalized),
        "has_refinement_criteria": _has_refinement_criteria(extracted, normalized),
        
        # Conversation context - FIX THIS LINE:
        "conversation_phase": context.get("conversation_phase", ConversationPhase.GREETING),
        "turn_count": context.get("turn_count", 0),
        # OLD (BROKEN): "has_previous_search": bool(context.get("last_search")),
        # NEW (FIXED): Check for current_search OR search_history
        "has_previous_search": bool(context.get("current_search")) or len(context.get("search_history", [])) > 0,
        "shown_companies": len(context.get("shown_companies", [])),
        "previous_intent": context.get("last_intent"),
        
        # User profile
        "profile_completeness": len(profile),
        "user_has_goals": bool(profile.get("career_goal")),
        "user_has_experience": bool(profile.get("years_experience")),
        
        # System state
        "thread_id": state.get("thread_id"),
        "current_message": current_message,  # Add current message for pattern analysis
        "timestamp": datetime.now().isoformat()
    }


def _perform_routing_analysis(context: Dict[str, Any], thread_id: str) -> Dict[str, Any]:
    """Perform comprehensive routing analysis using multiple factors"""
    
    logger.info(f"[{thread_id}] Starting routing analysis")
    
    intent = context["intent"]
    confidence = context["confidence"]
    
    # Get routing rule for intent
    routing_rule = INTENT_ROUTING_RULES.get(intent, INTENT_ROUTING_RULES["unclear"])
    
    logger.info(f"[{thread_id}] Intent: {intent} | Rule: {routing_rule['primary_route']}")
    
    # Check requirements for primary route
    requirements_met = _check_routing_requirements(
        routing_rule["requirements"], 
        context,
        thread_id
    )
    
    # Determine confidence factors
    confidence_factors = _calculate_confidence_factors(context, thread_id)
    
    # ENHANCED: Special handling for different search types
    if intent == "get_more_results" and requirements_met["all_met"]:
        # CONTINUATION: For continuation queries, if requirements are met, always use primary route
        # Don't let low confidence block valid continuations when context exists
        route = routing_rule["primary_route"]
        reason = "continuation_requirements_met"
        route_confidence = max(0.8, confidence)  # Boost confidence for valid continuations
        
        logger.info(f"[{thread_id}] Continuation route selected: {route} (confidence boosted to {route_confidence:.2f})")
        
    elif (intent == "search_companies" and 
          context.get("has_previous_search", False) and 
          _is_search_refinement(context, thread_id)):
        # REFINEMENT: This is a refinement of existing search, not a new search
        route = "search"
        reason = "search_refinement_detected"
        route_confidence = max(0.8, confidence)  # Boost confidence for valid refinements
        
        # Set refinement flag in state for downstream processing
        state["is_refinement"] = True
        state["refinement_type"] = "filter_existing_results"
        
        logger.info(f"[{thread_id}] Search refinement route selected: {route} (confidence boosted to {route_confidence:.2f})")
        
    elif requirements_met["all_met"] and confidence >= ROUTING_THRESHOLDS["minimum_confidence"]:
        # Primary route for other intents
        route = routing_rule["primary_route"]
        reason = "primary_route_requirements_met"
        route_confidence = min(confidence * confidence_factors["overall"], 1.0)
        
        logger.info(f"[{thread_id}] Primary route selected: {route}")
        
    else:
        # Fallback route
        route = routing_rule.get("fallback_route", "clarification")
        if not requirements_met["all_met"]:
            reason = f"requirements_not_met: {requirements_met['missing']}"
        else:
            reason = f"confidence_too_low: {confidence:.2f} < {ROUTING_THRESHOLDS['minimum_confidence']}"
        route_confidence = 0.7  # Standard fallback confidence
        
        logger.warning(f"[{thread_id}] Fallback route selected: {route} | Reason: {reason}")
    
    # Construct decision
    decision = {
        "route": route,
        "reason": reason,
        "confidence": route_confidence,
        "intent": intent,
        "requirements_analysis": requirements_met,
        "confidence_factors": confidence_factors,
        "routing_rule_used": routing_rule,
        "decision_timestamp": datetime.now().isoformat()
    }
    
    # Add route-specific parameters
    if route == "clarification":
        decision["clarification_type"] = routing_rule.get("clarification_type", "general")
    
    if route == "response_generation":
        decision["response_type"] = routing_rule.get("response_type", "general")
    
    return decision

def _check_routing_requirements(requirements: List[str], context: Dict[str, Any], thread_id: str) -> Dict[str, Any]:
    """Check if routing requirements are met"""
    
    results = {
        "all_met": True,
        "met": [],
        "missing": [],
        "details": {}
    }
    
    for requirement in requirements:
        met = False
        details = {}
        
        if requirement == "has_search_criteria":
            # Check if we have any search criteria
            extracted = context["extracted_fields"]
            normalized = context["normalized_fields"]
            
            criteria = [
                normalized.get("target_industry") or extracted.get("target_industry"),
                normalized.get("location") or extracted.get("location"),
                normalized.get("target_company_type") or extracted.get("target_company_type"),
                normalized.get("company") or extracted.get("company"),
                normalized.get("education") or extracted.get("education"),
                normalized.get("skills") or extracted.get("skills"),
                normalized.get("career_goal") or extracted.get("career_goal")
            ]
            
            met = any(criteria)
            details["available_criteria"] = [c for c in criteria if c]
            
        elif requirement == "has_previous_search":
            met = context.get("has_previous_search", False)
            details["has_current_search"] = bool(context.get("current_search"))
            details["search_history_count"] = len(context.get("search_history", []))
            
        elif requirement == "has_company":
            extracted = context["extracted_fields"]
            normalized = context["normalized_fields"]
            met = bool(normalized.get("company") or extracted.get("company"))
            details["company_mentioned"] = normalized.get("company") or extracted.get("company")
            
        elif requirement == "has_refinement_criteria":
            # Check if we have new criteria that differ from previous search
            met = context["has_search_criteria"]  # Simplified for now
            
        if met:
            results["met"].append(requirement)
        else:
            results["missing"].append(requirement)
            results["all_met"] = False
        
        results["details"][requirement] = details
    
    logger.debug(f"[{thread_id}] Requirements check: {len(results['met'])}/{len(requirements)} met")
    
    return results

def _calculate_confidence_factors(context: Dict[str, Any], thread_id: str) -> Dict[str, float]:
    """Calculate confidence adjustment factors"""
    
    factors = {
        "extraction_confidence": context["confidence"],
        "context_consistency": 1.0,
        "conversation_coherence": 1.0,
        "profile_alignment": 1.0,
        "overall": 1.0
    }
    
    # Context consistency factor
    if context["turn_count"] > 1:
        # Check if current intent aligns with conversation flow
        previous_intent = context.get("previous_intent")
        current_intent = context["intent"]
        
        # Intent transition matrix (simplified)
        valid_transitions = {
            "search_companies": ["refine_search", "get_more_results", "explore_company"],
            "share_info": ["search_companies"],
            "get_more_results": ["refine_search", "explore_company"],
            "refine_search": ["search_companies", "get_more_results"]
        }
        
        if previous_intent and previous_intent in valid_transitions:
            if current_intent in valid_transitions[previous_intent]:
                factors["context_consistency"] = 1.1  # Bonus for coherent flow
            elif current_intent == previous_intent:
                factors["context_consistency"] = 1.0  # Neutral for repetition
            else:
                factors["context_consistency"] = 0.9  # Slight penalty for unexpected transition
    
    # Conversation coherence factor
    phase = context.get("conversation_phase", ConversationPhase.GREETING)
    if isinstance(phase, ConversationPhase):
        phase_name = phase.value
    else:
        phase_name = str(phase)
    
    # Phase-intent alignment
    phase_intent_alignment = {
        "greeting": ["greeting", "share_info", "search_companies"],
        "gathering_info": ["share_info", "search_companies"],
        "searching": ["search_companies", "get_more_results", "refine_search"],
        "exploring_details": ["explore_company", "get_more_results", "search_companies"]
    }
    
    expected_intents = phase_intent_alignment.get(phase_name, [])
    if context["intent"] in expected_intents:
        factors["conversation_coherence"] = 1.1
    else:
        factors["conversation_coherence"] = 0.95
    
    # Profile alignment factor
    if context["profile_completeness"] > 0:
        factors["profile_alignment"] = 1.05  # Slight bonus for having profile info
    
    # Calculate overall factor
    factors["overall"] = (
        factors["extraction_confidence"] * 0.4 +
        factors["context_consistency"] * 0.25 +
        factors["conversation_coherence"] * 0.25 +
        factors["profile_alignment"] * 0.1
    )
    
    logger.debug(f"[{thread_id}] Confidence factors: overall={factors['overall']:.3f}")
    
    return factors

def _validate_routing_decision(decision: Dict[str, Any], context: Dict[str, Any], thread_id: str) -> Dict[str, Any]:
    """Validate and potentially adjust routing decision"""
    
    logger.debug(f"[{thread_id}] Validating routing decision: {decision['route']}")
    
    # Check for edge cases and potential adjustments
    adjustments = []
    
    # Edge case: Very low confidence extraction
    if context["confidence"] < ROUTING_THRESHOLDS["minimum_confidence"]:
        if decision["route"] == "search":
            decision["route"] = "clarification"
            decision["clarification_type"] = "low_confidence"
            decision["reason"] = "confidence_too_low"
            adjustments.append("Switched to clarification due to low confidence")
    
    # Edge case: Repeated failed attempts
    if context["turn_count"] > 5 and decision["route"] == "clarification":
        # After many turns, try to be more helpful
        decision["route"] = "response_generation"
        decision["response_type"] = "helpful_guidance"
        decision["reason"] = "too_many_clarifications"
        adjustments.append("Switched to helpful guidance after repeated clarifications")
    
    # Edge case: No profile but asking for specific searches
    if (decision["route"] == "search" and 
        context["profile_completeness"] == 0 and 
        context["intent"] == "search_companies"):
        # Could suggest gathering more info first, but let's allow search
        decision["confidence"] *= 0.9  # Slight confidence penalty
        adjustments.append("Reduced confidence due to missing profile")
    
    # Add adjustment history
    decision["adjustments"] = adjustments
    
    if adjustments:
        logger.info(f"[{thread_id}] Decision adjustments made: {adjustments}")
    
    return decision

def _apply_routing_decision(state: ConversationState, decision: Dict[str, Any], thread_id: str):
    """Apply routing decision to state"""
    
    route = decision["route"]
    
    # Set primary routing fields
    state["next_action"] = route
    state["routing_confidence"] = decision["confidence"]
    state["routing_decision"] = decision
    
    # Set route-specific fields
    if route == "clarification":
        clarification_type = decision.get("clarification_type", "general")
        state["clarification_needed"] = clarification_type
        logger.info(f"[{thread_id}] Clarification type set: {clarification_type}")
    
    elif route == "response_generation":
        response_type = decision.get("response_type", "general")
        state["response_type"] = response_type
        logger.info(f"[{thread_id}] Response type set: {response_type}")
    
    # Track routing decision in context
    context = state.get("conversation_context", {})
    context["last_routing_decision"] = decision
    context["last_intent"] = decision["intent"]
    state["conversation_context"] = context

def _has_search_criteria(extracted: Dict, normalized: Dict) -> bool:
    """Check if we have sufficient search criteria"""
    criteria = [
        normalized.get("target_industry") or extracted.get("target_industry"),
        normalized.get("location") or extracted.get("location"),
        normalized.get("target_company_type") or extracted.get("target_company_type"),
        normalized.get("company") or extracted.get("company")
    ]
    return any(criteria)

def _has_company(extracted: Dict, normalized: Dict) -> bool:
    """Check if a company was mentioned"""
    return bool(normalized.get("company") or extracted.get("company"))

def _has_refinement_criteria(extracted: Dict, normalized: Dict) -> bool:
    """Check if refinement criteria are present"""
    # For now, same as search criteria - could be more sophisticated
    return _has_search_criteria(extracted, normalized)

def _is_search_refinement(context: Dict[str, Any], thread_id: str) -> bool:
    """
    Detect if this is a search refinement based on patterns and context
    """
    current_message = context.get("current_message", "").lower()
    
    # Get pattern detection results from extraction metadata if available
    extraction_metadata = context.get("extraction_metadata", {})
    pattern_result = extraction_metadata.get("pattern_detection")
    
    # Check if pattern detection marked this as refinement
    if pattern_result and pattern_result.get("is_refinement"):
        logger.info(f"[{thread_id}] Pattern detection marked as refinement: {pattern_result.get('pattern_matched')}")
        return True
    
    # Fallback: Check for refinement patterns manually
    refinement_patterns = [
        "filter", "just", "only", "narrow", "focus on", "limit to", "specifically",
        "just the", "only the", "filter for", "narrow down to", "concentrate on",
        "just show", "only show", "filter to", "restrict to", "prefer"
    ]
    
    location_refinement_patterns = [
        "in amsterdam", "in london", "in berlin", "in paris", "in toronto",
        "amsterdam location", "london location", "berlin location"
    ]
    
    has_refinement_pattern = any(pattern in current_message for pattern in refinement_patterns)
    has_location_refinement = any(pattern in current_message for pattern in location_refinement_patterns)
    
    if has_refinement_pattern or has_location_refinement:
        logger.info(f"[{thread_id}] Manual pattern detection found refinement indicators")
        return True
    
    # Also check if user has new criteria but previous search exists
    # This handles cases where LLM detected refinement intent but patterns didn't catch it
    has_search_criteria = context.get("has_search_criteria", False)
    has_previous_search = context.get("has_previous_search", False)
    shown_companies = context.get("shown_companies", 0)
    
    if has_search_criteria and has_previous_search and shown_companies > 0:
        # Additional semantic check - if new criteria is location-only with existing industry search
        extracted = context.get("extracted_fields", {})
        normalized = context.get("normalized_fields", {})
        
        new_location = normalized.get("location") or extracted.get("location")
        new_industry = normalized.get("target_industry") or extracted.get("target_industry")
        
        # If only location is specified and we have previous search context, likely refinement
        if new_location and not new_industry:
            logger.info(f"[{thread_id}] Location-only criteria with existing search context - treating as refinement")
            return True
    
    return False

def _log_routing_context(context: Dict[str, Any], thread_id: str):
    """Log comprehensive routing context"""
    
    logger.info(f"[{thread_id}] ROUTING CONTEXT:")
    logger.info(f"  Intent: {context['intent']} (confidence: {context['confidence']:.3f})")
    logger.info(f"  Extraction Success: {context['extraction_success']}")
    logger.info(f"  Turn Count: {context['turn_count']}")
    logger.info(f"  Phase: {context['conversation_phase']}")
    logger.info(f"  Has Search Criteria: {context['has_search_criteria']}")
    logger.info(f"  Has Previous Search: {context['has_previous_search']}")
    logger.info(f"  Profile Completeness: {context['profile_completeness']} fields")
    
    if context['extracted_fields']:
        logger.info(f"  Extracted: {list(context['extracted_fields'].keys())}")
    
    if context['ambiguities']:
        logger.warning(f"  Ambiguities: {context['ambiguities']}")

def _log_routing_decision(decision: Dict[str, Any], thread_id: str):
    """Log final routing decision with full details"""
    
    logger.info(f"\n{'='*60}")
    logger.info(f"ROUTING DECISION SUMMARY")
    logger.info(f"Thread ID: {thread_id}")
    logger.info(f"Route: {decision['route']}")
    logger.info(f"Reason: {decision['reason']}")
    logger.info(f"Confidence: {decision['confidence']:.3f}")
    logger.info(f"Intent: {decision['intent']}")
    
    if decision.get("clarification_type"):
        logger.info(f"Clarification Type: {decision['clarification_type']}")
    
    if decision.get("response_type"):
        logger.info(f"Response Type: {decision['response_type']}")
    
    requirements = decision["requirements_analysis"]
    logger.info(f"Requirements Met: {len(requirements['met'])}/{len(requirements['met']) + len(requirements['missing'])}")
    
    if requirements['missing']:
        logger.warning(f"Missing Requirements: {requirements['missing']}")
    
    if decision.get("adjustments"):
        logger.info(f"Adjustments Made: {decision['adjustments']}")
    
    logger.info(f"{'='*60}\n")