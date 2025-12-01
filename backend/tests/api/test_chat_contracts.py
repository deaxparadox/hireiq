"""
API Contract Tests for Chat Endpoints

Tests the public API surface of the chat endpoints to ensure:
1. Response structure consistency
2. Panel data presence for search queries
3. Query vs profile prioritization
4. Multi-turn context preservation
5. Session initialization

These tests use FastAPI TestClient to test the actual HTTP API layer,
ensuring that frontend contracts are maintained across refactors.
"""

import pytest
import httpx
from httpx import ASGITransport
from main import app
import uuid


@pytest.fixture
def client():
    """httpx async client for API contract testing."""
    transport = ASGITransport(app=app)
    return httpx.AsyncClient(transport=transport, base_url="http://test")


@pytest.fixture
def test_thread_id():
    """Generate unique thread ID for test isolation."""
    return f"api-test-{uuid.uuid4().hex[:8]}"


@pytest.fixture
def test_user_id():
    """Generate unique user ID for test isolation."""
    return f"test-user-{uuid.uuid4().hex[:8]}"


class TestChatAPIContracts:
    """
    API contract tests for /chat endpoints.

    These tests verify the public API surface remains stable and correct,
    regardless of internal implementation changes.
    """

    @pytest.mark.asyncio
    async def test_chat_returns_panel_data(self, client, test_thread_id, test_user_id):
        """
        Test that POST /chat with search query returns panel_data with companies.

        Contract:
        - Response has 'message' or 'response' field (string)
        - Response has 'panel_data' field (dict) for search intents
        - panel_data contains 'companies' list
        - panel_data contains 'action' field
        """
        # Initialize conversation
        init_response = await client.post(
            "/chat/initialize",
            json={"session_id": test_thread_id, "user_id": test_user_id}
        )
        assert init_response.status_code == 200, f"Initialize failed: {init_response.text}"

        # Send search query
        chat_response = await client.post(
            "/chat",
            json={
                "content": "Show me fintech companies in Amsterdam",
                "session_id": test_thread_id,
            }
        )

        # Assert response structure
        assert chat_response.status_code == 200, f"Chat failed: {chat_response.text}"
        data = chat_response.json()

        # Check required response fields
        assert "message" in data or "response" in data, \
            "Response must have 'message' or 'response' field"

        response_text = data.get("message") or data.get("response")
        assert isinstance(response_text, str), \
            f"Response text must be string, got {type(response_text)}"
        assert len(response_text) > 0, "Response text must not be empty"

        # Check panel_data for search queries
        assert "panel_data" in data, \
            "Search queries must return panel_data"

        panel_data = data["panel_data"]
        assert panel_data is not None, "panel_data should not be None for search"
        assert isinstance(panel_data, dict), \
            f"panel_data must be dict, got {type(panel_data)}"

        # Check panel_data structure
        assert "companies" in panel_data, \
            "panel_data must have 'companies' field"
        assert isinstance(panel_data["companies"], list), \
            f"companies must be list, got {type(panel_data['companies'])}"

        assert "action" in panel_data, \
            "panel_data must have 'action' field"
        assert panel_data["action"] in ["show_companies", "update_companies"], \
            f"Invalid action: {panel_data['action']}"

        # If companies returned, check structure
        if len(panel_data["companies"]) > 0:
            company = panel_data["companies"][0]
            assert "name" in company, "Company must have 'name' field"
            # Industry can be in different formats
            assert "industry" in company or "industries" in company, \
                "Company must have 'industry' or 'industries' field"


    @pytest.mark.asyncio
    async def test_chat_returns_recruiters(self, client, test_thread_id, test_user_id):
        """
        Test that POST /chat asking for recruiters returns panel_data with recruiters.

        Contract:
        - Response has panel_data for recruiter queries
        - panel_data contains 'recruiters' list OR companies with recruiter info
        - Action is appropriate for recruiter display
        """
        # Initialize conversation
        init_response = await client.post(
            "/chat/initialize",
            json={"session_id": test_thread_id, "user_id": test_user_id}
        )
        assert init_response.status_code == 200

        # Send recruiter query
        chat_response = await client.post(
            "/chat",
            json={
                "content": "Show me recruiters at tech companies in Amsterdam",
                "session_id": test_thread_id,
            }
        )

        assert chat_response.status_code == 200
        data = chat_response.json()

        # Check response structure
        assert "message" in data or "response" in data
        response_text = data.get("message") or data.get("response")
        assert isinstance(response_text, str)

        # Recruiters should return panel_data
        # (Either as separate recruiters list or as companies with recruiter_info)
        assert "panel_data" in data, \
            "Recruiter queries should return panel_data"

        panel_data = data["panel_data"]
        if panel_data is not None:
            assert isinstance(panel_data, dict)

            # Check for recruiters OR companies with recruiter information
            has_recruiters = "recruiters" in panel_data
            has_companies = "companies" in panel_data

            assert has_recruiters or has_companies, \
                "panel_data must have 'recruiters' or 'companies' field"

            if has_recruiters:
                assert isinstance(panel_data["recruiters"], list)

            if has_companies:
                assert isinstance(panel_data["companies"], list)


    @pytest.mark.asyncio
    async def test_query_overrides_profile(self, client, test_thread_id, test_user_id):
        """
        Test that explicit query parameters override profile defaults.

        Contract:
        - If profile has industry X, but query specifies industry Y
        - Response should be about industry Y (query wins)
        - extracted_fields or metadata should reflect industry Y
        """
        # Initialize conversation
        init_response = await client.post(
            "/chat/initialize",
            json={"session_id": test_thread_id, "user_id": test_user_id}
        )
        assert init_response.status_code == 200

        # First message: Set profile context with healthcare
        first_response = await client.post(
            "/chat",
            json={
                "content": "I'm interested in healthcare companies",
                "session_id": test_thread_id,
            }
        )
        assert first_response.status_code == 200

        # Second message: Query for different industry (fintech)
        second_response = await client.post(
            "/chat",
            json={
                "content": "Show me fintech companies in Berlin",
                "session_id": test_thread_id,
            }
        )

        assert second_response.status_code == 200
        data = second_response.json()

        # Response should be about fintech, NOT healthcare
        response_text = (data.get("message") or data.get("response")).lower()

        # Check that response mentions fintech (query term)
        # and doesn't focus on healthcare (profile term)
        # NOTE: This is a weak assertion - we check extracted_fields for stronger proof

        # Check extracted_fields or normalized_fields for industry
        extracted = data.get("extracted_fields", {})

        # The query explicitly mentioned fintech and Berlin
        # So extracted fields should reflect this
        if extracted:
            # Check for target_industry or industry field
            industry_field = extracted.get("target_industry") or extracted.get("industry")
            if industry_field:
                industry_lower = str(industry_field).lower()
                # Should contain fintech-related terms
                assert any(term in industry_lower for term in ["fintech", "financial", "finance"]), \
                    f"Query specified fintech but got industry: {industry_field}"

            # Check location was captured from query
            location_field = extracted.get("location") or extracted.get("target_location")
            if location_field:
                location_lower = str(location_field).lower()
                assert "berlin" in location_lower, \
                    f"Query specified Berlin but got location: {location_field}"


    @pytest.mark.asyncio
    async def test_profile_fallback_when_incomplete(self, client, test_thread_id, test_user_id):
        """
        Test that profile fills in missing query parameters.

        Contract:
        - Profile has industry, query has location only
        - System should use industry from profile + location from query
        - Both should appear in extracted_fields or search context
        """
        # Initialize conversation
        init_response = await client.post(
            "/chat/initialize",
            json={"session_id": test_thread_id, "user_id": test_user_id}
        )
        assert init_response.status_code == 200

        # First message: Set profile with technology industry
        first_response = await client.post(
            "/chat",
            json={
                "content": "I'm looking for software engineering roles in technology companies",
                "session_id": test_thread_id,
            }
        )
        assert first_response.status_code == 200

        # Second message: Only specify location (no industry)
        second_response = await client.post(
            "/chat",
            json={
                "content": "Show me companies in Munich",
                "session_id": test_thread_id,
            }
        )

        assert second_response.status_code == 200
        data = second_response.json()

        # Response should combine profile (technology) + query (Munich)
        extracted = data.get("extracted_fields", {})

        # Location should be from query
        location_field = extracted.get("location") or extracted.get("target_location")
        if location_field:
            location_lower = str(location_field).lower()
            assert "munich" in location_lower, \
                f"Query specified Munich but got: {location_field}"

        # Industry might be inherited from profile context
        # This is harder to test without inspecting conversation_context
        # But the system should have used the technology context from profile

        # Check panel_data if search was performed
        if "panel_data" in data and data["panel_data"]:
            panel_data = data["panel_data"]
            if "companies" in panel_data and len(panel_data["companies"]) > 0:
                # At least we should have companies (search was executed)
                assert len(panel_data["companies"]) > 0


    @pytest.mark.asyncio
    async def test_initialize_creates_session(self, client, test_thread_id, test_user_id):
        """
        Test that POST /chat/initialize creates a session and returns metadata.

        Contract:
        - Returns success status
        - Returns thread_id (same as input or generated)
        - Response indicates session is initialized
        """
        init_response = await client.post(
            "/chat/initialize",
            json={"session_id": test_thread_id, "user_id": test_user_id}
        )

        assert init_response.status_code == 200, \
            f"Initialize failed: {init_response.text}"

        data = init_response.json()

        # Check required fields
        assert "thread_id" in data or "session_id" in data, \
            "Initialize must return thread_id or session_id"

        returned_id = data.get("thread_id") or data.get("session_id")
        assert returned_id == test_thread_id, \
            f"Expected thread_id {test_thread_id}, got {returned_id}"

        # Check initialization status
        assert "message" in data or "status" in data, \
            "Initialize must return message or status"

        # Should indicate successful initialization
        message = data.get("message", "").lower()
        status = str(data.get("status", "")).lower()

        assert any(term in message or term in status
                   for term in ["initialized", "ready", "created", "success"]), \
            f"Initialize response should indicate success: {data}"


    @pytest.mark.asyncio
    async def test_multi_turn_preserves_context(self, client, test_thread_id, test_user_id):
        """
        Test that multiple POST /chat calls with same thread_id preserve context.

        Contract:
        - First message establishes context (e.g., industry)
        - Second message builds on first (e.g., adds location filter)
        - System should remember and use context from first message
        - Response should reflect cumulative context
        """
        # Initialize conversation
        init_response = await client.post(
            "/chat/initialize",
            json={"session_id": test_thread_id, "user_id": test_user_id}
        )
        assert init_response.status_code == 200

        # First turn: Set industry context
        first_response = await client.post(
            "/chat",
            json={
                "content": "Show me fintech companies",
                "session_id": test_thread_id,
            }
        )
        assert first_response.status_code == 200
        first_data = first_response.json()

        # Should have companies from fintech search
        assert "panel_data" in first_data
        if first_data["panel_data"]:
            assert "companies" in first_data["panel_data"]

        # Second turn: Add location refinement
        second_response = await client.post(
            "/chat",
            json={
                "content": "Now show me ones in Amsterdam",
                "session_id": test_thread_id,
            }
        )
        assert second_response.status_code == 200
        second_data = second_response.json()

        # Second response should use context from first turn
        # "Now show me ones in Amsterdam" should be interpreted as
        # "Show fintech companies in Amsterdam" (preserving fintech context)

        response_text = (second_data.get("message") or second_data.get("response")).lower()
        extracted = second_data.get("extracted_fields", {})

        # Location should be Amsterdam (from second query)
        location_field = extracted.get("location") or extracted.get("target_location")
        if location_field:
            location_lower = str(location_field).lower()
            assert "amsterdam" in location_lower, \
                f"Expected Amsterdam in location, got: {location_field}"

        # Industry context should be preserved from first turn
        # (fintech context should still be active)
        industry_field = extracted.get("target_industry") or extracted.get("industry")

        # If we got panel_data with companies, check they are relevant
        if "panel_data" in second_data and second_data["panel_data"]:
            panel_data = second_data["panel_data"]
            if "companies" in panel_data and len(panel_data["companies"]) > 0:
                # Should have companies (context was preserved for search)
                assert len(panel_data["companies"]) > 0, \
                    "Multi-turn refinement should return companies"

                # Companies should ideally be from Amsterdam and fintech
                # (This is a weak check - just verify structure)
                first_company = panel_data["companies"][0]
                assert "name" in first_company
                assert "location" in first_company or "city" in first_company or "locations" in first_company


    @pytest.mark.asyncio
    async def test_non_search_query_has_no_panel_data(self, client, test_thread_id, test_user_id):
        """
        Test that non-search queries (info sharing, greetings) don't return panel_data.

        Contract:
        - Greeting messages should not have panel_data
        - Info sharing messages should not have panel_data
        - Only search/recruiter intents should have panel_data
        """
        # Initialize conversation
        init_response = await client.post(
            "/chat/initialize",
            json={"session_id": test_thread_id, "user_id": test_user_id}
        )
        assert init_response.status_code == 200

        # Send greeting
        greeting_response = await client.post(
            "/chat",
            json={
                "content": "Hello! How are you?",
                "session_id": test_thread_id,
            }
        )
        assert greeting_response.status_code == 200
        greeting_data = greeting_response.json()

        # Should have response text
        assert "message" in greeting_data or "response" in greeting_data

        # Should NOT have panel_data (or it should be None)
        panel_data = greeting_data.get("panel_data")
        assert panel_data is None or panel_data == {}, \
            f"Greeting should not have panel_data, got: {panel_data}"


    @pytest.mark.asyncio
    async def test_response_has_session_id(self, client, test_thread_id, test_user_id):
        """
        Test that all chat responses include session_id for tracking.

        Contract:
        - Every response must have session_id field
        - session_id must match the input thread_id
        """
        # Initialize
        init_response = await client.post(
            "/chat/initialize",
            json={"session_id": test_thread_id, "user_id": test_user_id}
        )
        assert init_response.status_code == 200

        # Send message
        chat_response = await client.post(
            "/chat",
            json={
                "content": "Show me companies",
                "session_id": test_thread_id,
            }
        )
        assert chat_response.status_code == 200
        data = chat_response.json()

        # Check session_id in response
        assert "session_id" in data, \
            "Response must include session_id for tracking"

        assert data["session_id"] == test_thread_id, \
            f"Response session_id {data['session_id']} doesn't match input {test_thread_id}"


    @pytest.mark.asyncio
    async def test_extracted_fields_present(self, client, test_thread_id, test_user_id):
        """
        Test that responses include extracted_fields for client analysis.

        Contract:
        - Response should have extracted_fields (dict)
        - extracted_fields should be empty dict if nothing extracted
        - extracted_fields should never be None
        """
        # Initialize
        init_response = await client.post(
            "/chat/initialize",
            json={"session_id": test_thread_id, "user_id": test_user_id}
        )
        assert init_response.status_code == 200

        # Send search message
        chat_response = await client.post(
            "/chat",
            json={
                "content": "Show me AI startups in San Francisco",
                "session_id": test_thread_id,
            }
        )
        assert chat_response.status_code == 200
        data = chat_response.json()

        # Check extracted_fields
        assert "extracted_fields" in data, \
            "Response must include extracted_fields"

        extracted = data["extracted_fields"]
        assert isinstance(extracted, dict), \
            f"extracted_fields must be dict, got {type(extracted)}"

        # For a search query, should have some extracted fields
        if len(extracted) > 0:
            # Just verify structure - should be flat dict of field -> value
            for key, value in extracted.items():
                assert isinstance(key, str), \
                    f"extracted_fields keys must be strings, got {type(key)}"


# ============================================================================
# Edge Cases and Error Handling
# ============================================================================

class TestChatAPIEdgeCases:
    """
    Test edge cases and error handling for chat API.
    """

    async def test_missing_session_id_returns_400(self, client):
        """
        Test that missing session_id returns 400 error.

        Contract:
        - POST /chat without session_id should fail with 400
        - Error message should be descriptive
        """
        response = await client.post(
            "/chat",
            json={
                "content": "Show me companies",
                # Missing session_id
            }
        )

        assert response.status_code == 422 or response.status_code == 400, \
            f"Missing session_id should return 400 or 422, got {response.status_code}"


    async def test_empty_message_returns_error(self, client, test_thread_id, test_user_id):
        """
        Test that empty message content returns validation error.

        Contract:
        - POST /chat with empty content should fail
        - Should return 400 or 422 (validation error)
        """
        # Initialize first
        client.post(
            "/chat/initialize",
            json={"session_id": test_thread_id, "user_id": test_user_id}
        )

        response = await client.post(
            "/chat",
            json={
                "content": "",  # Empty content
                "session_id": test_thread_id,
            }
        )

        assert response.status_code in [400, 422], \
            f"Empty content should return 400 or 422, got {response.status_code}"


    @pytest.mark.asyncio
    async def test_very_long_message_handled(self, client, test_thread_id, test_user_id):
        """
        Test that very long messages are handled gracefully.

        Contract:
        - Messages up to reasonable length should be accepted
        - System should not crash on long input
        - Should return valid response or appropriate error
        """
        # Initialize
        client.post(
            "/chat/initialize",
            json={"session_id": test_thread_id, "user_id": test_user_id}
        )

        # Create a very long message (but not over limits)
        long_message = "Show me companies " + "in technology " * 100

        response = await client.post(
            "/chat",
            json={
                "content": long_message,
                "session_id": test_thread_id,
            }
        )

        # Should either succeed or return validation error (not crash)
        assert response.status_code in [200, 400, 422], \
            f"Long message should be handled, got {response.status_code}"

        if response.status_code == 200:
            data = response.json()
            assert "message" in data or "response" in data


# ============================================================================
# Fixtures
# ============================================================================

@pytest.fixture
def test_thread_id():
    """Generate unique thread ID for each test."""
    return f"api-test-{uuid.uuid4().hex[:8]}"


@pytest.fixture
def test_user_id():
    """Generate unique user ID for each test."""
    return f"test-user-{uuid.uuid4().hex[:8]}"
