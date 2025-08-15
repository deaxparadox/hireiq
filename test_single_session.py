#!/usr/bin/env python3
"""
Test script to verify show more functionality works in a single session
"""

import asyncio
import json
import aiohttp
import sys

async def test_single_session():
    """Test initial search + show more in single session"""
    
    url = "http://localhost:8000/chat"
    session_id = "test-single-session-001"
    
    print("🧪 Testing Single Session: Initial + Show More")
    print("=" * 60)
    
    async with aiohttp.ClientSession() as session:
        try:
            # Step 1: Initial search
            print("Step 1: Initial search for 'AI companies'")
            data1 = {
                "content": "Show me AI companies",
                "session_id": session_id
            }
            
            async with session.post(url, json=data1) as response:
                if response.status != 200:
                    print(f"❌ Initial search failed: {response.status}")
                    return False
                
                result1 = await response.json()
                companies1 = result1.get('panel_data', {}).get('companies', [])
                total_shown_1 = result1.get('panel_data', {}).get('totalShown', 0)
                search_context_1 = result1.get('panel_data', {}).get('searchContext', {})
                
                print(f"✅ Initial search: {len(companies1)} companies")
                print(f"   Total shown: {total_shown_1}")
                print(f"   Search context: {search_context_1}")
                
                if len(companies1) == 0:
                    print("❌ No companies returned")
                    return False
            
            print()
            
            # Step 2: Show more companies
            print("Step 2: Show more companies")
            data2 = {
                "content": "show me more companies",
                "session_id": session_id
            }
            
            async with session.post(url, json=data2) as response:
                if response.status != 200:
                    print(f"❌ Show more failed: {response.status}")
                    return False
                
                result2 = await response.json()
                companies2 = result2.get('panel_data', {}).get('companies', [])
                total_shown_2 = result2.get('panel_data', {}).get('totalShown', 0)
                search_context_2 = result2.get('panel_data', {}).get('searchContext', {})
                previous_shown = result2.get('panel_data', {}).get('previouslyShown', [])
                
                print(f"✅ Show more: {len(companies2)} companies")
                print(f"   Total shown: {total_shown_2}")
                print(f"   Previously shown: {len(previous_shown)}")
                print(f"   Search context: {search_context_2}")
                
                # Check if this is correctly identified as continuation
                is_continuation = search_context_2.get('continuation', False)
                intent = search_context_2.get('intent', '')
                
                print(f"   Intent: {intent}")
                print(f"   Is continuation: {is_continuation}")
                
                # Success criteria
                if intent == "get_more_results" and is_continuation and len(companies2) > 0:
                    print("\n✅ SUCCESS: Show more functionality working correctly!")
                    print(f"   - Intent correctly detected as get_more_results")
                    print(f"   - Identified as continuation")
                    print(f"   - Returned {len(companies2)} new companies")
                    return True
                else:
                    print("\n❌ FAILURE: Show more functionality not working")
                    print(f"   - Expected intent: get_more_results, got: {intent}")
                    print(f"   - Expected continuation: True, got: {is_continuation}")
                    print(f"   - Expected companies > 0, got: {len(companies2)}")
                    return False
                    
        except Exception as e:
            print(f"❌ Test error: {e}")
            return False

async def main():
    """Run the single session test"""
    print("🚀 Starting Single Session Test")
    print()
    
    success = await test_single_session()
    
    print()
    print("=" * 60)
    if success:
        print("🎉 TEST PASSED: Show more functionality is working!")
        sys.exit(0)
    else:
        print("💥 TEST FAILED: Show more functionality needs fixing")
        sys.exit(1)

if __name__ == "__main__":
    asyncio.run(main())