#!/usr/bin/env python3
"""
Anchor Lock Invariant Harness

Replays normalization with mocked extraction outputs (no LLM).
Fuzzes multi-intent combinations to validate anchor-lock invariants.

Usage:
    cd backend && source venv/bin/activate
    python scripts/test_anchor_invariants.py
    python scripts/test_anchor_invariants.py --verbose
"""

import asyncio
import argparse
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

from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass
from enum import Enum


# ============================================================================
# TEST CONFIGURATION
# ============================================================================

class Intent(Enum):
    NEW_SEARCH = "new_search"
    REFINE_SEARCH = "refine_search"
    SWITCH_INDUSTRY = "switch_industry"


@dataclass
class MockExtraction:
    """Mocked extraction output for testing normalization."""
    target_industry: Optional[str] = None
    current_role: Optional[str] = None
    education: Optional[str] = None
    skills: Optional[List[str]] = None
    location: Optional[str] = None

    def to_extracted_fields(self) -> Dict[str, Any]:
        fields = {}
        if self.target_industry:
            fields["target_industry"] = self.target_industry
        if self.current_role:
            fields["current_role"] = self.current_role
        if self.education:
            fields["education"] = self.education
        if self.skills:
            fields["skills"] = self.skills
        if self.location:
            fields["location"] = self.location
        return fields


@dataclass
class AnchorState:
    """Previous anchor state for testing."""
    industry: str
    industry_key: str


@dataclass
class TestCase:
    """A single test case for anchor invariants."""
    name: str
    previous_anchor: Optional[AnchorState]
    extraction: MockExtraction
    expected_anchor_locked: bool
    expected_industry_key: str  # What normalized_keys.target_industry should be
    has_explicit_switch: bool = False


# ============================================================================
# TEST CASES: Mutations to validate anchor-lock invariants
# ============================================================================

# Seed anchors (established via previous turn)
HEALTHTECH_ANCHOR = AnchorState(industry="Digital Health & Telemedicine", industry_key="digital_health")
FINTECH_ANCHOR = AnchorState(industry="Financial Technology", industry_key="fintech")
AI_ANCHOR = AnchorState(industry="Artificial Intelligence", industry_key="artificial_intelligence")

TEST_CASES: List[TestCase] = [
    # ========================================================================
    # GROUP 1: Refinements that should NOT change anchor
    # ========================================================================
    TestCase(
        name="Role refinement with locked anchor",
        previous_anchor=HEALTHTECH_ANCHOR,
        extraction=MockExtraction(current_role="Machine Learning Engineer"),
        expected_anchor_locked=True,
        expected_industry_key="digital_health",
    ),
    TestCase(
        name="Skills refinement with locked anchor (python/k8s)",
        previous_anchor=FINTECH_ANCHOR,
        extraction=MockExtraction(skills=["Python", "Kubernetes", "Docker"]),
        expected_anchor_locked=True,
        expected_industry_key="fintech",
    ),
    TestCase(
        name="Education with locked anchor (triggers Phase 2)",
        previous_anchor=HEALTHTECH_ANCHOR,
        extraction=MockExtraction(education="Computer Science"),
        expected_anchor_locked=True,
        expected_industry_key="digital_health",
    ),
    TestCase(
        name="Role + Education with locked anchor (Phase 2 double trigger)",
        previous_anchor=FINTECH_ANCHOR,
        extraction=MockExtraction(current_role="Data Scientist", education="Statistics"),
        expected_anchor_locked=True,
        expected_industry_key="fintech",
    ),
    TestCase(
        name="Location refinement with locked anchor",
        previous_anchor=AI_ANCHOR,
        extraction=MockExtraction(location="Berlin"),
        expected_anchor_locked=True,
        expected_industry_key="artificial_intelligence",
    ),
    TestCase(
        name="Valid industry term extracted but NO explicit switch",
        previous_anchor=HEALTHTECH_ANCHOR,
        extraction=MockExtraction(target_industry="Machine Learning"),
        expected_anchor_locked=True,
        expected_industry_key="digital_health",  # Should preserve anchor
    ),
    TestCase(
        name="AI/ML industry extracted with fintech anchor (no switch)",
        previous_anchor=FINTECH_ANCHOR,
        extraction=MockExtraction(target_industry="Artificial Intelligence"),
        expected_anchor_locked=True,
        expected_industry_key="fintech",  # Should preserve anchor
    ),

    # ========================================================================
    # GROUP 2: Explicit switches that SHOULD change anchor
    # ========================================================================
    TestCase(
        name="Explicit switch to biotech",
        previous_anchor=FINTECH_ANCHOR,
        extraction=MockExtraction(target_industry="Biotechnology"),
        expected_anchor_locked=False,
        expected_industry_key="biotechnology",
        has_explicit_switch=True,
    ),
    TestCase(
        name="Explicit switch to healthcare",
        previous_anchor=AI_ANCHOR,
        extraction=MockExtraction(target_industry="Healthcare"),
        expected_anchor_locked=False,
        expected_industry_key="healthcare_social",  # Ontology maps to healthcare_social
        has_explicit_switch=True,
    ),

    # ========================================================================
    # GROUP 3: New search (no previous anchor)
    # ========================================================================
    TestCase(
        name="New search - healthtech",
        previous_anchor=None,
        extraction=MockExtraction(target_industry="healthtech"),
        expected_anchor_locked=False,
        expected_industry_key="digital_health",
    ),
    TestCase(
        name="New search - fintech with role",
        previous_anchor=None,
        extraction=MockExtraction(target_industry="fintech", current_role="Product Manager"),
        expected_anchor_locked=False,
        expected_industry_key="fintech",
    ),
    TestCase(
        name="New search - AI startups",
        previous_anchor=None,
        extraction=MockExtraction(target_industry="AI"),
        expected_anchor_locked=False,
        expected_industry_key="artificial_intelligence",
    ),

    # ========================================================================
    # GROUP 4: Edge cases
    # ========================================================================
    TestCase(
        name="Empty extraction preserves anchor via inheritance",
        previous_anchor=HEALTHTECH_ANCHOR,
        extraction=MockExtraction(),
        expected_anchor_locked=False,  # No extracted industry to lock, but...
        expected_industry_key="digital_health",  # ...still preserved via Phase 3 inheritance
    ),
    TestCase(
        name="Only skills, role infers different industry (Phase 2 bypass test)",
        previous_anchor=FINTECH_ANCHOR,
        extraction=MockExtraction(current_role="Software Engineer", skills=["Python", "AWS"]),
        expected_anchor_locked=True,
        expected_industry_key="fintech",  # Must NOT change to tech/software
    ),
]


# ============================================================================
# TEST HARNESS
# ============================================================================

def create_test_state(
    thread_id: str,
    previous_anchor: Optional[AnchorState],
    extraction: MockExtraction,
    has_explicit_switch: bool = False
) -> Dict[str, Any]:
    """Create state dict for normalization with mocked extraction."""

    # Build sticky context from previous anchor
    sticky_context = {
        "industry": previous_anchor.industry if previous_anchor else None,
        "location": None,
        "last_updated_turn": 1 if previous_anchor else None,
        "constraint_modifiers": {},
        "normalized_keys": {
            "target_industry": previous_anchor.industry_key if previous_anchor else None
        } if previous_anchor else {}
    }

    # Mock message for explicit switch detection
    current_message = "switch to biotech instead" if has_explicit_switch else "show me companies"

    state = {
        "thread_id": thread_id,
        "current_message": current_message,
        "turn_count": 2 if previous_anchor else 1,
        "extracted_fields": extraction.to_extracted_fields(),
        "raw_extractions": [],
        "extraction_metadata": {
            "intent": "search_companies",
            "confidence": 0.9,
        },
        "normalized_fields": {},
        "normalized_keys": sticky_context.get("normalized_keys", {}).copy(),
        "active_context": {
            "sticky_context": sticky_context
        },
        "conversation_context": {},
        "profile": {},
        "messages": [],
    }

    return state


async def run_normalization_only(state: Dict[str, Any]) -> Dict[str, Any]:
    """Run only the normalization node (no extraction LLM call)."""
    from graph.components.normalization.normalization import normalize_fields
    return await normalize_fields(state)


def check_invariants(
    test_case: TestCase,
    result_state: Dict[str, Any]
) -> Tuple[bool, List[str]]:
    """
    Check anchor-lock invariants.

    Returns: (passed, list of failure messages)
    """
    failures = []

    norm_meta = result_state.get("normalization_metadata", {})
    intent_decision = norm_meta.get("intent_decision", {})
    norm_keys = result_state.get("normalized_keys", {})

    # Invariant 1: anchor_locked should match expectation
    actual_locked = intent_decision.get("anchor_locked", False)
    if actual_locked != test_case.expected_anchor_locked:
        failures.append(
            f"anchor_locked: expected {test_case.expected_anchor_locked}, got {actual_locked}"
        )

    # Invariant 2: If anchor_locked=True, industry key must equal previous anchor
    if test_case.expected_anchor_locked and test_case.previous_anchor:
        actual_key = norm_keys.get("target_industry")
        expected_key = test_case.previous_anchor.industry_key
        if actual_key != expected_key:
            failures.append(
                f"ANCHOR VIOLATION: locked but industry changed from '{expected_key}' to '{actual_key}'"
            )

    # Invariant 3: Final industry key should match expectation
    actual_key = norm_keys.get("target_industry")
    if actual_key != test_case.expected_industry_key:
        failures.append(
            f"industry_key: expected '{test_case.expected_industry_key}', got '{actual_key}'"
        )

    # Invariant 4: JSON-safe output
    import json
    try:
        json.dumps(result_state)
    except (TypeError, ValueError) as e:
        failures.append(f"JSON-safe violation: {e}")

    return len(failures) == 0, failures


async def run_test_case(test_case: TestCase, verbose: bool = False) -> Tuple[bool, List[str]]:
    """Run a single test case and check invariants."""

    thread_id = f"test_{test_case.name.replace(' ', '_')[:20]}"

    state = create_test_state(
        thread_id=thread_id,
        previous_anchor=test_case.previous_anchor,
        extraction=test_case.extraction,
        has_explicit_switch=test_case.has_explicit_switch
    )

    try:
        result_state = await run_normalization_only(state)
        passed, failures = check_invariants(test_case, result_state)

        if verbose and not passed:
            print(f"\n  Debug info for '{test_case.name}':")
            intent_decision = result_state.get("normalization_metadata", {}).get("intent_decision", {})
            print(f"    intent_decision: {intent_decision}")
            print(f"    normalized_keys: {result_state.get('normalized_keys', {})}")

        return passed, failures

    except (ImportError, AttributeError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; invariant harness should surface expected dependency/shape errors.
        return False, [f"Exception: {e}"]


async def run_all_tests(verbose: bool = False):
    """Run all test cases and report results."""

    # Initialize ontology cache (required for normalization)
    from core.ontology_cache import init_ontology_cache
    print("Initializing ontology cache...")
    init_ontology_cache()
    print("Ready.\n")

    print("=" * 70)
    print("ANCHOR LOCK INVARIANT TESTS")
    print("=" * 70)

    passed = 0
    failed = 0

    for test_case in TEST_CASES:
        success, failures = await run_test_case(test_case, verbose)

        if success:
            print(f"  ✓ {test_case.name}")
            passed += 1
        else:
            print(f"  ✗ {test_case.name}")
            for f in failures:
                print(f"      → {f}")
            failed += 1

    print()
    print("=" * 70)
    print(f"RESULTS: {passed} passed, {failed} failed")
    print("=" * 70)

    if failed > 0:
        print("\nINVARIANTS VIOLATED - anchor lock not enforced correctly")
        return 1
    else:
        print("\nAll invariants satisfied ✓")
        return 0


async def main():
    parser = argparse.ArgumentParser(description="Anchor lock invariant tests")
    parser.add_argument("--verbose", "-v", action="store_true", help="Show debug info for failures")
    args = parser.parse_args()

    exit_code = await run_all_tests(verbose=args.verbose)
    sys.exit(exit_code)


if __name__ == "__main__":
    asyncio.run(main())
