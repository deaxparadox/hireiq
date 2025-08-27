#!/usr/bin/env python3
"""
Test Script: Multi-Turn Contextual Routing vs Intent-Only Routing
================================================================

This script simulates a realistic multi-turn conversation where:
- Turn 1: Clear intent (both systems work)
- Turn 2: Ambiguous filter message (contextual routing shines)
- Turn 3: Reference message (intent-only fails)
- Turn 4: Refinement message (contextual routing essential)

We'll compare how each system handles these progressively ambiguous messages.
"""

import asyncio
import json
from datetime import datetime
from typing import Dict, Any, List

# Simulate conversation state
class ConversationState:
    def __init__(self):
        self.state = {
            "thread_id": f"test_{datetime.now().timestamp()}",
            "messages": [],
            "profile": {},
            "conversation_context": {"turn_count": 0},
            "trajectory": {"actions": [], "intents": [], "entities": []},
            "active_context": {"shown_companies": [], "search_params": {}},
            "semantic_analysis": {},
            "action_inference": {},
            "reference_resolution": {},
            "routing_decision": {}
        }
    
    def update(self, updates: Dict[str, Any]):
        self.state.update(updates)
    
    def get(self, key: str, default=None):
        return self.state.get(key, default)

# Simulate our contextual routing system
class ContextualRoutingSimulator:
    def __init__(self):
        self.name = "Contextual Multi-Factor Routing"
    
    async def process_message(self, message: str, state: ConversationState) -> Dict[str, Any]:
        """Simulate our full contextual routing pipeline"""
        
        # 1. Extraction (Gemini)
        extraction = self._simulate_extraction(message, state)
        
        # 2. Semantic Parser  
        semantic = self._simulate_semantic_parser(message, state)
        
        # 3. Action Inference
        action_inference = self._simulate_action_inference(state, semantic)
        
        # 4. Reference Resolver
        references = self._simulate_reference_resolver(message, state)
        
        # 5. Hybrid Routing
        routing = self._simulate_hybrid_routing(extraction, semantic, action_inference, state)
        
        return {
            "extraction": extraction,
            "semantic_analysis": semantic,
            "action_inference": action_inference,
            "reference_resolution": references,
            "routing_decision": routing,
            "final_route": routing["route"],
            "confidence": routing["confidence"]
        }
    
    def _simulate_extraction(self, message: str, state: ConversationState) -> Dict[str, Any]:
        """Simulate Gemini extraction"""
        message_lower = message.lower()
        
        if "data scientist" in message_lower and "companies" in message_lower:
            return {
                "intent": "search_companies",
                "confidence": 0.90,
                "entities": {"current_role": "data scientist", "target": "companies"}
            }
        elif "europe" in message_lower and ("only" in message_lower or "just" in message_lower):
            return {
                "intent": "search_companies",  # Gemini thinks it's a search
                "confidence": 0.60,  # But lower confidence due to incompleteness
                "entities": {"location": "Europe"}
            }
        elif "tell me about" in message_lower and ("second" in message_lower or "third" in message_lower):
            return {
                "intent": "get_company_info",
                "confidence": 0.70,
                "entities": {"target": "company_info"}
            }
        elif "more like" in message_lower or "similar" in message_lower:
            return {
                "intent": "search_companies",
                "confidence": 0.65,
                "entities": {"similarity_request": True}
            }
        else:
            return {
                "intent": "unknown",
                "confidence": 0.30,
                "entities": {}
            }
    
    def _simulate_semantic_parser(self, message: str, state: ConversationState) -> Dict[str, Any]:
        """Simulate semantic pattern detection"""
        message_lower = message.lower()
        patterns = []
        action_signals = {}
        
        if "only" in message_lower or "just" in message_lower:
            patterns.append("filter_detected")
            action_signals = {"suggested_action": "filter", "confidence": 0.85}
        
        if any(word in message_lower for word in ["this", "that", "second", "third", "first"]):
            patterns.append("reference_detected")
        
        if "tell me about" in message_lower:
            patterns.append("information_request")
            action_signals = {"suggested_action": "info", "confidence": 0.80}
        
        if "more like" in message_lower or "similar" in message_lower:
            patterns.append("similarity_request")
            action_signals = {"suggested_action": "search_similar", "confidence": 0.75}
        
        if not patterns:
            patterns.append("search_criteria")
            action_signals = {"suggested_action": "search", "confidence": 0.80}
        
        return {
            "patterns_detected": patterns,
            "action_signals": action_signals,
            "reference_analysis": {"has_references": "reference_detected" in patterns}
        }
    
    def _simulate_action_inference(self, state: ConversationState, semantic: Dict[str, Any]) -> Dict[str, Any]:
        """Simulate trajectory-based action inference"""
        trajectory = state.get("trajectory", {})
        actions = trajectory.get("actions", [])
        shown_companies = state.get("active_context", {}).get("shown_companies", [])
        
        if not actions:  # First message
            return {
                "final_decision": {
                    "action": "SEARCH",
                    "confidence": 0.90,
                    "reasoning": ["new_conversation", "clear_search_intent"]
                }
            }
        
        if len(shown_companies) > 0 and "filter_detected" in semantic.get("patterns_detected", []):
            return {
                "final_decision": {
                    "action": "FILTER",
                    "confidence": 0.88,
                    "reasoning": ["has_shown_companies", "filter_pattern", "refinement_detected"]
                }
            }
        
        if "reference_detected" in semantic.get("patterns_detected", []):
            return {
                "final_decision": {
                    "action": "REFERENCE",
                    "confidence": 0.85,
                    "reasoning": ["reference_pattern", "information_request"]
                }
            }
        
        if "similarity_request" in semantic.get("patterns_detected", []):
            return {
                "final_decision": {
                    "action": "SEARCH_SIMILAR",
                    "confidence": 0.80,
                    "reasoning": ["similarity_pattern", "expansion_request"]
                }
            }
        
        return {
            "final_decision": {
                "action": "SEARCH",
                "confidence": 0.60,
                "reasoning": ["fallback_search"]
            }
        }
    
    def _simulate_reference_resolver(self, message: str, state: ConversationState) -> Dict[str, Any]:
        """Simulate reference resolution"""
        message_lower = message.lower()
        shown_companies = state.get("active_context", {}).get("shown_companies", [])
        
        if not shown_companies:
            return {"has_references": False, "resolved_companies": []}
        
        if "second" in message_lower and len(shown_companies) >= 2:
            return {
                "has_references": True,
                "resolved_companies": [shown_companies[1]],
                "resolution_method": "positional",
                "confidence": 0.95
            }
        
        if "third" in message_lower and len(shown_companies) >= 3:
            return {
                "has_references": True,
                "resolved_companies": [shown_companies[2]],
                "resolution_method": "positional",
                "confidence": 0.95
            }
        
        return {"has_references": False, "resolved_companies": []}
    
    def _simulate_hybrid_routing(self, extraction: Dict, semantic: Dict, action_inference: Dict, state: ConversationState) -> Dict[str, Any]:
        """Simulate multi-factor hybrid routing"""
        
        # Multi-factor scoring
        intent_confidence = extraction.get("confidence", 0.0)
        semantic_confidence = semantic.get("action_signals", {}).get("confidence", 0.0)
        action_confidence = action_inference.get("final_decision", {}).get("confidence", 0.0)
        
        # Context scoring
        shown_companies = state.get("active_context", {}).get("shown_companies", [])
        context_score = 0.8 if len(shown_companies) > 0 else 0.6
        
        # Weighted scoring (Intent 30%, Semantic 25%, Action 25%, Context 20%)
        final_score = (
            intent_confidence * 0.30 +
            semantic_confidence * 0.25 +
            action_confidence * 0.25 +
            context_score * 0.20
        )
        
        # Determine route
        inferred_action = action_inference.get("final_decision", {}).get("action", "SEARCH")
        
        if inferred_action == "FILTER":
            route = "context_filter"
        elif inferred_action == "REFERENCE":
            route = "response_generation"
        elif inferred_action == "SEARCH_SIMILAR":
            route = "search"
        else:
            route = "search"
        
        return {
            "route": route,
            "method": "multi_factor_hybrid",
            "confidence": final_score,
            "factor_scores": {
                "intent_confidence": intent_confidence,
                "semantic_confidence": semantic_confidence,
                "action_confidence": action_confidence,
                "context_score": context_score
            },
            "reasoning": [
                f"Intent: {extraction.get('intent')} ({intent_confidence:.2f})",
                f"Semantic: {semantic.get('action_signals', {}).get('suggested_action')} ({semantic_confidence:.2f})",
                f"Action: {inferred_action} ({action_confidence:.2f})"
            ]
        }

# Simulate simple intent-only routing
class IntentOnlyRoutingSimulator:
    def __init__(self):
        self.name = "Intent-Only Routing (Legacy)"
    
    async def process_message(self, message: str, state: ConversationState) -> Dict[str, Any]:
        """Simulate simple intent-based routing"""
        
        # Only extraction (Gemini)
        extraction = self._simulate_extraction(message, state)
        
        # Simple intent-based routing
        routing = self._simple_intent_routing(extraction)
        
        return {
            "extraction": extraction,
            "routing_decision": routing,
            "final_route": routing["route"],
            "confidence": extraction["confidence"]
        }
    
    def _simulate_extraction(self, message: str, state: ConversationState) -> Dict[str, Any]:
        """Same extraction as contextual system"""
        message_lower = message.lower()
        
        if "data scientist" in message_lower and "companies" in message_lower:
            return {
                "intent": "search_companies",
                "confidence": 0.90,
                "entities": {"current_role": "data scientist", "target": "companies"}
            }
        elif "europe" in message_lower and ("only" in message_lower or "just" in message_lower):
            return {
                "intent": "search_companies",  # Gemini thinks it's a search
                "confidence": 0.60,
                "entities": {"location": "Europe"}
            }
        elif "tell me about" in message_lower and ("second" in message_lower or "third" in message_lower):
            return {
                "intent": "get_company_info",
                "confidence": 0.70,
                "entities": {"target": "company_info"}
            }
        elif "more like" in message_lower or "similar" in message_lower:
            return {
                "intent": "search_companies",
                "confidence": 0.65,
                "entities": {"similarity_request": True}
            }
        else:
            return {
                "intent": "unknown",
                "confidence": 0.30,
                "entities": {}
            }
    
    def _simple_intent_routing(self, extraction: Dict[str, Any]) -> Dict[str, Any]:
        """Simple intent-based routing decision"""
        intent = extraction.get("intent", "unknown")
        confidence = extraction.get("confidence", 0.0)
        
        if intent == "search_companies":
            if confidence > 0.7:
                route = "search"
            else:
                route = "clarification"  # Low confidence -> ask for clarification
        elif intent == "get_company_info":
            route = "response_generation"
        else:
            route = "clarification"
        
        return {
            "route": route,
            "method": "intent_only",
            "confidence": confidence,
            "reasoning": [f"Intent: {intent} → {route}"]
        }

async def simulate_conversation():
    """Simulate a multi-turn conversation with both routing systems"""
    
    print("🎭 CONTEXTUAL ROUTING TEST: Multi-Turn Ambiguous Conversation")
    print("=" * 80)
    
    # Initialize systems
    contextual_system = ContextualRoutingSimulator()
    intent_system = IntentOnlyRoutingSimulator()
    
    # Test conversation turns
    conversation = [
        "I'm a data scientist looking for companies to work at",
        "Only the ones in Europe",
        "Tell me about the second company",
        "Show me more companies like this one"
    ]
    
    # Simulate conversation state that builds up
    shared_state = ConversationState()
    
    for turn, message in enumerate(conversation, 1):
        print(f"\n🎯 TURN {turn}: \"{message}\"")
        print("-" * 60)
        
        # Update state with simulated results from previous turns
        if turn == 1:
            # After turn 1, we have 15 companies shown
            shared_state.update({
                "active_context": {
                    "shown_companies": [
                        {"name": "Spotify", "location": "Sweden", "industry": "Music Tech"},
                        {"name": "SAP", "location": "Germany", "industry": "Enterprise Software"},
                        {"name": "Adyen", "location": "Netherlands", "industry": "FinTech"},
                        # ... 12 more companies
                    ],
                    "search_params": {"role": "data scientist"}
                },
                "trajectory": {"actions": ["search"], "intents": ["search_companies"]}
            })
        elif turn == 2:
            # After filtering, we have 6 European companies
            shared_state.update({
                "active_context": {
                    "shown_companies": [
                        {"name": "Spotify", "location": "Sweden", "industry": "Music Tech"},
                        {"name": "SAP", "location": "Germany", "industry": "Enterprise Software"},
                        {"name": "Adyen", "location": "Netherlands", "industry": "FinTech"},
                        # ... 3 more European companies
                    ],
                    "active_filters": {"location": "Europe"},
                    "search_params": {"role": "data scientist", "location": "Europe"}
                },
                "trajectory": {"actions": ["search", "filter"], "intents": ["search_companies", "search_companies"]}
            })
        
        # Test both systems
        contextual_result = await contextual_system.process_message(message, shared_state)
        intent_result = await intent_system.process_message(message, shared_state)
        
        # Display results
        print(f"\n🚀 {contextual_system.name}:")
        print(f"   Final Route: {contextual_result['final_route']}")
        print(f"   Confidence: {contextual_result['confidence']:.3f}")
        if 'factor_scores' in contextual_result['routing_decision']:
            scores = contextual_result['routing_decision']['factor_scores']
            print(f"   Factor Breakdown:")
            print(f"     • Intent: {scores['intent_confidence']:.2f}")
            print(f"     • Semantic: {scores['semantic_confidence']:.2f}")
            print(f"     • Action: {scores['action_confidence']:.2f}")
            print(f"     • Context: {scores['context_score']:.2f}")
        print(f"   Decision Logic: {contextual_result['routing_decision']['reasoning']}")
        
        print(f"\n🔧 {intent_system.name}:")
        print(f"   Final Route: {intent_result['final_route']}")
        print(f"   Confidence: {intent_result['confidence']:.3f}")
        print(f"   Decision Logic: {intent_result['routing_decision']['reasoning']}")
        
        # Analysis
        print(f"\n📊 ANALYSIS:")
        if contextual_result['final_route'] != intent_result['final_route']:
            print(f"   🔴 DIFFERENT ROUTES!")
            print(f"   Contextual: {contextual_result['final_route']}")
            print(f"   Intent-Only: {intent_result['final_route']}")
            
            # Predict outcomes
            contextual_outcome = predict_outcome(contextual_result['final_route'], turn, message)
            intent_outcome = predict_outcome(intent_result['final_route'], turn, message)
            
            print(f"\n   🎯 PREDICTED OUTCOMES:")
            print(f"   Contextual: {contextual_outcome}")
            print(f"   Intent-Only: {intent_outcome}")
        else:
            print(f"   ✅ Both systems agree: {contextual_result['final_route']}")
        
        print(f"\n{'=' * 80}")

def predict_outcome(route: str, turn: int, message: str) -> str:
    """Predict what would happen with each routing decision"""
    if route == "search" and turn in [2, 4]:
        return "❌ WRONG: Full database search, loses context, shows irrelevant companies"
    elif route == "context_filter" and turn == 2:
        return "✅ CORRECT: Filters existing companies, preserves context"
    elif route == "response_generation" and turn == 3:
        return "✅ CORRECT: Shows info about specific company"
    elif route == "clarification" and turn in [2, 3]:
        return "⚠️ SUBOPTIMAL: Asks user to clarify when context is clear"
    elif route == "search" and turn == 1:
        return "✅ CORRECT: Initial search for data science companies"
    else:
        return f"🤔 UNCERTAIN: Route '{route}' for turn {turn}"

if __name__ == "__main__":
    asyncio.run(simulate_conversation())