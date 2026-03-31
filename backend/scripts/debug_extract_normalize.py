#!/usr/bin/env python3
"""
Debug script for extract → normalize pipeline.

Runs extraction and normalization nodes with compact report output.
Useful for debugging intent precedence and anchor protection behavior.

Usage:
    cd backend && source venv/bin/activate
    python scripts/debug_extract_normalize.py
    python scripts/debug_extract_normalize.py --scenario 1
    python scripts/debug_extract_normalize.py --turn1 "fintech in Berlin" --turn2 "hiring ML engineers"
"""

import asyncio
import argparse
import json
import sys
import os

# Add backend to path BEFORE any other imports
script_dir = os.path.dirname(os.path.abspath(__file__))
backend_dir = os.path.dirname(script_dir)
root_dir = os.path.dirname(backend_dir)
sys.path.insert(0, backend_dir)

# Load environment variables from .env file (check root first, then backend)
from dotenv import load_dotenv
env_loaded = False
for env_path in [os.path.join(root_dir, ".env"), os.path.join(backend_dir, ".env")]:
    if os.path.exists(env_path):
        load_dotenv(env_path)
        print(f"Loaded environment from: {env_path}")
        env_loaded = True
        break
if not env_loaded:
    print(f"Warning: No .env file found")

from typing import Dict, Any, Optional
from datetime import datetime


# ============================================================================
# BAKED-IN TEST SCENARIOS
# ============================================================================
SCENARIOS = {
    1: {
        "name": "Refinement should NOT change industry",
        "turn1": "healthtech companies in Europe",
        "turn2": "hiring ML engineers",
        "expected": {
            "anchor_changed": False,
            "blocked_candidate": "Machine Learning",
        }
    },
    2: {
        "name": "Explicit switch SHOULD change industry",
        "turn1": "fintech companies in Amsterdam",
        "turn2": "switch to biotech instead",
        "expected": {
            "anchor_changed": True,
            "blocked_candidate": None,
        }
    },
    3: {
        "name": "Skills should NOT change industry",
        "turn1": "fintech companies hiring",
        "turn2": "python kubernetes experience",
        "expected": {
            "anchor_changed": False,
            "blocked_candidate": None,  # Skills shouldn't extract as industry
        }
    },
    4: {
        "name": "New search (no anchor)",
        "turn1": "AI startups in Berlin",
        "turn2": None,
        "expected": {
            "anchor_changed": False,
            "intent": "new_search",
        }
    },
    5: {
        "name": "Location change should NOT affect industry",
        "turn1": "healthtech companies in Amsterdam",
        "turn2": "what about London instead",
        "expected": {
            "anchor_changed": False,
        }
    },
    # ========================================================================
    # LOCATION ANCHOR SCENARIOS
    # ========================================================================
    6: {
        "name": "Location stays on refinement (skills only)",
        "turn1": "fintech companies in Amsterdam",
        "turn2": "python kubernetes experience",
        "expected": {
            "anchor_changed": False,
            "location_changed": False,
        }
    },
    7: {
        "name": "Explicit location switch SHOULD change location",
        "turn1": "fintech companies in Amsterdam",
        "turn2": "switch to India instead",
        "expected": {
            "anchor_changed": False,  # Industry stays
            "location_changed": True,  # Location changes
        }
    },
    8: {
        "name": "Implicit location mention should NOT change anchor",
        "turn1": "fintech companies in Amsterdam",
        "turn2": "companies in India",
        "expected": {
            "anchor_changed": False,
            "location_changed": False,  # No explicit switch = anchor locked
        }
    },
    9: {
        "name": "New search with BOTH industry and location",
        "turn1": "fintech companies in Amsterdam",
        "turn2": "biotech in Singapore",
        "expected": {
            "anchor_changed": True,   # Both change = new search
            "location_changed": True,
        }
    },
    # ========================================================================
    # REGRESSION: Remote/unknown terms should NOT overwrite location anchor
    # ========================================================================
    10: {
        "name": "Remote does NOT overwrite location anchor",
        "turn1": "fintech in Netherlands",
        "turn2": "remote only",
        "expected": {
            "anchor_changed": False,
            "location_changed": False,  # "remote" is work_mode, not location
        }
    },
    11: {
        "name": "Unknown geo term does NOT overwrite location anchor",
        "turn1": "fintech in Netherlands",
        "turn2": "companies in DACH region",
        "expected": {
            "anchor_changed": False,
            "location_changed": False,  # "DACH" is not in ontology, should not become anchor
        }
    },
}


def create_minimal_state(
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


def is_json_safe(obj: Any) -> bool:
    """Check if object is JSON serializable."""
    try:
        json.dumps(obj)
        return True
    except (TypeError, ValueError):
        return False


def print_divider(char: str = "─", width: int = 70):
    print(char * width)


def print_header(text: str):
    print_divider("═")
    print(f"  {text}")
    print_divider("═")


def print_section(text: str):
    print(f"\n▸ {text}")
    print_divider("─", 50)


def print_report(
    turn_num: int,
    message: str,
    state: Dict[str, Any],
    previous_anchor: Optional[str] = None,
    previous_location: Optional[str] = None
):
    """Print compact debug report for a turn."""

    print_section(f"TURN {turn_num}: \"{message}\"")

    # Extract key values
    extracted = state.get("extracted_fields", {})
    normalized = state.get("normalized_fields", {})
    norm_keys = state.get("normalized_keys", {})
    norm_meta = state.get("normalization_metadata", {})
    intent_decision = norm_meta.get("intent_decision", {})
    anchor_locks = norm_meta.get("anchor_locks", {})
    sticky = state.get("active_context", {}).get("sticky_context", {})
    refinement_kw = extracted.get("refinement_keywords", [])

    # Current anchors (from sticky context after normalization)
    current_anchor = sticky.get("industry")
    current_location = sticky.get("location")

    # Determine if anchors changed
    anchor_changed = (
        previous_anchor is not None and
        current_anchor is not None and
        previous_anchor != current_anchor
    )
    location_changed = (
        previous_location is not None and
        current_location is not None and
        previous_location != current_location
    )

    # Print report
    print(f"  previous_anchor_industry    : {previous_anchor or '(none)'}")
    print(f"  previous_anchor_location    : {previous_location or '(none)'}")
    print(f"  extracted.target_industry   : {extracted.get('target_industry', '(none)')}")
    print(f"  extracted.location          : {extracted.get('location', '(none)')}")
    print()
    print(f"  anchor_locks:")
    print(f"    intent                    : {anchor_locks.get('intent', intent_decision.get('intent', '(not set)'))}")
    print(f"    industry_locked           : {anchor_locks.get('industry_locked', intent_decision.get('anchor_locked', '(not set)'))}")
    print(f"    location_locked           : {anchor_locks.get('location_locked', '(not set)')}")
    print()
    print(f"  normalized_keys.target_industry : {norm_keys.get('target_industry') or '(none)'}")
    print(f"  normalized_keys.location        : {norm_keys.get('location') or '(none)'}")
    print(f"  refinement_keywords         : {refinement_kw or '(empty)'}")
    print()

    # Anchor change indicators
    if previous_anchor:
        status = "YES ⚠️" if anchor_changed else "NO ✓"
        print(f"  industry_changed?           : {status}")
        if anchor_changed:
            print(f"    {previous_anchor} → {current_anchor}")
    else:
        print(f"  industry_changed?           : N/A (first turn)")

    if previous_location:
        status = "YES ⚠️" if location_changed else "NO ✓"
        print(f"  location_changed?           : {status}")
        if location_changed:
            print(f"    {previous_location} → {current_location}")
    else:
        print(f"  location_changed?           : N/A (first turn or no location)")

    # JSON safety check
    json_safe = is_json_safe(state)
    status = "PASS ✓" if json_safe else "FAIL ✗"
    print(f"  json_safe_check             : {status}")

    return current_anchor, current_location


async def run_extraction(state: Dict[str, Any]) -> Dict[str, Any]:
    """Run extraction node."""
    from graph.components.extraction.extraction import extract_with_gemini
    return await extract_with_gemini(state)


async def run_normalization(state: Dict[str, Any]) -> Dict[str, Any]:
    """Run normalization node."""
    from graph.components.normalization.normalization import normalize_fields
    return await normalize_fields(state)


async def run_context_memory(state: Dict[str, Any]) -> Dict[str, Any]:
    """Run context memory node (optional)."""
    from graph.components.context_memory.context_memory import update_context_memory
    return await update_context_memory(state)


async def run_scenario(
    session_id: str,
    turn1: str,
    turn2: Optional[str] = None,
    include_memory: bool = False,
    verbose: bool = False
):
    """Run a complete scenario through extract → normalize pipeline."""

    # Initialize ontology cache
    from core.ontology_cache import init_ontology_cache
    print("Initializing ontology cache...")
    init_ontology_cache()
    print("Ontology cache ready.\n")

    # === TURN 1 ===
    print_header(f"SESSION: {session_id}")

    state1 = create_minimal_state(session_id, turn1, turn_count=1)

    print("\n[Running extraction...]")
    state1 = await run_extraction(state1)

    print("[Running normalization...]")
    state1 = await run_normalization(state1)

    if include_memory:
        print("[Running context memory...]")
        state1 = await run_context_memory(state1)

    anchor1, location1 = print_report(1, turn1, state1)

    if verbose:
        print("\n[Full extracted_fields]:")
        print(json.dumps(state1.get("extracted_fields", {}), indent=2, default=str))

    # === TURN 2 (if provided) ===
    if turn2:
        state2 = create_minimal_state(session_id, turn2, turn_count=2, previous_state=state1)

        print("\n[Running extraction...]")
        state2 = await run_extraction(state2)

        print("[Running normalization...]")
        state2 = await run_normalization(state2)

        if include_memory:
            print("[Running context memory...]")
            state2 = await run_context_memory(state2)

        anchor2, location2 = print_report(2, turn2, state2, previous_anchor=anchor1, previous_location=location1)

        if verbose:
            print("\n[Full extracted_fields]:")
            print(json.dumps(state2.get("extracted_fields", {}), indent=2, default=str))

        return state2

    return state1


def list_scenarios():
    """Print available scenarios."""
    print("\nAvailable scenarios:\n")
    for num, scenario in SCENARIOS.items():
        print(f"  {num}. {scenario['name']}")
        print(f"     Turn 1: \"{scenario['turn1']}\"")
        if scenario['turn2']:
            print(f"     Turn 2: \"{scenario['turn2']}\"")
        print()


async def main():
    parser = argparse.ArgumentParser(
        description="Debug extract → normalize pipeline",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python debug_extract_normalize.py                    # Run all scenarios
  python debug_extract_normalize.py --scenario 1      # Run scenario 1
  python debug_extract_normalize.py --list            # List scenarios
  python debug_extract_normalize.py --turn1 "fintech" --turn2 "ML jobs"
        """
    )

    parser.add_argument("--scenario", "-s", type=int, help="Run specific scenario (1-5)")
    parser.add_argument("--list", "-l", action="store_true", help="List available scenarios")
    parser.add_argument("--turn1", type=str, help="Custom turn 1 message")
    parser.add_argument("--turn2", type=str, help="Custom turn 2 message")
    parser.add_argument("--session", type=str, default="debug_session", help="Session ID")
    parser.add_argument("--memory", "-m", action="store_true", help="Include context memory node")
    parser.add_argument("--verbose", "-v", action="store_true", help="Show full extracted fields")
    parser.add_argument("--all", "-a", action="store_true", help="Run all scenarios")

    args = parser.parse_args()

    if args.list:
        list_scenarios()
        return

    # Custom scenario
    if args.turn1:
        await run_scenario(
            session_id=args.session,
            turn1=args.turn1,
            turn2=args.turn2,
            include_memory=args.memory,
            verbose=args.verbose
        )
        return

    # Specific scenario
    if args.scenario:
        if args.scenario not in SCENARIOS:
            print(f"Error: Scenario {args.scenario} not found. Use --list to see available.")
            return

        scenario = SCENARIOS[args.scenario]
        print(f"\n{'='*70}")
        print(f"SCENARIO {args.scenario}: {scenario['name']}")
        print(f"{'='*70}")

        await run_scenario(
            session_id=f"scenario_{args.scenario}",
            turn1=scenario["turn1"],
            turn2=scenario["turn2"],
            include_memory=args.memory,
            verbose=args.verbose
        )
        return

    # Run all scenarios by default (or with --all)
    print("\n" + "="*70)
    print("RUNNING ALL SCENARIOS")
    print("="*70)

    for num, scenario in SCENARIOS.items():
        print(f"\n{'─'*70}")
        print(f"SCENARIO {num}: {scenario['name']}")
        print(f"{'─'*70}")

        try:
            await run_scenario(
                session_id=f"scenario_{num}",
                turn1=scenario["turn1"],
                turn2=scenario["turn2"],
                include_memory=args.memory,
                verbose=args.verbose
            )
        except (ImportError, AttributeError, RuntimeError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; debug harness should surface expected dependency/shape errors.
            print(f"\n  ERROR: {e}")
            if args.verbose:
                import traceback
                traceback.print_exc()

        print()

    print_divider("═")
    print("All scenarios complete.")


if __name__ == "__main__":
    asyncio.run(main())
