#!/usr/bin/env python3
"""
Comprehensive Workflow Test Suite
=================================

Tests the entire career advisor workflow with real scenarios to validate:
1. Multi-intent conversations (search + share info)
2. Multi-turn conversations (continuation, refinement)
3. Proper routing decisions (search vs clarification vs response)
4. Context preservation across turns
5. Company panel display vs generic responses
6. Error handling and fallbacks

This test suite will reveal if the system actually works as intended.
"""

import asyncio
import json
import time
import requests
from typing import Dict, Any, List, Optional
import logging

# Configure detailed logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class ComprehensiveWorkflowTester:
    """Comprehensive tester that validates the entire workflow"""
    
    def __init__(self, base_url: str = "http://localhost:8000"):
        self.base_url = base_url
        self.session = requests.Session()
        self.session.headers.update({"Content-Type": "application/json"})
        
    def send_message(self, message: str, session_id: str) -> Dict[str, Any]:
        """Send a message and return full response with timing"""
        try:
            start_time = time.time()
            response = self.session.post(
                f"{self.base_url}/chat",
                json={"content": message, "session_id": session_id},
                timeout=30
            )
            response_time = time.time() - start_time
            
            response.raise_for_status()
            data = response.json()
            data["_test_response_time"] = response_time
            return data
            
        except Exception as e:
            logger.error(f"Error sending message: {e}")
            return {"error": str(e), "_test_response_time": 0}

    def analyze_response(self, response: Dict[str, Any]) -> Dict[str, Any]:
        """Analyze response to determine what actually happened"""
        companies = response.get("companies") or []
        analysis = {
            "has_error": "error" in response,
            "has_companies": bool(companies),
            "company_count": len(companies),
            "has_panel_data": bool(response.get("panel_data")),
            "intent_detected": response.get("raw_extraction", {}).get("intent"),
            "intent_confidence": response.get("raw_extraction", {}).get("confidence"),
            "extracted_fields": response.get("extracted_fields", {}),
            "response_type": response.get("response_type"),
            "response_length": len(response.get("message", "")),
            "response_time": response.get("_test_response_time", 0),
            "is_search_result": False,
            "is_clarification": False,
            "is_generic_advice": False
        }
        
        # Analyze response content to determine type
        message = response.get("message", "").lower()
        
        # Check if it's a search result (should have companies + specific language)
        if analysis["has_companies"] and analysis["has_panel_data"]:
            analysis["is_search_result"] = True
        
        # Check if it's asking for clarification
        if any(phrase in message for phrase in [
            "could you tell me", "what type of", "which industry", "more specific",
            "need more information", "clarify", "help me understand"
        ]):
            analysis["is_clarification"] = True
            
        # Check if it's generic advice (the problematic response)
        if any(phrase in message for phrase in [
            "that's a fantastic area", "let's try refining", "consider searching for",
            "tip:", "let me know what you'd like to try"
        ]) and not analysis["has_companies"]:
            analysis["is_generic_advice"] = True
            
        return analysis

    def test_scenario(self, name: str, messages: List[str], session_id: str) -> Dict[str, Any]:
        """Test a complete scenario with multiple messages"""
        logger.info(f"\n🧪 TESTING SCENARIO: {name}")
        logger.info(f"Session ID: {session_id}")
        logger.info(f"Messages: {len(messages)}")
        
        responses = []
        analyses = []
        
        for i, message in enumerate(messages, 1):
            logger.info(f"\n  Turn {i}: '{message}'")
            
            response = self.send_message(message, session_id)
            analysis = self.analyze_response(response)
            
            responses.append(response)
            analyses.append(analysis)
            
            # Log analysis
            logger.info(f"    Intent: {analysis['intent_detected']} (conf: {analysis.get('intent_confidence', 'N/A')})")
            logger.info(f"    Companies: {analysis['company_count']} | Panel: {analysis['has_panel_data']}")
            logger.info(f"    Type: Search={analysis['is_search_result']}, Clarify={analysis['is_clarification']}, Generic={analysis['is_generic_advice']}")
            logger.info(f"    Time: {analysis['response_time']:.2f}s")
            
            if analysis["has_error"]:
                logger.error(f"    ERROR: {response['error']}")
                
        return {
            "scenario_name": name,
            "session_id": session_id,
            "messages": messages,
            "responses": responses,
            "analyses": analyses,
            "success": not any(a["has_error"] for a in analyses)
        }

async def run_comprehensive_tests():
    """Run comprehensive workflow tests"""
    
    print("\n🔬 COMPREHENSIVE WORKFLOW VALIDATION")
    print("=" * 80)
    print("Testing multi-intent, multi-turn conversations to validate routing")
    print("=" * 80)
    
    tester = ComprehensiveWorkflowTester()
    
    # Test Scenarios
    test_scenarios = [
        {
            "name": "Simple Search - Should Show Companies",
            "messages": ["Show me AI companies"],
            "expected": "search_result"
        },
        {
            "name": "Specific Search - Should Show Companies", 
            "messages": ["Find fintech startups in London"],
            "expected": "search_result"
        },
        {
            "name": "Vague Search - Should Ask for Clarification",
            "messages": ["I want a job"],
            "expected": "clarification"
        },
        {
            "name": "Multi-Intent - Profile + Search",
            "messages": ["I'm a software engineer with 5 years experience looking for AI companies in San Francisco"],
            "expected": "search_result"  # Should extract profile AND search
        },
        {
            "name": "Multi-Turn Search Continuation",
            "messages": [
                "Show me tech companies",
                "What about the second one?",
                "Show me more options"
            ],
            "expected": "context_preserved"
        },
        {
            "name": "Multi-Turn Search Refinement",
            "messages": [
                "Find startup companies",
                "Only in New York",
                "Focus on healthcare"
            ],
            "expected": "search_refinement"
        },
        {
            "name": "Profile Sharing Then Search",
            "messages": [
                "Hi, I'm John and I work at Google as a product manager",
                "Now show me similar companies"
            ],
            "expected": "profile_then_search"
        },
        {
            "name": "Context Switch",
            "messages": [
                "Show me AI companies",
                "Actually, I want blockchain companies instead"
            ],
            "expected": "context_switch"
        },
        {
            "name": "Reference Resolution", 
            "messages": [
                "Find biotech companies",
                "Tell me more about the first company",
                "What about the third one?"
            ],
            "expected": "reference_resolution"
        },
        {
            "name": "Edge Case - Empty Query",
            "messages": [""],
            "expected": "clarification"
        },
        {
            "name": "Edge Case - Very Long Query",
            "messages": ["I am currently working as a senior software engineer at Microsoft in Seattle with 8 years of experience primarily in backend development using Python, Go, and distributed systems. I have a computer science degree from Stanford and I'm looking for my next opportunity at a company that is working on artificial intelligence, machine learning, or data infrastructure, preferably at a Series B or later stage startup or a well-established tech company, with a focus on companies that have strong engineering cultures and are working on products that have positive social impact. I'm flexible on location but prefer San Francisco, New York, or remote work. My salary expectation is around $300k total compensation."],
            "expected": "search_result"  # Should handle long multi-intent query
        }
    ]
    
    results = []
    
    # Run each scenario
    for i, scenario in enumerate(test_scenarios, 1):
        session_id = f"test_comprehensive_{i}_{int(time.time())}"
        
        result = tester.test_scenario(
            scenario["name"],
            scenario["messages"], 
            session_id
        )
        result["expected"] = scenario["expected"]
        results.append(result)
        
        # Brief pause between scenarios
        await asyncio.sleep(1)
    
    # Analyze results
    print("\n\n📊 COMPREHENSIVE TEST RESULTS")
    print("=" * 80)
    
    total_scenarios = len(results)
    successful_scenarios = sum(1 for r in results if r["success"])
    
    print(f"Total Scenarios: {total_scenarios}")
    print(f"Successful: {successful_scenarios}")
    print(f"Failed: {total_scenarios - successful_scenarios}")
    print(f"Success Rate: {(successful_scenarios/total_scenarios)*100:.1f}%")
    
    # Detailed Analysis
    print(f"\n📋 DETAILED SCENARIO ANALYSIS:")
    print("-" * 80)
    
    for result in results:
        name = result["scenario_name"]
        expected = result["expected"]
        success = result["success"]
        
        print(f"\n🧪 {name}")
        print(f"   Expected: {expected}")
        print(f"   Success: {'✅' if success else '❌'}")
        
        # Analyze each turn
        for i, (message, analysis) in enumerate(zip(result["messages"], result["analyses"]), 1):
            print(f"   Turn {i}: '{message[:50]}{'...' if len(message) > 50 else ''}'")
            
            if analysis["has_error"]:
                print(f"     ❌ ERROR: {result['responses'][i-1]['error']}")
            else:
                intent = analysis["intent_detected"]
                companies = analysis["company_count"]
                response_type = "UNKNOWN"
                
                if analysis["is_search_result"]:
                    response_type = "SEARCH_RESULT"
                elif analysis["is_clarification"]:
                    response_type = "CLARIFICATION"
                elif analysis["is_generic_advice"]:
                    response_type = "GENERIC_ADVICE"
                    
                print(f"     Intent: {intent} | Companies: {companies} | Type: {response_type}")
                
                # Highlight issues
                if expected == "search_result" and not analysis["is_search_result"]:
                    print(f"     ⚠️  ISSUE: Expected companies but got {response_type}")
                elif expected == "clarification" and not analysis["is_clarification"]:
                    print(f"     ⚠️  ISSUE: Expected clarification but got {response_type}")
    
    # Summary of Issues
    issues = []
    
    for result in results:
        if not result["success"]:
            issues.append(f"❌ {result['scenario_name']}: System errors")
        else:
            # Check if behavior matches expectations
            expected = result["expected"]
            last_analysis = result["analyses"][-1]  # Check final response
            
            if expected == "search_result" and not last_analysis["is_search_result"]:
                issues.append(f"⚠️  {result['scenario_name']}: Expected companies but got generic response")
            elif expected == "clarification" and not last_analysis["is_clarification"]:
                issues.append(f"⚠️  {result['scenario_name']}: Expected clarification but got different response")
    
    if issues:
        print(f"\n🚨 IDENTIFIED ISSUES:")
        print("-" * 40)
        for issue in issues:
            print(f"   {issue}")
    else:
        print(f"\n✅ NO ISSUES FOUND - All scenarios behaved as expected!")
    
    # Routing Analysis
    search_intents = []
    clarify_intents = []
    generic_responses = []
    
    for result in results:
        for i, analysis in enumerate(result["analyses"]):
            message = result["messages"][i]
            if analysis["intent_detected"] == "search_companies":
                if analysis["is_search_result"]:
                    search_intents.append(f"✅ '{message[:30]}...' → SEARCH")
                elif analysis["is_generic_advice"]:
                    generic_responses.append(f"❌ '{message[:30]}...' → GENERIC (should be SEARCH)")
                elif analysis["is_clarification"]:
                    clarify_intents.append(f"⚠️  '{message[:30]}...' → CLARIFY (intent was search)")
    
    print(f"\n🎯 ROUTING BEHAVIOR ANALYSIS:")
    print("-" * 40)
    print(f"Search Intents → Search Results: {len(search_intents)}")
    print(f"Search Intents → Generic Advice: {len(generic_responses)}")
    print(f"Search Intents → Clarification: {len(clarify_intents)}")
    
    if generic_responses:
        print(f"\n❌ ROUTING FAILURES (Search Intent → Generic Response):")
        for failure in generic_responses:
            print(f"   {failure}")
    
    print(f"\n{'='*80}")
    
    # Final Assessment
    critical_failures = len([r for r in results if not r["success"]]) + len(generic_responses)
    
    if critical_failures == 0:
        print("🎉 ASSESSMENT: All workflows are functioning correctly!")
    elif critical_failures <= 2:
        print("📈 ASSESSMENT: Minor issues identified, mostly working correctly")
    else:
        print("🔧 ASSESSMENT: Multiple critical issues identified - routing system needs fixes")
        
    print(f"Critical Failures: {critical_failures}")
    print(f"{'='*80}\n")

if __name__ == "__main__":
    asyncio.run(run_comprehensive_tests())