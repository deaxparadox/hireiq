# backend/tests/smoke/test_multi_turn.py
"""
Multi-Turn Smoke Tests - Verifies state flow across conversation turns.

These tests catch issues like:
- State fields not flowing through services (e.g., query_rewrite_metadata)
- Anchor/context inheritance bugs
- Field switch failures
- Unexpected overwrites

Run:
    cd backend && source venv/bin/activate
    pytest tests/smoke/test_multi_turn.py -v

Or run specific test:
    pytest tests/smoke/test_multi_turn.py::test_industry_switch -v
"""

import pytest
import asyncio
import logging
from typing import Dict, Any, List, Tuple

# Set up logging for tests
logging.basicConfig(level=logging.WARNING)
logger = logging.getLogger("smoke_tests")


# ============================================================================
# TEST SCENARIOS
# Each scenario defines a series of turns with expected outputs
# ============================================================================

MULTI_TURN_SCENARIOS = [
    {
        "id": "industry_switch",
        "name": "Industry Switch (AI -> Fintech)",
        "description": "User switches industry using 'What about X?' pattern",
        "turns": [
            {
                "message": "Show me AI companies in London",
                "expected": {
                    "target_industry": ["artificial intelligence", "ai", "machine learning"],
                    "location": ["london"],
                },
            },
            {
                "message": "What about fintech?",
                "expected": {
                    "target_industry": ["financial", "fintech"],
                    "location": ["london"],  # Should preserve location
                },
            },
        ],
    },
    {
        "id": "location_switch",
        "name": "Location Switch (London -> Berlin)",
        "description": "User switches location using 'In X' pattern",
        "turns": [
            {
                "message": "Show me startups in London",
                "expected": {
                    "location": ["london"],
                },
            },
            {
                "message": "In Berlin",
                "expected": {
                    "location": ["berlin"],
                },
            },
        ],
    },
    {
        "id": "refinement_preserve",
        "name": "Refinement Preserves Context",
        "description": "User refines search without losing industry/location",
        "turns": [
            {
                "message": "Show me AI companies in London",
                "expected": {
                    "target_industry": ["artificial intelligence", "ai"],
                    "location": ["london"],
                },
            },
            {
                "message": "Only startups",
                "expected": {
                    "target_industry": ["artificial intelligence", "ai"],  # Preserved
                    "location": ["london"],  # Preserved
                    "target_company_type": ["startup"],
                },
            },
        ],
    },
    {
        "id": "full_4_turn",
        "name": "Full 4-Turn Conversation",
        "description": "Complex multi-turn with industry and location switches",
        "turns": [
            {
                "message": "Show me AI companies in London",
                "expected": {
                    "target_industry": ["artificial intelligence", "ai"],
                    "location": ["london"],
                },
            },
            {
                "message": "What about fintech?",
                "expected": {
                    "target_industry": ["financial", "fintech"],
                    "location": ["london"],
                },
            },
            {
                "message": "In Berlin",
                "expected": {
                    "target_industry": ["financial", "fintech"],  # Preserved
                    "location": ["berlin"],
                },
            },
            {
                "message": "What about healthcare?",
                "expected": {
                    "target_industry": ["health"],
                    "location": ["berlin"],  # Preserved
                },
            },
        ],
    },
    {
        "id": "show_more",
        "name": "Show More Preserves Context",
        "description": "Continuation request preserves all context",
        "turns": [
            {
                "message": "Show me AI companies in San Francisco",
                "expected": {
                    "target_industry": ["artificial intelligence", "ai"],
                    "location": ["san francisco", "sf"],
                },
            },
            {
                "message": "Show me more",
                "expected": {
                    "target_industry": ["artificial intelligence", "ai"],  # Preserved
                    "location": ["san francisco", "sf"],  # Preserved
                },
            },
        ],
    },
]


def _matches_any(actual: str, expected_patterns: List[str]) -> bool:
    """Check if actual value matches any of the expected patterns (case-insensitive)."""
    if actual is None:
        return False
    actual_lower = actual.lower()
    return any(pattern.lower() in actual_lower for pattern in expected_patterns)


def _get_initial_state(thread_id: str) -> Dict[str, Any]:
    """Create initial state for a test scenario."""
    return {
        "current_message": "",
        "thread_id": thread_id,
        "turn_count": 0,
        "messages": [],
        "conversation_context": {},
        "profile": {},
        "active_context": {},
    }


async def _run_scenario(scenario: Dict) -> List[Dict]:
    """
    Run a multi-turn scenario and collect results.

    Returns list of result dicts for each turn.
    """
    from graph.workflow.nodes.extract_and_normalize import extract_and_normalize_node

    state = _get_initial_state(f"smoke-{scenario['id']}")
    results = []

    for i, turn in enumerate(scenario["turns"]):
        state["current_message"] = turn["message"]
        state["turn_count"] = i + 1

        # Run the node
        state = await extract_and_normalize_node(state)

        # Capture results
        normalized = state.get("normalized_fields", {})
        results.append({
            "turn": i + 1,
            "message": turn["message"],
            "normalized_fields": normalized.copy(),
            "expected": turn["expected"],
            "query_rewrite_metadata": state.get("query_rewrite_metadata", {}),
        })

    return results


def _verify_turn(result: Dict) -> Tuple[bool, List[str]]:
    """
    Verify a single turn's results against expectations.

    Returns (passed, list of failure messages)
    """
    failures = []
    normalized = result["normalized_fields"]
    expected = result["expected"]
    turn = result["turn"]
    message = result["message"]

    for field, patterns in expected.items():
        actual = normalized.get(field)

        if actual is None:
            failures.append(
                f"Turn {turn} ({message}): Expected {field} to match {patterns}, but got None"
            )
        elif not _matches_any(str(actual), patterns):
            failures.append(
                f"Turn {turn} ({message}): Expected {field} to match {patterns}, but got '{actual}'"
            )

    return len(failures) == 0, failures


# ============================================================================
# PYTEST TEST FUNCTIONS
# ============================================================================

@pytest.mark.asyncio
@pytest.mark.parametrize("scenario", MULTI_TURN_SCENARIOS, ids=lambda s: s["id"])
async def test_multi_turn_scenario(scenario):
    """
    Test a multi-turn conversation scenario.

    This parametrized test runs each scenario defined in MULTI_TURN_SCENARIOS.
    """
    logger.info(f"\n{'='*60}")
    logger.info(f"SCENARIO: {scenario['name']}")
    logger.info(f"Description: {scenario['description']}")
    logger.info(f"{'='*60}")

    results = await _run_scenario(scenario)

    all_failures = []
    for result in results:
        passed, failures = _verify_turn(result)
        if not passed:
            all_failures.extend(failures)

        # Log result
        status = "PASS" if passed else "FAIL"
        logger.info(f"Turn {result['turn']}: {status}")
        logger.info(f"  Message: {result['message']}")
        logger.info(f"  Normalized: {result['normalized_fields']}")
        if not passed:
            for f in failures:
                logger.error(f"  {f}")

    if all_failures:
        pytest.fail("\n".join(all_failures))


@pytest.mark.asyncio
async def test_industry_switch():
    """
    Specific test for industry switch pattern.

    This is the most common failure mode - "What about X?" not switching industry.
    """
    from graph.workflow.nodes.extract_and_normalize import extract_and_normalize_node

    state = _get_initial_state("smoke-industry-switch")

    # Turn 1: AI companies
    state["current_message"] = "Show me AI companies in London"
    state["turn_count"] = 1
    state = await extract_and_normalize_node(state)

    industry1 = state.get("normalized_fields", {}).get("target_industry", "")
    assert "artificial" in industry1.lower() or "ai" in industry1.lower(), \
        f"Turn 1: Expected AI industry, got '{industry1}'"

    # Turn 2: Switch to fintech
    state["current_message"] = "What about fintech?"
    state["turn_count"] = 2
    state = await extract_and_normalize_node(state)

    industry2 = state.get("normalized_fields", {}).get("target_industry", "")
    location2 = state.get("normalized_fields", {}).get("location", "")

    # Key assertions
    assert "financial" in industry2.lower() or "fintech" in industry2.lower(), \
        f"Turn 2: Expected Fintech industry, got '{industry2}'"
    assert "london" in location2.lower(), \
        f"Turn 2: Expected London preserved, got '{location2}'"


@pytest.mark.asyncio
async def test_query_rewrite_metadata_flows():
    """
    Test that query_rewrite_metadata flows through the pipeline.

    This catches issues like the one we fixed where metadata wasn't passed to normalization.
    """
    from graph.workflow.nodes.extract_and_normalize import extract_and_normalize_node

    state = _get_initial_state("smoke-qr-flow")

    # Turn 1: Initial search
    state["current_message"] = "Show me AI companies in London"
    state["turn_count"] = 1
    state = await extract_and_normalize_node(state)

    # Turn 2: Elliptical query
    state["current_message"] = "What about fintech?"
    state["turn_count"] = 2
    state = await extract_and_normalize_node(state)

    # Verify query_rewrite_metadata
    qr_meta = state.get("query_rewrite_metadata", {})
    assert qr_meta.get("is_elliptical") is True, \
        "query_rewrite_metadata.is_elliptical should be True"
    assert qr_meta.get("switched_field") == "industry", \
        f"query_rewrite_metadata.switched_field should be 'industry', got '{qr_meta.get('switched_field')}'"


@pytest.mark.asyncio
async def test_state_fields_not_lost():
    """
    Test that critical state fields aren't lost across turns.

    This catches issues where state fields are accidentally cleared.
    """
    from graph.workflow.nodes.extract_and_normalize import extract_and_normalize_node

    state = _get_initial_state("smoke-state-fields")

    # Critical fields that should persist
    critical_fields = [
        "normalized_fields",
        "normalized_keys",
        "active_context",
        "conversation_context",
    ]

    # Turn 1
    state["current_message"] = "Show me AI companies in London"
    state["turn_count"] = 1
    state = await extract_and_normalize_node(state)

    # Verify critical fields exist after turn 1
    for field in critical_fields:
        assert state.get(field) is not None, \
            f"After turn 1: {field} should not be None"

    # Turn 2
    state["current_message"] = "What about fintech?"
    state["turn_count"] = 2
    state = await extract_and_normalize_node(state)

    # Verify critical fields still exist after turn 2
    for field in critical_fields:
        assert state.get(field) is not None, \
            f"After turn 2: {field} should not be None"


# ============================================================================
# HELPER FUNCTION FOR MANUAL TESTING
# ============================================================================

async def run_all_scenarios_verbose():
    """
    Run all scenarios with verbose output.

    Usage:
        cd backend && source venv/bin/activate
        python -c "import asyncio; from tests.smoke.test_multi_turn import run_all_scenarios_verbose; asyncio.run(run_all_scenarios_verbose())"
    """
    print("\n" + "=" * 80)
    print("MULTI-TURN SMOKE TEST SUITE")
    print("=" * 80 + "\n")

    total_passed = 0
    total_failed = 0

    for scenario in MULTI_TURN_SCENARIOS:
        print(f"\n{'='*60}")
        print(f"SCENARIO: {scenario['name']}")
        print(f"Description: {scenario['description']}")
        print(f"{'='*60}\n")

        try:
            results = await _run_scenario(scenario)

            scenario_passed = True
            for result in results:
                passed, failures = _verify_turn(result)
                status = "PASS" if passed else "FAIL"

                print(f"  Turn {result['turn']}: {status}")
                print(f"    Message: \"{result['message']}\"")
                print(f"    Result: {result['normalized_fields']}")

                if not passed:
                    scenario_passed = False
                    for f in failures:
                        print(f"    ERROR: {f}")

            if scenario_passed:
                print(f"\n  SCENARIO RESULT: PASS")
                total_passed += 1
            else:
                print(f"\n  SCENARIO RESULT: FAIL")
                total_failed += 1

        except (RuntimeError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; smoke harness should surface actionable scenario errors.
            print(f"\n  SCENARIO ERROR: {e}")
            total_failed += 1

    print("\n" + "=" * 80)
    print(f"SUMMARY: {total_passed} passed, {total_failed} failed")
    print("=" * 80 + "\n")


if __name__ == "__main__":
    # Allow running directly for manual testing
    asyncio.run(run_all_scenarios_verbose())
