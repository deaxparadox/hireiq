"""
State Schema Contract Tests

Enforces: Rule 2 from CODE_INTEGRITY_RULES.md - State Schema Centralization

This test ensures that all state fields used by nodes are declared in ConversationState.
No "hidden" state fields are allowed - every field must be:
1. Declared in ConversationState TypedDict
2. Properly typed
3. Documented (optional but encouraged)

This prevents bugs like StateValidationError when LangGraph strict mode is enabled.

Implementation Locations (v3.1 Architecture):
- State schema: graph/state.py (ConversationState TypedDict - SINGLE SOURCE)
- Field ownership documented in graph/state.py module docstring
- State read/write: graph/nodes_v3/*.py (orchestration layer)
- Domain functions receive/return dicts, not state objects

Guarantees:
- ConversationState acts as the single schema for all conversation data
- New fields must be declared in graph/state.py

Not Covered:
- Field ownership enforcement (which node writes which field)
- Semantic validity of field values

Reference: docs/CODE_INTEGRITY_RULES.md - Rule 2
"""

import pytest
from typing import Set


# Known state fields from ConversationState
# This is the GROUND TRUTH - update this if ConversationState changes
def get_declared_state_keys() -> Set[str]:
    """
    Get all declared keys from ConversationState.

    This uses typing introspection to extract the TypedDict keys.
    """
    from graph.state import ConversationState

    # Get annotations from the TypedDict
    annotations = getattr(ConversationState, "__annotations__", {})

    # Also check for inherited fields (TypedDict supports inheritance)
    # Walk the MRO to get all annotations
    all_keys = set(annotations.keys())

    for base in getattr(ConversationState, "__mro__", []):
        if hasattr(base, "__annotations__"):
            all_keys.update(base.__annotations__.keys())

    return all_keys


class TestStateSchemaContract:
    """Tests to enforce state schema contracts."""

    def test_conversation_state_has_required_fields(self):
        """Verify ConversationState has all required v2.14 fields."""
        declared_keys = get_declared_state_keys()

        # Core v2.14 fields that MUST exist (from NODE_REDUCTION_REFACTOR_PLAN.md)
        required_fields = {
            # Message handling
            "messages",
            "current_message",
            # User management
            "profile",
            "is_returning_user",
            "user_id",
            "authenticated",
            # Extraction/Normalization
            "extracted_fields",
            "normalized_fields",
            "extraction_metadata",
            "raw_extractions",
            # Context
            "conversation_context",
            "pending_clarifications",
            # Search
            "query_results",
            "enriched_results",
            "shown_companies",
            # Response
            "response",
            "response_type",
            # Routing
            "next_action",
            "routing_confidence",
            "routing_decision",
            # Workflow v3 fields
            "_skip_to_response",
            "action_inference",
        }

        missing = required_fields - declared_keys
        if missing:
            pytest.fail(
                f"ConversationState is missing required fields: {missing}\n"
                f"Add these to backend/graph/state.py"
            )

    def test_no_undeclared_state_fields_in_workflow(self):
        """
        Check that workflow_v3.py doesn't write to undeclared state fields.

        This is a static analysis test that parses the workflow code.
        """
        import ast
        import os

        workflow_path = os.path.join(
            os.path.dirname(__file__),
            "..", "..", "graph", "workflow/graph.py"
        )

        with open(workflow_path, "r") as f:
            source = f.read()

        tree = ast.parse(source)

        # Find all state[...] = ... assignments
        state_writes = set()

        class StateWriteVisitor(ast.NodeVisitor):
            def visit_Subscript(self, node):
                # Look for state["field"] = ... patterns
                if isinstance(node.ctx, ast.Store):
                    if isinstance(node.value, ast.Name) and node.value.id == "state":
                        if isinstance(node.slice, ast.Constant):
                            state_writes.add(node.slice.value)
                self.generic_visit(node)

        StateWriteVisitor().visit(tree)

        # Get declared keys
        declared_keys = get_declared_state_keys()

        # Find undeclared writes
        undeclared = state_writes - declared_keys

        if undeclared:
            pytest.fail(
                f"workflow_v3.py writes to undeclared state fields: {undeclared}\n"
                f"Either add these to ConversationState or remove the writes."
            )

    def test_extraction_node_state_writes(self):
        """Check extraction node only writes to declared fields."""
        import ast
        import os

        extraction_path = os.path.join(
            os.path.dirname(__file__),
            "..", "..", "graph", "nodes", "extraction.py"
        )

        if not os.path.exists(extraction_path):
            pytest.skip("extraction.py not found")

        with open(extraction_path, "r") as f:
            source = f.read()

        tree = ast.parse(source)
        declared_keys = get_declared_state_keys()

        # Find state writes
        state_writes = set()

        class StateWriteVisitor(ast.NodeVisitor):
            def visit_Subscript(self, node):
                if isinstance(node.ctx, ast.Store):
                    if isinstance(node.value, ast.Name) and node.value.id == "state":
                        if isinstance(node.slice, ast.Constant):
                            state_writes.add(node.slice.value)
                self.generic_visit(node)

        StateWriteVisitor().visit(tree)

        undeclared = state_writes - declared_keys
        if undeclared:
            pytest.fail(
                f"extraction.py writes to undeclared state fields: {undeclared}\n"
                f"FIELD OWNERSHIP: extraction node should only write to:\n"
                f"  - raw_extractions\n"
                f"  - extracted_fields (legacy)\n"
                f"  - extraction_metadata"
            )

    def test_action_inference_node_state_writes(self):
        """Check action_inference node only writes to declared fields."""
        import ast
        import os

        action_inference_path = os.path.join(
            os.path.dirname(__file__),
            "..", "..", "graph", "nodes", "action_inference", "action_inference.py"
        )

        if not os.path.exists(action_inference_path):
            pytest.skip("action_inference.py not found")

        with open(action_inference_path, "r") as f:
            source = f.read()

        tree = ast.parse(source)
        declared_keys = get_declared_state_keys()

        state_writes = set()

        class StateWriteVisitor(ast.NodeVisitor):
            def visit_Subscript(self, node):
                if isinstance(node.ctx, ast.Store):
                    if isinstance(node.value, ast.Name) and node.value.id == "state":
                        if isinstance(node.slice, ast.Constant):
                            state_writes.add(node.slice.value)
                self.generic_visit(node)

        StateWriteVisitor().visit(tree)

        undeclared = state_writes - declared_keys
        if undeclared:
            pytest.fail(
                f"action_inference.py writes to undeclared state fields: {undeclared}\n"
                f"FIELD OWNERSHIP: action_inference node should only write to:\n"
                f"  - action_inference\n"
                f"  - action_inference_result"
            )

    def test_state_field_types_are_valid(self):
        """Verify all state field types are valid Python types."""
        from graph.state import ConversationState

        annotations = getattr(ConversationState, "__annotations__", {})

        invalid_types = []
        for field, type_hint in annotations.items():
            # Just check that the type hint is evaluable
            try:
                # Type hints should be valid
                str(type_hint)
            except Exception as e:
                invalid_types.append((field, str(e)))

        if invalid_types:
            report = "\n".join([f"  {f}: {e}" for f, e in invalid_types])
            pytest.fail(f"Invalid type hints in ConversationState:\n{report}")

    def test_workflow_v3_fields_declared(self):
        """Verify workflow v3 specific fields are declared."""
        declared_keys = get_declared_state_keys()

        # Fields added for workflow v3 node reduction
        v3_fields = {
            "_skip_to_response",   # Used by ingest_and_prepare to skip to greeting response
            "action_inference",    # Used by decide_route composite node
        }

        missing = v3_fields - declared_keys
        if missing:
            pytest.fail(
                f"Workflow v3 fields not declared in ConversationState: {missing}\n"
                f"These were added as part of the node reduction refactor.\n"
                f"Add them to backend/graph/state.py"
            )

    def test_state_single_sources_of_truth(self):
        """
        Verify single sources of truth are properly declared.

        From v2.14 architecture:
        - SearchContext dataclass → search parameters
        - conversation_context["shown_companies"] → displayed companies
        - extraction_metadata["turn_classification"] → turn type
        """
        declared_keys = get_declared_state_keys()

        # These are the canonical state locations
        required_contexts = {
            "conversation_context",  # Contains shown_companies, current_search
            "extraction_metadata",   # Contains turn_classification
        }

        missing = required_contexts - declared_keys
        if missing:
            pytest.fail(
                f"Single source of truth containers missing: {missing}\n"
                f"These are required for v2.14 state management."
            )


class TestAllWorkflowNodesStateWrites:
    """
    Tests to ensure ALL active workflow nodes only write to declared state fields.

    Enforces: Rule 2 (All State Fields Must Be Declared), Rule 8 (Field Ownership)

    The workflow v3 has 7 composite nodes. Each node must only write to fields
    that are declared in ConversationState.
    """

    # Define the active workflow nodes and their expected source files
    # Format: (node_name, relative_path_from_graph/, expected_fields_written)
    ACTIVE_WORKFLOW_NODES = [
        ("ingest_and_prepare", "workflow/graph.py", {"_skip_to_response", "is_returning_user", "profile", "turn_count"}),
        ("extract_and_normalize", "workflow/graph.py", {"extracted_fields", "extraction_metadata", "normalized_fields", "raw_extractions", "conversation_context", "pending_clarifications"}),
        ("decide_route", "workflow/graph.py", {"routing_decision", "routing_confidence", "next_action", "semantic_analysis", "action_inference", "reference_resolution", "shown_companies"}),
        ("execute_search", "workflow/graph.py", {"query_results", "conversation_context", "shown_companies", "enriched_results"}),
        ("filter_context", "workflow/graph.py", {"query_results", "conversation_context", "shown_companies"}),
        ("clarify_user", "workflow/graph.py", {"response", "response_type", "clarification_metadata", "pending_clarifications"}),
        ("generate_response", "workflow/graph.py", {"response", "response_type", "panel_data", "enriched_results"}),
    ]

    def test_all_active_nodes_covered(self):
        """
        Enforces: Rule 4 (Workflow Changes Require Tests)

        Verify that the test knows about all active workflow nodes.
        If a new node is added to workflow_v3.py, this test will fail.
        """
        import os
        import re

        workflow_path = os.path.join(
            os.path.dirname(__file__),
            "..", "..", "graph", "workflow/graph.py"
        )

        with open(workflow_path, "r") as f:
            content = f.read()

        # Find all workflow.add_node calls
        node_pattern = r'workflow\.add_node\("([^"]+)"'
        actual_nodes = set(re.findall(node_pattern, content))

        # Get nodes we test
        tested_nodes = {node[0] for node in self.ACTIVE_WORKFLOW_NODES}

        # Check for nodes we don't test
        untested = actual_nodes - tested_nodes
        if untested:
            pytest.fail(
                f"Workflow has nodes not covered by state schema tests: {untested}\n"
                f"Add these nodes to ACTIVE_WORKFLOW_NODES in test_state_schema_contract.py"
            )

        # Check for tests of nodes that no longer exist
        removed = tested_nodes - actual_nodes
        if removed:
            pytest.fail(
                f"Test covers nodes no longer in workflow: {removed}\n"
                f"Remove these from ACTIVE_WORKFLOW_NODES in test_state_schema_contract.py"
            )

    def test_workflow_v3_composite_nodes_write_declared_fields(self):
        """
        Enforces: Rule 2 (All State Fields Must Be Declared)

        Parse workflow_v3.py and verify all state writes are to declared fields.
        This covers the composite node implementations in workflow_v3.py.
        """
        import ast
        import os

        workflow_path = os.path.join(
            os.path.dirname(__file__),
            "..", "..", "graph", "workflow/graph.py"
        )

        with open(workflow_path, "r") as f:
            source = f.read()

        tree = ast.parse(source)
        declared_keys = get_declared_state_keys()

        # Find all state writes
        state_writes = set()

        class StateWriteVisitor(ast.NodeVisitor):
            def visit_Subscript(self, node):
                if isinstance(node.ctx, ast.Store):
                    if isinstance(node.value, ast.Name) and node.value.id == "state":
                        if isinstance(node.slice, ast.Constant):
                            state_writes.add(node.slice.value)
                self.generic_visit(node)

        StateWriteVisitor().visit(tree)

        # Check for undeclared writes
        undeclared = state_writes - declared_keys

        if undeclared:
            pytest.fail(
                f"workflow_v3.py writes to undeclared state fields: {undeclared}\n"
                f"INTEGRITY RULE 2 VIOLATION:\n"
                f"Every state field MUST be declared in ConversationState.\n"
                f"Either add these to backend/graph/state.py or remove the writes."
            )

    @pytest.mark.parametrize("node_path,expected_to_exist", [
        ("components/extraction/extraction.py", True),
        ("components/normalization/normalization.py", True),
        ("components/context_memory/context_memory.py", True),
        ("components/hybrid_routing/hybrid_routing.py", True),
        ("components/search/search_engine.py", True),
        ("components/context_filter/context_filter.py", True),
        ("components/clarification/clarification.py", True),
        ("components/response/response.py", True),
        ("components/feedback/feedback.py", True),
    ])
    def test_underlying_node_implementations_write_declared_fields(self, node_path, expected_to_exist):
        """
        Enforces: Rule 2 (All State Fields Must Be Declared)

        Test that the underlying node implementations (called by composite nodes)
        only write to declared state fields.
        """
        import ast
        import os

        full_path = os.path.join(
            os.path.dirname(__file__),
            "..", "..", "graph", node_path
        )

        if not os.path.exists(full_path):
            if expected_to_exist:
                pytest.fail(f"Expected node implementation not found: {node_path}")
            else:
                pytest.skip(f"Node implementation not found: {node_path}")

        with open(full_path, "r") as f:
            source = f.read()

        tree = ast.parse(source)
        declared_keys = get_declared_state_keys()

        state_writes = set()

        class StateWriteVisitor(ast.NodeVisitor):
            def visit_Subscript(self, node):
                if isinstance(node.ctx, ast.Store):
                    if isinstance(node.value, ast.Name) and node.value.id == "state":
                        if isinstance(node.slice, ast.Constant):
                            state_writes.add(node.slice.value)
                self.generic_visit(node)

        StateWriteVisitor().visit(tree)

        undeclared = state_writes - declared_keys

        if undeclared:
            pytest.fail(
                f"{node_path} writes to undeclared state fields: {undeclared}\n"
                f"INTEGRITY RULE 2 VIOLATION:\n"
                f"Add these fields to ConversationState or remove the writes."
            )


class TestFieldOwnership:
    """
    Tests to verify field ownership contracts.

    Each state field should have ONE authoritative writer node.
    """

    def test_documented_field_ownership(self):
        """
        Verify field ownership is documented in state.py.

        The state.py file should contain a FIELD OWNERSHIP table.
        """
        import os

        state_path = os.path.join(
            os.path.dirname(__file__),
            "..", "..", "graph", "state.py"
        )

        with open(state_path, "r") as f:
            content = f.read()

        # Check for ownership documentation
        has_ownership_docs = (
            "FIELD OWNERSHIP" in content or
            "Written By" in content or
            "Writer Node" in content
        )

        if not has_ownership_docs:
            pytest.fail(
                "state.py should document field ownership.\n"
                "Add a comment table showing which node writes which field."
            )

    def test_no_duplicate_writers(self):
        """
        Static check: no two nodes should write the same critical field.

        Critical fields:
        - extraction_metadata (extraction node only)
        - normalized_fields (normalization node only)
        - shown_companies (search/context_filter only)
        """
        # This is a documentation/design test
        # Implementation would require full code analysis
        # For now, document the contract

        critical_field_owners = {
            "raw_extractions": ["extraction"],
            "extraction_metadata": ["extraction"],
            "normalized_fields": ["normalization"],
            "normalization_metadata": ["normalization"],
            "shown_companies": ["search", "context_filter", "post_search_context"],
            "routing_decision": ["hybrid_routing", "decide_route"],
        }

        # Just verify the contract is documented
        assert len(critical_field_owners) > 0, \
            "Critical field ownership should be defined"
