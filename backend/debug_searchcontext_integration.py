#!/usr/bin/env python3
"""Debug script to trace SearchContext through the workflow"""

import asyncio
import sys
from graph.workflow_refactored import get_enhanced_workflow
from graph.state import ConversationState
from core.search_context import get_search_context

async def debug_workflow():
    """Run a simple workflow and check SearchContext at each step"""

    print("\n" + "="*60)
    print("SEARCHCONTEXT INTEGRATION DEBUG")
    print("="*60 + "\n")

    # Get workflow (it's async)
    workflow = await get_enhanced_workflow()

    # Create initial state
    initial_state = ConversationState(
        current_message="Show me fintech companies in Amsterdam",
        thread_id="debug-test",
        user_id=None,
        is_authenticated=False,
        turn_count=0,
        timestamp="2024-12-02T00:00:00",
    )

    print(f"Initial message: {initial_state['current_message']}")
    print(f"Thread ID: {initial_state['thread_id']}\n")

    # Track SearchContext through workflow
    config = {"configurable": {"thread_id": "debug-test"}}

    print("Executing workflow...\n")

    step_count = 0
    async for event in workflow.astream(initial_state, config):
        step_count += 1

        # Get node name
        node_name = list(event.keys())[0] if event else "unknown"
        node_state = event.get(node_name, {})

        print(f"Step {step_count}: {node_name}")

        # Check SearchContext after each node
        if "search_context" in node_state:
            search_ctx = node_state["search_context"]
            print(f"  ✅ state['search_context'] exists: {search_ctx}")
        else:
            print(f"  ❌ state['search_context'] NOT FOUND")

        # Check conversation_context.current_search
        conv_ctx = node_state.get("conversation_context", {})
        current_search = conv_ctx.get("current_search")

        if current_search:
            print(f"  ✅ current_search exists: {current_search}")
        else:
            print(f"  ❌ current_search = {current_search}")

        # Check normalized_fields
        normalized = node_state.get("normalized_fields", {})
        if normalized:
            print(f"  📋 normalized_fields: industry={normalized.get('target_industry')}, location={normalized.get('location')}")

        print()

    print("\n" + "="*60)
    print("WORKFLOW COMPLETE")
    print("="*60 + "\n")

    # Get final state
    final_state = await workflow.aget_state(config)
    final_values = final_state.values

    print("FINAL STATE ANALYSIS:")
    print("-" * 60)

    # Check search_context
    if "search_context" in final_values:
        search_ctx = final_values["search_context"]
        print(f"✅ final_state['search_context']: {search_ctx}")

        # Try using get_search_context
        ctx = get_search_context(final_values)
        print(f"✅ get_search_context() result: {ctx}")
    else:
        print("❌ search_context NOT in final state")

    # Check current_search
    conv_ctx = final_values.get("conversation_context", {})
    current_search = conv_ctx.get("current_search")

    if current_search:
        print(f"✅ current_search: {current_search}")
    else:
        print(f"❌ current_search = {current_search}")
        print(f"   conversation_context keys: {list(conv_ctx.keys())}")

    # Check normalized_fields
    normalized = final_values.get("normalized_fields", {})
    print(f"📋 normalized_fields: {normalized}")

    # Check extracted_fields
    extracted = final_values.get("extracted_fields", {})
    print(f"📋 extracted_fields: {extracted}")

    print("\n" + "="*60)

if __name__ == "__main__":
    asyncio.run(debug_workflow())
