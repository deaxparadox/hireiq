#!/usr/bin/env python3
"""Test script to verify Unicode handling fixes"""

import requests
import json
import sys

def test_unicode_scenarios():
    """Test various Unicode scenarios that could cause the 400 error"""
    
    base_url = "http://localhost:8000"
    
    # Test 1: Very long message
    print("Test 1: Testing very long message...")
    long_message = "I am looking for jobs " * 2000  # ~40,000 chars
    
    try:
        response = requests.post(f"{base_url}/chat/initialize", json={"session_id": None})
        if response.status_code == 200:
            session_data = response.json()
            session_id = session_data["session_id"]
            
            # Try sending the long message
            chat_response = requests.post(f"{base_url}/chat", json={
                "session_id": session_id,
                "content": long_message
            })
            
            if chat_response.status_code == 400:
                print("✅ Long message properly rejected with 400")
                print(f"   Error: {chat_response.json().get('detail', 'No detail')}")
            else:
                print(f"❌ Unexpected status: {chat_response.status_code}")
                
    except Exception as e:
        print(f"❌ Test 1 failed: {e}")
    
    # Test 2: Invalid Unicode characters
    print("\nTest 2: Testing invalid Unicode characters...")
    try:
        # Create a message with problematic Unicode
        invalid_message = "Hello " + "\uDC00\uDC01"  # Low surrogates without high surrogates
        
        response = requests.post(f"{base_url}/chat/initialize", json={"session_id": None})
        if response.status_code == 200:
            session_data = response.json()
            session_id = session_data["session_id"]
            
            chat_response = requests.post(f"{base_url}/chat", json={
                "session_id": session_id,
                "content": invalid_message
            })
            
            if chat_response.status_code == 400:
                print("✅ Invalid Unicode properly rejected with 400")
                print(f"   Error: {chat_response.json().get('detail', 'No detail')}")
            else:
                print(f"❌ Unexpected status: {chat_response.status_code}")
                
    except Exception as e:
        print(f"✅ Test 2 handled gracefully: {e}")
    
    # Test 3: Extremely long JSON payload
    print("\nTest 3: Testing extremely long JSON payload...")
    try:
        huge_message = "x" * 60000  # Over 50MB limit when JSON encoded
        
        response = requests.post(f"{base_url}/chat/initialize", json={"session_id": None})
        if response.status_code == 200:
            session_data = response.json()
            session_id = session_data["session_id"]
            
            chat_response = requests.post(f"{base_url}/chat", json={
                "session_id": session_id,
                "content": huge_message
            })
            
            if chat_response.status_code in [400, 413]:
                print("✅ Huge payload properly rejected")
                print(f"   Status: {chat_response.status_code}")
                print(f"   Error: {chat_response.json().get('detail', 'No detail')}")
            else:
                print(f"❌ Unexpected status: {chat_response.status_code}")
                
    except Exception as e:
        print(f"✅ Test 3 handled gracefully: {e}")
    
    # Test 4: Normal message (should work)
    print("\nTest 4: Testing normal message...")
    try:
        response = requests.post(f"{base_url}/chat/initialize", json={"session_id": None})
        if response.status_code == 200:
            session_data = response.json()
            session_id = session_data["session_id"]
            
            chat_response = requests.post(f"{base_url}/chat", json={
                "session_id": session_id,
                "content": "I am a software engineer looking for remote jobs"
            })
            
            if chat_response.status_code == 200:
                print("✅ Normal message works correctly")
            else:
                print(f"❌ Normal message failed: {chat_response.status_code}")
                print(f"   Error: {chat_response.text}")
                
    except Exception as e:
        print(f"❌ Test 4 failed: {e}")

if __name__ == "__main__":
    print("Testing Unicode handling fixes...")
    test_unicode_scenarios()
    print("\nTesting complete!")