#!/usr/bin/env python3

"""
Comprehensive Multi-Turn Flow Tests
Tests the complete conversation flow to verify context preservation works correctly.
"""

import pytest
from graph.state import ConversationState
from graph.components.extraction import extract_with_gemini

@pytest.mark.asyncio
async def test_complete_three_turn_conversation():
    """Test complete 3-turn conversation flow with proper context preservation"""

    print("\n" + "="*80)
    print("TESTING COMPLETE 3-TURN CONVERSATION FLOW")
    print("="*80)

    # ========================================================================================
    # TURN 1: "Show me fintech companies"
    # Expected: target_industry: "Financial Technology", no continuation
    # ========================================================================================
    print("\n🔸 TURN 1: Initial search")
    state1 = ConversationState(
        thread_id="test-full-flow",
        current_message="Show me fintech companies",
        conversation_context={},
        profile={}
    )
    result1 = await extract_with_gemini(state1)

    print(f"Turn 1 extracted fields: {result1['extracted_fields']}")

    # Assertions for Turn 1
    assert result1["extracted_fields"].get("target_industry") == "Financial Technology", \
        "Turn 1: Should extract fintech as Financial Technology"

    # No continuation expected in Turn 1
    print("✅ Turn 1: Industry extracted correctly")

    # ========================================================================================
    # TURN 2: "What about ones hiring data scientists?"
    # Expected: PRESERVE target_industry + ADD target_role + continuation detected
    # ========================================================================================
    print("\n🔸 TURN 2: Role addition continuation")

    # Simulate context_memory behavior: merge Turn 1 results into conversation context
    conversation_context_turn2 = {
        "current_search": {
            "target_industry": "Financial Technology",
            "intent": "search_companies"
        },
        "last_extraction": result1["extracted_fields"]
    }

    state2 = ConversationState(
        thread_id="test-full-flow",
        current_message="What about ones hiring data scientists?",
        conversation_context=conversation_context_turn2,
        profile=result1["profile"]
    )
    result2 = await extract_with_gemini(state2)

    print(f"Turn 2 extracted fields: {result2['extracted_fields']}")

    # Assertions for Turn 2
    assert result2["extracted_fields"].get("target_industry") == "Financial Technology", \
        "Turn 2: Should PRESERVE target_industry from Turn 1"
    assert result2["extracted_fields"].get("current_role") == "Data Scientist", \
        "Turn 2: Should ADD current_role from continuation"

    print("✅ Turn 2: Industry preserved + Role added correctly")

    # ========================================================================================
    # TURN 3: "Just in Amsterdam"
    # Expected: PRESERVE target_industry + target_role + ADD location
    # ========================================================================================
    print("\n🔸 TURN 3: Location refinement continuation")

    # Simulate context_memory behavior: merge Turn 2 results into conversation context
    conversation_context_turn3 = {
        "current_search": {
            "target_industry": "Financial Technology",
            "target_role": "Data Scientist",  # Use target_role to match preserve_context field names
            "intent": "search_companies"
        },
        "last_extraction": result2["extracted_fields"]
    }

    state3 = ConversationState(
        thread_id="test-full-flow",
        current_message="Just in Amsterdam",
        conversation_context=conversation_context_turn3,
        profile=result2["profile"]
    )
    result3 = await extract_with_gemini(state3)

    print(f"Turn 3 extracted fields: {result3['extracted_fields']}")

    # Assertions for Turn 3
    assert result3["extracted_fields"].get("target_industry") == "Financial Technology", \
        "Turn 3: Should PRESERVE target_industry from Turn 1"
    assert result3["extracted_fields"].get("current_role") == "Data Scientist", \
        "Turn 3: Should PRESERVE current_role from Turn 2"
    assert result3["extracted_fields"].get("location") == "Amsterdam", \
        "Turn 3: Should ADD location from continuation"

    print("✅ Turn 3: Industry + Role preserved + Location added correctly")

    # ========================================================================================
    # FINAL VERIFICATION
    # ========================================================================================
    print("\n🎉 COMPLETE CONVERSATION FLOW VERIFICATION:")
    print(f"Final state contains:")
    print(f"  - Industry: {result3['extracted_fields'].get('target_industry')} (from Turn 1)")
    print(f"  - Role: {result3['extracted_fields'].get('current_role')} (from Turn 2)")
    print(f"  - Location: {result3['extracted_fields'].get('location')} (from Turn 3)")

    # Verify complete accumulated context
    final_fields = result3["extracted_fields"]
    expected_context = {
        "target_industry": "Financial Technology",
        "current_role": "Data Scientist",
        "location": "Amsterdam"
    }

    for field, expected_value in expected_context.items():
        actual_value = final_fields.get(field)
        assert actual_value == expected_value, \
            f"Final context missing {field}: expected '{expected_value}', got '{actual_value}'"

    print("✅ SUCCESS: Complete 3-turn conversation flow preserved all context correctly!")
    print("🚀 Multi-turn continuation bug is FULLY RESOLVED!")

@pytest.mark.asyncio
async def test_industry_switch_clears_context():
    """Test that explicit industry switch doesn't preserve old industry"""

    print("\n" + "="*80)
    print("TESTING INDUSTRY SWITCH SCENARIO")
    print("="*80)

    # Turn 1: Initial fintech search
    state1 = ConversationState(
        thread_id="test-industry-switch",
        current_message="Show me fintech companies",
        conversation_context={},
        profile={}
    )
    result1 = await extract_with_gemini(state1)

    # Turn 2: Explicit switch to healthcare
    conversation_context_switch = {
        "current_search": {
            "target_industry": "Financial Technology",
            "intent": "search_companies"
        },
        "last_extraction": result1["extracted_fields"]
    }

    state2 = ConversationState(
        thread_id="test-industry-switch",
        current_message="What about healthcare companies?",
        conversation_context=conversation_context_switch,
        profile=result1["profile"]
    )
    result2 = await extract_with_gemini(state2)

    print(f"Industry switch result: {result2['extracted_fields']}")

    # Should switch to healthcare, not preserve fintech
    assert result2["extracted_fields"].get("target_industry") == "Healthcare", \
        "Industry switch should change to Healthcare"

    # Should not contain old industry
    assert "Financial Technology" not in str(result2["extracted_fields"]), \
        "Old industry should not persist after explicit switch"

    print("✅ Industry switch works correctly - old context cleared")

if __name__ == "__main__":
    import asyncio

    async def run_tests():
        await test_complete_three_turn_conversation()
        await test_industry_switch_clears_context()

    asyncio.run(run_tests())