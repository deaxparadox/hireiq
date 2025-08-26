#!/usr/bin/env python3
"""
Test script to verify context preservation fixes for professional background
This tests the specific issue where an architect asking about "environmental sustainability"
gets appropriate companies that would hire architects for sustainable projects.
"""

import asyncio
import logging
from graph.workflow_refactored import get_enhanced_workflow
from graph.state import ConversationState

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

async def test_context_preservation_scenario():
    """
    Test the scenario that was failing:
    1. User establishes architect background in earlier conversation
    2. User asks about "environmental sustainability" 
    3. System should return companies that hire architects for sustainable projects
    """
    
    print("\n" + "="*80)
    print("CONTEXT PRESERVATION TEST")
    print("Testing: Architect asking about environmental sustainability")
    print("="*80)
    
    # Get workflow
    workflow = await get_enhanced_workflow()
    thread_id = "test-context-preservation-architect"
    config = {"configurable": {"thread_id": thread_id}}
    
    # ==========================================
    # CONVERSATION TURN 1: Establish architect background  
    # ==========================================
    print("\n🔸 TURN 1: Establishing architect background...")
    
    initial_state = {
        "thread_id": thread_id,
        "current_message": "Hi, I'm an architect with 8 years of experience in sustainable building design. I specialize in green building techniques and LEED certification.",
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
    
    result1 = await workflow.ainvoke(initial_state, config)
    
    print(f"✅ Turn 1 Result:")
    print(f"   - Profile fields: {len(result1.get('profile', {}))}")
    print(f"   - Response type: {result1.get('response_type')}")
    print(f"   - Response length: {len(result1.get('response', ''))}")
    
    # Show profile that was built
    profile = result1.get('profile', {})
    if profile:
        print(f"   - Current role: {profile.get('current_role')}")
        print(f"   - Skills: {profile.get('skills', [])}")
        print(f"   - Years experience: {profile.get('years_experience')}")
    
    # ==========================================
    # CONVERSATION TURN 2: Ask about environmental sustainability
    # ==========================================
    print("\n🔸 TURN 2: Asking about environmental sustainability...")
    
    # Get current state and add new message
    current_state = await workflow.aget_state(config)
    state_dict = current_state.values
    
    # Update with new message
    state_dict["current_message"] = "Show me companies working in environmental sustainability"
    
    result2 = await workflow.ainvoke(state_dict, config)
    
    print(f"✅ Turn 2 Result:")
    print(f"   - Response type: {result2.get('response_type')}")
    print(f"   - Companies found: {len(result2.get('query_results', {}).get('companies', []))}")
    
    # Show companies that were found
    companies = result2.get('query_results', {}).get('companies', [])
    if companies:
        print(f"   - First few companies:")
        for i, company in enumerate(companies[:3]):
            print(f"     {i+1}. {company.get('name', 'Unknown')}")
            print(f"        Industry: {company.get('industry', 'Unknown')}")
            print(f"        Source: {company.get('source', 'Unknown')}")
    else:
        print("   - No companies found")
    
    # Show search context to verify professional context was preserved
    context = result2.get('conversation_context', {})
    current_search = context.get('current_search', {})
    if current_search:
        print(f"   - Search context industry: {current_search.get('industry')}")
        print(f"   - Search context created: {current_search.get('created_at')}")
    
    print("\n" + "="*80)
    print("TEST COMPLETED")
    print("="*80)
    
    return result2

if __name__ == "__main__":
    asyncio.run(test_context_preservation_scenario())