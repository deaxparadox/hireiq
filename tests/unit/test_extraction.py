# tests/unit/test_extraction.py
"""Unit tests for extraction node"""

import pytest
from unittest.mock import AsyncMock, patch
from backend.graph.nodes.extraction import extract_with_gemini

@pytest.mark.asyncio
async def test_extraction_successful():
    """Test successful extraction with Gemini."""
    state = {
        "thread_id": "test-123",
        "current_message": "I'm a product manager looking for fintech companies in London",
        "conversation_context": {},
        "profile": {},
        "messages": []
    }
    
    # Mock Gemini response
    mock_response = AsyncMock()
    mock_response.content = '''
    {
        "intent": "search_companies",
        "confidence": 0.95,
        "entities": {
            "current_role": "product manager",
            "industry": "fintech",
            "location": "London"
        },
        "reasoning": "User wants to find fintech companies in London"
    }
    '''
    
    with patch('backend.graph.nodes.extraction.llm.ainvoke', return_value=mock_response):
        result = await extract_with_gemini(state)
    
    assert result["extraction_metadata"]["success"] == True
    assert result["extraction_metadata"]["intent"] == "search_companies"
    assert result["extraction_metadata"]["confidence"] == 0.95
    assert result["extracted_fields"]["current_role"] == "product manager"
    assert result["extracted_fields"]["target_industry"] == "fintech"
    assert result["extracted_fields"]["location"] == "London"

@pytest.mark.asyncio
async def test_extraction_fallback():
    """Test extraction fallback when Gemini fails."""
    state = {
        "thread_id": "test-123",
        "current_message": "show me tech companies",
        "conversation_context": {},
        "profile": {},
        "messages": []
    }
    
    # Mock Gemini failure
    with patch('backend.graph.nodes.extraction.llm.ainvoke', side_effect=Exception("API Error")):
        result = await extract_with_gemini(state)
    
    assert result["extraction_metadata"]["fallback_used"] == True
    assert result["extraction_metadata"]["intent"] in ["search_companies", "unclear"]

@pytest.mark.asyncio
async def test_extraction_empty_message():
    """Test extraction with empty message."""
    state = {
        "thread_id": "test-123",
        "current_message": "",
        "conversation_context": {},
        "profile": {},
        "messages": []
    }
    
    result = await extract_with_gemini(state)
    
    assert result["extraction_metadata"]["success"] == False
    assert result["extraction_metadata"]["intent"] == "empty_message"
