#!/usr/bin/env python3
"""
Debug script to check if conversation state persists between requests
"""

import asyncio
import json
import aiohttp

async def debug_state_persistence():
    """Debug state persistence between requests"""
    
    url = "http://localhost:8000/chat"
    session_id = "debug-state-001"
    
    print("🔍 Debugging State Persistence")
    print("=" * 60)
    
    async with aiohttp.ClientSession() as session:
        # Request 1: Initial search
        print("Request 1: Initial AI search")
        data1 = {
            "content": "Show me AI companies",
            "session_id": session_id
        }
        
        async with session.post(url, json=data1) as response:
            result1 = await response.json()
            companies1 = result1.get('panel_data', {}).get('companies', [])
            print(f"   Response 1: {len(companies1)} companies")
            print(f"   Panel data keys: {list(result1.get('panel_data', {}).keys())}")
            if 'panel_data' in result1:
                panel_context = result1['panel_data'].get('searchContext', {})
                print(f"   Search context: {panel_context}")
        
        print()
        
        # Request 2: Check state with different message
        print("Request 2: Check current state with general message")
        data2 = {
            "content": "What can you tell me about my search?",
            "session_id": session_id
        }
        
        async with session.post(url, json=data2) as response:
            result2 = await response.json()
            print(f"   Response 2: {result2.get('message', 'No message')[:100]}...")
            # This should reference the previous search if state persists
        
        print()
        
        # Request 3: Explicit "show more"
        print("Request 3: Explicit show more")
        data3 = {
            "content": "show me more companies",
            "session_id": session_id
        }
        
        async with session.post(url, json=data3) as response:
            result3 = await response.json()
            companies3 = result3.get('panel_data', {}).get('companies', [])
            print(f"   Response 3: {len(companies3)} companies")
            
            if companies3:
                # Check if these are different companies
                names1 = {c.get('name', '') for c in companies1}
                names3 = {c.get('name', '') for c in companies3}
                overlap = names1.intersection(names3)
                new_companies = names3 - names1
                
                print(f"   Companies from request 1: {len(names1)}")
                print(f"   Companies from request 3: {len(names3)}")
                print(f"   Overlapping companies: {len(overlap)}")
                print(f"   New companies in request 3: {len(new_companies)}")
                
                if new_companies:
                    print(f"   Examples of new companies: {list(new_companies)[:3]}")
                
                if len(companies3) > len(companies1):
                    print("   ✅ Got additional companies - state persistence working")
                    return True
                elif len(companies3) == len(companies1) and overlap == names1:
                    print("   ⚠️ Same companies returned - show more not working")
                    return False
                else:
                    print("   ❓ Unexpected result")
                    return False
            else:
                print("   ❌ No companies in response 3")
                return False

async def main():
    success = await debug_state_persistence()
    if success:
        print("\n🎉 State persistence appears to be working!")
    else:
        print("\n💥 State persistence issue detected")

if __name__ == "__main__":
    asyncio.run(main())