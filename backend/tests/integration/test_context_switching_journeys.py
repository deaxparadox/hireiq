"""
Context Switching Golden Journey Tests - Multi-Turn Conversation Robustness

These tests verify that the system correctly handles various context-switching scenarios
in multi-turn conversations, ensuring that the industry change bug fix is comprehensive.

⚠️ DATA REQUIREMENT:
These tests call the HTTP API and require REAL DATA in the database:
- Fintech companies in Amsterdam
- Healthcare/Medical companies in Netherlands/London
- AI/ML companies in various locations
- EdTech companies

Without seeded data, these tests will fail.

Test Scenarios:
1. Industry Change Mid-Conversation (healthtech → fintech)
2. Location Change Mid-Conversation (Amsterdam → London)
3. Company Type Addition (preserve industry, add "startup" filter)
4. Complete Context Reset (healthtech Amsterdam → AI London startups)
5. Multiple Sequential Industry Changes (healthtech → fintech → AI → edtech)
6. Industry Change with Qualifier (exact original bug scenario)
7. Continuation Patterns (show me more, different companies)
8. Multi-Stage Refinement (fintech → Amsterdam → startups → remote friendly)
9. Filter Conflict Detection (fintech in healthcare - ambiguous)
10. Consistency Over Long Conversations (industry persists through 5+ turns)
"""

import pytest
import requests
import os
import time

BASE_URL = "http://localhost:8000"

# Skip all tests if DATABASE_SEEDED env var not set
pytestmark = pytest.mark.skipif(
    not os.getenv("DATABASE_SEEDED"),
    reason="Context switching tests require seeded test data. Set DATABASE_SEEDED=1 to run."
)


def _chat(session_id: str, content: str):
    """Helper to send chat message and return response."""
    resp = requests.post(
        f"{BASE_URL}/chat",
        json={"session_id": session_id, "content": content},
    )
    resp.raise_for_status()
    return resp.json()


# =======================================================================================
# TEST 1: Industry Change Mid-Conversation
# =======================================================================================
def test_industry_change_healthtech_to_fintech():
    """
    THE CRITICAL BUG TEST: Verify industry change from healthtech to fintech.

    This was the original bug:
    - Turn 1: "healthtech companies in netherlands" → ✅ Shows healthtech
    - Turn 3: "fintech startups" → ❌ USED TO show healthtech (BUG!)
    - Expected: ✅ Should show fintech startups
    """
    sid = f"ctx-switch-industry-{int(time.time())}"

    # Turn 1: Search healthtech companies
    r1 = _chat(sid, "Show me healthtech companies in Netherlands")
    p1 = r1.get("panel_data", {}) or {}
    c1 = p1.get("companies") or []
    assert c1, "T1: No healthtech companies returned"

    # Verify Turn 1 is healthtech
    industry1 = (c1[0].get("industry") or "").lower()
    assert any(word in industry1 for word in ["health", "medical", "healthcare"]), \
        f"T1: Expected healthtech, got {c1[0].get('industry')}"

    # Turn 2: Refine to specific location
    r2 = _chat(sid, "Companies in London")
    p2 = r2.get("panel_data", {}) or {}
    c2 = p2.get("companies") or []
    assert c2, "T2: No companies returned for London"

    # Verify Turn 2 preserved healthtech context
    industry2 = (c2[0].get("industry") or "").lower()
    assert any(word in industry2 for word in ["health", "medical", "healthcare"]), \
        f"T2: Should preserve healthtech, got {c2[0].get('industry')}"
    assert "london" in (c2[0].get("location") or "").lower(), \
        f"T2: Expected London, got {c2[0].get('location')}"

    # Turn 3: CRITICAL - Change industry to fintech
    r3 = _chat(sid, "fintech startups")
    p3 = r3.get("panel_data", {}) or {}
    c3 = p3.get("companies") or []
    assert c3, "T3: No companies returned for fintech"

    # CRITICAL ASSERTION: Industry must change to fintech
    industry3 = (c3[0].get("industry") or "").lower()
    assert any(word in industry3 for word in ["fintech", "financial", "finance", "banking"]), \
        f"T3 CRITICAL FAILURE: Expected fintech, got {c3[0].get('industry')} (industry change not detected!)"

    # Should NOT show healthtech anymore
    assert not any(word in industry3 for word in ["health", "medical", "healthcare"]), \
        f"T3 BUG: Still showing healthtech ({c3[0].get('industry')}) instead of fintech!"


# =======================================================================================
# TEST 2: Location Change Mid-Conversation
# =======================================================================================
def test_location_change_amsterdam_to_berlin():
    """
    Verify location change from Amsterdam to Berlin while preserving industry.
    """
    sid = f"ctx-switch-location-{int(time.time())}"

    # Turn 1: Search fintech in Amsterdam
    r1 = _chat(sid, "fintech companies in Amsterdam")
    p1 = r1.get("panel_data", {}) or {}
    c1 = p1.get("companies") or []
    assert c1, "T1: No fintech companies in Amsterdam"

    # Verify Turn 1
    assert "amsterdam" in (c1[0].get("location") or "").lower(), \
        f"T1: Expected Amsterdam, got {c1[0].get('location')}"

    # Turn 2: Change location to Berlin
    r2 = _chat(sid, "Show me companies in Berlin instead")
    p2 = r2.get("panel_data", {}) or {}
    c2 = p2.get("companies") or []
    assert c2, "T2: No companies in Berlin"

    # CRITICAL: Industry should be preserved (fintech), location should change
    industry2 = (c2[0].get("industry") or "").lower()
    assert any(word in industry2 for word in ["fintech", "financial", "finance"]), \
        f"T2: Industry should remain fintech, got {c2[0].get('industry')}"

    location2 = (c2[0].get("location") or "").lower()
    assert "berlin" in location2, \
        f"T2: Expected Berlin, got {c2[0].get('location')}"


# =======================================================================================
# TEST 3: Company Type Addition (Refinement)
# =======================================================================================
def test_add_company_type_filter():
    """
    Verify adding company_type filter preserves industry context.

    This was part of the original bug:
    - "fintech companies" → shows fintech ✅
    - "only startups please" → USED TO show "startup studios" industry ❌
    - Expected: fintech startups ✅
    """
    sid = f"ctx-switch-companytype-{int(time.time())}"

    # Turn 1: Search fintech companies
    r1 = _chat(sid, "Show me fintech companies in Amsterdam")
    p1 = r1.get("panel_data", {}) or {}
    c1 = p1.get("companies") or []
    assert c1, "T1: No fintech companies"

    # Turn 2: Add startup filter
    r2 = _chat(sid, "Only startups please")
    p2 = r2.get("panel_data", {}) or {}
    c2 = p2.get("companies") or []
    assert c2, "T2: No startups returned"

    # CRITICAL: Industry must stay fintech (not change to "startup studios")
    industry2 = (c2[0].get("industry") or "").lower()
    assert any(word in industry2 for word in ["fintech", "financial", "finance"]), \
        f"T2 BUG: Expected fintech startups, got {c2[0].get('industry')} (industry changed instead of adding filter!)"

    # Should NOT show "startup studios" or "venture building" industries
    assert "startup studio" not in industry2, \
        f"T2 BUG: Showing 'Startup Studios' instead of fintech! Got: {c2[0].get('industry')}"


# =======================================================================================
# TEST 4: Complete Context Reset
# =======================================================================================
def test_complete_context_reset():
    """
    Verify complete context reset when all core fields change.

    healthtech Amsterdam → AI London startups
    """
    sid = f"ctx-switch-complete-{int(time.time())}"

    # Turn 1: healthtech in Amsterdam
    r1 = _chat(sid, "healthtech companies in Amsterdam")
    p1 = r1.get("panel_data", {}) or {}
    c1 = p1.get("companies") or []
    assert c1, "T1: No healthtech companies"

    # Turn 2: Complete context switch
    r2 = _chat(sid, "AI startups in London")
    p2 = r2.get("panel_data", {}) or {}
    c2 = p2.get("companies") or []
    assert c2, "T2: No AI companies"

    # Verify complete reset
    industry2 = (c2[0].get("industry") or "").lower()
    assert any(word in industry2 for word in ["ai", "artificial intelligence", "machine learning"]), \
        f"T2: Expected AI, got {c2[0].get('industry')}"

    location2 = (c2[0].get("location") or "").lower()
    assert "london" in location2, \
        f"T2: Expected London, got {c2[0].get('location')}"

    # Should NOT preserve healthtech or Amsterdam
    assert not any(word in industry2 for word in ["health", "medical"]), \
        f"T2: Should not preserve healthtech, got {c2[0].get('industry')}"


# =======================================================================================
# TEST 5: Multiple Sequential Industry Changes
# =======================================================================================
def test_multiple_industry_changes():
    """
    Verify system handles multiple industry changes in sequence.

    healthtech → fintech → AI → edtech
    """
    sid = f"ctx-switch-multi-{int(time.time())}"

    # Turn 1: healthtech
    r1 = _chat(sid, "healthtech companies")
    c1 = (r1.get("panel_data", {}) or {}).get("companies") or []
    assert c1, "T1: No healthtech companies"

    # Turn 2: Switch to fintech
    r2 = _chat(sid, "fintech companies instead")
    c2 = (r2.get("panel_data", {}) or {}).get("companies") or []
    assert c2, "T2: No fintech companies"
    industry2 = (c2[0].get("industry") or "").lower()
    assert any(w in industry2 for w in ["fintech", "financial"]), \
        f"T2: Expected fintech, got {c2[0].get('industry')}"

    # Turn 3: Switch to AI
    r3 = _chat(sid, "AI companies")
    c3 = (r3.get("panel_data", {}) or {}).get("companies") or []
    assert c3, "T3: No AI companies"
    industry3 = (c3[0].get("industry") or "").lower()
    assert any(w in industry3 for w in ["ai", "artificial", "machine learning"]), \
        f"T3: Expected AI, got {c3[0].get('industry')}"

    # Turn 4: Switch to edtech
    r4 = _chat(sid, "edtech companies")
    c4 = (r4.get("panel_data", {}) or {}).get("companies") or []
    assert c4, "T4: No edtech companies"
    industry4 = (c4[0].get("industry") or "").lower()
    assert any(w in industry4 for w in ["edtech", "education"]), \
        f"T4: Expected edtech, got {c4[0].get('industry')}"


# =======================================================================================
# TEST 6: Industry Change with Qualifier (The Original Bug Scenario)
# =======================================================================================
def test_industry_change_with_qualifier():
    """
    Verify the EXACT original bug scenario.

    Turn 1: "healthtech companies in netherlands"
    Turn 4: "fintech startups" → used to fail because "startups" was checked before industry
    """
    sid = f"ctx-original-bug-{int(time.time())}"

    # Turn 1
    r1 = _chat(sid, "healthtech companies in netherlands")
    c1 = (r1.get("panel_data", {}) or {}).get("companies") or []
    assert c1, "T1: No companies"

    # Turn 2: Location refinement
    r2 = _chat(sid, "companies in London")
    c2 = (r2.get("panel_data", {}) or {}).get("companies") or []
    assert c2, "T2: No companies"

    # Turn 3: Show more (continuation)
    r3 = _chat(sid, "show me more")
    c3 = (r3.get("panel_data", {}) or {}).get("companies") or []
    # Don't assert here - might not have more results

    # Turn 4: THE CRITICAL TURN - Industry change with qualifier
    r4 = _chat(sid, "fintech startups")
    c4 = (r4.get("panel_data", {}) or {}).get("companies") or []
    assert c4, "T4: No companies for fintech startups"

    # CRITICAL: Must be fintech, not healthtech
    industry4 = (c4[0].get("industry") or "").lower()
    assert any(w in industry4 for w in ["fintech", "financial", "finance"]), \
        f"T4 ORIGINAL BUG REPRODUCED: Expected fintech, got {c4[0].get('industry')}"

    assert not any(w in industry4 for w in ["health", "medical"]), \
        f"T4 ORIGINAL BUG: Still showing healthtech! Got: {c4[0].get('industry')}"


# =======================================================================================
# TEST 7: Continuation Patterns
# =======================================================================================
def test_continuation_show_more():
    """
    Verify "show me more" returns additional results without changing filters.
    """
    sid = f"ctx-continuation-{int(time.time())}"

    # Turn 1: Initial search
    r1 = _chat(sid, "fintech companies in Amsterdam")
    c1 = (r1.get("panel_data", {}) or {}).get("companies") or []
    assert c1, "T1: No companies"

    first_company_name = c1[0].get("name")
    industry1 = (c1[0].get("industry") or "").lower()

    # Turn 2: Show more (continuation)
    r2 = _chat(sid, "show me more")
    c2 = (r2.get("panel_data", {}) or {}).get("companies") or []

    if c2:  # Only test if more results exist
        # Should preserve industry
        industry2 = (c2[0].get("industry") or "").lower()
        assert any(w in industry2 for w in ["fintech", "financial", "finance"]), \
            f"T2: Continuation should preserve fintech, got {c2[0].get('industry')}"

        # Should not show the same first company (different page)
        second_company_name = c2[0].get("name")
        assert second_company_name != first_company_name, \
            "T2: 'Show more' should return different companies, not repeat the same ones"


# =======================================================================================
# TEST 8: Multi-Stage Refinement
# =======================================================================================
def test_multi_stage_refinement():
    """
    Verify progressive filter addition without losing previous filters.

    fintech → Amsterdam → startups → remote-friendly
    Each step should ACCUMULATE filters, not replace them.
    """
    sid = f"ctx-multistage-{int(time.time())}"

    # Turn 1: Industry only
    r1 = _chat(sid, "fintech companies")
    c1 = (r1.get("panel_data", {}) or {}).get("companies") or []
    assert c1, "T1: No fintech companies"

    # Turn 2: Add location
    r2 = _chat(sid, "in Amsterdam")
    c2 = (r2.get("panel_data", {}) or {}).get("companies") or []
    assert c2, "T2: No companies in Amsterdam"

    industry2 = (c2[0].get("industry") or "").lower()
    location2 = (c2[0].get("location") or "").lower()
    assert any(w in industry2 for w in ["fintech", "financial"]), \
        f"T2: Should preserve fintech, got {c2[0].get('industry')}"
    assert "amsterdam" in location2, \
        f"T2: Should add Amsterdam, got {c2[0].get('location')}"

    # Turn 3: Add company type
    r3 = _chat(sid, "only startups")
    c3 = (r3.get("panel_data", {}) or {}).get("companies") or []
    assert c3, "T3: No startups"

    industry3 = (c3[0].get("industry") or "").lower()
    assert any(w in industry3 for w in ["fintech", "financial"]), \
        f"T3: Should still be fintech, got {c3[0].get('industry')}"

    # Turn 4: Add remote-friendly filter
    r4 = _chat(sid, "that are remote-friendly")
    c4 = (r4.get("panel_data", {}) or {}).get("companies") or []

    if c4:  # Only test if remote-friendly results exist
        industry4 = (c4[0].get("industry") or "").lower()
        assert any(w in industry4 for w in ["fintech", "financial"]), \
            f"T4: Should STILL be fintech after 4 refinements, got {c4[0].get('industry')}"


# =======================================================================================
# TEST 9: Filter Conflict Detection
# =======================================================================================
def test_filter_conflict_detection():
    """
    Verify system handles conflicting/ambiguous queries gracefully.

    "fintech companies in healthcare" - conflicting industries
    System should either:
    1. Clarify which industry the user wants
    2. Default to the most recent/explicit industry mentioned
    """
    sid = f"ctx-conflict-{int(time.time())}"

    # Ambiguous query with two industries
    r1 = _chat(sid, "fintech companies in healthcare sector")

    # Check response - should handle gracefully (not crash)
    assert r1.get("response"), "T1: System should respond to ambiguous query"

    panel = r1.get("panel_data", {}) or {}
    companies = panel.get("companies") or []

    if companies:
        # If it returns results, they should be one consistent industry
        # (not mixed fintech AND healthcare)
        industry = (companies[0].get("industry") or "").lower()

        # All returned companies should match the chosen industry
        for c in companies:
            c_industry = (c.get("industry") or "").lower()
            # Check if it's consistently fintech OR consistently healthcare
            is_fintech = any(w in c_industry for w in ["fintech", "financial"])
            is_healthcare = any(w in c_industry for w in ["health", "medical"])

            assert is_fintech == any(w in industry for w in ["fintech", "financial"]), \
                f"T1: Mixed industries! Expected consistent results, got {c.get('industry')}"


# =======================================================================================
# TEST 10: Consistency Over Long Conversations
# =======================================================================================
def test_long_conversation_consistency():
    """
    Verify industry context persists correctly over 5+ turns without explicit re-mention.

    This tests that the system doesn't "forget" the core context over long conversations.
    """
    sid = f"ctx-longconv-{int(time.time())}"

    # Turn 1: Set initial context (fintech + Amsterdam)
    r1 = _chat(sid, "fintech companies in Amsterdam")
    c1 = (r1.get("panel_data", {}) or {}).get("companies") or []
    assert c1, "T1: No companies"

    # Turn 2: Refine location only (should preserve fintech)
    r2 = _chat(sid, "show me ones in Berlin instead")
    c2 = (r2.get("panel_data", {}) or {}).get("companies") or []
    assert c2, "T2: No companies"

    industry2 = (c2[0].get("industry") or "").lower()
    assert any(w in industry2 for w in ["fintech", "financial"]), \
        f"T2: Should preserve fintech, got {c2[0].get('industry')}"

    # Turn 3: Add qualifier (should preserve fintech)
    r3 = _chat(sid, "only startups please")
    c3 = (r3.get("panel_data", {}) or {}).get("companies") or []
    assert c3, "T3: No companies"

    industry3 = (c3[0].get("industry") or "").lower()
    assert any(w in industry3 for w in ["fintech", "financial"]), \
        f"T3: Should still preserve fintech, got {c3[0].get('industry')}"

    # Turn 4: Ask for more info (should preserve fintech)
    r4 = _chat(sid, "show me more options")
    c4 = (r4.get("panel_data", {}) or {}).get("companies") or []

    if c4:
        industry4 = (c4[0].get("industry") or "").lower()
        assert any(w in industry4 for w in ["fintech", "financial"]), \
            f"T4: Should STILL preserve fintech, got {c4[0].get('industry')}"

    # Turn 5: Another refinement (should preserve fintech)
    r5 = _chat(sid, "with good work-life balance")
    c5 = (r5.get("panel_data", {}) or {}).get("companies") or []

    if c5:
        industry5 = (c5[0].get("industry") or "").lower()
        assert any(w in industry5 for w in ["fintech", "financial"]), \
            f"T5: Industry should PERSIST through 5 turns, got {c5[0].get('industry')}"

    # Turn 6: Final check (should STILL preserve fintech after 6 turns!)
    r6 = _chat(sid, "any other suggestions?")
    c6 = (r6.get("panel_data", {}) or {}).get("companies") or []

    if c6:
        industry6 = (c6[0].get("industry") or "").lower()
        assert any(w in industry6 for w in ["fintech", "financial"]), \
            f"T6 CRITICAL: Industry should PERSIST through 6 turns! Got {c6[0].get('industry')} instead of fintech"
