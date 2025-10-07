#!/usr/bin/env python3

"""
Quick Smoke Test Script
Tests basic extraction functionality to ensure fixes didn't break core features.
"""

import asyncio
from graph.state import ConversationState
from graph.nodes.extraction import extract_with_gemini

async def run_smoke_tests():
    """Run quick regression tests to verify core functionality"""

    print("🔥 RUNNING QUICK SMOKE TESTS")
    print("=" * 50)

    regression_tests = [
        ("Show me fintech companies", {"target_industry": "Financial Technology"}),
        ("I'm a data scientist", {"current_role": "Data Scientist"}),
        ("Show me BESS companies", {"target_industry": "Battery Energy Storage Systems"}),
        ("Looking for AI startups", {"target_industry": "Artificial Intelligence", "target_company_type": "startup"}),
    ]

    passed = 0
    failed = 0

    for i, (message, expected_fields) in enumerate(regression_tests, 1):
        print(f"\n🧪 Test {i}: '{message}'")

        try:
            # Create state and run extraction
            state = ConversationState(
                thread_id=f"smoke-test-{i}",
                current_message=message,
                conversation_context={},
                profile={}
            )

            result = await extract_with_gemini(state)
            extracted_fields = result["extracted_fields"]

            print(f"   Extracted: {extracted_fields}")
            print(f"   Expected: {expected_fields}")

            # Check each expected field
            test_passed = True
            for field, expected_value in expected_fields.items():
                actual_value = extracted_fields.get(field)
                if actual_value == expected_value:
                    print(f"   ✅ {field}: '{actual_value}' (correct)")
                else:
                    print(f"   ❌ {field}: expected '{expected_value}', got '{actual_value}'")
                    test_passed = False

            if test_passed:
                print(f"   🎉 PASSED")
                passed += 1
            else:
                print(f"   💥 FAILED")
                failed += 1

        except Exception as e:
            print(f"   💥 ERROR: {e}")
            failed += 1

    print("\n" + "=" * 50)
    print(f"🏁 SMOKE TEST RESULTS:")
    print(f"   ✅ Passed: {passed}")
    print(f"   ❌ Failed: {failed}")

    if failed == 0:
        print("   🎉 ALL TESTS PASSED - Core functionality intact!")
        return True
    else:
        print("   ⚠️  SOME TESTS FAILED - Regression detected!")
        return False

if __name__ == "__main__":
    asyncio.run(run_smoke_tests())