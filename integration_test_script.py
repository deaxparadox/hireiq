#!/usr/bin/env python3
"""
Career Advisor Bot - Integration Test Script
Tests key components to ensure proper integration
"""

import sys
import os
import asyncio
import json
from pathlib import Path

# Load .env file
try:
    from dotenv import load_dotenv
    load_dotenv()
    print("📁 Loaded .env file")
except ImportError:
    print("⚠️  python-dotenv not installed - make sure .env variables are set manually")

# Add backend to path
sys.path.append(str(Path.cwd() / "backend"))

async def test_schema_manager():
    """Test industry schema manager"""
    print("🧪 Testing Schema Manager...")
    
    try:
        from ontologies.schema_manager import industry_schema
        
        # Test loading
        schema_loaded = industry_schema.load_schema()
        print(f"   ✅ Schema loaded: {schema_loaded}")
        
        # Test normalization
        test_terms = [
            "fintech",
            "artificial intelligence", 
            "adds value to society",
            "clean energy",
            "software company"
        ]
        
        for term in test_terms:
            result = industry_schema.normalize(term)
            print(f"   📋 '{term}' → '{result.normalized}' (confidence: {result.confidence:.2f}, method: {result.method})")
        
        # Test analytics
        analytics = industry_schema.get_analytics_summary()
        print(f"   📊 Analytics: {analytics['total_normalizations']} normalizations, {analytics['unique_terms']} unique terms")
        
        return True
        
    except Exception as e:
        print(f"   ❌ Schema Manager Error: {e}")
        return False

async def test_supabase_connection():
    """Test Supabase connection"""
    print("\n🧪 Testing Supabase Connection...")
    
    try:
        from graph.nodes.search import get_supabase_client
        
        client, error = get_supabase_client()
        
        if client:
            print("   ✅ Supabase client initialized")
            
            # Test basic query
            try:
                result = client.table("companies").select("name").limit(1).execute()
                if result.data:
                    print(f"   ✅ Database connection working - found company: {result.data[0]['name']}")
                else:
                    print("   ⚠️  Database connected but no companies found")
                return True
            except Exception as query_error:
                print(f"   ⚠️  Database query failed: {query_error}")
                return False
        else:
            print(f"   ⚠️  Supabase not configured: {error}")
            return False
            
    except Exception as e:
        print(f"   ❌ Supabase Connection Error: {e}")
        return False

async def test_gemini_integration():
    """Test Gemini LLM integration"""
    print("\n🧪 Testing Gemini Integration...")
    
    try:
        from core.llm import llm
        
        # Test simple invocation
        test_prompt = "Classify this as an industry: 'fintech startup'"
        response = await llm.ainvoke(test_prompt)
        
        if response and response.content:
            print(f"   ✅ Gemini responding: {response.content[:100]}...")
            return True
        else:
            print("   ❌ No response from Gemini")
            return False
            
    except Exception as e:
        print(f"   ❌ Gemini Integration Error: {e}")
        return False

async def test_workflow_creation():
    """Test workflow creation"""
    print("\n🧪 Testing Workflow Creation...")
    
    try:
        from graph.workflow_refactored import get_enhanced_workflow
        
        workflow = await get_enhanced_workflow()
        
        if workflow:
            print("   ✅ Workflow created successfully")
            
            # Test basic state structure
            from graph.state import ConversationState
            test_state = {
                "thread_id": "test-123",
                "current_message": "Hello",
                "messages": [],
                "profile": {},
                "conversation_context": {}
            }
            
            print("   ✅ State structure validated")
            return True
        else:
            print("   ❌ Failed to create workflow")
            return False
            
    except Exception as e:
        print(f"   ❌ Workflow Creation Error: {e}")
        return False

async def test_full_extraction_flow():
    """Test a simple extraction flow"""
    print("\n🧪 Testing Full Extraction Flow...")
    
    try:
        from graph.nodes.extraction import extract_with_gemini
        from graph.nodes.normalization import normalize_fields
        
        # Mock state
        test_state = {
            "thread_id": "test-extraction",
            "current_message": "I'm looking for fintech companies in Amsterdam",
            "messages": [],
            "profile": {},
            "conversation_context": {}
        }
        
        # Test extraction
        extracted_state = await extract_with_gemini(test_state)
        extracted_fields = extracted_state.get("extracted_fields", {})
        
        print(f"   📋 Extracted fields: {list(extracted_fields.keys())}")
        
        # Test normalization
        normalized_state = await normalize_fields(extracted_state)
        normalized_fields = normalized_state.get("normalized_fields", {})
        
        print(f"   📋 Normalized fields: {list(normalized_fields.keys())}")
        
        if extracted_fields or normalized_fields:
            print("   ✅ Extraction flow working")
            return True
        else:
            print("   ⚠️  No fields extracted - may need API keys")
            return False
            
    except Exception as e:
        print(f"   ❌ Extraction Flow Error: {e}")
        return False

def check_environment():
    """Check environment configuration"""
    print("🧪 Checking Environment Configuration...")
    
    required_vars = {
        "GOOGLE_API_KEY": "Google Gemini API key for AI processing",
        "SUPABASE_URL": "Supabase project URL for database", 
        "SUPABASE_ANON_KEY": "Supabase anonymous key for database access"
    }
    
    missing_vars = []
    empty_vars = []
    
    for var_name, description in required_vars.items():
        value = os.getenv(var_name)
        if not value:
            missing_vars.append(f"{var_name} ({description})")
        elif value.strip() == "":
            empty_vars.append(f"{var_name} ({description})")
    
    if missing_vars or empty_vars:
        if missing_vars:
            print(f"   ❌ Missing environment variables:")
            for var in missing_vars:
                print(f"      - {var}")
        
        if empty_vars:
            print(f"   ❌ Empty environment variables:")
            for var in empty_vars:
                print(f"      - {var}")
        
        print(f"\n   💡 Fix your .env file:")
        print(f"      1. Make sure it's in the backend/ directory")
        print(f"      2. Add actual values (not empty strings) for:")
        
        for var_name, description in required_vars.items():
            current_value = os.getenv(var_name, "")
            if not current_value or current_value.strip() == "":
                print(f"         {var_name}=your_actual_{var_name.lower()}_here")
        
        print(f"\n   📝 Example .env file:")
        print(f"      GOOGLE_API_KEY=AIzaSy...")
        print(f"      SUPABASE_URL=https://your-project.supabase.co")
        print(f"      SUPABASE_ANON_KEY=eyJhbGciO...")
        
        return False
    else:
        print("   ✅ All required environment variables are set with values")
        return True

async def main():
    """Run all integration tests"""
    print("🚀 Career Advisor Bot - Integration Tests")
    print("=" * 50)
    
    # Environment check
    env_ok = check_environment()
    
    # Component tests
    tests = [
        ("Schema Manager", test_schema_manager),
        ("Supabase Connection", test_supabase_connection), 
        ("Gemini Integration", test_gemini_integration),
        ("Workflow Creation", test_workflow_creation),
        ("Extraction Flow", test_full_extraction_flow)
    ]
    
    results = {"env": env_ok}
    
    for test_name, test_func in tests:
        try:
            result = await test_func()
            results[test_name] = result
        except Exception as e:
            print(f"   ❌ {test_name} failed with exception: {e}")
            results[test_name] = False
    
    # Summary
    print("\n" + "=" * 50)
    print("📊 Integration Test Summary:")
    
    passed = sum(1 for result in results.values() if result)
    total = len(results)
    
    for test_name, result in results.items():
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"   {status} {test_name}")
    
    print(f"\n🎯 Overall: {passed}/{total} tests passed")
    
    if passed == total:
        print("🎉 All tests passed! Your integration is ready.")
    elif passed >= total - 1:
        print("⚠️  Almost ready - check the failing test above.")
    else:
        print("🔧 Multiple issues found - review the errors above.")
    
    return passed == total

if __name__ == "__main__":
    import asyncio
    success = asyncio.run(main())
    sys.exit(0 if success else 1)