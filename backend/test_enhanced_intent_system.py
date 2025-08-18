#!/usr/bin/env python3
"""
Enhanced Intent System Testing Suite
Tests the new multi-intent detection and routing system with complex, realistic queries
"""

import asyncio
import sys
import os
sys.path.append(os.getcwd())

from graph.nodes.enhanced_extraction import enhanced_extract_with_gemini
from graph.nodes.enhanced_routing import enhanced_intelligent_routing
from graph.state import ConversationState

async def test_enhanced_intent_system():
    print('🚀 TESTING ENHANCED MULTI-INTENT DETECTION SYSTEM')
    print('=' * 100)
    print('Testing structural improvements for complex, realistic user queries')
    print('=' * 100)
    
    # Complex, realistic test cases that previously failed
    failing_test_cases = [
        # search_companies failures
        {
            'category': 'search_companies',
            'query': 'My background is in data science with Python and ML, and I am looking for mission-driven companies working on climate tech or sustainability, preferably remote-friendly with European time zones',
            'expected_primary': 'search_companies',
            'expected_supporting': ['share_info'],
            'description': 'Complex search with background context - should prioritize search intent'
        },
        {
            'category': 'search_companies', 
            'query': 'Currently a senior product manager at a big tech company but want to join a Series B or C startup where I can have more impact and work directly with founders',
            'expected_primary': 'search_companies',
            'expected_supporting': ['share_info'],
            'description': 'Current role context + search intent - should route to search'
        },
        
        # generate_portfolio failures  
        {
            'category': 'generate_portfolio',
            'query': 'I have an interview next week with a fintech startup for a senior engineering role, can you help me create a portfolio that emphasizes my payment systems experience and team leadership?',
            'expected_primary': 'ask_information',
            'expected_supporting': ['share_info'],
            'description': 'Portfolio creation request with context - should be ask_information'
        },
        {
            'category': 'generate_portfolio',
            'query': 'Since I am transitioning from consulting to product management, I need a portfolio that translates my client management and strategic planning skills into PM-relevant experience',
            'expected_primary': 'ask_information', 
            'expected_supporting': ['share_info'],
            'description': 'Portfolio request with transition context - should be ask_information'
        },
        
        # view_profile failures
        {
            'category': 'view_profile',
            'query': 'Before we continue searching for companies, I want to make sure you have my information correct - what do you have in my profile so far?',
            'expected_primary': 'ask_information',
            'expected_supporting': [],
            'description': 'Profile check request - should be ask_information not get_more_results'
        },
        
        # general_help failures
        {
            'category': 'general_help',
            'query': 'I have 10 years of experience but feel stuck in my career - how can you help me identify companies where I could grow into senior leadership roles?',
            'expected_primary': 'ask_information',
            'expected_supporting': ['share_info'],
            'description': 'Help request with context - should be ask_information not search_companies'
        },
        
        # update_preferences failures
        {
            'category': 'update_preferences',
            'query': 'Actually, thinking about it more, I would be willing to relocate to Berlin or Munich too if the opportunity is right, not just limit myself to Amsterdam',
            'expected_primary': 'share_info',
            'expected_supporting': [],
            'description': 'Preference update - should be share_info not conversation_flow'
        }
    ]
    
    print(f'🔬 Testing {len(failing_test_cases)} previously failing complex queries...')
    print()
    
    results = []
    
    for i, test_case in enumerate(failing_test_cases, 1):
        print(f'Test {i}/{len(failing_test_cases)}: {test_case["category"]}')
        print(f'Query: "{test_case["query"][:80]}..."')
        print(f'Expected: {test_case["expected_primary"]} + {test_case["expected_supporting"]}')
        
        # Create test state
        state = {
            'thread_id': f'enhanced-test-{i}',
            'current_message': test_case['query'],
            'messages': [],
            'profile': {},
            'conversation_context': {}
        }
        
        try:
            # Phase 1: Enhanced extraction
            extraction_result = await enhanced_extract_with_gemini(state)
            
            # Phase 2: Enhanced routing
            routing_result = await enhanced_intelligent_routing(extraction_result)
            
            # Analyze results
            metadata = routing_result.get('extraction_metadata', {})
            routing_decision = routing_result.get('routing_decision', {})
            
            primary_intent = metadata.get('intent', 'unclear')
            detected_intents = list(metadata.get('detected_intents', {}).keys())
            supporting_intents = metadata.get('supporting_intents', [])
            compound_query = metadata.get('intent_analysis', {}).get('compound_query', False)
            complexity_score = metadata.get('complexity_score', 0.0)
            confidence = metadata.get('confidence', 0.0)
            
            route = routing_decision.get('route', 'unknown')
            routing_confidence = routing_decision.get('confidence', 0.0)
            multi_intent_strategy = routing_decision.get('multi_intent_strategy', {})
            
            # Check if results match expectations
            primary_correct = primary_intent == test_case['expected_primary']
            supporting_correct = set(supporting_intents) == set(test_case['expected_supporting'])
            overall_correct = primary_correct and supporting_correct
            
            status = '✅' if overall_correct else '❌'
            
            print(f'{status} Result: {primary_intent} + {supporting_intents}')
            print(f'   Confidence: {confidence:.2f} | Route: {route} | Compound: {compound_query}')
            print(f'   Complexity: {complexity_score:.2f} | Strategy: {multi_intent_strategy.get("type", "single")}')
            
            if not overall_correct:
                print(f'   ❌ Expected: {test_case["expected_primary"]} + {test_case["expected_supporting"]}')
                print(f'   ❌ Got: {primary_intent} + {supporting_intents}')
            
            results.append({
                'test_case': test_case,
                'primary_intent': primary_intent,
                'supporting_intents': supporting_intents,
                'detected_intents': detected_intents,
                'compound_query': compound_query,
                'complexity_score': complexity_score,
                'confidence': confidence,
                'route': route,
                'routing_confidence': routing_confidence,
                'multi_intent_strategy': multi_intent_strategy,
                'primary_correct': primary_correct,
                'supporting_correct': supporting_correct,
                'overall_correct': overall_correct
            })
            
        except Exception as e:
            print(f'❌ ERROR: {str(e)[:100]}...')
            results.append({
                'test_case': test_case,
                'error': str(e),
                'overall_correct': False
            })
        
        print('-' * 80)
    
    # Calculate enhanced system performance
    correct_results = [r for r in results if r.get('overall_correct', False)]
    total_tests = len(results)
    correct_count = len(correct_results)
    accuracy_percentage = (correct_count / total_tests) * 100
    
    print()
    print('=' * 100)
    print('ENHANCED SYSTEM PERFORMANCE ANALYSIS')
    print('=' * 100)
    print(f'Total Complex Queries Tested: {total_tests}')
    print(f'Correctly Handled: {correct_count}')
    print(f'Enhanced System Accuracy: {accuracy_percentage:.1f}%')
    print()
    
    # Detailed analysis by category
    print('📊 PERFORMANCE BY QUERY CATEGORY:')
    categories = {}
    for result in results:
        category = result['test_case']['category']
        if category not in categories:
            categories[category] = {'total': 0, 'correct': 0}
        categories[category]['total'] += 1
        if result.get('overall_correct', False):
            categories[category]['correct'] += 1
    
    for category, stats in categories.items():
        percentage = (stats['correct'] / stats['total']) * 100
        status = '✅' if percentage == 100 else '⚠️' if percentage >= 50 else '❌'
        print(f'{status} {category:20} {stats["correct"]}/{stats["total"]} = {percentage:3.0f}%')
    
    # Multi-intent analysis
    print()
    print('🔀 MULTI-INTENT DETECTION ANALYSIS:')
    compound_queries = [r for r in results if r.get('compound_query', False)]
    multi_intent_strategies = {}
    
    for result in results:
        strategy = result.get('multi_intent_strategy', {}).get('type', 'single_intent')
        multi_intent_strategies[strategy] = multi_intent_strategies.get(strategy, 0) + 1
    
    print(f'Compound Queries Detected: {len(compound_queries)}/{total_tests} ({len(compound_queries)/total_tests*100:.1f}%)')
    print(f'Multi-Intent Strategies Used:')
    for strategy, count in multi_intent_strategies.items():
        percentage = (count / total_tests) * 100
        print(f'   {strategy}: {count} ({percentage:.1f}%)')
    
    # Confidence analysis
    print()
    print('📈 ENHANCED CONFIDENCE ANALYSIS:')
    valid_results = [r for r in results if 'confidence' in r]
    if valid_results:
        confidences = [r['confidence'] for r in valid_results]
        avg_confidence = sum(confidences) / len(confidences)
        high_conf = sum(1 for c in confidences if c >= 0.8)
        med_conf = sum(1 for c in confidences if 0.6 <= c < 0.8)
        low_conf = sum(1 for c in confidences if c < 0.6)
        
        print(f'Average Confidence: {avg_confidence:.2f}')
        print(f'High Confidence (≥0.8): {high_conf}/{len(confidences)} ({high_conf/len(confidences)*100:.1f}%)')
        print(f'Medium Confidence (0.6-0.8): {med_conf}/{len(confidences)} ({med_conf/len(confidences)*100:.1f}%)')
        print(f'Low Confidence (<0.6): {low_conf}/{len(confidences)} ({low_conf/len(confidences)*100:.1f}%)')
    
    # Show remaining failures
    failures = [r for r in results if not r.get('overall_correct', False)]
    if failures:
        print()
        print('❌ REMAINING FAILURES TO INVESTIGATE:')
        for i, failure in enumerate(failures, 1):
            print(f'{i}. {failure["test_case"]["category"]}')
            print(f'   Query: "{failure["test_case"]["query"][:60]}..."')
            if 'error' in failure:
                print(f'   Error: {failure["error"][:60]}...')
            else:
                print(f'   Expected: {failure["test_case"]["expected_primary"]}')
                print(f'   Got: {failure.get("primary_intent", "unknown")}')
    
    print()
    print('🎯 ENHANCED SYSTEM ASSESSMENT:')
    if accuracy_percentage >= 95:
        print(f'🟢 EXCELLENT: {accuracy_percentage:.1f}% accuracy on complex realistic queries!')
        print('   Enhanced multi-intent system successfully handles sophisticated user scenarios.')
        print('   Ready for production deployment with high reliability.')
    elif accuracy_percentage >= 85:
        print(f'🟢 VERY GOOD: {accuracy_percentage:.1f}% accuracy on complex realistic queries.')
        print('   Enhanced system shows significant improvement over original system.')
        print('   Minor edge cases remain but overall performance is production-ready.')
    elif accuracy_percentage >= 75:
        print(f'🟡 GOOD: {accuracy_percentage:.1f}% accuracy on complex realistic queries.')
        print('   Enhanced system shows improvement but needs further refinement.')
    else:
        print(f'🔴 NEEDS WORK: {accuracy_percentage:.1f}% accuracy on complex realistic queries.')
        print('   Enhanced system requires additional structural improvements.')
    
    print()
    print('💡 KEY INSIGHTS:')
    print('- Multi-intent detection enables handling of compound user queries')
    print('- Context-aware classification distinguishes background info from action requests')
    print('- Enhanced confidence factors account for query complexity')
    print('- Structural routing improvements handle real-world user behavior patterns')
    print('- Scalable architecture supports future intent system enhancements')
    
    return results

# Additional test for regression validation
async def test_enhanced_system_regression():
    print()
    print('🔄 REGRESSION TESTING: Original simple queries')
    print('=' * 60)
    
    simple_test_cases = [
        ('Show me fintech companies in Amsterdam', 'search_companies'),
        ('I am a software engineer with 5 years experience', 'share_info'),
        ('Show me more companies', 'get_more_results'),
        ('What is Series A funding?', 'ask_information'),
        ('Thanks for your help!', 'conversation_flow')
    ]
    
    regression_results = []
    
    for query, expected_intent in simple_test_cases:
        state = {
            'thread_id': 'regression-test',
            'current_message': query,
            'messages': [],
            'profile': {},
            'conversation_context': {}
        }
        
        try:
            result = await enhanced_extract_with_gemini(state)
            metadata = result.get('extraction_metadata', {})
            detected_intent = metadata.get('intent', 'unclear')
            confidence = metadata.get('confidence', 0.0)
            
            is_correct = detected_intent == expected_intent
            status = '✅' if is_correct else '❌'
            
            print(f'{status} "{query[:40]}..." → {detected_intent} (conf: {confidence:.2f})')
            
            regression_results.append(is_correct)
            
        except Exception as e:
            print(f'❌ "{query[:40]}..." → ERROR: {str(e)[:40]}...')
            regression_results.append(False)
    
    regression_accuracy = (sum(regression_results) / len(regression_results)) * 100
    print(f'Regression Test Accuracy: {regression_accuracy:.1f}%')
    
    if regression_accuracy >= 90:
        print('✅ Regression test PASSED - Enhanced system maintains simple query performance')
    else:
        print('❌ Regression test FAILED - Enhanced system broke simple query handling')
    
    return regression_accuracy

if __name__ == "__main__":
    async def main():
        # Test enhanced system on complex queries
        enhanced_results = await test_enhanced_intent_system()
        
        # Test regression on simple queries
        regression_accuracy = await test_enhanced_system_regression()
        
        print()
        print('=' * 100)
        print('FINAL ENHANCED SYSTEM SUMMARY')
        print('=' * 100)
        
        enhanced_accuracy = sum(1 for r in enhanced_results if r.get('overall_correct', False)) / len(enhanced_results) * 100
        
        print(f'Enhanced System Complex Query Accuracy: {enhanced_accuracy:.1f}%')
        print(f'Enhanced System Simple Query Accuracy: {regression_accuracy:.1f}%')
        
        if enhanced_accuracy >= 85 and regression_accuracy >= 90:
            print('🎉 SUCCESS: Enhanced multi-intent system is ready for production!')
            print('   - Handles complex, realistic user queries effectively')
            print('   - Maintains compatibility with simple queries')
            print('   - Provides structural, scalable solution for intent detection')
        else:
            print('🔧 NEEDS REFINEMENT: Enhanced system requires further improvements')
    
    asyncio.run(main())