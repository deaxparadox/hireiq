#!/usr/bin/env python3
"""
Test chatbot with complex real-world scenarios
"""

import requests
import json
import uuid

BASE_URL = "http://localhost:8000"

def test_scenario(name: str, message: str, session_id: str = None):
    """Test a chat scenario"""
    if not session_id:
        session_id = str(uuid.uuid4())

    print(f"\n{'='*70}")
    print(f"  SCENARIO: {name}")
    print(f"{'='*70}")
    print(f"  User: {message}")

    # Initialize conversation
    init_response = requests.post(
        f"{BASE_URL}/chat/initialize",
        json={"session_id": session_id}
    )

    if init_response.status_code != 200:
        print(f"  ❌ Initialize failed: {init_response.status_code}")
        print(f"  Response: {init_response.text[:300]}")
        return None, session_id

    # Send message using correct field names: content and session_id
    chat_response = requests.post(
        f"{BASE_URL}/chat",
        json={
            "content": message,
            "session_id": session_id
        }
    )

    if chat_response.status_code != 200:
        print(f"  ❌ Chat failed: {chat_response.status_code}")
        print(f"  Response: {chat_response.text[:500]}")
        return None, thread_id

    result = chat_response.json()

    # Extract key info - using correct field names from API response
    response_text = result.get("message", "")[:300]
    panel_data = result.get("panel_data", {})
    companies = panel_data.get("companies", []) if panel_data else []
    extracted = result.get("extracted_fields", {})

    print(f"\n  Bot Response: {response_text}...")
    print(f"\n  Extracted entities:")
    for key, value in extracted.items():
        if value:
            print(f"    - {key}: {value}")

    print(f"\n  Companies found: {len(companies) if companies else 0}")
    if companies:
        for c in companies[:3]:
            industries = c.get('industries', ['N/A'])
            industry = industries[0] if industries else 'N/A'
            print(f"    - {c.get('name', 'Unknown')}: {industry}, {c.get('location', 'N/A')}")

    return result, session_id


if __name__ == "__main__":
    print("="*70)
    print("  CHATBOT INTEGRATION TESTS")
    print("  Testing complex real-world scenarios")
    print("="*70)

    # Test 1: Cross-border job search (Malaysia → Netherlands)
    test_scenario(
        "Cross-Border: Malaysia → Netherlands",
        "I'm a senior software engineer from Malaysia looking for English-speaking companies in Netherlands. I know Python, React, and AWS."
    )

    # Test 2: AI/ML specific search
    test_scenario(
        "AI/ML Engineer Search",
        "Show me ML engineer positions at companies working on LLMs, RAG systems, or generative AI. Remote preferred."
    )

    # Test 3: Career transition
    test_scenario(
        "Career Transition Query",
        "I'm currently a backend developer with Python and SQL skills. I want to transition to a data scientist role. What companies should I target?"
    )

    # Test 4: Regional search (DACH region)
    test_scenario(
        "DACH Region Search",
        "Find fintech companies in the DACH region hiring for product managers."
    )

    # Test 5: Emerging tech (cleantech/climate)
    test_scenario(
        "Climate Tech Search",
        "I'm passionate about sustainability. Show me cleantech or climate tech startups in Europe that need software engineers."
    )

    # Test 6: Multi-location preference
    test_scenario(
        "Multi-Location Search",
        "Looking for data engineering roles in Singapore, India or remote. Experience with Spark, Kafka, and cloud platforms."
    )

    print("\n" + "="*70)
    print("  TESTS COMPLETE")
    print("="*70)
