#!/usr/bin/env python3
import asyncio
import aiohttp

async def test():
    async with aiohttp.ClientSession() as session:
        try:
            async with session.post("http://localhost:8000/chat", json={
                "content": "Show me AI companies",
                "session_id": "direct-test"
            }, timeout=30) as response:
                print(f"Status: {response.status}")
                result = await response.json()
                companies = result.get('panel_data', {}).get('companies', [])
                print(f"Companies: {len(companies)}")
                for i, c in enumerate(companies[:3]):
                    name = c.get('name', 'Unknown')
                    source = c.get('source', 'unknown')
                    print(f"  {i+1}. {name} ({source})")
        except Exception as e:
            print(f"Error: {e}")

if __name__ == "__main__":
    asyncio.run(test())