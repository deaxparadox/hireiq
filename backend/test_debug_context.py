#!/usr/bin/env python3

"""
Debug Context Passing: Just 2 turns to see debugging output
"""

import asyncio
from graph.state import ConversationState
from graph.workflow_refactored import get_enhanced_workflow
import logging

# Show ERROR level to see our debugging logs
logging.basicConfig(level=logging.ERROR, format='%(asctime)s - %(levelname)s - %(message)s')

async def debug_context_passing():
    print("🔬 DEBUG: Context Passing Between Turns")
    print("=" * 50)

    workflow = await get_enhanced_workflow()
    thread_id = "debug-context"
    config = {"configurable": {"thread_id": thread_id}}

    # Turn 1
    print("\n🔸 TURN 1: 'Industrial design companies'")
    state1 = ConversationState(
        thread_id=thread_id,
        current_message="Industrial design companies",
        conversation_context={},
        profile={}
    )

    result1 = await workflow.ainvoke(state1, config)
    context1 = result1.get('conversation_context', {})
    search1 = context1.get('current_search', {})

    print(f"   Result: {search1}")
    print(f"   Context keys: {list(context1.keys())}")

    # Turn 2 - Pass the context from Turn 1
    print("\n🔸 TURN 2: 'In Netherlands' (with context from Turn 1)")
    state2 = ConversationState(
        thread_id=thread_id,
        current_message="In Netherlands",
        conversation_context=result1.get('conversation_context', {}),  # Pass context
        profile=result1.get('profile', {})
    )

    print(f"   Passing context keys: {list(state2.get('conversation_context', {}).keys())}")
    print(f"   Passing current_search: {state2.get('conversation_context', {}).get('current_search', 'NONE')}")

    result2 = await workflow.ainvoke(state2, config)
    context2 = result2.get('conversation_context', {})
    search2 = context2.get('current_search', {})

    print(f"   Result: {search2}")

    # Check if context accumulated
    has_industry = 'industry' in search2 or 'target_industry' in search2
    has_location = 'location' in search2

    print(f"\n🎯 ACCUMULATION CHECK:")
    print(f"   Industry preserved: {has_industry}")
    print(f"   Location added: {has_location}")
    print(f"   Success: {has_industry and has_location}")

if __name__ == "__main__":
    asyncio.run(debug_context_passing())