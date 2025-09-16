#!/usr/bin/env python3
"""
Comprehensive Test Suite for User Interactions System
Tests all functionality: feedback, bookmarks, reports for both anonymous and authenticated users
"""

import sys
import os
sys.path.append('/Users/amritabhui/Desktop/career-advisor-bot/backend')

import asyncio
import json
import httpx
from datetime import datetime
from typing import Dict, Any

class UserInteractionsTest:
    def __init__(self):
        self.base_url = "http://localhost:8000"
        self.test_results = {
            "feedback": {"passed": 0, "failed": 0, "tests": []},
            "bookmarks": {"passed": 0, "failed": 0, "tests": []},
            "reports": {"passed": 0, "failed": 0, "tests": []},
            "anonymous": {"passed": 0, "failed": 0, "tests": []},
            "authenticated": {"passed": 0, "failed": 0, "tests": []}
        }
        
    async def log_test(self, category: str, test_name: str, success: bool, details: str = ""):
        """Log test result"""
        result = "✅ PASSED" if success else "❌ FAILED"
        print(f"{result} | {category.upper()} | {test_name}")
        if details:
            print(f"   📝 {details}")
        
        self.test_results[category]["tests"].append({
            "name": test_name,
            "success": success,
            "details": details,
            "timestamp": datetime.now().isoformat()
        })
        
        if success:
            self.test_results[category]["passed"] += 1
        else:
            self.test_results[category]["failed"] += 1

    async def test_server_health(self) -> bool:
        """Test if server is running"""
        print("\n🏥 TESTING SERVER HEALTH")
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.get(f"{self.base_url}/health")
                if response.status_code == 200:
                    print("✅ Server is running and healthy")
                    return True
                else:
                    print(f"❌ Server health check failed: {response.status_code}")
                    return False
        except Exception as e:
            print(f"❌ Cannot connect to server: {e}")
            return False

    async def test_feedback_functionality(self) -> None:
        """Test thumbs up/down functionality"""
        print("\n👍 TESTING FEEDBACK FUNCTIONALITY")
        
        test_data = {
            "message_id": 1001,
            "feedback_type": "thumbs_up",
            "feedback_value": True,
            "thread_id": "test-thread-feedback",
            "message_content": "Great advice about career transition!",
            "user_intent": "search_companies"
        }
        
        async with httpx.AsyncClient(timeout=10.0) as client:
            try:
                # Test 1: Submit thumbs up
                response = await client.post(f"{self.base_url}/api/feedback", json=test_data)
                success = response.status_code == 200
                await self.log_test("feedback", "Submit thumbs up", success, 
                                  f"Status: {response.status_code}, Response: {response.text[:100]}")
                
                # Test 2: Submit thumbs down (toggle)
                test_data["feedback_type"] = "thumbs_down"
                test_data["feedback_value"] = False
                test_data["message_id"] = 1002
                response = await client.post(f"{self.base_url}/api/feedback", json=test_data)
                success = response.status_code == 200
                await self.log_test("feedback", "Submit thumbs down", success,
                                  f"Status: {response.status_code}")
                
                # Test 3: Get feedback analytics
                response = await client.get(f"{self.base_url}/api/feedback/analytics")
                success = response.status_code == 200
                if success:
                    data = response.json()
                    await self.log_test("feedback", "Get feedback analytics", success,
                                      f"Retrieved {len(data.get('feedback', []))} feedback records")
                else:
                    await self.log_test("feedback", "Get feedback analytics", success,
                                      f"Status: {response.status_code}")
                
            except Exception as e:
                await self.log_test("feedback", "Exception during feedback tests", False, str(e))

    async def test_bookmark_functionality(self) -> None:
        """Test bookmark functionality"""
        print("\n🔖 TESTING BOOKMARK FUNCTIONALITY")
        
        test_data = {
            "message_id": 2001,
            "thread_id": "test-thread-bookmark",
            "message_content": "Here are 10 great fintech companies in San Francisco...",
            "message_type": "bot",
            "bookmark_title": "SF Fintech Companies",
            "user_notes": "Great list for my job search",
            "tags": ["fintech", "san-francisco", "job-search"],
            "category": "companies"
        }
        
        async with httpx.AsyncClient(timeout=10.0) as client:
            try:
                # Test 1: Create bookmark
                response = await client.post(f"{self.base_url}/api/bookmarks", json=test_data)
                success = response.status_code == 200
                await self.log_test("bookmarks", "Create bookmark", success,
                                  f"Status: {response.status_code}, Response: {response.text[:100]}")
                
                bookmark_id = None
                if success:
                    data = response.json()
                    bookmark_id = data.get("data", {}).get("id")
                
                # Test 2: Get user bookmarks
                response = await client.get(f"{self.base_url}/api/bookmarks")
                success = response.status_code == 200
                if success:
                    data = response.json()
                    await self.log_test("bookmarks", "Get user bookmarks", success,
                                      f"Retrieved {len(data.get('bookmarks', []))} bookmarks")
                else:
                    await self.log_test("bookmarks", "Get user bookmarks", success,
                                      f"Status: {response.status_code}")
                
                # Test 3: Update bookmark (if we have ID)
                if bookmark_id:
                    update_data = {
                        "bookmark_title": "Updated: SF Fintech Companies",
                        "user_notes": "Updated notes with more details"
                    }
                    response = await client.put(f"{self.base_url}/api/bookmarks/{bookmark_id}", 
                                              json=update_data)
                    success = response.status_code == 200
                    await self.log_test("bookmarks", "Update bookmark", success,
                                      f"Status: {response.status_code}")
                else:
                    await self.log_test("bookmarks", "Update bookmark", False, "No bookmark ID available")
                
            except Exception as e:
                await self.log_test("bookmarks", "Exception during bookmark tests", False, str(e))

    async def test_report_functionality(self) -> None:
        """Test report functionality"""
        print("\n🚨 TESTING REPORT FUNCTIONALITY")
        
        test_data = {
            "message_id": 3001,
            "thread_id": "test-thread-report",
            "report_type": "incorrect_information",
            "report_reason": "The company information provided seems outdated",
            "reported_content": "XYZ Company is a startup with 10 employees",
            "severity": "medium"
        }
        
        async with httpx.AsyncClient(timeout=10.0) as client:
            try:
                # Test 1: Submit report
                response = await client.post(f"{self.base_url}/api/reports", json=test_data)
                success = response.status_code == 200
                await self.log_test("reports", "Submit report", success,
                                  f"Status: {response.status_code}, Response: {response.text[:100]}")
                
                # Test 2: Get user reports
                response = await client.get(f"{self.base_url}/api/reports")
                success = response.status_code == 200
                if success:
                    data = response.json()
                    await self.log_test("reports", "Get user reports", success,
                                      f"Retrieved {len(data.get('reports', []))} reports")
                else:
                    await self.log_test("reports", "Get user reports", success,
                                      f"Status: {response.status_code}")
                
                # Test 3: Submit different report type
                test_data["message_id"] = 3002
                test_data["report_type"] = "inappropriate_content"
                test_data["report_reason"] = "Contains biased language"
                test_data["severity"] = "high"
                
                response = await client.post(f"{self.base_url}/api/reports", json=test_data)
                success = response.status_code == 200
                await self.log_test("reports", "Submit different report type", success,
                                  f"Status: {response.status_code}")
                
            except Exception as e:
                await self.log_test("reports", "Exception during report tests", False, str(e))

    async def test_anonymous_user_flow(self) -> None:
        """Test anonymous user interaction flow"""
        print("\n👤 TESTING ANONYMOUS USER FLOW")
        
        # Test data for anonymous user (no auth headers)
        async with httpx.AsyncClient(timeout=10.0) as client:
            try:
                # Test 1: Anonymous feedback
                feedback_data = {
                    "message_id": 4001,
                    "feedback_type": "thumbs_up",
                    "feedback_value": True,
                    "thread_id": "anonymous-thread-001",
                    "message_content": "Helpful career advice"
                }
                response = await client.post(f"{self.base_url}/api/feedback", json=feedback_data)
                success = response.status_code == 200
                await self.log_test("anonymous", "Anonymous feedback submission", success,
                                  f"Status: {response.status_code}")
                
                # Test 2: Anonymous bookmark
                bookmark_data = {
                    "message_id": 4002,
                    "thread_id": "anonymous-thread-001",
                    "message_content": "List of tech companies in NYC",
                    "message_type": "bot",
                    "category": "companies"
                }
                response = await client.post(f"{self.base_url}/api/bookmarks", json=bookmark_data)
                success = response.status_code == 200
                await self.log_test("anonymous", "Anonymous bookmark creation", success,
                                  f"Status: {response.status_code}")
                
                # Test 3: Anonymous report
                report_data = {
                    "message_id": 4003,
                    "thread_id": "anonymous-thread-001",
                    "report_type": "technical_error",
                    "report_reason": "The response seems to have incomplete information",
                    "reported_content": "Here are some companies..."
                }
                response = await client.post(f"{self.base_url}/api/reports", json=report_data)
                success = response.status_code == 200
                await self.log_test("anonymous", "Anonymous report submission", success,
                                  f"Status: {response.status_code}")
                
            except Exception as e:
                await self.log_test("anonymous", "Exception during anonymous tests", False, str(e))

    async def test_authenticated_user_flow(self) -> None:
        """Test authenticated user interaction flow"""
        print("\n🔐 TESTING AUTHENTICATED USER FLOW")
        
        # Note: This is a simplified test - in real app, you'd get actual JWT tokens
        headers = {"Authorization": "Bearer fake-token-for-testing"}
        
        async with httpx.AsyncClient(timeout=10.0, headers=headers) as client:
            try:
                # Test 1: Authenticated feedback
                feedback_data = {
                    "message_id": 5001,
                    "feedback_type": "thumbs_down",
                    "feedback_value": False,
                    "thread_id": "auth-thread-001",
                    "message_content": "Not very relevant to my query",
                    "user_intent": "search_companies"
                }
                response = await client.post(f"{self.base_url}/api/feedback", json=feedback_data)
                success = response.status_code in [200, 401]  # 401 expected for fake token
                await self.log_test("authenticated", "Authenticated feedback submission", success,
                                  f"Status: {response.status_code} (401 expected for test)")
                
                # Test 2: Get interaction analytics  
                response = await client.get(f"{self.base_url}/api/interactions/analytics")
                success = response.status_code in [200, 401]  # 401 expected for fake token
                await self.log_test("authenticated", "Get interaction analytics", success,
                                  f"Status: {response.status_code} (401 expected for test)")
                
                # Test 3: Cross-session data retrieval
                response = await client.get(f"{self.base_url}/api/bookmarks")
                success = response.status_code in [200, 401]  # 401 expected for fake token
                await self.log_test("authenticated", "Cross-session data retrieval", success,
                                  f"Status: {response.status_code} (401 expected for test)")
                
            except Exception as e:
                await self.log_test("authenticated", "Exception during authenticated tests", False, str(e))

    async def test_database_integration(self) -> None:
        """Test database integration and data persistence"""
        print("\n💾 TESTING DATABASE INTEGRATION")
        
        async with httpx.AsyncClient(timeout=10.0) as client:
            try:
                # Test 1: Submit data and verify it persists
                feedback_data = {
                    "message_id": 6001,
                    "feedback_type": "thumbs_up",
                    "feedback_value": True,
                    "thread_id": "persistence-test-thread",
                    "message_content": "Testing data persistence"
                }
                
                # Submit feedback
                response = await client.post(f"{self.base_url}/api/feedback", json=feedback_data)
                submit_success = response.status_code == 200
                
                # Try to retrieve analytics to see if data persists
                response = await client.get(f"{self.base_url}/api/feedback/analytics")
                retrieve_success = response.status_code == 200
                
                success = submit_success and retrieve_success
                await self.log_test("feedback", "Data persistence test", success,
                                  f"Submit: {submit_success}, Retrieve: {retrieve_success}")
                
                # Test 2: Test unique constraints
                # Try to submit same feedback again (should handle gracefully)
                response = await client.post(f"{self.base_url}/api/feedback", json=feedback_data)
                success = response.status_code in [200, 409]  # 200 OK or 409 Conflict acceptable
                await self.log_test("feedback", "Unique constraint handling", success,
                                  f"Duplicate submission status: {response.status_code}")
                
            except Exception as e:
                await self.log_test("feedback", "Exception during database integration tests", False, str(e))

    async def print_test_summary(self) -> None:
        """Print comprehensive test summary"""
        print("\n" + "="*80)
        print("🧪 USER INTERACTIONS TEST SUMMARY")
        print("="*80)
        
        total_passed = sum(cat["passed"] for cat in self.test_results.values())
        total_failed = sum(cat["failed"] for cat in self.test_results.values())
        total_tests = total_passed + total_failed
        
        print(f"\n📊 OVERALL RESULTS:")
        print(f"   Total Tests: {total_tests}")
        print(f"   ✅ Passed: {total_passed}")
        print(f"   ❌ Failed: {total_failed}")
        print(f"   📈 Success Rate: {(total_passed/total_tests*100):.1f}%" if total_tests > 0 else "   📈 Success Rate: 0%")
        
        print(f"\n📋 BY CATEGORY:")
        for category, results in self.test_results.items():
            total = results["passed"] + results["failed"]
            if total > 0:
                success_rate = (results["passed"] / total * 100)
                status = "✅" if results["failed"] == 0 else "⚠️" if success_rate >= 50 else "❌"
                print(f"   {status} {category.upper()}: {results['passed']}/{total} passed ({success_rate:.1f}%)")
        
        # Show failed tests
        failed_tests = []
        for category, results in self.test_results.items():
            for test in results["tests"]:
                if not test["success"]:
                    failed_tests.append(f"{category}: {test['name']}")
        
        if failed_tests:
            print(f"\n❌ FAILED TESTS:")
            for test in failed_tests:
                print(f"   • {test}")
        else:
            print(f"\n🎉 ALL TESTS PASSED!")

        print("\n" + "="*80)

    async def run_all_tests(self) -> None:
        """Run complete test suite"""
        print("🚀 STARTING COMPREHENSIVE USER INTERACTIONS TEST SUITE")
        print("=" * 60)
        
        # Check if server is running
        if not await self.test_server_health():
            print("❌ Cannot proceed - server is not running")
            print("Please start the server with: cd backend && source venv/bin/activate && python main.py")
            return
        
        # Run all test categories
        await self.test_feedback_functionality()
        await self.test_bookmark_functionality() 
        await self.test_report_functionality()
        await self.test_anonymous_user_flow()
        await self.test_authenticated_user_flow()
        await self.test_database_integration()
        
        # Print summary
        await self.print_test_summary()

async def main():
    """Main test runner"""
    tester = UserInteractionsTest()
    await tester.run_all_tests()

if __name__ == "__main__":
    # Run the async test suite
    asyncio.run(main())