# backend/graph/nodes/hybrid_routing.py
"""
Hybrid routing system combining intent detection, semantic analysis, and trajectory inference
This replaces the traditional intent-only routing with contextual decision making
"""

from graph.state import ConversationState, ActionType, ConversationPhase
from core.metrics import track_node_execution
from middleware.error_handler import get_error_handler
from typing import Dict, Any, List, Tuple, Optional, Union
import logging
import json
from datetime import datetime

logger = logging.getLogger(__name__)
error_handler = get_error_handler("hybrid_routing")

# Hybrid routing weights - how much each factor contributes to final decision
ROUTING_WEIGHTS = {
    "intent_confidence": 0.30,      # Traditional intent detection
    "semantic_analysis": 0.25,      # Semantic pattern matching 
    "action_inference": 0.25,       # Trajectory-based inference
    "context_state": 0.20          # Current conversation state
}

# Confidence thresholds for routing decisions
CONFIDENCE_THRESHOLDS = {
    "high_confidence": 0.80,
    "medium_confidence": 0.60,
    "low_confidence": 0.40,
    "minimum_confidence": 0.25
}

# Action to route mapping
ACTION_ROUTE_MAP = {
    ActionType.SEARCH: "search",
    ActionType.NEW_SEARCH: "search", 
    ActionType.FILTER: "search",  # Filter is implemented as search with existing context
    ActionType.REFINE: "search",
    ActionType.CONTINUE: "search",
    ActionType.REFERENCE: "enrichment",  # Reference queries go to enrichment first
    ActionType.CLARIFY: "clarification",
    ActionType.EXPLORE: "response_generation"
}

# Fallback routing rules (legacy intent-based as backup)
FALLBACK_ROUTING_RULES = {
    "search_companies": {"route": "search", "confidence": 0.7},
    "get_more_results": {"route": "search", "confidence": 0.6},
    "refine_search": {"route": "search", "confidence": 0.6},
    "share_info": {"route": "response_generation", "confidence": 0.5},
    "ask_information": {"route": "response_generation", "confidence": 0.5},
    "conversation_flow": {"route": "response_generation", "confidence": 0.4},
    "unclear": {"route": "clarification", "confidence": 0.3}
}

@track_node_execution("hybrid_routing")
async def hybrid_intelligent_routing(state: ConversationState) -> ConversationState:
    """
    Hybrid routing that combines multiple decision factors:
    1. Traditional intent detection (30%)
    2. Semantic analysis patterns (25%) 
    3. Action inference from trajectory (25%)
    4. Current context state (20%)
    
    This provides more robust routing than intent-only approaches
    """
    thread_id = state.get("thread_id", "unknown")
    
    logger.info(f"\n{'='*80}")
    logger.info(f"HYBRID ROUTING - MULTI-FACTOR DECISION ENGINE")
    logger.info(f"Thread ID: {thread_id}")
    logger.info(f"{'='*80}")
    
    try:
        # Gather all decision inputs
        routing_inputs = _gather_hybrid_inputs(state)
        
        # Log inputs for debugging
        _log_routing_inputs(routing_inputs, thread_id)
        
        # Perform hybrid routing analysis
        routing_analysis = _perform_hybrid_analysis(routing_inputs, thread_id)
        
        # Make final routing decision
        final_decision = _make_final_decision(routing_analysis, routing_inputs, thread_id)
        
        # Validate and apply decision
        validated_decision = _validate_decision(final_decision, routing_inputs, thread_id)
        
        # Update state with routing results
        _apply_hybrid_decision(state, validated_decision, routing_analysis, thread_id)
        
        # Log final decision
        _log_final_decision(validated_decision, thread_id)
        
        return state
        
    except Exception as e:
        error_id = error_handler.capture_error(
            e, 
            thread_id=thread_id,
            context={"stage": "hybrid_routing"}
        )
        
        logger.error(f"[{thread_id}] Hybrid routing error: {error_id}")
        
        # Emergency fallback
        state["next_action"] = "response_generation"
        state["routing_confidence"] = 0.2
        state["routing_decision"] = {
            "route": "response_generation",
            "method": "error_fallback",
            "error_id": error_id,
            "confidence": 0.2
        }
        
        return state

def _gather_hybrid_inputs(state: ConversationState) -> Dict[str, Any]:
    """Gather inputs from all decision factors"""
    
    return {
        # Traditional intent detection
        "intent_data": {
            "intent": state.get("extraction_metadata", {}).get("intent", "unclear"),
            "confidence": state.get("extraction_metadata", {}).get("confidence", 0.0),
            "success": state.get("extraction_metadata", {}).get("success", False),
            "ambiguities": state.get("extraction_metadata", {}).get("ambiguities", [])
        },
        
        # Semantic analysis results
        "semantic_data": state.get("semantic_analysis", {}),
        
        # Action inference results  
        "action_data": state.get("action_inference", {}),
        
        # Context state
        "context_data": {
            "conversation_context": state.get("conversation_context", {}),
            "active_context": state.get("active_context", {}),
            "trajectory": state.get("trajectory", {}),
            "turn_count": state.get("conversation_context", {}).get("turn_count", 0),
            "shown_companies": len(state.get("active_context", {}).get("shown_companies", [])),
            "has_search_history": len(state.get("conversation_context", {}).get("search_history", [])) > 0
        },
        
        # Current message and extracted fields
        "message_data": {
            "current_message": state.get("current_message", ""),
            "extracted_fields": state.get("extracted_fields", {}),
            "normalized_fields": state.get("normalized_fields", {})
        },
        
        # User and session info
        "user_data": {
            "thread_id": state.get("thread_id"),
            "authenticated": state.get("authenticated", False),
            "profile_completeness": len(state.get("profile", {}))
        }
    }

def _perform_hybrid_analysis(inputs: Dict[str, Any], thread_id: str) -> Dict[str, Any]:
    """Perform multi-factor routing analysis"""
    
    logger.info(f"[{thread_id}] Starting hybrid routing analysis")
    
    # Analyze each decision factor
    factor_analyses = {
        "intent_analysis": _analyze_intent_factor(inputs["intent_data"], thread_id),
        "semantic_analysis": _analyze_semantic_factor(inputs["semantic_data"], thread_id),
        "action_analysis": _analyze_action_factor(inputs["action_data"], thread_id),
        "context_analysis": _analyze_context_factor(inputs["context_data"], thread_id)
    }
    
    # Calculate weighted scores for each possible route
    route_scores = _calculate_weighted_scores(factor_analyses, thread_id)
    
    # Determine quality metrics
    analysis_quality = _assess_analysis_quality(factor_analyses, inputs)
    
    return {
        "factor_analyses": factor_analyses,
        "route_scores": route_scores,
        "analysis_quality": analysis_quality,
        "timestamp": datetime.now().isoformat()
    }

def _analyze_intent_factor(intent_data: Dict[str, Any], thread_id: str) -> Dict[str, Any]:
    """Analyze traditional intent detection factor"""
    
    intent = intent_data.get("intent", "unclear")
    confidence = intent_data.get("confidence", 0.0)
    success = intent_data.get("success", False)
    
    # Map intent to route preferences
    route_preferences = {}
    
    if intent in FALLBACK_ROUTING_RULES:
        rule = FALLBACK_ROUTING_RULES[intent]
        route_preferences[rule["route"]] = confidence * rule["confidence"]
    
    # Add alternative routes based on intent
    if intent in ["search_companies", "get_more_results", "refine_search"]:
        route_preferences["search"] = route_preferences.get("search", 0) + (confidence * 0.8)
        route_preferences["clarification"] = confidence * 0.2 if confidence < 0.5 else 0.0
        
    elif intent in ["share_info", "ask_information", "conversation_flow"]:
        route_preferences["response_generation"] = route_preferences.get("response_generation", 0) + (confidence * 0.9)
        
    elif intent == "unclear":
        route_preferences["clarification"] = confidence * 0.8
        route_preferences["response_generation"] = confidence * 0.2
    
    logger.debug(f"[{thread_id}] Intent analysis: {intent} -> {route_preferences}")
    
    return {
        "factor_name": "intent",
        "factor_confidence": confidence,
        "factor_success": success,
        "route_preferences": route_preferences,
        "reasoning": [f"intent={intent}", f"confidence={confidence:.2f}"]
    }

def _analyze_semantic_factor(semantic_data: Dict[str, Any], thread_id: str) -> Dict[str, Any]:
    """Analyze semantic analysis factor"""
    
    if not semantic_data:
        return {
            "factor_name": "semantic",
            "factor_confidence": 0.0,
            "factor_success": False,
            "route_preferences": {},
            "reasoning": ["no_semantic_analysis"]
        }
    
    action_signals = semantic_data.get("action_signals", {})
    suggested_action = action_signals.get("suggested_action", "")
    confidence = action_signals.get("confidence", 0.0)
    
    route_preferences = {}
    reasoning = []
    
    # Map semantic action to routes
    if suggested_action in ["search", "filter", "refine"]:
        route_preferences["search"] = confidence * 0.9
        reasoning.append(f"semantic_suggests_search: {confidence:.2f}")
        
    elif suggested_action == "continuation":
        route_preferences["search"] = confidence * 0.8
        reasoning.append(f"semantic_suggests_continuation: {confidence:.2f}")
        
    elif suggested_action == "reference":
        route_preferences["enrichment"] = confidence * 0.9
        route_preferences["response_generation"] = confidence * 0.3
        reasoning.append(f"semantic_suggests_reference: {confidence:.2f}")
        
    elif suggested_action == "clarification":
        route_preferences["clarification"] = confidence * 0.9
        reasoning.append(f"semantic_suggests_clarification: {confidence:.2f}")
    
    # Consider reference analysis
    ref_analysis = semantic_data.get("reference_analysis", {})
    if ref_analysis.get("has_references", False):
        ref_confidence = ref_analysis.get("confidence", 0.0)
        route_preferences["enrichment"] = route_preferences.get("enrichment", 0) + (ref_confidence * 0.7)
        reasoning.append(f"has_references: {ref_confidence:.2f}")
    
    # Pattern detection boost
    patterns = semantic_data.get("patterns_detected", [])
    for pattern in patterns:
        if "filter" in pattern:
            route_preferences["search"] = route_preferences.get("search", 0) + 0.1
        elif "reference" in pattern:
            route_preferences["enrichment"] = route_preferences.get("enrichment", 0) + 0.1
        elif "continuation" in pattern:
            route_preferences["search"] = route_preferences.get("search", 0) + 0.1
    
    overall_confidence = semantic_data.get("confidence_factors", {}).get("overall_confidence", 0.0)
    
    logger.debug(f"[{thread_id}] Semantic analysis: {suggested_action} -> {route_preferences}")
    
    return {
        "factor_name": "semantic",
        "factor_confidence": overall_confidence,
        "factor_success": bool(semantic_data),
        "route_preferences": route_preferences,
        "reasoning": reasoning
    }

def _analyze_action_factor(action_data: Dict[str, Any], thread_id: str) -> Dict[str, Any]:
    """Analyze action inference factor"""
    
    if not action_data or action_data.get("error"):
        return {
            "factor_name": "action_inference",
            "factor_confidence": 0.0,
            "factor_success": False,
            "route_preferences": {},
            "reasoning": ["no_action_inference"]
        }
    
    final_decision = action_data.get("final_decision", {})
    inferred_action = final_decision.get("action")
    confidence = final_decision.get("confidence", 0.0)
    
    route_preferences = {}
    reasoning = final_decision.get("reasoning", [])
    
    # Map inferred action to routes
    if inferred_action:
        action_type = inferred_action if isinstance(inferred_action, ActionType) else None
        
        if action_type and action_type in ACTION_ROUTE_MAP:
            preferred_route = ACTION_ROUTE_MAP[action_type]
            route_preferences[preferred_route] = confidence * 0.9
            reasoning.append(f"inferred_action: {action_type.value if action_type else inferred_action}")
        
        # Add secondary preferences
        if action_type in [ActionType.SEARCH, ActionType.NEW_SEARCH, ActionType.FILTER, ActionType.REFINE]:
            route_preferences["search"] = route_preferences.get("search", 0) + (confidence * 0.8)
        elif action_type == ActionType.REFERENCE:
            route_preferences["enrichment"] = route_preferences.get("enrichment", 0) + (confidence * 0.9)
        elif action_type == ActionType.CLARIFY:
            route_preferences["clarification"] = route_preferences.get("clarification", 0) + (confidence * 0.9)
    
    logger.debug(f"[{thread_id}] Action analysis: {inferred_action} -> {route_preferences}")
    
    return {
        "factor_name": "action_inference", 
        "factor_confidence": confidence,
        "factor_success": bool(final_decision),
        "route_preferences": route_preferences,
        "reasoning": reasoning
    }

def _analyze_context_factor(context_data: Dict[str, Any], thread_id: str) -> Dict[str, Any]:
    """Analyze current context state factor"""
    
    shown_companies = context_data.get("shown_companies", 0)
    has_search_history = context_data.get("has_search_history", False)
    turn_count = context_data.get("turn_count", 0)
    
    route_preferences = {}
    reasoning = []
    
    # Context-based routing preferences
    if shown_companies > 0:
        # Has results - favor continuation, filtering, or exploration
        route_preferences["search"] = 0.4  # Can continue searching
        route_preferences["enrichment"] = 0.3  # Can explore results
        route_preferences["response_generation"] = 0.2  # Can discuss results
        reasoning.append(f"has_shown_companies: {shown_companies}")
    else:
        # No results - favor new search or clarification
        route_preferences["search"] = 0.6
        route_preferences["clarification"] = 0.3
        reasoning.append("no_shown_companies")
    
    if has_search_history:
        # Has search history - can refine or continue
        route_preferences["search"] = route_preferences.get("search", 0) + 0.2
        reasoning.append("has_search_history")
    
    if turn_count <= 2:
        # Early conversation - favor search or gathering info
        route_preferences["search"] = route_preferences.get("search", 0) + 0.2
        route_preferences["clarification"] = route_preferences.get("clarification", 0) + 0.1
        reasoning.append(f"early_conversation: turn_{turn_count}")
    elif turn_count >= 5:
        # Established conversation - favor continuation or exploration
        route_preferences["enrichment"] = route_preferences.get("enrichment", 0) + 0.1
        route_preferences["response_generation"] = route_preferences.get("response_generation", 0) + 0.1
        reasoning.append(f"established_conversation: turn_{turn_count}")
    
    # Calculate overall context confidence
    context_confidence = min(1.0, (
        (0.3 if shown_companies > 0 else 0.1) +
        (0.2 if has_search_history else 0.0) +
        (0.1 * min(turn_count, 5) / 5)  # Turn count contribution
    ))
    
    logger.debug(f"[{thread_id}] Context analysis: {reasoning} -> {route_preferences}")
    
    return {
        "factor_name": "context",
        "factor_confidence": context_confidence,
        "factor_success": True,
        "route_preferences": route_preferences,
        "reasoning": reasoning
    }

def _calculate_weighted_scores(factor_analyses: Dict[str, Any], thread_id: str) -> Dict[str, float]:
    """Calculate weighted scores for each possible route"""
    
    # Collect all possible routes
    all_routes = set()
    for analysis in factor_analyses.values():
        all_routes.update(analysis.get("route_preferences", {}).keys())
    
    if not all_routes:
        all_routes = ["search", "clarification", "response_generation", "enrichment"]
    
    # Calculate weighted scores
    route_scores = {}
    
    for route in all_routes:
        total_score = 0.0
        
        for factor_name, analysis in factor_analyses.items():
            weight_key = factor_name.replace("_analysis", "")
            if weight_key in ["intent", "semantic", "action"]:
                weight_key = weight_key + "_confidence" if weight_key == "intent" else weight_key + "_analysis"
                if weight_key == "intent_confidence": weight_key = "intent_confidence"
                elif weight_key == "semantic_analysis": weight_key = "semantic_analysis"  
                elif weight_key == "action_analysis": weight_key = "action_inference"
                elif weight_key == "context_analysis": weight_key = "context_state"
            
            factor_weight = ROUTING_WEIGHTS.get(weight_key, 0.0)
            route_preference = analysis.get("route_preferences", {}).get(route, 0.0)
            factor_confidence = analysis.get("factor_confidence", 0.0)
            
            # Weight by both route preference and factor confidence
            weighted_contribution = factor_weight * route_preference * factor_confidence
            total_score += weighted_contribution
            
            if weighted_contribution > 0.01:  # Only log significant contributions
                logger.debug(f"[{thread_id}] {route}: {factor_name} contributed {weighted_contribution:.3f}")
        
        route_scores[route] = min(1.0, total_score)  # Cap at 1.0
    
    logger.info(f"[{thread_id}] Final route scores: {{k: f'{v:.3f}' for k, v in sorted(route_scores.items(), key=lambda x: x[1], reverse=True)}}")
    
    return route_scores

def _make_final_decision(analysis: Dict[str, Any], inputs: Dict[str, Any], thread_id: str) -> Dict[str, Any]:
    """Make final routing decision based on analysis"""
    
    route_scores = analysis.get("route_scores", {})
    
    if not route_scores:
        # Emergency fallback
        return {
            "route": "response_generation",
            "confidence": 0.3,
            "method": "emergency_fallback",
            "reasoning": ["no_route_scores"]
        }
    
    # Find best route
    best_route = max(route_scores.keys(), key=lambda r: route_scores[r])
    best_score = route_scores[best_route]
    
    # Check for ties or close decisions
    sorted_routes = sorted(route_scores.items(), key=lambda x: x[1], reverse=True)
    close_alternatives = [r for r, s in sorted_routes[1:3] if best_score - s < 0.1]
    
    # Build reasoning from factor analyses
    reasoning = []
    factor_analyses = analysis.get("factor_analyses", {})
    
    for factor_name, factor_analysis in factor_analyses.items():
        if factor_analysis.get("factor_success", False):
            factor_reasoning = factor_analysis.get("reasoning", [])
            reasoning.extend([f"{factor_name}: {r}" for r in factor_reasoning[:2]])  # Top 2 reasons per factor
    
    # Determine decision method
    if best_score >= CONFIDENCE_THRESHOLDS["high_confidence"]:
        method = "high_confidence_hybrid"
    elif best_score >= CONFIDENCE_THRESHOLDS["medium_confidence"]:
        method = "medium_confidence_hybrid"
    else:
        method = "low_confidence_hybrid"
    
    return {
        "route": best_route,
        "confidence": best_score,
        "method": method,
        "reasoning": reasoning,
        "alternatives": {r: s for r, s in sorted_routes[1:4]},  # Top 3 alternatives
        "all_scores": route_scores
    }

def _validate_decision(decision: Dict[str, Any], inputs: Dict[str, Any], thread_id: str) -> Dict[str, Any]:
    """Validate routing decision and apply safety checks"""
    
    route = decision.get("route")
    confidence = decision.get("confidence", 0.0)
    
    # Safety checks
    adjustments = []
    
    # Minimum confidence check
    if confidence < CONFIDENCE_THRESHOLDS["minimum_confidence"]:
        decision["route"] = "clarification"
        decision["confidence"] = 0.4
        decision["method"] = decision.get("method", "") + "_low_confidence_override"
        adjustments.append("switched_to_clarification_due_to_low_confidence")
    
    # Context safety checks
    context_data = inputs.get("context_data", {})
    
    # If no shown companies but route is enrichment, switch to search
    if route == "enrichment" and context_data.get("shown_companies", 0) == 0:
        decision["route"] = "search"
        adjustments.append("enrichment_to_search_no_companies")
    
    # If very early conversation and complex route, simplify
    if context_data.get("turn_count", 0) <= 1 and route not in ["search", "clarification", "response_generation"]:
        decision["route"] = "search" if confidence > 0.5 else "clarification"
        adjustments.append("simplified_for_early_conversation")
    
    # Record adjustments
    if adjustments:
        decision["adjustments"] = adjustments
        logger.info(f"[{thread_id}] Decision adjustments: {adjustments}")
    
    return decision

def _apply_hybrid_decision(state: ConversationState, decision: Dict[str, Any], 
                         analysis: Dict[str, Any], thread_id: str):
    """Apply hybrid routing decision to state"""
    
    route = decision["route"]
    confidence = decision["confidence"]
    
    # Set primary routing fields
    state["next_action"] = route
    state["routing_confidence"] = confidence
    
    # Enhanced routing decision metadata
    state["routing_decision"] = {
        "route": route,
        "confidence": confidence,
        "method": decision.get("method"),
        "reasoning": decision.get("reasoning", []),
        "alternatives": decision.get("alternatives", {}),
        "all_scores": decision.get("all_scores", {}),
        "adjustments": decision.get("adjustments", []),
        "analysis_quality": analysis.get("analysis_quality", "unknown"),
        "decision_timestamp": datetime.now().isoformat()
    }
    
    # Set route-specific state fields
    if route == "clarification":
        state["clarification_needed"] = "hybrid_routing_clarification"
    elif route == "response_generation":
        state["response_type"] = "contextual_response"
    elif route == "search":
        # Preserve search context information for the search node
        pass
    elif route == "enrichment":
        # Set up for enrichment processing
        state["enrichment_type"] = "reference_based"
    
    logger.info(f"[{thread_id}] Applied routing decision: {route} (confidence: {confidence:.3f})")

def _assess_analysis_quality(factor_analyses: Dict[str, Any], inputs: Dict[str, Any]) -> str:
    """Assess overall quality of the hybrid analysis"""
    
    quality_score = 0.0
    
    # Factor success rates
    successful_factors = sum(1 for a in factor_analyses.values() if a.get("factor_success", False))
    quality_score += (successful_factors / len(factor_analyses)) * 0.4
    
    # Average factor confidence
    confidences = [a.get("factor_confidence", 0.0) for a in factor_analyses.values()]
    avg_confidence = sum(confidences) / len(confidences) if confidences else 0.0
    quality_score += avg_confidence * 0.3
    
    # Context richness
    context_data = inputs.get("context_data", {})
    if context_data.get("shown_companies", 0) > 0: quality_score += 0.1
    if context_data.get("has_search_history", False): quality_score += 0.1
    if context_data.get("turn_count", 0) > 0: quality_score += 0.1
    
    if quality_score >= 0.8:
        return "high"
    elif quality_score >= 0.6:
        return "medium"
    elif quality_score >= 0.4:
        return "low"
    else:
        return "very_low"

def _log_routing_inputs(inputs: Dict[str, Any], thread_id: str):
    """Log routing inputs for debugging"""
    
    intent_data = inputs.get("intent_data", {})
    context_data = inputs.get("context_data", {})
    
    logger.info(f"[{thread_id}] HYBRID ROUTING INPUTS:")
    logger.info(f"  Intent: {intent_data.get('intent')} (confidence: {intent_data.get('confidence', 0):.2f})")
    logger.info(f"  Turn Count: {context_data.get('turn_count', 0)}")
    logger.info(f"  Shown Companies: {context_data.get('shown_companies', 0)}")
    logger.info(f"  Has Search History: {context_data.get('has_search_history', False)}")
    
    if inputs.get("semantic_data"):
        semantic_action = inputs["semantic_data"].get("action_signals", {}).get("suggested_action")
        if semantic_action:
            logger.info(f"  Semantic Suggestion: {semantic_action}")
    
    if inputs.get("action_data"):
        inferred_action = inputs["action_data"].get("final_decision", {}).get("action")
        if inferred_action:
            action_name = inferred_action.value if isinstance(inferred_action, ActionType) else str(inferred_action)
            logger.info(f"  Inferred Action: {action_name}")

def _log_final_decision(decision: Dict[str, Any], thread_id: str):
    """Log final routing decision"""
    
    logger.info(f"\n{'='*60}")
    logger.info(f"HYBRID ROUTING DECISION")
    logger.info(f"Thread ID: {thread_id}")
    logger.info(f"Route: {decision['route']}")
    logger.info(f"Confidence: {decision['confidence']:.3f}")
    logger.info(f"Method: {decision.get('method', 'unknown')}")
    
    reasoning = decision.get("reasoning", [])
    if reasoning:
        logger.info(f"  Key Reasoning: {', '.join(reasoning[:3])}")  # Top 3 reasons
    
    alternatives = decision.get("alternatives", {})
    if alternatives:
        top_alts = list(alternatives.items())[:2]
        logger.info(f"  Alternatives: {', '.join([f'{r}:{s:.2f}' for r, s in top_alts])}")
    
    adjustments = decision.get("adjustments", [])
    if adjustments:
        logger.info(f"  Adjustments: {', '.join(adjustments)}")
    
    logger.info(f"{'='*60}\n")