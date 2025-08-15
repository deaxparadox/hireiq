#!/usr/bin/env python3
"""
Test script to test individual queries and see their normalized fields
"""

import asyncio
import json
import aiohttp
import sys

async def test_individual_query(session, phrase, session_id):
    """Test a specific query and show detailed results"""
    
    url = "http://localhost:8000/chat"
    
    data = {
        "content": phrase,
        "session_id": session_id
    }
    
    print(f"\n🔍 Testing: '{phrase}'")
    print(f"   Session ID: {session_id}")
    
    async with session.post(url, json=data) as response:
        if response.status != 200:
            print(f"❌ Failed: {response.status}")
            return None
        
        result = await response.json()
        companies = result.get('panel_data', {}).get('companies', [])
        
        # Analyze company sources
        db_companies = [c for c in companies if c.get('source') not in ['llm_generated', 'llm_fallback']]
        llm_companies = [c for c in companies if c.get('source') in ['llm_generated', 'llm_fallback']]
        
        print(f"   📊 Results:")
        print(f"      Total: {len(companies)} companies")
        print(f"      Database: {len(db_companies)} companies")
        print(f"      LLM: {len(llm_companies)} companies")
        
        if db_companies:
            print(f"      📍 DB companies: {[c.get('name', 'Unknown') for c in db_companies]}")
        
        if llm_companies:
            print(f"      🤖 LLM companies: {[c.get('name', 'Unknown') for c in llm_companies[:3]]}...")
        
        # Show source distribution
        sources = [c.get('source', 'unknown') for c in companies]
        unique_sources = set(sources)
        print(f"      🔧 Sources: {unique_sources}")
        
        return {
            "phrase": phrase,
            "session_id": session_id,
            "total": len(companies),
            "db_count": len(db_companies),
            "llm_count": len(llm_companies),
            "db_companies": [c.get('name', 'Unknown') for c in db_companies],
            "sources": list(unique_sources)
        }

async def main():
    """Test individual queries"""
    
    print("🧪 Testing Individual Queries")
    print("=" * 50)
    
    # Test phrases that should find the same DB companies
    queries = [
        "Show me AI companies",
        "List me all the AI companies", 
        "Find AI companies",
        "Search for artificial intelligence companies"
    ]
    
    async with aiohttp.ClientSession() as session:
        for i, query in enumerate(queries):
            session_id = f"individual-test-{i+1:03d}"
            await test_individual_query(session, query, session_id)
            
            # Small delay to avoid overwhelming the server
            await asyncio.sleep(1)
    
    print(f"\n" + "=" * 50)
    print("🔍 Analysis:")
    print("   All queries should find DeepMind and OpenAI from database")
    print("   If any query shows 0 DB companies, there's a search logic issue")

if __name__ == "__main__":
    asyncio.run(main())