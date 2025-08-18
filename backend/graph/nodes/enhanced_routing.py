# backend/graph/nodes/enhanced_routing.py
"""
STRUCTURAL ENHANCEMENT: Multi-Intent Routing System
Handles compound queries, intent prioritization, and context management
Designed for scalability and complex user behavior patterns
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
error_handler = get_error_handler("enhanced_routing")

# Enhanced routing thresholds
ROUTING_THRESHOLDS = {
    "very_high_confidence": 0.90,
    "high_confidence": 0.85,
    "medium_confidence": 0.65,
    "low_confidence": 0.45,
    "minimum_confidence": 0.25
}

# Enhanced intent routing rules with multi-intent support
ENHANCED_INTENT_ROUTING_RULES = {
    "search_companies": {
        "primary_route": "search",
        "requirements": ["has_search_criteria_or_context"],
        "fallback_route": "clarification",
        "clarification_type": "search_criteria",
        "context_handling": "extract_and_use",
        "multi_intent_support": True
    },
    "get_more_results": {
        "primary_route": "search",
        "requirements": ["has_previous_search_or_context"],
        "fallback_route": "response_generation",
        "response_type": "no_previous_search",
        "context_handling": "continuation",
        "multi_intent_support": False
    },
    "ask_information": {
        "primary_route": "response_generation",
        "requirements": [],
        "response_type": "answer_question",
        "context_handling": "informational",
        "multi_intent_support": True
    },
    "share_info": {
        "primary_route": "response_generation",
        "requirements": [],
        "response_type": "acknowledge_and_guide",
        "context_handling": "store_and_acknowledge",
        "multi_intent_support": True
    },
    "conversation_flow": {
        "primary_route": "response_generation",
        "requirements": [],
        "response_type": "conversation_flow",
        "context_handling": "social_interaction",
        "multi_intent_support": False
    },
    "unclear": {
        "primary_route": "clarification",
        "requirements": [],
        "clarification_type": "understand_intent",
        "context_handling": "minimal",
        "multi_intent_support": False
    }
}

class EnhancedRoutingEngine:
    """
    Structural component for intelligent multi-intent routing
    Handles compound queries and context-aware decision making
    """
    
    def __init__(self):
        self.routing_rules = ENHANCED_INTENT_ROUTING_RULES
        self.confidence_factors = {}
    
    def analyze_routing_context(self, state: ConversationState) -> Dict[str, Any]:
        """
        Enhanced context analysis for routing decisions
        Handles multi-intent scenarios and compound queries
        """
        metadata = state.get("extraction_metadata", {})
        extracted = state.get("extracted_fields", {})
        context = state.get("conversation_context", {})
        profile = state.get("profile", {})
        
        # Multi-intent analysis
        primary_intent = metadata.get("intent", "unclear")
        detected_intents = metadata.get("detected_intents", {})
        supporting_intents = metadata.get("supporting_intents", [])
        intent_analysis = metadata.get("intent_analysis", {})
        
        return {
            # Enhanced intent information
            "primary_intent": primary_intent,
            "detected_intents": detected_intents,
            "supporting_intents": supporting_intents,
            "compound_query": intent_analysis.get("compound_query", False),
            "complexity_score": metadata.get("complexity_score", 0.0),
            
            # Confidence and extraction
            "confidence": metadata.get("confidence", 0.0),
            "extraction_success": metadata.get("success", False),
            "reasoning": metadata.get("reasoning", ""),
            "ambiguities": metadata.get("ambiguities", []),
            
            # Enhanced criteria checking
            "extracted_fields": extracted,
            "has_search_criteria": self._has_enhanced_search_criteria(extracted),
            "has_context_sharing": intent_analysis.get("context_sharing", False),
            "has_action_request": intent_analysis.get("action_request", False),
            
            # Conversation context - enhanced
            "conversation_phase": context.get("conversation_phase", ConversationPhase.GREETING),
            "turn_count": context.get("turn_count", 0),
            "has_previous_search": self._has_enhanced_previous_search(context),
            "shown_companies_count": len(context.get("shown_companies", [])),
            "search_history_count": len(context.get("search_history", [])),
            
            # User profile analysis
            "profile_completeness": len(profile),
            "user_has_goals": bool(profile.get("career_goal")),
            "user_has_experience": bool(profile.get("years_experience")),
            
            # System state
            "thread_id": state.get("thread_id"),
            "timestamp": datetime.now().isoformat()
        }
    
    def _has_enhanced_search_criteria(self, extracted_fields: Dict[str, Any]) -> bool:
        """
        Enhanced search criteria detection
        Considers both explicit search criteria and contextual information
        """
        # Direct search criteria
        search_criteria = [
            extracted_fields.get("target_industry"),
            extracted_fields.get("location"),
            extracted_fields.get("company_type"),
            extracted_fields.get("specific_company")
        ]
        
        # Contextual criteria that can be used for search
        contextual_criteria = [
            extracted_fields.get("current_role"),
            extracted_fields.get("skills"),
            extracted_fields.get("education"),
            extracted_fields.get("career_goal"),
            extracted_fields.get("work_preferences")
        ]
        
        # We have criteria if either direct OR contextual information is available
        has_direct = any(criteria for criteria in search_criteria)
        has_contextual = any(criteria for criteria in contextual_criteria)
        
        return has_direct or has_contextual
    
    def _has_enhanced_previous_search(self, context: Dict[str, Any]) -> bool:
        """
        Enhanced previous search detection
        More flexible detection of search context
        """
        # Direct search context
        has_current_search = bool(context.get("current_search"))
        has_search_history = len(context.get("search_history", [])) > 0
        has_shown_companies = len(context.get("shown_companies", [])) > 0
        
        return has_current_search or has_search_history or has_shown_companies
    
    def perform_enhanced_routing_analysis(self, routing_context: Dict[str, Any], thread_id: str) -> Dict[str, Any]:
        """
        Enhanced routing analysis with multi-intent support
        Handles compound queries and context prioritization
        """
        logger.info(f"[{thread_id}] Starting enhanced routing analysis")
        
        primary_intent = routing_context["primary_intent"]
        detected_intents = routing_context["detected_intents"]
        compound_query = routing_context["compound_query"]
        confidence = routing_context["confidence"]
        
        # Get routing rule for primary intent
        routing_rule = self.routing_rules.get(primary_intent, self.routing_rules["unclear"])
        
        logger.info(f"[{thread_id}] Primary intent: {primary_intent} | Compound: {compound_query}")
        logger.info(f"[{thread_id}] Detected intents: {list(detected_intents.keys())}")
        
        # Enhanced requirement checking
        requirements_met = self._check_enhanced_requirements(
            routing_rule["requirements"], 
            routing_context, 
            thread_id
        )
        
        # Calculate enhanced confidence factors
        confidence_factors = self._calculate_enhanced_confidence_factors(routing_context, thread_id)
        
        # Make enhanced routing decision
        routing_decision = self._make_enhanced_routing_decision(
            routing_rule, requirements_met, confidence, confidence_factors, 
            compound_query, detected_intents, thread_id
        )
        
        # Add multi-intent handling strategy
        routing_decision["multi_intent_strategy"] = self._determine_multi_intent_strategy(
            primary_intent, detected_intents, compound_query, routing_context
        )
        
        return routing_decision
    
    def _check_enhanced_requirements(self, requirements: List[str], context: Dict[str, Any], thread_id: str) -> Dict[str, Any]:
        """Enhanced requirement checking with flexible criteria"""
        
        results = {
            "all_met": True,
            "met": [],
            "missing": [],
            "details": {}
        }
        
        for requirement in requirements:
            met = False
            details = {}
            
            if requirement == "has_search_criteria_or_context":
                # More flexible: accept either search criteria OR contextual information
                has_criteria = context["has_search_criteria"]
                has_context = context["has_context_sharing"]
                has_extracted = bool(context["extracted_fields"])
                
                met = has_criteria or has_context or has_extracted
                details = {
                    "has_search_criteria": has_criteria,
                    "has_context_sharing": has_context,
                    "has_extracted_fields": has_extracted,
                    "extracted_fields": list(context["extracted_fields"].keys())
                }
                
            elif requirement == "has_previous_search_or_context":
                # Accept either previous search OR current context
                has_previous = context["has_previous_search"]
                has_current_context = bool(context["extracted_fields"]) or context["compound_query"]
                
                met = has_previous or has_current_context
                details = {
                    "has_previous_search": has_previous,
                    "has_current_context": has_current_context,
                    "shown_companies_count": context["shown_companies_count"]
                }
                
            # Add other requirement types as needed
            
            if met:
                results["met"].append(requirement)
            else:
                results["missing"].append(requirement)
                results["all_met"] = False
            
            results["details"][requirement] = details
        
        logger.debug(f"[{thread_id}] Enhanced requirements: {len(results['met'])}/{len(requirements)} met")
        
        return results
    
    def _calculate_enhanced_confidence_factors(self, context: Dict[str, Any], thread_id: str) -> Dict[str, float]:
        """Enhanced confidence calculation with multi-intent awareness"""
        
        factors = {
            "extraction_confidence": context["confidence"],
            "complexity_bonus": 0.0,
            "context_consistency": 1.0,
            "multi_intent_clarity": 1.0,
            "conversation_coherence": 1.0,
            "profile_alignment": 1.0,
            "overall": 1.0
        }
        
        # Complexity bonus for well-structured compound queries
        if context["compound_query"] and context["confidence"] > 0.7:
            factors["complexity_bonus"] = 0.1
        
        # Multi-intent clarity factor
        detected_intents = context["detected_intents"]
        if len(detected_intents) > 1:
            # If multiple intents are detected with high confidence, it's clear
            high_conf_intents = sum(1 for intent_data in detected_intents.values() 
                                  if intent_data["confidence"] > 0.7)
            if high_conf_intents >= 2:
                factors["multi_intent_clarity"] = 1.1
            else:
                factors["multi_intent_clarity"] = 0.95
        
        # Context sharing + action request is natural pattern
        if context["has_context_sharing"] and context["has_action_request"]:
            factors["conversation_coherence"] = 1.1
        
        # Profile completeness factor
        if context["profile_completeness"] > 3:
            factors["profile_alignment"] = 1.05
        
        # Calculate overall factor
        factors["overall"] = (
            factors["extraction_confidence"] * 0.4 +
            (1.0 + factors["complexity_bonus"]) * 0.2 +
            factors["context_consistency"] * 0.15 +
            factors["multi_intent_clarity"] * 0.15 +
            factors["conversation_coherence"] * 0.1
        )
        
        logger.debug(f"[{thread_id}] Enhanced confidence factors: overall={factors['overall']:.3f}")
        
        return factors
    
    def _make_enhanced_routing_decision(
        self, 
        routing_rule: Dict[str, Any], 
        requirements_met: Dict[str, Any],
        confidence: float,
        confidence_factors: Dict[str, float],
        compound_query: bool,
        detected_intents: Dict[str, Any],
        thread_id: str
    ) -> Dict[str, Any]:
        """Make enhanced routing decision with multi-intent support"""
        
        # Calculate adjusted confidence
        adjusted_confidence = min(confidence * confidence_factors["overall"], 1.0)
        
        # Enhanced routing logic
        if requirements_met["all_met"] and adjusted_confidence >= ROUTING_THRESHOLDS["minimum_confidence"]:
            # Primary route with enhanced reasoning
            route = routing_rule["primary_route"]
            reason = "enhanced_primary_route"
            
            if compound_query:
                reason += "_compound_query"
            
            route_confidence = adjusted_confidence
            
            logger.info(f"[{thread_id}] Enhanced primary route selected: {route}")
            
        else:
            # Fallback route with enhanced fallback logic
            route = routing_rule.get("fallback_route", "clarification")
            
            if compound_query and not requirements_met["all_met"]:
                # For compound queries, try to be more helpful
                route = "response_generation"
                reason = "compound_query_helpful_fallback"
            else:
                reason = f"requirements_not_met: {requirements_met['missing']}"
            
            route_confidence = max(0.6, adjusted_confidence * 0.8)  # Fallback confidence
            
            logger.warning(f"[{thread_id}] Enhanced fallback route: {route} | Reason: {reason}")
        
        # Construct enhanced decision
        decision = {
            "route": route,
            "reason": reason,
            "confidence": route_confidence,
            "adjusted_confidence": adjusted_confidence,
            "primary_intent": routing_rule,
            "requirements_analysis": requirements_met,
            "confidence_factors": confidence_factors,
            "compound_query": compound_query,
            "detected_intents_count": len(detected_intents),
            "decision_timestamp": datetime.now().isoformat(),
            "enhancement_version": "multi_intent_v1"
        }
        
        # Add route-specific parameters
        if route == "clarification":
            decision["clarification_type"] = routing_rule.get("clarification_type", "general")
        
        if route == "response_generation":
            decision["response_type"] = routing_rule.get("response_type", "general")
        
        if route == "search":
            decision["context_handling"] = routing_rule.get("context_handling", "standard")
        
        return decision
    
    def _determine_multi_intent_strategy(
        self, 
        primary_intent: str, 
        detected_intents: Dict[str, Any], 
        compound_query: bool, 
        context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Determine strategy for handling multiple intents"""
        
        strategy = {
            "type": "single_intent",
            "primary_action": primary_intent,
            "context_actions": [],
            "sequential_processing": False
        }
        
        if compound_query and len(detected_intents) > 1:
            # Determine multi-intent strategy
            has_share_info = "share_info" in detected_intents
            has_search = "search_companies" in detected_intents
            has_question = "ask_information" in detected_intents
            
            if has_share_info and has_search:
                strategy = {
                    "type": "context_then_action",
                    "primary_action": "search_companies",
                    "context_actions": ["store_profile_info"],
                    "sequential_processing": True,
                    "description": "Store shared context, then execute search"
                }
            
            elif has_share_info and has_question:
                strategy = {
                    "type": "context_enhanced_response",
                    "primary_action": "ask_information",
                    "context_actions": ["acknowledge_context"],
                    "sequential_processing": False,
                    "description": "Answer question with context acknowledgment"
                }
            
            else:
                strategy = {
                    "type": "multi_intent_parallel",
                    "primary_action": primary_intent,
                    "context_actions": [intent for intent in detected_intents.keys() if intent != primary_intent],
                    "sequential_processing": False,
                    "description": f"Handle {primary_intent} while acknowledging other intents"
                }
        
        return strategy

@track_node_execution("enhanced_routing")
async def enhanced_intelligent_routing(state: ConversationState) -> ConversationState:
    """
    STRUCTURAL ENHANCEMENT: Multi-intent routing with compound query support
    Handles complex user behavior patterns with intelligent prioritization
    """
    thread_id = state.get("thread_id", "unknown")
    
    logger.info(f"\n{'='*90}")
    logger.info(f"ENHANCED ROUTING - MULTI-INTENT DECISION ENGINE")
    logger.info(f"Thread ID: {thread_id}")
    logger.info(f"{'='*90}")
    
    try:
        # Initialize enhanced routing engine
        routing_engine = EnhancedRoutingEngine()
        
        # Phase 1: Analyze routing context (enhanced)
        routing_context = routing_engine.analyze_routing_context(state)
        
        # Log enhanced context
        _log_enhanced_routing_context(routing_context, thread_id)
        
        # Phase 2: Perform enhanced routing analysis
        routing_decision = routing_engine.perform_enhanced_routing_analysis(routing_context, thread_id)
        
        # Phase 3: Validate and adjust routing decision
        validated_decision = _validate_enhanced_routing_decision(routing_decision, routing_context, thread_id)
        
        # Phase 4: Apply enhanced routing decision to state
        _apply_enhanced_routing_decision(state, validated_decision, thread_id)
        
        # Phase 5: Log final enhanced routing decision
        _log_enhanced_routing_decision(validated_decision, thread_id)
        
        return state
        
    except Exception as e:
        error_id = error_handler.capture_error(
            e, 
            thread_id=thread_id,
            context={"stage": "enhanced_routing_node"}
        )
        
        logger.error(f"[{thread_id}] Enhanced routing node error: {error_id}")
        
        # Graceful fallback
        state["next_action"] = "response_generation"
        state["routing_confidence"] = 0.0
        state["routing_decision"] = {
            "route": "response_generation",
            "reason": "error_fallback",
            "error_id": error_id,
            "enhancement_version": "multi_intent_v1"
        }
        
        return state

def _validate_enhanced_routing_decision(
    decision: Dict[str, Any], 
    context: Dict[str, Any], 
    thread_id: str
) -> Dict[str, Any]:
    """Enhanced validation with multi-intent awareness"""
    
    logger.debug(f"[{thread_id}] Validating enhanced routing decision")
    
    adjustments = []
    
    # Enhanced validation logic
    confidence = decision["confidence"]
    compound_query = decision["compound_query"]
    route = decision["route"]
    
    # For very low confidence compound queries, try to be more helpful
    if compound_query and confidence < ROUTING_THRESHOLDS["low_confidence"]:
        if route == "clarification":
            decision["route"] = "response_generation"
            decision["response_type"] = "helpful_guidance"
            decision["reason"] = "low_confidence_compound_query"
            adjustments.append("Switched to helpful guidance for low-confidence compound query")
    
    # For high complexity but reasonable confidence, boost confidence
    if context["complexity_score"] > 0.7 and confidence > 0.6:
        decision["confidence"] = min(0.9, confidence * 1.1)
        adjustments.append("Boosted confidence for well-structured complex query")
    
    # Multi-intent strategy validation
    multi_intent_strategy = decision.get("multi_intent_strategy", {})
    if multi_intent_strategy.get("type") == "context_then_action":
        # Ensure we can handle the sequential processing
        decision["sequential_processing_required"] = True
        adjustments.append("Flagged for sequential multi-intent processing")
    
    decision["validation_adjustments"] = adjustments
    
    if adjustments:
        logger.info(f"[{thread_id}] Enhanced validation adjustments: {adjustments}")
    
    return decision

def _apply_enhanced_routing_decision(state: ConversationState, decision: Dict[str, Any], thread_id: str):
    """Apply enhanced routing decision to state with multi-intent support"""
    
    route = decision["route"]
    
    # Set primary routing fields (enhanced)
    state["next_action"] = route
    state["routing_confidence"] = decision["confidence"]
    state["routing_decision"] = decision
    
    # Enhanced route-specific fields
    if route == "clarification":
        clarification_type = decision.get("clarification_type", "general")
        state["clarification_needed"] = clarification_type
        logger.info(f"[{thread_id}] Enhanced clarification type: {clarification_type}")
    
    elif route == "response_generation":
        response_type = decision.get("response_type", "general")
        state["response_type"] = response_type
        logger.info(f"[{thread_id}] Enhanced response type: {response_type}")
    
    elif route == "search":
        context_handling = decision.get("context_handling", "standard")
        state["search_context_handling"] = context_handling
        logger.info(f"[{thread_id}] Enhanced search context handling: {context_handling}")
    
    # Multi-intent strategy application
    multi_intent_strategy = decision.get("multi_intent_strategy", {})
    if multi_intent_strategy.get("type") != "single_intent":
        state["multi_intent_strategy"] = multi_intent_strategy
        logger.info(f"[{thread_id}] Multi-intent strategy: {multi_intent_strategy['type']}")
    
    # Track enhanced routing decision in context
    context = state.get("conversation_context", {})
    context["last_enhanced_routing_decision"] = decision
    context["last_intent"] = decision.get("primary_intent", "unclear")
    context["compound_query_processed"] = decision.get("compound_query", False)
    state["conversation_context"] = context

def _log_enhanced_routing_context(context: Dict[str, Any], thread_id: str):
    """Log enhanced routing context"""
    
    logger.info(f"[{thread_id}] ENHANCED ROUTING CONTEXT:")
    logger.info(f"  Primary Intent: {context['primary_intent']} (conf: {context['confidence']:.3f})")
    logger.info(f"  Detected Intents: {list(context['detected_intents'].keys())}")
    logger.info(f"  Compound Query: {context['compound_query']}")
    logger.info(f"  Complexity Score: {context['complexity_score']:.2f}")
    logger.info(f"  Context Sharing: {context['has_context_sharing']}")
    logger.info(f"  Action Request: {context['has_action_request']}")
    logger.info(f"  Search Criteria: {context['has_search_criteria']}")
    logger.info(f"  Previous Search: {context['has_previous_search']}")
    
    if context['extracted_fields']:
        logger.info(f"  Extracted Fields: {list(context['extracted_fields'].keys())}")

def _log_enhanced_routing_decision(decision: Dict[str, Any], thread_id: str):
    """Log enhanced routing decision with comprehensive details"""
    
    logger.info(f"\n{'='*80}")
    logger.info(f"ENHANCED ROUTING DECISION SUMMARY")
    logger.info(f"Thread ID: {thread_id}")
    logger.info(f"Route: {decision['route']}")
    logger.info(f"Reason: {decision['reason']}")
    logger.info(f"Confidence: {decision['confidence']:.3f} (adjusted: {decision.get('adjusted_confidence', 0):.3f})")
    logger.info(f"Compound Query: {decision['compound_query']}")
    logger.info(f"Detected Intents: {decision['detected_intents_count']}")
    
    # Multi-intent strategy
    multi_intent = decision.get("multi_intent_strategy", {})
    if multi_intent.get("type") != "single_intent":
        logger.info(f"Multi-Intent Strategy: {multi_intent['type']}")
        logger.info(f"Primary Action: {multi_intent['primary_action']}")
        if multi_intent.get("context_actions"):
            logger.info(f"Context Actions: {multi_intent['context_actions']}")
    
    # Route-specific information
    if decision.get("clarification_type"):
        logger.info(f"Clarification Type: {decision['clarification_type']}")
    
    if decision.get("response_type"):
        logger.info(f"Response Type: {decision['response_type']}")
    
    # Validation adjustments
    adjustments = decision.get("validation_adjustments", [])
    if adjustments:
        logger.info(f"Validation Adjustments: {adjustments}")
    
    logger.info(f"Enhancement Version: {decision.get('enhancement_version', 'unknown')}")
    logger.info(f"{'='*80}\n")