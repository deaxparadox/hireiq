#!/usr/bin/env python3
"""
Test script to verify LLM supplementation is working correctly
"""

import asyncio
import json
import aiohttp
import sys

async def test_search_with_llm_supplementation():
    """Test that LLM supplementation works when database returns <10 companies"""
    
    url = "http://localhost:8000/chat"
    
    # Test data - AI industry search should trigger supplementation
    test_data = {
        "content": "Show me AI companies",
        "session_id": "test-llm-supplementation-001"
    }
    
    print("🧪 Testing LLM Supplementation")
    print("=" * 60)
    print(f"Request: {test_data['content']}")
    print(f"Session: {test_data['session_id']}")
    print()
    
    async with aiohttp.ClientSession() as session:
        try:
            # Send request
            async with session.post(url, json=test_data) as response:
                if response.status == 200:
                    result = await response.json()
                    
                    print("✅ Request successful!")
                    print(f"Response: {result.get('message', 'No message')[:200]}...")
                    print()
                    
                    # Check if panel data contains companies
                    panel_data = result.get('panel_data', {})
                    companies = panel_data.get('companies', [])
                    
                    print(f"📊 Company Results:")
                    print(f"   Total companies: {len(companies)}")
                    
                    if companies:
                        # Analyze sources
                        db_companies = [c for c in companies if c.get('source') != 'llm_generated']
                        llm_companies = [c for c in companies if c.get('source') == 'llm_generated']
                        
                        print(f"   Database companies: {len(db_companies)}")
                        print(f"   LLM-generated companies: {len(llm_companies)}")
                        print()
                        
                        # Show company details
                        print("🏢 Company Details:")
                        for i, company in enumerate(companies[:5]):  # Show first 5
                            source = company.get('source', 'unknown')
                            name = company.get('name', 'Unknown')
                            industry = company.get('industry', 'Unknown')
                            print(f"   {i+1}. {name} ({industry}) - Source: {source}")
                        
                        if len(companies) > 5:
                            print(f"   ... and {len(companies) - 5} more")
                        
                        print()
                        
                        # Determine if supplementation worked
                        if len(db_companies) > 0 and len(llm_companies) > 0:
                            print("✅ LLM SUPPLEMENTATION WORKING!")
                            print(f"   Database provided {len(db_companies)} companies")
                            print(f"   LLM supplemented with {len(llm_companies)} additional companies")
                            print(f"   Total: {len(companies)} companies")
                            return True
                        elif len(db_companies) >= 10:
                            print("ℹ️  Database provided ≥10 companies, no supplementation needed")
                            return True
                        elif len(llm_companies) > 0 and len(db_companies) == 0:
                            print("✅ LLM FALLBACK WORKING!")
                            print(f"   Database returned 0 companies")
                            print(f"   LLM generated {len(llm_companies)} companies")
                            return True
                        else:
                            print("❌ LLM SUPPLEMENTATION NOT WORKING")
                            print(f"   Expected: DB companies + LLM companies = 10 total")
                            print(f"   Actual: DB={len(db_companies)}, LLM={len(llm_companies)}, Total={len(companies)}")
                            return False
                    else:
                        print("❌ No companies returned")
                        return False
                        
                else:
                    print(f"❌ Request failed with status {response.status}")
                    error_text = await response.text()
                    print(f"Error: {error_text}")
                    return False
                    
        except Exception as e:
            print(f"❌ Connection error: {e}")
            return False

async def main():
    """Run the test"""
    print("🚀 Starting LLM Supplementation Test")
    print()
    
    success = await test_search_with_llm_supplementation()
    
    print()
    print("=" * 60)
    if success:
        print("🎉 TEST PASSED: LLM supplementation is working correctly!")
        sys.exit(0)
    else:
        print("💥 TEST FAILED: LLM supplementation needs fixing")
        sys.exit(1)

if __name__ == "__main__":
    asyncio.run(main())