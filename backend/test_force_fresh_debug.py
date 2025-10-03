#!/usr/bin/env python3
"""
Quick test to validate force_fresh_search fix
"""
import asyncio
import httpx
import uuid

async def test_force_fresh_debug():
    session_id = str(uuid.uuid4())
    base_url = "http://localhost:8000"
    
    print(f"🔍 Testing force_fresh_search logs with session: {session_id}")
    
    async with httpx.AsyncClient(timeout=30.0) as client:
        # Turn 1: AI companies in Netherlands
        print("\n=== TURN 1: AI companies in Netherlands ===")
        response1 = await client.post(f"{base_url}/chat", json={
            "content": "Show me AI companies in Netherlands",
            "session_id": session_id
        })
        if response1.status_code == 200:
            result1 = response1.json()
            companies1 = result1.get("panel_data", {}).get("companies", [])
            print(f"Companies found: {len(companies1)}")
        
        # Turn 2: BESS companies (should show diagnostic logs)
        print("\n=== TURN 2: What about BESS companies ===")
        response2 = await client.post(f"{base_url}/chat", json={
            "content": "What about BESS companies",
            "session_id": session_id
        })
        if response2.status_code == 200:
            result2 = response2.json()
            companies2 = result2.get("panel_data", {}).get("companies", [])
            print(f"BESS companies found: {len(companies2)}")
            if companies2:
                locations = [c.get('location', 'Unknown') for c in companies2]
                print(f"Locations: {locations}")
                netherlands_count = sum(1 for loc in locations if 'netherlands' in loc.lower())
                print(f"Netherlands companies: {netherlands_count}/{len(companies2)}")

if __name__ == "__main__":
    asyncio.run(test_force_fresh_debug())