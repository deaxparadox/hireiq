#!/usr/bin/env python3
"""
Comprehensive End-to-End Pipeline Test Suite
Tests all 14 nodes across multiple scenarios with detailed verification
"""

import os
import sys
import asyncio
import json
import time
from datetime import datetime
from typing import Dict, List, Any, Optional
from dataclasses import dataclass

# Add backend to path
sys.path.append('/Users/amritabhui/Desktop/career-advisor-bot/backend')

# Import the workflow and components
from graph.workflow_refactored import get_enhanced_workflow
from graph.state import ConversationState
from graph.nodes.semantic_parser import get_semantic_parser
from services.explainability_service import get_explainability_engine

@dataclass
class NodeResult:
    node_name: str
    success: bool
    message: str
    execution_time: float = 0.0
    expected_output: Dict = None
    actual_output: Dict = None

@dataclass
class TestCaseResult:
    test_id: str
    description: str
    success: bool
    node_results: List[NodeResult]
    total_time: float
    expected_dimensions: Dict
    actual_dimensions: Dict
    errors: List[str]

class ComprehensivePipelineTestSuite:
    def __init__(self):
        self.workflow = None
        self.semantic_parser = get_semantic_parser()
        self.explainability_engine = get_explainability_engine()
        self.test_results = []
        
    async def initialize(self):
        """Initialize the workflow for testing"""
        print("🔧 Initializing workflow...")
        try:
            self.workflow = await get_enhanced_workflow()
            print("✅ Workflow initialized successfully")
        except Exception as e:
            print(f"❌ Failed to initialize workflow: {e}")
            return False
        return True

    async def run_comprehensive_tests(self):
        """Run the comprehensive test suite"""
        print("="*80)
        print("🧪 COMPREHENSIVE CAREER ADVISOR PIPELINE TEST SUITE")
        print("="*80)
        print(f"Started at: {datetime.now()}")
        
        if not await self.initialize():
            return False
        
        # Test categories to run
        test_categories = [
            ("Basic Functionality", self.test_basic_functionality),
            ("Multi-Turn Conversations", self.test_multi_turn_conversations),
            ("Multi-Intent Queries", self.test_multi_intent_queries),
            ("Cross-Industry Coverage", self.test_cross_industry),
            ("Edge Cases", self.test_edge_cases),
            ("Reference Resolution", self.test_reference_resolution)
        ]
        
        overall_success = True
        
        for category_name, test_method in test_categories:
            print(f"\n📁 TESTING: {category_name}")
            print("-" * 60)
            
            try:
                success = await test_method()
                if not success:
                    overall_success = False
                    print(f"❌ {category_name} tests failed")
                else:
                    print(f"✅ {category_name} tests passed")
            except Exception as e:
                print(f"💥 {category_name} tests crashed: {e}")
                overall_success = False
        
        # Print final summary
        self.print_test_summary()
        
        return overall_success

    async def test_basic_functionality(self):
        """TC_001: Basic tech job search with full node verification"""
        print("\n🧪 TC_001: Basic Tech Job Search")
        
        test_case = {
            "test_id": "TC_001",
            "description": "New user searches for basic tech job",
            "user_message": "I want software engineering jobs at tech companies",
            "expected_dimensions": {
                "industry_alignment": 0.8,
                "role_fit": 0.85
            },
            "expected_companies": ["Google", "Meta", "Microsoft"]
        }
        
        # Create initial state
        state = {
            "thread_id": "test-001",
            "current_message": test_case["user_message"],
            "messages": [],
            "profile": {},
            "conversation_context": {},
            "pending_profile_suggestions": [],
            "extracted_fields": {},
            "normalized_fields": {},
            "user_id": None,
            "authenticated": False
        }
        
        start_time = time.time()
        node_results = []
        
        try:
            # Test each node individually with detailed verification
            
            # 1. USER CHECK NODE
            print("  🔍 Testing user_check node...")
            node_start = time.time()
            
            from graph.nodes.user_check import check_user_status
            state = await check_user_status(state)
            
            node_time = (time.time() - node_start) * 1000
            user_check_result = self.verify_user_check_node(state, {
                "is_returning_user": False,
                "user_greeting_present": True
            })
            user_check_result.execution_time = node_time
            node_results.append(user_check_result)
            
            # 2. EXTRACTION NODE  
            print("  🔍 Testing extraction node...")
            node_start = time.time()
            
            from graph.nodes.extraction import extract_with_gemini
            state = await extract_with_gemini(state)
            
            node_time = (time.time() - node_start) * 1000
            extraction_result = self.verify_extraction_node(state, {
                "intent": "search_companies",
                "target_industry": "technology",
                "target_role": "software engineer",
                "confidence": 0.8
            })
            extraction_result.execution_time = node_time
            node_results.append(extraction_result)
            
            # 3. NORMALIZATION NODE
            print("  🔍 Testing normalization node...")
            node_start = time.time()
            
            from graph.nodes.normalization import normalize_fields
            state = await normalize_fields(state)
            
            node_time = (time.time() - node_start) * 1000
            normalization_result = self.verify_normalization_node(state, {
                "target_industry_normalized": True,
                "target_role_normalized": True
            })
            normalization_result.execution_time = node_time
            node_results.append(normalization_result)
            
            # 4. CONTEXT MEMORY NODE
            print("  🔍 Testing context_memory node...")
            node_start = time.time()
            
            from graph.nodes.context_memory import update_context_memory
            state = await update_context_memory(state)
            
            node_time = (time.time() - node_start) * 1000
            context_result = self.verify_context_memory_node(state, {
                "context_updated": True,
                "dimensions_present": True
            })
            context_result.execution_time = node_time
            node_results.append(context_result)
            
            # 5. SEMANTIC PARSER NODE  
            print("  🔍 Testing semantic_parser node...")
            node_start = time.time()
            
            from graph.nodes.semantic_parser import analyze_semantic_context
            state = await analyze_semantic_context(state)
            
            node_time = (time.time() - node_start) * 1000
            semantic_result = self.verify_semantic_parser_node(state, {
                "dimensions_detected": 2,
                "action_suggested": "search",
                "confidence": 0.8
            })
            semantic_result.execution_time = node_time
            node_results.append(semantic_result)
            
            # 6. ACTION INFERENCE NODE
            print("  🔍 Testing action_inference node...")
            node_start = time.time()
            
            from graph.nodes.action_inference import infer_action_from_trajectory
            state = await infer_action_from_trajectory(state)
            
            node_time = (time.time() - node_start) * 1000
            action_result = self.verify_action_inference_node(state, {
                "action": "search",
                "confidence": 0.9
            })
            action_result.execution_time = node_time
            node_results.append(action_result)
            
            # 7. REFERENCE RESOLVER NODE
            print("  🔍 Testing reference_resolver node...")
            node_start = time.time()
            
            from graph.nodes.reference_resolver import resolve_references
            state = await resolve_references(state)
            
            node_time = (time.time() - node_start) * 1000
            reference_result = self.verify_reference_resolver_node(state, {
                "has_references": False
            })
            reference_result.execution_time = node_time
            node_results.append(reference_result)
            
            # 8. HYBRID ROUTING NODE
            print("  🔍 Testing hybrid_routing node...")
            node_start = time.time()
            
            from graph.nodes.hybrid_routing import hybrid_intelligent_routing
            state = await hybrid_intelligent_routing(state)
            
            node_time = (time.time() - node_start) * 1000
            routing_result = self.verify_hybrid_routing_node(state, {
                "route": "search",
                "confidence": 0.8
            })
            routing_result.execution_time = node_time
            node_results.append(routing_result)
            
            # 9. SEARCH NODE (if routed to search)
            if state.get("next_action") == "search":
                print("  🔍 Testing search node...")
                node_start = time.time()
                
                from graph.nodes.search import search_companies_supabase
                state = await search_companies_supabase(state)
                
                node_time = (time.time() - node_start) * 1000
                search_result = self.verify_search_node(state, {
                    "companies_found": True,
                    "min_companies": 3,
                    "match_explanations": True
                })
                search_result.execution_time = node_time
                node_results.append(search_result)
                
                # 10. POST SEARCH CONTEXT
                print("  🔍 Testing post_search_context node...")
                node_start = time.time()
                
                from graph.nodes.post_search_context import update_search_context_after_search
                state = await update_search_context_after_search(state)
                
                node_time = (time.time() - node_start) * 1000
                post_search_result = self.verify_post_search_context_node(state, {
                    "shown_companies_updated": True
                })
                post_search_result.execution_time = node_time
                node_results.append(post_search_result)
            
            # 11. ENRICHMENT NODE
            print("  🔍 Testing enrichment node...")
            node_start = time.time()
            
            from graph.nodes.enrichment import enrich_results
            state = await enrich_results(state)
            
            node_time = (time.time() - node_start) * 1000
            enrichment_result = self.verify_enrichment_node(state, {
                "results_enriched": True
            })
            enrichment_result.execution_time = node_time
            node_results.append(enrichment_result)
            
            # 12. RESPONSE GENERATION NODE
            print("  🔍 Testing response_generation node...")
            node_start = time.time()
            
            from graph.nodes.response import generate_contextual_response
            state = await generate_contextual_response(state)
            
            node_time = (time.time() - node_start) * 1000
            response_result = self.verify_response_generation_node(state, {
                "response_generated": True,
                "response_type": "search_results"
            })
            response_result.execution_time = node_time
            node_results.append(response_result)
            
            # 13. FEEDBACK NODE
            print("  🔍 Testing feedback node...")
            node_start = time.time()
            
            from graph.nodes.feedback import process_feedback
            state = await process_feedback(state)
            
            node_time = (time.time() - node_start) * 1000
            feedback_result = self.verify_feedback_node(state, {
                "feedback_processed": True
            })
            feedback_result.execution_time = node_time
            node_results.append(feedback_result)
            
        except Exception as e:
            print(f"❌ TC_001 failed with error: {e}")
            import traceback
            traceback.print_exc()
            return False
        
        total_time = (time.time() - start_time) * 1000
        
        # Verify final state
        success = self.verify_final_state(state, test_case)
        
        # Create test result
        test_result = TestCaseResult(
            test_id="TC_001",
            description="Basic tech job search",
            success=success,
            node_results=node_results,
            total_time=total_time,
            expected_dimensions=test_case["expected_dimensions"],
            actual_dimensions=self.extract_dimensions(state),
            errors=[]
        )
        
        self.test_results.append(test_result)
        
        # Print detailed results
        self.print_test_case_results(test_result)
        
        return success

    async def test_multi_turn_conversations(self):
        """TC_010: Multi-turn refinement conversation"""
        print("\n🧪 TC_010: Multi-Turn Progressive Refinement")
        
        conversation_turns = [
            {
                "turn": 1,
                "message": "I want tech companies",
                "expected_dimensions": {"industry_alignment": 0.8}
            },
            {
                "turn": 2,
                "message": "Specifically AI companies",
                "expected_dimensions": {"industry_alignment": 0.9, "tech_stack": 0.8}
            },
            {
                "turn": 3,
                "message": "And with remote work options",
                "expected_dimensions": {"industry_alignment": 0.9, "tech_stack": 0.8, "location_flexibility": 0.85}
            }
        ]
        
        state = {
            "thread_id": "test-010",
            "messages": [],
            "profile": {},
            "conversation_context": {"persistent_dimensions": {}},
            "user_id": None,
            "authenticated": False
        }
        
        success = True
        
        for turn_data in conversation_turns:
            print(f"  Turn {turn_data['turn']}: {turn_data['message']}")
            
            state["current_message"] = turn_data["message"]
            
            try:
                # Test key nodes for multi-turn behavior
                from graph.nodes.extraction import extract_with_gemini
                from graph.nodes.context_memory import update_context_memory
                from graph.nodes.semantic_parser import analyze_semantic_context
                
                state = await extract_with_gemini(state)
                state = await update_context_memory(state)
                state = await analyze_semantic_context(state)
                
                # Verify dimension accumulation
                actual_dims = self.extract_dimensions(state)
                expected_dims = turn_data["expected_dimensions"]
                
                dims_match = self.verify_dimensions_match(actual_dims, expected_dims, tolerance=0.1)
                
                if not dims_match:
                    print(f"    ❌ Dimensions don't match. Expected: {expected_dims}, Got: {actual_dims}")
                    success = False
                else:
                    print(f"    ✅ Dimensions accumulated correctly: {actual_dims}")
                
            except Exception as e:
                print(f"    ❌ Turn {turn_data['turn']} failed: {e}")
                success = False
        
        return success

    async def test_multi_intent_queries(self):
        """TC_020: Multi-intent query handling"""
        print("\n🧪 TC_020: Multi-Intent Query")
        
        test_message = "I have 5 years Python experience AND want to find AI startups in San Francisco"
        
        state = {
            "thread_id": "test-020",
            "current_message": test_message,
            "messages": [],
            "profile": {},
            "conversation_context": {},
            "user_id": None,
            "authenticated": False
        }
        
        try:
            from graph.nodes.extraction import extract_with_gemini
            state = await extract_with_gemini(state)
            
            # Verify multi-intent detection
            extraction_meta = state.get("extraction_metadata", {})
            
            if extraction_meta.get("intent") == "multi_intent":
                print("    ✅ Multi-intent detected correctly")
                return True
            else:
                print(f"    ❌ Multi-intent not detected. Got intent: {extraction_meta.get('intent')}")
                return False
                
        except Exception as e:
            print(f"    ❌ Multi-intent test failed: {e}")
            return False

    async def test_cross_industry(self):
        """Test cross-industry functionality"""
        print("\n🧪 Cross-Industry Tests")
        
        industry_tests = [
            {
                "message": "Looking for curriculum developer positions at EdTech companies",
                "expected_industry": "educational technology",
                "expected_role": "curriculum developer"
            },
            {
                "message": "Mechanical engineer seeking roles in automotive manufacturing",
                "expected_industry": "automotive",
                "expected_role": "mechanical engineer"
            }
        ]
        
        success = True
        
        for test in industry_tests:
            print(f"  Testing: {test['message']}")
            
            state = {
                "thread_id": f"test-industry-{hash(test['message'])}",
                "current_message": test["message"],
                "messages": [],
                "profile": {},
                "conversation_context": {},
                "user_id": None,
                "authenticated": False
            }
            
            try:
                from graph.nodes.extraction import extract_with_gemini
                from graph.nodes.normalization import normalize_fields
                
                state = await extract_with_gemini(state)
                state = await normalize_fields(state)
                
                extracted = state.get("extracted_fields", {})
                normalized = state.get("normalized_fields", {})
                
                industry_found = extracted.get("target_industry") or normalized.get("target_industry")
                role_found = extracted.get("target_role") or normalized.get("target_role")
                
                if industry_found and role_found:
                    print(f"    ✅ Extracted - Industry: {industry_found}, Role: {role_found}")
                else:
                    print(f"    ❌ Missing extraction - Industry: {industry_found}, Role: {role_found}")
                    success = False
                    
            except Exception as e:
                print(f"    ❌ Industry test failed: {e}")
                success = False
        
        return success

    async def test_edge_cases(self):
        """Test edge cases and error handling"""
        print("\n🧪 Edge Cases")
        
        edge_cases = [
            {
                "name": "Typo Handling",
                "message": "I want machien lerning jobs at googel",
                "test": "typo_correction"
            },
            {
                "name": "Empty Message",
                "message": "",
                "test": "empty_input"
            },
            {
                "name": "Conflicting Dimensions",
                "message": "I want high-paying jobs with no stress at fast-growing startups",
                "test": "conflict_detection"
            }
        ]
        
        success = True
        
        for case in edge_cases:
            print(f"  Testing: {case['name']}")
            
            try:
                if case["test"] == "typo_correction":
                    # Test semantic parser typo correction
                    analysis = self.semantic_parser.analyze({
                        "thread_id": "test-typo",
                        "current_message": case["message"],
                        "extracted_fields": {},
                        "conversation_context": {"shown_companies": [], "search_history": []}
                    })
                    
                    normalized_query = analysis.get("normalized_query", "")
                    if "machine learning" in normalized_query and "google" in normalized_query:
                        print("    ✅ Typos corrected successfully")
                    else:
                        print(f"    ❌ Typo correction failed: {normalized_query}")
                        success = False
                
                elif case["test"] == "empty_input":
                    # Test empty input handling
                    state = {
                        "thread_id": "test-empty",
                        "current_message": case["message"],
                        "messages": [],
                        "profile": {},
                        "conversation_context": {},
                        "user_id": None,
                        "authenticated": False
                    }
                    
                    from graph.nodes.extraction import extract_with_gemini
                    state = await extract_with_gemini(state)
                    
                    # Should handle gracefully without crashing
                    print("    ✅ Empty input handled gracefully")
                
                elif case["test"] == "conflict_detection":
                    # Test conflicting dimensions
                    state = {
                        "thread_id": "test-conflict",
                        "current_message": case["message"],
                        "messages": [],
                        "profile": {},
                        "conversation_context": {},
                        "user_id": None,
                        "authenticated": False
                    }
                    
                    from graph.nodes.extraction import extract_with_gemini
                    state = await extract_with_gemini(state)
                    
                    extraction_meta = state.get("extraction_metadata", {})
                    dimensions = extraction_meta.get("dimensions", {})
                    
                    # Should detect multiple conflicting dimensions
                    if len(dimensions) >= 2:
                        print("    ✅ Conflicting dimensions detected")
                    else:
                        print(f"    ❌ Conflict detection failed: {len(dimensions)} dimensions found")
                        success = False
                        
            except Exception as e:
                print(f"    ❌ Edge case {case['name']} failed: {e}")
                success = False
        
        return success

    async def test_reference_resolution(self):
        """Test reference resolution capabilities"""
        print("\n🧪 Reference Resolution")
        
        # Simulate shown companies
        shown_companies = [
            {"name": "OpenAI", "industry": "AI", "description": "AI research lab"},
            {"name": "DeepMind", "industry": "AI", "description": "Google's AI arm"},
            {"name": "Anthropic", "industry": "AI", "description": "AI safety company"}
        ]
        
        reference_tests = [
            {
                "message": "Tell me about the first company",
                "expected_resolution": "OpenAI",
                "type": "positional"
            },
            {
                "message": "What about the Google-owned one?",
                "expected_resolution": "DeepMind", 
                "type": "semantic"
            }
        ]
        
        success = True
        
        for test in reference_tests:
            print(f"  Testing: {test['message']}")
            
            try:
                from graph.nodes.reference_resolver import resolve_references
                
                state = {
                    "thread_id": "test-ref",
                    "current_message": test["message"],
                    "conversation_context": {
                        "shown_companies": shown_companies
                    },
                    "messages": [],
                    "profile": {},
                    "user_id": None,
                    "authenticated": False
                }
                
                state = await resolve_references(state)
                
                reference_resolution = state.get("reference_resolution", {})
                resolved_companies = reference_resolution.get("resolved_companies", [])
                
                if resolved_companies and resolved_companies[0]["name"] == test["expected_resolution"]:
                    print(f"    ✅ Resolved to {test['expected_resolution']} correctly")
                else:
                    print(f"    ❌ Resolution failed. Expected: {test['expected_resolution']}, Got: {resolved_companies}")
                    success = False
                    
            except Exception as e:
                print(f"    ❌ Reference test failed: {e}")
                success = False
        
        return success

    # Verification methods for each node
    def verify_user_check_node(self, state: Dict, expected: Dict) -> NodeResult:
        """Verify user check node output"""
        try:
            is_returning = state.get("is_returning_user", None)
            has_greeting = bool(state.get("user_greeting", ""))
            
            success = (
                (is_returning == expected["is_returning_user"]) and
                (has_greeting == expected["user_greeting_present"])
            )
            
            return NodeResult(
                "check_user",
                success,
                f"Returning user: {is_returning}, Has greeting: {has_greeting}",
                expected_output=expected,
                actual_output={"is_returning_user": is_returning, "has_greeting": has_greeting}
            )
        except Exception as e:
            return NodeResult("check_user", False, f"Verification error: {e}")

    def verify_extraction_node(self, state: Dict, expected: Dict) -> NodeResult:
        """Verify extraction node output"""
        try:
            extracted = state.get("extracted_fields", {})
            metadata = state.get("extraction_metadata", {})
            
            intent_match = metadata.get("intent") == expected.get("intent")
            industry_match = expected.get("target_industry") in str(extracted.get("target_industry", "")).lower()
            role_match = expected.get("target_role") in str(extracted.get("target_role", "")).lower()
            confidence_ok = metadata.get("confidence", 0) >= expected.get("confidence", 0)
            
            success = intent_match and (industry_match or role_match) and confidence_ok
            
            return NodeResult(
                "extraction", 
                success,
                f"Intent: {metadata.get('intent')}, Industry: {extracted.get('target_industry')}, Role: {extracted.get('target_role')}, Confidence: {metadata.get('confidence')}",
                expected_output=expected,
                actual_output={
                    "intent": metadata.get("intent"),
                    "target_industry": extracted.get("target_industry"),
                    "target_role": extracted.get("target_role"),
                    "confidence": metadata.get("confidence")
                }
            )
        except Exception as e:
            return NodeResult("extraction", False, f"Verification error: {e}")

    def verify_normalization_node(self, state: Dict, expected: Dict) -> NodeResult:
        """Verify normalization node output"""
        try:
            normalized = state.get("normalized_fields", {})
            
            industry_normalized = bool(normalized.get("target_industry"))
            role_normalized = bool(normalized.get("target_role"))
            
            success = (
                (industry_normalized == expected.get("target_industry_normalized", False)) and
                (role_normalized == expected.get("target_role_normalized", False))
            )
            
            return NodeResult(
                "normalization",
                success,
                f"Industry normalized: {industry_normalized}, Role normalized: {role_normalized}",
                expected_output=expected,
                actual_output={"industry_normalized": industry_normalized, "role_normalized": role_normalized}
            )
        except Exception as e:
            return NodeResult("normalization", False, f"Verification error: {e}")

    def verify_context_memory_node(self, state: Dict, expected: Dict) -> NodeResult:
        """Verify context memory node output"""
        try:
            context = state.get("conversation_context", {})
            dimensions = context.get("persistent_dimensions", {})
            
            context_updated = bool(context)
            dimensions_present = bool(dimensions)
            
            success = (
                (context_updated == expected.get("context_updated", False)) and
                (dimensions_present == expected.get("dimensions_present", False))
            )
            
            return NodeResult(
                "context_memory",
                success,
                f"Context updated: {context_updated}, Dimensions present: {dimensions_present}",
                expected_output=expected,
                actual_output={"context_updated": context_updated, "dimensions_present": dimensions_present}
            )
        except Exception as e:
            return NodeResult("context_memory", False, f"Verification error: {e}")

    def verify_semantic_parser_node(self, state: Dict, expected: Dict) -> NodeResult:
        """Verify semantic parser node output"""
        try:
            semantic = state.get("semantic_analysis", {})
            dimensions = semantic.get("dimensions", {})
            action_signals = semantic.get("action_signals", {})
            
            dims_count = dimensions.get("dimension_count", 0)
            suggested_action = action_signals.get("suggested_action")
            confidence = action_signals.get("confidence", 0)
            
            success = (
                (dims_count >= expected.get("dimensions_detected", 0)) and
                (suggested_action == expected.get("action_suggested")) and
                (confidence >= expected.get("confidence", 0))
            )
            
            return NodeResult(
                "semantic_parser",
                success,
                f"Dimensions: {dims_count}, Action: {suggested_action}, Confidence: {confidence}",
                expected_output=expected,
                actual_output={"dimensions": dims_count, "action": suggested_action, "confidence": confidence}
            )
        except Exception as e:
            return NodeResult("semantic_parser", False, f"Verification error: {e}")

    def verify_action_inference_node(self, state: Dict, expected: Dict) -> NodeResult:
        """Verify action inference node output"""
        try:
            action_inference = state.get("action_inference", {})
            final_decision = action_inference.get("final_decision", {})
            
            action = final_decision.get("action")
            confidence = final_decision.get("confidence", 0)
            
            success = (
                (action == expected.get("action")) and
                (confidence >= expected.get("confidence", 0))
            )
            
            return NodeResult(
                "action_inference",
                success,
                f"Action: {action}, Confidence: {confidence}",
                expected_output=expected,
                actual_output={"action": action, "confidence": confidence}
            )
        except Exception as e:
            return NodeResult("action_inference", False, f"Verification error: {e}")

    def verify_reference_resolver_node(self, state: Dict, expected: Dict) -> NodeResult:
        """Verify reference resolver node output"""
        try:
            reference_resolution = state.get("reference_resolution", {})
            has_references = reference_resolution.get("has_references", False)
            
            success = has_references == expected.get("has_references", False)
            
            return NodeResult(
                "reference_resolver",
                success,
                f"Has references: {has_references}",
                expected_output=expected,
                actual_output={"has_references": has_references}
            )
        except Exception as e:
            return NodeResult("reference_resolver", False, f"Verification error: {e}")

    def verify_hybrid_routing_node(self, state: Dict, expected: Dict) -> NodeResult:
        """Verify hybrid routing node output"""
        try:
            routing_decision = state.get("routing_decision", {})
            route = routing_decision.get("route") or state.get("next_action")
            confidence = routing_decision.get("confidence", 0)
            
            success = (
                (route == expected.get("route")) and
                (confidence >= expected.get("confidence", 0))
            )
            
            return NodeResult(
                "hybrid_routing",
                success,
                f"Route: {route}, Confidence: {confidence}",
                expected_output=expected,
                actual_output={"route": route, "confidence": confidence}
            )
        except Exception as e:
            return NodeResult("hybrid_routing", False, f"Verification error: {e}")

    def verify_search_node(self, state: Dict, expected: Dict) -> NodeResult:
        """Verify search node output"""
        try:
            query_results = state.get("query_results", {})
            companies = query_results.get("companies", [])
            
            companies_found = len(companies) > 0
            min_companies_met = len(companies) >= expected.get("min_companies", 1)
            has_explanations = all(company.get("match_explanation") for company in companies[:3])
            
            success = (
                companies_found and 
                min_companies_met and
                (not expected.get("match_explanations", False) or has_explanations)
            )
            
            return NodeResult(
                "search",
                success,
                f"Companies found: {len(companies)}, Has explanations: {has_explanations}",
                expected_output=expected,
                actual_output={
                    "companies_count": len(companies),
                    "has_explanations": has_explanations,
                    "company_names": [c.get("name") for c in companies[:5]]
                }
            )
        except Exception as e:
            return NodeResult("search", False, f"Verification error: {e}")

    def verify_post_search_context_node(self, state: Dict, expected: Dict) -> NodeResult:
        """Verify post search context node output"""
        try:
            context = state.get("conversation_context", {})
            shown_companies = context.get("shown_companies", [])
            
            shown_updated = len(shown_companies) > 0
            success = shown_updated == expected.get("shown_companies_updated", False)
            
            return NodeResult(
                "post_search_context",
                success,
                f"Shown companies updated: {shown_updated} ({len(shown_companies)} companies)",
                expected_output=expected,
                actual_output={"shown_companies_updated": shown_updated, "count": len(shown_companies)}
            )
        except Exception as e:
            return NodeResult("post_search_context", False, f"Verification error: {e}")

    def verify_enrichment_node(self, state: Dict, expected: Dict) -> NodeResult:
        """Verify enrichment node output"""
        try:
            enriched_results = state.get("enriched_results", [])
            results_enriched = len(enriched_results) > 0
            
            success = results_enriched == expected.get("results_enriched", False)
            
            return NodeResult(
                "enrichment",
                success,
                f"Results enriched: {results_enriched} ({len(enriched_results)} results)",
                expected_output=expected,
                actual_output={"results_enriched": results_enriched, "count": len(enriched_results)}
            )
        except Exception as e:
            return NodeResult("enrichment", False, f"Verification error: {e}")

    def verify_response_generation_node(self, state: Dict, expected: Dict) -> NodeResult:
        """Verify response generation node output"""
        try:
            response = state.get("response", "")
            response_type = state.get("response_type", "")
            
            response_generated = bool(response)
            type_match = response_type == expected.get("response_type", "")
            
            success = response_generated and (not expected.get("response_type") or type_match)
            
            return NodeResult(
                "response_generation",
                success,
                f"Response generated: {response_generated}, Type: {response_type}",
                expected_output=expected,
                actual_output={
                    "response_generated": response_generated,
                    "response_type": response_type,
                    "response_length": len(response)
                }
            )
        except Exception as e:
            return NodeResult("response_generation", False, f"Verification error: {e}")

    def verify_feedback_node(self, state: Dict, expected: Dict) -> NodeResult:
        """Verify feedback node output"""
        try:
            interaction_feedback = state.get("interaction_feedback", {})
            feedback_processed = bool(interaction_feedback)
            
            success = feedback_processed == expected.get("feedback_processed", False)
            
            return NodeResult(
                "feedback",
                success,
                f"Feedback processed: {feedback_processed}",
                expected_output=expected,
                actual_output={"feedback_processed": feedback_processed}
            )
        except Exception as e:
            return NodeResult("feedback", False, f"Verification error: {e}")

    # Utility methods
    def extract_dimensions(self, state: Dict) -> Dict:
        """Extract dimensions from state"""
        context = state.get("conversation_context", {})
        return context.get("persistent_dimensions", {})

    def verify_dimensions_match(self, actual: Dict, expected: Dict, tolerance: float = 0.1) -> bool:
        """Verify dimensions match within tolerance"""
        for dim, expected_val in expected.items():
            actual_val = actual.get(dim, 0)
            if abs(actual_val - expected_val) > tolerance:
                return False
        return True

    def verify_final_state(self, state: Dict, test_case: Dict) -> bool:
        """Verify the final state matches expectations"""
        # Check dimensions
        actual_dims = self.extract_dimensions(state)
        expected_dims = test_case["expected_dimensions"]
        
        if not self.verify_dimensions_match(actual_dims, expected_dims):
            print(f"    ❌ Final dimensions mismatch. Expected: {expected_dims}, Got: {actual_dims}")
            return False
        
        # Check response exists
        if not state.get("response"):
            print("    ❌ No response generated")
            return False
        
        # Check companies found (if search was performed)
        query_results = state.get("query_results", {})
        companies = query_results.get("companies", [])
        
        if state.get("next_action") == "search" and len(companies) == 0:
            print("    ❌ No companies found in search")
            return False
        
        print("    ✅ Final state verification passed")
        return True

    def print_test_case_results(self, result: TestCaseResult):
        """Print detailed test case results"""
        print(f"\n  📋 {result.test_id}: {result.description}")
        print(f"  ⏱️  Total time: {result.total_time:.2f}ms")
        print(f"  🎯 Overall success: {'✅' if result.success else '❌'}")
        
        print("  📊 Node Results:")
        for node_result in result.node_results:
            status = "✅" if node_result.success else "❌"
            print(f"    {status} {node_result.node_name}: {node_result.message} ({node_result.execution_time:.1f}ms)")
        
        if result.expected_dimensions:
            print(f"  🎯 Expected dimensions: {result.expected_dimensions}")
            print(f"  📊 Actual dimensions: {result.actual_dimensions}")

    def print_test_summary(self):
        """Print comprehensive test summary"""
        print("\n" + "="*80)
        print("📊 COMPREHENSIVE TEST SUITE SUMMARY")
        print("="*80)
        
        total_tests = len(self.test_results)
        passed_tests = sum(1 for r in self.test_results if r.success)
        
        print(f"Total test cases: {total_tests}")
        print(f"Passed: {passed_tests}")
        print(f"Failed: {total_tests - passed_tests}")
        print(f"Success rate: {(passed_tests/total_tests)*100:.1f}%" if total_tests > 0 else "0%")
        
        # Node performance summary
        print("\n📈 Node Performance Summary:")
        node_times = {}
        node_successes = {}
        
        for result in self.test_results:
            for node_result in result.node_results:
                node_name = node_result.node_name
                if node_name not in node_times:
                    node_times[node_name] = []
                    node_successes[node_name] = []
                
                node_times[node_name].append(node_result.execution_time)
                node_successes[node_name].append(node_result.success)
        
        for node_name in sorted(node_times.keys()):
            times = node_times[node_name]
            successes = node_successes[node_name]
            avg_time = sum(times) / len(times) if times else 0
            success_rate = sum(successes) / len(successes) if successes else 0
            
            print(f"  {node_name}: {avg_time:.1f}ms avg, {success_rate*100:.0f}% success")
        
        print(f"\n🏁 Test suite completed at: {datetime.now()}")


async def main():
    """Run the comprehensive test suite"""
    test_suite = ComprehensivePipelineTestSuite()
    
    try:
        success = await test_suite.run_comprehensive_tests()
        
        if success:
            print("\n🎉 ALL TESTS PASSED! The career advisor pipeline is working correctly.")
            return 0
        else:
            print("\n💥 SOME TESTS FAILED! Please check the results above.")
            return 1
            
    except Exception as e:
        print(f"\n💥 Test suite crashed: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)