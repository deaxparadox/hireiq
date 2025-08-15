#!/usr/bin/env python3
"""
Quick test to see actual company order in results
"""

import asyncio
import json
import aiohttp

async def quick_test():
    url = "http://localhost:8000/chat"
    
    tests = [
        {"phrase": "Show me AI companies", "session": "quick-1"},
        {"phrase": "List me all the AI companies", "session": "quick-2"},
        {"phrase": "List me all tech companies", "session": "quick-3"}
    ]
    
    async with aiohttp.ClientSession() as session:
        for test in tests:
            data = {
                "content": test["phrase"],
                "session_id": test["session"]
            }
            
            async with session.post(url, json=data) as response:
                result = await response.json()
                companies = result.get('panel_data', {}).get('companies', [])
                
                print(f"\n🔍 '{test['phrase']}':")
                print(f"   First 5 companies:")
                for i, company in enumerate(companies[:5]):
                    name = company.get('name', 'Unknown')
                    source = company.get('source', 'unknown')
                    source_type = 'DB' if source not in ['llm_generated', 'llm_fallback'] else 'LLM'
                    print(f"   {i+1}. {name} ({source_type})")

if __name__ == "__main__":
    asyncio.run(quick_test())