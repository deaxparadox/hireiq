#!/usr/bin/env python3

"""
Single Diagnostic Test: 3-Turn Context Accumulation
Captures detailed logs at each turn to identify the exact source of truth
"""

import asyncio
from graph.state import ConversationState
from graph.workflow_refactored import get_enhanced_workflow
import logging

# Configure logging to show ALL details
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

async def diagnostic_test():
    """Run exact 3-turn sequence with detailed logging"""

    print("🔬 SINGLE DIAGNOSTIC TEST: 3-Turn Context Accumulation")
    print("=" * 80)

    # Get workflow
    workflow = await get_enhanced_workflow()
    thread_id = "diagnostic-test"
    config = {"configurable": {"thread_id": thread_id}}

    # TURN 1: Initial design search
    print("\n🔸 TURN 1: 'I'm an industrial designer. Show me product design companies'")
    print("-" * 60)

    state1 = ConversationState(
        thread_id=thread_id,
        current_message="I'm an industrial designer. Show me product design companies",
        conversation_context={},
        profile={}
    )

    result1 = await workflow.ainvoke(state1, config)

    # CAPTURE Turn 1 data
    extracted1 = result1.get('extracted_fields', {})
    current_search1 = result1.get('conversation_context', {}).get('current_search', {})

    print(f"📊 TURN 1 CAPTURE:")
    print(f"   extracted_fields: {extracted1}")
    print(f"   current_search: {current_search1}")
    print(f"   Companies found: {len(result1.get('conversation_context', {}).get('shown_companies', []))}")

    # TURN 2: Location refinement
    print("\n🔸 TURN 2: 'In Netherlands'")
    print("-" * 60)

    state2 = ConversationState(
        thread_id=thread_id,
        current_message="In Netherlands",
        conversation_context=result1.get('conversation_context', {}),
        profile=result1.get('profile', {})
    )

    result2 = await workflow.ainvoke(state2, config)

    # CAPTURE Turn 2 data
    extracted2 = result2.get('extracted_fields', {})
    current_search2 = result2.get('conversation_context', {}).get('current_search', {})

    print(f"📊 TURN 2 CAPTURE:")
    print(f"   extracted_fields: {extracted2}")
    print(f"   current_search: {current_search2}")
    print(f"   Companies found: {len(result2.get('conversation_context', {}).get('shown_companies', []))}")

    # Check if context accumulated correctly
    industry_preserved = current_search2.get('target_industry') or current_search2.get('industry')
    location_added = current_search2.get('location')
    print(f"   ✅ Industry preserved: {industry_preserved}")
    print(f"   ✅ Location added: {location_added}")

    # TURN 3: Size refinement - THE CRITICAL TURN
    print("\n🔸 TURN 3: 'Mid-sized 100-500 employees' (THE CRITICAL TURN)")
    print("-" * 60)

    state3 = ConversationState(
        thread_id=thread_id,
        current_message="Mid-sized 100-500 employees",
        conversation_context=result2.get('conversation_context', {}),
        profile=result2.get('profile', {})
    )

    result3 = await workflow.ainvoke(state3, config)

    # CAPTURE Turn 3 data - MOST CRITICAL
    extracted3 = result3.get('extracted_fields', {})
    current_search3 = result3.get('conversation_context', {}).get('current_search', {})

    print(f"📊 TURN 3 CAPTURE (CRITICAL):")
    print(f"   extracted_fields: {extracted3}")
    print(f"   current_search: {current_search3}")
    print(f"   Companies found: {len(result3.get('conversation_context', {}).get('shown_companies', []))}")

    # Critical analysis
    industry_final = current_search3.get('target_industry') or current_search3.get('industry')
    location_final = current_search3.get('location')
    size_final = current_search3.get('target_company_type') or current_search3.get('company_type')

    print(f"\n🎯 CRITICAL ANALYSIS:")
    print(f"   Expected: Industry + Location + Size")
    print(f"   Actual current_search:")
    print(f"      Industry: {industry_final}")
    print(f"      Location: {location_final}")
    print(f"      Size: {size_final}")

    # Check what search actually found
    companies = result3.get('conversation_context', {}).get('shown_companies', [])
    if companies:
        print(f"\n📈 ACTUAL SEARCH RESULTS ANALYSIS:")
        design_count = 0
        nl_count = 0

        for company in companies[:5]:  # Show first 5
            name = company.get('name', 'Unknown')
            industry = company.get('industry', 'Unknown')
            location = company.get('location', 'Unknown')
            size = company.get('employee_count', 'Unknown')

            is_design = 'design' in industry.lower() or 'industrial' in industry.lower()
            is_nl = 'netherlands' in location.lower() or 'dutch' in location.lower()

            if is_design: design_count += 1
            if is_nl: nl_count += 1

            print(f"      {name} | {industry} | {location} | {size}")

        print(f"\n   Design companies: {design_count}/{min(len(companies), 5)}")
        print(f"   Netherlands companies: {nl_count}/{min(len(companies), 5)}")

    # Final verdict
    has_all_three = bool(industry_final and location_final and size_final)
    results_match_criteria = design_count > 0 and nl_count > 0

    print(f"\n🔥 FINAL VERDICT:")
    print(f"   current_search has all 3 criteria: {'✅' if has_all_three else '❌'}")
    print(f"   Search results match criteria: {'✅' if results_match_criteria else '❌'}")

    if not has_all_three and results_match_criteria:
        print(f"   🚨 BUG CONFIRMED: Search works but current_search display is broken!")
        print(f"   🔍 Search reads criteria from SOMEWHERE ELSE than current_search")
    elif has_all_three and results_match_criteria:
        print(f"   ✅ WORKING: Both context and search results are correct")
    else:
        print(f"   ❌ BROKEN: Neither context nor search results work correctly")

if __name__ == "__main__":
    asyncio.run(diagnostic_test())