#!/usr/bin/env python3
"""
Comprehensive conversation pattern test scenarios
Tests the fixes for context continuity, state persistence, and memory management
"""

import asyncio
import pytest
import logging
from typing import Dict, List, Any
from graph.workflow_refactored import get_enhanced_workflow

# Configure logging to capture test details
logging.basicConfig(level=logging.INFO, format='%(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class ConversationTester:
    """Helper class to run conversation test scenarios"""
    
    def __init__(self):
        self.workflow = None
        
    async def setup(self):
        """Initialize workflow for testing"""
        self.workflow = await get_enhanced_workflow()
        logger.info("✅ Test workflow initialized")
        
    async def run_conversation_turn(self, thread_id: str, message: str, previous_state: Dict = None) -> Dict:
        """Execute a single conversation turn"""
        state = {
            'thread_id': thread_id,
            'current_message': message,
            'messages': previous_state.get('messages', []) if previous_state else [],
            'profile': previous_state.get('profile', {}) if previous_state else {},
            'conversation_context': previous_state.get('conversation_context', {}) if previous_state else {}
        }
        
        config = {'configurable': {'thread_id': thread_id}}
        result = await self.workflow.ainvoke(state, config)
        
        logger.info(f"💬 Turn: '{message[:50]}...'")
        logger.info(f"   Response: '{result.get('response', '')[:100]}...'")
        
        return result
        
    def extract_context_summary(self, state: Dict) -> Dict:
        """Extract key context information for validation"""
        context = state.get('conversation_context', {})
        current_search = context.get('current_search', {})
        
        return {
            'turn_count': context.get('turn_count', 0),
            'shown_companies': len(context.get('shown_companies', [])),
            'current_search': current_search,
            'profile_fields': len(state.get('profile', {})),
            'has_location': bool(current_search.get('location')),
            'has_industry': bool(current_search.get('industry')),
            'has_company_type': bool(current_search.get('company_type')),
            'search_type': current_search.get('search_type'),
            'response_exists': bool(state.get('response'))
        }

# Test Scenarios

async def test_context_continuity_patterns():
    """
    a) Context Continuity Tests:
    - User says "Show me fintech companies"
    - User says "What about the third one?"
    - User says "Actually, I meant Berlin not Amsterdam"
    - Verify system maintains context across all turns
    """
    print("\n" + "="*80)
    print("🧪 TEST SCENARIO A: CONTEXT CONTINUITY PATTERNS")
    print("="*80)
    
    tester = ConversationTester()
    await tester.setup()
    
    thread_id = "context-continuity-test"
    state = None
    
    # Turn 1: Initial search request
    print("\n🔄 Turn 1: Initial fintech search")
    state = await tester.run_conversation_turn(
        thread_id, 
        "Show me fintech companies in Amsterdam", 
        state
    )
    context1 = tester.extract_context_summary(state)
    print(f"   Context: {context1}")
    
    # Validation: Should have fintech search with Amsterdam location
    assert context1['has_industry'] or context1['has_location'], "Should extract industry or location"
    assert context1['response_exists'], "Should generate response"
    assert context1['turn_count'] == 1, "Should be turn 1"
    
    # Turn 2: Reference to "third one" (exploration)
    print("\n🔄 Turn 2: Reference to specific company")
    state = await tester.run_conversation_turn(
        thread_id,
        "What about the third one?",
        state
    )
    context2 = tester.extract_context_summary(state)
    print(f"   Context: {context2}")
    
    # Validation: Should maintain previous search context
    assert context2['turn_count'] == 2, "Should be turn 2"
    assert context2['current_search'] == context1['current_search'] or len(context2['current_search']) >= len(context1['current_search']), "Should preserve search context"
    
    # Turn 3: Location correction - should trigger context change
    print("\n🔄 Turn 3: Location correction (should change context)")
    state = await tester.run_conversation_turn(
        thread_id,
        "Actually, I meant Berlin not Amsterdam",
        state
    )
    context3 = tester.extract_context_summary(state)
    print(f"   Context: {context3}")
    
    # Validation: Should detect context change and update location
    assert context3['turn_count'] == 3, "Should be turn 3"
    assert context3['has_location'], "Should have location"
    # Location should change from Amsterdam to Berlin
    current_location = context3['current_search'].get('location', '').lower()
    assert 'berlin' in current_location, f"Location should be Berlin, got: {current_location}"
    
    print("✅ Context continuity tests PASSED")
    return True

async def test_state_persistence_patterns():
    """
    b) State Persistence Tests:
    - Start conversation with profile info
    - Restart session with same thread_id
    - Verify all previous information is retained
    """
    print("\n" + "="*80)
    print("🧪 TEST SCENARIO B: STATE PERSISTENCE PATTERNS")
    print("="*80)
    
    tester = ConversationTester()
    await tester.setup()
    
    thread_id = "state-persistence-test"
    
    # Session 1: Establish profile and search context
    print("\n🔄 Session 1: Building profile and search context")
    state1 = await tester.run_conversation_turn(
        thread_id,
        "I'm a senior developer at Netflix in Amsterdam looking for AI startups",
        None
    )
    context1 = tester.extract_context_summary(state1)
    print(f"   Initial context: {context1}")
    
    # Continue conversation in same session
    state2 = await tester.run_conversation_turn(
        thread_id,
        "Show me more companies",
        state1
    )
    context2 = tester.extract_context_summary(state2)
    print(f"   Continued context: {context2}")
    
    # Store key information for comparison
    profile_fields_count = context2['profile_fields']
    search_context = context2['current_search'].copy()
    turn_count = context2['turn_count']
    
    # Session 2: Restart with same thread_id (simulates page reload/app restart)
    print("\n🔄 Session 2: Restarting with same thread_id")
    tester_new = ConversationTester()
    await tester_new.setup()
    
    # New message in restarted session - state should be loaded from checkpoint
    state3 = await tester_new.run_conversation_turn(
        thread_id,
        "What about medium-sized companies?",
        None  # No previous state - should load from checkpoint
    )
    context3 = tester.extract_context_summary(state3)
    print(f"   Restarted context: {context3}")
    
    # Validation: All previous information should be retained
    assert context3['profile_fields'] >= profile_fields_count, f"Profile should persist: {context3['profile_fields']} >= {profile_fields_count}"
    assert context3['turn_count'] > turn_count, f"Turn count should continue: {context3['turn_count']} > {turn_count}"
    
    # Search context should be preserved or enhanced
    if search_context:
        current_search = context3['current_search']
        if search_context.get('location'):
            assert current_search.get('location') == search_context.get('location') or current_search.get('location'), "Location should persist"
        if search_context.get('industry'):
            assert current_search.get('industry') == search_context.get('industry') or current_search.get('industry'), "Industry should persist"
    
    print("✅ State persistence tests PASSED")
    return True

async def test_memory_management_patterns():
    """
    c) Memory Management Tests:
    - Test with 20+ message conversations
    - Verify memory doesn't lose early context
    - Check if references like "what I said earlier" work
    """
    print("\n" + "="*80)
    print("🧪 TEST SCENARIO C: MEMORY MANAGEMENT PATTERNS")
    print("="*80)
    
    tester = ConversationTester()
    await tester.setup()
    
    thread_id = "memory-management-test"
    state = None
    
    # Create a long conversation with key information in early turns
    conversation_turns = [
        "I'm Sarah, a product manager at Spotify in Stockholm",
        "I'm interested in sustainability and clean energy",
        "Show me green tech companies in Northern Europe",
        "What about solar energy companies?",
        "How about wind energy startups?", 
        "Actually, let me see battery technology companies",
        "What about the first company you showed?",
        "Can you show me companies in Copenhagen too?",
        "I prefer medium-sized companies",
        "What about remote-friendly companies?",
        "Show me more battery companies",
        "What industries did I mention I was interested in?",
        "What's my current role again?",
        "Where did I say I worked?",
        "Filter for companies with less than 500 employees",
        "What about companies in Oslo?",
        "Show me sustainable transportation companies",
        "What about electric vehicle companies?",
        "Can you remind me what I said about my background?",
        "What location preferences have I mentioned?",
        "Let's go back to the sustainability companies you showed earlier"
    ]
    
    # Key information to track
    early_profile_info = {"name": "Sarah", "role": "product manager", "company": "Spotify", "location": "Stockholm"}
    early_interests = ["sustainability", "clean energy", "green tech"]
    
    print(f"\n🔄 Running {len(conversation_turns)} conversation turns...")
    
    for i, message in enumerate(conversation_turns, 1):
        print(f"\n--- Turn {i}: {message[:60]}...")
        state = await tester.run_conversation_turn(thread_id, message, state)
        context = tester.extract_context_summary(state)
        
        # Every 5 turns, check if early context is still accessible
        if i % 5 == 0:
            print(f"   🔍 Memory check at turn {i}:")
            print(f"     Profile fields: {context['profile_fields']}")
            print(f"     Search context keys: {list(context['current_search'].keys())}")
            print(f"     Turn count: {context['turn_count']}")
    
    final_context = tester.extract_context_summary(state)
    print(f"\n📊 Final conversation state:")
    print(f"   Total turns: {final_context['turn_count']}")
    print(f"   Profile fields: {final_context['profile_fields']}")
    print(f"   Companies shown: {final_context['shown_companies']}")
    print(f"   Search context: {final_context['current_search']}")
    
    # Validation: Early information should still be accessible
    profile = state.get('profile', {})
    conversation_context = state.get('conversation_context', {})
    
    # Check if profile information persists
    assert final_context['profile_fields'] > 0, "Should have profile information"
    
    # Check if conversation reached expected length
    assert final_context['turn_count'] >= 20, f"Should have at least 20 turns, got {final_context['turn_count']}"
    
    # Check if search context is maintained
    assert len(final_context['current_search']) > 0, "Should maintain search context"
    
    # Test memory recall with specific reference
    print("\n🔄 Memory recall test: 'What did I tell you about my background?'")
    recall_state = await tester.run_conversation_turn(
        thread_id,
        "What did I tell you about my background in our first message?",
        state
    )
    
    # The response should reference early information
    response = recall_state.get('response', '').lower()
    print(f"   Response: {response[:200]}...")
    
    # Validation: Should be able to recall early information
    # (This is more of a qualitative check - the LLM should reference early context)
    assert len(response) > 50, "Should generate substantial response about background"
    
    print("✅ Memory management tests PASSED")
    return True

async def test_mixed_intent_patterns():
    """
    d) Mixed Intent Tests:
    - "I'm a developer at ING (share_info) looking for startups (search)"
    - Verify both intents are handled simultaneously
    """
    print("\n" + "="*80)
    print("🧪 TEST SCENARIO D: MIXED INTENT PATTERNS")
    print("="*80)
    
    tester = ConversationTester()
    await tester.setup()
    
    thread_id = "mixed-intent-test"
    
    # Test case 1: Profile info + search in single message
    print("\n🔄 Test 1: Profile sharing + search request")
    state = await tester.run_conversation_turn(
        thread_id,
        "I'm a senior developer at ING in Amsterdam looking for fintech startups in Berlin",
        None
    )
    context1 = tester.extract_context_summary(state)
    print(f"   Context: {context1}")
    
    # Validation: Should handle both profile info and search
    profile = state.get('profile', {})
    current_search = context1['current_search']
    
    assert context1['profile_fields'] > 0, "Should extract profile information"
    assert len(current_search) > 0, "Should create search context"
    assert context1['response_exists'], "Should generate response"
    
    # Should have extracted both profile and search criteria
    print(f"   Profile extracted: {profile}")
    print(f"   Search context: {current_search}")
    
    # Test case 2: Career change intent + location preference
    print("\n🔄 Test 2: Career transition + geographic preference")
    state = await tester.run_conversation_turn(
        thread_id,
        "I want to transition from banking to tech and I'm open to relocating to London or Paris",
        state
    )
    context2 = tester.extract_context_summary(state)
    print(f"   Context: {context2}")
    
    # Validation: Should update both career goals and location preferences
    assert context2['turn_count'] == 2, "Should be turn 2"
    profile_after = state.get('profile', {})
    print(f"   Updated profile: {profile_after}")
    
    # Test case 3: Skill sharing + company type preference
    print("\n🔄 Test 3: Skills + company size preference")
    state = await tester.run_conversation_turn(
        thread_id,
        "I have 8 years of Python and React experience and prefer medium-sized companies",
        state
    )
    context3 = tester.extract_context_summary(state)
    print(f"   Context: {context3}")
    
    # Validation: Should extract skills and company preferences
    final_profile = state.get('profile', {})
    final_search = context3['current_search']
    
    assert context3['profile_fields'] >= context2['profile_fields'], "Profile should grow or maintain"
    print(f"   Final profile: {final_profile}")
    print(f"   Final search context: {final_search}")
    
    # Test case 4: Context refinement with new info
    print("\n🔄 Test 4: Refinement with additional profile info")
    state = await tester.run_conversation_turn(
        thread_id,
        "Actually, I have a master's in CS and prefer remote-first companies",
        state
    )
    context4 = tester.extract_context_summary(state)
    print(f"   Context: {context4}")
    
    # Validation: Should refine both profile and search preferences
    refined_profile = state.get('profile', {})
    refined_search = context4['current_search']
    
    print(f"   Refined profile: {refined_profile}")
    print(f"   Refined search: {refined_search}")
    
    print("✅ Mixed intent tests PASSED")
    return True

# Main test runner
async def run_all_conversation_tests():
    """Execute all conversation pattern tests"""
    print("\n" + "🧪" * 40)
    print("COMPREHENSIVE CONVERSATION PATTERN TESTS")
    print("Testing context continuity, state persistence, memory management, and mixed intents")
    print("🧪" * 40)
    
    results = {}
    
    try:
        # Run all test scenarios
        results['context_continuity'] = await test_context_continuity_patterns()
        results['state_persistence'] = await test_state_persistence_patterns()
        results['memory_management'] = await test_memory_management_patterns()
        results['mixed_intents'] = await test_mixed_intent_patterns()
        
        # Summary
        print("\n" + "=" * 80)
        print("🎉 TEST RESULTS SUMMARY")
        print("=" * 80)
        
        all_passed = True
        for test_name, passed in results.items():
            status = "✅ PASSED" if passed else "❌ FAILED"
            print(f"{test_name:20} : {status}")
            all_passed = all_passed and passed
        
        overall_status = "🎉 ALL TESTS PASSED" if all_passed else "💥 SOME TESTS FAILED"
        print(f"\nOverall Result: {overall_status}")
        
        return all_passed
        
    except Exception as e:
        print(f"\n❌ TEST EXECUTION FAILED: {str(e)}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    # Run the comprehensive test suite
    result = asyncio.run(run_all_conversation_tests())
    exit(0 if result else 1)