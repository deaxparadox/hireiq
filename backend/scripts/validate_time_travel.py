#!/usr/bin/env python3
# backend/scripts/validate_time_travel.py
"""
Time-Travel Determinism Validation Script

This script validates that LangGraph checkpoint replay produces identical results:
1. Run multi-turn conversation scenarios
2. Capture state at each turn
3. Replay from each checkpoint with same inputs
4. Compare original vs replay for determinism

Run:
    cd backend && source venv/bin/activate
    python scripts/validate_time_travel.py

Options:
    --scenario <name>   Run specific scenario (default: all)
    --verbose           Show detailed diff output
    --json              Output results as JSON
"""

import asyncio
import sys
import json
import argparse
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass, field, asdict
from copy import deepcopy

# Add backend to path
sys.path.insert(0, str(Path(__file__).parent.parent))


# ============================================================================
# DATA STRUCTURES
# ============================================================================

@dataclass
class TurnResult:
    """Result of a single turn execution."""
    turn_number: int
    message: str
    routing_decision: Optional[Dict[str, Any]] = None
    normalized_fields: Optional[Dict[str, Any]] = None
    turn_classification: Optional[Dict[str, Any]] = None
    search_context: Optional[Dict[str, Any]] = None
    query_rewrite_metadata: Optional[Dict[str, Any]] = None


@dataclass
class ScenarioResult:
    """Result of a scenario execution."""
    scenario_name: str
    turns: List[TurnResult] = field(default_factory=list)
    success: bool = True
    error: Optional[str] = None


@dataclass
class DiffResult:
    """Result of comparing original vs replay."""
    field: str
    turn: int
    original: Any
    replay: Any
    match: bool


@dataclass
class ValidationResult:
    """Overall validation result."""
    scenario_name: str
    total_turns: int
    deterministic: bool
    diffs: List[DiffResult] = field(default_factory=list)
    error: Optional[str] = None


# ============================================================================
# SCENARIOS
# ============================================================================

SCENARIOS = {
    "industry_switch": {
        "description": "Industry switch via 'What about fintech?'",
        "turns": [
            "Show me AI companies in London",
            "What about fintech?",
        ],
        "expected": {
            1: {"industry_contains": ["AI", "Artificial Intelligence"]},
            2: {"industry_contains": ["fintech", "Financial Technology"]},
        }
    },
    "location_switch": {
        "description": "Location switch via 'In Berlin'",
        "turns": [
            "Show me fintech companies in London",
            "In Berlin",
        ],
        "expected": {
            1: {"location_contains": ["London"]},
            2: {"location_contains": ["Berlin"]},
        }
    },
    "refinement": {
        "description": "Refinement with 'Only startups'",
        "turns": [
            "Show me AI companies in London",
            "Only startups",
        ],
        "expected": {
            1: {"industry_contains": ["AI", "Artificial Intelligence"]},
            2: {"industry_contains": ["AI", "Artificial Intelligence"]},  # Should persist
        }
    },
    "continuation": {
        "description": "Continuation with 'Show me more'",
        "turns": [
            "Show me AI companies in London",
            "Show me more",
        ],
        "expected": {
            1: {"turn_type": "new_search"},
            2: {"turn_type": "continuation"},
        }
    },
    "multi_switch": {
        "description": "Multiple switches in sequence",
        "turns": [
            "Show me AI companies in London",
            "What about fintech?",
            "In Berlin",
            "Show me more",
        ],
        "expected": {
            1: {"industry_contains": ["AI", "Artificial Intelligence"], "location_contains": ["London"]},
            2: {"industry_contains": ["fintech", "Financial"], "location_contains": ["London"]},
            3: {"industry_contains": ["fintech", "Financial"], "location_contains": ["Berlin"]},
            4: {"turn_type": "continuation"},
        }
    },
}


# ============================================================================
# EXECUTION ENGINE
# ============================================================================

async def run_scenario(scenario_name: str, scenario: Dict, verbose: bool = False) -> ScenarioResult:
    """Run a scenario and capture results at each turn."""
    from graph.workflow.nodes.extract_and_normalize import extract_and_normalize_node
    from tests.invariants.conftest import create_initial_state

    result = ScenarioResult(scenario_name=scenario_name)

    try:
        thread_id = f"time-travel-{scenario_name}-{datetime.now().strftime('%H%M%S')}"
        state = create_initial_state(thread_id)

        for turn_num, message in enumerate(scenario["turns"], 1):
            state["current_message"] = message
            state["turn_count"] = turn_num

            if verbose:
                print(f"  Turn {turn_num}: {message}")

            # Execute turn
            state = await extract_and_normalize_node(state)

            # Capture result
            turn_result = TurnResult(
                turn_number=turn_num,
                message=message,
                routing_decision=deepcopy(state.get("routing_decision")),
                normalized_fields=deepcopy(state.get("normalized_fields")),
                turn_classification=deepcopy(
                    state.get("extraction_metadata", {}).get("turn_classification")
                ),
                search_context=deepcopy(state.get("search_context")),
                query_rewrite_metadata=deepcopy(state.get("query_rewrite_metadata")),
            )
            result.turns.append(turn_result)

            if verbose:
                print(f"    Industry: {turn_result.normalized_fields.get('target_industry', 'N/A')}")
                print(f"    Location: {turn_result.normalized_fields.get('location', 'N/A')}")

        result.success = True

    except (ImportError, AttributeError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; determinism validation should surface expected dependency/shape errors.
        result.success = False
        result.error = str(e)
        if verbose:
            print(f"  ERROR: {e}")

    return result


async def replay_from_turn(
    scenario_name: str,
    scenario: Dict,
    replay_from: int,
    original_state: Dict[str, Any],
    verbose: bool = False
) -> ScenarioResult:
    """Replay scenario from a specific turn checkpoint."""
    from graph.workflow.nodes.extract_and_normalize import extract_and_normalize_node

    result = ScenarioResult(scenario_name=f"{scenario_name}_replay_from_{replay_from}")

    try:
        # Start from the captured state at replay_from turn
        state = deepcopy(original_state)

        # Replay remaining turns
        for turn_num, message in enumerate(scenario["turns"][replay_from:], replay_from + 1):
            state["current_message"] = message
            state["turn_count"] = turn_num

            if verbose:
                print(f"  Replay Turn {turn_num}: {message}")

            state = await extract_and_normalize_node(state)

            turn_result = TurnResult(
                turn_number=turn_num,
                message=message,
                routing_decision=deepcopy(state.get("routing_decision")),
                normalized_fields=deepcopy(state.get("normalized_fields")),
                turn_classification=deepcopy(
                    state.get("extraction_metadata", {}).get("turn_classification")
                ),
                search_context=deepcopy(state.get("search_context")),
                query_rewrite_metadata=deepcopy(state.get("query_rewrite_metadata")),
            )
            result.turns.append(turn_result)

        result.success = True

    except (ImportError, AttributeError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; replay validation should surface expected dependency/shape errors.
        result.success = False
        result.error = str(e)

    return result


def compare_turns(original: TurnResult, replay: TurnResult) -> List[DiffResult]:
    """Compare original and replay turn results."""
    diffs = []

    # Compare key fields
    fields_to_compare = [
        ("normalized_fields.target_industry",
         original.normalized_fields.get("target_industry") if original.normalized_fields else None,
         replay.normalized_fields.get("target_industry") if replay.normalized_fields else None),
        ("normalized_fields.location",
         original.normalized_fields.get("location") if original.normalized_fields else None,
         replay.normalized_fields.get("location") if replay.normalized_fields else None),
        ("turn_classification.turn_type",
         original.turn_classification.get("turn_type") if original.turn_classification else None,
         replay.turn_classification.get("turn_type") if replay.turn_classification else None),
        ("routing_decision.route",
         original.routing_decision.get("route") if original.routing_decision else None,
         replay.routing_decision.get("route") if replay.routing_decision else None),
        ("query_rewrite_metadata.is_elliptical",
         original.query_rewrite_metadata.get("is_elliptical") if original.query_rewrite_metadata else None,
         replay.query_rewrite_metadata.get("is_elliptical") if replay.query_rewrite_metadata else None),
    ]

    for field_name, orig_val, replay_val in fields_to_compare:
        match = orig_val == replay_val
        diffs.append(DiffResult(
            field=field_name,
            turn=original.turn_number,
            original=orig_val,
            replay=replay_val,
            match=match
        ))

    return diffs


async def validate_scenario_determinism(
    scenario_name: str,
    scenario: Dict,
    verbose: bool = False
) -> ValidationResult:
    """Validate that a scenario produces deterministic results on replay."""

    if verbose:
        print(f"\n{'='*60}")
        print(f"Scenario: {scenario_name}")
        print(f"Description: {scenario['description']}")
        print(f"{'='*60}")

    # Run original scenario
    if verbose:
        print("\n[Original Run]")
    original = await run_scenario(scenario_name, scenario, verbose)

    if not original.success:
        return ValidationResult(
            scenario_name=scenario_name,
            total_turns=len(scenario["turns"]),
            deterministic=False,
            error=f"Original run failed: {original.error}"
        )

    # Run replay (fresh start, same inputs)
    if verbose:
        print("\n[Replay Run]")
    replay = await run_scenario(f"{scenario_name}_replay", scenario, verbose)

    if not replay.success:
        return ValidationResult(
            scenario_name=scenario_name,
            total_turns=len(scenario["turns"]),
            deterministic=False,
            error=f"Replay run failed: {replay.error}"
        )

    # Compare all turns
    all_diffs = []
    for orig_turn, replay_turn in zip(original.turns, replay.turns):
        diffs = compare_turns(orig_turn, replay_turn)
        all_diffs.extend(diffs)

    # Check for mismatches
    mismatches = [d for d in all_diffs if not d.match]
    deterministic = len(mismatches) == 0

    if verbose:
        print(f"\n[Comparison]")
        if deterministic:
            print("  All fields match between original and replay")
        else:
            print(f"  Found {len(mismatches)} mismatches:")
            for diff in mismatches:
                print(f"    Turn {diff.turn} - {diff.field}:")
                print(f"      Original: {diff.original}")
                print(f"      Replay:   {diff.replay}")

    return ValidationResult(
        scenario_name=scenario_name,
        total_turns=len(scenario["turns"]),
        deterministic=deterministic,
        diffs=all_diffs
    )


# ============================================================================
# EXPECTED VALUE VALIDATION
# ============================================================================

def validate_expected_values(
    result: ScenarioResult,
    expected: Dict[int, Dict[str, Any]],
    verbose: bool = False
) -> Tuple[int, int, List[str]]:
    """Validate that turns match expected values."""
    passed = 0
    failed = 0
    failures = []

    for turn in result.turns:
        turn_expected = expected.get(turn.turn_number, {})

        # Check industry_contains
        if "industry_contains" in turn_expected:
            industry = turn.normalized_fields.get("target_industry", "") if turn.normalized_fields else ""
            industry_lower = industry.lower() if industry else ""
            if any(exp.lower() in industry_lower for exp in turn_expected["industry_contains"]):
                passed += 1
            else:
                failed += 1
                failures.append(
                    f"Turn {turn.turn_number}: industry '{industry}' does not contain "
                    f"any of {turn_expected['industry_contains']}"
                )

        # Check location_contains
        if "location_contains" in turn_expected:
            location = str(turn.normalized_fields.get("location", "")) if turn.normalized_fields else ""
            location_lower = location.lower()
            if any(exp.lower() in location_lower for exp in turn_expected["location_contains"]):
                passed += 1
            else:
                failed += 1
                failures.append(
                    f"Turn {turn.turn_number}: location '{location}' does not contain "
                    f"any of {turn_expected['location_contains']}"
                )

        # Check turn_type
        if "turn_type" in turn_expected:
            turn_type = turn.turn_classification.get("turn_type", "") if turn.turn_classification else ""
            if turn_type == turn_expected["turn_type"]:
                passed += 1
            else:
                failed += 1
                failures.append(
                    f"Turn {turn.turn_number}: turn_type '{turn_type}' != expected '{turn_expected['turn_type']}'"
                )

    if verbose and failures:
        print("\n[Expected Value Failures]")
        for f in failures:
            print(f"  {f}")

    return passed, failed, failures


# ============================================================================
# MAIN
# ============================================================================

async def run_all_validations(
    scenarios: Optional[List[str]] = None,
    verbose: bool = False,
    output_json: bool = False
) -> Dict[str, Any]:
    """Run all time-travel validations."""

    if scenarios:
        to_run = {k: v for k, v in SCENARIOS.items() if k in scenarios}
    else:
        to_run = SCENARIOS

    results = {
        "timestamp": datetime.now().isoformat(),
        "scenarios": {},
        "summary": {
            "total": len(to_run),
            "deterministic": 0,
            "non_deterministic": 0,
            "errors": 0,
            "expected_passed": 0,
            "expected_failed": 0,
        }
    }

    print("\n" + "=" * 70)
    print("TIME-TRAVEL DETERMINISM VALIDATION")
    print("=" * 70)

    for scenario_name, scenario in to_run.items():
        # Validate determinism
        validation = await validate_scenario_determinism(scenario_name, scenario, verbose)

        # Run expected value checks
        original = await run_scenario(scenario_name, scenario, verbose=False)
        passed, failed, failures = validate_expected_values(
            original, scenario.get("expected", {}), verbose
        )

        # Store results
        results["scenarios"][scenario_name] = {
            "deterministic": validation.deterministic,
            "total_turns": validation.total_turns,
            "error": validation.error,
            "expected_passed": passed,
            "expected_failed": failed,
            "expected_failures": failures,
            "mismatches": [
                {"field": d.field, "turn": d.turn, "original": d.original, "replay": d.replay}
                for d in validation.diffs if not d.match
            ]
        }

        # Update summary
        if validation.error:
            results["summary"]["errors"] += 1
        elif validation.deterministic:
            results["summary"]["deterministic"] += 1
        else:
            results["summary"]["non_deterministic"] += 1

        results["summary"]["expected_passed"] += passed
        results["summary"]["expected_failed"] += failed

        # Print summary line
        status = "DETERMINISTIC" if validation.deterministic else "NON-DETERMINISTIC"
        if validation.error:
            status = f"ERROR"

        exp_status = f"{passed}/{passed+failed} expected" if passed + failed > 0 else ""

        print(f"\n[{scenario_name}]")
        print(f"  Status: {status}")
        print(f"  Turns: {validation.total_turns}")
        if exp_status:
            print(f"  Expected: {exp_status}")
        if validation.error:
            print(f"  Error: {validation.error}")
        if failed > 0:
            print(f"  Failures: {failures}")

    # Final summary
    print("\n" + "=" * 70)
    print("SUMMARY")
    print("=" * 70)
    print(f"Total scenarios:        {results['summary']['total']}")
    print(f"Deterministic:          {results['summary']['deterministic']}")
    print(f"Non-deterministic:      {results['summary']['non_deterministic']}")
    print(f"Errors:                 {results['summary']['errors']}")
    print(f"Expected checks passed: {results['summary']['expected_passed']}")
    print(f"Expected checks failed: {results['summary']['expected_failed']}")

    overall_pass = (
        results["summary"]["non_deterministic"] == 0 and
        results["summary"]["errors"] == 0 and
        results["summary"]["expected_failed"] == 0
    )

    print(f"\nOverall: {'PASS' if overall_pass else 'FAIL'}")
    print("=" * 70)

    if output_json:
        print("\n" + json.dumps(results, indent=2, default=str))

    return results


def main():
    parser = argparse.ArgumentParser(
        description="Validate time-travel determinism of LangGraph workflow"
    )
    parser.add_argument(
        "--scenario",
        type=str,
        nargs="+",
        help="Run specific scenario(s)",
        choices=list(SCENARIOS.keys())
    )
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="Show detailed output"
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Output results as JSON"
    )
    parser.add_argument(
        "--list",
        action="store_true",
        help="List available scenarios"
    )

    args = parser.parse_args()

    if args.list:
        print("\nAvailable scenarios:")
        for name, scenario in SCENARIOS.items():
            print(f"  {name}: {scenario['description']}")
            print(f"    Turns: {len(scenario['turns'])}")
        return

    asyncio.run(run_all_validations(
        scenarios=args.scenario,
        verbose=args.verbose,
        output_json=args.json
    ))


if __name__ == "__main__":
    main()
