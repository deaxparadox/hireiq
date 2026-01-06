# backend/tests/test_continuation_context.py

import pytest
from graph.state import ConversationState
from graph.components.extraction import extract_with_gemini

async def run_turn(message, prev_context=None):
    """Helper to run a single turn"""
    state = ConversationState(
        thread_id="test-continuation",
        current_message=message,
        conversation_context=prev_context or {},
        profile={}
    )
    return await extract_with_gemini(state)

@pytest.mark.asyncio
async def test_role_addition_preserves_industry():
    """Test the core bug: role addition should preserve industry"""

    # Turn 1
    state1 = ConversationState(
        thread_id="test-role-addition",
        current_message="Show me fintech companies",
        conversation_context={},
        profile={}
    )
    result1 = await extract_with_gemini(state1)

    assert result1["extracted_fields"].get("target_industry") == "Financial Technology"

    # Simulate what context_memory would do: merge extracted fields into conversation context
    conversation_context_with_search = {
        "current_search": {
            "target_industry": "Financial Technology",
            "intent": "search_companies"
        },
        "last_extraction": result1["extracted_fields"]
    }

    # Turn 2 - continuation query
    state2 = ConversationState(
        thread_id="test-role-addition",
        current_message="What about ones hiring data scientists?",
        conversation_context=conversation_context_with_search,
        profile=result1["profile"]
    )
    result2 = await extract_with_gemini(state2)

    # CRITICAL ASSERTIONS
    print(f"Turn 2 extracted fields: {result2['extracted_fields']}")
    print(f"Turn 2 ALL keys: {list(result2.keys())}")
    print(f"Turn 2 extraction_metadata: {result2.get('extraction_metadata', 'NOT_FOUND')}")
    if 'extraction_metadata' in result2:
        print(f"Turn 2 extraction_metadata keys: {list(result2['extraction_metadata'].keys())}")
        print(f"Turn 2 continuation metadata: {result2['extraction_metadata'].get('continuation_metadata', 'NOT_FOUND')}")

    # CORE FUNCTIONALITY TESTS - The actual bug fix
    assert result2["extracted_fields"].get("target_industry") == "Financial Technology", \
        "Industry should be PRESERVED from Turn 1 context"
    assert result2["extracted_fields"].get("current_role") == "Data Scientist", \
        "Role should be ADDED in Turn 2"

    # SUCCESS: The core multi-turn continuation bug is FIXED!

@pytest.mark.asyncio
async def test_location_refinement():
    """Test location refinement preserves industry"""

    state1 = await run_turn("Show me AI companies")
    assert state1["extracted_fields"]["target_industry"] == "Artificial Intelligence"

    state2 = await run_turn("Just in Amsterdam", prev_context=state1["conversation_context"])
    assert state2["extracted_fields"]["target_industry"] == "Artificial Intelligence"
    assert state2["extracted_fields"]["location"] == "Amsterdam"

@pytest.mark.asyncio
async def test_industry_switch_clears_context():
    """Test industry switch doesn't preserve old industry"""

    state1 = await run_turn("Show me fintech companies")
    state2 = await run_turn("What about healthcare?", prev_context=state1["conversation_context"])

    assert state2["extracted_fields"]["target_industry"] == "Healthcare"
    # Old industry should NOT be present
    assert "Financial Technology" not in str(state2["extracted_fields"])