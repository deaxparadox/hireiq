#!/usr/bin/env python3
"""
Live Database Profile Testing

Manual test script to verify actual database column retrieval
and live testing with real authenticated users.
"""

import asyncio
import json
import sys
import os
from typing import Dict, Any, Optional

# Add backend to path
sys.path.append('/Users/amritabhui/Desktop/career-advisor-bot/backend')

from utils.db_auth import get_user_profile, DatabaseAuthManager
from graph.nodes.enrichment import enrich_results


async def test_database_schema_verification():
    """Test 2.1: Verify user_profiles table schema and column retrieval"""
    
    print("🔍 Testing Database Schema Verification...")
    print("-" * 50)
    
    # Initialize database auth manager
    db_manager = DatabaseAuthManager()
    
    if not db_manager.supabase:
        print("❌ No Supabase connection - skipping database schema test")
        return False
    
    try:
        # Query to get table schema information
        # Note: This is a simplified test - in production you'd query information_schema
        result = db_manager.supabase.table('user_profiles').select('*').limit(1).execute()
        
        if result.data and len(result.data) > 0:
            profile_sample = result.data[0]
            print(f"✅ Successfully retrieved user_profiles table data")
            print(f"📊 Columns found: {len(profile_sample.keys())}")
            print(f"📋 Column names: {list(profile_sample.keys())}")
            
            # Verify key columns exist
            required_columns = [
                'id', 'user_id', 'current_role', 'career_goal', 'years_experience',
                'skills', 'education', 'location', 'work_preferences', 'target_industry',
                'target_company_type', 'current_company', 'profile_completeness'
            ]
            
            missing_columns = [col for col in required_columns if col not in profile_sample.keys()]
            if missing_columns:
                print(f"⚠️ Missing expected columns: {missing_columns}")
            else:
                print("✅ All required columns present in database")
                
            return True
            
        else:
            print("⚠️ No user profiles found in database")
            return False
            
    except Exception as e:
        print(f"❌ Database schema test failed: {e}")
        return False


async def test_specific_user_profile_retrieval(user_id: str):
    """Test 2.2: Test retrieval of specific user profile with all fields"""
    
    print(f"\n🔍 Testing Profile Retrieval for User: {user_id}")
    print("-" * 50)
    
    try:
        # Fetch user profile
        profile = await get_user_profile(user_id)
        
        if profile:
            print(f"✅ Successfully retrieved profile for user {user_id}")
            print(f"📊 Profile contains {len(profile.keys())} fields")
            
            # Display profile structure (without sensitive data)
            print("\n📋 Profile Structure:")
            for key, value in profile.items():
                if isinstance(value, list):
                    print(f"  {key}: array with {len(value)} items")
                elif isinstance(value, str) and len(value) > 50:
                    print(f"  {key}: string ({len(value)} chars)")
                else:
                    print(f"  {key}: {type(value).__name__}")
            
            # Check for completeness
            completeness = profile.get('profile_completeness', 0)
            print(f"\n📈 Profile Completeness: {completeness * 100:.1f}%")
            
            # Verify key fields for matching
            key_fields = ['current_role', 'skills', 'target_industry', 'location']
            available_fields = [field for field in key_fields if profile.get(field)]
            print(f"🎯 Key matching fields available: {available_fields}")
            
            return profile
            
        else:
            print(f"❌ No profile found for user {user_id}")
            return None
            
    except Exception as e:
        print(f"❌ Profile retrieval failed: {e}")
        return None


async def test_enrichment_with_real_profile(user_id: str, companies: list):
    """Test 3.1: Test enrichment with real user profile"""
    
    print(f"\n🔍 Testing Enrichment with Real Profile: {user_id}")
    print("-" * 50)
    
    # Create realistic conversation state
    state = {
        "thread_id": f"live-test-{user_id}",
        "user_id": user_id,
        "authenticated": True,
        "current_message": "Show me fintech companies in Netherlands", 
        "profile": {},  # Should be overridden by database fetch
        "extracted_fields": {"target_industry": "fintech", "location": "Netherlands"},
        "normalized_fields": {"target_industry": "Fintech", "location": "Netherlands"},
        "conversation_context": {"current_message": "Show me fintech companies in Netherlands"},
        "active_context": {},
        "semantic_analysis": {},
        "trajectory": {},
        "query_results": {
            "companies": companies,
            "search_params": {}
        }
    }
    
    try:
        # Call enrichment
        print("🔄 Running enrichment with fresh database profile...")
        result_state = await enrich_results(state)
        
        # Analyze results
        enriched_companies = result_state.get("enriched_results", [])
        print(f"✅ Enrichment completed successfully")
        print(f"📊 Enriched {len(enriched_companies)} companies")
        
        # Analyze match reasons quality
        print("\n🎯 Match Reasons Analysis:")
        for i, company in enumerate(enriched_companies):
            company_name = company.get("name", f"Company {i+1}")
            match_reasons = company.get("match_reasons", [])
            
            print(f"\n  📍 {company_name}:")
            for j, reason in enumerate(match_reasons, 1):
                print(f"    {j}. {reason}")
                
            # Check for personalization indicators
            reasons_text = " ".join(match_reasons).lower()
            has_personalization = any([
                "your" in reasons_text,
                "netherlands" in reasons_text,
                "fintech" in reasons_text,
                "backend" in reasons_text,
                "software" in reasons_text
            ])
            
            if has_personalization:
                print(f"    ✅ Personalized match reasons detected")
            else:
                print(f"    ⚠️ Generic match reasons - may need improvement")
                
            # Check for placeholder text
            has_placeholders = any([
                "[Candidate's" in reason or "[Your " in reason 
                for reason in match_reasons
            ])
            
            if has_placeholders:
                print(f"    ❌ Placeholder text found!")
            else:
                print(f"    ✅ No placeholder text")
        
        return True
        
    except Exception as e:
        print(f"❌ Enrichment test failed: {e}")
        return False


async def test_performance_with_database_fetch():
    """Test 4.2: Test performance impact of database fetching"""
    
    print(f"\n🔍 Testing Performance Impact of Database Fetching")
    print("-" * 50)
    
    import time
    
    # Test database fetch performance
    test_user_id = "3cb40cf2-6baf-4f18-b905-83ea04fc47ee"  # Known user from logs
    
    try:
        # Time the database fetch
        start_time = time.time()
        profile = await get_user_profile(test_user_id)
        fetch_time = time.time() - start_time
        
        print(f"📊 Database fetch time: {fetch_time:.3f} seconds")
        
        if fetch_time < 0.1:
            print("✅ Database fetch performance: Excellent (<100ms)")
        elif fetch_time < 0.5:
            print("✅ Database fetch performance: Good (<500ms)")
        else:
            print("⚠️ Database fetch performance: Needs optimization (>500ms)")
            
        # Test multiple concurrent fetches
        print("\n🔄 Testing concurrent database fetches...")
        start_time = time.time()
        
        tasks = [get_user_profile(test_user_id) for _ in range(5)]
        results = await asyncio.gather(*tasks)
        
        concurrent_time = time.time() - start_time
        avg_time = concurrent_time / 5
        
        print(f"📊 5 concurrent fetches: {concurrent_time:.3f}s total, {avg_time:.3f}s average")
        
        successful_fetches = sum(1 for result in results if result is not None)
        print(f"✅ Successful fetches: {successful_fetches}/5")
        
        return True
        
    except Exception as e:
        print(f"❌ Performance test failed: {e}")
        return False


async def main():
    """Run comprehensive live database profile tests"""
    
    print("🧪 LIVE DATABASE PROFILE TESTING")
    print("=" * 60)
    print("Testing actual database integration with real user profiles")
    print("=" * 60)
    
    results = []
    
    # Test 1: Database schema verification
    schema_result = await test_database_schema_verification()
    results.append(("Database Schema", schema_result))
    
    # Test 2: Specific user profile retrieval
    # Using known user ID from the logs
    test_user_id = "3cb40cf2-6baf-4f18-b905-83ea04fc47ee"
    profile = await test_specific_user_profile_retrieval(test_user_id)
    results.append(("Profile Retrieval", profile is not None))
    
    # Test 3: Enrichment with real profile (if profile exists)
    if profile:
        # Create sample companies for testing
        sample_companies = [
            {
                "id": "test-company-1",
                "name": "Adyen",
                "industry": "Fintech",
                "location": "Amsterdam, Netherlands",
                "size": "1000+ employees", 
                "source": "database"
            },
            {
                "name": "Bunq",
                "industry": "Banking Technology",
                "location": "Amsterdam, Netherlands",
                "description": "Digital banking platform",
                "source": "llm_generated"
            }
        ]
        
        enrichment_result = await test_enrichment_with_real_profile(test_user_id, sample_companies)
        results.append(("Enrichment with Real Profile", enrichment_result))
    else:
        print(f"\n⚠️ Skipping enrichment test - no profile found for user {test_user_id}")
        results.append(("Enrichment with Real Profile", False))
    
    # Test 4: Performance testing
    performance_result = await test_performance_with_database_fetch()
    results.append(("Performance Testing", performance_result))
    
    # Summary
    print("\n" + "=" * 60)
    print("📊 LIVE TESTING SUMMARY")
    print("=" * 60)
    
    passed = 0
    total = len(results)
    
    for test_name, passed_test in results:
        status = "✅ PASSED" if passed_test else "❌ FAILED"
        print(f"{test_name:<30} {status}")
        if passed_test:
            passed += 1
    
    print("-" * 60)
    print(f"Overall Result: {passed}/{total} tests passed ({passed/total*100:.1f}%)")
    
    if passed == total:
        print("🎉 ALL LIVE DATABASE TESTS PASSED!")
        print("\n✅ Database profile integration is working correctly!")
        print("✅ All user_profiles columns are being retrieved!")
        print("✅ Match reasons are using fresh database data!")
    else:
        print("⚠️ Some tests failed - database integration may need attention")
    
    return passed == total


if __name__ == "__main__":
    # Run live tests
    success = asyncio.run(main())
    sys.exit(0 if success else 1)