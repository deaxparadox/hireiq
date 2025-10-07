#!/usr/bin/env python3

"""
Comprehensive Context & Search Test Suite
Tests multiple scenarios to ensure context preservation and search functionality work together
"""

import asyncio
from graph.state import ConversationState
from graph.workflow_refactored import get_enhanced_workflow
import logging

# Configure logging to show context decisions
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

async def test_scenario(scenario_name, turns, expected_final_context):
    """Test a specific scenario with expected context accumulation"""

    print(f"\n🧪 SCENARIO: {scenario_name}")
    print("=" * 60)

    workflow = await get_enhanced_workflow()
    thread_id = f"test-{scenario_name.lower().replace(' ', '-')}"
    config = {"configurable": {"thread_id": thread_id}}

    current_state = ConversationState(
        thread_id=thread_id,
        current_message="",
        conversation_context={},
        profile={}
    )

    all_contexts = []
    all_companies = []

    for i, (message, expected_additions) in enumerate(turns, 1):
        print(f"\n  🔸 TURN {i}: '{message}'")
        print(f"     Expected additions: {expected_additions}")

        current_state["current_message"] = message
        result = await workflow.ainvoke(current_state, config)

        # Capture results
        extracted = result.get('extracted_fields', {})
        current_search = result.get('conversation_context', {}).get('current_search', {})
        companies = result.get('conversation_context', {}).get('shown_companies', [])

        all_contexts.append(current_search)
        all_companies.append(companies)

        print(f"     extracted_fields: {extracted}")
        print(f"     current_search: {current_search}")
        print(f"     companies_found: {len(companies)}")

        # Update state for next turn
        current_state = ConversationState(
            thread_id=thread_id,
            current_message=message,
            conversation_context=result.get('conversation_context', {}),
            profile=result.get('profile', {})
        )

    # Final analysis
    final_context = all_contexts[-1]
    final_companies = all_companies[-1]

    print(f"\n  📊 FINAL ANALYSIS:")
    print(f"     Expected context: {expected_final_context}")
    print(f"     Actual context: {final_context}")

    # Check if all expected fields are present
    context_matches = True
    for key, expected_value in expected_final_context.items():
        actual_value = final_context.get(key)
        if actual_value != expected_value:
            context_matches = False
            print(f"     ❌ Mismatch - {key}: expected '{expected_value}', got '{actual_value}'")

    if context_matches:
        print(f"     ✅ Context matches expected")
    else:
        print(f"     ❌ Context does not match expected")

    # Analyze final search results
    if final_companies:
        print(f"  📈 SEARCH RESULTS ANALYSIS:")
        design_count = 0
        nl_count = 0
        size_appropriate = 0

        for company in final_companies[:5]:  # Check first 5
            name = company.get('name', 'Unknown')
            industry = company.get('industry', 'Unknown')
            location = company.get('location', 'Unknown')
            size = company.get('employee_count', 'Unknown')

            is_design = any(keyword in industry.lower() for keyword in [
                'design', 'industrial', 'product', 'creative', 'architecture'
            ])
            is_nl = 'netherlands' in location.lower() or 'dutch' in location.lower()
            is_mid_size = isinstance(size, (int, str)) and (
                (isinstance(size, int) and 100 <= size <= 1000) or
                (isinstance(size, str) and any(x in size.lower() for x in ['100', '200', '300', '400', '500']))
            )

            if is_design: design_count += 1
            if is_nl: nl_count += 1
            if is_mid_size: size_appropriate += 1

            print(f"       {name} | {industry} | {location} | {size}")

        total = min(len(final_companies), 5)
        print(f"     Design companies: {design_count}/{total} ({design_count/total*100:.1f}%)")
        print(f"     Netherlands companies: {nl_count}/{total} ({nl_count/total*100:.1f}%)")
        print(f"     Mid-size companies: {size_appropriate}/{total} ({size_appropriate/total*100:.1f}%)")

        results_quality = "EXCELLENT" if design_count >= 3 and nl_count >= 4 else "POOR"
        print(f"     Results quality: {results_quality}")

    return context_matches, final_context, final_companies

async def run_comprehensive_tests():
    """Run multiple test scenarios"""

    print("🔬 COMPREHENSIVE CONTEXT & SEARCH TEST SUITE")
    print("=" * 80)

    # Test Scenario 1: Basic 3-turn accumulation
    scenario1_turns = [
        ("I'm an industrial designer. Show me product design companies", {"industry": "Industrial Design"}),
        ("In Netherlands", {"location": "Netherlands"}),
        ("Mid-sized 100-500 employees", {"company_type": "mid-sized"})
    ]
    scenario1_expected = {
        "industry": "Industrial Design",
        "location": "Netherlands",
        "company_type": "mid-sized"
    }

    result1 = await test_scenario(
        "Basic 3-Turn Context Accumulation",
        scenario1_turns,
        scenario1_expected
    )

    # Test Scenario 2: Different order
    scenario2_turns = [
        ("Show me companies in Netherlands", {"location": "Netherlands"}),
        ("Industrial design companies", {"industry": "Industrial Design"}),
        ("Small startups under 200 employees", {"company_type": "startup"})
    ]
    scenario2_expected = {
        "location": "Netherlands",
        "industry": "Industrial Design",
        "company_type": "startup"
    }

    result2 = await test_scenario(
        "Different Order Context Accumulation",
        scenario2_turns,
        scenario2_expected
    )

    # Test Scenario 3: Show me more pattern
    scenario3_turns = [
        ("I'm looking for fintech companies", {"industry": "Financial Technology"}),
        ("Show me more", {}),  # Should preserve fintech
        ("In London", {"location": "London"})
    ]
    scenario3_expected = {
        "industry": "Financial Technology",
        "location": "London"
    }

    result3 = await test_scenario(
        "Show Me More Pattern",
        scenario3_turns,
        scenario3_expected
    )

    # Summary
    print(f"\n🎯 TEST SUITE SUMMARY")
    print("=" * 40)

    scenarios = [
        ("Basic 3-Turn", result1[0]),
        ("Different Order", result2[0]),
        ("Show Me More", result3[0])
    ]

    passed = sum(1 for _, passed in scenarios if passed)
    total = len(scenarios)

    for name, passed in scenarios:
        status = "✅ PASS" if passed else "❌ FAIL"
        print(f"  {name}: {status}")

    print(f"\nOverall: {passed}/{total} scenarios passed ({passed/total*100:.1f}%)")

    if passed == total:
        print("🎉 ALL TESTS PASSED - Context accumulation is working correctly!")
    else:
        print("⚠️ Some tests failed - Context accumulation needs more work")

if __name__ == "__main__":
    asyncio.run(run_comprehensive_tests())