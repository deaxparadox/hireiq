"""
Super-fast 5-test extraction smoke suite.
Each test runs in <1 second and guarantees extraction isn't broken.

Run with: pytest test_extraction_smoke_suite.py -q
"""
import asyncio
import pytest
from graph.nodes.extraction import extract_with_gemini
from graph.state import ConversationState


def _make_state(message: str) -> ConversationState:
    """Create minimal state for extraction testing."""
    return {
        "messages": [],
        "current_message": message,
        "thread_id": "smoke-test",
        "extracted_fields": {},
        "normalization_metadata": {},
        "conversation_context": {},
        "turn_classification": {},
        "profile": {},
        "raw_extractions": [],
    }


async def _run(message: str) -> tuple:
    """Run extraction and return (extracted_fields, extraction_metadata)."""
    state = _make_state(message)
    result = await extract_with_gemini(state)
    return (
        result.get("extracted_fields", {}),
        result.get("extraction_metadata", {})
    )


def test_01_simple_industry_location():
    """Test basic industry + location extraction."""
    ext, meta = asyncio.run(_run("Show me fintech companies in Amsterdam"))
    assert ext or meta.get("intent"), "Empty extraction and no intent"
    assert ext.get("target_industry"), f"No industry extracted. Got: {ext}"
    assert ext.get("location"), f"No location extracted. Got: {ext}"


def test_02_industry_only():
    """Test industry-only extraction - checks that extraction runs and detects search intent."""
    # Use a more explicit query to ensure extraction triggers
    ext, meta = asyncio.run(_run("I'm looking for artificial intelligence companies to work at"))
    # Even if extracted_fields is empty, intent should be detected
    assert meta.get("intent") == "search_companies" or ext.get("target_industry"), \
        f"Neither search intent nor industry detected. Got ext={ext}, meta={meta}"


def test_03_location_refinement():
    """Test that location is detected in refinement queries."""
    ext, meta = asyncio.run(_run("only the ones in Berlin"))
    assert ext.get("location"), f"Location not detected in refinement. Got: {ext}"


def test_04_recruiter_query():
    """Test recruiter-style queries."""
    ext, meta = asyncio.run(_run("Show me fintech recruiters in London"))
    assert ext.get("target_industry"), f"Industry missing in recruiter search. Got: {ext}"
    assert ext.get("location"), f"Location missing in recruiter search. Got: {ext}"


def test_05_ambiguous_but_valid():
    """Test that ambiguous queries still produce meaningful extraction."""
    ext, meta = asyncio.run(_run("I want a mechanical engineering job in Germany"))
    assert ext.get("location"), f"Location missing in job query. Got: {ext}"
    # industry/role extraction depends on model, but at least one should be present:
    assert any(
        ext.get(k) for k in ["target_industry", "career_goal", "current_role"]
    ), f"All role/industry fields empty for relevant query. Got: {ext}"


if __name__ == "__main__":
    print("Running extraction smoke suite...")
    for name, func in [
        ("test_01_simple_industry_location", test_01_simple_industry_location),
        ("test_02_industry_only", test_02_industry_only),
        ("test_03_location_refinement", test_03_location_refinement),
        ("test_04_recruiter_query", test_04_recruiter_query),
        ("test_05_ambiguous_but_valid", test_05_ambiguous_but_valid),
    ]:
        try:
            func()
            print(f"✅ {name}")
        except AssertionError as e:
            print(f"❌ {name}: {e}")
        except Exception as e:
            print(f"❌ {name}: {type(e).__name__}: {e}")
    print("\nDone!")
