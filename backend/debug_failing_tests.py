#!/usr/bin/env python3
"""
Debug the specific failing dimension tests
"""

import sys
import os
import asyncio

# Add the backend directory to the Python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from graph.nodes.extraction import map_to_10_dimensions

async def debug_failing_tests():
    """Debug specific failing tests"""
    
    failing_tests = [
        {
            "id": 2,
            "query": "Find mission-driven healthcare companies.",
            "expected": ["purpose_culture", "industry_alignment"]
        },
        {
            "id": 5, 
            "query": "Which fintech firms invest in employee training?",
            "expected": ["career_growth", "industry_alignment"]
        },
        {
            "id": 11,
            "query": "AI startups with a focus on climate impact.",
            "expected": ["industry_alignment", "impact_values", "company_stability"]
        },
        {
            "id": 14,
            "query": "Best firms for career growth and mentorship.",
            "expected": ["career_growth", "leadership_management"]
        },
        {
            "id": 17,
            "query": "I mean specifically ones with strong funding.",
            "expected": ["company_stability", "growth_potential"]
        },
        {
            "id": 18,
            "query": "Find law firms with flexible remote policies.",
            "expected": ["industry_alignment", "work_life_balance", "location_flexibility"]
        },
        {
            "id": 19,
            "query": "Are there companies that support parental leave and childcare?",
            "expected": ["compensation_package", "work_life_balance"]
        },
        {
            "id": 47,
            "query": "I just want to know which companies are fun to work at.",
            "expected": ["purpose_culture", "work_life_balance"]
        }
    ]
    
    for test in failing_tests:
        print(f"🔍 Test {test['id']}: {test['query']}")
        print(f"   Expected: {test['expected']}")
        
        # Test dimension mapping
        result = map_to_10_dimensions({}, test['query'], "search_companies")
        actual = list(result.keys())
        print(f"   Actual: {actual}")
        
        missing = [dim for dim in test['expected'] if dim not in actual]
        unexpected = [dim for dim in actual if dim not in test['expected']]
        
        print(f"   Missing: {missing}")
        print(f"   Unexpected: {unexpected}")
        
        if missing:
            print(f"   🚨 Need to add patterns for: {missing}")
        
        print()

if __name__ == "__main__":
    asyncio.run(debug_failing_tests())