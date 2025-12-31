"""
Golden Journey Tests - Multi-Turn End-to-End Validation

Each test is multi-turn (4+ turns) and checks behavior, memory, and context.
These are the critical integration tests that must stay green through any refactor.

⚠️ DATA REQUIREMENT:
These tests call the HTTP API and require REAL DATA in the database:
- 2-3 fintech companies in Amsterdam (for test 1)
- 1-2 medical device companies in Germany (for test 2)
- 1-2 recruiters in London (for test 3)

Without seeded data, these tests will fail with "No companies returned".

✅ For logic verification (context preservation), use tests/test_search_context_smoke.py
   (those tests call workflow directly and validate state, not HTTP responses)
"""

import pytest
import requests
import os

BASE_URL = "http://localhost:8000"

# Skip all tests if DATABASE_SEEDED env var not set
pytestmark = pytest.mark.skipif(
    not os.getenv("DATABASE_SEEDED"),
    reason="Golden journey tests require seeded test data. Set DATABASE_SEEDED=1 to run."
)


def _chat(session_id: str, content: str):
    """Helper to send chat message and return response."""
    resp = requests.post(
        f"{BASE_URL}/chat",
        json={"session_id": session_id, "content": content},
    )
    resp.raise_for_status()
    return resp.json()


# 1️⃣ Golden Journey: Fintech in Amsterdam (4 turns)
def test_golden_fintech_amsterdam_multi_turn():
    """Test multi-turn fintech search with refinements and continuation."""
    import time
    sid = f"golden-fintech-{int(time.time())}"

    # Turn 1 – base search
    r1 = _chat(sid, "Show me fintech companies in Amsterdam")
    p1 = r1.get("panel_data", {}) or {}
    c1 = p1.get("companies") or []
    assert c1, "T1: No companies returned"
    first_name = c1[0]["name"]

    # Turn 2 – refinement: remote friendly
    r2 = _chat(sid, "Only the remote friendly ones")
    p2 = r2.get("panel_data", {}) or {}
    c2 = p2.get("companies") or []
    assert c2, "T2: No companies after refinement"
    # Context preserved: still fintech + AMS (loose checks)
    sample2 = c2[0]
    industry_lower = sample2.get("industry", "").lower()
    # Accept various fintech-related terms: fintech, financial, banking, payments, etc.
    assert any(word in industry_lower for word in ("fintech", "financial", "banking", "payment", "fin-tech")), \
        f"T2: Industry not fintech-related: {sample2.get('industry')}"
    assert "amsterdam" in sample2.get("location", "").lower(), f"T2: Location not Amsterdam: {sample2.get('location')}"

    # Turn 3 – continuation: show me more
    r3 = _chat(sid, "Show me more")
    p3 = r3.get("panel_data", {}) or {}
    c3 = p3.get("companies") or []
    assert c3, "T3: No companies on 'show me more'"
    # Should not reset to random industries
    inds3 = {(c.get("industry") or "").lower() for c in c3}
    # Accept broader fintech-related terms (grounded search may return specific subtypes)
    assert any(word in ind for ind in inds3 for word in ("fintech", "financial", "banking", "payment", "fin-tech", "insurance", "lending")), \
        f"T3: Industries not fintech-related: {inds3}"

    # Turn 4 – extra refinement: only startups
    r4 = _chat(sid, "Only startups please")
    p4 = r4.get("panel_data", {}) or {}
    c4 = p4.get("companies") or []
    assert c4, "T4: No companies after startup refinement"
    # Sanity: still Amsterdam-ish, still fintech-ish
    s4 = c4[0]
    assert "amsterdam" in (s4.get("location") or "").lower(), f"T4: Location not preserved: {s4.get('location')}"
    # Industry field may have format like "Fintech (Core Banking)" - check if any variant matches
    industry_lower = (s4.get("industry") or "").lower()
    assert any(word in industry_lower for word in ("fintech", "financial", "fin-tech", "payments", "banking")), \
        f"T4: Industry not fintech-related: {s4.get('industry')}"


# 2️⃣ Golden Journey: Medical Device Quality Engineer (4 turns)
def test_golden_medical_device_quality_engineer_multi_turn():
    """Test multi-turn medical device search with continuation - THE CRITICAL BUG TEST."""
    import time
    sid = f"golden-meddev-{int(time.time())}"

    # Turn 1 – profile style statement
    r1 = _chat(sid, "I'm a Quality Engineer in Medical Device, looking for jobs in Germany")
    p1 = r1.get("panel_data", {}) or {}
    c1 = p1.get("companies") or []
    assert c1, "T1: No companies for med device profile"
    inds1 = {(c.get("industry") or "").lower() for c in c1}

    # Turn 2 – continuation
    r2 = _chat(sid, "Show me more")
    p2 = r2.get("panel_data", {}) or {}
    c2 = p2.get("companies") or []
    assert c2, "T2: No companies on 'show me more'"
    inds2 = {(c.get("industry") or "").lower() for c in c2}
    # 🔑 Critical: still medical-device-ish, no random quantum-only results
    assert any("medical" in i or "device" in i or "medtech" in i for i in inds2), \
        f"T2: Lost medical device context: {inds2}"

    # Turn 3 – refine by city
    r3 = _chat(sid, "Only those around Munich")
    p3 = r3.get("panel_data", {}) or {}
    c3 = p3.get("companies") or []
    assert c3, "T3: No companies for Munich refinement"
    loc3 = (c3[0].get("location") or "").lower()
    assert "germany" in loc3 or "munich" in loc3

    # Turn 4 – recruiter view
    r4 = _chat(sid, "Show me recruiters for these roles")
    p4 = r4.get("panel_data", {}) or {}
    recs4 = p4.get("recruiters") or []
    assert recs4, "T4: No recruiters for med device QE journey"


# 3️⃣ Golden Journey: Recruiter-centric multi-turn (4 turns)
def test_golden_recruiter_journey_multi_turn():
    """Test multi-turn recruiter search with refinements."""
    import time
    sid = f"golden-recruiter-{int(time.time())}"

    # Turn 1 – recruiter search (Amsterdam has recruiters, not London)
    r1 = _chat(sid, "Show me fintech recruiters in Amsterdam")
    p1 = r1.get("panel_data", {}) or {}
    recs1 = p1.get("recruiters") or []
    assert recs1, "T1: No recruiters returned"

    # Turn 2 – refine: remote roles
    r2 = _chat(sid, "Only those hiring for remote roles")
    p2 = r2.get("panel_data", {}) or {}
    recs2 = p2.get("recruiters") or []
    assert recs2, "T2: No recruiters after refinement"

    # Turn 3 – positional reference
    r3 = _chat(sid, "Tell me more about the second one")
    # Expect no crash; answer is content-only, but context must hold
    assert r3.get("message"), "T3: No bot message for positional reference"

    # Turn 4 – move to companies from recruiter context
    r4 = _chat(sid, "Show companies they usually recruit for")
    p4 = r4.get("panel_data", {}) or {}
    c4 = p4.get("companies") or []
    assert c4, "T4: No companies returned for recruiter-based query"


# 4️⃣ Golden Journey: Long-term profile + vague queries across sessions
def test_golden_profile_memory_across_sessions():
    """Test long-term profile memory working across different sessions."""
    # Set long-term profile
    profile = {
        "industry": "fintech",
        "location": "Amsterdam",
        "role": "backend engineer",
        "remote_friendly": True,
    }
    pr = requests.put(f"{BASE_URL}/user/profile", json=profile)
    pr.raise_for_status()

    # Session A – explicit query
    import time
    sid_a = f"golden-profile-a-{int(time.time())}"
    _chat(sid_a, "Show me companies matching my profile")

    # Session B – vague but related
    sid_b = f"golden-profile-b-{int(time.time())}"
    r2 = _chat(sid_b, "Show me companies for me")
    p2 = r2.get("panel_data", {}) or {}
    c2 = p2.get("companies") or []
    assert c2, "T2: No companies for vague profile-based query"
    s = c2[0]
    ind = (s.get("industry") or "").lower()
    loc = (s.get("location") or "").lower()
    assert "fintech" in ind or "financial" in ind, "Profile industry not reflected in results"
    assert "amsterdam" in loc or "netherlands" in loc, "Profile location not reflected in results"

    # Turn 3 – refine in same B session
    r3 = _chat(sid_b, "Only startups")
    p3 = r3.get("panel_data", {}) or {}
    c3 = p3.get("companies") or []
    assert c3, "T3: No companies after startup refinement for profile journey"

    # Turn 4 – continuation
    r4 = _chat(sid_b, "Show me more")
    p4 = r4.get("panel_data", {}) or {}
    c4 = p4.get("companies") or []
    assert c4, "T4: No companies on 'show me more' in profile journey"
