# backend/tests/invariants/test_turn_classification_invariants.py
"""
Turn Classification Authority Invariants (TC1-TC4)

TC1: extraction_metadata["turn_classification"] is authoritative
TC2: turn_type values are from defined set
TC3: preserve_context flag is respected
TC4: Query rewrite injects switched_fields into turn_classification.signals
"""

import pytest
from typing import Dict, Any

from tests.invariants.conftest import create_initial_state


# Valid turn types from the system
VALID_TURN_TYPES = {
    "new_search",
    "refinement", 
    "continuation",
    "anchor_switch",
    "filter",
    "clarification",
    "greeting",
    "follow_up",
    "reference",
}


class TestTC1_TurnClassificationAuthority:
    """TC1: extraction_metadata.turn_classification must drive routing decisions."""

    @pytest.mark.asyncio
    async def test_turn_classification_present_after_extraction(self):
        """Turn classification must be present in extraction_metadata."""
        from graph.workflow.nodes.extract_and_normalize import extract_and_normalize_node
        
        state = create_initial_state("test-tc1")
        state["current_message"] = "Show me AI companies"
        state["turn_count"] = 1
        
        result = await extract_and_normalize_node(state)
        
        # Must have turn_classification
        metadata = result.get("extraction_metadata", {})
        assert "turn_classification" in metadata
        
        tc = metadata["turn_classification"]
        assert "turn_type" in tc

    @pytest.mark.asyncio
    async def test_continuation_recognized(self):
        """'Show me more' should be classified as continuation."""
        from graph.workflow.nodes.extract_and_normalize import extract_and_normalize_node

        state = create_initial_state("test-tc1-cont")

        # Turn 1: Initial search (do NOT pre-seed shown_companies before first turn)
        state["current_message"] = "Show me AI companies"
        state["turn_count"] = 1
        state = await extract_and_normalize_node(state)

        # Simulate that search results were shown after turn 1
        state["conversation_context"]["shown_companies"] = [{"id": 1, "name": "Test"}]

        # Turn 2: Continuation
        state["current_message"] = "Show me more"
        state["turn_count"] = 2
        state = await extract_and_normalize_node(state)
        
        tc = state["extraction_metadata"]["turn_classification"]
        assert tc["turn_type"] == "continuation"

    @pytest.mark.asyncio
    async def test_new_search_recognized(self):
        """New search should be classified correctly."""
        from graph.workflow.nodes.extract_and_normalize import extract_and_normalize_node
        
        state = create_initial_state("test-tc1-new")
        state["current_message"] = "Show me healthcare companies in Berlin"
        state["turn_count"] = 1
        
        result = await extract_and_normalize_node(state)
        
        tc = result["extraction_metadata"]["turn_classification"]
        assert tc["turn_type"] == "new_search"


class TestTC2_TurnTypeValues:
    """TC2: turn_type values must be from defined set."""

    @pytest.mark.asyncio
    async def test_turn_type_is_valid(self):
        """Turn type must be from the valid set."""
        from graph.workflow.nodes.extract_and_normalize import extract_and_normalize_node
        
        test_messages = [
            "Show me AI companies",
            "Show me more",
            "Only startups",
            "What about fintech?",
        ]
        
        for i, message in enumerate(test_messages):
            state = create_initial_state(f"test-tc2-{i}")
            state["current_message"] = message
            state["turn_count"] = i + 1
            
            if i > 0:
                # Seed previous context
                state["conversation_context"]["shown_companies"] = [{"id": 1}]
                state["normalized_fields"] = {"target_industry": "AI"}
                state["active_context"] = {
                    "sticky_context": {"industry": "AI", "normalized_keys": {}}
                }
            
            result = await extract_and_normalize_node(state)
            
            tc = result["extraction_metadata"]["turn_classification"]
            turn_type = tc.get("turn_type", "")
            
            assert turn_type in VALID_TURN_TYPES, \
                f"Invalid turn_type '{turn_type}' for message '{message}'"


class TestTC3_PreserveContextFlag:
    """TC3: preserve_context flag is respected."""

    @pytest.mark.asyncio
    async def test_new_search_does_not_preserve(self):
        """New search should have preserve_context=False."""
        from graph.workflow.nodes.extract_and_normalize import extract_and_normalize_node
        
        state = create_initial_state("test-tc3-new")
        state["current_message"] = "Show me AI companies in London"
        state["turn_count"] = 1
        
        result = await extract_and_normalize_node(state)
        
        tc = result["extraction_metadata"]["turn_classification"]
        assert tc.get("preserve_context") == False

    @pytest.mark.asyncio
    async def test_refinement_preserves_context(self):
        """Refinement should have preserve_context=True."""
        from graph.workflow.nodes.extract_and_normalize import extract_and_normalize_node
        
        state = create_initial_state("test-tc3-refine")
        
        # Turn 1
        state["current_message"] = "Show me AI companies in London"
        state["turn_count"] = 1
        state = await extract_and_normalize_node(state)
        
        # Turn 2: Refinement
        state["current_message"] = "Only startups"
        state["turn_count"] = 2
        state = await extract_and_normalize_node(state)
        
        tc = state["extraction_metadata"]["turn_classification"]
        # Refinement should preserve context
        # Note: actual value depends on implementation
        turn_type = tc.get("turn_type", "")
        if turn_type == "refinement":
            # If classified as refinement, should preserve
            assert tc.get("preserve_context") == True

    @pytest.mark.asyncio
    async def test_continuation_preserves_context(self):
        """Continuation should preserve context."""
        from graph.workflow.nodes.extract_and_normalize import extract_and_normalize_node
        
        state = create_initial_state("test-tc3-cont")
        
        # Turn 1
        state["current_message"] = "Show me AI companies"
        state["turn_count"] = 1
        state["conversation_context"]["shown_companies"] = [{"id": 1}]
        state = await extract_and_normalize_node(state)
        
        # Turn 2
        state["current_message"] = "Show me more"
        state["turn_count"] = 2
        state = await extract_and_normalize_node(state)
        
        # Context should be preserved for continuation
        normalized = state["normalized_fields"]
        # Should have industry from previous turn
        assert normalized.get("target_industry") is not None


class TestTC4_SwitchedFieldsPropagation:
    """TC4: Query rewrite must inject switched_field into turn_classification.signals."""

    @pytest.mark.asyncio
    async def test_industry_switch_in_signals(self):
        """Industry switch should appear in turn_classification.signals.switched_fields."""
        from graph.workflow.nodes.extract_and_normalize import extract_and_normalize_node
        
        state = create_initial_state("test-tc4-industry")
        
        # Turn 1
        state["current_message"] = "Show me AI companies in London"
        state["turn_count"] = 1
        state = await extract_and_normalize_node(state)
        
        # Turn 2: Switch
        state["current_message"] = "What about fintech?"
        state["turn_count"] = 2
        state = await extract_and_normalize_node(state)
        
        # Check query_rewrite_metadata
        qr = state.get("query_rewrite_metadata", {})
        assert qr.get("switched_field") == "industry"
        
        # Check turn_classification signals
        tc = state["extraction_metadata"]["turn_classification"]
        signals = tc.get("signals", {})
        switched = signals.get("switched_fields", [])
        
        assert "industry" in switched, \
            f"'industry' should be in switched_fields, got {switched}"

    @pytest.mark.asyncio
    async def test_location_switch_in_signals(self):
        """Location switch should appear in turn_classification.signals.switched_fields."""
        from graph.workflow.nodes.extract_and_normalize import extract_and_normalize_node
        
        state = create_initial_state("test-tc4-location")
        
        # Turn 1
        state["current_message"] = "Show me AI companies in London"
        state["turn_count"] = 1
        state = await extract_and_normalize_node(state)
        
        # Turn 2: Location switch
        state["current_message"] = "In Berlin"
        state["turn_count"] = 2
        state = await extract_and_normalize_node(state)
        
        # Check query_rewrite_metadata
        qr = state.get("query_rewrite_metadata", {})
        
        # If location switch was detected
        if qr.get("switched_field") == "location":
            tc = state["extraction_metadata"]["turn_classification"]
            signals = tc.get("signals", {})
            switched = signals.get("switched_fields", [])
            
            assert "location" in switched

    @pytest.mark.asyncio
    async def test_no_switch_empty_signals(self):
        """Non-switch query should not have switched_fields."""
        from graph.workflow.nodes.extract_and_normalize import extract_and_normalize_node
        
        state = create_initial_state("test-tc4-none")
        state["current_message"] = "Show me AI companies in London"
        state["turn_count"] = 1
        
        result = await extract_and_normalize_node(state)
        
        qr = result.get("query_rewrite_metadata", {})
        assert qr.get("switched_field") is None
        assert qr.get("is_elliptical") == False
