#!/usr/bin/env python3
"""
Constraint Strength Trace Script

Demonstrates the constraint strength system with actual query execution.
Shows logs for:
1. Cold start: visa-only query
2. Multi-turn: AI companies in London → only senior roles
"""

import asyncio
import os
import sys
import logging
import json

# Add backend to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from dotenv import load_dotenv
load_dotenv()

# Configure logging to show our traces
logging.basicConfig(
    level=logging.INFO,
    format='%(message)s'
)
logger = logging.getLogger(__name__)

# Suppress noisy loggers
for noisy in ['httpx', 'httpcore', 'urllib3', 'google', 'sentence_transformers']:
    logging.getLogger(noisy).setLevel(logging.WARNING)


async def test_visa_only_cold_start():
    """Test 1: Cold start with visa-only query"""
    print("\n" + "="*80)
    print("TEST 1: COLD START - VISA ONLY")
    print("Query: 'show me companies that sponsor visa'")
    print("="*80 + "\n")

    from graph.workflow.graph import get_enhanced_workflow
    from graph.state import ConversationState
    import uuid

    thread_id = f"visa-test-{uuid.uuid4().hex[:8]}"

    # Initialize state
    state: ConversationState = {
        "messages": [],
        "current_message": "show me companies that sponsor visa",
        "thread_id": thread_id,
        "user_id": "test-user",
        "profile": {},
        "extracted_fields": {},
        "normalized_fields": {},
        "normalization_metadata": {},
        "extraction_metadata": {},
        "active_context": {
            "sticky_context": {
                "location": None,
                "industry": None,
                "explicit_when_set": {"location": False, "industry": False}
            }
        },
        "conversation_context": {},
        "query_results": {},
        "search_completed": False,
        "workflow_step": "start"
    }

    workflow = await get_enhanced_workflow()
    config = {"configurable": {"thread_id": thread_id}}

    print(">>> Running workflow...")
    result = await workflow.ainvoke(state, config)

    # Extract and display traces
    print("\n" + "-"*60)
    print("TRACE: CONSTRAINT STRENGTH")
    print("-"*60)

    norm_meta = result.get("normalization_metadata", {})
    constraint_strength = norm_meta.get("constraint_strength", {})

    # Show visa constraint
    visa_cs = constraint_strength.get("visa", {})
    print(f"\nconstraint_strength.visa = {json.dumps(visa_cs, indent=2)}")

    # Verify it's job layer
    if visa_cs.get("layer") == "job":
        print("✅ Visa is JOB layer (not company filter)")
    else:
        print(f"❌ Visa layer is '{visa_cs.get('layer')}' (expected 'job')")

    if visa_cs.get("strength") == "MUST":
        print("✅ Visa strength is MUST")

    # Show all constraint strengths
    print("\n>>> All constraint_strength fields:")
    for field, cs in constraint_strength.items():
        print(f"  {field}: strength={cs.get('strength')}, layer={cs.get('layer')}, value={cs.get('value')}")

    # Show tier distribution
    print("\n" + "-"*60)
    print("TRACE: TIER DISTRIBUTION")
    print("-"*60)

    query_results = result.get("query_results", {})
    companies = query_results.get("companies", [])

    tier_counts = {"A": 0, "B": 0, "C": 0}
    for c in companies:
        tier = c.get("tier", "C")
        tier_counts[tier] = tier_counts.get(tier, 0) + 1

    print(f"\nTotal companies: {len(companies)}")
    print(f"Tier A: {tier_counts['A']} (has matching jobs)")
    print(f"Tier B: {tier_counts['B']} (has jobs but no match)")
    print(f"Tier C: {tier_counts['C']} (no active jobs)")

    # Show sample companies with tier_reason
    print("\n>>> Sample companies with tier_reason:")
    for i, c in enumerate(companies[:5]):
        print(f"\n  [{i+1}] {c.get('name', 'Unknown')}")
        print(f"      Tier: {c.get('tier', 'N/A')}")
        print(f"      Reason: {c.get('tier_reason', 'N/A')}")
        if c.get('matching_jobs'):
            print(f"      Matching jobs: {len(c.get('matching_jobs', []))}")

    return result


async def test_multi_turn_anchor_carryover():
    """Test 2: Multi-turn with anchor carryover"""
    print("\n" + "="*80)
    print("TEST 2: MULTI-TURN ANCHOR CARRYOVER")
    print("Turn 1: 'AI companies in London'")
    print("Turn 2: 'only senior roles'")
    print("="*80 + "\n")

    from graph.workflow.graph import get_enhanced_workflow
    from graph.state import ConversationState
    import uuid

    thread_id = f"multi-turn-{uuid.uuid4().hex[:8]}"

    # =========================================================================
    # TURN 1: AI companies in London
    # =========================================================================
    print("\n>>> TURN 1: 'AI companies in London'")
    print("-"*60)

    state: ConversationState = {
        "messages": [],
        "current_message": "AI companies in London",
        "thread_id": thread_id,
        "user_id": "test-user",
        "profile": {},
        "extracted_fields": {},
        "normalized_fields": {},
        "normalization_metadata": {},
        "extraction_metadata": {},
        "active_context": {
            "sticky_context": {
                "location": None,
                "industry": None,
                "explicit_when_set": {"location": False, "industry": False}
            }
        },
        "conversation_context": {},
        "query_results": {},
        "search_completed": False,
        "workflow_step": "start"
    }

    workflow = await get_enhanced_workflow()
    config = {"configurable": {"thread_id": thread_id}}

    result1 = await workflow.ainvoke(state, config)

    # Show Turn 1 traces
    norm_meta1 = result1.get("normalization_metadata", {})
    constraint_strength1 = norm_meta1.get("constraint_strength", {})
    active_context1 = result1.get("active_context", {})
    sticky_context1 = active_context1.get("sticky_context", {})

    print("\nTurn 1 constraint_strength:")
    for field in ["location", "target_industry"]:
        cs = constraint_strength1.get(field, {})
        print(f"  {field}: strength={cs.get('strength')}, layer={cs.get('layer')}, value={cs.get('value')}")

    print(f"\nTurn 1 sticky_context:")
    print(f"  location: {sticky_context1.get('location')}")
    print(f"  industry: {sticky_context1.get('industry')}")
    print(f"  explicit_when_set: {sticky_context1.get('explicit_when_set', {})}")

    # =========================================================================
    # TURN 2: only senior roles (refinement)
    # =========================================================================
    print("\n\n>>> TURN 2: 'only senior roles'")
    print("-"*60)

    # Build state for turn 2 - carry over context from turn 1
    state2: ConversationState = {
        "messages": result1.get("messages", []),
        "current_message": "only senior roles",
        "thread_id": thread_id,
        "user_id": "test-user",
        "profile": result1.get("profile", {}),
        "extracted_fields": {},  # Fresh extraction
        "normalized_fields": {},  # Fresh normalization
        "normalization_metadata": {},
        "extraction_metadata": {},
        "active_context": result1.get("active_context", {}),  # CARRY OVER
        "conversation_context": result1.get("conversation_context", {}),
        "query_results": {},  # Fresh search
        "search_completed": False,
        "workflow_step": "start"
    }

    result2 = await workflow.ainvoke(state2, config)

    # Show Turn 2 traces
    norm_meta2 = result2.get("normalization_metadata", {})
    constraint_strength2 = norm_meta2.get("constraint_strength", {})
    active_context2 = result2.get("active_context", {})
    sticky_context2 = active_context2.get("sticky_context", {})

    print("\n" + "-"*60)
    print("TRACE: ANCHOR CARRYOVER (Turn 2)")
    print("-"*60)

    print(f"\nexplicit_when_set persisted into turn 2:")
    ews = sticky_context2.get("explicit_when_set", {})
    print(f"  location: {ews.get('location')} {'✅' if ews.get('location') else '❌'}")
    print(f"  industry: {ews.get('industry')}")

    print(f"\nsticky_context in turn 2:")
    print(f"  location: {sticky_context2.get('location')}")
    print(f"  industry: {sticky_context2.get('industry')}")

    print("\n" + "-"*60)
    print("TRACE: CONSTRAINT STRENGTH (Turn 2)")
    print("-"*60)

    # Location should be MUST @ company
    loc_cs = constraint_strength2.get("location", {})
    print(f"\nconstraint_strength.location = {json.dumps(loc_cs, indent=2)}")
    if loc_cs.get("strength") == "MUST" and loc_cs.get("layer") == "company":
        print("✅ Location is MUST @ company (hard filter present)")
    else:
        print(f"❌ Expected MUST @ company, got {loc_cs.get('strength')} @ {loc_cs.get('layer')}")

    # Career level should be MUST @ job
    cl_cs = constraint_strength2.get("career_level", {})
    print(f"\nconstraint_strength.career_level = {json.dumps(cl_cs, indent=2)}")
    if cl_cs.get("layer") == "job":
        print("✅ Career level is JOB layer (tier matching, not company filter)")

    # Industry - MUST or PREFER based on retrieval-safe
    ind_cs = constraint_strength2.get("target_industry", {})
    print(f"\nconstraint_strength.target_industry = {json.dumps(ind_cs, indent=2)}")
    print(f"Industry resolved to: {ind_cs.get('strength')} (based on retrieval-safe check)")

    # All constraint strengths
    print("\n>>> All Turn 2 constraint_strength fields:")
    for field, cs in constraint_strength2.items():
        print(f"  {field}: strength={cs.get('strength')}, layer={cs.get('layer')}, value={cs.get('value')}")

    # Show tier distribution and sample companies
    print("\n" + "-"*60)
    print("TRACE: TIER DISTRIBUTION (Turn 2)")
    print("-"*60)

    query_results2 = result2.get("query_results", {})
    companies2 = query_results2.get("companies", [])

    tier_counts2 = {"A": 0, "B": 0, "C": 0}
    for c in companies2:
        tier = c.get("tier", "C")
        tier_counts2[tier] = tier_counts2.get(tier, 0) + 1

    print(f"\nTotal companies: {len(companies2)}")
    print(f"Tier A: {tier_counts2['A']} (has senior-level matching jobs)")
    print(f"Tier B: {tier_counts2['B']} (has jobs but no senior match)")
    print(f"Tier C: {tier_counts2['C']} (no active jobs)")

    # Show Tier A companies with matching jobs
    print("\n>>> Tier A companies with matching senior jobs:")
    tier_a_companies = [c for c in companies2 if c.get("tier") == "A"]

    for i, c in enumerate(tier_a_companies[:3]):
        print(f"\n  [{i+1}] {c.get('name', 'Unknown')}")
        print(f"      Location: {c.get('location', 'N/A')}")
        print(f"      Industry: {c.get('industries', 'N/A')}")
        print(f"      Tier: {c.get('tier')}")
        print(f"      Reason: {c.get('tier_reason', 'N/A')}")

        matching_jobs = c.get("matching_jobs", [])
        if matching_jobs:
            print(f"      Matching jobs ({len(matching_jobs)}):")
            for j, job in enumerate(matching_jobs[:2]):
                print(f"        - {job.get('title', 'Unknown Title')}")
                print(f"          Level: {job.get('career_level', 'N/A')}")
                print(f"          Visa: {job.get('visa_sponsorship', 'N/A')}")

    if not tier_a_companies:
        print("  (No Tier A companies found - showing Tier B/C samples)")
        for i, c in enumerate(companies2[:3]):
            print(f"\n  [{i+1}] {c.get('name', 'Unknown')}")
            print(f"      Tier: {c.get('tier')}")
            print(f"      Reason: {c.get('tier_reason', 'N/A')}")

    return result2


async def main():
    """Run all trace tests"""
    print("\n" + "#"*80)
    print("# CONSTRAINT STRENGTH SYSTEM - TRACE VERIFICATION")
    print("#"*80)

    # Test 1: Visa-only cold start
    await test_visa_only_cold_start()

    # Test 2: Multi-turn anchor carryover
    await test_multi_turn_anchor_carryover()

    print("\n" + "#"*80)
    print("# TRACE VERIFICATION COMPLETE")
    print("#"*80 + "\n")


if __name__ == "__main__":
    asyncio.run(main())
