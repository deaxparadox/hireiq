# backend/services/routing_service.py
"""
Routing Service - Stateless Hybrid Routing Decision Making

Provides a clean stateless interface for multi-factor routing decisions
combining intent detection, semantic analysis, action inference, and context state.

Architecture:
- Service: Takes explicit inputs, returns typed results (stateless)
- Node: Handles state mutation using service results

Logic migrated from: domains/conversation/routing.py

Usage:
    service = get_routing_service()
    result = await service.decide_route(
        current_message="Show me more AI companies",
        extraction_metadata={...},
        conversation_context={...},
        thread_id="abc123"
    )
"""

from dataclasses import dataclass, field
from typing import Dict, Any, List, Optional
from datetime import datetime
from enum import Enum
import logging

logger = logging.getLogger(__name__)


# =============================================================================
# ENUMS AND CONSTANTS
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
    EXPLORE = "explore"


ROUTING_WEIGHTS = {
    "intent_confidence": 0.30,
    "semantic_analysis": 0.25,
    "action_inference": 0.25,
    "context_state": 0.20
}

CONFIDENCE_CALIBRATION = {
    "high_confidence": 0.80,
    "medium_confidence": 0.60,
    "low_confidence": 0.40,
    "minimum_confidence": 0.25,
    "quality_multipliers": {
        "high_quality": 1.10,
        "good_quality": 1.00,
        "medium_quality": 0.90,
        "low_quality": 0.75
    },
    "agreement_bonuses": {
        "full_agreement": 0.15,
        "partial_agreement": 0.08,
        "no_agreement": -0.05
    },
    "context_bonuses": {
        "rich_context": 0.10,
        "some_context": 0.05,
        "minimal_context": 0.00,
        "no_context": -0.05
    }
}

ENHANCED_ROUTE_MAPPING = {
    "search_companies": {
        "primary_route": "search",
        "confidence_base": 0.85,
        "alternative_routes": ["clarification"],
        "context_requirements": []
    },
    "get_more_results": {
        "primary_route": "search",
        "confidence_base": 0.90,
        "alternative_routes": [],
        "context_requirements": []
    },
    "share_info": {
        "primary_route": "response_generation",
        "confidence_base": 0.75,
        "alternative_routes": ["search"],
        "context_requirements": []
    },
    "ask_clarification": {
        "primary_route": "clarification",
        "confidence_base": 0.85,
        "alternative_routes": ["response_generation"],
        "context_requirements": []
    },
    "greeting": {
        "primary_route": "response_generation",
        "confidence_base": 0.90,
        "alternative_routes": ["search"],
        "context_requirements": []
    },
    "unclear": {
        "primary_route": "clarification",
        "confidence_base": 0.40,
        "alternative_routes": ["search", "response_generation"],
        "context_requirements": []
    }
}

ACTION_ROUTE_MAP = {
    ActionType.SEARCH: "search",
    ActionType.NEW_SEARCH: "search",
    ActionType.FILTER: "context_filter",
    ActionType.REFINE: "context_filter",
    ActionType.CONTINUE: "search",
    ActionType.REFERENCE: "enrichment",
    ActionType.CLARIFY: "clarification",
    ActionType.EXPLORE: "response_generation"
}

FALLBACK_ROUTING_RULES = {
    "search_companies": {"route": "search", "confidence": 0.7},
    "get_more_results": {"route": "search", "confidence": 0.6},
    "refine_search": {"route": "context_filter", "confidence": 0.7},
    "share_info": {"route": "response_generation", "confidence": 0.5},
    "ask_information": {"route": "response_generation", "confidence": 0.5},
    "conversation_flow": {"route": "response_generation", "confidence": 0.4},
    "unclear": {"route": "clarification", "confidence": 0.3}
}


# =============================================================================
# TYPED RESULT DATACLASSES
# =============================================================================

@dataclass
class RoutingDecisionResult:
    """Final routing decision result."""
    success: bool
    route: str = "response_generation"
    method: str = "hybrid"
    confidence: float = 0.0
    reasoning: List[str] = field(default_factory=list)
    alternatives: Dict[str, float] = field(default_factory=dict)
    all_scores: Dict[str, float] = field(default_factory=dict)
    adjustments: List[str] = field(default_factory=list)
    analysis_quality: str = "medium"
    factor_analyses: Dict[str, Any] = field(default_factory=dict)
    calibration_metadata: Dict[str, Any] = field(default_factory=dict)
    decision_timestamp: Optional[str] = None
    error_id: Optional[str] = None
    fallback: bool = False


# =============================================================================
# SERVICE CLASS
# =============================================================================

class RoutingService:
    """
    Stateless routing service.

    Provides multi-factor routing decisions combining intent detection,
    semantic analysis, action inference, and context state without mutating
    any external state.

    Logic migrated from: domains/conversation/routing.py
    """

    async def decide_route(
        self,
        current_message: str,
        extraction_metadata: Dict[str, Any],
        semantic_analysis: Dict[str, Any],
        action_inference: Dict[str, Any],
        conversation_context: Dict[str, Any],
        extracted_fields: Dict[str, Any],
        normalized_fields: Dict[str, Any],
        active_context: Dict[str, Any],
        trajectory: Dict[str, Any],
        profile: Dict[str, Any],
        search_context: Dict[str, Any],
        thread_id: str = "unknown"
    ) -> RoutingDecisionResult:
        """
        Make a hybrid routing decision based on multiple factors.

        Args:
            current_message: User's current message
            extraction_metadata: Intent extraction metadata
            semantic_analysis: Semantic analysis results
            action_inference: Action inference results
            conversation_context: Conversation context
            extracted_fields: Extracted fields from message
            normalized_fields: Normalized fields
            active_context: Active context state
            trajectory: Conversation trajectory
            profile: User profile
            search_context: Search context (canonical)
            thread_id: Thread ID for logging

        Returns:
            RoutingDecisionResult with final route and metadata
        """
        logger.info(f"[{thread_id}] RoutingService.decide_route called")

        try:
            # Gather all inputs
            routing_inputs = self._gather_inputs(
                current_message=current_message,
                extraction_metadata=extraction_metadata,
                semantic_analysis=semantic_analysis,
                action_inference=action_inference,
                conversation_context=conversation_context,
                extracted_fields=extracted_fields,
                normalized_fields=normalized_fields,
                active_context=active_context,
                trajectory=trajectory,
                profile=profile
            )

            # Log inputs
            self._log_routing_inputs(routing_inputs, thread_id)

            # Perform multi-factor analysis
            routing_analysis = self._perform_analysis(routing_inputs, thread_id)

            # Make calibrated decision
            decision = self._make_calibrated_decision(routing_analysis, routing_inputs, thread_id)

            # Validate and adjust decision
            validated_decision = self._validate_decision(
                decision, routing_inputs, search_context, thread_id
            )

            # Log final decision
            self._log_final_decision(validated_decision, thread_id)

            return RoutingDecisionResult(
                success=True,
                route=validated_decision["route"],
                method=validated_decision.get("method", "hybrid"),
                confidence=validated_decision.get("confidence", 0.0),
                reasoning=validated_decision.get("reasoning", []),
                alternatives=validated_decision.get("alternatives", {}),
                all_scores=validated_decision.get("all_scores", {}),
                adjustments=validated_decision.get("adjustments", []),
                analysis_quality=routing_analysis.get("analysis_quality", "medium"),
                factor_analyses=routing_analysis.get("factor_analyses", {}),
                calibration_metadata=routing_analysis.get("calibration_metadata", {}),
                decision_timestamp=datetime.now().isoformat()
            )

        except (RuntimeError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; routing should degrade on expected runtime/shape errors.
            logger.error(f"[{thread_id}] RoutingService.decide_route failed: {e}")
            return RoutingDecisionResult(
                success=False,
                route="response_generation",
                method="error_fallback",
                confidence=0.2,
                error_id=str(e),
                fallback=True,
                decision_timestamp=datetime.now().isoformat()
            )

    # =========================================================================
    # INPUT GATHERING
    # =========================================================================

    def _gather_inputs(
        self,
        current_message: str,
        extraction_metadata: Dict[str, Any],
        semantic_analysis: Dict[str, Any],
        action_inference: Dict[str, Any],
        conversation_context: Dict[str, Any],
        extracted_fields: Dict[str, Any],
        normalized_fields: Dict[str, Any],
        active_context: Dict[str, Any],
        trajectory: Dict[str, Any],
        profile: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Gather all routing inputs into structured format."""
        extraction_metadata = self._safe_dict(extraction_metadata)
        conversation_context = self._safe_dict(conversation_context)
        active_context = self._safe_dict(active_context)

        shown_companies = self._safe_list(conversation_context.get("shown_companies"))
        search_history = self._safe_list(conversation_context.get("search_history"))

        return {
            "intent_data": {
                "intent": extraction_metadata.get("intent", "unclear") or "unclear",
                "confidence": extraction_metadata.get("confidence", 0.0) or 0.0,
                "success": extraction_metadata.get("success", False) or False,
                "ambiguities": self._safe_list(extraction_metadata.get("ambiguities"))
            },
            "semantic_data": self._safe_dict(semantic_analysis),
            "action_data": self._safe_dict(action_inference),
            "context_data": {
                "conversation_context": conversation_context,
                "active_context": active_context,
                "trajectory": self._safe_dict(trajectory),
                "turn_count": conversation_context.get("turn_count", 0) or 0,
                "shown_companies": len(shown_companies),
                "has_search_history": len(search_history) > 0
            },
            "message_data": {
                "current_message": current_message or "",
                "extracted_fields": self._safe_dict(extracted_fields),
                "normalized_fields": self._safe_dict(normalized_fields)
            },
            "user_data": {
                "profile": self._safe_dict(profile),
                "profile_completeness": len(self._safe_dict(profile))
            },
            "intent_analysis": {
                "intent": extraction_metadata.get("intent", "unclear") or "unclear",
                "confidence": extraction_metadata.get("confidence", 0.5) or 0.5,
                "quality": extraction_metadata.get("quality", "medium") or "medium",
                "agreement": extraction_metadata.get("agreement", False) or False
            },
            "turn_classification": self._safe_dict(extraction_metadata.get("turn_classification"))
        }

    # =========================================================================
    # MULTI-FACTOR ANALYSIS
    # =========================================================================

    def _perform_analysis(self, inputs: Dict[str, Any], thread_id: str) -> Dict[str, Any]:
        """Perform multi-factor routing analysis."""
        logger.info(f"[{thread_id}] Starting hybrid routing analysis")

        factor_analyses = {
            "intent_analysis": self._analyze_intent_factor(inputs["intent_data"], thread_id),
            "semantic_analysis": self._analyze_semantic_factor(inputs["semantic_data"], thread_id),
            "action_analysis": self._analyze_action_factor(inputs["action_data"], thread_id),
            "context_analysis": self._analyze_context_factor(inputs["context_data"], thread_id),
            "turn_classification_analysis": self._analyze_turn_classification_factor(
                inputs["turn_classification"], inputs["context_data"], thread_id
            )
        }

        route_scores = self._calculate_weighted_scores(factor_analyses, thread_id)
        analysis_quality = self._assess_analysis_quality(factor_analyses, inputs)

        # Quality-based calibration
        intent_quality = inputs.get("intent_analysis", {}).get("quality", "medium")
        quality_multiplier = CONFIDENCE_CALIBRATION["quality_multipliers"].get(intent_quality, 1.0)
        agreement = inputs.get("intent_analysis", {}).get("agreement", False)
        agreement_bonus = CONFIDENCE_CALIBRATION["agreement_bonuses"].get(
            "full_agreement" if agreement else "no_agreement", 0.0
        )
        context_richness = self._assess_context_richness(inputs.get("context_data", {}))
        context_bonus = CONFIDENCE_CALIBRATION["context_bonuses"].get(context_richness, 0.0)

        return {
            "factor_analyses": factor_analyses,
            "route_scores": route_scores,
            "analysis_quality": analysis_quality,
            "calibration_metadata": {
                "quality_assessment": intent_quality,
                "agreement_detected": agreement,
                "context_richness": context_richness,
                "quality_multiplier": quality_multiplier,
                "agreement_bonus": agreement_bonus,
                "context_bonus": context_bonus,
                "total_adjustments": agreement_bonus + context_bonus
            },
            "timestamp": datetime.now().isoformat()
        }

    def _analyze_intent_factor(self, intent_data: Dict[str, Any], thread_id: str) -> Dict[str, Any]:
        """Analyze traditional intent detection factor."""
        intent = intent_data.get("intent", "unclear")
        confidence = intent_data.get("confidence", 0.0)
        success = intent_data.get("success", False)

        route_preferences = {}

        if intent in FALLBACK_ROUTING_RULES:
            rule = FALLBACK_ROUTING_RULES[intent]
            route_preferences[rule["route"]] = confidence * rule["confidence"]

        if intent in ["search_companies", "get_more_results", "refine_search"]:
            route_preferences["search"] = route_preferences.get("search", 0) + (confidence * 0.8)
            if confidence < 0.6:
                route_preferences["clarification"] = confidence * 0.3

        elif intent in ["share_info", "ask_information", "conversation_flow"]:
            route_preferences["response_generation"] = route_preferences.get("response_generation", 0) + (confidence * 0.7)

        elif intent == "unclear":
            route_preferences["clarification"] = max(0.7, confidence * 0.95)
            route_preferences["response_generation"] = confidence * 0.1
            route_preferences["search"] = 0.0

        logger.debug(f"[{thread_id}] Intent analysis: {intent} -> {route_preferences}")

        return {
            "factor_name": "intent",
            "factor_confidence": confidence,
            "factor_success": success,
            "route_preferences": route_preferences,
            "reasoning": [f"intent={intent}", f"confidence={confidence:.2f}"]
        }

    def _analyze_semantic_factor(self, semantic_data: Dict[str, Any], thread_id: str) -> Dict[str, Any]:
        """Analyze semantic analysis factor."""
        semantic_data = self._safe_dict(semantic_data)

        if not semantic_data:
            return {
                "factor_name": "semantic",
                "factor_confidence": 0.0,
                "factor_success": False,
                "route_preferences": {},
                "reasoning": ["no_semantic_analysis"]
            }

        action_signals = self._safe_dict(semantic_data.get("action_signals"))
        suggested_action = self._safe_str(action_signals.get("suggested_action"))
        confidence = action_signals.get("confidence", 0.0) or 0.0

        route_preferences = {}
        reasoning = []

        if suggested_action in ["search", "filter", "refine"]:
            route_preferences["search"] = confidence * 0.9
            reasoning.append(f"semantic_suggests_search: {confidence:.2f}")
        elif suggested_action == "reference":
            route_preferences["enrichment"] = confidence * 0.9
            reasoning.append(f"semantic_suggests_reference: {confidence:.2f}")
        elif suggested_action == "clarification":
            route_preferences["clarification"] = confidence * 0.9
            reasoning.append(f"semantic_suggests_clarification: {confidence:.2f}")

        ref_analysis = self._safe_dict(semantic_data.get("reference_analysis"))
        if ref_analysis.get("has_references", False):
            ref_confidence = ref_analysis.get("confidence", 0.0) or 0.0
            route_preferences["enrichment"] = route_preferences.get("enrichment", 0) + (ref_confidence * 0.7)
            reasoning.append(f"has_references: {ref_confidence:.2f}")

        confidence_factors = self._safe_dict(semantic_data.get("confidence_factors"))
        overall_confidence = confidence_factors.get("overall_confidence", 0.0) or 0.0

        return {
            "factor_name": "semantic",
            "factor_confidence": overall_confidence,
            "factor_success": bool(semantic_data),
            "route_preferences": route_preferences,
            "reasoning": reasoning
        }

    def _analyze_action_factor(self, action_data: Dict[str, Any], thread_id: str) -> Dict[str, Any]:
        """Analyze action inference factor."""
        action_data = self._safe_dict(action_data)

        if not action_data or action_data.get("error"):
            return {
                "factor_name": "action_inference",
                "factor_confidence": 0.0,
                "factor_success": False,
                "route_preferences": {},
                "reasoning": ["no_action_inference"]
            }

        final_decision = self._safe_dict(action_data.get("final_decision"))
        inferred_action = final_decision.get("action")
        confidence = final_decision.get("confidence", 0.0) or 0.0

        route_preferences = {}
        reasoning = self._safe_list(final_decision.get("reasoning"))

        if inferred_action:
            # Handle string action values
            action_str = inferred_action.value if hasattr(inferred_action, 'value') else str(inferred_action)

            # Map to route
            action_type = None
            for at in ActionType:
                if at.value == action_str:
                    action_type = at
                    break

            if action_type and action_type in ACTION_ROUTE_MAP:
                preferred_route = ACTION_ROUTE_MAP[action_type]
                route_preferences[preferred_route] = confidence * 0.9
                reasoning.append(f"inferred_action: {action_str}")

        logger.debug(f"[{thread_id}] Action analysis: {inferred_action} -> {route_preferences}")

        return {
            "factor_name": "action_inference",
            "factor_confidence": confidence,
            "factor_success": bool(final_decision),
            "route_preferences": route_preferences,
            "reasoning": reasoning
        }

    def _analyze_turn_classification_factor(
        self,
        turn_classification: Dict[str, Any],
        context_data: Dict[str, Any],
        thread_id: str
    ) -> Dict[str, Any]:
        """Analyze turn classification as a routing factor."""
        turn_classification = self._safe_dict(turn_classification)
        turn_type = turn_classification.get("turn_type", "unknown") or "unknown"
        shown_companies = context_data.get("shown_companies", 0) or 0

        route_preferences = {}
        reasoning = []
        confidence = 0.0

        if turn_type == "refinement" and shown_companies > 0:
            route_preferences["context_filter"] = 0.95
            route_preferences["search"] = 0.3
            reasoning.append(f"turn_type=refinement with {shown_companies} shown_companies -> context_filter")
            confidence = 0.9
            logger.info(f"[{thread_id}] Turn classification: refinement with results -> context_filter preferred")

        elif turn_type == "continuation" and shown_companies > 0:
            route_preferences["search"] = 0.7
            route_preferences["context_filter"] = 0.4
            reasoning.append("turn_type=continuation -> search (more results)")
            confidence = 0.7

        elif turn_type == "new_search":
            route_preferences["search"] = 0.8
            reasoning.append("turn_type=new_search -> search")
            confidence = 0.8

        else:
            reasoning.append(f"turn_type={turn_type} - no strong preference")

        return {
            "factor_name": "turn_classification",
            "factor_confidence": confidence,
            "factor_success": turn_type != "unknown",
            "route_preferences": route_preferences,
            "reasoning": reasoning
        }

    def _analyze_context_factor(self, context_data: Dict[str, Any], thread_id: str) -> Dict[str, Any]:
        """Analyze current context state factor."""
        shown_companies = context_data.get("shown_companies", 0)
        has_search_history = context_data.get("has_search_history", False)
        turn_count = context_data.get("turn_count", 0)

        route_preferences = {}
        reasoning = []

        if shown_companies > 0:
            route_preferences["search"] = 0.4
            route_preferences["enrichment"] = 0.3
            route_preferences["response_generation"] = 0.2
            reasoning.append(f"has_shown_companies: {shown_companies}")
        else:
            route_preferences["search"] = 0.4
            route_preferences["clarification"] = 0.5
            reasoning.append("no_shown_companies")

        if has_search_history:
            route_preferences["search"] = route_preferences.get("search", 0) + 0.2
            reasoning.append("has_search_history")

        if turn_count <= 2:
            route_preferences["search"] = route_preferences.get("search", 0) + 0.2
            route_preferences["clarification"] = route_preferences.get("clarification", 0) + 0.1
            reasoning.append(f"early_conversation: turn_{turn_count}")

        context_confidence = min(1.0, (
            (0.3 if shown_companies > 0 else 0.1) +
            (0.2 if has_search_history else 0.0) +
            (0.1 * min(turn_count, 5) / 5)
        ))

        return {
            "factor_name": "context",
            "factor_confidence": context_confidence,
            "factor_success": True,
            "route_preferences": route_preferences,
            "reasoning": reasoning
        }

    # =========================================================================
    # SCORE CALCULATION
    # =========================================================================

    def _calculate_weighted_scores(self, factor_analyses: Dict[str, Any], thread_id: str) -> Dict[str, float]:
        """Calculate weighted scores for each possible route."""
        all_routes = set()
        for analysis in factor_analyses.values():
            all_routes.update(analysis.get("route_preferences", {}).keys())

        if not all_routes:
            all_routes = {"search", "clarification", "response_generation", "enrichment"}

        route_scores = {}

        for route in all_routes:
            total_score = 0.0

            for factor_name, analysis in factor_analyses.items():
                weight_key = factor_name.replace("_analysis", "")
                if weight_key == "intent":
                    weight_key = "intent_confidence"
                elif weight_key == "semantic":
                    weight_key = "semantic_analysis"
                elif weight_key == "action":
                    weight_key = "action_inference"
                elif weight_key == "context":
                    weight_key = "context_state"

                factor_weight = ROUTING_WEIGHTS.get(weight_key, 0.0)
                route_preference = analysis.get("route_preferences", {}).get(route, 0.0)
                factor_confidence = analysis.get("factor_confidence", 0.0)

                if route_preference > 0.8:
                    effective_confidence = max(factor_confidence, 0.7)
                else:
                    effective_confidence = factor_confidence

                weighted_contribution = factor_weight * route_preference * effective_confidence
                total_score += weighted_contribution

            route_scores[route] = min(1.0, total_score)

        logger.info(f"[{thread_id}] Final route scores: {dict(sorted(route_scores.items(), key=lambda x: x[1], reverse=True))}")

        return route_scores

    # =========================================================================
    # DECISION MAKING
    # =========================================================================

    def _make_calibrated_decision(
        self,
        routing_analysis: Dict[str, Any],
        routing_inputs: Dict[str, Any],
        thread_id: str
    ) -> Dict[str, Any]:
        """Make final routing decision with confidence calibration."""
        route_scores = routing_analysis.get("route_scores", {})

        if not route_scores:
            return {
                "route": "response_generation",
                "confidence": 0.3,
                "method": "emergency_fallback",
                "reasoning": ["no_route_scores"]
            }

        best_route = max(route_scores.keys(), key=lambda r: route_scores[r])
        best_score = route_scores[best_route]

        sorted_routes = sorted(route_scores.items(), key=lambda x: x[1], reverse=True)

        # Build reasoning
        reasoning = []
        factor_analyses = routing_analysis.get("factor_analyses", {})
        for factor_name, factor_analysis in factor_analyses.items():
            if factor_analysis.get("factor_success", False):
                factor_reasoning = factor_analysis.get("reasoning", [])
                reasoning.extend([f"{factor_name}: {r}" for r in factor_reasoning[:2]])

        # Enhanced routing using mapping
        intent = routing_inputs.get("intent_analysis", {}).get("intent", "unclear")
        if intent in ENHANCED_ROUTE_MAPPING:
            route_config = ENHANCED_ROUTE_MAPPING[intent]
            if self._check_context_requirements(route_config.get("context_requirements", []), routing_inputs):
                calibration = routing_analysis.get("calibration_metadata", {})
                base_confidence = route_config["confidence_base"]
                quality_mult = calibration.get("quality_multiplier", 1.0)
                total_adj = calibration.get("total_adjustments", 0.0)
                final_confidence = min((base_confidence * quality_mult) + total_adj, 0.95)

                return {
                    "route": route_config["primary_route"],
                    "confidence": final_confidence,
                    "method": "enhanced_calibrated",
                    "reasoning": reasoning + [f"enhanced_mapping_{intent}"],
                    "alternatives": {r: route_scores.get(r, 0.6) for r in route_config.get("alternative_routes", [])},
                    "all_scores": route_scores
                }

        # Determine method based on confidence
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
            "alternatives": {r: s for r, s in sorted_routes[1:4]},
            "all_scores": route_scores
        }

    def _validate_decision(
        self,
        decision: Dict[str, Any],
        inputs: Dict[str, Any],
        search_context: Dict[str, Any],
        thread_id: str
    ) -> Dict[str, Any]:
        """Validate routing decision and apply safety checks."""
        route = decision.get("route")
        confidence = decision.get("confidence", 0.0)
        adjustments = []

        # Minimum confidence check
        if confidence < CONFIDENCE_CALIBRATION["minimum_confidence"]:
            decision["route"] = "clarification"
            decision["confidence"] = 0.4
            decision["method"] = decision.get("method", "") + "_low_confidence_override"
            adjustments.append("switched_to_clarification_due_to_low_confidence")

        context_data = inputs.get("context_data", {})

        # No shown companies but enrichment route
        if route == "enrichment" and context_data.get("shown_companies", 0) == 0:
            decision["route"] = "search"
            adjustments.append("enrichment_to_search_no_companies")

        # No shown companies but context_filter route
        if route == "context_filter" and context_data.get("shown_companies", 0) == 0:
            decision["route"] = "search"
            adjustments.append("context_filter_to_search_no_companies")
            logger.info(f"[{thread_id}] context_filter fallback to search - no shown_companies")

        # Early conversation simplification
        if context_data.get("turn_count", 0) <= 1 and route not in ["search", "clarification", "response_generation"]:
            decision["route"] = "search" if confidence > 0.5 else "clarification"
            adjustments.append("simplified_for_early_conversation")

        # Vague search check - check search_context + normalized_fields + extracted_fields
        # FIX (2025-01-06): Also check normalized_fields as they contain current-turn extractions
        # Before this fix, search_context was empty on turn 0, causing false clarification
        if decision.get("route") in ["search", "clarification"]:
            intent_data = inputs.get("intent_data", {})
            search_ctx = self._safe_dict(search_context)
            message_data = inputs.get("message_data", {})
            normalized_fields = message_data.get("normalized_fields", {})
            extracted_fields = message_data.get("extracted_fields", {})

            # Check search_context (populated from previous turns)
            has_criteria_search_ctx = any([
                search_ctx.get("industry"),
                search_ctx.get("location"),
                search_ctx.get("role"),
                search_ctx.get("company_type"),
                search_ctx.get("company_name"),
                search_ctx.get("visa_sponsorship"),
                search_ctx.get("skills")
            ])

            # Check normalized_fields (populated from current turn extraction)
            has_criteria_normalized = any([
                normalized_fields.get("target_industry"),
                normalized_fields.get("location"),
                normalized_fields.get("target_role"),
                normalized_fields.get("target_company_type"),
                normalized_fields.get("company"),
                normalized_fields.get("visa_sponsorship"),
                normalized_fields.get("skills")
            ])

            # Check extracted_fields (raw extraction from current turn)
            has_criteria_extracted = any([
                extracted_fields.get("target_industry"),
                extracted_fields.get("location"),
                extracted_fields.get("target_role"),
                extracted_fields.get("target_company_type"),
                extracted_fields.get("company"),
                extracted_fields.get("visa_sponsorship"),
                extracted_fields.get("skills")
            ])

            has_any_criteria = has_criteria_search_ctx or has_criteria_normalized or has_criteria_extracted

            if not has_any_criteria and intent_data.get("intent") == "search_companies":
                decision["route"] = "clarification"
                decision["confidence"] = 0.8
                decision["method"] = decision.get("method", "") + "_missing_search_criteria"
                adjustments.append("search_to_clarification_no_criteria")
                logger.info(f"[{thread_id}] Vague search detected - forcing clarification")
            elif has_any_criteria and decision.get("route") == "clarification":
                # Override: We have criteria but got routed to clarification
                decision["route"] = "search"
                decision["confidence"] = max(decision.get("confidence", 0.5), 0.7)
                decision["method"] = decision.get("method", "") + "_has_criteria_override"
                adjustments.append("clarification_to_search_has_criteria")
                logger.info(f"[{thread_id}] Has criteria (normalized={has_criteria_normalized}, extracted={has_criteria_extracted}) - overriding to search")

        if adjustments:
            decision["adjustments"] = adjustments
            logger.info(f"[{thread_id}] Decision adjustments: {adjustments}")

        return decision

    # =========================================================================
    # QUALITY ASSESSMENT
    # =========================================================================

    def _assess_analysis_quality(self, factor_analyses: Dict[str, Any], inputs: Dict[str, Any]) -> str:
        """Assess overall quality of the hybrid analysis."""
        quality_score = 0.0

        successful_factors = sum(1 for a in factor_analyses.values() if a.get("factor_success", False))
        quality_score += (successful_factors / max(len(factor_analyses), 1)) * 0.4

        confidences = [a.get("factor_confidence", 0.0) for a in factor_analyses.values()]
        avg_confidence = sum(confidences) / max(len(confidences), 1)
        quality_score += avg_confidence * 0.3

        context_data = inputs.get("context_data", {})
        if context_data.get("shown_companies", 0) > 0:
            quality_score += 0.1
        if context_data.get("has_search_history", False):
            quality_score += 0.1
        if context_data.get("turn_count", 0) > 0:
            quality_score += 0.1

        if quality_score >= 0.8:
            return "high"
        elif quality_score >= 0.6:
            return "medium"
        elif quality_score >= 0.4:
            return "low"
        else:
            return "very_low"

    def _assess_context_richness(self, context: Dict[str, Any]) -> str:
        """Assess context richness for confidence calibration."""
        context = self._safe_dict(context)
        score = 0

        turn_count = context.get("turn_count", 0) or 0
        if turn_count > 3:
            score += 3
        elif turn_count > 1:
            score += 1

        shown_companies = context.get("shown_companies", 0)
        if isinstance(shown_companies, list):
            shown_companies = len(shown_companies)
        if shown_companies > 5:
            score += 2
        elif shown_companies > 0:
            score += 1

        if context.get("has_search_history"):
            score += 1

        if score >= 6:
            return "rich_context"
        elif score >= 3:
            return "some_context"
        elif score >= 1:
            return "minimal_context"
        else:
            return "no_context"

    def _check_context_requirements(self, requirements: List[str], inputs: Dict[str, Any]) -> bool:
        """Check if context requirements are met."""
        if not requirements:
            return True

        context_data = self._safe_dict(inputs.get("context_data"))

        for requirement in requirements:
            if requirement == "previous_results":
                if not context_data.get("shown_companies"):
                    return False
            elif requirement == "profile_data":
                if not inputs.get("user_data", {}).get("profile"):
                    return False
            elif requirement == "search_history":
                if not context_data.get("has_search_history"):
                    return False

        return True

    # =========================================================================
    # LOGGING
    # =========================================================================

    def _log_routing_inputs(self, inputs: Dict[str, Any], thread_id: str):
        """Log routing inputs for debugging."""
        intent_data = inputs.get("intent_data", {})
        context_data = inputs.get("context_data", {})

        logger.info(f"[{thread_id}] HYBRID ROUTING INPUTS:")
        logger.info(f"  Intent: {intent_data.get('intent')} (confidence: {intent_data.get('confidence', 0):.2f})")
        logger.info(f"  Turn Count: {context_data.get('turn_count', 0)}")
        logger.info(f"  Shown Companies: {context_data.get('shown_companies', 0)}")
        logger.info(f"  Has Search History: {context_data.get('has_search_history', False)}")

        semantic_data = self._safe_dict(inputs.get("semantic_data"))
        if semantic_data:
            action_signals = self._safe_dict(semantic_data.get("action_signals"))
            if action_signals.get("suggested_action"):
                logger.info(f"  Semantic Suggestion: {action_signals.get('suggested_action')}")

        action_data = self._safe_dict(inputs.get("action_data"))
        if action_data:
            final_decision = self._safe_dict(action_data.get("final_decision"))
            if final_decision.get("action"):
                logger.info(f"  Inferred Action: {final_decision.get('action')}")

    def _log_final_decision(self, decision: Dict[str, Any], thread_id: str):
        """Log final routing decision."""
        logger.info(f"\n{'='*60}")
        logger.info(f"HYBRID ROUTING DECISION")
        logger.info(f"Thread ID: {thread_id}")
        logger.info(f"Route: {decision.get('route')}")
        logger.info(f"Confidence: {decision.get('confidence', 0):.3f}")
        logger.info(f"Method: {decision.get('method', 'unknown')}")

        reasoning = decision.get("reasoning", [])
        if reasoning:
            logger.info(f"  Key Reasoning: {', '.join(reasoning[:3])}")

        adjustments = decision.get("adjustments", [])
        if adjustments:
            logger.info(f"  Adjustments: {', '.join(adjustments)}")

        logger.info(f"{'='*60}\n")

    # =========================================================================
    # UTILITY METHODS
    # =========================================================================

    def _safe_dict(self, value: Any) -> Dict[str, Any]:
        """Safely get a dict value."""
        if value is None or not isinstance(value, dict):
            return {}
        return value

    def _safe_list(self, value: Any) -> List[Any]:
        """Safely get a list value."""
        if value is None or not isinstance(value, list):
            return []
        return value

    def _safe_str(self, value: Any) -> str:
        """Safely get a string value."""
        if value is None:
            return ""
        return str(value)


# =============================================================================
# SINGLETON INSTANCE
# =============================================================================

_routing_service: Optional[RoutingService] = None


def get_routing_service() -> RoutingService:
    """Get or create the routing service singleton."""
    global _routing_service
    if _routing_service is None:
        _routing_service = RoutingService()
    return _routing_service
