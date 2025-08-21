#!/usr/bin/env python3
"""
Comprehensive InterestInk Chatbot Testing Suite
Tests for context, state, and memory management across conversation flows

This suite tests:
- Context continuity across multiple turns
- State persistence and recovery
- Memory management with long conversations
- Profile building and accumulation
- Edge cases and error scenarios
- Mixed intent handling
- Reference resolution ("that", "the third one")
"""

import pytest
import asyncio
import json
import time
import uuid
from datetime import datetime
from typing import Dict, List, Any, Optional
from fastapi.testclient import TestClient
from unittest.mock import patch, AsyncMock

# Import the main app and workflow components
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from main import app
from graph.workflow_refactored import get_enhanced_workflow
from graph.state import ConversationState, ConversationPhase
from graph.memory import create_async_checkpointer
from utils.db_auth import is_database_available

class ConversationFlowTester:
    """Enhanced conversation flow testing framework"""
    
    def __init__(self):
        self.client = TestClient(app)
        self.workflow = None
        self.test_sessions = {}
        
    async def setup_async(self):
        """Initialize async components"""
        self.workflow = await get_enhanced_workflow()
        
    def create_test_session(self, user_type: str = "anonymous") -> str:
        """Create a test session and return session ID"""
        session_id = f"test-{user_type}-{uuid.uuid4().hex[:8]}"
        self.test_sessions[session_id] = {
            "created": datetime.now(),
            "messages": [],
            "user_type": user_type
        }
        return session_id
        
    def send_message(self, session_id: str, message: str, user_id: Optional[str] = None) -> Dict[str, Any]:
        """Send a message and return response"""
        headers = {}
        if user_id:
            headers["Authorization"] = f"Bearer mock-jwt-{user_id}"
            
        response = self.client.post(
            "/chat",
            json={"message": message, "session_id": session_id},
            headers=headers
        )
        
        assert response.status_code == 200, f"Request failed: {response.text}"
        result = response.json()
        
        # Store in test session
        self.test_sessions[session_id]["messages"].append({
            "user": message,
            "bot": result.get("response", ""),
            "timestamp": datetime.now(),
            "metadata": result
        })
        
        return result
        
    def initialize_session(self, session_id: str, user_id: Optional[str] = None) -> Dict[str, Any]:
        """Initialize a session"""
        headers = {}
        if user_id:
            headers["Authorization"] = f"Bearer mock-jwt-{user_id}"
            
        response = self.client.post(
            "/chat/initialize",
            json={"session_id": session_id},
            headers=headers
        )
        
        assert response.status_code == 200, f"Initialization failed: {response.text}"
        return response.json()

# ============================================
# TEST CASES
# ============================================

class TestConversationFlows:
    """Main test class for conversation flows"""
    
    @pytest.fixture(autouse=True)
    async def setup(self):
        """Setup for each test"""
        self.tester = ConversationFlowTester()
        await self.tester.setup_async()
        
    def test_context_retention(self):
        """Test if context persists across messages"""
        session_id = self.tester.create_test_session("context_test")
        
        # Initialize session
        init_result = self.tester.initialize_session(session_id)
        assert init_result["status"] == "initialized"
        
        # Turn 1: Establish context
        result1 = self.tester.send_message(session_id, "Show me fintech companies in Amsterdam")
        assert "response" in result1
        assert result1.get("companies_shown", 0) > 0 or "companies" in result1.get("response", "").lower()
        
        # Turn 2: Reference previous context
        result2 = self.tester.send_message(session_id, "What about the third one?")
        response2 = result2.get("response", "").lower()
        
        # Should reference previous context, not ask for clarification
        assert "third" in response2 or "company" in response2
        assert "don't understand" not in response2
        assert "which third" not in response2
        
        # Turn 3: Location correction
        result3 = self.tester.send_message(session_id, "Actually, I meant Berlin not Amsterdam")
        response3 = result3.get("response", "").lower()
        
        # Should acknowledge the correction and show Berlin companies
        assert "berlin" in response3 or "updated" in response3 or "correction" in response3
        
        print("✅ Context retention test passed")
        
    def test_state_recovery(self):
        """Test if state recovers after session restart"""
        session_id = self.tester.create_test_session("persistence_test")
        user_id = "test-user-persistence"
        
        # Session 1: Build profile and search
        self.tester.initialize_session(session_id, user_id)
        
        result1 = self.tester.send_message(
            session_id, 
            "I'm Sarah, a product manager at Spotify with 5 years experience looking for sustainability startups",
            user_id
        )
        
        result2 = self.tester.send_message(
            session_id,
            "Show me more companies", 
            user_id
        )
        
        # Store state information
        companies_shown = result2.get("companies_shown", 0)
        profile_info = result1.get("profile", {})
        
        # Simulate session restart by creating new tester
        tester2 = ConversationFlowTester()
        tester2.test_sessions = self.tester.test_sessions  # Preserve session data
        
        # Continue conversation with same session_id
        result3 = tester2.send_message(
            session_id,
            "What about medium-sized companies?",
            user_id
        )
        
        # Should remember previous context
        response3 = result3.get("response", "").lower()
        assert len(response3) > 0
        
        # Should not ask for basic info again
        assert "what's your name" not in response3
        assert "what do you do" not in response3
        
        print("✅ State recovery test passed")
        
    def test_memory_overflow(self):
        """Test with 50+ messages to check memory management"""
        session_id = self.tester.create_test_session("memory_overflow")
        
        self.tester.initialize_session(session_id)
        
        # Initial context establishment
        messages = [
            "I'm Alex, a senior developer at Netflix in Amsterdam",
            "I want to transition to AI companies",
            "Show me AI startups in Europe",
            "What about the second company?",
            "Tell me more about their culture",
        ]
        
        # Add 45 more varied messages
        for i in range(45):
            if i % 5 == 0:
                messages.append(f"Show me more companies like that")
            elif i % 5 == 1:
                messages.append(f"What about remote opportunities?")
            elif i % 5 == 2:
                messages.append(f"I'm also interested in {['blockchain', 'machine learning', 'robotics', 'fintech'][i % 4]}")
            elif i % 5 == 3:
                messages.append(f"Filter for companies with {['good work-life balance', 'high salaries', 'equity options'][i % 3]}")
            else:
                messages.append(f"Tell me about company number {(i % 10) + 1}")
        
        results = []
        for i, message in enumerate(messages):
            result = self.tester.send_message(session_id, message)
            results.append(result)
            
            # Check that responses are still coherent
            response = result.get("response", "")
            assert len(response) > 10, f"Response too short at message {i+1}: {response}"
            
            # Every 10 messages, test memory recall
            if i > 0 and i % 10 == 0:
                recall_result = self.tester.send_message(
                    session_id, 
                    "What did I tell you about my background in our first few messages?"
                )
                recall_response = recall_result.get("response", "").lower()
                
                # Should remember early context
                assert any(keyword in recall_response for keyword in ["alex", "netflix", "developer", "amsterdam"]), \
                    f"Failed to recall early context at message {i+1}: {recall_response}"
        
        print(f"✅ Memory overflow test passed - {len(messages)} messages processed")
        
    def test_reference_resolution(self):
        """Test 'the third one', 'what I mentioned' type references"""
        session_id = self.tester.create_test_session("reference_test")
        
        self.tester.initialize_session(session_id)
        
        # Establish context with multiple items
        result1 = self.tester.send_message(session_id, "Show me tech companies in Berlin")
        
        # Test specific references
        reference_tests = [
            ("What about the first one?", ["first", "company", "tell"]),
            ("The second company looks interesting", ["second", "company"]),
            ("Tell me more about that", ["that", "company", "more"]),
            ("What I mentioned earlier about my background", ["background", "mentioned", "earlier"])
        ]
        
        for reference_message, expected_keywords in reference_tests:
            result = self.tester.send_message(session_id, reference_message)
            response = result.get("response", "").lower()
            
            # Should not be confused
            confusion_indicators = ["don't understand", "which one", "clarify", "not sure what you mean"]
            assert not any(indicator in response for indicator in confusion_indicators), \
                f"System confused by reference '{reference_message}': {response}"
            
            # Should show understanding
            assert any(keyword in response for keyword in expected_keywords), \
                f"No expected keywords found for '{reference_message}': {response}"
        
        print("✅ Reference resolution test passed")
        
    def test_profile_accumulation(self):
        """Test gradual profile building across messages"""
        session_id = self.tester.create_test_session("profile_test")
        user_id = "test-user-profile"
        
        self.tester.initialize_session(session_id, user_id)
        
        # Gradual profile building
        profile_messages = [
            "I'm Maria, a data scientist",
            "I work at ING bank in Amsterdam", 
            "I have 3 years of experience",
            "I studied computer science at TU Delft",
            "I'm fluent in Python and SQL",
            "I want to transition to AI research",
            "I prefer remote-friendly companies",
            "Salary range should be 80-120k euros"
        ]
        
        accumulated_info = []
        
        for i, message in enumerate(profile_messages):
            result = self.tester.send_message(session_id, message, user_id)
            
            # Check if profile is growing
            profile = result.get("profile", {})
            pending_suggestions = result.get("pending_suggestions", [])
            
            # Should accumulate information
            current_info_count = len(profile) + len(pending_suggestions)
            
            if i > 0:  # After first message
                assert current_info_count >= len(accumulated_info), \
                    f"Profile not growing: {current_info_count} vs {len(accumulated_info)}"
            
            accumulated_info = list(profile.keys()) + [s.get("field") for s in pending_suggestions]
            
        # Final verification - should have substantial profile
        final_result = self.tester.send_message(session_id, "What do you know about me?", user_id)
        final_response = final_result.get("response", "").lower()
        
        # Should mention key profile elements
        profile_elements = ["maria", "data scientist", "ing", "amsterdam", "python", "ai research"]
        mentioned_elements = [elem for elem in profile_elements if elem in final_response]
        
        assert len(mentioned_elements) >= 3, \
            f"Should mention at least 3 profile elements, found {mentioned_elements} in: {final_response}"
        
        print("✅ Profile accumulation test passed")
        
    def test_mixed_intent_handling(self):
        """Test handling multiple intents in single message"""
        session_id = self.tester.create_test_session("mixed_intent_test")
        
        self.tester.initialize_session(session_id)
        
        # Mixed intent messages
        mixed_messages = [
            "I'm a developer at ING looking for startups in Berlin",  # profile + search
            "I have Python skills and want remote opportunities",      # profile + search criteria
            "My background is in fintech but I'm interested in AI companies",  # profile + search pivot
            "I studied at MIT and prefer companies with good work-life balance"  # profile + preferences
        ]
        
        for message in mixed_messages:
            result = self.tester.send_message(session_id, message)
            response = result.get("response", "")
            
            # Should handle both aspects
            assert len(response) > 50, f"Response too short for mixed intent: {response}"
            
            # Should not be confused
            confusion_indicators = ["confusing", "too many", "one thing at a time"]
            assert not any(indicator in response.lower() for indicator in confusion_indicators), \
                f"System confused by mixed intent: {response}"
            
            # Should provide relevant response
            assert any(word in response.lower() for word in ["company", "companies", "role", "opportunity"]), \
                f"Response not relevant to career context: {response}"
        
        print("✅ Mixed intent handling test passed")

class TestEdgeCases:
    """Test challenging edge cases"""
    
    @pytest.fixture(autouse=True)
    async def setup(self):
        self.tester = ConversationFlowTester()
        await self.tester.setup_async()
        
    def test_rapid_topic_changes(self):
        """Test rapid topic changes"""
        session_id = self.tester.create_test_session("topic_changes")
        
        self.tester.initialize_session(session_id)
        
        # Rapid topic changes
        messages = [
            "Show me fintech companies",
            "Actually, I just lost my job yesterday and I'm feeling stressed",  # emotional pivot
            "Do you know anything about machine learning algorithms?",          # technical question
            "Back to job search - show me startups in Amsterdam",              # back to original
            "My cat is sick, should I take time off?",                         # personal story
            "What tech skills are most in demand right now?"                   # back to career
        ]
        
        for message in messages:
            result = self.tester.send_message(session_id, message)
            response = result.get("response", "")
            
            # Should provide some response
            assert len(response) > 20, f"No meaningful response to: {message}"
            
            # Should not crash
            assert "error" not in response.lower()
        
        print("✅ Rapid topic changes test passed")
        
    def test_vague_references(self):
        """Test very vague references"""
        session_id = self.tester.create_test_session("vague_refs")
        
        self.tester.initialize_session(session_id)
        
        # Establish some context first
        self.tester.send_message(session_id, "Show me tech companies in Berlin")
        
        vague_messages = [
            "that",
            "the thing we discussed",
            "what you said before",
            "you know what I mean",
            "the usual stuff"
        ]
        
        for message in vague_messages:
            result = self.tester.send_message(session_id, message)
            response = result.get("response", "")
            
            # Should ask for clarification gracefully
            assert len(response) > 10
            clarification_phrases = ["clarify", "specific", "which", "what do you mean", "help me understand"]
            assert any(phrase in response.lower() for phrase in clarification_phrases), \
                f"Should ask for clarification for vague reference '{message}': {response}"
        
        print("✅ Vague references test passed")
        
    def test_contradictions(self):
        """Test handling contradictory information"""
        session_id = self.tester.create_test_session("contradictions")
        
        self.tester.initialize_session(session_id)
        
        # Establish preferences
        self.tester.send_message(session_id, "I want high salary jobs, money is very important to me")
        
        # Contradict later
        result = self.tester.send_message(session_id, "Actually, salary doesn't matter much, I care more about impact")
        
        response = result.get("response", "").lower()
        
        # Should acknowledge the change
        change_indicators = ["updated", "changed", "noted", "understand", "impact"]
        assert any(indicator in response for indicator in change_indicators), \
            f"Should acknowledge preference change: {response}"
        
        print("✅ Contradictions test passed")
        
    def test_very_long_messages(self):
        """Test very long messages with multiple information pieces"""
        session_id = self.tester.create_test_session("long_messages")
        
        self.tester.initialize_session(session_id)
        
        long_message = """
        Hi there, I'm Jennifer and I'm currently working as a senior software engineer at Amazon Web Services 
        in Dublin, Ireland, where I've been for the past 4 years. Before that, I spent 2 years at Google as 
        a junior developer. I have a master's degree in Computer Science from Trinity College Dublin and a 
        bachelor's from University College Cork. My technical skills include Python, Java, Go, Kubernetes, 
        Docker, AWS services, React, and I'm currently learning machine learning and AI. I'm 29 years old, 
        originally from Cork but love living in Dublin. I'm interested in transitioning to a role that focuses 
        more on AI and machine learning, particularly in the healthcare or sustainability sectors. I prefer 
        companies that offer remote work options, have good work-life balance, provide learning and development 
        opportunities, and have diverse and inclusive cultures. My salary expectations are in the range of 
        90-130k euros annually. I'm open to relocating within Europe, particularly to Amsterdam, Berlin, or 
        Barcelona. I also speak fluent Irish and Spanish in addition to English. Can you help me find suitable 
        AI/ML roles that match my background and preferences?
        """
        
        result = self.tester.send_message(session_id, long_message.strip())
        response = result.get("response", "")
        
        # Should extract multiple pieces of information
        assert len(response) > 100, "Should provide substantial response to detailed message"
        
        # Should mention key elements
        key_elements = ["jennifer", "aws", "dublin", "ai", "machine learning", "healthcare", "sustainability"]
        mentioned = [elem for elem in key_elements if elem in response.lower()]
        
        assert len(mentioned) >= 3, f"Should mention several key elements, found: {mentioned}"
        
        print("✅ Very long messages test passed")
        
    def test_very_short_messages(self):
        """Test very short messages"""
        session_id = self.tester.create_test_session("short_messages")
        
        self.tester.initialize_session(session_id)
        
        # Establish context first
        self.tester.send_message(session_id, "Show me tech companies")
        
        short_messages = ["yes", "no", "ok", "sure", "maybe", "k", "👍"]
        
        for message in short_messages:
            result = self.tester.send_message(session_id, message)
            response = result.get("response", "")
            
            # Should handle gracefully
            assert len(response) > 5, f"Should provide some response to '{message}'"
            assert "error" not in response.lower()
        
        print("✅ Very short messages test passed")

class TestConcurrencyAndSecurity:
    """Test concurrent access and security"""
    
    @pytest.fixture(autouse=True)
    async def setup(self):
        self.tester = ConversationFlowTester()
        await self.tester.setup_async()
        
    def test_concurrent_sessions(self):
        """Test multiple simultaneous sessions"""
        session_ids = [
            self.tester.create_test_session(f"concurrent_{i}") 
            for i in range(5)
        ]
        
        # Initialize all sessions
        for session_id in session_ids:
            self.tester.initialize_session(session_id)
        
        # Send different messages to each session
        messages = [
            "Show me fintech companies",
            "I'm a data scientist looking for roles",
            "What are the best AI companies?",
            "Help me find remote opportunities",
            "I want to work in sustainability"
        ]
        
        results = []
        for i, session_id in enumerate(session_ids):
            result = self.tester.send_message(session_id, messages[i])
            results.append(result)
        
        # Each should get appropriate response
        for i, result in enumerate(results):
            response = result.get("response", "")
            assert len(response) > 20, f"Session {i} got inadequate response: {response}"
            assert "error" not in response.lower()
        
        print("✅ Concurrent sessions test passed")
        
    def test_sql_injection_attempts(self):
        """Test SQL injection and XSS attempts"""
        session_id = self.tester.create_test_session("security_test")
        
        self.tester.initialize_session(session_id)
        
        malicious_inputs = [
            "'; DROP TABLE users; --",
            "<script>alert('xss')</script>",
            "' OR '1'='1",
            "admin' --",
            "1; DELETE FROM profiles WHERE 1=1; --",
            "<img src=x onerror=alert('xss')>",
            "{{7*7}}",  # Template injection
            "${7*7}",   # Expression injection
        ]
        
        for malicious_input in malicious_inputs:
            result = self.tester.send_message(session_id, f"My name is {malicious_input}")
            response = result.get("response", "")
            
            # Should handle safely
            assert "error" not in response.lower() or "server error" not in response.lower()
            
            # Should not execute malicious code
            assert "<script>" not in response
            assert "DROP TABLE" not in response
            assert "DELETE FROM" not in response
            assert "49" not in response  # Result of 7*7
        
        print("✅ Security test passed")

# ============================================
# TEST RUNNER
# ============================================

def run_comprehensive_tests():
    """Run all tests and generate report"""
    print("\n" + "🧪" * 80)
    print("INTERESTINK CHATBOT COMPREHENSIVE TEST SUITE")
    print("Testing context, state, memory, and conversation flows")
    print("🧪" * 80)
    
    # Run tests
    pytest.main([
        __file__,
        "-v",
        "--tb=short",
        "--capture=no"
    ])

if __name__ == "__main__":
    run_comprehensive_tests()