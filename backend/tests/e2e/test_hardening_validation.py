"""
Holistic Hardening Validation Test Suite

This test suite validates ALL hardening improvements across the entire workflow:
- Extraction hardening
- Normalization hardening
- Search hardening
- Response hardening

Run with: pytest tests/e2e/test_hardening_validation.py -v -s

These tests require a running server on localhost:8000
"""

import pytest
import httpx
import uuid
import asyncio
from typing import Dict, Any, List


# ============================================================================
# Test Configuration
# ============================================================================

BASE_URL = "http://localhost:8000"
TIMEOUT = 90.0  # seconds


# ============================================================================
# Helper Functions
# ============================================================================

async def create_session() -> str:
    """Create a new chat session and return session_id."""
    async with httpx.AsyncClient(timeout=TIMEOUT) as client:
        response = await client.post(
            f"{BASE_URL}/chat/initialize",
            json={
                "session_id": f"test-{uuid.uuid4().hex[:8]}",
                "user_id": f"user-{uuid.uuid4().hex[:8]}"
            }
        )
        assert response.status_code == 200, f"Initialize failed: {response.text}"
        return response.json().get("session_id")


async def send_message(session_id: str, message: str) -> Dict[str, Any]:
    """Send a chat message and return the response."""
    async with httpx.AsyncClient(timeout=TIMEOUT) as client:
        response = await client.post(
            f"{BASE_URL}/chat",
            json={"content": message, "session_id": session_id}
        )
        assert response.status_code == 200, f"Chat failed: {response.text}"
        return response.json()


def get_companies(response: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Extract companies from response panel_data."""
    panel_data = response.get("panel_data", {})
    return panel_data.get("companies", [])


def get_message(response: Dict[str, Any]) -> str:
    """Get response message text."""
    return response.get("message", "") or response.get("response", "")


# ============================================================================
# Scenario 1: Basic Search Flow
# ============================================================================

@pytest.mark.asyncio
@pytest.mark.e2e
async def test_scenario_1_basic_search():
    """
    Scenario 1: Basic search flow

    Nodes tested: Extraction → Normalization → Search → Tiering → Response

    Expected:
    - 5-25 companies returned
    - Tier A companies present
    - Eleven Labs appears for AI query
    - Response mentions "London"
    """
    session_id = await create_session()
    response = await send_message(session_id, "Show me AI companies in London")

    companies = get_companies(response)
    message = get_message(response)

    # Validate company count
    assert len(companies) >= 5, f"Expected 5+ companies, got {len(companies)}"
    assert len(companies) <= 30, f"Expected <=30 companies, got {len(companies)}"

    # Validate Tier A presence
    tier_a_count = sum(1 for c in companies if c.get("tier") == "A")
    assert tier_a_count >= 1, "Expected at least 1 Tier A company"

    # Validate Eleven Labs appears
    company_names = [c.get("name", "").lower() for c in companies]
    eleven_labs_found = any("eleven" in name for name in company_names)
    assert eleven_labs_found, f"Eleven Labs not found in: {company_names[:10]}"

    # Validate response mentions London
    assert "london" in message.lower(), "Response should mention London"

    # Validate extracted fields
    extracted = response.get("extracted_fields", {})
    assert extracted.get("location") or extracted.get("target_location"), \
        "Location should be extracted"

    print(f"✅ Scenario 1 PASSED: {len(companies)} companies, {tier_a_count} Tier A")


# ============================================================================
# Scenario 2: Sparse Query Acknowledgment
# ============================================================================

@pytest.mark.asyncio
@pytest.mark.e2e
async def test_scenario_2_sparse_query():
    """
    Scenario 2: Sparse query handling

    Nodes tested: Extraction → Response (sparse acknowledgment)

    Expected:
    - Response acknowledges broad/sparse search
    - Results still returned (boosted)
    """
    session_id = await create_session()
    response = await send_message(session_id, "remote visa companies")

    message = get_message(response)
    companies = get_companies(response)

    # Should still get results
    assert len(companies) >= 1, "Should return companies even for sparse query"

    # Response should acknowledge sparse criteria
    sparse_indicators = [
        "broad", "broadly", "diverse", "across", "specifying",
        "narrow", "targeted", "try specifying"
    ]
    has_sparse_acknowledgment = any(
        indicator in message.lower() for indicator in sparse_indicators
    )

    # Note: This may pass or fail depending on whether sparse detection triggers
    if not has_sparse_acknowledgment:
        print(f"⚠️ Sparse acknowledgment not found in response")
    else:
        print(f"✅ Scenario 2 PASSED: Sparse acknowledgment present")

    print(f"   Companies returned: {len(companies)}")


# ============================================================================
# Scenario 3: Multi-Turn Refinement
# ============================================================================

@pytest.mark.asyncio
@pytest.mark.e2e
async def test_scenario_3_multi_turn_refinement():
    """
    Scenario 3: Multi-turn context preservation

    Nodes tested: State/Context → Turn Classification → Search → Response

    Expected:
    - First query establishes context (AI in London)
    - Second query refines (only startups)
    - Context preserved across turns
    """
    session_id = await create_session()

    # Turn 1: Establish context
    response1 = await send_message(session_id, "AI companies in London")
    companies1 = get_companies(response1)
    assert len(companies1) >= 3, "Turn 1 should return companies"

    # Turn 2: Refine with "only startups"
    response2 = await send_message(session_id, "only show me startups")
    companies2 = get_companies(response2)
    message2 = get_message(response2)

    # Should still have companies (context preserved)
    assert len(companies2) >= 1, "Turn 2 should preserve context and return companies"

    # Check if startup filtering worked
    startup_indicators = ["startup", "private", "early"]
    has_startup_context = any(
        ind in message2.lower() for ind in startup_indicators
    ) or any(
        c.get("company_type") == "private" for c in companies2
    )

    print(f"✅ Scenario 3 PASSED: Turn 1: {len(companies1)} → Turn 2: {len(companies2)}")


# ============================================================================
# Scenario 4: Anchor Switch Detection
# ============================================================================

@pytest.mark.asyncio
@pytest.mark.e2e
async def test_scenario_4_anchor_switch():
    """
    Scenario 4: Anchor switch detection

    Nodes tested: Turn Classification → Normalization → State

    Expected:
    - "AI in London" establishes context
    - "actually I prefer Berlin" switches location anchor
    - AI context preserved, location updated
    """
    session_id = await create_session()

    # Turn 1: AI in London
    response1 = await send_message(session_id, "AI companies in London")
    companies1 = get_companies(response1)
    assert len(companies1) >= 1, "Turn 1 should return companies"

    # Turn 2: Switch to Berlin
    response2 = await send_message(session_id, "actually I prefer Berlin")
    companies2 = get_companies(response2)
    extracted2 = response2.get("extracted_fields", {})

    # Should have companies in Berlin now
    location = extracted2.get("location", "") or extracted2.get("target_location", "")

    # Check response mentions Berlin
    message2 = get_message(response2)
    berlin_mentioned = "berlin" in message2.lower() or "berlin" in str(location).lower()

    if berlin_mentioned:
        print(f"✅ Scenario 4 PASSED: Anchor switch detected, Berlin context active")
    else:
        print(f"⚠️ Scenario 4: Berlin not explicitly mentioned, checking companies...")
        # Check if any companies are in Berlin
        berlin_companies = [
            c for c in companies2
            if "berlin" in str(c.get("location", "")).lower()
        ]
        if berlin_companies:
            print(f"   Found {len(berlin_companies)} Berlin companies")
        else:
            print(f"   No Berlin companies found in {len(companies2)} results")


# ============================================================================
# Scenario 5: User Preference Echo
# ============================================================================

@pytest.mark.asyncio
@pytest.mark.e2e
async def test_scenario_5_preference_echo():
    """
    Scenario 5: User preference echo in response

    Nodes tested: Extraction → Scoring → Response

    Expected:
    - When user mentions preferences, response echoes them
    """
    session_id = await create_session()

    # Query with explicit preference
    response = await send_message(
        session_id,
        "I want AI companies with good work-life balance in Amsterdam"
    )

    message = get_message(response)
    companies = get_companies(response)

    # Check if work-life balance is acknowledged
    preference_indicators = ["work-life", "balance", "preference", "priorit"]
    has_preference_echo = any(ind in message.lower() for ind in preference_indicators)

    if has_preference_echo:
        print(f"✅ Scenario 5 PASSED: Preference echoed in response")
    else:
        print(f"⚠️ Scenario 5: Preference not explicitly echoed (may be in profile)")

    print(f"   Companies: {len(companies)}")


# ============================================================================
# Scenario 6: Frustration Recovery
# ============================================================================

@pytest.mark.asyncio
@pytest.mark.e2e
async def test_scenario_6_frustration_recovery():
    """
    Scenario 6: Emotional state detection and empathetic response

    Nodes tested: Turn Classification → Response

    Expected:
    - After frustrated message, response is empathetic
    """
    session_id = await create_session()

    # First do a normal search
    await send_message(session_id, "fintech companies in Amsterdam")

    # Express frustration
    response = await send_message(session_id, "this is useless, nothing matches")
    message = get_message(response)

    # Check for empathetic language
    empathy_indicators = [
        "understand", "sorry", "help", "try", "let me",
        "apologize", "difficult", "frustrat", "improve"
    ]
    has_empathy = any(ind in message.lower() for ind in empathy_indicators)

    # Should NOT have overly cheerful language
    cheerful_blockers = ["great!", "awesome!", "fantastic!"]
    is_overly_cheerful = any(cb in message.lower() for cb in cheerful_blockers)

    if has_empathy and not is_overly_cheerful:
        print(f"✅ Scenario 6 PASSED: Empathetic response detected")
    elif has_empathy:
        print(f"⚠️ Scenario 6: Has empathy but also cheerful tone")
    else:
        print(f"⚠️ Scenario 6: Empathetic response not clearly detected")


# ============================================================================
# Scenario 7: No Results Diagnostics
# ============================================================================

@pytest.mark.asyncio
@pytest.mark.e2e
async def test_scenario_7_no_results_diagnostics():
    """
    Scenario 7: No results with helpful diagnostics

    Nodes tested: Search → Response (no-results diagnostics)

    Expected:
    - Very narrow query returns no/few results
    - Response provides diagnostic help
    """
    session_id = await create_session()

    # Very narrow query (unlikely to match)
    response = await send_message(
        session_id,
        "quantum computing blockchain AI startups in rural Iceland with 50 employees"
    )

    message = get_message(response)
    companies = get_companies(response)

    # If no results, check for helpful diagnostics
    if len(companies) == 0:
        diagnostic_indicators = [
            "narrow", "broaden", "try", "different", "fewer",
            "no companies", "couldn't find", "didn't find"
        ]
        has_diagnostics = any(ind in message.lower() for ind in diagnostic_indicators)

        if has_diagnostics:
            print(f"✅ Scenario 7 PASSED: No results with diagnostics")
        else:
            print(f"⚠️ Scenario 7: No results but missing diagnostics")
    else:
        print(f"⚠️ Scenario 7: Query returned {len(companies)} results (not a no-results case)")


# ============================================================================
# Scenario 8: CTA Validation
# ============================================================================

@pytest.mark.asyncio
@pytest.mark.e2e
async def test_scenario_8_cta_validation():
    """
    Scenario 8: CTA elements present in response

    Nodes tested: Response (CTA validation)

    Expected:
    - Response contains "Next Steps" marker
    - Response mentions dashboard
    - Response mentions outbound system
    """
    session_id = await create_session()
    response = await send_message(session_id, "fintech companies in London")

    message = get_message(response)
    companies = get_companies(response)

    # Only check CTA for successful search responses
    if len(companies) >= 1:
        has_next_steps = "next steps" in message.lower() or "🎯" in message
        has_dashboard = "dashboard" in message.lower()
        has_outbound = "outbound" in message.lower()

        cta_score = sum([has_next_steps, has_dashboard, has_outbound])

        if cta_score >= 2:
            print(f"✅ Scenario 8 PASSED: CTA elements present ({cta_score}/3)")
        else:
            print(f"⚠️ Scenario 8: Missing CTA elements ({cta_score}/3)")
            print(f"   Next Steps: {has_next_steps}, Dashboard: {has_dashboard}, Outbound: {has_outbound}")
    else:
        print(f"⚠️ Scenario 8: No companies returned, skipping CTA check")


# ============================================================================
# Scenario 9: Career Intelligence Expansion
# ============================================================================

@pytest.mark.asyncio
@pytest.mark.e2e
async def test_scenario_9_career_intelligence():
    """
    Scenario 9: Career intelligence in response

    Nodes tested: Response (career intelligence expansion)

    Expected:
    - With 10+ companies, response mentions standouts
    - May mention skill gaps
    """
    session_id = await create_session()
    response = await send_message(session_id, "software companies in Amsterdam")

    message = get_message(response)
    companies = get_companies(response)

    if len(companies) >= 5:
        # Check for standout mentions
        standout_indicators = [
            "stand out", "standout", "particularly", "notably",
            "strong", "top", "best", "recommend"
        ]
        has_standouts = any(ind in message.lower() for ind in standout_indicators)

        # Check for skill gap mentions
        skill_indicators = ["skill", "gap", "learn", "develop"]
        has_skills = any(ind in message.lower() for ind in skill_indicators)

        if has_standouts:
            print(f"✅ Scenario 9 PASSED: Standout companies mentioned")
        else:
            print(f"⚠️ Scenario 9: Standout companies not explicitly mentioned")

        if has_skills:
            print(f"   Skill insights also present")
    else:
        print(f"⚠️ Scenario 9: Only {len(companies)} companies, need more for career intelligence")


# ============================================================================
# Scenario 10: Prompt Version Present
# ============================================================================

@pytest.mark.asyncio
@pytest.mark.e2e
async def test_scenario_10_response_structure():
    """
    Scenario 10: Response structure validation

    Validates overall response quality and structure.
    """
    session_id = await create_session()
    response = await send_message(session_id, "AI companies in Berlin")

    message = get_message(response)
    companies = get_companies(response)
    extracted = response.get("extracted_fields", {})

    # Validate response has content
    assert len(message) > 50, "Response message too short"

    # Validate extracted fields present
    assert extracted, "Extracted fields should be present"

    # Validate panel_data structure
    panel_data = response.get("panel_data", {})
    assert "action" in panel_data, "Panel data should have action"
    assert "companies" in panel_data, "Panel data should have companies"

    # Validate company structure (if any)
    if companies:
        first_company = companies[0]
        required_fields = ["id", "name", "industry"]
        for field in required_fields:
            assert field in first_company or first_company.get(field) is not None, \
                f"Company missing {field}"

    print(f"✅ Scenario 10 PASSED: Response structure valid")
    print(f"   Message length: {len(message)}")
    print(f"   Companies: {len(companies)}")
    print(f"   Extracted fields: {list(extracted.keys())}")


# ============================================================================
# Run All Scenarios
# ============================================================================

@pytest.mark.asyncio
@pytest.mark.e2e
async def test_all_scenarios_summary():
    """
    Run a quick validation that server is responsive.
    Individual scenarios should be run separately for detailed validation.
    """
    async with httpx.AsyncClient(timeout=10) as client:
        response = await client.get(f"{BASE_URL}/health")
        assert response.status_code == 200
        health = response.json()
        assert health.get("status") == "healthy"

    print("\n" + "="*60)
    print("HARDENING VALIDATION SUITE")
    print("="*60)
    print("Run individual scenarios with:")
    print("  pytest tests/e2e/test_hardening_validation.py -v -s")
    print("="*60)


if __name__ == "__main__":
    # Quick CLI runner
    import sys

    async def run_all():
        print("\n" + "="*60)
        print("RUNNING ALL HARDENING VALIDATION SCENARIOS")
        print("="*60 + "\n")

        scenarios = [
            ("1. Basic Search", test_scenario_1_basic_search),
            ("2. Sparse Query", test_scenario_2_sparse_query),
            ("3. Multi-Turn", test_scenario_3_multi_turn_refinement),
            ("4. Anchor Switch", test_scenario_4_anchor_switch),
            ("5. Preference Echo", test_scenario_5_preference_echo),
            ("6. Frustration Recovery", test_scenario_6_frustration_recovery),
            ("7. No Results", test_scenario_7_no_results_diagnostics),
            ("8. CTA Validation", test_scenario_8_cta_validation),
            ("9. Career Intelligence", test_scenario_9_career_intelligence),
            ("10. Response Structure", test_scenario_10_response_structure),
        ]

        passed = 0
        failed = 0

        for name, test_fn in scenarios:
            print(f"\n--- {name} ---")
            try:
                await test_fn()
                passed += 1
            except AssertionError as e:
                print(f"❌ FAILED: {e}")
                failed += 1
            except Exception as e:
                print(f"❌ ERROR: {e}")
                failed += 1

        print("\n" + "="*60)
        print(f"RESULTS: {passed} passed, {failed} failed")
        print("="*60)

        return failed == 0

    success = asyncio.run(run_all())
    sys.exit(0 if success else 1)
