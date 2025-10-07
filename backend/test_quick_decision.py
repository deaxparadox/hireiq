#!/usr/bin/env python3

"""
Quick Decision Test: Check refinement detection directly
"""

from graph.nodes.context_memory import _is_context_refinement

def test_refinement_detection():
    print("🔬 QUICK REFINEMENT DETECTION TEST")
    print("=" * 40)

    # Test case: Industrial Design -> In Netherlands
    previous_search = {"industry": "Industrial Design"}
    extracted = {"location": "Netherlands"}
    normalized = {"location": "Netherlands"}
    message = "In Netherlands"
    intent = "search_companies"
    thread_id = "test"

    print(f"Previous: {previous_search}")
    print(f"New: {extracted}")
    print(f"Message: '{message}'")

    is_refinement = _is_context_refinement(
        message, previous_search, extracted, normalized, intent, thread_id
    )

    print(f"\nRefinement detected: {is_refinement}")

    if is_refinement:
        print("✅ SHOULD MERGE - Context will be preserved")
    else:
        print("❌ WILL REPLACE - Context will be lost")

    # Test other cases
    test_cases = [
        ("Show me more", {}, {}),
        ("Mid-sized companies", {"target_company_type": "mid-sized"}, {"target_company_type": "mid-sized"}),
        ("Technology companies", {"target_industry": "Technology"}, {"target_industry": "Technology"})
    ]

    for message, extracted, normalized in test_cases:
        is_refinement = _is_context_refinement(
            message, previous_search, extracted, normalized, intent, thread_id
        )
        print(f"'{message}' -> {is_refinement}")

if __name__ == "__main__":
    test_refinement_detection()