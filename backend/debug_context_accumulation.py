#!/usr/bin/env python3

"""
Debug Context Accumulation Bug - 4-Turn Scenario
Reproduces the exact user issue: Industrial Design → Technology after 4 turns
"""

import asyncio
from graph.state import ConversationState
from graph.nodes.extraction import extract_with_gemini

async def test_context_accumulation_bug():
    """Test the exact 4-turn scenario that's failing"""

    print("🐛 DEBUGGING CONTEXT ACCUMULATION BUG")
    print("=" * 60)

    # Turn 1: Initial search
    print("\n🔸 TURN 1: 'I am an industrial designer with product design focus. Show me companies that do product design'")
    state1 = ConversationState(
        thread_id="debug-accumulation",
        current_message="I am an industrial designer with product design focus. Show me companies that do product design",
        conversation_context={},
        profile={}
    )
    result1 = await extract_with_gemini(state1)

    print(f"   Turn 1 extracted: {result1['extracted_fields']}")
    print(f"   Expected industry: Industrial Design")
    print(f"   Actual industry: {result1['extracted_fields'].get('target_industry', 'NONE')}")

    # Turn 2: "Show me more"
    print("\n🔸 TURN 2: 'Show me more'")
    context_turn2 = {
        "current_search": {
            "target_industry": "Industrial Design",
            "intent": "search_companies"
        },
        "last_extraction": result1["extracted_fields"]
    }

    state2 = ConversationState(
        thread_id="debug-accumulation",
        current_message="Show me more",
        conversation_context=context_turn2,
        profile=result1["profile"]
    )
    result2 = await extract_with_gemini(state2)

    print(f"   Turn 2 extracted: {result2['extracted_fields']}")
    print(f"   Industry preserved: {result2['extracted_fields'].get('target_industry', 'NONE')}")

    # Turn 3: "in netherlands maybe"
    print("\n🔸 TURN 3: 'in netherlands maybe'")
    context_turn3 = {
        "current_search": {
            "target_industry": "Industrial Design",
            "intent": "search_companies"
        },
        "last_extraction": result2["extracted_fields"]
    }

    state3 = ConversationState(
        thread_id="debug-accumulation",
        current_message="in netherlands maybe",
        conversation_context=context_turn3,
        profile=result2["profile"]
    )
    result3 = await extract_with_gemini(state3)

    print(f"   Turn 3 extracted: {result3['extracted_fields']}")
    print(f"   Industry preserved: {result3['extracted_fields'].get('target_industry', 'NONE')}")
    print(f"   Location added: {result3['extracted_fields'].get('location', 'NONE')}")

    # Turn 4: "mid size 100-500 employees maybe" - THE FAILING TURN
    print("\n🔸 TURN 4: 'mid size 100-500 employees maybe' (THE FAILING TURN)")
    context_turn4 = {
        "current_search": {
            "target_industry": "Industrial Design",
            "location": "Netherlands",
            "intent": "search_companies"
        },
        "last_extraction": result3["extracted_fields"]
    }

    state4 = ConversationState(
        thread_id="debug-accumulation",
        current_message="mid size 100-500 employees maybe",
        conversation_context=context_turn4,
        profile=result3["profile"]
    )
    result4 = await extract_with_gemini(state4)

    print(f"   Turn 4 extracted: {result4['extracted_fields']}")
    print(f"   🔥 BUG CHECK:")
    print(f"      Expected industry: Industrial Design")
    print(f"      Actual industry: {result4['extracted_fields'].get('target_industry', 'NONE')}")
    print(f"      Location preserved: {result4['extracted_fields'].get('location', 'NONE')}")
    print(f"      Size added: {result4['extracted_fields'].get('target_company_type', 'NONE')}")

    # Debug the context flow
    print(f"\n🔍 DEBUG INFO:")
    print(f"   Turn 4 conversation_context: {context_turn4}")
    if 'extraction_metadata' in result4:
        metadata = result4['extraction_metadata']
        if 'continuation_metadata' in metadata:
            continuation_metadata = metadata['continuation_metadata']
            print(f"   Continuation detected: {continuation_metadata.get('is_continuation', False)}")
            print(f"   Preserve context: {continuation_metadata.get('preserve_context', [])}")
        else:
            print(f"   ❌ No continuation_metadata found!")

    # Final assessment
    expected_industry = "Industrial Design"
    actual_industry = result4['extracted_fields'].get('target_industry', 'NONE')

    if actual_industry == expected_industry:
        print(f"\n✅ CONTEXT ACCUMULATION: WORKING")
    else:
        print(f"\n❌ CONTEXT ACCUMULATION: BROKEN")
        print(f"   Expected: {expected_industry}")
        print(f"   Got: {actual_industry}")
        print(f"   🚨 THIS IS THE BUG WE NEED TO FIX!")

if __name__ == "__main__":
    asyncio.run(test_context_accumulation_bug())