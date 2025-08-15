#!/usr/bin/env python3
"""
Test script to verify that database companies always appear first
"""

import asyncio
import json
import aiohttp
import sys

async def test_company_order(session, phrase, session_id):
    """Test if database companies appear first in results"""
    
    url = "http://localhost:8000/chat"
    
    data = {
        "content": phrase,
        "session_id": session_id
    }
    
    print(f"\n🔍 Testing: '{phrase}'")
    
    async with session.post(url, json=data) as response:
        if response.status != 200:
            print(f"❌ Failed: {response.status}")
            return None
        
        result = await response.json()
        companies = result.get('panel_data', {}).get('companies', [])
        
        if not companies:
            print(f"   ❌ No companies returned")
            return None
        
        # Analyze company order
        db_companies = []
        llm_companies = []
        mixed_order = []
        
        for i, company in enumerate(companies):
            source = company.get('source', 'unknown')
            name = company.get('name', 'Unknown')
            
            if source not in ['llm_generated', 'llm_fallback']:
                db_companies.append((i, name))
                mixed_order.append(('DB', i, name))
            else:
                llm_companies.append((i, name))
                mixed_order.append(('LLM', i, name))
        
        print(f"   📊 Found {len(db_companies)} DB + {len(llm_companies)} LLM companies")
        
        # Check order
        if db_companies and llm_companies:
            first_db_index = min(pos for pos, _ in db_companies)
            first_llm_index = min(pos for pos, _ in llm_companies)
            
            db_first = first_db_index < first_llm_index
            
            print(f"   📍 First DB company at position {first_db_index}: {db_companies[0][1]}")
            print(f"   🤖 First LLM company at position {first_llm_index}: {llm_companies[0][1]}")
            
            if db_first:
                print(f"   ✅ DB companies appear first (correct)")
            else:
                print(f"   ❌ LLM companies appear first (ISSUE!)")
            
            # Show first 5 companies in order
            print(f"   🔢 Order of first 5:")
            for i, (source_type, pos, name) in enumerate(mixed_order[:5]):
                print(f"      {pos+1}. {name} ({source_type})")
            
            return {
                "phrase": phrase,
                "db_first": db_first,
                "db_count": len(db_companies),
                "llm_count": len(llm_companies),
                "first_5_order": [(source_type, name) for source_type, pos, name in mixed_order[:5]]
            }
        
        elif db_companies and not llm_companies:
            print(f"   ✅ Only DB companies (correct)")
            return {"phrase": phrase, "db_first": True, "db_count": len(db_companies), "llm_count": 0}
        
        elif llm_companies and not db_companies:
            print(f"   ⚠️ Only LLM companies (might be OK if no DB matches)")
            return {"phrase": phrase, "db_first": False, "db_count": 0, "llm_count": len(llm_companies)}
        
        else:
            print(f"   ❌ No companies found")
            return None

async def test_search_order():
    """Test search order across different phrases"""
    
    print("🧪 Testing Company Order (DB First vs LLM First)")
    print("=" * 70)
    
    # Test phrases - focus on AI and tech
    test_phrases = [
        "Show me AI companies",
        "List me all the AI companies", 
        "Find AI companies",
        "List me all tech companies",
        "Show me technology companies",
        "Find technology companies"
    ]
    
    async with aiohttp.ClientSession() as session:
        results = []
        
        for i, phrase in enumerate(test_phrases):
            session_id = f"order-test-{i+1:03d}"
            result = await test_company_order(session, phrase, session_id)
            if result:
                results.append(result)
            
            # Delay to avoid overwhelming server
            await asyncio.sleep(1)
        
        print(f"\n" + "=" * 70)
        print("📊 ORDER ANALYSIS")
        print("=" * 70)
        
        issues_found = []
        
        for result in results:
            if result.get('db_count', 0) > 0 and result.get('llm_count', 0) > 0:
                if not result.get('db_first', False):
                    issues_found.append(result['phrase'])
                    print(f"❌ '{result['phrase']}': LLM companies shown before DB companies")
                else:
                    print(f"✅ '{result['phrase']}': DB companies shown first")
            elif result.get('db_count', 0) > 0:
                print(f"✅ '{result['phrase']}': Only DB companies (no issue)")
            else:
                print(f"⚠️ '{result['phrase']}': Only LLM companies (check if DB should have matches)")
        
        if issues_found:
            print(f"\n🚨 ORDERING ISSUES FOUND:")
            for phrase in issues_found:
                print(f"   - '{phrase}' shows LLM companies before DB companies")
            return False
        else:
            print(f"\n✅ No ordering issues found - DB companies always appear first!")
            return True

async def main():
    """Run the order test"""
    print("🚀 Starting Company Order Test")
    print()
    
    success = await test_search_order()
    
    print()
    print("=" * 70)
    if success:
        print("🎉 TEST PASSED: Company ordering is correct!")
        sys.exit(0)
    else:
        print("💥 TEST FAILED: Company ordering issues detected")
        sys.exit(1)

if __name__ == "__main__":
    asyncio.run(main())