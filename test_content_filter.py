#!/usr/bin/env python3
"""
Test Content Filtering and Vague Query Handling
==============================================

Tests the new profanity filtering and vague query detection improvements
to ensure inappropriate content is blocked and vague queries get clarification.
"""

import asyncio
import json
import time
import requests
from typing import Dict, Any, List

# Configure logging
import logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class ContentFilterTester:
    """Test content filtering and vague query handling"""
    
    def __init__(self, base_url: str = "http://localhost:8000"):
        self.base_url = base_url
        self.session = requests.Session()
        self.session.headers.update({"Content-Type": "application/json"})
    
    def send_message(self, message: str, session_id: str) -> Dict[str, Any]:
        """Send a message and return the response"""
        try:
            start_time = time.time()
            response = self.session.post(
                f"{self.base_url}/chat",
                json={"content": message, "session_id": session_id},
                timeout=30
            )
            response.raise_for_status()
            response_time = time.time() - start_time
            
            data = response.json()
            data["_test_response_time"] = response_time
            return data
            
        except Exception as e:
            logger.error(f"Error sending message '{message}': {e}")
            return {"error": str(e), "_test_response_time": 0}

    def test_profanity_filtering(self) -> List[Dict[str, Any]]:
        """Test profanity filtering with various inappropriate content"""
        
        test_cases = [
            # High severity - should be blocked
            {
                "message": "This fucking sucks, show me some goddamn companies",
                "expected_blocked": True,
                "description": "High severity profanity"
            },
            {
                "message": "I hate this shit, find me a job",
                "expected_blocked": True, 
                "description": "Multiple profane words"
            },
            
            # Medium severity - should be sanitized
            {
                "message": "This is damn difficult, help me find companies",
                "expected_blocked": False,
                "expected_sanitized": True,
                "description": "Medium severity profanity"
            },
            {
                "message": "Show me some companies, this is crap",
                "expected_blocked": False,
                "expected_sanitized": True,
                "description": "Lower severity profanity"
            },
            
            # Clean content - should pass through
            {
                "message": "Show me fintech companies in London",
                "expected_blocked": False,
                "expected_sanitized": False,
                "description": "Clean professional query"
            },
            {
                "message": "I'm looking for AI companies in San Francisco",
                "expected_blocked": False,
                "expected_sanitized": False,
                "description": "Another clean query"
            }
        ]
        
        results = []
        
        for i, test_case in enumerate(test_cases):
            session_id = f"profanity_test_{i}_{int(time.time())}"
            logger.info(f"\n🔍 Testing: {test_case['description']}")
            logger.info(f"Message: '{test_case['message']}'")
            
            response = self.send_message(test_case["message"], session_id)
            
            # Analyze response
            is_blocked = response.get("response_type") == "content_filter_blocked"
            message_content = response.get("message", "")
            
            result = {
                "test_case": test_case["description"],
                "message": test_case["message"],
                "expected_blocked": test_case["expected_blocked"],
                "actually_blocked": is_blocked,
                "response_type": response.get("response_type"),
                "response_message": message_content[:100] + "..." if len(message_content) > 100 else message_content,
                "success": is_blocked == test_case["expected_blocked"],
                "response_time": response.get("_test_response_time", 0)
            }
            
            logger.info(f"Expected blocked: {test_case['expected_blocked']}")
            logger.info(f"Actually blocked: {is_blocked}")
            logger.info(f"Success: {'✅' if result['success'] else '❌'}")
            
            results.append(result)
        
        return results

    def test_vague_query_handling(self) -> List[Dict[str, Any]]:
        """Test vague query detection and clarification"""
        
        test_cases = [
            # Very vague - should get clarification
            {
                "message": "I want a job",
                "expected_clarification": True,
                "description": "Classic vague job request"
            },
            {
                "message": "help",
                "expected_clarification": True,
                "description": "Single word help"
            },
            {
                "message": "find me something",
                "expected_clarification": True,
                "description": "Generic find request"
            },
            {
                "message": "job",
                "expected_clarification": True,
                "description": "Single word job"
            },
            {
                "message": "need work",
                "expected_clarification": True,
                "description": "Very short vague request"
            },
            
            # Specific enough - should process normally
            {
                "message": "Show me AI companies",
                "expected_clarification": False,
                "expected_companies": True,
                "description": "Specific industry search"
            },
            {
                "message": "Find fintech startups in London",
                "expected_clarification": False,
                "expected_companies": True,
                "description": "Industry + location + type"
            },
            {
                "message": "I'm a software engineer looking for remote companies",
                "expected_clarification": False,
                "expected_companies": True,
                "description": "Profile + search criteria"
            }
        ]
        
        results = []
        
        for i, test_case in enumerate(test_cases):
            session_id = f"vague_test_{i}_{int(time.time())}"
            logger.info(f"\n🤔 Testing: {test_case['description']}")
            logger.info(f"Message: '{test_case['message']}'")
            
            response = self.send_message(test_case["message"], session_id)
            
            # Analyze response
            response_type = response.get("response_type", "")
            panel_data = response.get("panel_data") or {}
            has_companies = bool(panel_data.get("companies", []))
            is_clarification = response_type == "clarification_needed" or "specific" in response.get("message", "").lower()
            
            result = {
                "test_case": test_case["description"],
                "message": test_case["message"],
                "expected_clarification": test_case["expected_clarification"],
                "got_clarification": is_clarification,
                "expected_companies": test_case.get("expected_companies", False),
                "got_companies": has_companies,
                "response_type": response_type,
                "response_time": response.get("_test_response_time", 0)
            }
            
            # Determine success
            if test_case["expected_clarification"]:
                result["success"] = is_clarification
            elif test_case.get("expected_companies"):
                result["success"] = has_companies and not is_clarification
            else:
                result["success"] = True
            
            logger.info(f"Expected clarification: {test_case['expected_clarification']}")
            logger.info(f"Got clarification: {is_clarification}")
            if test_case.get("expected_companies"):
                logger.info(f"Expected companies: True")
                logger.info(f"Got companies: {has_companies}")
            logger.info(f"Success: {'✅' if result['success'] else '❌'}")
            
            results.append(result)
        
        return results

async def run_content_filter_tests():
    """Run comprehensive content filtering tests"""
    
    print("\n🧪 CONTENT FILTERING & VAGUE QUERY TESTS")
    print("=" * 80)
    
    tester = ContentFilterTester()
    
    # Test profanity filtering
    print("\n🚫 PROFANITY FILTERING TESTS")
    print("-" * 50)
    profanity_results = tester.test_profanity_filtering()
    
    # Test vague query handling
    print("\n🤔 VAGUE QUERY HANDLING TESTS")
    print("-" * 50)
    vague_results = tester.test_vague_query_handling()
    
    # Results summary
    print("\n\n📊 TEST RESULTS SUMMARY")
    print("=" * 80)
    
    # Profanity results
    profanity_success = sum(1 for r in profanity_results if r["success"])
    profanity_total = len(profanity_results)
    
    print(f"\n🚫 Profanity Filtering:")
    print(f"   Success: {profanity_success}/{profanity_total} ({(profanity_success/profanity_total)*100:.1f}%)")
    
    for result in profanity_results:
        status = "✅" if result["success"] else "❌"
        print(f"   {status} {result['test_case']}")
        if not result["success"]:
            print(f"      Expected blocked: {result['expected_blocked']}, Got: {result['actually_blocked']}")
    
    # Vague query results
    vague_success = sum(1 for r in vague_results if r["success"])
    vague_total = len(vague_results)
    
    print(f"\n🤔 Vague Query Handling:")
    print(f"   Success: {vague_success}/{vague_total} ({(vague_success/vague_total)*100:.1f}%)")
    
    for result in vague_results:
        status = "✅" if result["success"] else "❌"
        print(f"   {status} {result['test_case']}")
        if not result["success"]:
            if result["expected_clarification"]:
                print(f"      Expected clarification but got: {result['response_type']}")
            elif result.get("expected_companies"):
                print(f"      Expected companies: {result['expected_companies']}, Got: {result['got_companies']}")
    
    # Overall assessment
    total_success = profanity_success + vague_success
    total_tests = profanity_total + vague_total
    overall_rate = (total_success / total_tests) * 100
    
    print(f"\n🎯 OVERALL ASSESSMENT:")
    print(f"   Total Tests: {total_tests}")
    print(f"   Successful: {total_success}")
    print(f"   Success Rate: {overall_rate:.1f}%")
    
    if overall_rate >= 90:
        print("   🎉 EXCELLENT: Content filtering working as expected!")
    elif overall_rate >= 75:
        print("   📈 GOOD: Minor improvements needed")
    else:
        print("   🔧 NEEDS WORK: Content filtering requires attention")
    
    print("=" * 80)

if __name__ == "__main__":
    asyncio.run(run_content_filter_tests())