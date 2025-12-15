"""
Golden Smoke Tests for Real Multi-Turn Flows

These tests hit the REAL workflow (no mocking) and validate that:
1. turn_type sequence matches expectations
2. SearchContext changes appropriately
3. shown_companies is non-empty where expected
4. Refinements use context filtering (not fresh DB search) when appropriate

Each test represents a realistic user journey that MUST work correctly.

Reference: docs/TEST_COVERAGE_ANALYSIS.md - Gaps identified in test coverage
"""

import pytest
from typing import Dict, Any, List, Set
from langchain_core.messages import HumanMessage


def get_turn_classification(state: Dict[str, Any]) -> Dict[str, Any]:
    """Extract turn classification from state."""
    extraction_metadata = state.get("extraction_metadata", {})
    return extraction_metadata.get("turn_classification", {})


def get_shown_companies(state: Dict[str, Any]) -> List[Dict]:
    """Extract shown companies from state."""
    return (
        state.get("shown_companies") or
        state.get("conversation_context", {}).get("shown_companies", [])
    )


def get_company_ids(shown_companies: List[Dict]) -> Set[str]:
    """Extract company IDs from shown_companies list."""
    ids = set()
    for company in shown_companies or []:
        company_id = company.get("id") or company.get("company_id") or company.get("name")
        if company_id:
            ids.add(str(company_id))
    return ids


def get_search_context(state: Dict[str, Any]) -> Dict[str, Any]:
    """Extract SearchContext from state."""
    return state.get("conversation_context", {}).get("current_search", {})


def get_response(state: Dict[str, Any]) -> str:
    """Extract response message from state."""
    return state.get("response", "") or state.get("message", "")


class TestGoldenFlow1_SearchRefinementDrilldown:
    """
    Flow 1: Search → Refinement → Company Drill-down

    Turn 1: "Show me fintech companies in Europe"
    Turn 2: "Which ones are in London?" (refinement)
    Turn 3: "Tell me more about the first one" (drill-down)

    Expected:
    - Turn 1: new_search, companies returned
    - Turn 2: refinement, preserve_shown=True, subset of Turn 1
    - Turn 3: continuation, positional resolved, company details in response
    """

    @pytest.mark.asyncio
    @pytest.mark.e2e
    @pytest.mark.slow
    async def test_flow_1_search_refinement_drilldown(self, test_workflow, unique_session_id):
        """Golden flow: Search → Refinement → Drill-down."""
        thread_id = f"golden1-{unique_session_id}"
        messages = []
        turn_types = []

        # ================================================================
        # TURN 1: Initial Search
        # ================================================================
        turn1_msg = "Show me fintech companies in Europe"
        messages.append(HumanMessage(content=turn1_msg))

        result = await test_workflow.ainvoke(
            {"messages": messages, "current_message": turn1_msg, "thread_id": thread_id},
            config={"configurable": {"thread_id": thread_id}},
        )

        turn1_type = get_turn_classification(result).get("turn_type")
        turn1_companies = get_shown_companies(result)
        turn1_ids = get_company_ids(turn1_companies)
        turn_types.append(turn1_type)

        # Assertions for Turn 1
        assert turn1_type == "new_search", f"Turn 1 expected new_search, got {turn1_type}"
        assert len(turn1_companies) > 0, "Turn 1 should return companies"

        messages = result.get("messages", messages)

        # ================================================================
        # TURN 2: Refinement by Location
        # ================================================================
        turn2_msg = "Which ones are in London?"
        messages.append(HumanMessage(content=turn2_msg))

        result = await test_workflow.ainvoke(
            {"messages": messages, "current_message": turn2_msg, "thread_id": thread_id},
            config={"configurable": {"thread_id": thread_id}},
        )

        turn2_classification = get_turn_classification(result)
        turn2_type = turn2_classification.get("turn_type")
        turn2_companies = get_shown_companies(result)
        turn2_ids = get_company_ids(turn2_companies)
        turn_types.append(turn2_type)

        # Assertions for Turn 2
        assert turn2_type == "refinement", f"Turn 2 expected refinement, got {turn2_type}"
        assert turn2_classification.get("preserve_shown") is True, "Refinement must preserve_shown"

        # Turn 2 should be subset of Turn 1 (context filtering)
        if turn1_ids and turn2_ids:
            assert turn2_ids.issubset(turn1_ids), (
                f"Refinement should filter from shown. "
                f"Turn 1: {len(turn1_ids)}, Turn 2: {len(turn2_ids)}"
            )

        messages = result.get("messages", messages)

        # ================================================================
        # TURN 3: Drill-down on First Company
        # ================================================================
        turn3_msg = "Tell me more about the first one"
        messages.append(HumanMessage(content=turn3_msg))

        result = await test_workflow.ainvoke(
            {"messages": messages, "current_message": turn3_msg, "thread_id": thread_id},
            config={"configurable": {"thread_id": thread_id}},
        )

        turn3_classification = get_turn_classification(result)
        turn3_type = turn3_classification.get("turn_type")
        turn_types.append(turn3_type)
        response = get_response(result)

        # Assertions for Turn 3
        assert turn3_type == "continuation", f"Turn 3 expected continuation, got {turn3_type}"

        # Check positional resolution happened
        positional = turn3_classification.get("signals", {}).get("positional_resolution", {})
        if positional:
            assert positional.get("resolved") is True, "Positional reference should be resolved"

        # Verify turn type sequence
        expected_sequence = ["new_search", "refinement", "continuation"]
        assert turn_types == expected_sequence, f"Turn sequence mismatch: {turn_types} vs {expected_sequence}"


class TestGoldenFlow2_PreferenceRefinements:
    """
    Flow 2: Search → Preference Refinements (Visa, Remote)

    Turn 1: "Show me fintech companies in Utrecht"
    Turn 2: "Which ones sponsor visas?" (preference refinement)
    Turn 3: "Only remote ones" (another preference)

    Expected:
    - Turn 1: new_search
    - Turn 2: refinement with visa filter
    - Turn 3: refinement with remote filter, SearchContext accumulated
    """

    @pytest.mark.asyncio
    @pytest.mark.e2e
    @pytest.mark.slow
    async def test_flow_2_preference_refinements(self, test_workflow, unique_session_id):
        """Golden flow: Search → Visa filter → Remote filter."""
        thread_id = f"golden2-{unique_session_id}"
        messages = []
        turn_types = []

        # ================================================================
        # TURN 1: Initial Search (specific location)
        # ================================================================
        turn1_msg = "Show me fintech companies in Utrecht"
        messages.append(HumanMessage(content=turn1_msg))

        result = await test_workflow.ainvoke(
            {"messages": messages, "current_message": turn1_msg, "thread_id": thread_id},
            config={"configurable": {"thread_id": thread_id}},
        )

        turn1_type = get_turn_classification(result).get("turn_type")
        turn_types.append(turn1_type)

        assert turn1_type == "new_search", f"Turn 1 expected new_search, got {turn1_type}"

        messages = result.get("messages", messages)

        # ================================================================
        # TURN 2: Visa Sponsorship Filter
        # ================================================================
        turn2_msg = "Which ones sponsor visas?"
        messages.append(HumanMessage(content=turn2_msg))

        result = await test_workflow.ainvoke(
            {"messages": messages, "current_message": turn2_msg, "thread_id": thread_id},
            config={"configurable": {"thread_id": thread_id}},
        )

        turn2_classification = get_turn_classification(result)
        turn2_type = turn2_classification.get("turn_type")
        turn_types.append(turn2_type)

        # This should be refinement (adding constraint to existing search)
        assert turn2_type == "refinement", f"Turn 2 expected refinement, got {turn2_type}"

        messages = result.get("messages", messages)

        # ================================================================
        # TURN 3: Remote Work Filter
        # ================================================================
        turn3_msg = "Only the remote ones"
        messages.append(HumanMessage(content=turn3_msg))

        result = await test_workflow.ainvoke(
            {"messages": messages, "current_message": turn3_msg, "thread_id": thread_id},
            config={"configurable": {"thread_id": thread_id}},
        )

        turn3_type = get_turn_classification(result).get("turn_type")
        turn_types.append(turn3_type)

        assert turn3_type == "refinement", f"Turn 3 expected refinement, got {turn3_type}"

        # Verify turn type sequence
        expected_sequence = ["new_search", "refinement", "refinement"]
        assert turn_types == expected_sequence, f"Turn sequence mismatch: {turn_types} vs {expected_sequence}"


class TestGoldenFlow3_ClarificationToSearch:
    """
    Flow 3: Ambiguous Query → Clarification → Search

    Turn 1: "Show me companies" (vague)
    Turn 2: "Fintech in Amsterdam" (answer with search criteria)
    Turn 3: "Just startups" (refinement)

    Expected:
    - Turn 1: triggers clarification OR general search
    - Turn 2: new_search (clarification answered with actionable data)
    - Turn 3: refinement
    """

    @pytest.mark.asyncio
    @pytest.mark.e2e
    @pytest.mark.slow
    async def test_flow_3_clarification_to_search(self, test_workflow, unique_session_id):
        """Golden flow: Vague → Clarification answer → Refinement."""
        thread_id = f"golden3-{unique_session_id}"
        messages = []
        turn_types = []

        # ================================================================
        # TURN 1: Vague Query
        # ================================================================
        turn1_msg = "Show me companies"
        messages.append(HumanMessage(content=turn1_msg))

        result = await test_workflow.ainvoke(
            {"messages": messages, "current_message": turn1_msg, "thread_id": thread_id},
            config={"configurable": {"thread_id": thread_id}},
        )

        turn1_type = get_turn_classification(result).get("turn_type")
        turn_types.append(turn1_type)

        # Vague query may trigger clarification or do best-effort search
        assert turn1_type in ["new_search", "clarification"], f"Turn 1 got {turn1_type}"

        messages = result.get("messages", messages)

        # ================================================================
        # TURN 2: Specific Criteria (clarification answer)
        # ================================================================
        turn2_msg = "Fintech in Amsterdam"
        messages.append(HumanMessage(content=turn2_msg))

        result = await test_workflow.ainvoke(
            {"messages": messages, "current_message": turn2_msg, "thread_id": thread_id},
            config={"configurable": {"thread_id": thread_id}},
        )

        turn2_type = get_turn_classification(result).get("turn_type")
        turn2_companies = get_shown_companies(result)
        turn_types.append(turn2_type)

        # Should be new_search (clarification answered with search criteria)
        assert turn2_type == "new_search", f"Turn 2 expected new_search, got {turn2_type}"
        assert len(turn2_companies) > 0, "Turn 2 should return companies"

        messages = result.get("messages", messages)

        # ================================================================
        # TURN 3: Refinement
        # ================================================================
        turn3_msg = "Just startups"
        messages.append(HumanMessage(content=turn3_msg))

        result = await test_workflow.ainvoke(
            {"messages": messages, "current_message": turn3_msg, "thread_id": thread_id},
            config={"configurable": {"thread_id": thread_id}},
        )

        turn3_type = get_turn_classification(result).get("turn_type")
        turn_types.append(turn3_type)

        assert turn3_type == "refinement", f"Turn 3 expected refinement, got {turn3_type}"


class TestGoldenFlow4_TopicSwitch:
    """
    Flow 4: Topic Switch (Industry Change)

    Turn 1: "Show me AI startups in Amsterdam"
    Turn 2: "Show me more" (continuation)
    Turn 3: "Actually show me climate tech in Rotterdam" (new search)
    Turn 4: "Only backend roles" (refinement)

    Expected:
    - Turn 1: new_search
    - Turn 2: continuation
    - Turn 3: new_search (topic switch clears context)
    - Turn 4: refinement
    """

    @pytest.mark.asyncio
    @pytest.mark.e2e
    @pytest.mark.slow
    async def test_flow_4_topic_switch(self, test_workflow, unique_session_id):
        """Golden flow: Search → Continuation → Topic Switch → Refinement."""
        thread_id = f"golden4-{unique_session_id}"
        messages = []
        turn_types = []

        # ================================================================
        # TURN 1: Initial Search (AI in Amsterdam)
        # ================================================================
        turn1_msg = "Show me AI startups in Amsterdam"
        messages.append(HumanMessage(content=turn1_msg))

        result = await test_workflow.ainvoke(
            {"messages": messages, "current_message": turn1_msg, "thread_id": thread_id},
            config={"configurable": {"thread_id": thread_id}},
        )

        turn1_type = get_turn_classification(result).get("turn_type")
        turn1_companies = get_shown_companies(result)
        turn1_ids = get_company_ids(turn1_companies)
        turn_types.append(turn1_type)

        assert turn1_type == "new_search", f"Turn 1 expected new_search, got {turn1_type}"

        messages = result.get("messages", messages)

        # ================================================================
        # TURN 2: Continuation
        # ================================================================
        turn2_msg = "Show me more"
        messages.append(HumanMessage(content=turn2_msg))

        result = await test_workflow.ainvoke(
            {"messages": messages, "current_message": turn2_msg, "thread_id": thread_id},
            config={"configurable": {"thread_id": thread_id}},
        )

        turn2_type = get_turn_classification(result).get("turn_type")
        turn_types.append(turn2_type)

        assert turn2_type == "continuation", f"Turn 2 expected continuation, got {turn2_type}"

        messages = result.get("messages", messages)

        # ================================================================
        # TURN 3: Topic Switch (climate tech in Rotterdam)
        # ================================================================
        turn3_msg = "Actually show me climate tech companies in Rotterdam"
        messages.append(HumanMessage(content=turn3_msg))

        result = await test_workflow.ainvoke(
            {"messages": messages, "current_message": turn3_msg, "thread_id": thread_id},
            config={"configurable": {"thread_id": thread_id}},
        )

        turn3_classification = get_turn_classification(result)
        turn3_type = turn3_classification.get("turn_type")
        turn3_companies = get_shown_companies(result)
        turn3_ids = get_company_ids(turn3_companies)
        turn_types.append(turn3_type)

        assert turn3_type == "new_search", f"Turn 3 expected new_search (topic switch), got {turn3_type}"
        assert turn3_classification.get("preserve_context") is False, "Topic switch must NOT preserve context"

        # Turn 3 companies should NOT be from Turn 1 (different industry)
        if turn1_ids and turn3_ids:
            overlap = turn1_ids.intersection(turn3_ids)
            # Some overlap might occur if companies span industries, but shouldn't be identical
            assert turn3_ids != turn1_ids, "Topic switch should return different companies"

        messages = result.get("messages", messages)

        # ================================================================
        # TURN 4: Refinement
        # ================================================================
        turn4_msg = "Only backend roles"
        messages.append(HumanMessage(content=turn4_msg))

        result = await test_workflow.ainvoke(
            {"messages": messages, "current_message": turn4_msg, "thread_id": thread_id},
            config={"configurable": {"thread_id": thread_id}},
        )

        turn4_type = get_turn_classification(result).get("turn_type")
        turn_types.append(turn4_type)

        assert turn4_type == "refinement", f"Turn 4 expected refinement, got {turn4_type}"

        # Verify turn type sequence
        expected_sequence = ["new_search", "continuation", "new_search", "refinement"]
        assert turn_types == expected_sequence, f"Turn sequence mismatch: {turn_types} vs {expected_sequence}"


class TestSearchContextChanges:
    """
    Tests for SearchContext state changes across turns.

    Verifies that:
    - SearchContext is created on new_search
    - SearchContext accumulates on refinement
    - SearchContext is cleared on topic switch
    """

    @pytest.mark.asyncio
    @pytest.mark.e2e
    async def test_search_context_created_on_new_search(self, test_workflow, unique_session_id):
        """SearchContext should be created on new_search."""
        thread_id = f"ctx-create-{unique_session_id}"

        result = await test_workflow.ainvoke(
            {
                "messages": [HumanMessage(content="Show me fintech in Berlin")],
                "current_message": "Show me fintech in Berlin",
                "thread_id": thread_id,
            },
            config={"configurable": {"thread_id": thread_id}},
        )

        context = get_search_context(result)
        extracted = result.get("extracted_fields", {})
        normalized = result.get("normalized_fields", {})

        # Should have industry set somewhere
        has_industry = (
            context.get("industry") or
            extracted.get("target_industry") or
            normalized.get("target_industry")
        )
        assert has_industry, "SearchContext should have industry after search"

    @pytest.mark.asyncio
    @pytest.mark.e2e
    async def test_search_context_cleared_on_topic_switch(self, test_workflow, unique_session_id):
        """SearchContext should be cleared on topic switch (new_search)."""
        thread_id = f"ctx-clear-{unique_session_id}"
        messages = []

        # Turn 1: Fintech
        messages.append(HumanMessage(content="Show me fintech companies"))
        result = await test_workflow.ainvoke(
            {"messages": messages, "current_message": "Show me fintech companies", "thread_id": thread_id},
            config={"configurable": {"thread_id": thread_id}},
        )
        messages = result.get("messages", messages)

        # Turn 2: Healthcare (topic switch)
        messages.append(HumanMessage(content="Show me healthcare companies instead"))
        result = await test_workflow.ainvoke(
            {"messages": messages, "current_message": "Show me healthcare companies instead", "thread_id": thread_id},
            config={"configurable": {"thread_id": thread_id}},
        )

        turn2_classification = get_turn_classification(result)

        if turn2_classification.get("turn_type") == "new_search":
            assert turn2_classification.get("preserve_context") is False, \
                "Topic switch should have preserve_context=False"


class TestContextFilteringBehavior:
    """
    Tests to verify refinements use context filtering, not fresh DB search.

    This is critical for performance and user experience - refinements should
    filter the already-shown companies, not hit the database again.
    """

    @pytest.mark.asyncio
    @pytest.mark.e2e
    async def test_refinement_filters_shown_companies(self, test_workflow, unique_session_id):
        """Refinement should filter existing shown_companies, not re-query DB."""
        thread_id = f"filter-{unique_session_id}"
        messages = []

        # Turn 1: Get companies
        messages.append(HumanMessage(content="Show me tech companies in Europe"))
        result = await test_workflow.ainvoke(
            {"messages": messages, "current_message": "Show me tech companies in Europe", "thread_id": thread_id},
            config={"configurable": {"thread_id": thread_id}},
        )

        turn1_companies = get_shown_companies(result)
        turn1_ids = get_company_ids(turn1_companies)

        if not turn1_companies:
            pytest.skip("No companies returned to test filtering")

        messages = result.get("messages", messages)

        # Turn 2: Refinement
        messages.append(HumanMessage(content="Only the startups"))
        result = await test_workflow.ainvoke(
            {"messages": messages, "current_message": "Only the startups", "thread_id": thread_id},
            config={"configurable": {"thread_id": thread_id}},
        )

        turn2_classification = get_turn_classification(result)
        turn2_companies = get_shown_companies(result)
        turn2_ids = get_company_ids(turn2_companies)

        if turn2_classification.get("turn_type") == "refinement":
            # Turn 2 results should be subset (or equal if no filter effect)
            if turn2_ids:
                assert turn2_ids.issubset(turn1_ids), \
                    f"Refinement should filter, not add. T1: {len(turn1_ids)}, T2: {len(turn2_ids)}"
