#!/usr/bin/env python3
"""Quick test: AI companies in London - check tier distribution"""

import asyncio
import os
import sys
import json

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from dotenv import load_dotenv
load_dotenv()

import logging
logging.basicConfig(level=logging.WARNING)
# Enable key loggers
for logger_name in ['graph.nodes.search.search_engine', 'graph.nodes.normalization']:
    logging.getLogger(logger_name).setLevel(logging.INFO)

# Initialize ontology cache (required for extraction/normalization)
from core.ontology_cache import init_ontology_cache
print("Initializing ontology cache...")
init_ontology_cache()
print("Ontology cache ready.\n")

async def main():
    print("\n" + "="*70)
    print("TEST: 'AI companies in London'")
    print("="*70)

    from graph.workflow.graph import get_enhanced_workflow
    import uuid

    thread_id = f"ai-london-{uuid.uuid4().hex[:6]}"

    state = {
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

    print("\n>>> Running workflow...")
    result = await workflow.ainvoke(state, config)

    # Get results
    query_results = result.get("query_results") or {}
    companies = query_results.get("companies", [])

    print(f"\n>>> Total companies found: {len(companies)}")

    # Tier distribution
    tier_a = [c for c in companies if c.get("tier") == "A"]
    tier_b = [c for c in companies if c.get("tier") == "B"]
    tier_c = [c for c in companies if c.get("tier") == "C"]
    no_tier = [c for c in companies if not c.get("tier")]

    print(f"\n" + "="*70)
    print("TIER DISTRIBUTION")
    print("="*70)
    print(f"Tier A (has matching jobs): {len(tier_a)}")
    print(f"Tier B (has jobs, no match): {len(tier_b)}")
    print(f"Tier C (no active jobs):    {len(tier_c)}")
    if no_tier:
        print(f"No tier assigned:           {len(no_tier)}")

    # Show Tier A companies
    if tier_a:
        print(f"\n" + "-"*70)
        print("TIER A COMPANIES (with matching jobs)")
        print("-"*70)
        for i, c in enumerate(tier_a[:5]):
            print(f"\n[{i+1}] {c.get('name', 'Unknown')}")
            print(f"    Industries: {c.get('industries', [])}")
            print(f"    Location: {c.get('location', 'N/A')}")
            print(f"    Tier reason: {c.get('tier_reason', 'N/A')}")
            if c.get('matching_jobs'):
                print(f"    Matching jobs ({len(c.get('matching_jobs', []))}):")
                for j in c.get('matching_jobs', [])[:2]:
                    print(f"      - {j.get('title', 'Unknown')}")

    # Show Tier B companies
    if tier_b:
        print(f"\n" + "-"*70)
        print("TIER B COMPANIES (has jobs but no constraint match)")
        print("-"*70)
        for i, c in enumerate(tier_b[:3]):
            print(f"\n[{i+1}] {c.get('name', 'Unknown')}")
            print(f"    Industries: {c.get('industries', [])}")
            print(f"    Tier reason: {c.get('tier_reason', 'N/A')}")

    # Show Tier C companies
    if tier_c:
        print(f"\n" + "-"*70)
        print("TIER C COMPANIES (no active jobs found)")
        print("-"*70)
        for i, c in enumerate(tier_c[:3]):
            print(f"\n[{i+1}] {c.get('name', 'Unknown')}")
            print(f"    Industries: {c.get('industries', [])}")
            print(f"    Tier reason: {c.get('tier_reason', 'N/A')}")

    # Check for ElevenLabs
    elevenlabs = [c for c in companies if 'elevenlabs' in c.get('name', '').lower() or 'eleven labs' in c.get('name', '').lower()]
    if elevenlabs:
        print(f"\n" + "="*70)
        print("🎯 ELEVENLABS FOUND!")
        print("="*70)
        for c in elevenlabs:
            print(f"Name: {c.get('name')}")
            print(f"Tier: {c.get('tier')}")
            print(f"Reason: {c.get('tier_reason')}")
            print(f"Matching jobs: {c.get('matching_jobs', [])}")
    else:
        print(f"\n⚠️ ElevenLabs not in results")

    # Show constraint strength
    norm_meta = result.get("normalization_metadata", {})
    cs = norm_meta.get("constraint_strength", {})
    if cs:
        print(f"\n" + "="*70)
        print("CONSTRAINT STRENGTH")
        print("="*70)
        for field, val in cs.items():
            print(f"  {field}: strength={val.get('strength')}, layer={val.get('layer')}, value={val.get('value')}")

    print("\n" + "="*70)
    print("TEST COMPLETE")
    print("="*70 + "\n")


if __name__ == "__main__":
    asyncio.run(main())
