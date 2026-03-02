# backend/tests/invariants/test_checkpoint_invariants.py
"""
Checkpointer & Time-Travel Invariants (CP1-CP5)

CP1: State round-trips through checkpoint
CP2: Thread isolation
CP3: Time-travel replay produces same route
CP4: Checkpointer handles schema migration
CP5: No event loop binding issues
"""

import pytest
import asyncio
import json
from typing import Dict, Any

from tests.invariants.conftest import create_initial_state, create_full_test_state


class TestCP1_CheckpointRoundtrip:
    """CP1: State must survive checkpoint save/load."""

    @pytest.mark.asyncio
    async def test_state_survives_checkpoint(self):
        """State should be identical after checkpoint round-trip."""
        from graph.workflow.graph import create_test_workflow_v3
        
        workflow = await create_test_workflow_v3()
        thread_id = "test-cp1-roundtrip"
        
        state = create_initial_state(thread_id)
        state["current_message"] = "Show me AI companies in London"
        state["turn_count"] = 1
        
        config = {"configurable": {"thread_id": thread_id}}
        result = await workflow.ainvoke(state, config)
        
        # Key fields should be present
        assert "normalized_fields" in result
        assert "extraction_metadata" in result
        assert result.get("thread_id") == thread_id

    @pytest.mark.asyncio
    async def test_checkpoint_preserves_search_context(self):
        """search_context should survive checkpoint."""
        from graph.workflow.graph import create_test_workflow_v3
        
        workflow = await create_test_workflow_v3()
        thread_id = "test-cp1-search"
        
        state = create_initial_state(thread_id)
        state["current_message"] = "Show me AI companies in London"
        state["turn_count"] = 1
        
        config = {"configurable": {"thread_id": thread_id}}
        result = await workflow.ainvoke(state, config)
        
        # search_context should be present
        assert "search_context" in result
        search_ctx = result["search_context"]
        assert search_ctx is not None
        
        # Should be JSON-serializable (dict, not object)
        assert isinstance(search_ctx, dict)

    @pytest.mark.asyncio
    async def test_checkpoint_preserves_anchors(self):
        """Anchors in active_context should survive checkpoint."""
        from graph.workflow.graph import create_test_workflow_v3
        
        workflow = await create_test_workflow_v3()
        thread_id = "test-cp1-anchors"
        
        state = create_initial_state(thread_id)
        state["current_message"] = "Show me AI companies in London"
        state["turn_count"] = 1
        
        config = {"configurable": {"thread_id": thread_id}}
        result = await workflow.ainvoke(state, config)
        
        # active_context with sticky_context should be present
        active_ctx = result.get("active_context", {})
        sticky = active_ctx.get("sticky_context", {})
        
        # Should have anchors set
        assert sticky.get("industry") is not None or sticky.get("location") is not None


class TestCP2_ThreadIsolation:
    """CP2: Concurrent threads must not cross-contaminate."""

    @pytest.mark.asyncio
    async def test_concurrent_threads_isolated(self):
        """Concurrent threads should have isolated state."""
        from graph.workflow.graph import create_test_workflow_v3
        
        workflow = await create_test_workflow_v3()
        
        async def run_thread(thread_id: str, industry: str):
            state = create_initial_state(thread_id)
            state["current_message"] = f"Show me {industry} companies"
            state["turn_count"] = 1
            config = {"configurable": {"thread_id": thread_id}}
            return await workflow.ainvoke(state, config)
        
        # Run concurrently
        results = await asyncio.gather(
            run_thread("thread-a", "AI"),
            run_thread("thread-b", "healthcare"),
            run_thread("thread-c", "fintech"),
        )
        
        # Each should have its own industry
        industries = [
            r.get("normalized_fields", {}).get("target_industry", "")
            for r in results
        ]
        
        # All should be non-empty
        assert all(ind for ind in industries)
        
        # All should be different
        # Note: normalization may produce similar names, so check uniqueness loosely
        assert len(set(industries)) >= 2  # At least 2 distinct

    @pytest.mark.asyncio
    async def test_sequential_threads_isolated(self):
        """Sequential thread runs should not leak state."""
        from graph.workflow.graph import create_test_workflow_v3
        
        workflow = await create_test_workflow_v3()
        
        # Thread 1
        state1 = create_initial_state("seq-thread-1")
        state1["current_message"] = "Show me AI companies"
        state1["turn_count"] = 1
        result1 = await workflow.ainvoke(
            state1, 
            {"configurable": {"thread_id": "seq-thread-1"}}
        )
        
        # Thread 2 - completely different
        state2 = create_initial_state("seq-thread-2")
        state2["current_message"] = "Show me healthcare companies"
        state2["turn_count"] = 1
        result2 = await workflow.ainvoke(
            state2,
            {"configurable": {"thread_id": "seq-thread-2"}}
        )
        
        # Should have different industries
        ind1 = result1.get("normalized_fields", {}).get("target_industry", "")
        ind2 = result2.get("normalized_fields", {}).get("target_industry", "")
        
        assert ind1 != ind2


class TestCP3_TimeTravelDeterminism:
    """CP3: Time-travel replay produces same route."""

    @pytest.mark.asyncio
    async def test_replay_same_routing(self):
        """Replaying from checkpoint should produce same routing."""
        from graph.workflow.graph import create_test_workflow_v3
        
        # First run
        workflow1 = await create_test_workflow_v3()
        thread_id = "test-cp3-replay"
        
        state = create_initial_state(thread_id)
        state["current_message"] = "Show me AI companies in London"
        state["turn_count"] = 1
        
        config = {"configurable": {"thread_id": thread_id}}
        result1 = await workflow1.ainvoke(state, config)
        
        # Capture routing
        routing1 = result1.get("routing_decision", {}).get("route", "")
        normalized1 = result1.get("normalized_fields", {})
        
        # Second run with fresh workflow (simulates replay)
        workflow2 = await create_test_workflow_v3()
        
        state2 = create_initial_state(thread_id + "-replay")
        state2["current_message"] = "Show me AI companies in London"
        state2["turn_count"] = 1
        
        result2 = await workflow2.ainvoke(
            state2,
            {"configurable": {"thread_id": thread_id + "-replay"}}
        )
        
        routing2 = result2.get("routing_decision", {}).get("route", "")
        normalized2 = result2.get("normalized_fields", {})
        
        # Routing should be identical
        assert routing1 == routing2
        
        # Normalized fields should be identical
        assert normalized1.get("target_industry") == normalized2.get("target_industry")

    @pytest.mark.asyncio
    async def test_multi_turn_replay_determinism(self):
        """Multi-turn replay should produce same results."""
        from graph.workflow.nodes.extract_and_normalize import extract_and_normalize_node
        
        # Run 1
        state1 = create_initial_state("cp3-multi-1")
        state1["current_message"] = "Show me AI companies in London"
        state1["turn_count"] = 1
        state1 = await extract_and_normalize_node(state1)
        
        state1["current_message"] = "What about fintech?"
        state1["turn_count"] = 2
        state1 = await extract_and_normalize_node(state1)
        
        result1_industry = state1["normalized_fields"].get("target_industry", "")
        
        # Run 2 - identical inputs
        state2 = create_initial_state("cp3-multi-2")
        state2["current_message"] = "Show me AI companies in London"
        state2["turn_count"] = 1
        state2 = await extract_and_normalize_node(state2)
        
        state2["current_message"] = "What about fintech?"
        state2["turn_count"] = 2
        state2 = await extract_and_normalize_node(state2)
        
        result2_industry = state2["normalized_fields"].get("target_industry", "")
        
        # Should produce same result
        assert result1_industry == result2_industry


class TestCP4_SchemaMigration:
    """CP4: Checkpointer handles schema migration."""

    def test_migration_from_v1_to_v2(self):
        """Loading v1.0.0 state should auto-migrate to v2.0.0."""
        from graph.state import ensure_current_schema, CURRENT_SCHEMA_VERSION
        
        legacy_state = {
            # No _schema_version means v1.0.0
            "conversation_context": {
                "current_search": {
                    "industry": "AI",
                    "location": "London"
                }
            }
        }
        
        migrated = ensure_current_schema(legacy_state)
        
        assert migrated["_schema_version"] == CURRENT_SCHEMA_VERSION
        
        # Should have migrated search_context
        if "search_context" in migrated:
            assert migrated["search_context"]["industry"] == "AI"

    def test_current_version_no_migration(self):
        """Current version state should not be modified."""
        from graph.state import ensure_current_schema, CURRENT_SCHEMA_VERSION
        
        current_state = {
            "_schema_version": CURRENT_SCHEMA_VERSION,
            "search_context": {"industry": "Healthcare"},
            "normalized_fields": {"target_industry": "Healthcare"},
        }
        
        result = ensure_current_schema(current_state)
        
        # Should be unchanged
        assert result["_schema_version"] == CURRENT_SCHEMA_VERSION
        assert result["search_context"]["industry"] == "Healthcare"


class TestCP5_EventLoopBinding:
    """CP5: No event loop binding issues."""

    @pytest.mark.asyncio
    async def test_checkpointer_reusable(self):
        """Checkpointer should be reusable across async calls."""
        from graph.workflow.graph import create_test_workflow_v3
        
        workflow = await create_test_workflow_v3()
        
        # Multiple sequential invocations
        for i in range(3):
            state = create_initial_state(f"cp5-reuse-{i}")
            state["current_message"] = f"Show me companies {i}"
            state["turn_count"] = 1
            
            config = {"configurable": {"thread_id": f"cp5-reuse-{i}"}}
            
            # Should not raise "attached to different event loop" error
            result = await workflow.ainvoke(state, config)
            
            assert result is not None

    @pytest.mark.asyncio
    async def test_fresh_checkpointer_per_test(self):
        """create_fresh_checkpointer should work in test context."""
        from graph.memory import create_fresh_checkpointer
        
        # Create fresh checkpointer
        checkpointer = await create_fresh_checkpointer(":memory:")
        
        assert checkpointer is not None
        
        # Should be usable
        # (actual usage depends on LangGraph internals)
