# tests/unit/test_search.py
"""Unit tests for search node"""

import pytest
from unittest.mock import AsyncMock, patch
from backend.graph.nodes.search import search_companies_supabase

@pytest.mark.asyncio
async def test_search_successful():
    """Test successful company search."""
    state = {
        "thread_id": "test-123",
        "normalized_fields": {"target_industry": "fintech"},
        "extracted_fields": {},
        "conversation_context": {},
        "extraction_metadata": {"intent": "search_companies"}
    }
    
    # Mock Supabase response
    mock_companies = [
        {"name": "Adyen", "industry": "Financial Technology", "location": "Amsterdam"},
        {"name": "Revolut", "industry": "Financial Technology", "location": "London"}
    ]
    
    with patch('backend.graph.nodes.search.get_supabase_client') as mock_client:
        mock_client.return_value = (AsyncMock(), None)
        mock_result = AsyncMock()
        mock_result.data = mock_companies
        mock_client.return_value[0].table().select().or_().limit().execute = AsyncMock(return_value=mock_result)
        
        result = await search_companies_supabase(state)
    
    assert result["query_results"]["success"] == True
    assert len(result["query_results"]["companies"]) == 2
    assert result["query_results"]["source"] == "supabase"

@pytest.mark.asyncio 
async def test_search_local_fallback():
    """Test search fallback to local data."""
    state = {
        "thread_id": "test-123",
        "normalized_fields": {"target_industry": "technology"},
        "extracted_fields": {},
        "conversation_context": {},
        "extraction_metadata": {"intent": "search_companies"}
    }
    
    # Mock Supabase failure and local success
    with patch('backend.graph.nodes.search.get_supabase_client') as mock_client:
        mock_client.return_value = (None, "Connection failed")
        
        with patch('backend.graph.nodes.search._search_local_multi_strategy') as mock_local:
            mock_local.return_value = {
                "companies": [{"name": "Local Tech Co", "industry": "Technology"}],
                "strategy_results": {"local_search": {"count": 1, "success": True}},
                "performance_metrics": {"overall_score": 0.7}
            }
            
            result = await search_companies_supabase(state)
    
    assert result["query_results"]["source"] == "local_fallback"
    assert len(result["query_results"]["companies"]) == 1
