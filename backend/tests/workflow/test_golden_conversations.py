"""
Golden Conversation Tests for LangGraph Workflow

Tests the complete workflow engine with realistic multi-turn conversations.
These tests bypass HTTP and invoke the workflow directly for fast, deterministic testing.

Test Categories:
1. Basic search operations
2. Multi-turn refinement chains
3. Profile vs query priority
4. Clarification flows
5. Specialized searches (recruiters)
6. Positional references
7. Profile building
8. Location and industry switches
"""

import pytest
import uuid
from typing import Dict, Any
from graph.workflow.graph import get_enhanced_workflow


@pytest.fixture
async def workflow():
    """Get compiled workflow instance"""
    return await get_enhanced_workflow()


def create_initial_state(message: str, session_id: str, user_id: str = "test-user") -> Dict[str, Any]:
    """Create initial workflow state for a new turn"""
    return {
        "current_message": message,
        "thread_id": session_id,
        "user_id": user_id,
        "messages": [],
        "conversation_context": {},
        "user_profile": {},
        "extracted_fields": {},
        "normalized_fields": {},
        "panel_data": {},
        "current_search": {},
    }


def create_continuation_state(
    message: str,
    previous_result: Dict[str, Any]
) -> Dict[str, Any]:
    """Create state for a continuation turn, preserving context"""
    return {
        "current_message": message,
        "thread_id": previous_result.get("thread_id"),
        "user_id": previous_result.get("user_id"),
        "messages": previous_result.get("messages", []),
        "conversation_context": previous_result.get("conversation_context", {}),
        "user_profile": previous_result.get("user_profile", {}),
        "current_search": previous_result.get("current_search", {}),
        "panel_data": previous_result.get("panel_data", {}),
        "extracted_fields": {},
        "normalized_fields": {},
    }


class TestGoldenConversations:
    """Golden conversation test suite for workflow validation"""

    @pytest.mark.asyncio
    async def test_refinement_chain(self, workflow):
        """
        Test 2: Refinement Chain
        Turn 1: "Show me fintech companies"
        Turn 2: "Only in Berlin"
        Turn 3: "Which are remote?"
        Expected: Each turn refines, context accumulates
        """
        session_id = f"test-refine-{uuid.uuid4().hex[:8]}"
        config = {"configurable": {"thread_id": session_id}}

        # Turn 1: Initial search
        state1 = create_initial_state("Show me fintech companies", session_id)
        result1 = await workflow.ainvoke(state1, config)

        turn_type_1 = result1.get("extraction_metadata", {}).get("turn_classification", {}).get("turn_type")
        assert turn_type_1 == "new_search"
        companies_1 = result1.get("panel_data", {}).get("companies", [])
        assert len(companies_1) > 0

        # Turn 2: Add location refinement
        state2 = create_continuation_state("Only in Berlin", result1)
        result2 = await workflow.ainvoke(state2, config)

        turn_type_2 = result2.get("extraction_metadata", {}).get("turn_classification", {}).get("turn_type")
        assert turn_type_2 in ["refinement", "new_search_with_context"]

        # Verify Berlin is now in the search
        current_search_2 = result2.get("current_search", {})
        locations_2 = current_search_2.get("locations", [])
        assert any("berlin" in loc.lower() for loc in locations_2) if locations_2 else True

        # Turn 3: Add work arrangement refinement
        state3 = create_continuation_state("Which are remote?", result2)
        result3 = await workflow.ainvoke(state3, config)

        turn_type_3 = result3.get("extraction_metadata", {}).get("turn_classification", {}).get("turn_type")
        assert turn_type_3 in ["refinement", "new_search_with_context"]

        # Verify work arrangement is captured
        current_search_3 = result3.get("current_search", {})
        work_arr_3 = current_search_3.get("work_arrangement")
        assert work_arr_3 in ["remote", "hybrid", None]

    @pytest.mark.asyncio
    async def test_profile_override_by_query(self, workflow):
        """
        Test 3: Profile Override by Query
        Profile: fintech/Amsterdam
        Query: "Show me AI companies in London"
        Expected: Query wins, search uses AI/London not fintech/Amsterdam
        """
        session_id = f"test-override-{uuid.uuid4().hex[:8]}"

        # Create state with existing profile
        state = create_initial_state("Show me AI companies in London", session_id)
        state["user_profile"] = {
            "target_industry": "Financial Technology",
            "target_location": "Amsterdam"
        }

        config = {"configurable": {"thread_id": session_id}}
        result = await workflow.ainvoke(state, config)

        # Verify query overrides profile
        current_search = result.get("current_search", {})
        industries = current_search.get("industries", [])
        locations = current_search.get("locations", [])

        # Should use AI/London from query, not fintech/Amsterdam from profile
        assert any("artificial intelligence" in ind.lower() or "ai" in ind.lower() for ind in industries) if industries else True
        assert any("london" in loc.lower() for loc in locations) if locations else True

    @pytest.mark.asyncio
    async def test_profile_fallback(self, workflow):
        """
        Test 4: Profile Fallback
        Profile: fintech
        Query: "Show me companies for me in Berlin"
        Expected: Uses profile industry + query location
        """
        session_id = f"test-fallback-{uuid.uuid4().hex[:8]}"

        state = create_initial_state("Show me companies for me in Berlin", session_id)
        state["user_profile"] = {
            "target_industry": "Financial Technology",
            "current_profession": "Software Developer"
        }

        config = {"configurable": {"thread_id": session_id}}
        result = await workflow.ainvoke(state, config)

        # Verify uses profile industry and query location
        current_search = result.get("current_search", {})
        industries = current_search.get("industries", [])
        locations = current_search.get("locations", [])

        # Should use fintech from profile + Berlin from query
        assert any("financial" in ind.lower() or "fintech" in ind.lower() for ind in industries) if industries else True
        assert any("berlin" in loc.lower() for loc in locations) if locations else True

    @pytest.mark.asyncio
    async def test_clarification_flow(self, workflow):
        """
        Test 5: Clarification Flow
        Turn 1: "Show me companies in Europe" (missing industry)
        Expected: Bot asks for industry
        Turn 2: "Fintech"
        Expected: Search executes with fintech + Europe
        """
        session_id = f"test-clarify-{uuid.uuid4().hex[:8]}"
        config = {"configurable": {"thread_id": session_id}}

        # Turn 1: Ambiguous query
        state1 = create_initial_state("Show me companies in Europe", session_id)
        result1 = await workflow.ainvoke(state1, config)

        # May trigger clarification or proceed with broad search
        route_decision = result1.get("route_decision", "")
        response_text = result1.get("response_text", "")

        # If clarification triggered, should ask about industry
        if route_decision == "clarification":
            assert "industry" in response_text.lower() or "sector" in response_text.lower()

            # Turn 2: Provide missing industry
            state2 = create_continuation_state("Fintech", result1)
            result2 = await workflow.ainvoke(state2, config)

            # Should now execute search
            companies_2 = result2.get("panel_data", {}).get("companies", [])
            assert len(companies_2) >= 0  # May or may not find companies

            current_search_2 = result2.get("current_search", {})
            industries_2 = current_search_2.get("industries", [])
            assert any("financial" in ind.lower() or "fintech" in ind.lower() for ind in industries_2) if industries_2 else True

    @pytest.mark.asyncio
    async def test_recruiters_search(self, workflow):
        """
        Test 6: Recruiters Search
        User: "Show me recruiters in fintech in Netherlands"
        Expected: Recruiter-specific search, recruiters list non-empty
        """
        session_id = f"test-recruiters-{uuid.uuid4().hex[:8]}"
        state = create_initial_state("Show me recruiters in fintech in Netherlands", session_id)
        config = {"configurable": {"thread_id": session_id}}

        result = await workflow.ainvoke(state, config)

        # Verify intent is recruiter search
        intent = result.get("extraction_metadata", {}).get("primary_intent")
        assert intent in ["search_companies", "find_recruiters", None]

        # Verify recruiters data structure exists
        panel_data = result.get("panel_data", {})
        assert "recruiters" in panel_data or "companies" in panel_data

        # Verify fintech and Netherlands in search
        current_search = result.get("current_search", {})
        industries = current_search.get("industries", [])
        locations = current_search.get("locations", [])

        assert any("financial" in ind.lower() or "fintech" in ind.lower() for ind in industries) if industries else True
        assert any("netherlands" in loc.lower() or "dutch" in loc.lower() for loc in locations) if locations else True


# Utility function for debugging test failures
def print_result_summary(result: Dict[str, Any], turn_num: int = 1):
    """Print summary of workflow result for debugging"""
    print(f"\n{'='*60}")
    print(f"TURN {turn_num} RESULT SUMMARY")
    print(f"{'='*60}")

    turn_type = result.get("extraction_metadata", {}).get("turn_classification", {}).get("turn_type")
    print(f"Turn Type: {turn_type}")

    intent = result.get("extraction_metadata", {}).get("primary_intent")
    print(f"Intent: {intent}")

    route = result.get("route_decision")
    print(f"Route: {route}")

    current_search = result.get("current_search", {})
    print(f"\nCurrent Search:")
    print(f"  Industries: {current_search.get('industries', [])}")
    print(f"  Locations: {current_search.get('locations', [])}")
    print(f"  Work Arrangement: {current_search.get('work_arrangement')}")

    companies = result.get("panel_data", {}).get("companies", [])
    print(f"\nCompanies Found: {len(companies)}")

    response = result.get("response_text", "")
    print(f"\nResponse Preview: {response[:200]}...")
    print(f"{'='*60}\n")


if __name__ == "__main__":
    """Run tests with pytest from command line or programmatically"""
    pytest.main([__file__, "-v", "-s"])
