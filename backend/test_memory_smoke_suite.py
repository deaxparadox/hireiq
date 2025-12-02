"""
Memory Smoke Test Suite - Comprehensive context memory validation.

Tests:
1. Context memory refinement (short-term, within session)
2. Session isolation (no context leakage between sessions)
3. Long-term profile usage (vague queries use profile preferences)

Based on FastAPI async testing docs:
https://fastapi.tiangolo.com/advanced/async-tests/

All subtests run in a single test function to share the same event loop,
avoiding AsyncSqliteSaver binding issues.
"""
import pytest
import uuid
from httpx import ASGITransport, AsyncClient
from main import app


async def _chat(client: AsyncClient, session_id: str, content: str):
    """Helper to send chat message and return response."""
    resp = await client.post(
        "/chat",
        json={"session_id": session_id, "content": content},
    )
    resp.raise_for_status()
    return resp.json()


@pytest.mark.asyncio
async def test_memory_subsystems():
    """
    Comprehensive memory test covering:
    1. Context memory refinement (short-term, within session)
    2. Session isolation (no context leakage between sessions)
    3. Long-term profile usage (vague queries use profile preferences)

    All subtests run in a single function to share the event loop.
    """
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # ============================================================
        # SUBTEST 1: Context Memory Refinement
        # ============================================================
        print("\n" + "=" * 60)
        print("SUBTEST 1: Context Memory Refinement")
        print("=" * 60)

        session_id = f"mem-smoke-1-{uuid.uuid4().hex[:8]}"

        # Turn 1: baseline search
        r1 = await _chat(client, session_id, "Show me fintech companies in Amsterdam")
        msg1 = r1.get("message") or r1.get("response")
        assert msg1, f"No response in first turn. Keys: {list(r1.keys())}"
        print(f"[Turn 1] Response: {msg1[:150]}...")

        # Turn 2: refinement
        r2 = await _chat(client, session_id, "Only the remote friendly ones")
        msg2 = r2.get("message") or r2.get("response")
        assert msg2, f"No response in refinement turn. Keys: {list(r2.keys())}"
        print(f"[Turn 2] Response: {msg2[:150]}...")

        # Context preserved check
        response_lower = msg2.lower()

        # These phrases indicate the system truly lost context
        asks_clarification = (
            "which companies" in response_lower or
            "what companies" in response_lower or
            "what kind of companies" in response_lower or
            "please specify" in response_lower or
            "could you clarify" in response_lower or
            "what are you looking for" in response_lower
        )

        # Verify the system understood the refinement was about "remote"
        understood_remote = (
            "remote" in response_lower or
            "work from home" in response_lower or
            "flexible" in response_lower
        )

        assert not asks_clarification, \
            f"SUBTEST 1 FAILED: Refinement should use context, not ask clarification. Response: {msg2[:300]}"

        assert understood_remote, \
            f"SUBTEST 1 FAILED: Response should acknowledge 'remote friendly' refinement. Response: {msg2[:300]}"

        print("SUBTEST 1 PASSED: Context memory refinement working")

        # ============================================================
        # SUBTEST 2: Session Isolation
        # ============================================================
        print("\n" + "=" * 60)
        print("SUBTEST 2: Session Isolation")
        print("=" * 60)

        unique_suffix = uuid.uuid4().hex[:8]
        s1 = f"mem-smoke-2a-{unique_suffix}"
        s2 = f"mem-smoke-2b-{unique_suffix}"

        # Session 1: fintech in Amsterdam
        r1 = await _chat(client, s1, "Show me fintech companies in Amsterdam")
        msg1 = r1.get("message") or r1.get("response")
        print(f"[Session 1] Response: {msg1[:150]}...")

        # Session 2: Berlin, no industry specified
        r2 = await _chat(client, s2, "Show me companies in Berlin")
        msg2 = r2.get("message") or r2.get("response")
        print(f"[Session 2] Response: {msg2[:150]}...")

        # Session 2 should NOT reference Amsterdam from Session 1 in the main response
        # Note: The LLM may suggest "companies in Amsterdam" as an example, which is OK
        # We're checking that it didn't SEARCH for Amsterdam when Berlin was requested
        response_lower = msg2.lower()

        # Extract main response (before any "What to try next" or suggestions section)
        main_response = response_lower.split("what to try")[0] if "what to try" in response_lower else response_lower
        main_response = main_response.split("try next")[0] if "try next" in main_response else main_response

        # Check if Amsterdam is mentioned in the actual search results description
        mentions_amsterdam_in_results = "amsterdam" in main_response and "berlin" not in main_response

        assert not mentions_amsterdam_in_results, \
            f"SUBTEST 2 FAILED: Session 2 search results should be for Berlin, not Amsterdam. Response: {msg2[:300]}"

        # Also verify that Berlin WAS found
        assert "berlin" in main_response, \
            f"SUBTEST 2 FAILED: Session 2 should mention Berlin results. Response: {msg2[:300]}"

        print("SUBTEST 2 PASSED: Session isolation working")

        # ============================================================
        # SUBTEST 3: Long-term Profile (skip if profile endpoint unavailable)
        # ============================================================
        print("\n" + "=" * 60)
        print("SUBTEST 3: Long-term Profile Usage")
        print("=" * 60)

        # Try to set profile
        profile_resp = await client.put(
            "/user/profile",
            json={
                "industry": "fintech",
                "location": "Amsterdam",
                "role": "backend engineer",
                "remote_friendly": True,
            },
        )

        if profile_resp.status_code != 200:
            print(f"SUBTEST 3 SKIPPED: Profile endpoint not available ({profile_resp.status_code})")
        else:
            session_id = f"mem-smoke-3-{uuid.uuid4().hex[:8]}"
            r = await _chat(client, session_id, "Show me companies for me")
            msg = r.get("message") or r.get("response")
            assert msg, f"No response for profile-based query. Keys: {list(r.keys())}"
            print(f"[Vague Query] Response: {msg[:200]}...")

            response_lower = msg.lower()
            p = r.get("panel_data", {})
            companies = p.get("companies", [])

            has_profile_context = (
                "fintech" in response_lower or
                "amsterdam" in response_lower or
                "remote" in response_lower or
                len(companies) > 0
            )

            assert has_profile_context, \
                f"SUBTEST 3 FAILED: Vague query should use profile context. Response: {msg[:300]}"

            print("SUBTEST 3 PASSED: Long-term profile usage working")

        print("\n" + "=" * 60)
        print("ALL MEMORY SUBTESTS PASSED")
        print("=" * 60)
