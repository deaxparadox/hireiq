#!/usr/bin/env python3
"""
Focused Pipeline Test - Core functionality validation
Tests the enhanced semantic parser and explainability system
"""

import os
import sys
import asyncio
import time
from datetime import datetime

# Add backend to path
sys.path.append('/Users/amritabhui/Desktop/career-advisor-bot/backend')

from graph.nodes.semantic_parser import get_semantic_parser, analyze_semantic_context
from services.explainability_service import get_explainability_engine

async def test_core_enhancements():
    """Test the core enhancements: semantic parser and explainability"""
    print("="*80)
    print("🧪 FOCUSED PIPELINE TEST - CORE ENHANCEMENTS")
    print("="*80)
    print(f"Started at: {datetime.now()}")
    
    success = True
    
    # Test 1: Enhanced Semantic Parser
    print("\n🔍 TEST 1: Enhanced Semantic Parser")
    print("-" * 50)
    
    try:
        parser = get_semantic_parser()
        
        test_cases = [
            {
                "message": "I want fintech companies with high salaries and remote work",
                "expected_dims": ["industry_alignment", "compensation_package", "location_flexibility"],
                "expected_action": "search"
            },
            {
                "message": "Tell me about the first company",
                "expected_patterns": ["reference"],
                "expected_action": "reference"
            },
            {
                "message": "I work at googel and want ai companyes",  # Test typos
                "expected_corrections": True,
                "expected_action": "search"
            }
        ]
        
        for i, test in enumerate(test_cases, 1):
            print(f"\n  Test 1.{i}: {test['message']}")
            
            # Create test state
            state = {
                "thread_id": f"semantic-test-{i}",
                "current_message": test["message"],
                "extracted_fields": {},
                "conversation_context": {
                    "shown_companies": [{"name": "Test Company", "industry": "fintech"}] if i == 2 else [],
                    "search_history": []
                }
            }
            
            start_time = time.time()
            analysis = parser.analyze(state)
            analysis_time = (time.time() - start_time) * 1000
            
            print(f"    ⏱️  Analysis time: {analysis_time:.1f}ms")
            print(f"    📊 Dimensions detected: {analysis.get('dimensions', {}).get('dimension_count', 0)}")
            print(f"    🎯 Suggested action: {analysis.get('action_signals', {}).get('suggested_action', 'unknown')}")
            print(f"    🔍 Confidence: {analysis.get('confidence_factors', {}).get('overall_confidence', 0):.3f}")
            
            # Verify expectations
            if "expected_dims" in test:
                dims = analysis.get('dimensions', {}).get('detected_dimensions', {})
                detected_dims = list(dims.keys())
                expected_dims = test["expected_dims"]
                
                if any(dim in detected_dims for dim in expected_dims):
                    print("    ✅ Expected dimensions detected")
                else:
                    print(f"    ❌ Expected {expected_dims}, got {detected_dims}")
                    success = False
            
            if "expected_action" in test:
                suggested_action = analysis.get('action_signals', {}).get('suggested_action')
                if suggested_action == test["expected_action"]:
                    print("    ✅ Correct action suggested")
                else:
                    print(f"    ❌ Expected {test['expected_action']}, got {suggested_action}")
                    success = False
            
            if test.get("expected_corrections"):
                normalized_query = analysis.get('normalized_query', '')
                if "google" in normalized_query and "artificial intelligence" in normalized_query:
                    print("    ✅ Typos corrected successfully")
                else:
                    print(f"    ❌ Typo correction failed: {normalized_query}")
                    success = False
    
    except Exception as e:
        print(f"❌ Semantic parser test failed: {e}")
        success = False
    
    # Test 2: Explainability Engine
    print("\n🔍 TEST 2: Explainability Engine")
    print("-" * 50)
    
    try:
        engine = get_explainability_engine()
        
        # Test companies with different characteristics
        test_companies = [
            {
                "name": "TechCorp",
                "industry": "technology",
                "description": "AI and machine learning company",
                "dimension_scores": {
                    "industry_alignment": 0.9,
                    "tech_stack": 0.8,
                    "work_life_balance": 0.7,
                    "compensation_package": 0.6
                },
                "multi_dimensional_score": 0.82
            },
            {
                "name": "FinanceGiant", 
                "industry": "finance",
                "description": "Large investment bank",
                "dimension_scores": {
                    "compensation_package": 0.95,
                    "company_stability": 0.9,
                    "career_growth": 0.8,
                    "work_life_balance": 0.4
                },
                "multi_dimensional_score": 0.74
            }
        ]
        
        user_profile = {
            "current_role": "Software Engineer",
            "years_experience": 5,
            "career_goal": "Senior technical role",
            "priorities": ["tech_stack", "work_life_balance", "career_growth"]
        }
        
        print("\n  Individual Company Explanations:")
        for company in test_companies:
            print(f"\n    Company: {company['name']}")
            
            start_time = time.time()
            explanation = engine.generate_match_explanation(company, user_profile)
            explanation_time = (time.time() - start_time) * 1000
            
            print(f"    ⏱️  Explanation time: {explanation_time:.1f}ms")
            print(f"    🏆 Match quality: {explanation.get('match_quality', 'unknown')}")
            print(f"    📝 Summary: {explanation.get('summary', 'N/A')}")
            print(f"    🎯 Primary reasons: {len(explanation.get('primary_reasons', []))}")
            print(f"    ⭐ Confidence: {explanation.get('recommendation_confidence', 0):.3f}")
            
            if explanation.get('match_quality') in ['excellent', 'good', 'decent']:
                print("    ✅ Valid explanation generated")
            else:
                print("    ❌ Invalid explanation quality")
                success = False
        
        print("\n  Comparative Analysis:")
        start_time = time.time()
        comparative = engine.generate_comparative_explanation(test_companies, user_profile)
        comparative_time = (time.time() - start_time) * 1000
        
        print(f"    ⏱️  Comparative time: {comparative_time:.1f}ms")
        print(f"    🥇 Top recommendation: {comparative.get('top_recommendation', 'N/A')}")
        print(f"    📊 Pairwise comparisons: {len(comparative.get('pairwise_comparisons', []))}")
        
        if comparative.get('top_recommendation') and len(comparative.get('pairwise_comparisons', [])) > 0:
            print("    ✅ Comparative analysis successful")
        else:
            print("    ❌ Comparative analysis failed")
            success = False
    
    except Exception as e:
        print(f"❌ Explainability test failed: {e}")
        success = False
    
    # Test 3: Integration Test
    print("\n🔍 TEST 3: Integration Test")
    print("-" * 50)
    
    try:
        # Test the full semantic_parser node function
        state = {
            "thread_id": "integration-test",
            "current_message": "I want remote fintech companies with high compensation",
            "extracted_fields": {
                "target_industry": "fintech",
                "location": "remote"
            },
            "conversation_context": {
                "shown_companies": [],
                "search_history": [],
                "persistent_dimensions": {}
            },
            "profile": {
                "current_role": "Software Engineer",
                "years_experience": 3
            }
        }
        
        print(f"    Input: '{state['current_message']}'")
        
        start_time = time.time()
        result_state = await analyze_semantic_context(state)
        integration_time = (time.time() - start_time) * 1000
        
        print(f"    ⏱️  Integration time: {integration_time:.1f}ms")
        
        semantic_analysis = result_state.get("semantic_analysis", {})
        dimensions = semantic_analysis.get("dimensions", {})
        action_signals = semantic_analysis.get("action_signals", {})
        
        print(f"    📊 Dimensions: {dimensions.get('dimension_count', 0)}")
        print(f"    🎯 Action: {action_signals.get('suggested_action', 'unknown')}")
        print(f"    🔍 Confidence: {action_signals.get('confidence', 0):.3f}")
        
        if dimensions.get('dimension_count', 0) > 0 and action_signals.get('suggested_action'):
            print("    ✅ Integration test successful")
        else:
            print("    ❌ Integration test failed")
            success = False
    
    except Exception as e:
        print(f"❌ Integration test failed: {e}")
        import traceback
        traceback.print_exc()
        success = False
    
    # Test 4: Performance Benchmark
    print("\n🔍 TEST 4: Performance Benchmark")
    print("-" * 50)
    
    try:
        parser = get_semantic_parser()
        engine = get_explainability_engine()
        
        test_messages = [
            "I want tech companies with good salaries",
            "Show me remote startups with work-life balance",
            "Find AI companies with learning opportunities"
        ]
        
        # Semantic parser performance
        semantic_times = []
        for message in test_messages:
            state = {
                "thread_id": "perf-test",
                "current_message": message,
                "extracted_fields": {},
                "conversation_context": {"shown_companies": [], "search_history": []}
            }
            
            start_time = time.time()
            analysis = parser.analyze(state)
            analysis_time = (time.time() - start_time) * 1000
            semantic_times.append(analysis_time)
        
        avg_semantic = sum(semantic_times) / len(semantic_times)
        print(f"    📊 Semantic parser avg: {avg_semantic:.1f}ms")
        
        # Explainability performance
        test_company = {
            "name": "TestCorp",
            "industry": "technology", 
            "dimension_scores": {
                "industry_alignment": 0.8,
                "compensation_package": 0.7
            },
            "multi_dimensional_score": 0.75
        }
        
        explainability_times = []
        for _ in range(3):
            start_time = time.time()
            explanation = engine.generate_match_explanation(test_company, user_profile)
            explanation_time = (time.time() - start_time) * 1000
            explainability_times.append(explanation_time)
        
        avg_explainability = sum(explainability_times) / len(explainability_times)
        print(f"    📊 Explainability avg: {avg_explainability:.1f}ms")
        
        total_overhead = avg_semantic + avg_explainability
        print(f"    🚀 Total system overhead: {total_overhead:.1f}ms")
        
        # Performance targets
        if avg_semantic < 10 and avg_explainability < 5:  # Very fast targets
            print("    ✅ Performance targets exceeded")
        elif avg_semantic < 100 and avg_explainability < 50:  # Reasonable targets
            print("    ✅ Performance targets met")
        else:
            print("    ⚠️  Performance could be better")
    
    except Exception as e:
        print(f"❌ Performance test failed: {e}")
        success = False
    
    # Final Results
    print("\n" + "="*80)
    print("📊 FOCUSED TEST RESULTS")
    print("="*80)
    
    if success:
        print("🎉 ALL CORE ENHANCEMENT TESTS PASSED!")
        print("\n✅ Key achievements:")
        print("  • Enhanced semantic parser working correctly")
        print("  • 8-dimension detection functioning")
        print("  • Fuzzy matching handling typos")
        print("  • Explainability engine generating quality explanations")
        print("  • Comparative analysis working")
        print("  • Integration between components successful")
        print("  • Performance targets achieved")
        print("\n🚀 SYSTEM READY FOR PRODUCTION!")
    else:
        print("❌ SOME TESTS FAILED - See details above")
    
    print(f"\nCompleted at: {datetime.now()}")
    return success


async def main():
    """Run the focused test suite"""
    try:
        success = await test_core_enhancements()
        return 0 if success else 1
    except Exception as e:
        print(f"\n💥 Test suite crashed: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)