#!/usr/bin/env python3
"""
Test script to verify continuation behavior and identify the issue
"""

import asyncio
import json
import aiohttp
import sys

async def test_continuation_scenario():
    """Test the specific scenario where DB companies are missed"""
    
    url = "http://localhost:8000/chat"
    session_id = "continuation-test-001"
    
    print("🧪 Testing Continuation Scenario")
    print("=" * 60)
    
    async with aiohttp.ClientSession() as session:
        try:
            # Step 1: Initial search
            print("Step 1: Initial search 'Show me AI companies'")
            data1 = {
                "content": "Show me AI companies",
                "session_id": session_id
            }
            
            async with session.post(url, json=data1) as response:
                result1 = await response.json()
                companies1 = result1.get('panel_data', {}).get('companies', [])
                db_companies1 = [c for c in companies1 if c.get('source') not in ['llm_generated', 'llm_fallback']]
                llm_companies1 = [c for c in companies1 if c.get('source') in ['llm_generated', 'llm_fallback']]
                
                print(f"   📊 Initial Results:")
                print(f"      Total: {len(companies1)} companies")
                print(f"      Database: {len(db_companies1)} companies")
                print(f"      LLM: {len(llm_companies1)} companies")
                if db_companies1:
                    print(f"      📍 DB companies: {[c.get('name') for c in db_companies1]}")
            
            await asyncio.sleep(2)  # Brief pause
            
            # Step 2: Follow up query that might trigger the issue
            print("\nStep 2: Follow-up query 'List me all the AI companies'")
            data2 = {
                "content": "List me all the AI companies",
                "session_id": session_id
            }
            
            async with session.post(url, json=data2) as response:
                result2 = await response.json()
                companies2 = result2.get('panel_data', {}).get('companies', [])
                db_companies2 = [c for c in companies2 if c.get('source') not in ['llm_generated', 'llm_fallback']]
                llm_companies2 = [c for c in companies2 if c.get('source') in ['llm_generated', 'llm_fallback']]
                search_context2 = result2.get('panel_data', {}).get('searchContext', {})
                
                print(f"   📊 Follow-up Results:")
                print(f"      Total: {len(companies2)} companies")
                print(f"      Database: {len(db_companies2)} companies")
                print(f"      LLM: {len(llm_companies2)} companies")
                print(f"      Intent: {search_context2.get('intent', 'unknown')}")
                print(f"      Continuation: {search_context2.get('continuation', False)}")
                if db_companies2:
                    print(f"      📍 DB companies: {[c.get('name') for c in db_companies2]}")
                
                # Check if this is the issue scenario
                if len(db_companies2) == 0 and len(llm_companies2) > 0:
                    print(f"\n❌ ISSUE DETECTED: Follow-up query found 0 DB companies!")
                    print(f"   Expected: 2 DB companies (DeepMind, OpenAI)")
                    print(f"   Got: 0 DB companies")
                    return False
                elif len(db_companies2) == len(db_companies1):
                    print(f"\n✅ DB companies found correctly in follow-up")
                    return True
                else:
                    print(f"\n⚠️ Unexpected DB company count change: {len(db_companies1)} → {len(db_companies2)}")
                    return False
                    
        except Exception as e:
            print(f"❌ Test error: {e}")
            return False

async def main():
    """Run the continuation test"""
    print("🚀 Starting Continuation Issue Test")
    print()
    
    success = await test_continuation_scenario()
    
    print()
    print("=" * 60)
    if success:
        print("🎉 TEST PASSED: No continuation issues detected")
        sys.exit(0)
    else:
        print("💥 TEST FAILED: Continuation issue confirmed")
        sys.exit(1)

if __name__ == "__main__":
    asyncio.run(main())