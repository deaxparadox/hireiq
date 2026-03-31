# backend/graph/nodes/hybrid_routing.py
"""
Hybrid routing system combining intent detection, semantic analysis, and trajectory inference
This replaces the traditional intent-only routing with contextual decision making
"""

from graph.state import ConversationState, ActionType
from core.metrics import track_node_execution
from core.routing_config import (
    SEARCH_INTENT_CONFIDENCE_THRESHOLD,
    CLARIFICATION_SCORE_MULTIPLIER_LOW_CONFIDENCE,
    UNCLEAR_INTENT_BASE_CLARIFICATION_SCORE,
    UNCLEAR_INTENT_HIGH_CONFIDENCE_THRESHOLD,
    UNCLEAR_INTENT_MAX_CLARIFICATION_SCORE,
    SEARCH_SCORE_MULTIPLIER_HIGH,
    RESPONSE_SCORE_MULTIPLIER,
)
from middleware.error_handler import get_error_handler
from core.search_context import get_search_context
from typing import Dict, Any, List, Optional
import logging
from datetime import datetime

logger = logging.getLogger(__name__)


# =============================================================================
# HARDENING: Safe accessor functions to prevent NoneType errors
# =============================================================================

def _safe_get_dict(value: Any, default: Optional[Dict] = None) -> Dict[str, Any]:
    """
    Safely get a dict value, returning default if value is None or not a dict.
    Prevents "'NoneType' object has no attribute 'get'" and "'str' object has no attribute 'get'" errors.
    """
    if value is None or not isinstance(value, dict):
        return default if default is not None else {}
    return value


def _safe_get_list(value: Any, default: Optional[list] = None) -> list:
    """
    Safely get a list value, returning default if value is None or not a list.
    """
    if value is None or not isinstance(value, list):
        return default if default is not None else []
    return value


def _safe_get_str(value: Any, default: str = "") -> str:
    """
    Safely get a string value, returning default if value is None or not a string.
    """
    if value is None:
        return default
    return str(value)


error_handler = get_error_handler("hybrid_routing")

# Enhanced routing weights - optimized based on performance analysis
ROUTING_WEIGHTS = {
    "intent_confidence": 0.25,      # Traditional intent detection
    "semantic_analysis": 0.20,      # Semantic pattern matching
    "action_inference": 0.20,       # Trajectory-based inference
    "context_state": 0.15,          # Current conversation state
    "turn_classification": 0.20     # Turn type (refinement/continuation/new_search)
}

# Dynamic confidence calibration system
CONFIDENCE_CALIBRATION = {
    # Base thresholds
    "high_confidence": 0.80,
    "medium_confidence": 0.60,
    "low_confidence": 0.40,
    "minimum_confidence": 0.25,
    
    # Quality-based adjustments
    "quality_multipliers": {
        "high_quality": 1.10,      # Boost confidence for high-quality analysis
        "good_quality": 1.00,      # Maintain confidence for good analysis
        "medium_quality": 0.90,    # Slight reduction for medium quality
        "low_quality": 0.75        # Significant reduction for low quality
    },
    
    # Agreement bonuses
    "agreement_bonuses": {
        "full_agreement": 0.15,     # All methods agree
        "partial_agreement": 0.08,  # Most methods agree
        "no_agreement": -0.05      # Methods disagree
    },
    
    # Context bonuses
    "context_bonuses": {
        "rich_context": 0.10,       # Lots of conversation context
        "some_context": 0.05,       # Some context available
        "minimal_context": 0.00,    # Limited context
        "no_context": -0.05        # First turn, no context
    }
}

# Enhanced intent to route mapping with confidence factors
ENHANCED_ROUTE_MAPPING = {
    # Core search intents
    "search_companies": {
        "primary_route": "search",
        "confidence_base": 0.85,
        "alternative_routes": ["clarification"],
        "context_requirements": []
    },
    "get_more_results": {
        "primary_route": "search",
        "confidence_base": 0.90,  # INCREASED: Higher confidence for continuation
        "alternative_routes": [],  # REMOVED: No fallback to response_generation
        "context_requirements": []  # REMOVED: Don't require strict previous_results check
    },
    
    # Information intents
    "share_info": {
        "primary_route": "response_generation",
        "confidence_base": 0.75,
        "alternative_routes": ["search"],  # Sometimes leads to search
        "context_requirements": []
    },
    "ask_clarification": {
        "primary_route": "clarification",
        "confidence_base": 0.85,
        "alternative_routes": ["response_generation"],
        "context_requirements": []
    },
    "view_profile": {
        "primary_route": "response_generation",
        "confidence_base": 0.80,
        "alternative_routes": ["clarification"],
        "context_requirements": []
    },
    
    # Action intents
    "generate_portfolio": {
        "primary_route": "response_generation",
        "confidence_base": 0.85,
        "alternative_routes": ["clarification"],
        "context_requirements": ["profile_data"]
    },
    "update_preferences": {
        "primary_route": "response_generation",
        "confidence_base": 0.80,
        "alternative_routes": ["search"],
        "context_requirements": []
    },
    
    # Conversational intents
    "greeting": {
        "primary_route": "response_generation",
        "confidence_base": 0.90,
        "alternative_routes": ["search"],  # Greeting often leads to search
        "context_requirements": []
    },
    "general_help": {
        "primary_route": "clarification",
        "confidence_base": 0.70,
        "alternative_routes": ["response_generation"],
        "context_requirements": []
    },
    
    # Mixed and unclear
    "mixed_intent": {
        "primary_route": "response_generation",  # Handle primary component
        "confidence_base": 0.60,
        "alternative_routes": ["search", "clarification"],
        "context_requirements": []
    },
    "unclear": {
        "primary_route": "clarification",
        "confidence_base": 0.40,
        "alternative_routes": ["search", "response_generation"],
        "context_requirements": []
    }
}

# Action to route mapping
# STRUCTURAL FIX (2024-12-14): Route FILTER to context_filter when we have shown_companies
# Previously all filter/refine actions went to search, causing fresh searches instead of filtering
ACTION_ROUTE_MAP = {
    ActionType.SEARCH: "search",
    ActionType.NEW_SEARCH: "search",
    ActionType.FILTER: "context_filter",  # FIXED: Route to context_filter to filter existing results
    ActionType.REFINE: "context_filter",  # FIXED: Refinements should filter, not search
    ActionType.CONTINUE: "search",  # Continue still needs search for "show me more"
    ActionType.REFERENCE: "enrichment",  # Reference queries go to enrichment first
    ActionType.CLARIFY: "clarification",
    ActionType.EXPLORE: "response_generation"
}

# Fallback routing rules (legacy intent-based as backup)
# STRUCTURAL FIX (2024-12-14): refine_search now routes to context_filter
FALLBACK_ROUTING_RULES = {
    "search_companies": {"route": "search", "confidence": 0.7},
    "get_more_results": {"route": "search", "confidence": 0.6},
    "refine_search": {"route": "context_filter", "confidence": 0.7},  # FIXED: Route to context_filter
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
        # Gather all decision inputs with enhanced metadata
        routing_inputs = _gather_enhanced_inputs(state)

        # Log inputs for debugging
        _log_routing_inputs(routing_inputs, thread_id)

        # Perform enhanced hybrid analysis with confidence calibration
        routing_analysis = _perform_enhanced_analysis(routing_inputs, thread_id, state)

        # Make final routing decision with quality assessment
        final_decision = _make_calibrated_decision(routing_analysis, routing_inputs, thread_id)

        # Validate and apply decision
        validated_decision = _validate_decision(final_decision, routing_inputs, state, thread_id)

        # Update state with routing results
        _apply_hybrid_decision(state, validated_decision, routing_analysis, thread_id)

        # Log final decision
        _log_final_decision(validated_decision, thread_id)

        return state

    except (ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; hybrid routing should only fall back on expected state/shape errors.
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

    # HARDENING: Use safe accessors to prevent NoneType errors
    extraction_metadata = _safe_get_dict(state.get("extraction_metadata"))
    conversation_context = _safe_get_dict(state.get("conversation_context"))
    active_context = _safe_get_dict(state.get("active_context"))
    profile = _safe_get_dict(state.get("profile"))

    # Safe list access for shown_companies and search_history
    shown_companies = _safe_get_list(conversation_context.get("shown_companies"))
    search_history = _safe_get_list(conversation_context.get("search_history"))

    return {
        # Traditional intent detection
        "intent_data": {
            "intent": extraction_metadata.get("intent", "unclear") or "unclear",
            "confidence": extraction_metadata.get("confidence", 0.0) or 0.0,
            "success": extraction_metadata.get("success", False) or False,
            "ambiguities": _safe_get_list(extraction_metadata.get("ambiguities"))
        },

        # Semantic analysis results - HARDENING: ensure it's a dict
        "semantic_data": _safe_get_dict(state.get("semantic_analysis")),

        # Action inference results - HARDENING: ensure it's a dict
        "action_data": _safe_get_dict(state.get("action_inference")),

        # Context state
        # STRUCTURAL FIX (2024-12-14): Read shown_companies from conversation_context (where post_search_context stores it)
        # Previously read from active_context which was stale/empty
        "context_data": {
            "conversation_context": conversation_context,
            "active_context": active_context,
            "trajectory": _safe_get_dict(state.get("trajectory")),
            "turn_count": conversation_context.get("turn_count", 0) or 0,
            "shown_companies": len(shown_companies),
            "has_search_history": len(search_history) > 0
        },

        # Current message and extracted fields
        "message_data": {
            "current_message": state.get("current_message", "") or "",
            "extracted_fields": _safe_get_dict(state.get("extracted_fields")),
            "normalized_fields": _safe_get_dict(state.get("normalized_fields"))
        },

        # User and session info
        "user_data": {
            "thread_id": state.get("thread_id"),
            "authenticated": state.get("authenticated", False) or False,
            "profile_completeness": len(profile)
        }
    }

def _perform_hybrid_analysis(inputs: Dict[str, Any], thread_id: str, state: ConversationState = None) -> Dict[str, Any]:
    """Perform multi-factor routing analysis"""

    logger.info(f"[{thread_id}] Starting hybrid routing analysis")

    # Analyze each decision factor
    factor_analyses = {
        "intent_analysis": _analyze_intent_factor(inputs["intent_data"], thread_id),
        "semantic_analysis": _analyze_semantic_factor(inputs["semantic_data"], thread_id),
        "action_analysis": _analyze_action_factor(inputs["action_data"], thread_id),
        "context_analysis": _analyze_context_factor(inputs["context_data"], thread_id),
        "turn_classification_analysis": _analyze_turn_classification_factor(state, inputs["context_data"], thread_id) if state else {}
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
    # Thresholds imported from core.routing_config
    if intent in ["search_companies", "get_more_results", "refine_search"]:
        route_preferences["search"] = route_preferences.get("search", 0) + (confidence * SEARCH_SCORE_MULTIPLIER_HIGH)
        route_preferences["clarification"] = (
            confidence * CLARIFICATION_SCORE_MULTIPLIER_LOW_CONFIDENCE
            if confidence < SEARCH_INTENT_CONFIDENCE_THRESHOLD
            else 0.0
        )

    elif intent in ["share_info", "ask_information", "conversation_flow"]:
        route_preferences["response_generation"] = route_preferences.get("response_generation", 0) + (confidence * RESPONSE_SCORE_MULTIPLIER)

    elif intent == "unclear":
        # CRITICAL FIX: Enhanced vague query handling - prioritize clarification for unclear intents
        # Base clarification score should be high for unclear intents
        base_clarification_score = max(UNCLEAR_INTENT_BASE_CLARIFICATION_SCORE, confidence * 0.95)
        route_preferences["clarification"] = base_clarification_score
        route_preferences["response_generation"] = confidence * 0.1  # Very low fallback
        route_preferences["search"] = 0.0  # NEVER search for unclear queries

        # If confidence is very high, it's definitely a vague query requiring clarification
        if confidence > UNCLEAR_INTENT_HIGH_CONFIDENCE_THRESHOLD:
            route_preferences["clarification"] = UNCLEAR_INTENT_MAX_CLARIFICATION_SCORE
            route_preferences["search"] = 0.0  # Absolutely no search
            route_preferences["response_generation"] = 0.05  # Minimal fallback
    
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

    # HARDENING: Ensure semantic_data is a dict
    semantic_data = _safe_get_dict(semantic_data)

    if not semantic_data:
        return {
            "factor_name": "semantic",
            "factor_confidence": 0.0,
            "factor_success": False,
            "route_preferences": {},
            "reasoning": ["no_semantic_analysis"]
        }

    # HARDENING: Use safe accessors for nested dicts
    action_signals = _safe_get_dict(semantic_data.get("action_signals"))
    suggested_action = _safe_get_str(action_signals.get("suggested_action"), "")
    confidence = action_signals.get("confidence", 0.0) or 0.0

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

    # Consider reference analysis - HARDENING: ensure it's a dict
    ref_analysis = _safe_get_dict(semantic_data.get("reference_analysis"))
    if ref_analysis.get("has_references", False):
        ref_confidence = ref_analysis.get("confidence", 0.0) or 0.0
        route_preferences["enrichment"] = route_preferences.get("enrichment", 0) + (ref_confidence * 0.7)
        reasoning.append(f"has_references: {ref_confidence:.2f}")

    # Pattern detection boost - HARDENING: ensure patterns is a list
    patterns = _safe_get_list(semantic_data.get("patterns_detected"))
    for pattern in patterns:
        pattern_str = _safe_get_str(pattern, "")
        if "filter" in pattern_str:
            route_preferences["search"] = route_preferences.get("search", 0) + 0.1
        elif "reference" in pattern_str:
            route_preferences["enrichment"] = route_preferences.get("enrichment", 0) + 0.1
        elif "continuation" in pattern_str:
            route_preferences["search"] = route_preferences.get("search", 0) + 0.1

    # HARDENING: ensure confidence_factors is a dict
    confidence_factors = _safe_get_dict(semantic_data.get("confidence_factors"))
    overall_confidence = confidence_factors.get("overall_confidence", 0.0) or 0.0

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

    # HARDENING: Ensure action_data is a dict
    action_data = _safe_get_dict(action_data)

    if not action_data or action_data.get("error"):
        return {
            "factor_name": "action_inference",
            "factor_confidence": 0.0,
            "factor_success": False,
            "route_preferences": {},
            "reasoning": ["no_action_inference"]
        }

    # HARDENING: Use safe accessors for nested dicts
    final_decision = _safe_get_dict(action_data.get("final_decision"))
    inferred_action = final_decision.get("action")
    confidence = final_decision.get("confidence", 0.0) or 0.0

    route_preferences = {}
    # HARDENING: Ensure reasoning is a list
    reasoning = _safe_get_list(final_decision.get("reasoning"))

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

def _analyze_turn_classification_factor(state: Dict[str, Any], context_data: Dict[str, Any], thread_id: str) -> Dict[str, Any]:
    """
    Analyze turn classification as a PRIMARY routing factor.

    This is the AUTHORITATIVE source for turn type (new_search vs refinement vs continuation).
    When turn_type is "refinement" and we have shown_companies, strongly prefer context_filter.

    This eliminates the need for post-hoc override blocks in routing.
    """
    # HARDENING: Ensure state and context_data are dicts
    state = _safe_get_dict(state)
    context_data = _safe_get_dict(context_data)

    extraction_metadata = _safe_get_dict(state.get("extraction_metadata"))
    turn_classification = _safe_get_dict(extraction_metadata.get("turn_classification"))
    turn_type = turn_classification.get("turn_type", "unknown") or "unknown"
    preserve_shown = turn_classification.get("preserve_shown", False) or False

    shown_companies = context_data.get("shown_companies", 0) or 0

    route_preferences = {}
    reasoning = []
    confidence = 0.0

    if turn_type == "refinement" and shown_companies > 0:
        # STRONG signal: User is refining existing results
        # Route to context_filter to filter shown companies without new DB query
        route_preferences["context_filter"] = 0.95  # Very high preference
        route_preferences["search"] = 0.3  # Lower preference for search
        reasoning.append(f"turn_type=refinement with {shown_companies} shown_companies -> context_filter")
        confidence = 0.9
        logger.info(f"[{thread_id}] Turn classification: refinement with results -> context_filter preferred")

    elif turn_type == "continuation" and shown_companies > 0:
        # User wants more of the same
        route_preferences["search"] = 0.7  # Continue searching with same criteria
        route_preferences["context_filter"] = 0.4
        reasoning.append(f"turn_type=continuation -> search (more results)")
        confidence = 0.7

    elif turn_type == "new_search":
        # Fresh search - go to search node
        route_preferences["search"] = 0.8
        reasoning.append("turn_type=new_search -> search")
        confidence = 0.8

    else:
        # Unknown or no classification - don't influence routing
        confidence = 0.0
        reasoning.append(f"turn_type={turn_type} - no strong preference")

    return {
        "factor_name": "turn_classification",
        "factor_confidence": confidence,
        "factor_success": turn_type != "unknown",
        "route_preferences": route_preferences,
        "reasoning": reasoning
    }

def _analyze_context_factor(context_data: Dict[str, Any], thread_id: str) -> Dict[str, Any]:
    """Analyze current context state factor"""
    
    shown_companies_data = context_data.get("shown_companies", [])
    # Handle both list and int (legacy) formats
    shown_companies = len(shown_companies_data) if isinstance(shown_companies_data, list) else shown_companies_data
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
        # No results - favor clarification over search for early conversation
        route_preferences["search"] = 0.4  # Reduced from 0.6
        route_preferences["clarification"] = 0.5  # Increased from 0.3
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

            # FIXED: Weight by both route preference and factor confidence
            # For high route preferences, factor confidence matters less
            if route_preference > 0.8:
                # High preference routes get boosted confidence
                effective_confidence = max(factor_confidence, 0.7)
            else:
                effective_confidence = factor_confidence

            weighted_contribution = factor_weight * route_preference * effective_confidence
            total_score += weighted_contribution

            if weighted_contribution > 0.01:  # Only log significant contributions
                logger.debug(f"[{thread_id}] {route}: {factor_name} contributed {weighted_contribution:.3f}")
        
        route_scores[route] = min(1.0, total_score)  # Cap at 1.0
    
    logger.info(f"[{thread_id}] Final route scores: {dict(sorted(route_scores.items(), key=lambda x: x[1], reverse=True))}")
    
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
    if best_score >= CONFIDENCE_CALIBRATION["high_confidence"]:
        method = "high_confidence_hybrid"
    elif best_score >= CONFIDENCE_CALIBRATION["medium_confidence"]:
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

def _validate_decision(decision: Dict[str, Any], inputs: Dict[str, Any], state: ConversationState, thread_id: str) -> Dict[str, Any]:
    """Validate routing decision and apply safety checks"""

    route = decision.get("route")
    confidence = decision.get("confidence", 0.0)

    # Safety checks
    adjustments = []

    # =========================================================================
    # EFFECTIVE_KEYS COMPUTATION: Sticky context keys overlaid with current-turn keys
    # This is the AUTHORITATIVE set of search criteria for routing decisions
    # =========================================================================
    sticky_context = state.get("active_context", {}).get("sticky_context", {}) or {}
    normalized_keys = state.get("normalized_keys", {}) or {}
    normalized_fields = state.get("normalized_fields", {}) or {}

    # Compute effective keys: current-turn keys take precedence, fall back to sticky
    effective_keys = {
        "target_industry": normalized_keys.get("target_industry") or sticky_context.get("normalized_keys", {}).get("target_industry"),
        # Story 4: location is value-based; no location key from normalized_keys.
        "location": normalized_fields.get("location") or sticky_context.get("location"),
    }

    # Also check normalized_fields for display values (fallback for legacy code)
    effective_fields = {
        "industry": normalized_fields.get("target_industry") or sticky_context.get("industry"),
        "location": normalized_fields.get("location") or sticky_context.get("location"),
    }

    # Store effective_keys in decision for tracing
    decision["effective_keys"] = effective_keys
    decision["effective_fields"] = effective_fields

    logger.info(f"[{thread_id}] 🔑 EFFECTIVE KEYS: {effective_keys}")
    logger.info(f"[{thread_id}] 🔑 EFFECTIVE FIELDS: {effective_fields}")

    # Minimum confidence check
    if confidence < CONFIDENCE_CALIBRATION["minimum_confidence"]:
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

    # STRUCTURAL FIX (2024-12-14): context_filter requires shown_companies
    # If no shown companies but route is context_filter, fall back to search
    if route == "context_filter" and context_data.get("shown_companies", 0) == 0:
        decision["route"] = "search"
        adjustments.append("context_filter_to_search_no_companies")
        logger.info(f"[{thread_id}] context_filter fallback to search - no shown_companies to filter")

    # If very early conversation and complex route, simplify
    if context_data.get("turn_count", 0) <= 1 and route not in ["search", "clarification", "response_generation"]:
        decision["route"] = "search" if confidence > 0.5 else "clarification"
        adjustments.append("simplified_for_early_conversation")

    # NOTE: Refinement routing is now handled by _analyze_turn_classification_factor()
    # as a PRIMARY routing factor. No post-hoc override needed.
    # The turn_classification_analysis factor gives 0.95 preference to context_filter
    # when turn_type="refinement" and shown_companies > 0.

    # =========================================================================
    # FIX: EFFECTIVE_KEYS-BASED VAGUE SEARCH CHECK
    # Use EFFECTIVE_KEYS (sticky + current-turn), not just current-turn SearchContext
    # This ensures refinements like "backend engineers" inherit industry from Turn 1
    # =========================================================================
    if route == "search" or route == "clarification":
        intent_data = inputs.get("intent_data", {})

        # Check if EFFECTIVE_KEYS has any actual search criteria
        has_industry = bool(effective_keys.get("target_industry") or effective_fields.get("industry"))
        has_location = bool(effective_keys.get("location") or effective_fields.get("location"))

        # Also check current-turn SearchContext for role/company_type/company_name
        search_ctx = get_search_context(state)
        has_role = bool(search_ctx.role)
        has_company_type = bool(search_ctx.company_type)
        has_company_name = bool(search_ctx.company_name)

        # Check for job-level constraints (visa, skills, career_level, etc.)
        # These are valid search criteria even without industry/location
        extracted = state.get("extracted_fields", {})
        has_visa = bool(extracted.get("visa_sponsorship") or extracted.get("visa"))
        has_skills = bool(extracted.get("skills"))
        has_career_level = bool(extracted.get("career_level"))
        has_work_arrangement = bool(extracted.get("work_arrangement") or extracted.get("remote"))

        has_any_criteria = (
            has_industry or has_location or has_role or
            has_company_type or has_company_name or
            has_visa or has_skills or has_career_level or has_work_arrangement
        )

        # Note: effective criteria for vague search detection
        logger.info(f"[{thread_id}] 🎯 EFFECTIVE CRITERIA CHECK:")
        logger.info(f"[{thread_id}]   has_industry={has_industry} (key={effective_keys.get('target_industry')}, field={effective_fields.get('industry')})")
        logger.info(f"[{thread_id}]   has_location={has_location} (key={effective_keys.get('location')}, field={effective_fields.get('location')})")
        logger.info(f"[{thread_id}]   has_role={has_role}, has_company_type={has_company_type}, has_company_name={has_company_name}")
        logger.info(f"[{thread_id}]   has_visa={has_visa}, has_skills={has_skills}, has_career_level={has_career_level}")
        logger.info(f"[{thread_id}]   has_any_criteria={has_any_criteria}")

        # CRITICAL FIX: If we have effective criteria (from sticky_context), route to SEARCH
        # This prevents false clarification on refinement turns like "backend engineers"
        if has_any_criteria and route == "clarification":
            # Override clarification with search if we have anchored criteria
            intent = intent_data.get("intent", "")
            if intent in ["search_companies", "get_more_results", "refine_search", "share_info"]:
                decision["route"] = "search"
                decision["confidence"] = max(decision.get("confidence", 0.5), 0.7)
                decision["method"] = decision.get("method", "") + "_effective_keys_override"
                adjustments.append("clarification_to_search_has_effective_keys")
                logger.info(f"[{thread_id}] 🚀 EFFECTIVE_KEYS OVERRIDE: Routing to SEARCH (has_industry={has_industry})")

        # Only force clarification if TRULY vague (no effective criteria at all)
        if not has_any_criteria and intent_data.get("intent") == "search_companies":
            decision["route"] = "clarification"
            decision["confidence"] = 0.8
            decision["method"] = decision.get("method", "") + "_missing_search_criteria"
            adjustments.append("search_to_clarification_no_criteria")
            logger.info(f"[{thread_id}] ⚠️ TRULY VAGUE: No effective criteria - forcing clarification")

    # =========================================================================
    # PHASE 3A: Key-failure penalty (2024-12-20)
    # If user PROVIDED a field but normalization couldn't map it to a key,
    # consider asking for clarification (e.g., "Clean Energee" misspelled).
    #
    # Guardrails:
    # 1. Only penalize if normalized_fields[X] exists AND normalized_keys[X] is None
    # 2. Don't penalize if field is missing entirely (user didn't provide it)
    # 3. Don't override high-confidence intent (>0.8) or if we have other criteria
    # 4. Only apply to search route (clarify unmapped terms before searching)
    # =========================================================================
    if route == "search" and confidence < 0.85:
        normalized_fields = state.get("normalized_fields", {})
        normalized_keys = state.get("normalized_keys", {})

        # Check for key lookup failures (user provided value but no key found)
        key_failures = []
        for field in ["target_industry", "current_role", "target_role"]:
            field_value = normalized_fields.get(field)
            field_key = normalized_keys.get(field)
            # User provided this field, but we couldn't map it to an ontology key
            if field_value and field_key is None:
                key_failures.append(field)

        # Only trigger clarification if:
        # - We have key failures
        # - We don't have other strong criteria (location, company_name)
        # - The failed field was explicitly mentioned (not inferred)
        if key_failures and not (has_location or has_company_name):
            decision["route"] = "clarification"
            decision["confidence"] = 0.75
            decision["method"] = decision.get("method", "") + "_key_lookup_failed"
            decision["key_failures"] = key_failures
            adjustments.append(f"search_to_clarification_key_failures:{','.join(key_failures)}")
            logger.info(f"[{thread_id}] 🔑 PHASE3A: Key lookup failed for {key_failures} - routing to clarification")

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
    shown_companies_data = context_data.get("shown_companies", [])
    shown_companies_count = len(shown_companies_data) if isinstance(shown_companies_data, list) else shown_companies_data
    if shown_companies_count > 0: quality_score += 0.1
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

    # HARDENING: Use safe accessors
    inputs = _safe_get_dict(inputs)
    intent_data = _safe_get_dict(inputs.get("intent_data"))
    context_data = _safe_get_dict(inputs.get("context_data"))

    logger.info(f"[{thread_id}] HYBRID ROUTING INPUTS:")
    confidence = intent_data.get('confidence', 0) or 0
    logger.info(f"  Intent: {intent_data.get('intent')} (confidence: {confidence:.2f})")
    logger.info(f"  Turn Count: {context_data.get('turn_count', 0) or 0}")
    logger.info(f"  Shown Companies: {context_data.get('shown_companies', 0) or 0}")
    logger.info(f"  Has Search History: {context_data.get('has_search_history', False) or False}")

    # HARDENING: Safe access to nested semantic_data
    semantic_data = _safe_get_dict(inputs.get("semantic_data"))
    if semantic_data:
        action_signals = _safe_get_dict(semantic_data.get("action_signals"))
        semantic_action = action_signals.get("suggested_action")
        if semantic_action:
            logger.info(f"  Semantic Suggestion: {semantic_action}")

    # HARDENING: Safe access to nested action_data
    action_data = _safe_get_dict(inputs.get("action_data"))
    if action_data:
        final_decision = _safe_get_dict(action_data.get("final_decision"))
        inferred_action = final_decision.get("action")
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

# Enhanced routing functions for structural improvements

def _gather_enhanced_inputs(state: ConversationState) -> Dict[str, Any]:
    """
    Enhanced input gathering with better metadata and quality assessment.
    Integrates with improved extraction and semantic analysis.
    """
    # Get basic inputs first
    basic_inputs = _gather_hybrid_inputs(state)

    # HARDENING: Use safe accessors for all state access
    extraction_metadata = _safe_get_dict(state.get("extraction_metadata"))
    enhanced_inputs = basic_inputs.copy()

    # Enhanced intent analysis
    enhanced_inputs["intent_analysis"] = {
        "intent": extraction_metadata.get("intent", "unclear") or "unclear",
        "confidence": extraction_metadata.get("confidence", 0.5) or 0.5,
        "quality": extraction_metadata.get("quality", "medium") or "medium",
        "method": extraction_metadata.get("method", "unknown") or "unknown",
        "agreement": extraction_metadata.get("agreement", False) or False,
        "calibration_factors": _safe_get_list(extraction_metadata.get("confidence_factors"))
    }

    # Enhanced semantic analysis - HARDENING: ensure semantic_analysis is a dict
    semantic_analysis = _safe_get_dict(state.get("semantic_analysis"))
    enhanced_inputs["semantic_analysis"] = {
        "patterns_detected": _safe_get_dict(semantic_analysis.get("patterns_detected")),
        "intent_validation": _safe_get_dict(semantic_analysis.get("intent_validation")),
        "action_signals": _safe_get_dict(semantic_analysis.get("action_signals")),
        "confidence_factors": _safe_get_dict(semantic_analysis.get("confidence_factors")),
        "reference_analysis": _safe_get_dict(semantic_analysis.get("reference_analysis"))
    }

    # Context richness assessment
    context = _safe_get_dict(state.get("conversation_context"))
    enhanced_inputs["context_richness"] = _assess_context_richness(context)

    return enhanced_inputs

def _perform_enhanced_analysis(routing_inputs: Dict[str, Any], thread_id: str, state: ConversationState = None) -> Dict[str, Any]:
    """
    Enhanced hybrid analysis with improved confidence calibration.
    Uses quality assessments and agreement factors.
    """
    # Perform basic analysis first
    basic_analysis = _perform_hybrid_analysis(routing_inputs, thread_id, state)
    
    # Add enhanced quality assessment
    enhanced_analysis = basic_analysis.copy()
    
    # Quality-based confidence adjustments
    intent_quality = routing_inputs.get("intent_analysis", {}).get("quality", "medium")
    quality_multiplier = CONFIDENCE_CALIBRATION["quality_multipliers"].get(intent_quality, 1.0)
    
    # Agreement-based adjustments
    agreement = routing_inputs.get("intent_analysis", {}).get("agreement", False)
    agreement_bonus = CONFIDENCE_CALIBRATION["agreement_bonuses"].get(
        "full_agreement" if agreement else "no_agreement", 0.0
    )
    
    # Context richness adjustments
    context_richness = routing_inputs.get("context_richness", "minimal_context")
    context_bonus = CONFIDENCE_CALIBRATION["context_bonuses"].get(context_richness, 0.0)
    
    # Apply calibration to each factor
    for factor_name, factor_data in enhanced_analysis.get("factor_analyses", {}).items():
        original_confidence = factor_data.get("factor_confidence", 0.5)
        
        # Apply quality multiplier
        adjusted_confidence = original_confidence * quality_multiplier
        
        # Apply bonuses
        adjusted_confidence += agreement_bonus + context_bonus
        
        # Ensure bounds
        adjusted_confidence = max(0.0, min(1.0, adjusted_confidence))
        
        factor_data["calibrated_confidence"] = adjusted_confidence
        factor_data["confidence_adjustments"] = {
            "quality_multiplier": quality_multiplier,
            "agreement_bonus": agreement_bonus,
            "context_bonus": context_bonus,
            "original_confidence": original_confidence
        }
    
    # Enhanced overall scoring
    enhanced_analysis["calibration_metadata"] = {
        "quality_assessment": intent_quality,
        "agreement_detected": agreement,
        "context_richness": context_richness,
        "total_adjustments": agreement_bonus + context_bonus
    }
    
    return enhanced_analysis

def _make_calibrated_decision(routing_analysis: Dict[str, Any], 
                             routing_inputs: Dict[str, Any], 
                             thread_id: str) -> Dict[str, Any]:
    """
    Make final routing decision with enhanced confidence calibration.
    Uses improved route mapping and quality assessment.
    """
    # Get basic decision first
    basic_decision = _make_final_decision(routing_analysis, routing_inputs, thread_id)
    
    # Enhanced route selection using new mapping
    intent = routing_inputs.get("intent_analysis", {}).get("intent", "unclear")
    
    if intent in ENHANCED_ROUTE_MAPPING:
        route_config = ENHANCED_ROUTE_MAPPING[intent]
        
        # Check context requirements
        context_met = _check_context_requirements(
            route_config.get("context_requirements", []),
            routing_inputs
        )
        
        if context_met:
            enhanced_route = route_config["primary_route"]
            base_confidence = route_config["confidence_base"]
            
            # Apply calibration from analysis
            calibration_metadata = routing_analysis.get("calibration_metadata", {})
            total_adjustments = calibration_metadata.get("total_adjustments", 0.0)
            quality_multiplier = calibration_metadata.get("quality_assessment", "medium")
            quality_mult = CONFIDENCE_CALIBRATION["quality_multipliers"].get(quality_multiplier, 1.0)
            
            final_confidence = min((base_confidence * quality_mult) + total_adjustments, 0.95)
            
            # Create enhanced decision
            enhanced_decision = {
                "route": enhanced_route,
                "confidence": final_confidence,
                "method": "enhanced_calibrated",
                "reasoning": basic_decision.get("reasoning", []) + [f"enhanced_mapping_{intent}"],
                "alternatives": {alt: 0.6 for alt in route_config.get("alternative_routes", [])},
                "quality_assessment": quality_multiplier,
                "confidence_breakdown": {
                    "base_confidence": base_confidence,
                    "quality_multiplier": quality_mult,
                    "adjustments": total_adjustments,
                    "final_confidence": final_confidence
                }
            }
            
            return enhanced_decision
    
    # Fallback to basic decision with minor enhancements
    enhanced_decision = basic_decision.copy()
    enhanced_decision["method"] = "enhanced_fallback"
    
    return enhanced_decision

def _assess_context_richness(context: Dict[str, Any]) -> str:
    """
    Assess the richness of conversation context for confidence calibration.
    """
    # HARDENING: Ensure context is a dict
    context = _safe_get_dict(context)

    score = 0

    # Conversation history
    turn_count = context.get("turn_count", 0) or 0
    if turn_count > 3:
        score += 3
    elif turn_count > 1:
        score += 1

    # Shown companies - HARDENING: ensure it's a list
    shown_companies = _safe_get_list(context.get("shown_companies"))
    if len(shown_companies) > 5:
        score += 2
    elif len(shown_companies) > 0:
        score += 1

    # Search history
    if context.get("last_search"):
        score += 1

    # Profile completeness - HARDENING: ensure it's a dict
    profile = _safe_get_dict(context.get("profile"))
    if len(profile) > 5:
        score += 2
    elif len(profile) > 0:
        score += 1

    # Map score to richness level
    if score >= 6:
        return "rich_context"
    elif score >= 3:
        return "some_context"
    elif score >= 1:
        return "minimal_context"
    else:
        return "no_context"

def _check_context_requirements(requirements: List[str], routing_inputs: Dict[str, Any]) -> bool:
    """
    Check if context requirements are met for enhanced routing.
    """
    if not requirements:
        return True

    # HARDENING: Use safe accessors
    routing_inputs = _safe_get_dict(routing_inputs)
    context_data = _safe_get_dict(routing_inputs.get("context_data"))
    semantic_data = _safe_get_dict(routing_inputs.get("semantic_analysis"))

    for requirement in requirements:
        if requirement == "previous_results":
            if not context_data.get("shown_companies"):
                return False
        elif requirement == "profile_data":
            if not routing_inputs.get("profile"):
                return False
        elif requirement == "search_history":
            if not context_data.get("has_search_history"):
                return False

    return True