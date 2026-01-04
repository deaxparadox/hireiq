# backend/graph/nodes/action_inference.py
"""
Action inference node for trajectory-based decision making
Analyzes conversation trajectory and context to infer optimal user action
"""

from graph.state import ConversationState, ActionType, initialize_trajectory, initialize_active_context
from graph.state import update_trajectory, get_recent_trajectory, get_context_summary
from core.metrics import track_node_execution
from middleware.error_handler import get_error_handler
import logging
from typing import Dict, Any
from datetime import datetime

logger = logging.getLogger(__name__)
error_handler = get_error_handler("action_inference")

# Action inference weights and thresholds
ACTION_WEIGHTS = {
    "trajectory_consistency": 0.30,
    "context_richness": 0.25,
    "semantic_signals": 0.25,
    "temporal_patterns": 0.20
}

CONFIDENCE_THRESHOLDS = {
    "high_confidence": 0.80,
    "medium_confidence": 0.60,
    "low_confidence": 0.40
}

# Action pattern definitions
ACTION_PATTERNS = {
    ActionType.SEARCH: {
        "trajectory_indicators": ["search", "find", "looking", "companies"],
        "context_requirements": ["new_topic", "different_industry", "clear_criteria"],
        "temporal_patterns": ["first_interaction", "topic_change"],
        "confidence_boost": 0.2
    },
    ActionType.FILTER: {
        "trajectory_indicators": ["filter", "narrow", "specific", "only"],
        "context_requirements": ["has_shown_companies", "refinement_criteria"],
        "temporal_patterns": ["after_search", "refinement_sequence"],
        "confidence_boost": 0.3
    },
    ActionType.CONTINUE: {
        "trajectory_indicators": ["more", "additional", "continue", "next"],
        "context_requirements": ["has_shown_companies", "same_context"],
        "temporal_patterns": ["consistent_requests", "pagination_pattern"],
        "confidence_boost": 0.25
    },
    ActionType.REFERENCE: {
        "trajectory_indicators": ["this", "that", "like", "similar"],
        "context_requirements": ["has_shown_companies", "reference_detected"],
        "temporal_patterns": ["recent_results", "exploration_phase"],
        "confidence_boost": 0.35
    },
    ActionType.REFINE: {
        "trajectory_indicators": ["refine", "adjust", "change", "different"],
        "context_requirements": ["has_search_history", "modification_criteria"],
        "temporal_patterns": ["iterative_refinement", "context_evolution"],
        "confidence_boost": 0.2
    },
    ActionType.NEW_SEARCH: {
        "trajectory_indicators": ["new", "different", "start", "fresh"],
        "context_requirements": ["context_change", "topic_switch"],
        "temporal_patterns": ["topic_change", "restart_pattern"],
        "confidence_boost": 0.4
    }
}

@track_node_execution("action_inference")
async def infer_action_from_trajectory(state: ConversationState) -> ConversationState:
    """
    Infer optimal action based on conversation trajectory and context
    
    This node analyzes:
    - Recent conversation trajectory (last N interactions)
    - Current active context (shown companies, filters, etc.)
    - Semantic analysis from previous node
    - Temporal patterns in user behavior
    
    Returns enhanced state with inferred action and confidence
    """
    thread_id = state.get("thread_id", "unknown")
    
    logger.info(f"\n{'='*80}")
    logger.info(f"ACTION INFERENCE - TRAJECTORY ANALYSIS")
    logger.info(f"Thread ID: {thread_id}")
    logger.info(f"{'='*80}")
    
    try:
        # Initialize trajectory and active context if needed
        if not state.get("trajectory"):
            state["trajectory"] = initialize_trajectory()
        
        if not state.get("active_context"):
            state["active_context"] = initialize_active_context()
        
        # Update trajectory with current interaction
        # HARDENING: Use safe dict access for extraction_metadata (could be string/None)
        extraction_metadata = _safe_dict_get(state, "extraction_metadata", {})
        current_intent = extraction_metadata.get("intent", "unclear") if isinstance(extraction_metadata, dict) else "unclear"
        current_entities = _safe_dict_get(state, "extracted_fields", {})
        current_confidence = extraction_metadata.get("confidence", 0.0) if isinstance(extraction_metadata, dict) else 0.0
        
        state["trajectory"] = update_trajectory(
            state["trajectory"],
            action=state.get("next_action", "unknown"),
            intent=current_intent,
            entities=current_entities,
            confidence=current_confidence
        )
        
        # Gather inference inputs
        inference_context = _gather_inference_context(state)
        
        # Log inference context
        _log_inference_context(inference_context, thread_id)
        
        # Perform multi-factor action inference
        action_analysis = _perform_action_inference(inference_context, thread_id)
        
        # Validate and finalize action decision
        final_decision = _finalize_action_decision(action_analysis, inference_context, thread_id)
        
        # Convert ActionType enums to strings for JSON serialization
        action_str = final_decision["action"].value if isinstance(final_decision["action"], ActionType) else str(final_decision["action"])

        # Create serializable copies of analysis and decision
        serializable_decision = {
            "action": action_str,
            "confidence": final_decision.get("confidence", 0.0),
            "reasoning": final_decision.get("reasoning", ""),
            "alternatives": [
                {"action": a["action"].value if isinstance(a, dict) and isinstance(a.get("action"), ActionType) else str(a.get("action", "") if isinstance(a, dict) else a), "confidence": a.get("confidence", 0) if isinstance(a, dict) else 0}
                for a in final_decision.get("alternatives", [])
                if isinstance(a, dict)  # HARDENING: Skip non-dict alternatives
            ] if final_decision.get("alternatives") else []
        }

        # Update state with inference results
        state["action_inference"] = {
            "analysis": {k: (v.value if isinstance(v, ActionType) else v) for k, v in action_analysis.items()} if action_analysis else {},
            "final_decision": serializable_decision,
            "inference_metadata": {
                "processing_time": datetime.now().isoformat(),
                "confidence_level": _categorize_confidence(final_decision["confidence"]),
                "context_summary": get_context_summary(state)
            }
        }

        # Update routing fields based on inference
        state["next_action"] = action_str
        state["routing_confidence"] = max(state.get("routing_confidence", 0.0), final_decision["confidence"])

        # Update active context with inferred action (as string)
        state["active_context"]["pending_action"] = action_str
        state["active_context"]["action_confidence"] = final_decision["confidence"]
        state["active_context"]["inference_reasoning"] = final_decision["reasoning"]
        
        # Log final inference result
        _log_inference_result(final_decision, thread_id)
        
        return state
        
    except Exception as e:
        error_id = error_handler.capture_error(
            e,
            thread_id=thread_id,
            context={"stage": "action_inference"}
        )

        logger.error(f"[{thread_id}] Action inference error: {error_id}")
        
        # Fallback to semantic analysis or basic routing
        fallback_action = _determine_fallback_action(state, thread_id)
        
        state["action_inference"] = {
            "error": error_id,
            "fallback_action": fallback_action,
            "confidence": 0.3
        }
        
        return state

def _safe_dict_get(state: Dict, key: str, default: Any = None) -> Any:
    """
    HARDENING: Safely get a dict value, ensuring the result is the expected type.
    Returns default if state is None/not a dict, or if value is not the expected type.
    """
    # CRITICAL: Check if state is None or not a dict first
    if state is None or not isinstance(state, dict):
        return default if default is not None else {}

    value = state.get(key, default)
    if default is None:
        return value
    if isinstance(default, dict) and not isinstance(value, dict):
        return default
    if isinstance(default, list) and not isinstance(value, list):
        return default
    return value


def _safe_get_str(value: Any, default: str = "") -> str:
    """
    HARDENING: Safely get a string value, returning default if value is None or not a string.
    Prevents "'NoneType' object has no attribute 'lower'" errors.
    """
    if value is None:
        return default
    return str(value)


def _safe_get_list(value: Any, default: list = None) -> list:
    """
    HARDENING: Safely get a list value, returning default if value is None or not a list.
    """
    if value is None or not isinstance(value, list):
        return default if default is not None else []
    return value


def _gather_inference_context(state: ConversationState) -> Dict[str, Any]:
    """Gather comprehensive context for action inference"""

    # HARDENING: Use safe dict access to prevent AttributeError on strings/None
    trajectory = _safe_dict_get(state, "trajectory", {})
    active_context = _safe_dict_get(state, "active_context", {})
    semantic_analysis = _safe_dict_get(state, "semantic_analysis", {})
    conversation_context = _safe_dict_get(state, "conversation_context", {})

    # Get recent trajectory data
    recent_trajectory = get_recent_trajectory(trajectory, n=5) if isinstance(trajectory, dict) else {}
    
    return {
        # Trajectory analysis
        "recent_actions": recent_trajectory.get("actions", []),
        "recent_intents": recent_trajectory.get("intents", []),
        "recent_entities": recent_trajectory.get("entities", []),
        "recent_confidences": recent_trajectory.get("confidence_scores", []),
        "recent_timestamps": recent_trajectory.get("timestamps", []),
        
        # Active context
        "shown_companies": active_context.get("shown_companies", []),
        "active_filters": active_context.get("active_filters", {}),
        "search_params": active_context.get("search_params", {}),
        "filter_stack": active_context.get("filter_stack", []),
        
        # Semantic signals
        "semantic_signals": semantic_analysis.get("action_signals", {}),
        "reference_analysis": semantic_analysis.get("reference_analysis", {}),
        "pattern_detection": semantic_analysis.get("patterns_detected", []),
        "similarity_scores": semantic_analysis.get("similarity_scores", {}),
        
        # Conversation context
        "turn_count": conversation_context.get("turn_count", 0),
        "conversation_phase": conversation_context.get("conversation_phase"),
        "search_history": conversation_context.get("search_history", []),
        "current_search": conversation_context.get("current_search"),
        
        # Current interaction
        "current_message": state.get("current_message", ""),
        "extracted_fields": _safe_dict_get(state, "extracted_fields", {}),
        # HARDENING: Use safe dict access for nested .get() calls
        "current_confidence": _safe_dict_get(state, "extraction_metadata", {}).get("confidence", 0.0),
        
        # Temporal context
        "timestamp": datetime.now().isoformat()
    }

def _perform_action_inference(context: Dict[str, Any], thread_id: str) -> Dict[str, Any]:
    """Perform multi-factor action inference analysis"""
    
    logger.info(f"[{thread_id}] Starting multi-factor action inference")
    
    # Analyze each potential action type
    action_scores = {}
    
    for action_type in ActionType:
        # Initialize with default scores first
        score_components = {
            "trajectory_score": 0.5,
            "context_score": 0.5,
            "semantic_score": 0.5,
            "temporal_score": 0.5
        }
        
        try:
            # Calculate actual scores
            score_components["trajectory_score"] = _analyze_trajectory_fit(action_type, context, thread_id)
            score_components["context_score"] = _analyze_context_fit(action_type, context, thread_id)
            score_components["semantic_score"] = _analyze_semantic_fit(action_type, context, thread_id)
            score_components["temporal_score"] = _analyze_temporal_fit(action_type, context, thread_id)
            
            # Ensure all scores are valid floats
            for score_name, score_value in score_components.items():
                if not isinstance(score_value, (int, float)) or score_value is None:
                    logger.warning(f"[{thread_id}] Invalid score for {score_name}: {score_value}, defaulting to 0.5")
                    score_components[score_name] = 0.5
                    
        except Exception as e:
            logger.error(f"[{thread_id}] Error calculating scores for {action_type}: {e}")
            # Keep the default scores initialized above
        
        # Calculate weighted overall score with proper mapping
        score_mapping = {
            "trajectory_score": "trajectory_consistency",
            "context_score": "context_richness", 
            "semantic_score": "semantic_signals",
            "temporal_score": "temporal_patterns"
        }
        
        overall_score = sum(
            ACTION_WEIGHTS[score_mapping[factor]] * score
            for factor, score in score_components.items()
        )
        
        # Apply confidence boost if patterns strongly match
        pattern_bonus = _calculate_pattern_bonus(action_type, context)
        overall_score = min(1.0, overall_score + pattern_bonus)
        
        # HARDENING: Use string keys for JSON serialization (ActionType enum can't be dict key)
        action_scores[action_type.value] = {
            "overall_score": overall_score,
            "components": score_components,
            "pattern_bonus": pattern_bonus
        }
        
        logger.debug(f"[{thread_id}] {action_type.value}: {overall_score:.3f} "
                    f"(T:{score_components.get('trajectory_score', 0.0):.2f}, "
                    f"C:{score_components.get('context_score', 0.0):.2f}, "
                    f"S:{score_components.get('semantic_score', 0.0):.2f}, "
                    f"Te:{score_components.get('temporal_score', 0.0):.2f}, "
                    f"B:{pattern_bonus:.2f})")
    
    # HARDENING: Use safe accessors to prevent NoneType/str errors on nested dicts
    semantic_signals = _safe_dict_get(context, "semantic_signals", {})
    return {
        "action_scores": action_scores,
        "analysis_timestamp": datetime.now().isoformat(),
        "context_factors": {
            "has_shown_companies": len(_safe_get_list(context.get("shown_companies"))) > 0,
            "has_active_filters": len(_safe_dict_get(context, "active_filters", {})) > 0,
            "has_search_history": len(_safe_get_list(context.get("search_history"))) > 0,
            "trajectory_length": len(_safe_get_list(context.get("recent_actions"))),
            "semantic_confidence": semantic_signals.get("confidence", 0.0) if isinstance(semantic_signals, dict) else 0.0
        }
    }

def _analyze_trajectory_fit(action_type: ActionType, context: Dict[str, Any], thread_id: str) -> float:
    """Analyze how well action fits recent trajectory patterns"""
    
    recent_actions = context.get("recent_actions", [])
    recent_intents = context.get("recent_intents", [])
    
    if not recent_actions and not recent_intents:
        return 0.5  # Neutral score for empty trajectory
    
    pattern = ACTION_PATTERNS.get(action_type, {})
    trajectory_indicators = pattern.get("trajectory_indicators", [])
    
    # Check for trajectory consistency
    score = 0.0
    
    # Recent action consistency
    if recent_actions:
        last_action = recent_actions[-1] if recent_actions else ""
        if action_type.value in recent_actions[-3:]:  # Recent repetition
            score += 0.3
        elif last_action in trajectory_indicators:  # Semantic match
            score += 0.2
    
    # Intent pattern matching - HARDENING: ensure intent is a string before calling .lower()
    if recent_intents:
        for intent in recent_intents[-3:]:
            intent_str = _safe_get_str(intent, "")
            if intent_str:
                for indicator in trajectory_indicators:
                    if indicator in intent_str.lower():
                        score += 0.1
    
    # Trajectory progression analysis
    if len(recent_actions) >= 2:
        # Detect logical progressions (search -> filter -> continue)
        progressions = {
            ActionType.FILTER: ["search"],
            ActionType.CONTINUE: ["search", "filter"],
            ActionType.REFERENCE: ["search", "continue"],
            ActionType.REFINE: ["search", "filter", "continue"]
        }
        
        if action_type in progressions:
            expected_previous = progressions[action_type]
            if any(prev in recent_actions[-2:] for prev in expected_previous):
                score += 0.2
    
    return min(1.0, score)

def _analyze_context_fit(action_type: ActionType, context: Dict[str, Any], thread_id: str) -> float:
    """Analyze how well action fits current context state"""

    pattern = ACTION_PATTERNS.get(action_type, {})
    context_requirements = _safe_get_list(pattern.get("context_requirements") if isinstance(pattern, dict) else None)

    score = 0.0
    total_requirements = len(context_requirements)

    if total_requirements == 0:
        return 0.5  # Neutral for actions with no context requirements

    for requirement in context_requirements:
        if requirement == "has_shown_companies":
            # HARDENING: Use safe accessor for shown_companies
            if len(_safe_get_list(context.get("shown_companies"))) > 0:
                score += 1.0 / total_requirements

        elif requirement == "has_search_history":
            # HARDENING: Use safe accessor for search_history
            if len(_safe_get_list(context.get("search_history"))) > 0:
                score += 1.0 / total_requirements

        elif requirement == "refinement_criteria":
            # HARDENING: Use safe accessor for extracted_fields
            extracted = _safe_dict_get(context, "extracted_fields", {})
            if any(field in extracted for field in ["location", "company_size", "company_type"]):
                score += 1.0 / total_requirements

        elif requirement == "reference_detected":
            # HARDENING: Use safe accessor for reference_analysis
            ref_analysis = _safe_dict_get(context, "reference_analysis", {})
            if ref_analysis.get("has_references", False) if isinstance(ref_analysis, dict) else False:
                score += 1.0 / total_requirements

        elif requirement == "new_topic":
            # Detect topic changes in extracted entities
            recent_entities = _safe_get_list(context.get("recent_entities"))
            current_entities = _safe_dict_get(context, "extracted_fields", {})

            if recent_entities and current_entities:
                # Simple topic change detection
                # HARDENING: Ensure last entity is a dict before calling .get()
                last_entity = recent_entities[-1] if recent_entities else None
                if last_entity is not None and isinstance(last_entity, dict):
                    last_industry = last_entity.get("target_industry")
                else:
                    last_industry = None
                current_industry = current_entities.get("target_industry")

                if current_industry and current_industry != last_industry:
                    score += 1.0 / total_requirements
                    
        elif requirement == "same_context":
            # Check if we're continuing with the same search context
            current_search = context.get("current_search")
            if current_search:
                score += 1.0 / total_requirements

        elif requirement == "clear_criteria":
            # HARDENING: Use safe accessor for extracted_fields
            extracted = _safe_dict_get(context, "extracted_fields", {})
            if len(extracted) >= 2:  # Has multiple search criteria
                score += 1.0 / total_requirements

    return score

def _analyze_semantic_fit(action_type: ActionType, context: Dict[str, Any], thread_id: str) -> float:
    """Analyze semantic alignment with detected patterns and signals"""

    # HARDENING: Use safe accessors to prevent NoneType/str errors
    semantic_signals = _safe_dict_get(context, "semantic_signals", {})
    pattern_detection = _safe_get_list(context.get("pattern_detection"))

    if not semantic_signals and not pattern_detection:
        return 0.5  # Neutral for missing semantic analysis

    score = 0.0

    # Direct semantic signal matching - HARDENING: ensure semantic_signals is a dict
    if isinstance(semantic_signals, dict):
        suggested_action = _safe_get_str(semantic_signals.get("suggested_action"), "")
        semantic_confidence = semantic_signals.get("confidence", 0.0) or 0.0
    else:
        suggested_action = ""
        semantic_confidence = 0.0

    if suggested_action == action_type.value:
        score += semantic_confidence * 0.6  # Direct match, weighted by confidence

    # Pattern-based scoring
    action_pattern_map = {
        "reference_detected": [ActionType.REFERENCE, ActionType.FILTER],
        "filter_detected": [ActionType.FILTER, ActionType.REFINE],
        "continuation_detected": [ActionType.CONTINUE, ActionType.SEARCH],
        "new_search_detected": [ActionType.NEW_SEARCH, ActionType.SEARCH]
    }

    for pattern in pattern_detection:
        # HARDENING: ensure pattern is a string
        pattern_str = _safe_get_str(pattern, "")
        if pattern_str in action_pattern_map:
            if action_type in action_pattern_map[pattern_str]:
                score += 0.2
    
    # Reference analysis integration - HARDENING: ensure ref_analysis is a dict
    ref_analysis = _safe_dict_get(context, "reference_analysis", {})
    if isinstance(ref_analysis, dict) and ref_analysis.get("has_references") and action_type == ActionType.REFERENCE:
        score += ref_analysis.get("confidence", 0.0) * 0.3
    
    return min(1.0, score)

def _analyze_temporal_fit(action_type: ActionType, context: Dict[str, Any], thread_id: str) -> float:
    """Analyze temporal patterns and timing appropriateness"""
    
    recent_timestamps = context.get("recent_timestamps", [])
    turn_count = context.get("turn_count", 0)
    
    if not recent_timestamps:
        return 0.5  # Neutral for missing temporal data
    
    score = 0.0
    
    # Timing-based analysis
    now = datetime.now()
    
    # Recent activity pattern
    if len(recent_timestamps) >= 2:
        try:
            last_time = datetime.fromisoformat(recent_timestamps[-1].replace('Z', '+00:00'))
            time_since_last = (now - last_time).total_seconds()
            
            # Rapid succession favors continuation
            if time_since_last < 30:  # Less than 30 seconds
                if action_type in [ActionType.CONTINUE, ActionType.FILTER, ActionType.REFERENCE]:
                    score += 0.2
            
            # Longer gaps favor new searches
            elif time_since_last > 300:  # More than 5 minutes
                if action_type in [ActionType.SEARCH, ActionType.NEW_SEARCH]:
                    score += 0.2
                    
        except Exception as e:
            logger.debug(f"[{thread_id}] Temporal analysis error: {e}")
    
    # Turn count patterns
    if turn_count <= 2:  # Early conversation
        if action_type in [ActionType.SEARCH, ActionType.CLARIFY]:
            score += 0.3
    elif turn_count >= 5:  # Established conversation
        if action_type in [ActionType.CONTINUE, ActionType.REFINE, ActionType.REFERENCE]:
            score += 0.2
    
    # Conversation phase alignment
    phase = context.get("conversation_phase")
    if phase:
        phase_action_map = {
            "searching": [ActionType.SEARCH, ActionType.FILTER],
            "exploring_details": [ActionType.REFERENCE, ActionType.CONTINUE],
            "refining_results": [ActionType.REFINE, ActionType.FILTER],
            "gathering_info": [ActionType.SEARCH, ActionType.CLARIFY]
        }
        
        phase_name = phase.value if hasattr(phase, 'value') else str(phase)
        if phase_name in phase_action_map:
            if action_type in phase_action_map[phase_name]:
                score += 0.3
    
    return min(1.0, score)

def _calculate_pattern_bonus(action_type: ActionType, context: Dict[str, Any]) -> float:
    """Calculate bonus for strong pattern matches"""

    pattern = ACTION_PATTERNS.get(action_type, {})
    base_bonus = pattern.get("confidence_boost", 0.0) if isinstance(pattern, dict) else 0.0

    # Apply bonus only if multiple strong signals align
    strong_signals = 0

    # Strong semantic signal - HARDENING: ensure semantic_signals is a dict
    semantic_signals = _safe_dict_get(context, "semantic_signals", {})
    if isinstance(semantic_signals, dict):
        if (semantic_signals.get("suggested_action") == action_type.value and
            (semantic_signals.get("confidence", 0.0) or 0.0) > 0.7):
            strong_signals += 1

    # Strong reference signal - HARDENING: ensure ref_analysis is a dict
    if action_type == ActionType.REFERENCE:
        ref_analysis = _safe_dict_get(context, "reference_analysis", {})
        if isinstance(ref_analysis, dict) and (ref_analysis.get("confidence", 0.0) or 0.0) > 0.7:
            strong_signals += 1

    # Strong context fit - HARDENING: ensure shown_companies is a list
    shown_companies = _safe_get_list(context.get("shown_companies"))
    if len(shown_companies) > 0 and action_type in [ActionType.FILTER, ActionType.CONTINUE, ActionType.REFERENCE]:
        strong_signals += 1

    # Apply bonus if multiple signals align
    if strong_signals >= 2:
        return base_bonus
    elif strong_signals == 1:
        return base_bonus * 0.5
    else:
        return 0.0

def _finalize_action_decision(analysis: Dict[str, Any], context: Dict[str, Any], thread_id: str) -> Dict[str, Any]:
    """Finalize action decision based on analysis results"""
    
    action_scores = analysis.get("action_scores", {})
    
    if not action_scores:
        return {
            "action": ActionType.CLARIFY,
            "confidence": 0.3,
            "reasoning": ["No action scores available"],
            "fallback": True
        }
    
    # Find highest scoring action
    best_action = max(action_scores.keys(), key=lambda a: action_scores[a]["overall_score"])
    best_score = action_scores[best_action]["overall_score"]
    
    # Build reasoning
    reasoning = []
    components = action_scores[best_action]["components"]
    
    for component, score in components.items():
        if score > 0.5:
            reasoning.append(f"{component}: {score:.2f}")
    
    pattern_bonus = action_scores[best_action]["pattern_bonus"]
    if pattern_bonus > 0:
        reasoning.append(f"pattern_bonus: {pattern_bonus:.2f}")
    
    # Check for close alternatives
    sorted_actions = sorted(action_scores.items(), key=lambda x: x[1]["overall_score"], reverse=True)
    if len(sorted_actions) > 1:
        second_best_score = sorted_actions[1][1]["overall_score"]
        if best_score - second_best_score < 0.1:  # Very close scores
            reasoning.append(f"close_alternative: {sorted_actions[1][0].value} ({second_best_score:.2f})")
    
    return {
        "action": best_action,
        "confidence": best_score,
        "reasoning": reasoning,
        "alternatives": {k.value: v["overall_score"] for k, v in sorted_actions[1:3]},  # Top 2 alternatives
        "analysis_quality": _assess_analysis_quality(analysis, context)
    }

def _determine_fallback_action(state: ConversationState, thread_id: str) -> str:
    """Determine fallback action when inference fails"""

    # HARDENING: Use safe accessors to prevent NoneType errors
    # Check semantic analysis first
    semantic_analysis = _safe_dict_get(state, "semantic_analysis", {})
    if semantic_analysis:
        action_signals = _safe_dict_get(semantic_analysis, "action_signals", {}) if isinstance(semantic_analysis, dict) else {}
        suggested_action = action_signals.get("suggested_action") if isinstance(action_signals, dict) else None
        if suggested_action and suggested_action != "unclear":
            return _safe_get_str(suggested_action, ActionType.SEARCH.value)

    # Check if we have companies shown
    active_context = _safe_dict_get(state, "active_context", {})
    shown_companies = _safe_get_list(active_context.get("shown_companies") if isinstance(active_context, dict) else [])
    if len(shown_companies) > 0:
        return ActionType.CONTINUE.value

    # Default to search
    return ActionType.SEARCH.value

def _assess_analysis_quality(analysis: Dict[str, Any], context: Dict[str, Any]) -> str:
    """Assess the quality of the action inference analysis"""
    
    factors = analysis.get("context_factors", {})
    
    quality_score = 0.0
    
    # Context richness
    if factors.get("has_shown_companies"): quality_score += 0.2
    if factors.get("has_search_history"): quality_score += 0.2
    if factors.get("trajectory_length", 0) >= 3: quality_score += 0.2
    
    # Analysis completeness
    action_scores = analysis.get("action_scores", {})
    if len(action_scores) >= 5: quality_score += 0.2
    
    # Semantic confidence
    semantic_conf = factors.get("semantic_confidence", 0.0)
    if semantic_conf > 0.6: quality_score += 0.2
    
    if quality_score >= 0.8:
        return "high"
    elif quality_score >= 0.5:
        return "medium"
    else:
        return "low"

def _categorize_confidence(confidence: float) -> str:
    """Categorize confidence level"""
    if confidence >= CONFIDENCE_THRESHOLDS["high_confidence"]:
        return "high"
    elif confidence >= CONFIDENCE_THRESHOLDS["medium_confidence"]:
        return "medium"
    elif confidence >= CONFIDENCE_THRESHOLDS["low_confidence"]:
        return "low"
    else:
        return "very_low"

def _log_inference_context(context: Dict[str, Any], thread_id: str):
    """Log inference context for debugging"""

    # HARDENING: Use safe accessors for logging
    logger.info(f"[{thread_id}] INFERENCE CONTEXT:")
    logger.info(f"  Recent Actions: {_safe_get_list(context.get('recent_actions'))}")
    logger.info(f"  Recent Intents: {_safe_get_list(context.get('recent_intents'))}")
    logger.info(f"  Shown Companies: {len(_safe_get_list(context.get('shown_companies')))}")
    logger.info(f"  Active Filters: {len(_safe_dict_get(context, 'active_filters', {}))}")
    logger.info(f"  Turn Count: {context.get('turn_count', 0)}")

    # HARDENING: Use safe accessor for semantic_signals
    semantic_signals = _safe_dict_get(context, "semantic_signals", {})
    if semantic_signals and isinstance(semantic_signals, dict):
        suggested_action = semantic_signals.get('suggested_action', 'unknown')
        confidence = semantic_signals.get('confidence', 0) or 0
        logger.info(f"  Semantic Suggestion: {suggested_action} "
                   f"(confidence: {confidence:.2f})")

def _log_inference_result(decision: Dict[str, Any], thread_id: str):
    """Log final inference result"""
    
    action = decision["action"]
    action_name = action.value if isinstance(action, ActionType) else str(action)
    
    logger.info(f"\n{'='*60}")
    logger.info(f"ACTION INFERENCE RESULT")
    logger.info(f"Thread ID: {thread_id}")
    logger.info(f"Inferred Action: {action_name}")
    logger.info(f"Confidence: {decision['confidence']:.3f}")
    logger.info(f"Confidence Level: {_categorize_confidence(decision['confidence'])}")
    logger.info(f"Reasoning: {', '.join(decision.get('reasoning', []))}")
    
    alternatives = decision.get("alternatives", {})
    if alternatives:
        logger.info(f"Top Alternatives: {', '.join([f'{k}:{v:.2f}' for k, v in list(alternatives.items())[:2]])}")
    
    logger.info(f"Analysis Quality: {decision.get('analysis_quality', 'unknown')}")
    logger.info(f"{'='*60}\n")