#!/usr/bin/env python3
"""
Test script to verify consistent search behavior across different phrases
"""

import asyncio
import json
import aiohttp
import sys

async def test_search_phrase(session, phrase, session_id):
    """Test a specific search phrase"""
    
    url = "http://localhost:8000/chat"
    
    data = {
        "content": phrase,
        "session_id": session_id
    }
    
    async with session.post(url, json=data) as response:
        if response.status != 200:
            print(f"❌ Search failed for '{phrase}': {response.status}")
            return None
        
        result = await response.json()
        companies = result.get('panel_data', {}).get('companies', [])
        
        # Analyze company sources
        db_companies = [c for c in companies if c.get('source') not in ['llm_generated', 'llm_fallback']]
        llm_companies = [c for c in companies if c.get('source') in ['llm_generated', 'llm_fallback']]
        
        return {
            "phrase": phrase,
            "total": len(companies),
            "db_count": len(db_companies),
            "llm_count": len(llm_companies),
            "db_companies": [c.get('name', 'Unknown') for c in db_companies[:3]],  # First 3 DB companies
            "llm_companies": [c.get('name', 'Unknown') for c in llm_companies[:3]],  # First 3 LLM companies
            "sources": [c.get('source', 'unknown') for c in companies]
        }

async def test_search_consistency():
    """Test search consistency across different phrases"""
    
    print("🧪 Testing Search Consistency Across Different Phrases")
    print("=" * 70)
    
    # Test phrases that should behave consistently
    test_phrases = [
        "Show me AI companies",
        "List me all the AI companies", 
        "Find AI companies",
        "Search for artificial intelligence companies",
        "List me all tech companies",
        "Show me technology companies"
    ]
    
    async with aiohttp.ClientSession() as session:
        results = []
        
        for i, phrase in enumerate(test_phrases):
            session_id = f"test-consistency-{i+1:03d}"
            print(f"\nTest {i+1}: Testing '{phrase}'")
            
            result = await test_search_phrase(session, phrase, session_id)
            if result:
                results.append(result)
                print(f"   Total: {result['total']} companies")
                print(f"   Database: {result['db_count']} companies")
                print(f"   LLM: {result['llm_count']} companies")
                if result['db_companies']:
                    print(f"   DB examples: {', '.join(result['db_companies'])}")
                if result['llm_companies']:
                    print(f"   LLM examples: {', '.join(result['llm_companies'])}")
                print(f"   Sources: {set(result['sources'])}")
            else:
                print(f"   ❌ Failed to get results")
        
        print("\n" + "=" * 70)
        print("📊 CONSISTENCY ANALYSIS")
        print("=" * 70)
        
        # Analyze patterns
        ai_related = [r for r in results if 'ai' in r['phrase'].lower() or 'artificial' in r['phrase'].lower()]
        tech_related = [r for r in results if 'tech' in r['phrase'].lower()]
        
        print(f"\n🤖 AI-related searches ({len(ai_related)} tests):")
        for result in ai_related:
            db_first = result['db_count'] > 0 and (not result['llm_count'] or result['sources'][0] not in ['llm_generated', 'llm_fallback'])
            status = "✅" if db_first else "❌"
            print(f"   {status} '{result['phrase']}': {result['db_count']} DB + {result['llm_count']} LLM")
        
        print(f"\n💻 Tech-related searches ({len(tech_related)} tests):")
        for result in tech_related:
            db_first = result['db_count'] > 0 and (not result['llm_count'] or result['sources'][0] not in ['llm_generated', 'llm_fallback'])
            status = "✅" if db_first else "❌"
            print(f"   {status} '{result['phrase']}': {result['db_count']} DB + {result['llm_count']} LLM")
        
        # Check for consistency issues
        print(f"\n🔍 CONSISTENCY ISSUES:")
        issues_found = False
        
        # Check AI searches consistency
        ai_db_counts = [r['db_count'] for r in ai_related]
        if len(set(ai_db_counts)) > 1:
            print(f"   ❌ AI searches have inconsistent DB counts: {ai_db_counts}")
            issues_found = True
        
        # Check if any search shows LLM before DB
        for result in results:
            if result['db_count'] > 0 and result['llm_count'] > 0:
                # Check if first company is from LLM when DB companies exist
                first_source = result['sources'][0] if result['sources'] else 'unknown'
                if first_source in ['llm_generated', 'llm_fallback']:
                    print(f"   ❌ '{result['phrase']}': LLM companies shown before DB companies")
                    issues_found = True
        
        if not issues_found:
            print("   ✅ No consistency issues found!")
        
        return not issues_found

async def main():
    """Run the consistency test"""
    print("🚀 Starting Search Consistency Test")
    print()
    
    success = await test_search_consistency()
    
    print()
    print("=" * 70)
    if success:
        print("🎉 TEST PASSED: Search behavior is consistent!")
        sys.exit(0)
    else:
        print("💥 TEST FAILED: Search behavior inconsistencies detected")
        sys.exit(1)

if __name__ == "__main__":
    asyncio.run(main())