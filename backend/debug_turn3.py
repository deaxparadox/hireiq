#!/usr/bin/env python3

import asyncio
from graph.state import ConversationState
from graph.nodes.extraction import extract_with_gemini

async def debug_turn3():
    """Debug what Turn 3 should extract vs what it actually extracts"""

    print("=== DEBUG TURN 3 ISSUE ===")

    # Test 1: What does Turn 3 extract WITHOUT continuation context?
    print("\n1. Turn 3 WITHOUT continuation context:")
    state_no_context = ConversationState(
        thread_id="debug-no-context",
        current_message="Just in Amsterdam",
        conversation_context={},
        profile={}
    )
    result_no_context = await extract_with_gemini(state_no_context)
    print(f"No context result: {result_no_context['extracted_fields']}")

    # Test 2: What does Turn 3 extract WITH continuation context?
    print("\n2. Turn 3 WITH continuation context:")
    context_with_search = {
        "current_search": {
            "target_industry": "Financial Technology",
            "target_role": "Data Scientist",  # Use target_role to match preserve_context
            "intent": "search_companies"
        },
        "last_extraction": {
            "target_industry": "Financial Technology",
            "current_role": "Data Scientist"
        }
    }

    state_with_context = ConversationState(
        thread_id="debug-with-context",
        current_message="Just in Amsterdam",
        conversation_context=context_with_search,
        profile={}
    )
    result_with_context = await extract_with_gemini(state_with_context)
    print(f"With context result: {result_with_context['extracted_fields']}")

    print("\n3. Expected behavior:")
    print("Should preserve target_industry + current_role from context and add location")
    print("Expected: {'target_industry': 'Financial Technology', 'current_role': 'Data Scientist', 'location': 'Amsterdam'}")

if __name__ == "__main__":
    asyncio.run(debug_turn3())