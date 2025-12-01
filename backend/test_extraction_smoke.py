"""
Smoke test for extraction module.
Run with: pytest test_extraction_smoke.py -q
"""
import asyncio
import json


async def test_extraction_smoke():
    """Test that extraction works correctly after refactoring."""
    from graph.nodes.extraction import extract_with_gemini
    from graph.state import ConversationState

    message = "Show me fintech companies in Amsterdam"

    # Create minimal state
    state: ConversationState = {
        "messages": [],
        "current_message": message,
        "thread_id": "smoke-test-001",
        "extracted_fields": {},
        "normalization_metadata": {},
        "conversation_context": {},
        "turn_classification": {},
        "profile": {},
        "raw_extractions": [],
    }

    # Run extraction
    result_state = await extract_with_gemini(state)

    # Get extracted fields
    extracted = result_state.get("extracted_fields", {})

    # Basic assertions
    assert extracted, f"Extraction returned empty {{}} — extraction is broken. Full state: {result_state.get('extraction_metadata', {})}"

    # Check for key fields (using the actual field names from extraction)
    assert "target_industry" in extracted or "location" in extracted, \
        f"Missing both target_industry and location. Got: {list(extracted.keys())}"

    print("\n=== EXTRACTION OK ===")
    print(f"Intent: {result_state.get('extraction_metadata', {}).get('intent', 'unknown')}")
    print(f"Confidence: {result_state.get('extraction_metadata', {}).get('confidence', 0)}")
    print(f"Extracted fields: {json.dumps(extracted, indent=2)}")

    return extracted


def test_extraction_smoke_sync():
    """Synchronous wrapper for pytest."""
    result = asyncio.run(test_extraction_smoke())
    assert result, "Extraction failed"


if __name__ == "__main__":
    result = asyncio.run(test_extraction_smoke())
    print(f"\n✅ Smoke test passed! Extracted: {result}")
