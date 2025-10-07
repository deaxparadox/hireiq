#!/usr/bin/env python3

import asyncio
from graph.state import ConversationState
from graph.workflow_refactored import get_enhanced_workflow
import json

async def test_full_workflow():
    """Test complete workflow: extraction → normalization → context → search → response"""

    print("="*80)
    print("COMPREHENSIVE END-TO-END WORKFLOW TEST")
    print("="*80)

    workflow = await get_enhanced_workflow()

    # Configuration for checkpointer
    config = {"configurable": {"thread_id": "e2e-test-1"}}

    # Test 1: Single-turn with normalization
    print("\n📝 TEST 1: Single Turn - Extraction + Normalization + Search")
    state1 = ConversationState(
        thread_id="e2e-test-1",
        current_message="I'm a data scientist with 5 years experience looking for fintech startups in Amsterdam",
        conversation_context={},
        profile={},
        messages=[]
    )

    result1 = await workflow.ainvoke(state1, config)

    print(f"✅ Extracted: {result1.get('extracted_fields', {})}")
    print(f"✅ Normalized: {result1.get('normalized_fields', {})}")
    print(f"✅ Profile Updated: {result1.get('profile', {})}")
    print(f"✅ Current Search: {result1.get('conversation_context', {}).get('current_search', {})}")
    print(f"✅ Companies Found: {len(result1.get('query_results', {}).get('companies', []))}")
    print(f"✅ Response: {result1.get('response', '')[:200]}...")

    # Verify Test 1
    assert result1.get('extracted_fields', {}).get('current_role') == 'Data Scientist'
    assert result1.get('normalized_fields', {}).get('years_experience') == '5'
    assert 'Financial Technology' in str(result1.get('conversation_context', {}).get('current_search', {}))
    print("✅ TEST 1 PASSED\n")

    # Test 2: Multi-turn continuation (context accumulation)
    print("📝 TEST 2: Multi-Turn - Context Accumulation")
    state2 = ConversationState(
        thread_id="e2e-test-1",
        current_message="What about ones hiring engineers?",
        conversation_context=result1.get('conversation_context', {}),
        profile=result1.get('profile', {}),
        messages=result1.get('messages', [])
    )

    result2 = await workflow.ainvoke(state2, config)

    current_search_2 = result2.get('conversation_context', {}).get('current_search', {})
    print(f"✅ Current Search: {current_search_2}")
    print(f"✅ Companies Found: {len(result2.get('query_results', {}).get('companies', []))}")
    print(f"✅ Response: {result2.get('response', '')[:200]}...")

    # Verify Test 2 - context accumulation
    assert 'Financial Technology' in str(current_search_2) or 'fintech' in str(current_search_2).lower()
    assert 'Amsterdam' in str(current_search_2) or 'amsterdam' in str(current_search_2).lower()
    print("✅ TEST 2 PASSED - Context Preserved\n")

    # Test 3: Further refinement (3rd turn)
    print("📝 TEST 3: Third Turn - Additional Context")
    state3 = ConversationState(
        thread_id="e2e-test-1",
        current_message="Mid-sized 100-500 employees",
        conversation_context=result2.get('conversation_context', {}),
        profile=result2.get('profile', {}),
        messages=result2.get('messages', [])
    )

    result3 = await workflow.ainvoke(state3, config)

    current_search_3 = result3.get('conversation_context', {}).get('current_search', {})
    print(f"✅ Current Search: {current_search_3}")
    print(f"✅ Companies Found: {len(result3.get('query_results', {}).get('companies', []))}")
    print(f"✅ Response: {result3.get('response', '')[:200]}...")

    # Verify Test 3 - all context accumulated
    search_str = str(current_search_3).lower()
    has_industry = 'financial' in search_str or 'fintech' in search_str
    has_location = 'amsterdam' in search_str
    has_size = 'mid' in search_str or '100' in search_str

    print(f"\n🔍 Final Context Check:")
    print(f"   Industry preserved: {has_industry}")
    print(f"   Location preserved: {has_location}")
    print(f"   Size added: {has_size}")

    assert has_industry, "Industry should be preserved"
    assert has_location, "Location should be preserved"
    assert has_size, "Size should be added"
    print("✅ TEST 3 PASSED - Full Context Accumulation\n")

    # Test 4: Profile persistence
    print("📝 TEST 4: Profile Persistence")
    final_profile = result3.get('profile', {})
    print(f"✅ Profile: {json.dumps(final_profile, indent=2)}")
    assert final_profile.get('current_role') == 'Data Scientist'
    assert final_profile.get('years_experience') == '5'
    print("✅ TEST 4 PASSED\n")

    print("="*80)
    print("🎉 ALL TESTS PASSED - Full Workflow Working!")
    print("="*80)

if __name__ == "__main__":
    asyncio.run(test_full_workflow())