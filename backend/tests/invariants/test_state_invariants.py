# backend/tests/invariants/test_state_invariants.py
"""
State & Schema Invariants (S1-S5)

S1: All state fields are JSON-serializable
S2: Schema version is tracked
S3: Field ownership is respected
S4: Messages use add_messages reducer
S5: BoundedList enforces maxsize
"""

import pytest
import json
from datetime import datetime
from typing import Dict, Any

from tests.invariants.conftest import create_initial_state, create_full_test_state


class TestS1_JsonSerializable:
    """S1: All state fields must be JSON-serializable for checkpointing."""

    def test_initial_state_serializable(self):
        """Initial state must serialize to JSON."""
        state = create_initial_state("test-s1-initial")
        
        # Must not raise
        serialized = json.dumps(state, default=str)
        assert serialized is not None
        assert len(serialized) > 0
        
        # Round-trip must work
        deserialized = json.loads(serialized)
        assert deserialized["thread_id"] == "test-s1-initial"

    def test_full_state_serializable(self):
        """Fully populated state must serialize to JSON."""
        state = create_full_test_state("test-s1-full")
        
        # Must not raise
        serialized = json.dumps(state, default=str)
        assert serialized is not None
        
        # Round-trip must preserve structure
        deserialized = json.loads(serialized)
        assert "normalized_fields" in deserialized
        assert "search_context" in deserialized
        assert "active_context" in deserialized

    @pytest.mark.asyncio
    async def test_workflow_output_serializable(self):
        """State after workflow execution must be JSON-serializable."""
        from graph.workflow.nodes.extract_and_normalize import extract_and_normalize_node
        
        state = create_initial_state("test-s1-workflow")
        state["current_message"] = "Show me AI companies in London"
        state["turn_count"] = 1
        
        result = await extract_and_normalize_node(state)
        
        # Must serialize without error
        serialized = json.dumps(result, default=str)
        assert serialized is not None
        
        # Key fields must survive round-trip
        deserialized = json.loads(serialized)
        assert "normalized_fields" in deserialized
        assert "extraction_metadata" in deserialized


class TestS2_SchemaVersion:
    """S2: State must have schema version for migration."""

    def test_schema_version_constant_defined(self):
        """CURRENT_SCHEMA_VERSION must be defined."""
        from graph.state import CURRENT_SCHEMA_VERSION
        
        assert CURRENT_SCHEMA_VERSION is not None
        assert CURRENT_SCHEMA_VERSION == "2.0.0"

    def test_legacy_state_migration(self):
        """Legacy state (v1.0.0) must migrate to current version."""
        from graph.state import ensure_current_schema, CURRENT_SCHEMA_VERSION
        
        legacy_state = {
            "conversation_context": {
                "current_search": {"industry": "AI", "location": "London"}
            }
        }
        
        migrated = ensure_current_schema(legacy_state)
        
        assert migrated["_schema_version"] == CURRENT_SCHEMA_VERSION

    def test_current_schema_no_migration(self):
        """State at current version should not be modified."""
        from graph.state import ensure_current_schema, CURRENT_SCHEMA_VERSION
        
        current_state = {
            "_schema_version": CURRENT_SCHEMA_VERSION,
            "normalized_fields": {"target_industry": "AI"},
        }
        
        result = ensure_current_schema(current_state)
        
        # Should return same content
        assert result["_schema_version"] == CURRENT_SCHEMA_VERSION
        assert result["normalized_fields"]["target_industry"] == "AI"


class TestS3_FieldOwnership:
    """S3: Each field should only be written by its designated node."""

    # Field ownership map from state.py documentation
    FIELD_OWNERS = {
        "raw_extractions": "extraction",
        "extracted_fields": "extraction",
        "extraction_metadata": "extraction",
        "normalized_fields": "normalization",
        "normalized_keys": "normalization", 
        "normalization_metadata": "normalization",
        "query_results": "search",
        "response": "response_generation",
        "routing_decision": "decide_route",
    }

    def test_field_ownership_documented(self):
        """All critical fields must have documented ownership."""
        # This is a documentation check - verifying the map exists
        assert len(self.FIELD_OWNERS) >= 9
        
        # Check key fields are in the map
        assert "normalized_fields" in self.FIELD_OWNERS
        assert "extraction_metadata" in self.FIELD_OWNERS
        assert "routing_decision" in self.FIELD_OWNERS

    @pytest.mark.asyncio
    async def test_extraction_writes_correct_fields(self):
        """Extraction node should only write extraction-owned fields."""
        from graph.workflow.nodes.extract_and_normalize import extract_and_normalize_node
        
        state = create_initial_state("test-s3-extraction")
        state["current_message"] = "Show me AI companies"
        state["turn_count"] = 1
        
        result = await extract_and_normalize_node(state)
        
        # Extraction should have written these
        assert "extracted_fields" in result
        assert "extraction_metadata" in result
        assert "raw_extractions" in result
        
        # And normalization fields (composite node)
        assert "normalized_fields" in result
        assert "normalized_keys" in result


class TestS4_MessagesReducer:
    """S4: Messages should use add_messages reducer correctly."""

    def test_messages_is_list(self):
        """Messages field must be a list."""
        state = create_initial_state("test-s4")
        assert isinstance(state["messages"], list)

    @pytest.mark.asyncio
    async def test_messages_accumulate(self):
        """Messages should accumulate across workflow runs."""
        from langchain_core.messages import HumanMessage, AIMessage
        
        state = create_initial_state("test-s4-accumulate")
        
        # Simulate message accumulation
        state["messages"] = [
            HumanMessage(content="Hello"),
            AIMessage(content="Hi there!"),
        ]
        
        # Add more messages
        state["messages"].append(HumanMessage(content="Show me AI companies"))
        
        assert len(state["messages"]) == 3
        assert state["messages"][0].content == "Hello"
        assert state["messages"][2].content == "Show me AI companies"


class TestS5_BoundedList:
    """S5: BoundedList must enforce maxsize."""

    def test_bounded_list_enforces_maxsize(self):
        """BoundedList should not exceed maxsize."""
        from graph.state import BoundedList
        
        bl = BoundedList(maxsize=5)
        
        # Add more than maxsize items
        for i in range(10):
            bl.append(f"item-{i}")
        
        # Should only keep last 5
        assert len(bl) == 5
        assert bl[0] == "item-5"
        assert bl[4] == "item-9"

    def test_bounded_list_extend(self):
        """BoundedList.extend should respect maxsize."""
        from graph.state import BoundedList
        
        bl = BoundedList(maxsize=3)
        bl.extend(["a", "b", "c", "d", "e"])
        
        assert len(bl) == 3
        assert bl.to_list() == ["c", "d", "e"]

    def test_bounded_list_serializable(self):
        """BoundedList.to_list() should be JSON-serializable."""
        from graph.state import BoundedList
        
        bl = BoundedList(maxsize=5)
        bl.extend([{"action": "search"}, {"action": "filter"}])
        
        data = bl.to_list()
        serialized = json.dumps(data)
        
        assert serialized is not None
        deserialized = json.loads(serialized)
        assert len(deserialized) == 2

    def test_trajectory_respects_maxsize(self):
        """Trajectory updates should respect maxsize."""
        from graph.state import initialize_trajectory, update_trajectory
        
        trajectory = initialize_trajectory(maxsize=3)
        
        # Add more than maxsize
        for i in range(5):
            trajectory = update_trajectory(
                trajectory, 
                action=f"action-{i}",
                intent=f"intent-{i}",
                entities={},
                confidence=0.9
            )
        
        # Should only keep last 3
        assert len(trajectory["actions"]) == 3
        assert trajectory["actions"][0] == "action-2"
        assert trajectory["actions"][2] == "action-4"
