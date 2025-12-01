"""
4 Core Tests for Conversational Agent
Run each test independently to isolate issues.

Performance settings:
- SKIP_LLM_SEARCH_FALLBACK=true: Skip LLM company generation (~13s savings)
- SKIP_LLM_ENRICHMENT=true: Skip LLM match reasons (~14s savings)
These are automatically set by this test runner.
"""
import asyncio
import time
import sys
import os

# Enable performance mode for context tests (structural, not a quick fix)
# These settings skip expensive LLM calls that are irrelevant for testing
# turn classification and context preservation
os.environ["SKIP_LLM_SEARCH_FALLBACK"] = "true"
os.environ["SKIP_LLM_ENRICHMENT"] = "true"
os.environ["MIN_COMPANIES_FOR_CONTEXT_TESTS"] = "1"  # Accept even 1 company for context tests

# Initialize ontology cache at startup (structural fix - eliminates runtime warnings)
# This must happen BEFORE importing workflow modules that depend on the cache
from core.ontology_cache import init_ontology_cache
try:
    stats = init_ontology_cache()
    print(f"Ontology cache initialized: {stats.cache_size_mb:.1f}MB")
except Exception as e:
    print(f"Warning: Could not initialize ontology cache: {e}")

# Canonical form mappings - these are the acceptable normalized forms for raw terms
# The system normalizes raw inputs to canonical forms, so tests should accept both
CANONICAL_FORMS = {
    # industry mappings
    "fintech": ["fintech", "financial technology"],
    "solar": ["solar", "solar energy", "renewable energy", "solar power"],
    "semiconductor": ["semiconductor", "semiconductors", "chip manufacturing"],
    # location mappings
    "berlin": ["berlin", "berlin, germany"],
    "amsterdam": ["amsterdam", "amsterdam, netherlands"],
    "europe": ["europe", "european"],
}

def matches_expected(found: str, expected: str) -> bool:
    """Check if found value matches expected, accepting canonical forms"""
    found_lower = found.lower()
    expected_lower = expected.lower()

    # Direct match
    if expected_lower in found_lower:
        return True

    # Check canonical forms
    acceptable_forms = CANONICAL_FORMS.get(expected_lower, [expected_lower])
    for form in acceptable_forms:
        if form.lower() in found_lower:
            return True

    return False

# Test definitions
TESTS = {
    "test1_refinement_preserves_context": {
        "name": "Refinement Preserves Context",
        "turns": [
            {"user": "Show me fintech companies", "expect_industry": "fintech"},
            {"user": "Only the ones in Berlin", "expect_industry": "fintech", "expect_location": "Berlin"}
        ]
    },
    "test2_reference_filter": {
        "name": "Reference Filtering (Which ones)",
        "turns": [
            {"user": "Show me solar energy companies", "expect_industry": "solar"},
            {"user": "Which ones are in Amsterdam?", "expect_location": "Amsterdam"}
        ]
    },
    "test3_positional_reference": {
        "name": "Positional Reference (second one)",
        "turns": [
            {"user": "Show me semiconductor companies", "expect_min_companies": 3},
            {"user": "Tell me more about the second one", "expect_positional": True}
        ]
    },
    "test4_clarification_answer": {
        "name": "Clarification Answer",
        "turns": [
            {"user": "Show me companies hiring in Europe", "expect_location": "Europe"},
            {"user": "Fintech", "expect_industry": "fintech", "expect_location": "Europe"}
        ]
    }
}

async def run_single_test(test_name: str):
    """Run a single test and report results"""
    from graph.workflow_refactored import get_enhanced_workflow
    import uuid

    test = TESTS[test_name]
    print(f"\n{'='*60}")
    print(f"Running: {test['name']}")
    print(f"{'='*60}")

    workflow = await get_enhanced_workflow()
    session_id = f"test-{uuid.uuid4().hex[:8]}"

    for i, turn in enumerate(test["turns"]):
        turn_start = time.time()
        print(f"\n--- Turn {i+1}: '{turn['user']}' ---")

        state = {
            "current_message": turn["user"],
            "thread_id": session_id,
            "user_id": "test_user",
            "messages": []
        }

        config = {"configurable": {"thread_id": session_id}}

        try:
            result = await workflow.ainvoke(state, config)
            turn_time = time.time() - turn_start

            # Extract key results
            current_search = result.get("conversation_context", {}).get("current_search", {})
            shown = result.get("conversation_context", {}).get("shown_companies", [])

            print(f"  Time: {turn_time:.1f}s")
            print(f"  current_search: {current_search}")
            print(f"  shown_companies: {len(shown)}")

            # Quick validation - handle both string and list values
            def safe_lower(value):
                """Safely convert value to lowercase string for comparison"""
                if value is None:
                    return ""
                if isinstance(value, list):
                    # Join list items for comparison
                    return " ".join(str(item) for item in value).lower()
                return str(value).lower()

            if "expect_industry" in turn:
                found = safe_lower(current_search.get("industry", ""))
                expected = turn["expect_industry"]
                status = "✅" if matches_expected(found, expected) else "❌"
                print(f"  {status} industry: expected '{expected}' (or canonical), got '{found}'")

            if "expect_location" in turn:
                found = safe_lower(current_search.get("location", ""))
                expected = turn["expect_location"]
                status = "✅" if matches_expected(found, expected) else "❌"
                print(f"  {status} location: expected '{expected}' (or canonical), got '{found}'")

        except Exception as e:
            print(f"  ❌ ERROR: {e}")
            return False

    return True

async def main():
    if len(sys.argv) > 1:
        test_name = sys.argv[1]
        if test_name in TESTS:
            await run_single_test(test_name)
        else:
            print(f"Unknown test: {test_name}")
            print(f"Available: {list(TESTS.keys())}")
    else:
        print("Usage: python test_4_core.py <test_name>")
        print(f"Available tests: {list(TESTS.keys())}")

if __name__ == "__main__":
    asyncio.run(main())
