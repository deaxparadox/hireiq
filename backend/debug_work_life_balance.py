#!/usr/bin/env python3
"""
Debug work-life balance pattern matching
"""

import sys
import os
import re

# Add the backend directory to the Python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from graph.nodes.extraction import map_to_10_dimensions

def debug_work_life_balance():
    """Debug specific work-life balance patterns"""
    
    test_cases = [
        "Find law firms with flexible remote policies.",
        "Are there companies that support parental leave and childcare?"
    ]
    
    for query in test_cases:
        print(f"🔍 Query: {query}")
        message_lower = query.lower()
        print(f"   Lowercase: {message_lower}")
        
        # Test parental leave patterns
        parental_patterns = ['parental leave', 'childcare', 'child care']
        print(f"   Parental patterns:")
        for pattern in parental_patterns:
            match = pattern in message_lower
            print(f"     - '{pattern}': {'MATCH' if match else 'NO MATCH'}")
        
        # Test flexible work patterns  
        flexible_patterns = [r'flexible.*remote', r'remote.*policies', r'flexible.*work', r'remote.*work']
        print(f"   Flexible patterns:")
        for pattern in flexible_patterns:
            match = re.search(pattern, message_lower)
            print(f"     - '{pattern}': {'MATCH' if match else 'NO MATCH'}")
        
        # Test dimension mapping
        result = map_to_10_dimensions({}, query, "search_companies")
        wlb = result.get('work_life_balance', {})
        print(f"   Work-life balance detected: {'YES' if wlb else 'NO'}")
        if wlb:
            print(f"     - Score: {wlb.get('score')}")
            print(f"     - Triggers: {wlb.get('field_triggers')}")
        
        print()

if __name__ == "__main__":
    debug_work_life_balance()