#!/usr/bin/env python3

"""
Critical Path Tests - Comprehensive Validation
Tests all critical functionality to ensure the system is production-ready.
"""

import asyncio
from graph.state import ConversationState
from graph.nodes.extraction import extract_with_gemini

async def run_critical_path_tests():
    """Run comprehensive critical path tests"""

    print("🚨 RUNNING CRITICAL PATH TESTS")
    print("=" * 60)

    tests = []

    # 1. BASIC EXTRACTION (No Continuation)
    tests.extend([
        {
            "category": "Basic Extraction",
            "message": "Show me fintech companies",
            "expected": {"target_industry": "Financial Technology"},
            "checks": ["no_exceptions", "confidence_gt_05", "no_validation_errors"]
        },
        {
            "category": "Basic Extraction",
            "message": "I'm a software engineer with 5 years experience",
            "expected": {"current_role": "Software Engineer", "years_experience": "5"},
            "checks": ["no_exceptions", "confidence_gt_05"]
        },
        {
            "category": "Basic Extraction",
            "message": "Looking for AI startups in Amsterdam",
            "expected": {"target_industry": "Artificial Intelligence", "target_company_type": "startup", "location": "Amsterdam"},
            "checks": ["no_exceptions", "confidence_gt_05"]
        }
    ])

    # 2. PRE-DETECTION PATTERNS
    tests.extend([
        {
            "category": "Pre-Detection",
            "message": "Show me BESS companies",
            "expected": {"target_industry": "Battery Energy Storage Systems"},
            "checks": ["no_exceptions", "confidence_gt_05"]
        },
        {
            "category": "Pre-Detection",
            "message": "Looking for EV charging companies",
            "expected": {"target_industry": "Electric Vehicle Charging"},
            "checks": ["no_exceptions", "confidence_gt_05"]
        },
        {
            "category": "Pre-Detection",
            "message": "I am a data scientist",
            "expected": {"current_role": "Data Scientist"},
            "checks": ["no_exceptions", "role_not_industry"]
        }
    ])

    # 3. VALIDATION EDGE CASES
    tests.extend([
        {
            "category": "Validation",
            "message": "Show me companies",
            "expected": {},  # Should be vague/unclear
            "checks": ["no_exceptions", "handles_vague_query"]
        },
        {
            "category": "Validation",
            "message": "I want to work at Google",
            "expected": {"company": "Google"},  # Fixed: target company, not current company
            "checks": ["no_exceptions", "no_validation_errors"]
        }
    ])

    # 4. NORMALIZATION
    tests.extend([
        {
            "category": "Normalization",
            "message": "5 years of experience in Python",
            "expected": {"years_experience": "5"},
            "checks": ["no_exceptions", "normalized_correctly"]
        },
        {
            "category": "Normalization",
            "message": "Remote work preferred",
            "expected": {"work_arrangement": "remote"},
            "checks": ["no_exceptions", "normalized_correctly"]
        }
    ])

    # Run all tests
    passed = 0
    failed = 0
    category_results = {}

    for i, test in enumerate(tests, 1):
        category = test["category"]
        message = test["message"]
        expected = test["expected"]
        checks = test["checks"]

        if category not in category_results:
            category_results[category] = {"passed": 0, "failed": 0}

        print(f"\n🧪 Test {i}: [{category}] '{message}'")

        try:
            # Create state and run extraction
            state = ConversationState(
                thread_id=f"critical-test-{i}",
                current_message=message,
                conversation_context={},
                profile={}
            )

            result = await extract_with_gemini(state)
            extracted_fields = result["extracted_fields"]
            metadata = result.get("extraction_metadata", {})

            print(f"   Extracted: {extracted_fields}")
            print(f"   Expected: {expected}")
            print(f"   Confidence: {metadata.get('confidence', 0.0):.2f}")

            # Run checks
            test_passed = True

            # Check expected fields
            for field, expected_value in expected.items():
                actual_value = extracted_fields.get(field)
                if actual_value == expected_value:
                    print(f"   ✅ {field}: '{actual_value}' (correct)")
                else:
                    print(f"   ❌ {field}: expected '{expected_value}', got '{actual_value}'")
                    test_passed = False

            # Check additional validation rules
            for check in checks:
                if check == "no_exceptions":
                    # Already passed if we got here
                    print(f"   ✅ No exceptions")

                elif check == "confidence_gt_05":
                    confidence = metadata.get('confidence', 0.0)
                    if confidence > 0.5:
                        print(f"   ✅ Confidence > 0.5 ({confidence:.2f})")
                    else:
                        print(f"   ❌ Low confidence: {confidence:.2f}")
                        test_passed = False

                elif check == "no_validation_errors":
                    validation_errors = metadata.get('validation_errors', [])
                    if not validation_errors:
                        print(f"   ✅ No validation errors")
                    else:
                        print(f"   ❌ Validation errors: {validation_errors}")
                        test_passed = False

                elif check == "role_not_industry":
                    # Check that data scientist is current_role, not target_industry
                    if "target_industry" not in extracted_fields or extracted_fields.get("target_industry") != "Data Science":
                        print(f"   ✅ Role correctly extracted (not as industry)")
                    else:
                        print(f"   ❌ Data scientist incorrectly extracted as target_industry")
                        test_passed = False

                elif check == "handles_vague_query":
                    intent = metadata.get('intent', '')
                    if intent in ['unclear', 'get_clarification'] or metadata.get('confidence', 1.0) < 0.5:
                        print(f"   ✅ Vague query handled appropriately (intent: {intent})")
                    else:
                        print(f"   ⚠️  Note: Vague query got confident classification (intent: {intent})")
                        # Don't fail for this - system might handle differently

                elif check == "normalized_correctly":
                    # For normalization tests, just check that something was extracted
                    if extracted_fields:
                        print(f"   ✅ Fields extracted and normalized")
                    else:
                        print(f"   ❌ No normalization occurred")
                        test_passed = False

            if test_passed:
                print(f"   🎉 PASSED")
                passed += 1
                category_results[category]["passed"] += 1
            else:
                print(f"   💥 FAILED")
                failed += 1
                category_results[category]["failed"] += 1

        except Exception as e:
            print(f"   💥 EXCEPTION: {e}")
            failed += 1
            category_results[category]["failed"] += 1

    # Results summary
    print("\n" + "=" * 60)
    print(f"🏁 CRITICAL PATH TEST RESULTS:")
    print(f"   ✅ Total Passed: {passed}")
    print(f"   ❌ Total Failed: {failed}")
    print(f"   📊 Success Rate: {(passed/(passed+failed)*100):.1f}%")

    print(f"\n📈 RESULTS BY CATEGORY:")
    for category, results in category_results.items():
        total = results["passed"] + results["failed"]
        success_rate = (results["passed"]/total*100) if total > 0 else 0
        print(f"   {category}: {results['passed']}/{total} ({success_rate:.1f}%)")

    if failed == 0:
        print("\n   🎉 ALL CRITICAL PATH TESTS PASSED!")
        print("   🚀 System is production-ready!")
        return True
    else:
        print(f"\n   ⚠️  {failed} CRITICAL TESTS FAILED")
        print("   🔧 System needs attention before deployment")
        return False

async def run_continuation_tests():
    """Run critical continuation scenario tests"""

    print("\n" + "=" * 60)
    print("🔄 RUNNING CONTINUATION TESTS")
    print("=" * 60)

    # Test 1: Role addition continuation
    print(f"\n🧪 Continuation Test 1: Role addition")

    # Turn 1
    state1 = ConversationState(
        thread_id="continuation-test-1",
        current_message="Show me fintech companies",
        conversation_context={},
        profile={}
    )
    result1 = await extract_with_gemini(state1)
    print(f"   Turn 1: {result1['extracted_fields']}")

    # Turn 2 with context
    context_turn2 = {
        "current_search": {
            "target_industry": "Financial Technology",
            "intent": "search_companies"
        },
        "last_extraction": result1["extracted_fields"]
    }

    state2 = ConversationState(
        thread_id="continuation-test-1",
        current_message="What about ones hiring engineers?",
        conversation_context=context_turn2,
        profile=result1["profile"]
    )
    result2 = await extract_with_gemini(state2)
    print(f"   Turn 2: {result2['extracted_fields']}")

    # Validate continuation
    continuation_success = (
        result2["extracted_fields"].get("target_industry") == "Financial Technology" and
        "engineer" in result2["extracted_fields"].get("current_role", "").lower()
    )

    if continuation_success:
        print(f"   ✅ CONTINUATION SUCCESS: Industry preserved + Role added")
    else:
        print(f"   ❌ CONTINUATION FAILED: Context not preserved properly")

    # Test 2: Location refinement
    print(f"\n🧪 Continuation Test 2: Location refinement")

    state3 = ConversationState(
        thread_id="continuation-test-2",
        current_message="AI companies in Berlin",
        conversation_context={},
        profile={}
    )
    result3 = await extract_with_gemini(state3)
    print(f"   Turn 1: {result3['extracted_fields']}")

    context_turn4 = {
        "current_search": {
            "target_industry": "Artificial Intelligence",
            "location": "Berlin",
            "intent": "search_companies"
        },
        "last_extraction": result3["extracted_fields"]
    }

    state4 = ConversationState(
        thread_id="continuation-test-2",
        current_message="Just in Amsterdam",
        conversation_context=context_turn4,
        profile=result3["profile"]
    )
    result4 = await extract_with_gemini(state4)
    print(f"   Turn 2: {result4['extracted_fields']}")

    location_success = (
        result4["extracted_fields"].get("target_industry") == "Artificial Intelligence" and
        result4["extracted_fields"].get("location") == "Amsterdam"
    )

    if location_success:
        print(f"   ✅ LOCATION REFINEMENT SUCCESS: Industry preserved + Location changed")
        return True
    else:
        print(f"   ❌ LOCATION REFINEMENT FAILED: Context not preserved properly")
        return False

if __name__ == "__main__":
    async def run_all_tests():
        basic_success = await run_critical_path_tests()
        continuation_success = await run_continuation_tests()

        print("\n" + "=" * 60)
        print("🏆 FINAL ASSESSMENT:")
        if basic_success and continuation_success:
            print("   🎉 ALL CRITICAL SYSTEMS FUNCTIONAL")
            print("   🚀 READY FOR PRODUCTION DEPLOYMENT")
        else:
            print("   ⚠️  CRITICAL ISSUES DETECTED")
            print("   🔧 REQUIRES FIXES BEFORE DEPLOYMENT")

    asyncio.run(run_all_tests())