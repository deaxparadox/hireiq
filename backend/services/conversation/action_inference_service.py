# backend/services/action_inference_service.py
"""
Action Inference Service - Stateless Trajectory-Based Decision Making

Provides a clean stateless interface for inferring optimal user actions
based on conversation trajectory and context analysis.

Architecture:
- Service: Takes explicit inputs, returns typed results (stateless)
- Node: Handles state mutation using service results

Logic migrated from: domains/conversation/action_inference.py

Usage:
    service = get_action_inference_service()

    result = await service.infer_action(
        current_message="show me more like this",
        trajectory={...},
        active_context={...},
        semantic_analysis={...},
        conversation_context={...},
        extracted_fields={...},
        extraction_metadata={...},
        thread_id="abc123"
    )

    if result.success:
        # Use result.inferred_action, result.confidence, etc.
"""

from dataclasses import dataclass, field
from typing import Dict, Any, List, Optional
from datetime import datetime
from enum import Enum
import logging

logger = logging.getLogger(__name__)


# =============================================================================
# ACTION TYPE ENUM (duplicated here for service independence)
# =============================================================================

class ActionType(Enum):
    """Action types for routing decisions."""
    SEARCH = "search"
    FILTER = "filter"
    CONTINUE = "continue"
    REFERENCE = "reference"
    REFINE = "refine"
    NEW_SEARCH = "new_search"
    CLARIFY = "clarify"


# =============================================================================
# CONSTANTS
# =============================================================================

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


# =============================================================================
# TYPED RESULT DATACLASS
# =============================================================================

@dataclass
class ActionInferenceResult:
    """Typed result from action inference service."""
    success: bool
    inferred_action: str = "search"
    confidence: float = 0.0
    confidence_level: str = "low"
    reasoning: List[str] = field(default_factory=list)
    alternatives: List[Dict[str, Any]] = field(default_factory=list)
    action_scores: Dict[str, Any] = field(default_factory=dict)
    context_factors: Dict[str, Any] = field(default_factory=dict)
    analysis_quality: str = "low"
    inference_timestamp: Optional[str] = None
    error_id: Optional[str] = None
    fallback: bool = False


# =============================================================================
# SERVICE CLASS
# =============================================================================

class ActionInferenceService:
    """
    Stateless action inference service.

    Analyzes conversation trajectory and context to infer optimal user action
    without mutating any external state. All inputs are explicit parameters,
    and results are typed dataclass objects.

    Logic migrated from: domains/conversation/action_inference.py
    """

    async def infer_action(
        self,
        current_message: str,
        trajectory: Dict[str, Any],
        active_context: Dict[str, Any],
        semantic_analysis: Dict[str, Any],
        conversation_context: Dict[str, Any],
        extracted_fields: Dict[str, Any],
        extraction_metadata: Dict[str, Any],
        thread_id: str = "unknown"
    ) -> ActionInferenceResult:
        """
        Infer optimal action based on conversation trajectory and context.

        Args:
            current_message: Current user message
            trajectory: Conversation trajectory data
            active_context: Active context (shown companies, filters, etc.)
            semantic_analysis: Semantic analysis from previous processing
            conversation_context: Full conversation context
            extracted_fields: Extracted fields from message
            extraction_metadata: Metadata from extraction
            thread_id: Thread ID for logging

        Returns:
            ActionInferenceResult with inferred action and metadata
        """
        logger.info(f"[{thread_id}] ActionInferenceService.infer_action called")

        try:
            # Gather inference inputs
            inference_context = self._gather_inference_context(
                current_message=current_message,
                trajectory=trajectory,
                active_context=active_context,
                semantic_analysis=semantic_analysis,
                conversation_context=conversation_context,
                extracted_fields=extracted_fields,
                extraction_metadata=extraction_metadata
            )

            # Log inference context
            self._log_inference_context(inference_context, thread_id)

            # Perform multi-factor action inference
            action_analysis = self._perform_action_inference(inference_context, thread_id)

            # Finalize action decision
            final_decision = self._finalize_action_decision(action_analysis, inference_context, thread_id)

            # Build result
            action_str = final_decision["action"]
            if isinstance(action_str, ActionType):
                action_str = action_str.value

            confidence = final_decision.get("confidence", 0.0)

            logger.info(
                f"[{thread_id}] ActionInferenceService: Inferred action '{action_str}' "
                f"with confidence {confidence:.2f}"
            )

            return ActionInferenceResult(
                success=True,
                inferred_action=action_str,
                confidence=confidence,
                confidence_level=self._categorize_confidence(confidence),
                reasoning=final_decision.get("reasoning", []),
                alternatives=self._build_alternatives(final_decision),
                action_scores=action_analysis.get("action_scores", {}),
                context_factors=action_analysis.get("context_factors", {}),
                analysis_quality=final_decision.get("analysis_quality", "low"),
                inference_timestamp=datetime.now().isoformat()
            )

        except (RuntimeError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; action inference should degrade on expected runtime/shape errors.
            logger.error(f"[{thread_id}] ActionInferenceService.infer_action failed: {e}")

            # Determine fallback action
            fallback_action = self._determine_fallback_action(
                semantic_analysis=semantic_analysis,
                active_context=active_context,
                thread_id=thread_id
            )

            return ActionInferenceResult(
                success=False,
                inferred_action=fallback_action,
                confidence=0.3,
                confidence_level="very_low",
                error_id=str(e),
                fallback=True,
                inference_timestamp=datetime.now().isoformat()
            )

    # =========================================================================
    # PRIVATE HELPER METHODS
    # =========================================================================

    def _safe_dict_get(self, data: Any, key: str, default: Any = None) -> Any:
        """Safely get a dict value, handling None and non-dict types."""
        if data is None or not isinstance(data, dict):
            return default if default is not None else {}
        value = data.get(key, default)
        if default is None:
            return value
        if isinstance(default, dict) and not isinstance(value, dict):
            return default
        if isinstance(default, list) and not isinstance(value, list):
            return default
        return value

    def _safe_get_str(self, value: Any, default: str = "") -> str:
        """Safely get a string value."""
        if value is None:
            return default
        return str(value)

    def _safe_get_list(self, value: Any, default: list = None) -> list:
        """Safely get a list value."""
        if value is None or not isinstance(value, list):
            return default if default is not None else []
        return value

    def _gather_inference_context(
        self,
        current_message: str,
        trajectory: Dict[str, Any],
        active_context: Dict[str, Any],
        semantic_analysis: Dict[str, Any],
        conversation_context: Dict[str, Any],
        extracted_fields: Dict[str, Any],
        extraction_metadata: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Gather comprehensive context for action inference."""
        # Get recent trajectory data
        recent_trajectory = self._get_recent_trajectory(trajectory, n=5)

        return {
            # Trajectory analysis
            "recent_actions": recent_trajectory.get("actions", []),
            "recent_intents": recent_trajectory.get("intents", []),
            "recent_entities": recent_trajectory.get("entities", []),
            "recent_confidences": recent_trajectory.get("confidence_scores", []),
            "recent_timestamps": recent_trajectory.get("timestamps", []),

            # Active context
            "shown_companies": self._safe_get_list(active_context.get("shown_companies") if active_context else None),
            "active_filters": self._safe_dict_get(active_context, "active_filters", {}),
            "search_params": self._safe_dict_get(active_context, "search_params", {}),
            "filter_stack": self._safe_get_list(active_context.get("filter_stack") if active_context else None),

            # Semantic signals
            "semantic_signals": self._safe_dict_get(semantic_analysis, "action_signals", {}),
            "reference_analysis": self._safe_dict_get(semantic_analysis, "reference_analysis", {}),
            "pattern_detection": self._safe_get_list(semantic_analysis.get("patterns_detected") if semantic_analysis else None),
            "similarity_scores": self._safe_dict_get(semantic_analysis, "similarity_scores", {}),

            # Conversation context
            "turn_count": conversation_context.get("turn_count", 0) if conversation_context else 0,
            "conversation_phase": conversation_context.get("conversation_phase") if conversation_context else None,
            "search_history": self._safe_get_list(conversation_context.get("search_history") if conversation_context else None),
            "current_search": conversation_context.get("current_search") if conversation_context else None,

            # Current interaction
            "current_message": current_message or "",
            "extracted_fields": extracted_fields or {},
            "current_confidence": extraction_metadata.get("confidence", 0.0) if extraction_metadata else 0.0,

            # Temporal context
            "timestamp": datetime.now().isoformat()
        }

    def _get_recent_trajectory(self, trajectory: Dict[str, Any], n: int = 5) -> Dict[str, Any]:
        """Get recent trajectory data."""
        if not trajectory or not isinstance(trajectory, dict):
            return {}

        interactions = trajectory.get("interactions", [])
        if not interactions:
            return {}

        recent = interactions[-n:] if len(interactions) > n else interactions

        return {
            "actions": [i.get("action", "") for i in recent],
            "intents": [i.get("intent", "") for i in recent],
            "entities": [i.get("entities", {}) for i in recent],
            "confidence_scores": [i.get("confidence", 0.0) for i in recent],
            "timestamps": [i.get("timestamp", "") for i in recent]
        }

    def _perform_action_inference(self, context: Dict[str, Any], thread_id: str) -> Dict[str, Any]:
        """Perform multi-factor action inference analysis."""
        logger.info(f"[{thread_id}] Starting multi-factor action inference")

        action_scores = {}

        for action_type in ActionType:
            # Initialize with default scores
            score_components = {
                "trajectory_score": 0.5,
                "context_score": 0.5,
                "semantic_score": 0.5,
                "temporal_score": 0.5
            }

            try:
                score_components["trajectory_score"] = self._analyze_trajectory_fit(action_type, context, thread_id)
                score_components["context_score"] = self._analyze_context_fit(action_type, context, thread_id)
                score_components["semantic_score"] = self._analyze_semantic_fit(action_type, context, thread_id)
                score_components["temporal_score"] = self._analyze_temporal_fit(action_type, context, thread_id)

                # Validate scores
                for score_name, score_value in score_components.items():
                    if not isinstance(score_value, (int, float)) or score_value is None:
                        score_components[score_name] = 0.5

            except (RuntimeError, ValueError, TypeError, KeyError) as e:
                # TD1-2: Avoid blind exception handling; score calculation should degrade on expected runtime/shape errors.
                logger.error(f"[{thread_id}] Error calculating scores for {action_type}: {e}")

            # Calculate weighted overall score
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

            # Apply pattern bonus
            pattern_bonus = self._calculate_pattern_bonus(action_type, context)
            overall_score = min(1.0, overall_score + pattern_bonus)

            action_scores[action_type.value] = {
                "overall_score": overall_score,
                "components": score_components,
                "pattern_bonus": pattern_bonus
            }

            logger.debug(
                f"[{thread_id}] {action_type.value}: {overall_score:.3f} "
                f"(T:{score_components['trajectory_score']:.2f}, "
                f"C:{score_components['context_score']:.2f}, "
                f"S:{score_components['semantic_score']:.2f}, "
                f"Te:{score_components['temporal_score']:.2f}, "
                f"B:{pattern_bonus:.2f})"
            )

        semantic_signals = self._safe_dict_get(context, "semantic_signals", {})

        return {
            "action_scores": action_scores,
            "analysis_timestamp": datetime.now().isoformat(),
            "context_factors": {
                "has_shown_companies": len(self._safe_get_list(context.get("shown_companies"))) > 0,
                "has_active_filters": len(self._safe_dict_get(context, "active_filters", {})) > 0,
                "has_search_history": len(self._safe_get_list(context.get("search_history"))) > 0,
                "trajectory_length": len(self._safe_get_list(context.get("recent_actions"))),
                "semantic_confidence": semantic_signals.get("confidence", 0.0) if isinstance(semantic_signals, dict) else 0.0
            }
        }

    def _analyze_trajectory_fit(self, action_type: ActionType, context: Dict[str, Any], thread_id: str) -> float:
        """Analyze how well action fits recent trajectory patterns."""
        recent_actions = context.get("recent_actions", [])
        recent_intents = context.get("recent_intents", [])

        if not recent_actions and not recent_intents:
            return 0.5

        pattern = ACTION_PATTERNS.get(action_type, {})
        trajectory_indicators = pattern.get("trajectory_indicators", [])

        score = 0.0

        # Recent action consistency
        if recent_actions:
            last_action = recent_actions[-1] if recent_actions else ""
            if action_type.value in recent_actions[-3:]:
                score += 0.3
            elif last_action in trajectory_indicators:
                score += 0.2

        # Intent pattern matching
        if recent_intents:
            for intent in recent_intents[-3:]:
                intent_str = self._safe_get_str(intent, "")
                if intent_str:
                    for indicator in trajectory_indicators:
                        if indicator in intent_str.lower():
                            score += 0.1

        # Trajectory progression analysis
        if len(recent_actions) >= 2:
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

    def _analyze_context_fit(self, action_type: ActionType, context: Dict[str, Any], thread_id: str) -> float:
        """Analyze how well action fits current context state."""
        pattern = ACTION_PATTERNS.get(action_type, {})
        context_requirements = self._safe_get_list(pattern.get("context_requirements") if isinstance(pattern, dict) else None)

        score = 0.0
        total_requirements = len(context_requirements)

        if total_requirements == 0:
            return 0.5

        for requirement in context_requirements:
            if requirement == "has_shown_companies":
                if len(self._safe_get_list(context.get("shown_companies"))) > 0:
                    score += 1.0 / total_requirements

            elif requirement == "has_search_history":
                if len(self._safe_get_list(context.get("search_history"))) > 0:
                    score += 1.0 / total_requirements

            elif requirement == "refinement_criteria":
                extracted = self._safe_dict_get(context, "extracted_fields", {})
                if any(field in extracted for field in ["location", "company_size", "company_type"]):
                    score += 1.0 / total_requirements

            elif requirement == "reference_detected":
                ref_analysis = self._safe_dict_get(context, "reference_analysis", {})
                if ref_analysis.get("has_references", False) if isinstance(ref_analysis, dict) else False:
                    score += 1.0 / total_requirements

            elif requirement == "new_topic":
                recent_entities = self._safe_get_list(context.get("recent_entities"))
                current_entities = self._safe_dict_get(context, "extracted_fields", {})

                if recent_entities and current_entities:
                    last_entity = recent_entities[-1] if recent_entities else None
                    if last_entity is not None and isinstance(last_entity, dict):
                        last_industry = last_entity.get("target_industry")
                    else:
                        last_industry = None
                    current_industry = current_entities.get("target_industry")

                    if current_industry and current_industry != last_industry:
                        score += 1.0 / total_requirements

            elif requirement == "same_context":
                current_search = context.get("current_search")
                if current_search:
                    score += 1.0 / total_requirements

            elif requirement == "clear_criteria":
                extracted = self._safe_dict_get(context, "extracted_fields", {})
                if len(extracted) >= 2:
                    score += 1.0 / total_requirements

        return score

    def _analyze_semantic_fit(self, action_type: ActionType, context: Dict[str, Any], thread_id: str) -> float:
        """Analyze semantic alignment with detected patterns and signals."""
        semantic_signals = self._safe_dict_get(context, "semantic_signals", {})
        pattern_detection = self._safe_get_list(context.get("pattern_detection"))

        if not semantic_signals and not pattern_detection:
            return 0.5

        score = 0.0

        # Direct semantic signal matching
        if isinstance(semantic_signals, dict):
            suggested_action = self._safe_get_str(semantic_signals.get("suggested_action"), "")
            semantic_confidence = semantic_signals.get("confidence", 0.0) or 0.0
        else:
            suggested_action = ""
            semantic_confidence = 0.0

        if suggested_action == action_type.value:
            score += semantic_confidence * 0.6

        # Pattern-based scoring
        action_pattern_map = {
            "reference_detected": [ActionType.REFERENCE, ActionType.FILTER],
            "filter_detected": [ActionType.FILTER, ActionType.REFINE],
            "continuation_detected": [ActionType.CONTINUE, ActionType.SEARCH],
            "new_search_detected": [ActionType.NEW_SEARCH, ActionType.SEARCH]
        }

        for pattern in pattern_detection:
            pattern_str = self._safe_get_str(pattern, "")
            if pattern_str in action_pattern_map:
                if action_type in action_pattern_map[pattern_str]:
                    score += 0.2

        # Reference analysis integration
        ref_analysis = self._safe_dict_get(context, "reference_analysis", {})
        if isinstance(ref_analysis, dict) and ref_analysis.get("has_references") and action_type == ActionType.REFERENCE:
            score += ref_analysis.get("confidence", 0.0) * 0.3

        return min(1.0, score)

    def _analyze_temporal_fit(self, action_type: ActionType, context: Dict[str, Any], thread_id: str) -> float:
        """Analyze temporal patterns and timing appropriateness."""
        recent_timestamps = context.get("recent_timestamps", [])
        turn_count = context.get("turn_count", 0)

        if not recent_timestamps:
            return 0.5

        score = 0.0
        now = datetime.now()

        # Recent activity pattern
        if len(recent_timestamps) >= 2:
            try:
                last_time = datetime.fromisoformat(recent_timestamps[-1].replace('Z', '+00:00'))
                time_since_last = (now - last_time).total_seconds()

                if time_since_last < 30:
                    if action_type in [ActionType.CONTINUE, ActionType.FILTER, ActionType.REFERENCE]:
                        score += 0.2
                elif time_since_last > 300:
                    if action_type in [ActionType.SEARCH, ActionType.NEW_SEARCH]:
                        score += 0.2
            except (ValueError, TypeError):
                # TD1-2: Avoid blind exception handling; timestamp parsing can fail for expected format errors.
                pass

        # Turn count patterns
        if turn_count <= 2:
            if action_type in [ActionType.SEARCH, ActionType.CLARIFY]:
                score += 0.3
        elif turn_count >= 5:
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

    def _calculate_pattern_bonus(self, action_type: ActionType, context: Dict[str, Any]) -> float:
        """Calculate bonus for strong pattern matches."""
        pattern = ACTION_PATTERNS.get(action_type, {})
        base_bonus = pattern.get("confidence_boost", 0.0) if isinstance(pattern, dict) else 0.0

        strong_signals = 0

        # Strong semantic signal
        semantic_signals = self._safe_dict_get(context, "semantic_signals", {})
        if isinstance(semantic_signals, dict):
            if (semantic_signals.get("suggested_action") == action_type.value and
                (semantic_signals.get("confidence", 0.0) or 0.0) > 0.7):
                strong_signals += 1

        # Strong reference signal
        if action_type == ActionType.REFERENCE:
            ref_analysis = self._safe_dict_get(context, "reference_analysis", {})
            if isinstance(ref_analysis, dict) and (ref_analysis.get("confidence", 0.0) or 0.0) > 0.7:
                strong_signals += 1

        # Strong context fit
        shown_companies = self._safe_get_list(context.get("shown_companies"))
        if len(shown_companies) > 0 and action_type in [ActionType.FILTER, ActionType.CONTINUE, ActionType.REFERENCE]:
            strong_signals += 1

        if strong_signals >= 2:
            return base_bonus
        elif strong_signals == 1:
            return base_bonus * 0.5
        else:
            return 0.0

    def _finalize_action_decision(
        self,
        analysis: Dict[str, Any],
        context: Dict[str, Any],
        thread_id: str
    ) -> Dict[str, Any]:
        """Finalize action decision based on analysis results."""
        action_scores = analysis.get("action_scores", {})

        if not action_scores:
            return {
                "action": ActionType.CLARIFY.value,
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
            if best_score - second_best_score < 0.1:
                reasoning.append(f"close_alternative: {sorted_actions[1][0]} ({second_best_score:.2f})")

        return {
            "action": best_action,
            "confidence": best_score,
            "reasoning": reasoning,
            "alternatives": sorted_actions[1:3],
            "analysis_quality": self._assess_analysis_quality(analysis, context)
        }

    def _build_alternatives(self, decision: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Build alternatives list from decision."""
        alternatives = decision.get("alternatives", [])
        result = []

        for alt in alternatives:
            if isinstance(alt, tuple) and len(alt) >= 2:
                action_key = alt[0]
                action_data = alt[1]
                result.append({
                    "action": action_key,
                    "confidence": action_data.get("overall_score", 0) if isinstance(action_data, dict) else 0
                })

        return result

    def _determine_fallback_action(
        self,
        semantic_analysis: Dict[str, Any],
        active_context: Dict[str, Any],
        thread_id: str
    ) -> str:
        """Determine fallback action when inference fails."""
        # Check semantic analysis first
        if semantic_analysis:
            action_signals = self._safe_dict_get(semantic_analysis, "action_signals", {}) if isinstance(semantic_analysis, dict) else {}
            suggested_action = action_signals.get("suggested_action") if isinstance(action_signals, dict) else None
            if suggested_action and suggested_action != "unclear":
                return self._safe_get_str(suggested_action, ActionType.SEARCH.value)

        # Check if we have companies shown
        shown_companies = self._safe_get_list(active_context.get("shown_companies") if isinstance(active_context, dict) else [])
        if len(shown_companies) > 0:
            return ActionType.CONTINUE.value

        return ActionType.SEARCH.value

    def _assess_analysis_quality(self, analysis: Dict[str, Any], context: Dict[str, Any]) -> str:
        """Assess the quality of the action inference analysis."""
        factors = analysis.get("context_factors", {})

        quality_score = 0.0

        if factors.get("has_shown_companies"):
            quality_score += 0.2
        if factors.get("has_search_history"):
            quality_score += 0.2
        if factors.get("trajectory_length", 0) >= 3:
            quality_score += 0.2

        action_scores = analysis.get("action_scores", {})
        if len(action_scores) >= 5:
            quality_score += 0.2

        semantic_conf = factors.get("semantic_confidence", 0.0)
        if semantic_conf > 0.6:
            quality_score += 0.2

        if quality_score >= 0.8:
            return "high"
        elif quality_score >= 0.5:
            return "medium"
        else:
            return "low"

    def _categorize_confidence(self, confidence: float) -> str:
        """Categorize confidence level."""
        if confidence >= CONFIDENCE_THRESHOLDS["high_confidence"]:
            return "high"
        elif confidence >= CONFIDENCE_THRESHOLDS["medium_confidence"]:
            return "medium"
        elif confidence >= CONFIDENCE_THRESHOLDS["low_confidence"]:
            return "low"
        else:
            return "very_low"

    def _log_inference_context(self, context: Dict[str, Any], thread_id: str):
        """Log inference context for debugging."""
        logger.info(f"[{thread_id}] INFERENCE CONTEXT:")
        logger.info(f"  Recent Actions: {self._safe_get_list(context.get('recent_actions'))}")
        logger.info(f"  Recent Intents: {self._safe_get_list(context.get('recent_intents'))}")
        logger.info(f"  Shown Companies: {len(self._safe_get_list(context.get('shown_companies')))}")
        logger.info(f"  Active Filters: {len(self._safe_dict_get(context, 'active_filters', {}))}")
        logger.info(f"  Turn Count: {context.get('turn_count', 0)}")

        semantic_signals = self._safe_dict_get(context, "semantic_signals", {})
        if semantic_signals and isinstance(semantic_signals, dict):
            suggested_action = semantic_signals.get('suggested_action', 'unknown')
            confidence = semantic_signals.get('confidence', 0) or 0
            logger.info(f"  Semantic Suggestion: {suggested_action} (confidence: {confidence:.2f})")


# =============================================================================
# SINGLETON INSTANCE
# =============================================================================

_action_inference_service: Optional[ActionInferenceService] = None


def get_action_inference_service() -> ActionInferenceService:
    """Get or create the action inference service singleton."""
    global _action_inference_service
    if _action_inference_service is None:
        _action_inference_service = ActionInferenceService()
    return _action_inference_service
