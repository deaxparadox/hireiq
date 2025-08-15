#!/usr/bin/env python3
"""
Test script to verify "show more" functionality after initial search
"""

import asyncio
import json
import aiohttp
import sys

async def test_show_more_functionality():
    """Test that 'show more' works after initial search"""
    
    url = "http://localhost:8000/chat"
    session_id = "test-show-more-001"
    
    print("🧪 Testing 'Show More' Functionality")
    print("=" * 60)
    
    async with aiohttp.ClientSession() as session:
        try:
            # Step 1: Initial search
            print("Step 1: Initial search for 'AI companies'")
            initial_data = {
                "content": "Show me AI companies",
                "session_id": session_id
            }
            
            async with session.post(url, json=initial_data) as response:
                if response.status != 200:
                    print(f"❌ Initial search failed with status {response.status}")
                    return False
                
                result = await response.json()
                initial_companies = result.get('panel_data', {}).get('companies', [])
                print(f"✅ Initial search returned {len(initial_companies)} companies")
                
                if len(initial_companies) == 0:
                    print("❌ No companies returned from initial search")
                    return False
            
            # Step 2: Request more companies
            print("\nStep 2: Requesting more companies")
            more_data = {
                "content": "show me more",
                "session_id": session_id
            }
            
            async with session.post(url, json=more_data) as response:
                if response.status != 200:
                    print(f"❌ Show more request failed with status {response.status}")
                    return False
                
                result = await response.json()
                more_companies = result.get('panel_data', {}).get('companies', [])
                print(f"✅ Show more returned {len(more_companies)} companies")
                
                # Check if we got additional companies
                if len(more_companies) > len(initial_companies):
                    additional_count = len(more_companies) - len(initial_companies)
                    print(f"✅ Got {additional_count} additional companies")
                    
                    # Check for LLM-generated companies
                    llm_companies = [c for c in more_companies if c.get('source') == 'llm_generated']
                    print(f"📊 LLM-generated companies in result: {len(llm_companies)}")
                    
                    # Show some company details
                    print("\n🏢 Latest Companies (last 5):")
                    for i, company in enumerate(more_companies[-5:]):
                        source = company.get('source', 'unknown')
                        name = company.get('name', 'Unknown')
                        industry = company.get('industry', 'Unknown')
                        print(f"   {len(more_companies)-4+i}. {name} ({industry}) - Source: {source}")
                    
                    print("\n✅ SHOW MORE FUNCTIONALITY WORKING!")
                    return True
                elif len(more_companies) == len(initial_companies):
                    print("⚠️ No additional companies returned - possible issue with continuation")
                    return False
                else:
                    print("❌ Unexpected result - fewer companies returned")
                    return False
                    
        except Exception as e:
            print(f"❌ Test error: {e}")
            return False

async def main():
    """Run the show more test"""
    print("🚀 Starting 'Show More' Functionality Test")
    print()
    
    success = await test_show_more_functionality()
    
    print()
    print("=" * 60)
    if success:
        print("🎉 TEST PASSED: Show more functionality is working correctly!")
        sys.exit(0)
    else:
        print("💥 TEST FAILED: Show more functionality needs fixing")
        sys.exit(1)

if __name__ == "__main__":
    asyncio.run(main())