#!/usr/bin/env python3
"""
Performance Analysis Test - TU Delft Computer Science Graduate Scenario
Tests the complete workflow with detailed timing and error analysis for each node.
"""

import asyncio
import logging
import time
from datetime import datetime
from graph.workflow_refactored import get_enhanced_workflow
from graph.state import ConversationState

# Configure detailed logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

class PerformanceAnalyzer:
    """Track detailed performance metrics for each workflow node"""
    
    def __init__(self):
        self.node_times = {}
        self.total_start_time = None
        self.conversation_start_time = None
        
    def start_conversation(self):
        """Start timing the entire conversation"""
        self.conversation_start_time = time.time()
        self.total_start_time = time.time()
        
    def log_turn_metrics(self, turn_num, result, turn_start_time):
        """Log detailed metrics for a conversation turn"""
        turn_time = time.time() - turn_start_time
        
        print(f"\n{'='*80}")
        print(f"🔬 TURN {turn_num} PERFORMANCE ANALYSIS")
        print(f"{'='*80}")
        print(f"📊 Turn Duration: {turn_time:.3f}s")
        print(f"📊 Response Type: {result.get('response_type', 'unknown')}")
        print(f"📊 Response Length: {len(result.get('response', ''))}")
        
        # Show profile completeness
        profile = result.get('profile', {})
        profile_fields = [k for k, v in profile.items() if v]
        print(f"📊 Profile Fields: {len(profile_fields)} ({', '.join(profile_fields[:5])})")
        
        # Show memory metadata if available
        memory_metadata = result.get('memory_metadata', {})
        if memory_metadata:
            processing_time = memory_metadata.get('processing_time', 0)
            context_size = memory_metadata.get('context_size', 0)
            print(f"📊 Memory Processing: {processing_time:.3f}s")
            print(f"📊 Context Size: {context_size} bytes")
            
        # Show extraction metadata
        extraction_metadata = result.get('extraction_metadata', {})
        if extraction_metadata:
            intent = extraction_metadata.get('intent', 'unknown')
            confidence = extraction_metadata.get('confidence', 0)
            print(f"📊 Intent: {intent} (confidence: {confidence:.3f})")
            
        # Show search results if any
        query_results = result.get('query_results', {})
        if query_results and query_results.get('companies'):
            companies = query_results.get('companies', [])
            source = query_results.get('source', 'unknown')
            print(f"📊 Companies Found: {len(companies)} (source: {source})")
            
        print(f"{'='*80}")
        
    def get_total_metrics(self):
        """Get total conversation metrics"""
        if self.conversation_start_time:
            total_time = time.time() - self.conversation_start_time
            return {
                'total_conversation_time': total_time,
                'average_turn_time': total_time / 3,  # 3 turns
                'conversation_started': datetime.fromtimestamp(self.conversation_start_time).isoformat()
            }
        return {}

async def test_tu_delft_cs_graduate_performance():
    """
    Test the specific TU Delft Computer Science graduate scenario with detailed performance analysis
    """
    
    print("\n" + "="*120)
    print("🎯 PERFORMANCE ANALYSIS: TU DELFT COMPUTER SCIENCE GRADUATE SCENARIO")
    print("Testing: Backend Engineer → Startup Applications → Open Source Maintainer")
    print("="*120)
    
    analyzer = PerformanceAnalyzer()
    analyzer.start_conversation()
    
    # Get workflow
    workflow = await get_enhanced_workflow()
    thread_id = "test-performance-tu-delft-cs"
    config = {"configurable": {"thread_id": thread_id}}
    
    # Test queries from user
    test_scenarios = [
        {
            "turn": 1,
            "query": "I graduated from TU Delft with a Masters in Computer Science two years ago, and since then I've been working at Booking.com as a backend engineer mainly using Java and Kubernetes",
            "expected_intent": "share_info",
            "expected_fields": ["education", "current_role", "company", "skills", "years_experience"]
        },
        {
            "turn": 2, 
            "query": "Is Booking.com considered a good company on my resume for startup applications?",
            "expected_intent": "ask_question",
            "expected_context": "career_advice"
        },
        {
            "turn": 3,
            "query": "Oh, I forgot to mention - I also maintain an open source library with 2000+ GitHub stars",
            "expected_intent": "share_info", 
            "expected_fields": ["skills", "projects"]
        }
    ]
    
    results = []
    
    # Execute each test scenario
    for i, scenario in enumerate(test_scenarios):
        turn_start_time = time.time()
        turn_num = scenario["turn"]
        query = scenario["query"]
        
        print(f"\n🔸 TURN {turn_num}: {query[:80]}...")
        
        try:
            if turn_num == 1:
                # Initial state for first turn
                state = {
                    "thread_id": thread_id,
                    "current_message": query,
                    "messages": [],
                    "profile": {},
                    "conversation_context": {},
                    "pending_profile_suggestions": [],
                    "extracted_fields": {},
                    "normalized_fields": {},
                    "query_results": {},
                    "enriched_results": [],
                    "response": "",
                    "response_type": "",
                    "next_action": "",
                    "user_id": None,
                    "authenticated": False
                }
                result = await workflow.ainvoke(state, config)
            else:
                # Get current state and add new message
                current_state = await workflow.aget_state(config)
                state_dict = current_state.values
                state_dict["current_message"] = query
                result = await workflow.ainvoke(state_dict, config)
            
            # Log detailed metrics for this turn
            analyzer.log_turn_metrics(turn_num, result, turn_start_time)
            
            # Validate expected results
            print(f"\n🔍 VALIDATION - Turn {turn_num}:")
            
            # Check intent
            actual_intent = result.get('extraction_metadata', {}).get('intent', 'unknown')
            expected_intent = scenario.get('expected_intent', 'unknown')
            if actual_intent == expected_intent:
                print(f"   ✅ Intent: {actual_intent} (matches expected)")
            else:
                print(f"   ⚠️  Intent: {actual_intent} (expected: {expected_intent})")
            
            # Check extracted fields
            if 'expected_fields' in scenario:
                extracted = result.get('extracted_fields', {})
                normalized = result.get('normalized_fields', {})
                all_fields = set(extracted.keys()) | set(normalized.keys())
                expected_fields = set(scenario['expected_fields'])
                found_fields = all_fields & expected_fields
                print(f"   📋 Fields: {len(found_fields)}/{len(expected_fields)} expected fields found")
                print(f"      Found: {', '.join(found_fields) if found_fields else 'none'}")
                if expected_fields - found_fields:
                    print(f"      Missing: {', '.join(expected_fields - found_fields)}")
            
            # Show response preview
            response = result.get('response', '')
            print(f"   💬 Response: {response[:100]}..." if len(response) > 100 else f"   💬 Response: {response}")
            
            results.append({
                'turn': turn_num,
                'query': query,
                'result': result,
                'duration': time.time() - turn_start_time,
                'intent': actual_intent,
                'success': True
            })
            
        except Exception as e:
            turn_time = time.time() - turn_start_time
            print(f"   ❌ ERROR in Turn {turn_num}: {str(e)}")
            print(f"   ⏱️  Failed after: {turn_time:.3f}s")
            
            results.append({
                'turn': turn_num,
                'query': query,
                'error': str(e),
                'duration': turn_time,
                'success': False
            })
    
    # Final performance summary
    total_metrics = analyzer.get_total_metrics()
    
    print(f"\n{'='*120}")
    print(f"📊 FINAL PERFORMANCE SUMMARY")
    print(f"{'='*120}")
    print(f"🎯 Scenario: TU Delft CS Graduate → Booking.com → Startup Applications → Open Source")
    print(f"⏱️  Total Conversation Time: {total_metrics.get('total_conversation_time', 0):.3f}s")
    print(f"⏱️  Average Turn Time: {total_metrics.get('average_turn_time', 0):.3f}s")
    print(f"🎯 Turns Completed: {len([r for r in results if r['success']])}/3")
    
    # Performance breakdown by turn
    print(f"\n📈 TURN-BY-TURN PERFORMANCE:")
    for result in results:
        if result['success']:
            print(f"   Turn {result['turn']}: {result['duration']:.3f}s - {result['intent']} - ✅ Success")
        else:
            print(f"   Turn {result['turn']}: {result['duration']:.3f}s - ❌ Error: {result.get('error', 'unknown')}")
    
    # Performance categories
    avg_time = total_metrics.get('average_turn_time', 0)
    if avg_time < 3:
        performance_rating = "🚀 EXCELLENT"
    elif avg_time < 6:
        performance_rating = "✅ GOOD"  
    elif avg_time < 10:
        performance_rating = "⚠️  ACCEPTABLE"
    else:
        performance_rating = "❌ SLOW"
    
    print(f"\n🎯 OVERALL PERFORMANCE: {performance_rating}")
    print(f"💡 Latency Analysis:")
    print(f"   - Target: <3s per turn for excellent performance")
    print(f"   - Actual: {avg_time:.3f}s average per turn")
    
    # Context preservation check
    final_result = results[-1]['result'] if results and results[-1]['success'] else None
    if final_result:
        profile = final_result.get('profile', {})
        context = final_result.get('conversation_context', {})
        
        print(f"\n🧠 CONTEXT PRESERVATION ANALYSIS:")
        print(f"   - Profile Fields: {len([k for k, v in profile.items() if v])}")
        print(f"   - Education: {profile.get('education', 'Not captured')}")
        print(f"   - Current Role: {profile.get('current_role', 'Not captured')}")
        print(f"   - Company: {profile.get('company', 'Not captured')}")
        print(f"   - Skills: {profile.get('skills', [])}")
        print(f"   - Turn Count: {context.get('turn_count', 0)}")
        
        # Check if all expected information was captured
        expected_info = ['TU Delft', 'Computer Science', 'Booking.com', 'backend engineer', 'Java', 'Kubernetes', 'open source']
        captured_info = []
        profile_str = str(profile).lower()
        for info in expected_info:
            if info.lower() in profile_str:
                captured_info.append(info)
        
        print(f"   - Information Captured: {len(captured_info)}/{len(expected_info)} items")
        print(f"     Captured: {', '.join(captured_info)}")
        if len(expected_info) - len(captured_info) > 0:
            missing = [info for info in expected_info if info.lower() not in profile_str]
            print(f"     Missing: {', '.join(missing)}")
    
    print(f"{'='*120}")
    
    return results, total_metrics

if __name__ == "__main__":
    results, metrics = asyncio.run(test_tu_delft_cs_graduate_performance())