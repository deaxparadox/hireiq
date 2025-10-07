#!/usr/bin/env python3

"""
Minimal Test: Just run Turn 2 to see where context gets reset
"""

import asyncio
from graph.state import ConversationState
from graph.workflow_refactored import get_enhanced_workflow
import logging
import sys

# Only show ERROR level (our diagnostic logs)
logging.basicConfig(
    level=logging.ERROR,
    format='%(message)s',
    stream=sys.stdout
)

async def minimal_test():
    print("Starting Turn 2 test...")

    workflow = await get_enhanced_workflow()
    thread_id = "minimal-test"
    config = {"configurable": {"thread_id": thread_id}}

    # Simulate Turn 2 with existing context
    state = ConversationState(
        thread_id=thread_id,
        current_message="In Netherlands",
        conversation_context={
            "current_search": {"industry": "Industrial Design"},
            "turn_count": 1
        },
        profile={},
        extracted_fields={"location": "Netherlands"},
        normalized_fields={"location": "Netherlands"}
    )

    try:
        print("Invoking workflow for Turn 2...")
        result = await workflow.ainvoke(state, config)
        print("Workflow completed.")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    asyncio.run(minimal_test())