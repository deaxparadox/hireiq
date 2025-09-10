#!/usr/bin/env python3
"""
Debug specific dimension mapping issues
"""

import sys
import os
import asyncio
from typing import Dict, List, Any

# Add the backend directory to the Python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from graph.nodes.extraction import extract_with_gemini, map_to_10_dimensions
from graph.state import ConversationState

async def debug_single_query(query: str):
    """Debug a single query to see what's happening"""
    print(f"🔍 Debugging query: {query}")
    print("=" * 80)
    
    # Create mock state for extraction
    state = {
        "current_message": query,
        "thread_id": "debug_test",
        "messages": [],
        "profile": {},
        "conversation_context": {},
        "pending_profile_suggestions": [],
        "user_id": None,
        "authenticated": False,
        "turn_count": 0
    }
    
    # Run extraction
    result_state = await extract_with_gemini(state)
    
    # Extract results
    extraction_metadata = result_state.get("extraction_metadata", {})
    extracted_fields = result_state.get("extracted_fields", {})
    dimensions = result_state.get("dimensions", {})
    
    print(f"✅ Extraction Success: {extraction_metadata.get('success', False)}")
    print(f"🎯 Intent: {extraction_metadata.get('intent', 'unknown')}")
    print(f"🔢 Confidence: {extraction_metadata.get('confidence', 0.0)}")
    print(f"📊 Extracted Fields ({len(extracted_fields)}):")
    for key, value in extracted_fields.items():
        print(f"   - {key}: {value}")
    
    print(f"📐 Dimensions ({len(dimensions)}):")
    for dim_name, dim_data in dimensions.items():
        print(f"   - {dim_name}: {dim_data}")
    
    print()
    print("🔧 Manual Dimension Mapping Test:")
    manual_dimensions = map_to_10_dimensions(extracted_fields, query, extraction_metadata.get('intent', 'search_companies'))
    print(f"📐 Manual Dimensions ({len(manual_dimensions)}):")
    for dim_name, dim_data in manual_dimensions.items():
        print(f"   - {dim_name}: {dim_data}")
    
    print("\n" + "=" * 80 + "\n")

async def main():
    """Debug specific failing queries"""
    
    failing_queries = [
        "Find mission-driven healthcare companies.",
        "Show me firms with collaborative management styles.", 
        "Stable companies with no recent layoffs.",
        "Which companies are known for high-profile clients?",
        "Show me companies in finance and healthcare.",
        "Best firms for career growth and mentorship."
    ]
    
    for query in failing_queries:
        await debug_single_query(query)

if __name__ == "__main__":
    asyncio.run(main())