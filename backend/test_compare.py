#!/usr/bin/env python3
"""
Compare search results between commits
"""
import asyncio
import logging
import json
import sys
from datetime import datetime

# Set up logging
logging.basicConfig(
    level=logging.WARNING,
    format='%(name)s - %(levelname)s - %(message)s'
)

# Suppress noisy loggers
logging.getLogger('httpx').setLevel(logging.ERROR)
logging.getLogger('httpcore').setLevel(logging.ERROR)
logging.getLogger('google').setLevel(logging.ERROR)
logging.getLogger('graph').setLevel(logging.INFO)

TEST_MESSAGE = """I am a Mechanical Engineer with a Master's degree and 12 years of experience primarily as a Quality Engineer in the medical device industry.
My background includes:
Expertise in Quality Management Systems (QMS) and regulatory compliance: ISO 13485, FDA 21 CFR, and EU MDR 2017/745.
Experience in NC & CAPA Management and advanced Root Cause Analysis (RCA) (e.g., 8D, DMAIC).
Leading Audit Management (Internal, Supplier, External) and providing audit support.
Quality Metrices and Analysis: Experienced in KPI Development & Monitoring, Data Analysis & Reporting, and calculating Cost of Poor Quality.
Process Validation (IQ, OQ, PQ) and supporting New Product Introduction (NPI).
Specific mechanical expertise from my Master's studies in welding robot repeatability tests.
Certified Lean Six Sigma Black Belt and driving Continuous Improvement initiatives.
Experience in Supplier Quality Management and managing Commercial Hold procedures.
I am currently seeking Quality Engineer roles in the Medical Device, Life Sciences, or High-Tech sectors (such as ASML). I am interested in positions focusing on:
Supplier Quality
Quality Assurance
NC/CAPA Specialist
QMS Specialist
Quality Control / Advanced Quality
Industrialization
Mechanical Manufacturing Engineering
Continuous Improvement roles."""

async def run_test():
    from graph.workflow_refactored import get_enhanced_workflow

    workflow = await get_enhanced_workflow()

    initial_state = {
        'thread_id': f'test-compare-{datetime.now().strftime("%H%M%S")}',
        'current_message': TEST_MESSAGE,
        'profile': {},
        'extracted_fields': {},
        'normalized_fields': {},
        'conversation_context': {},
        'query_results': {},
        'response_text': '',
        'messages': [],
    }

    config = {'configurable': {'thread_id': initial_state['thread_id']}}

    print(f"\n{'='*80}")
    print(f"RUNNING TEST ON COMMIT: {sys.argv[1] if len(sys.argv) > 1 else 'unknown'}")
    print(f"{'='*80}")

    result = await workflow.ainvoke(initial_state, config)

    # Print key outputs
    print("\n=== EXTRACTED FIELDS ===")
    print(json.dumps(result.get('extracted_fields', {}), indent=2, default=str))

    print("\n=== NORMALIZED FIELDS ===")
    print(json.dumps(result.get('normalized_fields', {}), indent=2, default=str))

    print("\n=== SEARCH CONTEXT (current_search) ===")
    current_search = result.get('conversation_context', {}).get('current_search', {})
    print(json.dumps(current_search, indent=2, default=str))

    print("\n=== COMPANIES FOUND ===")
    companies = result.get('query_results', {}).get('companies', [])
    print(f"Total: {len(companies)} companies")
    for i, c in enumerate(companies[:10], 1):
        print(f"  {i}. {c.get('name', 'Unknown')} - {c.get('industry', c.get('industries', 'N/A'))} - {c.get('location', 'N/A')}")

    return result

if __name__ == "__main__":
    asyncio.run(run_test())
