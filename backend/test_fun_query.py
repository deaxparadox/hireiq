#!/usr/bin/env python3
"""
Debug the specific "fun to work at" query
"""

import sys
import os
import asyncio
from typing import Dict, List, Any

# Add the backend directory to the Python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from graph.nodes.extraction import extract_with_gemini, map_to_10_dimensions

async def test_fun_query():
    """Test the specific failing fun query"""
    query = "I just want to know which companies are fun to work at."
    
    print(f"🔍 Testing query: {query}")
    print("=" * 80)
    
    # Test direct dimension mapping
    result = map_to_10_dimensions({}, query, "search_companies")
    
    # Test full extraction workflow
    print(f"\n🧪 Full Extraction Test:")
    state = {
        "current_message": query,
        "thread_id": "test_47",
        "messages": [],
        "profile": {},
        "conversation_context": {},
        "pending_profile_suggestions": [],
        "user_id": None,
        "authenticated": False,
        "turn_count": 0
    }
    
    full_result = await extract_with_gemini(state)
    print(f"✅ Full Extraction Success: {full_result.get('extraction_metadata', {}).get('success', False)}")
    print(f"🎯 Intent: {full_result.get('extraction_metadata', {}).get('intent', 'unknown')}")
    print(f"📐 Full Dimensions ({len(full_result.get('dimensions', {}))}):") 
    for dim_name, dim_data in full_result.get('dimensions', {}).items():
        print(f"   - {dim_name}: {dim_data}")
    print(f"📐 Direct Mapping Results:")
    for dim_name, dim_data in result.items():
        print(f"   - {dim_name}:")
        print(f"     * score: {dim_data.get('score')}")
        print(f"     * field_triggers: {dim_data.get('field_triggers')}")
        print(f"     * matches: {dim_data.get('matches')}")
    
    # Check if filtering condition should trigger
    if 'industry_alignment' in result and 'purpose_culture' in result:
        industry = result['industry_alignment']
        purpose = result['purpose_culture']
        print(f"\n🔍 Filtering Analysis:")
        print(f"   - Industry score: {industry.get('score')} <= 0.3? {industry.get('score', 0) <= 0.3}")
        print(f"   - Purpose score: {purpose.get('score')} >= 0.9? {purpose.get('score', 0) >= 0.9}")
        print(f"   - Industry triggers empty: {not industry.get('field_triggers')}")
        print(f"   - Purpose has triggers: {bool(purpose.get('field_triggers'))}")
        
        import re
        generic_patterns_original = [r'\w+ companies', r'\w+ firms']
        generic_patterns_escaped = [r'\\w\+ companies', r'\\w\+ firms', r'companies in \\w\+', r'firms in \\w\+']
        industry_matches = industry.get('matches', [])
        print(f"   - Industry matches: {industry_matches}")
        print(f"   - Generic patterns: {generic_patterns_escaped}")
        only_generic_original = all(any(re.search(gp, match) for gp in generic_patterns_original) for match in industry_matches) if industry_matches else False
        only_generic_escaped = all(match in generic_patterns_escaped for match in industry_matches) if industry_matches else False
        print(f"   - Only generic (original): {only_generic_original}")
        print(f"   - Only generic (escaped): {only_generic_escaped}")
        print(f"   - Should suppress industry: {industry.get('score', 0) <= 0.3 and purpose.get('score', 0) >= 0.9 and not industry.get('field_triggers') and purpose.get('field_triggers') and only_generic_escaped}")
    
    print(f"\n🔧 Patterns that should match 'fun to work':")
    patterns_to_test = [
        r'fun.*work', r'fun.*to.*work', r'fun.*workplace', r'enjoyable.*work'
    ]
    
    import re
    message_lower = query.lower()
    for pattern in patterns_to_test:
        match = re.search(pattern, message_lower)
        print(f"   - Pattern '{pattern}': {'MATCH' if match else 'NO MATCH'}")
    
    print(f"\n🔧 Expected matches:")
    print(f"   - 'fun to work' in message: {'fun to work' in message_lower}")
    print(f"   - 'fun work' in message: {'fun work' in message_lower}")
    print(f"   - 'enjoyable work' in message: {'enjoyable work' in message_lower}")

if __name__ == "__main__":
    asyncio.run(test_fun_query())