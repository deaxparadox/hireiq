# tests/integration/test_workflow.py
"""Integration tests for the complete workflow"""

import pytest
from backend.graph.workflow_refactored import get_enhanced_workflow

@pytest.mark.asyncio
async def test_complete_search_workflow():
    """Test complete workflow from message to response."""
    workflow = await get_enhanced_workflow()
    
    initial_state = {
        "thread_id": "integration-test-123",
        "current_message": "Show me fintech startups in London",
        "messages": [],
        "profile": {},
        "conversation_context": {},
        "turn_count": 0
    }
    
    config = {"configurable": {"thread_id": "integration-test-123"}}
    
    # Mock external dependencies
    with patch('backend.graph.nodes.extraction.llm.ainvoke') as mock_llm:
        mock_llm.return_value = AsyncMock()
        mock_llm.return_value.content = '''
        {
            "intent": "search_companies",
            "confidence": 0.9,
            "entities": {"industry": "fintech", "location": "London", "company_type": "startup"}
        }
        '''
        
        with patch('backend.graph.nodes.search.get_supabase_client') as mock_supabase:
            mock_supabase.return_value = (None, "No connection")  # Force local fallback
            
            result = await workflow.ainvoke(initial_state, config)
    
    # Verify workflow completion
    assert "response" in result
    assert result["response"] is not None
    assert len(result["response"]) > 0
    
    # Verify state evolution
    assert result["extraction_metadata"]["intent"] == "search_companies"
    assert "normalized_fields" in result
    assert "conversation_context" in result
    assert result["conversation_context"]["turn_count"] == 1

@pytest.mark.asyncio
async def test_clarification_workflow():
    """Test workflow when clarification is needed."""
    workflow = await get_enhanced_workflow()
    
    initial_state = {
        "thread_id": "clarification-test-123",
        "current_message": "I want a job",
        "messages": [],
        "profile": {},
        "conversation_context": {},
        "turn_count": 0
    }
    
    config = {"configurable": {"thread_id": "clarification-test-123"}}
    
    with patch('backend.graph.nodes.extraction.llm.ainvoke') as mock_llm:
        mock_llm.return_value = AsyncMock()
        mock_llm.return_value.content = '''
        {
            "intent": "unclear",
            "confidence": 0.3,
            "entities": {}
        }
        '''
        
        result = await workflow.ainvoke(initial_state, config)
    
    # Should route to clarification
    assert result["response_type"] == "clarification"
    assert "what" in result["response"].lower() or "help" in result["response"].lower()
