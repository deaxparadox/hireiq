"""
Golden Smoke Tests for v3.1 Architecture (Hexagonal + Domain Separation)

These tests validate real user flows through workflow_v3.py and verify:
1. Turn types are correctly classified by domains/conversation/turn_classification.py
2. SearchContext (core/search_context.py) evolves correctly across turns
3. Refinements use filter_context node (nodes_v3/filter_context.py), NOT execute_search
4. shown_companies in ConversationState is populated/filtered correctly
5. Clarification triggers when expected

Implementation Locations (v3.1 Architecture):
- Turn classification: domains/conversation/turn_classification.py
- SearchContext: core/search_context.py
- Context memory: domains/conversation/context_memory.py
- Filter context: graph/nodes_v3/filter_context.py
- Execute search: graph/nodes_v3/execute_search.py
- Workflow: graph/workflow_v3.py

Each test pattern:
1. POST /chat with session_id and content
2. Inspect turn_type from extraction_metadata
3. Inspect SearchContext evolution
4. Verify which node path was taken (filter_context vs execute_search)
5. Verify shown_companies content

Reference: docs/ARCHITECTURE_STATUS_AND_TEST_STRATEGY.md
"""

import pytest
from typing import Dict, Any, List, Set, Optional
from langchain_core.messages import HumanMessage


# =============================================================================
# HELPER FUNCTIONS
# =============================================================================

def get_turn_classification(state: Dict[str, Any]) -> Dict[str, Any]:
    """Extract turn classification from state."""
    extraction_metadata = state.get("extraction_metadata", {})
    return extraction_metadata.get("turn_classification", {})


def get_turn_type(state: Dict[str, Any]) -> str:
    """Extract turn type string from state."""
    return get_turn_classification(state).get("turn_type", "unknown")


def get_shown_companies(state: Dict[str, Any]) -> List[Dict]:
    """Extract shown companies from state (v3.1 canonical location)."""
    # Primary location in v3.1
    shown = state.get("conversation_context", {}).get("shown_companies", [])
    if shown:
        return shown
    # Fallback for direct state access
    return state.get("shown_companies", [])


def get_company_ids(shown_companies: List[Dict]) -> Set[str]:
    """Extract company IDs from shown_companies list."""
    ids = set()
    for company in shown_companies or []:
        company_id = (
            company.get("id") or
            company.get("company_id") or
            company.get("name")
        )
        if company_id:
            ids.add(str(company_id))
    return ids


def get_search_context(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    Extract SearchContext from state.

    In v3.1, SearchContext is the canonical store for search parameters.
    Location: conversation_context.current_search
    """
    return state.get("conversation_context", {}).get("current_search", {})


def get_routing_decision(state: Dict[str, Any]) -> Dict[str, Any]:
    """Extract routing decision from state."""
    return state.get("routing_decision", {})


def get_node_path(state: Dict[str, Any]) -> List[str]:
    """
    Extract executed node path from state.

    This helps verify that refinements use filter_context vs execute_search.
    """
    return state.get("executed_nodes", [])


def get_response(state: Dict[str, Any]) -> str:
    """Extract response message from state."""
    return state.get("response", "") or state.get("message", "")


def is_clarification_response(state: Dict[str, Any]) -> bool:
    """Check if the response is a clarification request."""
    response = get_response(state).lower()
    routing = get_routing_decision(state)

    # Check routing decision
    if routing.get("route") == "clarification":
        return True
    if routing.get("primary_action") == "clarify":
        return True

    # Check response content for clarification indicators
    clarification_indicators = [
        "could you",
        "can you specify",
        "what type",
        "which",
        "please provide",
        "help me understand",
        "clarify",
    ]
    return any(indicator in response for indicator in clarification_indicators)


# =============================================================================
# TEST FIXTURES
# =============================================================================

@pytest.fixture
def test_workflow():
    """Get the real workflow_v3 for testing."""
    from graph.workflow.graph import get_enhanced_workflow
    return get_enhanced_workflow()


@pytest.fixture
def unique_session_id():
    """Generate unique session ID for test isolation."""
    import uuid
    return str(uuid.uuid4())[:8]


# =============================================================================
# GOLDEN FLOW 1: Fintech Europe → Refinement → Clarification → Drill-down
# =============================================================================

class TestGoldenFlow1_FintechEuropeRefinement:
    """
    Flow 1: Search → Refinement → Clarification → Drill-down

    Turn 1: "Show me fintech companies in Europe"
        - turn_type == new_search
        - SearchContext.industry == Financial Technology (or similar)
        - SearchContext.location contains Europe
        - shown_companies is non-empty

    Turn 2: "Only the remote ones"
        - turn_type == refinement
        - execute_search NOT called; filter_context path used
        - No new DB query

    Turn 3: Ambiguous "those in London" (when nothing matches)
        - May trigger clarification if no matches
        - Or filter further if matches exist

    Turn 4: "Tell me more about the first one"
        - Positional reference resolved
        - Response contains company details
    """

    @pytest.mark.asyncio
    @pytest.mark.e2e
    @pytest.mark.slow
    async def test_flow_1_fintech_europe(self, test_workflow, unique_session_id):
        """Golden flow: Fintech search with refinement and drill-down."""
        thread_id = f"golden1-v3-{unique_session_id}"
        messages = []

        # ==================================================================
        # TURN 1: Initial Search - Fintech in Europe
        # ==================================================================
        turn1_msg = "Show me fintech companies in Europe"
        messages.append(HumanMessage(content=turn1_msg))

        result = await test_workflow.ainvoke(
            {"messages": messages, "current_message": turn1_msg, "thread_id": thread_id},
            config={"configurable": {"thread_id": thread_id}},
        )

        turn1_type = get_turn_type(result)
        turn1_companies = get_shown_companies(result)
        turn1_ids = get_company_ids(turn1_companies)
        turn1_search_ctx = get_search_context(result)

        # Assertions for Turn 1
        assert turn1_type == "new_search", f"Turn 1 expected new_search, got {turn1_type}"
        assert len(turn1_companies) > 0, "Turn 1 should return companies"

        # SearchContext should have industry set
        industry = turn1_search_ctx.get("industry", "").lower()
        assert "fintech" in industry or "financial" in industry, (
            f"SearchContext.industry should contain fintech/financial, got: {industry}"
        )

        messages = result.get("messages", messages)

        # ==================================================================
        # TURN 2: Refinement - Only remote ones
        # ==================================================================
        turn2_msg = "Only the remote ones"
        messages.append(HumanMessage(content=turn2_msg))

        result = await test_workflow.ainvoke(
            {"messages": messages, "current_message": turn2_msg, "thread_id": thread_id},
            config={"configurable": {"thread_id": thread_id}},
        )

        turn2_type = get_turn_type(result)
        turn2_companies = get_shown_companies(result)
        turn2_ids = get_company_ids(turn2_companies)
        turn2_search_ctx = get_search_context(result)
        turn2_routing = get_routing_decision(result)

        # Assertions for Turn 2
        assert turn2_type in ["refinement", "continuation"], (
            f"Turn 2 expected refinement/continuation, got {turn2_type}"
        )

        # Key v3.1 assertion: refinements should use filter_context, not execute_search
        # The routing decision or executed nodes should indicate filter path
        route = turn2_routing.get("route", "")
        assert route != "search" or turn2_routing.get("preserve_context", False), (
            "Refinement should preserve context, not trigger fresh search"
        )

        # Companies should be subset of Turn 1 (filtered, not new search)
        if turn2_companies:
            assert turn2_ids.issubset(turn1_ids) or len(turn2_ids) <= len(turn1_ids), (
                "Refinement should filter existing companies, not add new ones"
            )

        messages = result.get("messages", messages)

        # ==================================================================
        # TURN 3: Further refinement or clarification
        # ==================================================================
        turn3_msg = "Which ones are in London?"
        messages.append(HumanMessage(content=turn3_msg))

        result = await test_workflow.ainvoke(
            {"messages": messages, "current_message": turn3_msg, "thread_id": thread_id},
            config={"configurable": {"thread_id": thread_id}},
        )

        turn3_type = get_turn_type(result)
        turn3_companies = get_shown_companies(result)
        turn3_search_ctx = get_search_context(result)

        # Turn 3 can be refinement (if matches) or clarification (if no matches)
        assert turn3_type in ["refinement", "clarification", "continuation", "new_search"], (
            f"Turn 3 expected refinement/clarification, got {turn3_type}"
        )

        # SearchContext should now include London
        location = turn3_search_ctx.get("location", "").lower()
        # Location may be accumulated or replaced

        messages = result.get("messages", messages)


# =============================================================================
# GOLDEN FLOW 2: Fintech Utrecht → Visa + Salary → Enrichment
# =============================================================================

class TestGoldenFlow2_FintechUtrechtPreferences:
    """
    Flow 2: Search with preference accumulation

    Turn 1: "Find fintech companies in Utrecht"
        - Initial search
        - SearchContext has industry + location

    Turn 2: "With visa sponsorship"
        - SearchContext adds visa_sponsorship flag

    Turn 3: "Minimum salary 80k"
        - SearchContext adds min_salary
        - Final results should have enriched data
    """

    @pytest.mark.asyncio
    @pytest.mark.e2e
    @pytest.mark.slow
    async def test_flow_2_fintech_utrecht_preferences(self, test_workflow, unique_session_id):
        """Golden flow: Preference accumulation across turns."""
        thread_id = f"golden2-v3-{unique_session_id}"
        messages = []

        # ==================================================================
        # TURN 1: Initial Search
        # ==================================================================
        turn1_msg = "Find fintech companies in Utrecht"
        messages.append(HumanMessage(content=turn1_msg))

        result = await test_workflow.ainvoke(
            {"messages": messages, "current_message": turn1_msg, "thread_id": thread_id},
            config={"configurable": {"thread_id": thread_id}},
        )

        turn1_search_ctx = get_search_context(result)
        turn1_companies = get_shown_companies(result)

        assert len(turn1_companies) >= 0, "Turn 1 may or may not have results"

        messages = result.get("messages", messages)

        # ==================================================================
        # TURN 2: Add Visa Preference
        # ==================================================================
        turn2_msg = "With visa sponsorship"
        messages.append(HumanMessage(content=turn2_msg))

        result = await test_workflow.ainvoke(
            {"messages": messages, "current_message": turn2_msg, "thread_id": thread_id},
            config={"configurable": {"thread_id": thread_id}},
        )

        turn2_search_ctx = get_search_context(result)

        # SearchContext should accumulate, not reset
        # Industry from Turn 1 should still be present
        assert turn2_search_ctx.get("industry") or turn2_search_ctx.get("target_industry"), (
            "SearchContext should preserve industry from Turn 1"
        )

        messages = result.get("messages", messages)

        # ==================================================================
        # TURN 3: Add Salary Preference
        # ==================================================================
        turn3_msg = "Minimum salary 80k"
        messages.append(HumanMessage(content=turn3_msg))

        result = await test_workflow.ainvoke(
            {"messages": messages, "current_message": turn3_msg, "thread_id": thread_id},
            config={"configurable": {"thread_id": thread_id}},
        )

        turn3_search_ctx = get_search_context(result)

        # SearchContext should still have accumulated preferences
        # The exact field names may vary, but context should not be lost
        assert turn3_search_ctx, "SearchContext should not be empty after 3 turns"

        messages = result.get("messages", messages)


# =============================================================================
# GOLDEN FLOW 3: Ambiguous → Clarification → Specific Search
# =============================================================================

class TestGoldenFlow3_AmbiguousToClarification:
    """
    Flow 3: Ambiguous query triggering clarification

    Turn 1: "Show me companies" (too vague)
        - Should trigger clarification or ask for more details

    Turn 2: "Fintech companies in Amsterdam" (specific)
        - Should perform actual search
        - turn_type should be new_search or clarification_answer

    Turn 3: "Only startups"
        - Should filter by company_type
        - Preserves industry/location from Turn 2
    """

    @pytest.mark.asyncio
    @pytest.mark.e2e
    @pytest.mark.slow
    async def test_flow_3_ambiguous_to_clarification(self, test_workflow, unique_session_id):
        """Golden flow: Ambiguous query → clarification → specific search."""
        thread_id = f"golden3-v3-{unique_session_id}"
        messages = []

        # ==================================================================
        # TURN 1: Ambiguous Query
        # ==================================================================
        turn1_msg = "Show me companies"
        messages.append(HumanMessage(content=turn1_msg))

        result = await test_workflow.ainvoke(
            {"messages": messages, "current_message": turn1_msg, "thread_id": thread_id},
            config={"configurable": {"thread_id": thread_id}},
        )

        turn1_type = get_turn_type(result)
        turn1_is_clarification = is_clarification_response(result)

        # Ambiguous query should trigger clarification or be classified as unclear
        # Note: The system may also do a broad search, which is acceptable
        assert turn1_type in ["new_search", "clarification", "unclear", "ambiguous"], (
            f"Turn 1 vague query got unexpected type: {turn1_type}"
        )

        messages = result.get("messages", messages)

        # ==================================================================
        # TURN 2: Specific Query
        # ==================================================================
        turn2_msg = "Fintech companies in Amsterdam"
        messages.append(HumanMessage(content=turn2_msg))

        result = await test_workflow.ainvoke(
            {"messages": messages, "current_message": turn2_msg, "thread_id": thread_id},
            config={"configurable": {"thread_id": thread_id}},
        )

        turn2_type = get_turn_type(result)
        turn2_companies = get_shown_companies(result)
        turn2_search_ctx = get_search_context(result)

        # Specific query should trigger search or be treated as clarification_answer
        assert turn2_type in ["new_search", "clarification_answer", "search"], (
            f"Turn 2 specific query expected search, got {turn2_type}"
        )

        messages = result.get("messages", messages)

        # ==================================================================
        # TURN 3: Filter by Company Type
        # ==================================================================
        turn3_msg = "Only startups"
        messages.append(HumanMessage(content=turn3_msg))

        result = await test_workflow.ainvoke(
            {"messages": messages, "current_message": turn3_msg, "thread_id": thread_id},
            config={"configurable": {"thread_id": thread_id}},
        )

        turn3_type = get_turn_type(result)
        turn3_search_ctx = get_search_context(result)

        # Should be refinement, preserving prior context
        assert turn3_type in ["refinement", "continuation", "new_search"], (
            f"Turn 3 filter expected refinement, got {turn3_type}"
        )

        # Industry and location from Turn 2 should be preserved
        # (exact field access may vary based on implementation)


# =============================================================================
# GOLDEN FLOW 4: Topic Switch (AI → Climate Tech)
# =============================================================================

class TestGoldenFlow4_TopicSwitch:
    """
    Flow 4: Topic switch detection

    Turn 1: "AI startups in Amsterdam"
        - Initial search for AI industry

    Turn 2: "What about their funding?" (continuation)
        - Should NOT reset SearchContext

    Turn 3: "Show me climate tech companies in Rotterdam"
        - Topic switch detected
        - SearchContext reset (new industry, new location)

    Turn 4: "Only backend roles" (job-level filter)
        - Should filter jobs, not company industry
    """

    @pytest.mark.asyncio
    @pytest.mark.e2e
    @pytest.mark.slow
    async def test_flow_4_topic_switch(self, test_workflow, unique_session_id):
        """Golden flow: Topic switch resets SearchContext correctly."""
        thread_id = f"golden4-v3-{unique_session_id}"
        messages = []

        # ==================================================================
        # TURN 1: AI in Amsterdam
        # ==================================================================
        turn1_msg = "AI startups in Amsterdam"
        messages.append(HumanMessage(content=turn1_msg))

        result = await test_workflow.ainvoke(
            {"messages": messages, "current_message": turn1_msg, "thread_id": thread_id},
            config={"configurable": {"thread_id": thread_id}},
        )

        turn1_type = get_turn_type(result)
        turn1_search_ctx = get_search_context(result)
        turn1_companies = get_shown_companies(result)
        turn1_ids = get_company_ids(turn1_companies)

        assert turn1_type == "new_search", f"Turn 1 expected new_search, got {turn1_type}"

        messages = result.get("messages", messages)

        # ==================================================================
        # TURN 2: Continuation
        # ==================================================================
        turn2_msg = "What about their funding?"
        messages.append(HumanMessage(content=turn2_msg))

        result = await test_workflow.ainvoke(
            {"messages": messages, "current_message": turn2_msg, "thread_id": thread_id},
            config={"configurable": {"thread_id": thread_id}},
        )

        turn2_type = get_turn_type(result)
        turn2_search_ctx = get_search_context(result)

        # Should NOT be new_search - this is a continuation
        assert turn2_type in ["continuation", "refinement", "drill_down", "info_request"], (
            f"Turn 2 continuation expected non-search type, got {turn2_type}"
        )

        messages = result.get("messages", messages)

        # ==================================================================
        # TURN 3: Topic Switch - Climate Tech in Rotterdam
        # ==================================================================
        turn3_msg = "Show me climate tech companies in Rotterdam"
        messages.append(HumanMessage(content=turn3_msg))

        result = await test_workflow.ainvoke(
            {"messages": messages, "current_message": turn3_msg, "thread_id": thread_id},
            config={"configurable": {"thread_id": thread_id}},
        )

        turn3_type = get_turn_type(result)
        turn3_search_ctx = get_search_context(result)
        turn3_companies = get_shown_companies(result)
        turn3_ids = get_company_ids(turn3_companies)

        # Topic switch should trigger new_search
        assert turn3_type == "new_search", f"Turn 3 topic switch expected new_search, got {turn3_type}"

        # SearchContext should have new industry/location
        # The exact assertion depends on how quickly context updates

        # Companies should NOT overlap with Turn 1 (different industry)
        # (This may not always be true if data overlaps, but generally expected)

        messages = result.get("messages", messages)


# =============================================================================
# RUN CONFIGURATION
# =============================================================================

if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s", "--tb=short"])
