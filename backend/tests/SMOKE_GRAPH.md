# LangGraph Smoke Test Validation Checklist

This document provides a comprehensive validation checklist for the Career Advisor LangGraph workflow system. Run these tests before shipping any significant changes.

---

## 0. One-Command Baseline (5 minutes)

**Run this first. If this fails, stop.**

```bash
cd backend
source venv/bin/activate
pytest tests/invariants -q
```

### Why this matters:
- These tests encode your architectural contracts
- If any fail, the system is **structurally unsafe**, not just buggy
- The tiering parity tests (32 tests) validate Path A/B equivalence

---

## 1. Deterministic Multi-Turn Script (15 minutes)

Create one scripted conversation that deliberately exercises:
- `new_search`
- `refinement`
- `anchor_switch`
- `profile vs explicit`
- `browse vs chat parity`

### Script

```
TURN 1: "Show me AI companies in London"
TURN 2: "Which of these sponsor visas?"
TURN 3: "What about fintech instead?"
TURN 4: "Only startups"
TURN 5: "Reset and show me healthcare companies"
```

### How to run it

Create a temporary test or REPL script:

```python
#!/usr/bin/env python
"""
Multi-turn smoke test for LangGraph workflow validation.
Run: cd backend && source venv/bin/activate && python tests/smoke_multiturn.py
"""
import asyncio
import sys
sys.path.insert(0, '.')

from graph.workflow_v3 import get_enhanced_workflow
from graph.state import create_initial_state


async def run_smoke_test():
    workflow, _ = await get_enhanced_workflow()

    state = create_initial_state(thread_id="smoke-test")

    messages = [
        "Show me AI companies in London",
        "Which of these sponsor visas?",
        "What about fintech instead?",
        "Only startups",
        "Reset and show me healthcare companies",
    ]

    for i, msg in enumerate(messages, 1):
        print(f"\n{'='*60}")
        print(f"TURN {i}: {msg}")
        print('='*60)

        state["current_message"] = msg
        state = await workflow.ainvoke(state)

        # Extract turn classification
        turn_type = state.get("extraction_metadata", {}).get("turn_classification", {}).get("turn_type", "unknown")

        # Extract anchors/sticky context
        sticky = state.get("active_context", {}).get("sticky_context", {})

        # Extract hard filters
        hard_filters = state.get("retrieval_metadata", {}).get("hard_filter_fields", [])

        # Extract top 3 companies with tiers
        companies = state.get("query_results", {}).get("companies", [])[:3]
        tiers = [(c.get("name", "?"), c.get("tier", "?")) for c in companies]

        print(f"turn_type: {turn_type}")
        print(f"anchors: {sticky}")
        print(f"hard_filters: {hard_filters}")
        print(f"tiers: {tiers}")


if __name__ == "__main__":
    asyncio.run(run_smoke_test())
```

---

## 2. What You Must Visually Verify (Critical)

You are checking **invariants**, not outputs.

### Turn 1 — New Search

**Expected:**
- `turn_type == "new_search"`
- `sticky_context = {industry: AI, location: London}`
- `hard_filters = ["industry", "location"]`
- `shown_companies` reset

**If industry/location missing from sticky_context → BUG**

### Turn 2 — Refinement

**Expected:**
- `turn_type == "refinement"`
- `sticky_context` unchanged (still AI + London)
- `hard_filters += ["visa_sponsorship"]`
- Tier A companies must have visa-sponsoring jobs

**If industry/location change here → BUG**

### Turn 3 — Anchor Switch

**Expected:**
- `turn_type == "anchor_switch"`
- `sticky_context.industry == "fintech"` (or similar)
- Previous AI context cleared
- No "ANCHOR RECOVERY" logs triggered

**If fintech doesn't replace AI → BUG**

### Turn 4 — Preference Add

**Expected:**
- `company_type=startup` is **SOFT** preference
- `company_type` NOT in `hard_filter_fields`
- Startups rank higher, but others still present

**If non-startups disappear entirely → BUG**

### Turn 5 — New Search Reset

**Expected:**
- `turn_type == "new_search"`
- `shown_companies == []`
- `sticky_context == {industry: healthcare}`
- No fintech/AI leakage

**If any previous context remains → BUG**

---

## 3. Browse vs Chat Parity Check (5 minutes)

Same profile, two entry points. Results should match.

### Profile

```json
{
  "target_industry": "artificial_intelligence",
  "target_location": "london",
  "target_company_type": "startup",
  "visa_sponsorship_required": true
}
```

### Check Script

```python
import asyncio
from services.search.core_search_service import execute_core_search, CoreSearchInput

async def test_parity():
    profile = {
        "target_industry": "artificial_intelligence",
        "location": "london",
        "visa_required": True
    }

    # Chat path (pre-normalized)
    chat_input = CoreSearchInput(
        normalized_fields={
            "target_industry": "Artificial Intelligence",
            "location": "London"
        },
        normalized_keys={"target_industry": "artificial_intelligence"},
        explicit_fields=set()
    )
    chat_result = await execute_core_search(
        search_input=chat_input,
        mode="chat",
        user_profile=profile,
        limit=10,
        thread_id="parity-chat"
    )

    # Browse path (raw fields)
    browse_input = CoreSearchInput(
        raw_fields={
            "target_industry": "Artificial Intelligence",
            "location": "London"
        },
        explicit_fields={"target_industry", "location"}
    )
    browse_result = await execute_core_search(
        search_input=browse_input,
        mode="browse",
        user_profile=profile,
        limit=10,
        thread_id="parity-browse"
    )

    # Compare tiers (not exact order)
    chat_tiers = {c.get("name"): c.get("tier") for c in chat_result.companies}
    browse_tiers = {c.get("name"): c.get("tier") for c in browse_result.companies}

    print(f"Chat companies: {len(chat_result.companies)}")
    print(f"Browse companies: {len(browse_result.companies)}")
    print(f"Chat tier dist: {chat_result.tier_distribution}")
    print(f"Browse tier dist: {browse_result.tier_distribution}")

    # Tier assignments for same companies should match
    common = set(chat_tiers.keys()) & set(browse_tiers.keys())
    mismatches = [(c, chat_tiers[c], browse_tiers[c])
                  for c in common if chat_tiers[c] != browse_tiers[c]]

    if mismatches:
        print(f"TIER MISMATCHES: {mismatches}")
        return False
    else:
        print("Tiers match for all common companies")
        return True

asyncio.run(test_parity())
```

**Order may differ. Tiers must not.**

---

## 4. State & Memory Integrity Probe (10 minutes)

After Turn 5, verify state integrity:

### Required Checks

```python
# No orphan state - current search matches last query
assert state["active_context"]["current_search"]["industry"] == "healthcare"

# Memory bounded - trajectory doesn't grow unbounded
MAX_TRAJECTORY_LENGTH = 100  # Or your configured limit
assert len(state.get("trajectory", [])) <= MAX_TRAJECTORY_LENGTH

# No anchor recovery (architectural smell if present)
# Check logs for "ANCHOR RECOVERY" - should not appear in normal flow
```

**If anchor recovery appears → architectural smell, not necessarily a bug**

---

## 5. Idempotency Test (5 minutes)

Re-run the same turn twice. Results should be identical.

```python
# After setting up state with a message
state["current_message"] = "Show me AI companies"

state1 = await workflow.ainvoke(state.copy())
state2 = await workflow.ainvoke(state.copy())

# Same companies should be shown
companies1 = [c["name"] for c in state1.get("shown_companies", [])]
companies2 = [c["name"] for c in state2.get("shown_companies", [])]

assert companies1 == companies2, "Non-idempotent node detected!"
```

**If duplicates or different results appear → non-idempotent node**

---

## 6. One-Shot Kill Test (Optional, 5 minutes)

Force a failure to test graceful degradation:

### Steps:
1. Kill Supabase connection (set invalid URL or key)
2. Run search

### Expected:
- Graceful fallback to Tier C for all companies
- No crash
- State still serializable
- Error logged but not raised to user

```python
import os

# Temporarily break Supabase
original_url = os.environ.get("SUPABASE_URL")
os.environ["SUPABASE_URL"] = "https://invalid.supabase.co"

try:
    result = await execute_core_search(...)
    assert result.success or result.error is not None
    # All companies should be Tier C (fallback)
    for c in result.companies:
        assert c.get("tier") == "C" or result.companies == []
finally:
    os.environ["SUPABASE_URL"] = original_url
```

---

## Final Confidence Level

If all tests pass:

| Dimension | Confidence |
|-----------|------------|
| Functional correctness | **Very High** |
| Architectural integrity | **High** |
| LangGraph compliance | **High** |
| Regression risk | **Low** |

---

## Quick Commands

```bash
# Run all invariant tests
pytest tests/invariants -q

# Run tiering parity tests only
pytest tests/invariants/test_tiering_parity.py -v

# Run with verbose output
pytest tests/invariants -v --tb=short

# Run specific test class
pytest tests/invariants/test_tiering_parity.py::TestTieringParity -v
```

---

## Related Documentation

- `ARCHITECTURE.md` - System architecture and tiering logic
- `backend/services/CLAUDE.md` - Service layer documentation
- `backend/graph/CLAUDE.md` - LangGraph workflow documentation

---

*This checklist was created as part of the Tiering Consolidation Project (Step 5 - 2026-01-14)*
