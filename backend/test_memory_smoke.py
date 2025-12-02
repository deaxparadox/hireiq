"""
Memory Smoke Test - Single test covering context memory.

Based on FastAPI async testing docs:
https://fastapi.tiangolo.com/advanced/async-tests/

Tests:
1. Normal query (starts context)
2. Refinement query (tests context memory - should remember previous turn)
"""
import pytest
from httpx import ASGITransport, AsyncClient
from main import app


@pytest.mark.asyncio
async def test_context_memory_refinement():
    """
    Test that refinements use context from previous turns.

    Turn 1: "Show me fintech companies in Amsterdam"
    Turn 2: "Only the remote friendly ones" (should remember fintech + Amsterdam)

    If context memory works, Turn 2 should NOT ask "which companies?"
    """
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        session_id = "mem-smoke-ctx"

        # Turn 1 – normal query (starts context)
        r1 = await client.post(
            "/chat",
            json={"content": "Show me fintech companies in Amsterdam", "session_id": session_id},
        )
        r1.raise_for_status()
        data1 = r1.json()
        # API returns 'message' not 'response'
        msg1 = data1.get("message") or data1.get("response")
        assert msg1, f"Turn 1 should have a response. Got keys: {list(data1.keys())}"
        print(f"\n[Turn 1] Response: {msg1[:200]}...")

        # Turn 2 – refinement (tests context memory)
        # This should remember "fintech" and "Amsterdam" from turn 1
        r2 = await client.post(
            "/chat",
            json={"content": "Only the remote friendly ones", "session_id": session_id},
        )
        r2.raise_for_status()
        data2 = r2.json()
        msg2 = data2.get("message") or data2.get("response")
        assert msg2, f"Turn 2 should have a response. Got keys: {list(data2.keys())}"
        print(f"[Turn 2] Response: {msg2[:200]}...")

        # The refinement should NOT ask "which companies?" - it should use context
        response_lower = msg2.lower()

        # Check for signs of context loss (asking for clarification)
        asks_clarification = (
            ("which" in response_lower and "companies" in response_lower) or
            "what kind" in response_lower or
            "what type" in response_lower or
            "please specify" in response_lower or
            "could you clarify" in response_lower
        )

        assert not asks_clarification, \
            f"Refinement should use context from Turn 1, not ask clarification. Response: {msg2[:300]}"

        print("\n✅ Context memory test PASSED - refinement used previous turn context")
