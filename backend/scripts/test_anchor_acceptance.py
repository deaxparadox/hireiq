#!/usr/bin/env python3
"""
Minimal Acceptance Tests for Anchor Locking System.

These 5 tests prove the system fails safe:
A) Stability under refinements
B) Robustness to mis-extraction (remote)
C) City handling
D) OOD geo terms
E) True new search

Usage:
    cd backend && source venv/bin/activate
    python scripts/test_anchor_acceptance.py
"""

import asyncio
import sys
import os

# Add backend to path
script_dir = os.path.dirname(os.path.abspath(__file__))
backend_dir = os.path.dirname(script_dir)
root_dir = os.path.dirname(backend_dir)
sys.path.insert(0, backend_dir)

# Load environment
from dotenv import load_dotenv
for env_path in [os.path.join(root_dir, ".env"), os.path.join(backend_dir, ".env")]:
    if os.path.exists(env_path):
        load_dotenv(env_path)
        break

from typing import Dict, Any, Optional, Tuple


# =============================================================================
# TEST DEFINITIONS
# =============================================================================

ACCEPTANCE_TESTS = {
    "A": {
        "name": "Stability under refinements",
        "turn1": "fintech companies in Netherlands",
        "turn2": "senior backend engineers with Python",
        "assert_industry_key": "fintech",
        "assert_location_key": "netherlands",
        "assert_keys_unchanged": True,
    },
    "B": {
        "name": "Robustness to mis-extraction (remote)",
        "turn1": "fintech companies in Netherlands",
        "turn2": "remote only",
        "assert_industry_key": "fintech",
        "assert_location_key": "netherlands",
        "assert_keys_unchanged": True,
    },
    "C": {
        "name": "City handling (Amsterdam)",
        "turn1": "fintech companies in Netherlands",
        "turn2": "prefer Amsterdam offices",
        "assert_industry_key": "fintech",
        "assert_location_key": "netherlands",  # Amsterdam -> netherlands (same anchor)
        "assert_keys_unchanged": True,
    },
    "D": {
        "name": "OOD geo terms (DACH)",
        "turn1": "fintech companies in Netherlands",
        "turn2": "companies in DACH region",
        "assert_industry_key": "fintech",
        "assert_location_key": "netherlands",  # DACH not in ontology, anchor preserved
        "assert_keys_unchanged": True,
    },
    "E": {
        "name": "True new search",
        "turn1": "fintech companies in Netherlands",
        "turn2": "biotech in Singapore",
        "assert_industry_key": "biotechnology",
        "assert_location_key": "singapore",
        "assert_keys_unchanged": False,  # Both should change
        "assert_intent": "new_search",
    },
}


# =============================================================================
# TEST HARNESS
# =============================================================================

def create_test_state(
    thread_id: str,
    message: str,
    turn_count: int = 1,
    previous_state: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """Create minimal state for node execution."""

    state = {
        "thread_id": thread_id,
        "current_message": message,
        "messages": [],
        "profile": {},
        "conversation_context": {},
        "turn_count": turn_count,
        "extracted_fields": {},
        "raw_extractions": [],
        "extraction_metadata": {},
        "normalized_fields": {},
        "normalized_keys": {},
        "active_context": {
            "sticky_context": {
                "industry": None,
                "location": None,
                "last_updated_turn": None,
                "constraint_modifiers": {},
                "normalized_keys": {}
            }
        },
    }

    # Carry over sticky context from previous turn
    if previous_state:
        prev_active = previous_state.get("active_context", {})
        prev_sticky = prev_active.get("sticky_context", {})
        state["active_context"]["sticky_context"] = prev_sticky.copy()
        state["normalized_keys"] = previous_state.get("normalized_keys", {}).copy()
        state["normalized_fields"] = previous_state.get("normalized_fields", {}).copy()

    return state


async def run_extraction(state: Dict[str, Any]) -> Dict[str, Any]:
    """Run extraction node."""
    from graph.components.extraction.extraction import extract_with_gemini
    return await extract_with_gemini(state)


async def run_normalization(state: Dict[str, Any]) -> Dict[str, Any]:
    """Run normalization node."""
    from graph.components.normalization.normalization import normalize_fields
    return await normalize_fields(state)


async def run_test(test_id: str, test_config: Dict[str, Any]) -> Tuple[bool, str]:
    """Run a single acceptance test and return (passed, message)."""

    thread_id = f"acceptance_{test_id}"

    # === TURN 1 ===
    state1 = create_test_state(thread_id, test_config["turn1"], turn_count=1)
    state1 = await run_extraction(state1)
    state1 = await run_normalization(state1)

    turn1_industry_key = state1.get("normalized_keys", {}).get("target_industry")
    turn1_location_key = state1.get("normalized_keys", {}).get("location")

    # === TURN 2 ===
    state2 = create_test_state(thread_id, test_config["turn2"], turn_count=2, previous_state=state1)
    state2 = await run_extraction(state2)
    state2 = await run_normalization(state2)

    turn2_industry_key = state2.get("normalized_keys", {}).get("target_industry")
    turn2_location_key = state2.get("normalized_keys", {}).get("location")

    norm_meta = state2.get("normalization_metadata", {})
    anchor_locks = norm_meta.get("anchor_locks", {})
    intent = anchor_locks.get("intent", "unknown")

    # === ASSERTIONS ===
    failures = []

    # Check expected industry key
    expected_industry = test_config["assert_industry_key"]
    if turn2_industry_key != expected_industry:
        failures.append(f"industry_key: expected '{expected_industry}', got '{turn2_industry_key}'")

    # Check expected location key
    expected_location = test_config["assert_location_key"]
    if turn2_location_key != expected_location:
        failures.append(f"location_key: expected '{expected_location}', got '{turn2_location_key}'")

    # Check if keys should be unchanged
    if test_config.get("assert_keys_unchanged", False):
        if turn1_industry_key and turn2_industry_key != turn1_industry_key:
            failures.append(f"industry_key CHANGED: '{turn1_industry_key}' -> '{turn2_industry_key}'")
        if turn1_location_key and turn2_location_key != turn1_location_key:
            failures.append(f"location_key CHANGED: '{turn1_location_key}' -> '{turn2_location_key}'")

    # Check intent if specified
    if "assert_intent" in test_config:
        expected_intent = test_config["assert_intent"]
        if intent != expected_intent:
            failures.append(f"intent: expected '{expected_intent}', got '{intent}'")

    if failures:
        return False, "; ".join(failures)
    return True, "PASS"


async def run_all_tests() -> int:
    """Run all acceptance tests and report results."""

    # Initialize ontology cache
    from core.ontology_cache import init_ontology_cache
    print("Initializing ontology cache...")
    init_ontology_cache()
    print("Ready.\n")

    print("=" * 70)
    print("ANCHOR LOCKING ACCEPTANCE TESTS")
    print("=" * 70)
    print()

    passed = 0
    failed = 0

    for test_id, test_config in ACCEPTANCE_TESTS.items():
        print(f"Test {test_id}: {test_config['name']}")
        print(f"  Turn1: \"{test_config['turn1']}\"")
        print(f"  Turn2: \"{test_config['turn2']}\"")

        try:
            success, message = await run_test(test_id, test_config)

            if success:
                print(f"  Result: PASS")
                passed += 1
            else:
                print(f"  Result: FAIL - {message}")
                failed += 1
        except (ImportError, AttributeError, RuntimeError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; acceptance harness should surface expected dependency/shape errors.
            print(f"  Result: ERROR - {e}")
            failed += 1

        print()

    print("=" * 70)
    print(f"RESULTS: {passed} passed, {failed} failed")
    print("=" * 70)

    if failed > 0:
        print("\nACCEPTANCE TESTS FAILED - system not ready")
        return 1
    else:
        print("\nAll acceptance tests passed - system is 99% ready")
        return 0


async def main():
    exit_code = await run_all_tests()
    sys.exit(exit_code)


if __name__ == "__main__":
    asyncio.run(main())
