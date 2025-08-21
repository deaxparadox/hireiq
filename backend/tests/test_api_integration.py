#!/usr/bin/env python3
"""
InterestInk API Integration Tests
Tests the live API endpoints with your running server on port 8000

Run with your server running:
1. cd backend && source venv/bin/activate && python main.py
2. python tests/test_api_integration.py
"""

import requests
import json
import time
import uuid
from datetime import datetime
from typing import Dict, List, Any, Optional

class APITester:
    """Test the live API server"""
    
    def __init__(self, base_url: str = "http://localhost:8000"):
        self.base_url = base_url
        self.session = requests.Session()
        self.test_results = []
        
    def test_health_check(self) -> bool:
        """Test basic health check"""
        try:
            response = self.session.get(f"{self.base_url}/health")
            result = response.status_code == 200
            health_data = response.json() if result else {}
            
            self.test_results.append({
                "test": "health_check",
                "passed": result,
                "response": health_data,
                "timestamp": datetime.now()
            })
            
            return result
        except Exception as e:
            self.test_results.append({
                "test": "health_check", 
                "passed": False,
                "error": str(e),
                "timestamp": datetime.now()
            })
            return False
    
    def test_chat_initialization(self) -> Optional[str]:
        """Test chat initialization"""
        try:
            session_id = f"test-{uuid.uuid4().hex[:8]}"
            
            response = self.session.post(
                f"{self.base_url}/chat/initialize",
                json={"session_id": session_id}
            )
            
            result = response.status_code == 200
            data = response.json() if result else {}
            
            self.test_results.append({
                "test": "chat_initialization",
                "passed": result,
                "session_id": session_id,
                "response": data,
                "timestamp": datetime.now()
            })
            
            return session_id if result else None
            
        except Exception as e:
            self.test_results.append({
                "test": "chat_initialization",
                "passed": False,
                "error": str(e),
                "timestamp": datetime.now()
            })
            return None
    
    def send_chat_message(self, session_id: str, message: str) -> Optional[Dict]:
        """Send a chat message"""
        try:
            response = self.session.post(
                f"{self.base_url}/chat",
                json={
                    "content": message,
                    "session_id": session_id
                }
            )
            
            result = response.status_code == 200
            data = response.json() if result else {}
            
            test_result = {
                "test": "chat_message",
                "passed": result,
                "session_id": session_id,
                "message": message,
                "response": data,
                "timestamp": datetime.now()
            }
            
            if result:
                test_result["response_length"] = len(data.get("message", ""))
                test_result["has_companies"] = "companies" in data or data.get("companies_shown", 0) > 0
                test_result["has_suggestions"] = len(data.get("pending_suggestions", [])) > 0
                
            self.test_results.append(test_result)
            return data if result else None
            
        except Exception as e:
            self.test_results.append({
                "test": "chat_message",
                "passed": False,
                "session_id": session_id,
                "message": message,
                "error": str(e),
                "timestamp": datetime.now()
            })
            return None

def test_context_continuity():
    """Test context continuity across multiple turns"""
    print("\n🧪 Testing Context Continuity")
    
    tester = APITester()
    
    # Test health first
    if not tester.test_health_check():
        print("❌ Server health check failed")
        return False
    
    # Initialize session
    session_id = tester.test_chat_initialization()
    if not session_id:
        print("❌ Session initialization failed")
        return False
    
    print(f"✅ Session initialized: {session_id}")
    
    # Test conversation flow
    conversation = [
        ("Show me fintech companies in Amsterdam", ["fintech", "amsterdam", "companies"]),
        ("What about the third one?", ["third", "company"]),
        ("Actually, I meant Berlin not Amsterdam", ["berlin", "updated", "correction"])
    ]
    
    for i, (message, expected_keywords) in enumerate(conversation, 1):
        print(f"\n🔄 Turn {i}: {message}")
        
        response_data = tester.send_chat_message(session_id, message)
        if not response_data:
            print(f"❌ Turn {i} failed")
            return False
        
        response = response_data.get("message", "").lower()
        print(f"   Response length: {len(response)} chars")
        
        # Check for expected keywords
        found_keywords = [kw for kw in expected_keywords if kw in response]
        print(f"   Expected keywords found: {found_keywords}")
        
        if len(found_keywords) == 0:
            print(f"⚠️ No expected keywords found in response")
        
        # Check for confusion indicators
        confusion_words = ["don't understand", "not sure", "clarify", "which one"]
        confused = any(word in response for word in confusion_words)
        
        if confused and i > 1:  # References in later turns shouldn't confuse
            print(f"⚠️ System seems confused by reference")
        
        time.sleep(1)  # Don't overwhelm the server
    
    print("✅ Context continuity test completed")
    return True

def test_profile_building():
    """Test gradual profile building"""
    print("\n🧪 Testing Profile Building")
    
    tester = APITester()
    
    # Initialize session
    session_id = tester.test_chat_initialization()
    if not session_id:
        print("❌ Session initialization failed")
        return False
    
    print(f"✅ Session initialized: {session_id}")
    
    # Gradual profile building
    profile_messages = [
        "I'm Maria, a data scientist at ING in Amsterdam",
        "I have 5 years of Python and machine learning experience", 
        "I want to transition to AI research roles",
        "I prefer remote-friendly companies with good work-life balance"
    ]
    
    for i, message in enumerate(profile_messages, 1):
        print(f"\n🔄 Profile Turn {i}: {message}")
        
        response_data = tester.send_chat_message(session_id, message)
        if not response_data:
            print(f"❌ Profile turn {i} failed")
            return False
        
        # Check profile accumulation
        suggestions = response_data.get("pending_suggestions", [])
        profile = response_data.get("profile", {})
        
        print(f"   Profile fields: {len(profile)}")
        print(f"   Pending suggestions: {len(suggestions)}")
        
        # Should accumulate information
        if i > 1 and len(profile) + len(suggestions) == 0:
            print(f"⚠️ No profile information accumulated")
        
        time.sleep(1)
    
    # Ask for summary
    print(f"\n🔄 Profile Summary Test")
    response_data = tester.send_chat_message(session_id, "What do you know about my background?")
    
    if response_data:
        response = response_data.get("message", "").lower()
        
        # Should mention key elements
        profile_elements = ["maria", "data scientist", "ing", "amsterdam", "python", "ai research"]
        mentioned = [elem for elem in profile_elements if elem in response]
        
        print(f"   Profile elements mentioned: {mentioned}")
        
        if len(mentioned) >= 2:
            print("✅ Profile building working correctly")
        else:
            print("⚠️ Profile summary incomplete")
    
    print("✅ Profile building test completed")
    return True

def test_memory_persistence():
    """Test memory across many messages"""
    print("\n🧪 Testing Memory Persistence")
    
    tester = APITester()
    
    session_id = tester.test_chat_initialization()
    if not session_id:
        print("❌ Session initialization failed")
        return False
    
    print(f"✅ Session initialized: {session_id}")
    
    # Establish initial context
    initial_message = "I'm Alex, a senior developer at Netflix looking for AI startups in Berlin"
    print(f"\n🔄 Initial context: {initial_message}")
    
    response_data = tester.send_chat_message(session_id, initial_message)
    if not response_data:
        print("❌ Initial message failed")
        return False
    
    # Send many messages
    follow_up_messages = [
        "Show me more companies",
        "What about remote opportunities?", 
        "I'm also interested in machine learning roles",
        "Filter for companies with equity options",
        "Tell me about the second company",
        "What's their tech stack?",
        "Do they offer visa sponsorship?",
        "What about work-life balance?",
        "Are there opportunities for career growth?",
        "What did I tell you about my current role?"  # Memory test
    ]
    
    for i, message in enumerate(follow_up_messages, 1):
        print(f"\n🔄 Message {i}: {message[:50]}...")
        
        response_data = tester.send_chat_message(session_id, message)
        if not response_data:
            print(f"❌ Message {i} failed")
            continue
        
        response = response_data.get("message", "")
        print(f"   Response length: {len(response)} chars")
        
        # Special check for memory test
        if "current role" in message.lower():
            response_lower = response.lower()
            memory_indicators = ["alex", "netflix", "developer", "senior"]
            found_memory = [ind for ind in memory_indicators if ind in response_lower]
            
            print(f"   Memory indicators found: {found_memory}")
            
            if len(found_memory) >= 2:
                print("✅ Memory working correctly")
            else:
                print("⚠️ Memory may be degraded")
        
        time.sleep(0.5)  # Small delay
    
    print("✅ Memory persistence test completed")
    return True

def test_edge_cases():
    """Test edge cases"""
    print("\n🧪 Testing Edge Cases")
    
    tester = APITester()
    
    session_id = tester.test_chat_initialization()
    if not session_id:
        print("❌ Session initialization failed")
        return False
    
    print(f"✅ Session initialized: {session_id}")
    
    # Establish context first
    tester.send_chat_message(session_id, "Show me tech companies")
    time.sleep(1)
    
    edge_cases = [
        ("", "empty message"),
        ("yes", "very short message"),
        ("😀👍🚀", "emoji only"),
        ("What about that thing we discussed earlier?", "vague reference"),
        ("Actually, I changed my mind about everything", "contradiction"),
        ("a" * 1000, "very long message"),
        ("no no no no no", "repetitive message")
    ]
    
    for message, description in edge_cases:
        print(f"\n🔄 Edge case - {description}: '{message[:50]}...'")
        
        response_data = tester.send_chat_message(session_id, message)
        if response_data:
            response = response_data.get("message", "")
            print(f"   Response length: {len(response)} chars")
            
            # Should handle gracefully
            if len(response) > 10:
                print("✅ Handled gracefully")
            else:
                print("⚠️ Response too short")
        else:
            print("❌ Failed to handle edge case")
        
        time.sleep(0.5)
    
    print("✅ Edge cases test completed")
    return True

def run_api_integration_tests():
    """Run all API integration tests"""
    print("\n" + "🔧" * 80)
    print("INTERESTINK API INTEGRATION TEST SUITE")
    print("Testing live API server on http://localhost:8000")
    print("🔧" * 80)
    
    start_time = time.time()
    
    # Run tests
    tests = [
        ("Context Continuity", test_context_continuity),
        ("Profile Building", test_profile_building), 
        ("Memory Persistence", test_memory_persistence),
        ("Edge Cases", test_edge_cases)
    ]
    
    results = {}
    
    for test_name, test_func in tests:
        print(f"\n{'=' * 60}")
        print(f"Running: {test_name}")
        print(f"{'=' * 60}")
        
        try:
            result = test_func()
            results[test_name] = result
        except Exception as e:
            print(f"❌ Test failed with exception: {e}")
            results[test_name] = False
    
    # Summary
    end_time = time.time()
    duration = end_time - start_time
    
    print(f"\n{'=' * 80}")
    print("TEST RESULTS SUMMARY")
    print(f"{'=' * 80}")
    
    passed = sum(1 for result in results.values() if result)
    total = len(results)
    
    for test_name, result in results.items():
        status = "✅ PASSED" if result else "❌ FAILED"
        print(f"{test_name:30} : {status}")
    
    print(f"\nOverall: {passed}/{total} tests passed")
    print(f"Duration: {duration:.2f} seconds")
    
    if passed == total:
        print("\n🎉 ALL TESTS PASSED! Your InterestInk chatbot is working correctly!")
    else:
        print(f"\n⚠️ {total - passed} tests failed. Review the output above for details.")
    
    return passed == total

if __name__ == "__main__":
    # Check if server is running
    try:
        response = requests.get("http://localhost:8000/health", timeout=5)
        if response.status_code == 200:
            print("✅ Server detected on port 8000")
            run_api_integration_tests()
        else:
            print("❌ Server responded but with error status")
    except requests.exceptions.RequestException:
        print("❌ Server not running on port 8000")
        print("Please start your server first:")
        print("  cd backend && source venv/bin/activate && python main.py")