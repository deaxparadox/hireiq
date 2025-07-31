# tests/e2e/test_api.py
"""End-to-end API tests"""

import pytest
from httpx import AsyncClient

@pytest.mark.asyncio
async def test_conversation_flow(async_client: AsyncClient):
    """Test complete conversation flow through API."""
    
    # Initialize conversation
    init_response = await async_client.post(
        "/chat/initialize",
        json={"session_id": None}
    )
    assert init_response.status_code == 200
    init_data = init_response.json()
    assert "session_id" in init_data
    assert "message" in init_data
    
    session_id = init_data["session_id"]
    
    # Send first message
    chat_response = await async_client.post(
        "/chat",
        json={
            "content": "I'm looking for AI companies in San Francisco",
            "session_id": session_id
        }
    )
    assert chat_response.status_code == 200
    chat_data = chat_response.json()
    assert "message" in chat_data
    assert chat_data["session_id"] == session_id
    
    # Get conversation history
    history_response = await async_client.get(f"/conversation/{session_id}")
    assert history_response.status_code == 200
    history_data = history_response.json()
    assert history_data["thread_id"] == session_id
    assert len(history_data["messages"]) >= 2  # User message + bot response

@pytest.mark.asyncio
async def test_health_endpoint(async_client: AsyncClient):
    """Test health check endpoint."""
    response = await async_client.get("/health")
    assert response.status_code == 200
    
    data = response.json()
    assert "status" in data
    assert "version" in data
    assert "components" in data

@pytest.mark.asyncio
async def test_error_handling(async_client: AsyncClient):
    """Test API error handling."""
    
    # Test missing session_id
    response = await async_client.post(
        "/chat",
        json={"content": "Hello"}  # Missing session_id
    )
    assert response.status_code == 400
    
    # Test invalid session_id format
    response = await async_client.get("/conversation/invalid-uuid-format")
    assert response.status_code == 404 or response.status_code == 500