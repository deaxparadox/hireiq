"""
Unit tests for industry change detection bug.

This tests the critical bug where user says "fintech startups" after searching "healthtech"
but the system stays stuck on healthtech industry.

Bug Report: TODO.md - Critical Bug: Industry Change Not Detected
"""

import pytest
from graph.components.extraction.extraction import extract_with_gemini
from graph.components.normalization.normalization import normalize_fields
from graph.components.turn_utils.turn_utils import classify_turn_with_fallback
from graph.state import ConversationState


@pytest.mark.asyncio
async def test_extraction_detects_industry_change():
    """
    Test that extraction correctly detects industry change from healthtech to fintech.

    Scenario:
    - Turn 1: "healthtech companies in netherlands" → industry=healthtech
    - Turn 4: "fintech startups" → should extract industry=fintech (NOT preserve healthtech)

    Expected:
    - extracted_fields should contain target_industry="fintech" or similar
    - Extraction should NOT return empty target_industry
    """

    # Simulate state after Turn 3 (healthtech search complete)
    state = ConversationState(
        thread_id="test-industry-change-001",
        current_message="fintech startups",  # NEW industry mentioned!
        conversation_context={
            "turn_count": 3,
            "current_search": {
                "industry": "Healthcare Technology",
                "location": "London"
            },
            "shown_companies": [
                {"name": "Lifebit", "industry": "Healthcare Technology"},
                {"name": "BenevolentAI", "industry": "Healthcare Technology"}
            ]
        },
        messages=[
            {"role": "user", "content": "healthtech companies in netherlands"},
            {"role": "assistant", "content": "Here are healthtech companies..."},
            {"role": "user", "content": "companies in London"},
            {"role": "assistant", "content": "Here are healthtech companies in London..."},
            {"role": "user", "content": "fintech startups"}  # Turn 4
        ],
        profile={},
        extracted_fields={},
        normalized_fields={}
    )

    # Run extraction
    result_state = await extract_with_gemini(state)

    # Verify extraction detected the industry change
    extracted = result_state.get("extracted_fields", {})

    # CRITICAL ASSERTION: target_industry should be fintech-related, NOT empty
    assert "target_industry" in extracted, \
        "❌ EXTRACTION BUG: target_industry not extracted from 'fintech startups'"

    industry = extracted["target_industry"].lower()
    assert any(keyword in industry for keyword in ["fintech", "financial", "finance"]), \
        f"❌ EXTRACTION BUG: Extracted '{extracted['target_industry']}' but expected fintech-related industry"

    # Should also extract company_type="startup"
    assert "target_company_type" in extracted, \
        "target_company_type should be extracted from 'startups'"

    print(f"✅ PASS: Extraction correctly detected industry change to '{extracted['target_industry']}'")


@pytest.mark.asyncio
async def test_turn_classification_detects_new_search():
    """
    Test that turn classification correctly identifies industry change as new_search.

    When CORE_FIELD (industry) changes, turn_type should be 'new_search', not 'refinement'.
    """

    # Simulate extraction results with NEW industry
    extracted_fields = {
        "target_industry": "Financial Technology",  # NEW (was Healthcare Technology)
        "target_company_type": "startup"  # ADDED
    }

    conversation_context = {
        "turn_count": 3,
        "current_search": {
            "industry": "Healthcare Technology",  # OLD industry
            "location": "London"
        }
    }

    # Classify turn
    classification = await classify_turn_with_fallback(
        message="fintech startups",
        intent="search_companies",
        extracted_fields=extracted_fields,
        conversation_context=conversation_context,
        pending_clarifications=[],
        shown_companies=["Lifebit", "BenevolentAI"],
        thread_id="test-turn-class-001"
    )

    # CRITICAL ASSERTION: Should be new_search because industry (CORE_FIELD) changed
    assert classification["turn_type"] == "new_search", \
        f"❌ TURN CLASSIFICATION BUG: Got '{classification['turn_type']}' but expected 'new_search' when industry changes"

    assert not classification.get("preserve_context", False), \
        "❌ BUG: Context should NOT be preserved when industry changes (CORE_FIELD replacement)"

    print(f"✅ PASS: Turn classification correctly identified new_search (industry change)")


@pytest.mark.asyncio
async def test_fallback_industry_detection():
    """
    Test fallback keyword-based industry detection when LLM fails.

    If extraction LLM returns empty target_industry but message contains "fintech",
    fallback should detect it.

    NOTE: This test will be implemented in Step 3 of the fix plan.
    """
    pytest.skip("Fallback detection not yet implemented - Step 3 of fix plan")


@pytest.mark.asyncio
async def test_full_workflow_industry_change():
    """
    Integration test: Full workflow from extraction → normalization → turn classification.

    Verifies that:
    1. Extraction detects "fintech" from "fintech startups"
    2. Normalization converts "fintech" → "Financial Technology"
    3. Turn classification sees industry change and triggers new_search
    """

    # Initial state (Turn 4 after healthtech search)
    state = ConversationState(
        thread_id="test-full-workflow-001",
        current_message="fintech startups",
        conversation_context={
            "turn_count": 3,
            "current_search": {
                "industry": "Healthcare Technology",
                "location": "London"
            }
        },
        messages=[
            {"role": "user", "content": "healthtech companies in netherlands"},
            {"role": "assistant", "content": "..."},
            {"role": "user", "content": "companies in London"},
            {"role": "assistant", "content": "..."},
            {"role": "user", "content": "fintech startups"}
        ],
        profile={},
        extracted_fields={},
        normalized_fields={}
    )

    # Step 1: Extraction
    state = await extract_with_gemini(state)
    extracted = state.get("extracted_fields", {})

    assert "target_industry" in extracted, "Extraction should detect industry"
    print(f"Step 1 ✅: Extracted industry = '{extracted['target_industry']}'")

    # Step 2: Normalization
    state = await normalize_fields(state)
    normalized = state.get("normalized_fields", {})

    assert "target_industry" in normalized, "Normalization should produce normalized industry"
    print(f"Step 2 ✅: Normalized industry = '{normalized['target_industry']}'")

    # Step 3: Turn Classification (embedded in extraction, but we can verify metadata)
    turn_classification = state.get("extraction_metadata", {}).get("turn_classification", {})

    # Verify turn classification triggered new_search
    assert turn_classification.get("turn_type") == "new_search", \
        f"Turn type should be 'new_search' when industry changes, got '{turn_classification.get('turn_type')}'"

    print(f"Step 3 ✅: Turn classification = {turn_classification['turn_type']}")
    print(f"\n🎯 FULL WORKFLOW TEST PASSED: Industry change correctly detected end-to-end")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])
