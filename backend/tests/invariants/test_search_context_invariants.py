# backend/tests/invariants/test_search_context_invariants.py
"""
SearchContext & Anchors Invariants (SC1-SC6)

SC1: SearchContext is SSOT for search params
SC2: set_search_context() serializes to JSON-safe dict
SC3: Anchors persist across turns (LOCKED state)
SC4: AnchorManager.should_update_anchor() is single decision point
SC5: switched_field unlocks correct anchor
SC6: No cross-turn contamination
"""

import pytest
from typing import Dict, Any

from tests.invariants.conftest import create_initial_state, create_full_test_state


class TestSC1_SearchContextSSOT:
    """SC1: SearchContext is SSOT for search params."""

    def test_get_search_context_from_canonical(self):
        """get_search_context should read from state['search_context']."""
        from core.search_context import get_search_context, SearchContext
        
        state = {
            "search_context": {
                "industry": "Artificial Intelligence",
                "location": "London, UK",
                "turn_number": 1,
                "source": "search_companies",
            }
        }
        
        ctx = get_search_context(state)
        
        assert ctx.industry == "Artificial Intelligence"
        assert ctx.location == "London, UK"

    def test_get_search_context_fallback_to_legacy(self):
        """get_search_context should fall back to legacy locations when needed."""
        from core.search_context import get_search_context
        
        # State without search_context (legacy format)
        state = {
            "conversation_context": {
                "current_search": {"industry": "Healthcare"}
            },
            "normalized_fields": {
                "location": "Berlin"
            }
        }
        
        ctx = get_search_context(state)
        
        assert ctx.industry == "Healthcare"
        assert ctx.location == "Berlin"

    def test_empty_state_returns_empty_context(self):
        """Empty state should return empty SearchContext."""
        from core.search_context import get_search_context
        
        state = {}
        ctx = get_search_context(state)
        
        assert ctx.is_empty()


class TestSC2_SetSearchContextSerializes:
    """SC2: set_search_context() must serialize to JSON-safe dict."""

    def test_set_search_context_stores_dict(self):
        """set_search_context should store dict, not object."""
        from core.search_context import set_search_context, SearchContext
        
        state = {"thread_id": "test-sc2"}
        ctx = SearchContext(
            industry="AI",
            location="London",
            turn_number=1,
            source="test"
        )
        
        set_search_context(state, ctx)
        
        # Must be dict, not SearchContext object
        assert isinstance(state["search_context"], dict)
        assert not isinstance(state["search_context"], SearchContext)
        
        # Must have correct values
        assert state["search_context"]["industry"] == "AI"
        assert state["search_context"]["location"] == "London"

    def test_set_search_context_json_serializable(self):
        """State after set_search_context must be JSON-serializable."""
        import json
        from core.search_context import set_search_context, SearchContext
        
        state = {"thread_id": "test-sc2-json"}
        ctx = SearchContext(
            industry="AI",
            location="London",
            skills=["Python", "ML"],
            turn_number=1,
            source="test"
        )
        
        set_search_context(state, ctx)
        
        # Must serialize without error
        serialized = json.dumps(state["search_context"])
        assert serialized is not None


class TestSC3_AnchorPersistence:
    """SC3: Anchors persist across turns (LOCKED state)."""

    @pytest.mark.asyncio
    async def test_anchor_persists_on_refinement(self):
        """Industry/location anchors must persist during refinement."""
        from graph.workflow.nodes.extract_and_normalize import extract_and_normalize_node
        
        state = create_initial_state("test-sc3-persist")
        
        # Turn 1: Set anchors
        state["current_message"] = "Show me AI companies in London"
        state["turn_count"] = 1
        state = await extract_and_normalize_node(state)
        
        turn1_industry = state["normalized_fields"].get("target_industry", "")
        turn1_location = state["normalized_fields"].get("location", "")
        
        assert "Artificial Intelligence" in turn1_industry or "AI" in turn1_industry
        assert "London" in str(turn1_location)
        
        # Turn 2: Refinement (no new industry/location)
        state["current_message"] = "Only startups"
        state["turn_count"] = 2
        state = await extract_and_normalize_node(state)
        
        # Anchors must persist
        turn2_industry = state["normalized_fields"].get("target_industry", "")
        turn2_location = state["normalized_fields"].get("location", "")
        
        assert "Artificial Intelligence" in turn2_industry or turn1_industry in turn2_industry
        assert "London" in str(turn2_location)

    @pytest.mark.asyncio
    async def test_anchor_persists_on_show_more(self):
        """Anchors must persist on 'show me more' continuation."""
        from graph.workflow.nodes.extract_and_normalize import extract_and_normalize_node
        
        state = create_initial_state("test-sc3-more")
        
        # Turn 1
        state["current_message"] = "Show me AI companies in San Francisco"
        state["turn_count"] = 1
        state = await extract_and_normalize_node(state)
        
        # Turn 2: Continuation
        state["current_message"] = "Show me more"
        state["turn_count"] = 2
        state = await extract_and_normalize_node(state)
        
        # Anchors must persist
        industry = state["normalized_fields"].get("target_industry", "")
        location = state["normalized_fields"].get("location", "")
        
        assert industry, "Industry should persist on continuation"
        assert location, "Location should persist on continuation"


class TestSC4_AnchorManagerSingleDecisionPoint:
    """SC4: AnchorManager.should_update_anchor() is single decision point."""

    def test_anchor_manager_decision_structure(self):
        """AnchorManager.should_update_anchor returns proper decision."""
        from graph.components.normalization.normalization_anchor import (
            AnchorManager, AnchorDecision, AnchorState
        )
        
        manager = AnchorManager(
            previous_anchors={"industry": "AI", "normalized_keys": {"target_industry": "ai"}},
            previous_keys={"target_industry": "ai"},
            explicit_fields={},
            thread_id="test-sc4"
        )
        
        decision = manager.should_update_anchor(
            field="target_industry",
            new_value="Fintech",
            new_key="financial_technology",
            confidence=0.9,
            message="show me fintech",
            is_ontology_hit=True
        )
        
        # Must return proper decision object
        assert isinstance(decision, AnchorDecision)
        assert hasattr(decision, "should_update")
        assert hasattr(decision, "final_value")
        assert hasattr(decision, "final_key")
        assert hasattr(decision, "state")
        assert hasattr(decision, "reason")
        assert hasattr(decision, "audit_trail")

    def test_anchor_manager_locked_blocks_change(self):
        """LOCKED anchor should block value change without switch intent."""
        from graph.components.normalization.normalization_anchor import (
            AnchorManager, AnchorState
        )
        
        manager = AnchorManager(
            previous_anchors={
                "industry": "Artificial Intelligence",
                "normalized_keys": {"target_industry": "artificial_intelligence"}
            },
            previous_keys={"target_industry": "artificial_intelligence"},
            explicit_fields={},
            thread_id="test-sc4-locked"
        )
        
        # Try to change without switch intent
        decision = manager.should_update_anchor(
            field="target_industry",
            new_value="Fintech",
            new_key="financial_technology",
            confidence=0.9,
            message="companies in London",  # No switch pattern
            is_ontology_hit=True
        )
        
        # Should be blocked
        assert decision.state == AnchorState.LOCKED
        assert decision.should_update == False
        assert decision.final_value == "Artificial Intelligence"


class TestSC5_SwitchedFieldUnlocksAnchor:
    """SC5: switched_field unlocks correct anchor."""

    @pytest.mark.asyncio
    async def test_industry_switch_via_query_rewrite(self):
        """'What about fintech?' should switch industry anchor."""
        from graph.workflow.nodes.extract_and_normalize import extract_and_normalize_node
        
        state = create_initial_state("test-sc5-switch")
        
        # Turn 1: AI in London
        state["current_message"] = "Show me AI companies in London"
        state["turn_count"] = 1
        state = await extract_and_normalize_node(state)
        
        assert "Artificial Intelligence" in state["normalized_fields"].get("target_industry", "")
        
        # Turn 2: Switch to fintech
        state["current_message"] = "What about fintech?"
        state["turn_count"] = 2
        state = await extract_and_normalize_node(state)
        
        # Verify switch detected
        qr_meta = state.get("query_rewrite_metadata", {})
        assert qr_meta.get("switched_field") == "industry"
        
        # Industry must update
        industry = state["normalized_fields"].get("target_industry", "")
        assert "Financial" in industry or "Fintech" in industry
        
        # Location must persist
        location = str(state["normalized_fields"].get("location", ""))
        assert "London" in location

    @pytest.mark.asyncio
    async def test_location_switch_preserves_industry(self):
        """'In Berlin' should switch location but preserve industry."""
        from graph.workflow.nodes.extract_and_normalize import extract_and_normalize_node
        
        state = create_initial_state("test-sc5-location")
        
        # Turn 1
        state["current_message"] = "Show me fintech companies in London"
        state["turn_count"] = 1
        state = await extract_and_normalize_node(state)
        
        turn1_industry = state["normalized_fields"].get("target_industry", "")
        
        # Turn 2: Location switch
        state["current_message"] = "In Berlin"
        state["turn_count"] = 2
        state = await extract_and_normalize_node(state)
        
        # Location should change
        location = str(state["normalized_fields"].get("location", ""))
        assert "Berlin" in location
        
        # Industry should persist
        turn2_industry = state["normalized_fields"].get("target_industry", "")
        assert turn2_industry == turn1_industry or "Financial" in turn2_industry


class TestSC6_NoCrossTurnContamination:
    """SC6: No cross-turn contamination between searches."""

    @pytest.mark.asyncio
    async def test_new_search_clears_previous(self):
        """Completely new search should not retain old values incorrectly."""
        from graph.workflow.nodes.extract_and_normalize import extract_and_normalize_node
        
        state = create_initial_state("test-sc6-new")
        
        # Turn 1: AI in London
        state["current_message"] = "Show me AI companies in London"
        state["turn_count"] = 1
        state = await extract_and_normalize_node(state)
        
        # Turn 2: Completely new search
        state["current_message"] = "Show me healthcare companies in Berlin"
        state["turn_count"] = 2
        state = await extract_and_normalize_node(state)
        
        industry = state["normalized_fields"].get("target_industry", "").lower()
        location = str(state["normalized_fields"].get("location", "")).lower()
        
        # Should be healthcare in Berlin, not AI in London
        assert "health" in industry or "medical" in industry
        assert "berlin" in location

    @pytest.mark.asyncio 
    async def test_different_threads_isolated(self):
        """Different thread IDs should have isolated state."""
        from graph.workflow.nodes.extract_and_normalize import extract_and_normalize_node
        
        # Thread A
        state_a = create_initial_state("thread-a")
        state_a["current_message"] = "Show me AI companies"
        state_a["turn_count"] = 1
        state_a = await extract_and_normalize_node(state_a)
        
        # Thread B
        state_b = create_initial_state("thread-b")
        state_b["current_message"] = "Show me healthcare companies"
        state_b["turn_count"] = 1
        state_b = await extract_and_normalize_node(state_b)
        
        # Should be different
        industry_a = state_a["normalized_fields"].get("target_industry", "")
        industry_b = state_b["normalized_fields"].get("target_industry", "")
        
        assert industry_a != industry_b
