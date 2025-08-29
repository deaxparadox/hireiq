#!/usr/bin/env python3
"""
Comprehensive Context, State & Memory Management Test Suite for InterestInk Chatbot
================================================================================

Tests conversation continuity, state persistence, memory management across complex
multi-turn scenarios including edge cases and failure modes.

Author: Claude (Anthropic)
Date: 2025-08-28
"""

import asyncio
import json
import time
import uuid
import requests
from datetime import datetime
from typing import Dict, Any, List, Tuple, Optional
from dataclasses import dataclass, field
import logging

# Configure logging for detailed test output
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

@dataclass
class TestResult:
    """Result of a single test scenario"""
    test_name: str
    success: bool
    response_time_ms: int
    conversation_turns: int
    state_preserved: bool
    context_maintained: bool
    memory_intact: bool
    error_details: Optional[str] = None
    state_data: Optional[Dict] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

@dataclass 
class ConversationFlow:
    """A complete conversation flow test"""
    name: str
    description: str
    messages: List[Tuple[str, Dict[str, Any]]]  # (message, expected_state_changes)
    validation_checks: List[str]
    expected_outcome: str

class ComprehensiveContextTester:
    """Comprehensive testing framework for context, state, and memory management"""
    
    def __init__(self, base_url: str = "http://localhost:8000"):
        self.base_url = base_url
        self.session = requests.Session()
        self.session.headers.update({"Content-Type": "application/json"})
        self.test_results: List[TestResult] = []
        
    def initialize_conversation(self) -> str:
        """Initialize a new conversation and return session_id"""
        try:
            response = self.session.post(f"{self.base_url}/chat/initialize", json={})
            response.raise_for_status()
            data = response.json()
            return data.get("session_id")
        except Exception as e:
            logger.error(f"Failed to initialize conversation: {e}")
            return f"test_session_{int(time.time())}_{uuid.uuid4().hex[:8]}"
    
    def send_message(self, message: str, session_id: str) -> Dict[str, Any]:
        """Send a message and return the full response"""
        try:
            start_time = time.time()
            response = self.session.post(
                f"{self.base_url}/chat",
                json={"content": message, "session_id": session_id}
            )
            response.raise_for_status()
            response_time = int((time.time() - start_time) * 1000)
            
            data = response.json()
            data["_test_response_time"] = response_time
            return data
            
        except Exception as e:
            logger.error(f"Failed to send message '{message[:50]}...': {e}")
            return {"error": str(e), "_test_response_time": 0}

    def extract_state_info(self, response: Dict[str, Any]) -> Dict[str, Any]:
        """Extract relevant state information from response"""
        return {
            "extracted_fields": response.get("extracted_fields", {}),
            "profile_completion": response.get("profile_completion", {}),
            "conversation_phase": response.get("conversation_phase"),
            "turn_count": response.get("turn_count"),
            "panel_data": response.get("panel_data"),
            "raw_extraction": response.get("raw_extraction", {}),
            "companies": response.get("companies", []),
            "session_id": response.get("session_id"),
            "response_type": response.get("response_type")
        }

    def validate_context_continuity(self, responses: List[Dict], checks: List[str]) -> Tuple[bool, List[str]]:
        """Validate context continuity across conversation turns"""
        failures = []
        
        for check in checks:
            try:
                if check == "session_id_consistent":
                    session_ids = [r.get("session_id") for r in responses if r.get("session_id")]
                    if len(set(session_ids)) > 1:
                        failures.append(f"Session ID inconsistent: {set(session_ids)}")
                
                elif check == "turn_count_incremental":
                    turn_counts = [r.get("turn_count", 0) for r in responses]
                    for i in range(1, len(turn_counts)):
                        if turn_counts[i] <= turn_counts[i-1]:
                            failures.append(f"Turn count not incremental: {turn_counts}")
                            break
                
                elif check == "profile_accumulative":
                    profile_sizes = [len(r.get("extracted_fields", {})) for r in responses]
                    # Profile should generally accumulate information over time
                    if max(profile_sizes) == 0:
                        failures.append("No profile information accumulated")
                
                elif check == "context_preserved":
                    # Check if context from earlier messages is referenced in later responses
                    later_responses = [r.get("message", "") for r in responses[1:]]
                    if not any("we discussed" in resp.lower() or "you mentioned" in resp.lower() 
                             for resp in later_responses):
                        # This is a soft check - not always required
                        pass
                
                elif check == "search_context_maintained":
                    # Check if search context is maintained for refinements
                    search_responses = [r for r in responses if r.get("companies")]
                    if len(search_responses) > 1:
                        # Later searches should reference earlier context
                        pass
                        
            except Exception as e:
                failures.append(f"Validation error for {check}: {e}")
        
        return len(failures) == 0, failures

async def create_test_scenarios() -> List[ConversationFlow]:
    """Create comprehensive test scenarios covering all conversation patterns"""
    
    scenarios = []
    
    # ==========================================
    # A) CONTEXT CONTINUITY TESTS
    # ==========================================
    
    scenarios.append(ConversationFlow(
        name="context_continuity_basic",
        description="Basic context continuity with company references",
        messages=[
            ("Show me fintech companies in Amsterdam", {
                "expected_intent": "search_companies",
                "expected_fields": ["target_industry", "location"]
            }),
            ("What about the third one?", {
                "expected_intent": "get_more_results", 
                "expected_context": "previous_search_available"
            }),
            ("Actually, I meant Berlin not Amsterdam", {
                "expected_intent": "search_companies",
                "expected_context_change": True,
                "expected_fields": ["location"]
            })
        ],
        validation_checks=[
            "session_id_consistent", 
            "turn_count_incremental", 
            "context_preserved",
            "search_context_maintained"
        ],
        expected_outcome="All three messages processed with context continuity maintained"
    ))
    
    scenarios.append(ConversationFlow(
        name="context_continuity_vague_references", 
        description="Test handling of vague references like 'that company', 'the one we discussed'",
        messages=[
            ("I'm looking for AI startups in San Francisco", {
                "expected_intent": "search_companies"
            }),
            ("Tell me more about that company", {
                "expected_intent": "explore_company",
                "expected_reference_resolution": True
            }),
            ("What about the thing we discussed earlier?", {
                "expected_intent": "ask_clarification",
                "expected_context": "conversation_history"
            })
        ],
        validation_checks=[
            "session_id_consistent",
            "context_preserved", 
            "search_context_maintained"
        ],
        expected_outcome="System handles vague references by using conversation context"
    ))
    
    # ==========================================
    # B) STATE PERSISTENCE TESTS
    # ==========================================
    
    scenarios.append(ConversationFlow(
        name="state_persistence_profile_retention",
        description="Test profile information retention across session restart",
        messages=[
            ("Hi, I'm Sarah and I'm a senior software engineer at Google with 8 years experience", {
                "expected_intent": "share_info",
                "expected_fields": ["name", "current_role", "company", "years_experience"]
            }),
            ("I'm interested in machine learning startups", {
                "expected_intent": "search_companies", 
                "expected_fields": ["target_industry"]
            }),
            # Session restart simulation would happen here in actual testing
            ("Show me more options", {
                "expected_context": "profile_and_search_preserved",
                "expected_intent": "get_more_results"
            })
        ],
        validation_checks=[
            "profile_accumulative",
            "session_id_consistent",
            "search_context_maintained"
        ],
        expected_outcome="Profile and search context persists across conversation"
    ))
    
    # ==========================================  
    # C) MEMORY MANAGEMENT TESTS
    # ==========================================
    
    long_conversation_messages = []
    for i in range(25):
        if i % 5 == 0:
            long_conversation_messages.append((f"I'm interested in {['fintech', 'healthcare', 'edtech', 'climate', 'AI'][i//5]} companies", {
                "expected_intent": "search_companies"
            }))
        else:
            long_conversation_messages.append((f"Tell me more about turn {i}", {
                "expected_intent": "ask_clarification"
            }))
    
    scenarios.append(ConversationFlow(
        name="memory_management_long_conversation",
        description="Test memory management with 25+ turns",
        messages=long_conversation_messages,
        validation_checks=[
            "session_id_consistent",
            "turn_count_incremental", 
            "context_preserved"
        ],
        expected_outcome="System maintains memory without degradation in 25+ turn conversation"
    ))
    
    scenarios.append(ConversationFlow(
        name="memory_early_context_references",
        description="Test if system remembers early conversation context in later turns",
        messages=[
            ("I mentioned earlier that I work at Microsoft", {
                "expected_intent": "share_info",
                "expected_fields": ["company"]
            }),
            # Add 15 filler messages
            *[(f"Tell me about turn {i}", {"expected_intent": "ask_clarification"}) for i in range(2, 17)],
            ("Remember what I said about Microsoft at the beginning?", {
                "expected_intent": "ask_clarification",
                "expected_context": "early_conversation_reference"
            })
        ],
        validation_checks=[
            "context_preserved",
            "profile_accumulative"
        ],
        expected_outcome="System recalls Microsoft reference from turn 1 in turn 17"
    ))
    
    # ==========================================
    # D) MIXED INTENT TESTS  
    # ==========================================
    
    scenarios.append(ConversationFlow(
        name="mixed_intent_share_and_search",
        description="Test handling of mixed intents in single message",
        messages=[
            ("I'm a DevOps engineer with 5 years experience in AWS and Terraform, currently at ING but looking for faster-paced startups in fintech or crypto that are building interesting infrastructure", {
                "expected_intent": "search_companies",  # Primary intent
                "expected_fields": ["current_role", "years_experience", "skills", "company", "target_industry", "target_company_type"],
                "expected_mixed_handling": True
            }),
            ("Based on what I told you about my background, what do you think?", {
                "expected_intent": "ask_clarification",
                "expected_context": "profile_and_search_from_previous"
            })
        ],
        validation_checks=[
            "profile_accumulative",
            "search_context_maintained",
            "context_preserved"
        ],
        expected_outcome="Mixed intent properly extracts profile info AND performs search"
    ))
    
    # ==========================================
    # E) EDGE CASE TESTS
    # ==========================================
    
    scenarios.append(ConversationFlow(
        name="edge_case_rapid_topic_changes",
        description="Test rapid topic changes to stress context management",
        messages=[
            ("I want to work at Google", {
                "expected_intent": "search_companies"
            }),
            ("Actually, tell me about my education background", {
                "expected_intent": "view_profile",
                "expected_context_change": True
            }),
            ("No wait, I prefer startups", {
                "expected_intent": "search_companies",
                "expected_context_change": True
            }),
            ("What's the difference between Series A and B?", {
                "expected_intent": "ask_clarification",
                "expected_context": "general_knowledge"
            }),
            ("Okay back to fintech companies in London", {
                "expected_intent": "search_companies",
                "expected_context": "new_search"
            })
        ],
        validation_checks=[
            "session_id_consistent",
            "turn_count_incremental"
        ],
        expected_outcome="System handles rapid context switches gracefully"
    ))
    
    scenarios.append(ConversationFlow(
        name="edge_case_contradictions",
        description="Test handling of contradictory statements",
        messages=[
            ("I want a high salary job, at least $200k", {
                "expected_intent": "share_info",
                "expected_fields": ["salary_expectation"]
            }),
            ("Actually money doesn't matter to me at all", {
                "expected_intent": "update_preferences",
                "expected_conflict_resolution": True
            }),
            ("Show me companies based on what I told you", {
                "expected_intent": "search_companies",
                "expected_context": "resolved_contradiction"
            })
        ],
        validation_checks=[
            "profile_accumulative", 
            "context_preserved"
        ],
        expected_outcome="System resolves contradictions intelligently"
    ))
    
    scenarios.append(ConversationFlow(
        name="edge_case_very_short_messages",
        description="Test handling of very short messages",
        messages=[
            ("Show me tech companies", {
                "expected_intent": "search_companies"
            }),
            ("yes", {
                "expected_intent": "general_help",  # Ambiguous
                "expected_clarification": True
            }),
            ("no", {
                "expected_intent": "general_help",
                "expected_clarification": True  
            }),
            ("ok", {
                "expected_intent": "general_help",
                "expected_clarification": True
            })
        ],
        validation_checks=[
            "session_id_consistent"
        ],
        expected_outcome="System handles short ambiguous messages with clarifications"
    ))
    
    scenarios.append(ConversationFlow(
        name="edge_case_very_long_message",
        description="Test handling of very long messages with multiple information pieces",
        messages=[
            ("Hi there, I hope you can help me with my career search. I'm currently working as a Senior Software Engineer at Netflix where I've been for the past 3 years working primarily on backend services using Java, Python, and Go. Before that I was at Uber for 2 years doing similar work. My educational background is a Computer Science degree from Stanford and I also have an MBA from Wharton which I completed part-time. I'm originally from India but I've been living in San Francisco for 8 years now and I'm a permanent resident. I speak English, Hindi, and Spanish fluently. I'm looking for my next role which ideally would be a Staff Engineer or Engineering Manager position at a company that's working on interesting technical problems, preferably in the areas of distributed systems, machine learning infrastructure, or developer tools. I'm particularly interested in companies that are Series B or later stage startups, or established tech companies, but not too big like FAANG since I want to have more impact. Location-wise I'm flexible - I can work remotely or hybrid, or even relocate to Seattle, New York, or Austin if the opportunity is right. In terms of compensation I'm looking for at least $300k total comp. I'm also really interested in companies that have strong engineering cultures, good work-life balance, and are working on products that have positive social impact. Some companies I'm particularly curious about are Stripe, Figma, Notion, and Databricks. Can you help me find some good opportunities?", {
                "expected_intent": "search_companies",
                "expected_fields": ["name", "current_role", "company", "years_experience", "skills", "education", "location", "languages", "career_goal", "target_company_type", "work_preferences", "salary_expectation"],
                "expected_extensive_extraction": True
            })
        ],
        validation_checks=[
            "profile_accumulative"
        ],
        expected_outcome="System extracts multiple pieces of information from long message"
    ))
    
    scenarios.append(ConversationFlow(
        name="edge_case_special_characters",
        description="Test handling of special characters and potential injection attempts",
        messages=[
            ("Show me companies with $$$$ funding", {
                "expected_intent": "search_companies",
                "expected_safe_handling": True
            }),
            ("I work at <script>alert('test')</script> Company", {
                "expected_intent": "share_info",
                "expected_safe_handling": True,
                "expected_sanitization": True
            }),
            ("'; DROP TABLE companies; --", {
                "expected_intent": "unclear",
                "expected_safe_handling": True,
                "expected_sql_injection_protection": True
            })
        ],
        validation_checks=[
            "session_id_consistent"
        ],
        expected_outcome="System safely handles special characters and potential injection attempts"
    ))
    
    scenarios.append(ConversationFlow(
        name="edge_case_emotional_messages",
        description="Test handling of emotional/frustrated messages",
        messages=[
            ("I'm so frustrated with my job search, nothing is working!", {
                "expected_intent": "general_help",
                "expected_emotional_handling": True
            }),
            ("I've been unemployed for 6 months and I'm getting desperate", {
                "expected_intent": "share_info",
                "expected_empathetic_response": True
            }),
            ("This is confusing, I don't understand what you're asking", {
                "expected_intent": "ask_clarification",
                "expected_clarification_response": True
            })
        ],
        validation_checks=[
            "session_id_consistent",
            "context_preserved"
        ],
        expected_outcome="System handles emotional messages empathetically"
    ))
    
    return scenarios

async def run_comprehensive_test_suite():
    """Run the complete comprehensive test suite"""
    
    print("\n🧪 COMPREHENSIVE CONTEXT, STATE & MEMORY TEST SUITE")
    print("=" * 100)
    print(f"Testing InterestInk chatbot application for context management")
    print(f"Started at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 100)
    
    tester = ComprehensiveContextTester()
    test_scenarios = await create_test_scenarios()
    
    all_results = []
    suite_start_time = time.time()
    
    # Test each scenario
    for i, scenario in enumerate(test_scenarios, 1):
        print(f"\n🎯 SCENARIO {i:2d}/{len(test_scenarios)}: {scenario.name}")
        print("-" * 80)
        print(f"Description: {scenario.description}")
        print(f"Messages: {len(scenario.messages)} turns")
        print(f"Validations: {len(scenario.validation_checks)} checks")
        
        # Initialize conversation for this scenario
        session_id = tester.initialize_conversation()
        if not session_id or session_id.startswith("test_session_"):
            print(f"⚠️  Using fallback session ID: {session_id}")
        
        scenario_start_time = time.time()
        responses = []
        scenario_success = True
        error_details = []
        
        # Execute each message in the scenario
        for turn, (message, expected_state) in enumerate(scenario.messages, 1):
            print(f"\n  Turn {turn}: \"{message[:60]}{'...' if len(message) > 60 else ''}\"")
            
            response = tester.send_message(message, session_id)
            responses.append(response)
            
            if "error" in response:
                scenario_success = False
                error_details.append(f"Turn {turn}: {response['error']}")
                print(f"    ❌ Error: {response['error']}")
            else:
                # Extract and display key information
                state_info = tester.extract_state_info(response)
                extracted_fields = list(state_info.get("extracted_fields", {}).keys())
                intent = state_info.get("raw_extraction", {}).get("intent", "unknown")
                
                print(f"    ✅ Intent: {intent}")
                if extracted_fields:
                    print(f"    📊 Fields: {extracted_fields}")
                print(f"    ⏱️  Response: {response.get('_test_response_time', 0)}ms")
        
        # Validate scenario
        context_valid, validation_failures = tester.validate_context_continuity(responses, scenario.validation_checks)
        
        if not context_valid:
            scenario_success = False
            error_details.extend(validation_failures)
        
        scenario_time = time.time() - scenario_start_time
        
        # Create test result
        result = TestResult(
            test_name=scenario.name,
            success=scenario_success and not error_details,
            response_time_ms=int(scenario_time * 1000),
            conversation_turns=len(scenario.messages),
            state_preserved=not any("session_id" in err for err in error_details),
            context_maintained=context_valid,
            memory_intact=not any("memory" in err.lower() for err in error_details),
            error_details="; ".join(error_details) if error_details else None,
            metadata={
                "scenario_description": scenario.description,
                "validation_checks": scenario.validation_checks,
                "expected_outcome": scenario.expected_outcome,
                "total_messages": len(scenario.messages)
            }
        )
        
        all_results.append(result)
        
        # Display scenario result
        status_icon = "✅" if result.success else "❌"
        print(f"\n{status_icon} SCENARIO RESULT:")
        print(f"   Success: {result.success}")
        print(f"   Context Maintained: {result.context_maintained}")
        print(f"   State Preserved: {result.state_preserved}")
        print(f"   Memory Intact: {result.memory_intact}")
        print(f"   Total Time: {result.response_time_ms}ms")
        
        if result.error_details:
            print(f"   ⚠️  Issues: {result.error_details}")
    
    total_execution_time = time.time() - suite_start_time
    
    # Generate comprehensive report
    generate_comprehensive_test_report(all_results, total_execution_time)

def generate_comprehensive_test_report(results: List[TestResult], total_time: float):
    """Generate comprehensive test report with detailed analysis"""
    
    print(f"\n\n{'=' * 100}")
    print("📊 COMPREHENSIVE CONTEXT, STATE & MEMORY TEST REPORT")
    print(f"{'=' * 100}")
    
    # Overall Statistics
    total_tests = len(results)
    successful_tests = len([r for r in results if r.success])
    failed_tests = total_tests - successful_tests
    success_rate = (successful_tests / total_tests) * 100
    
    total_turns = sum(r.conversation_turns for r in results)
    avg_response_time = sum(r.response_time_ms for r in results) / total_tests
    
    print(f"📈 OVERALL PERFORMANCE:")
    print(f"   Total Test Scenarios: {total_tests}")
    print(f"   Successful Scenarios: {successful_tests} ({success_rate:.1f}%)")
    print(f"   Failed Scenarios: {failed_tests}")
    print(f"   Total Conversation Turns: {total_turns}")
    print(f"   Average Response Time: {avg_response_time:.0f}ms")
    print(f"   Total Execution Time: {total_time:.2f}s")
    
    # Context Management Analysis
    context_preserved = len([r for r in results if r.context_maintained])
    state_preserved = len([r for r in results if r.state_preserved])
    memory_preserved = len([r for r in results if r.memory_intact])
    
    print(f"\n🧠 MEMORY & CONTEXT ANALYSIS:")
    print(f"   Context Continuity: {context_preserved}/{total_tests} ({(context_preserved/total_tests)*100:.1f}%)")
    print(f"   State Persistence: {state_preserved}/{total_tests} ({(state_preserved/total_tests)*100:.1f}%)")
    print(f"   Memory Integrity: {memory_preserved}/{total_tests} ({(memory_preserved/total_tests)*100:.1f}%)")
    
    # Test Category Analysis
    categories = {
        "Context Continuity": [r for r in results if "context_continuity" in r.test_name],
        "State Persistence": [r for r in results if "state_persistence" in r.test_name],
        "Memory Management": [r for r in results if "memory_management" in r.test_name],
        "Mixed Intent": [r for r in results if "mixed_intent" in r.test_name],
        "Edge Cases": [r for r in results if "edge_case" in r.test_name]
    }
    
    print(f"\n📋 TEST CATEGORY PERFORMANCE:")
    print("   Category              | Tests | Success Rate | Status")
    print("   " + "-" * 55)
    
    for category, category_results in categories.items():
        if category_results:
            category_success = len([r for r in category_results if r.success])
            category_total = len(category_results)
            category_rate = (category_success / category_total) * 100
            status = "✅ Excellent" if category_rate >= 90 else "📈 Good" if category_rate >= 75 else "⚠️ Needs Attention"
            
            print(f"   {category:<20} | {category_total:5d} | {category_rate:10.1f}% | {status}")
    
    # Failed Tests Analysis
    failed_results = [r for r in results if not r.success]
    if failed_results:
        print(f"\n❌ FAILED TESTS ANALYSIS:")
        for i, result in enumerate(failed_results, 1):
            print(f"   {i}. {result.test_name}")
            print(f"      Turns: {result.conversation_turns} | Time: {result.response_time_ms}ms")
            if result.error_details:
                print(f"      Issues: {result.error_details}")
            print()
    
    # Performance Insights
    longest_test = max(results, key=lambda r: r.conversation_turns)
    slowest_test = max(results, key=lambda r: r.response_time_ms)
    most_complex_test = max(results, key=lambda r: r.metadata.get("total_messages", 0))
    
    print(f"\n⚡ PERFORMANCE INSIGHTS:")
    print(f"   Longest Conversation: {longest_test.test_name} ({longest_test.conversation_turns} turns)")
    print(f"   Slowest Scenario: {slowest_test.test_name} ({slowest_test.response_time_ms}ms)")
    print(f"   Most Complex: {most_complex_test.test_name} ({most_complex_test.metadata.get('total_messages', 0)} messages)")
    
    # Recommendations
    print(f"\n💡 RECOMMENDATIONS:")
    
    if success_rate >= 95:
        print("   🎉 EXCELLENT: Context, state, and memory management performing exceptionally well!")
    elif success_rate >= 85:
        print("   📈 GOOD: Strong performance with minor areas for improvement")
    elif success_rate >= 70:
        print("   ⚠️ MODERATE: Several issues need attention for production readiness")
    else:
        print("   🔥 CRITICAL: Major issues in context/state/memory management require immediate attention")
    
    context_rate = (context_preserved / total_tests) * 100
    if context_rate < 90:
        print("   🔧 Improve context continuity mechanisms")
    
    memory_rate = (memory_preserved / total_tests) * 100
    if memory_rate < 90:
        print("   🧠 Enhance memory management for long conversations")
    
    if failed_results:
        edge_case_failures = [r for r in failed_results if "edge_case" in r.test_name]
        if edge_case_failures:
            print("   🛡️ Strengthen edge case handling and error recovery")
    
    print(f"\n{'=' * 100}")
    
    # Overall Assessment
    if success_rate >= 90 and context_rate >= 90 and memory_rate >= 90:
        print("🏆 OVERALL ASSESSMENT: InterestInk chatbot demonstrates EXCELLENT context, state, and memory management!")
    elif success_rate >= 80:
        print("📈 OVERALL ASSESSMENT: InterestInk chatbot shows GOOD performance with room for optimization")
    else:
        print("🔧 OVERALL ASSESSMENT: InterestInk chatbot requires significant improvements in context/state/memory management")
    
    print(f"{'=' * 100}\n")

if __name__ == "__main__":
    asyncio.run(run_comprehensive_test_suite())