"""
Routing Helper Signature Sanity Tests

Enforces: Rule 5 from CODE_INTEGRITY_RULES.md - Workflow Changes Require Tests

This test ensures routing helper functions have explicit, correct signatures.
Every helper that needs conversation state must:
1. Have an explicit `state: ConversationState` parameter
2. NOT rely on implicit state from outer scope (closure capture)
3. Only read fields that exist in ConversationState

This prevents bugs like: "NameError: name 'state' is not defined"

Implementation Locations (v3.1 Architecture):
- Routing logic: domains/conversation/routing.py
- Hybrid routing: graph/nodes/hybrid_routing/hybrid_routing.py (legacy, re-exports from domains)
- Routing orchestration: graph/nodes_v3/decide_route.py
- Routing config: core/routing_config.py

Guarantees:
- Public routing helpers keep their signatures stable
- workflow_v3 and callers don't break due to signature changes

Not Covered:
- Actual routing policy correctness (only shape, not behavior)
- New routing helpers added without tests

Reference: docs/CODE_INTEGRITY_RULES.md - Rule 5
"""

import pytest
import inspect
from typing import Dict, Any


class TestRoutingHelperSignatures:
    """Tests for routing helper function signatures."""

    def test_perform_hybrid_analysis_has_state_param(self):
        """
        _perform_hybrid_analysis must have explicit state parameter.

        This was the source of the 'state not defined' bug.
        """
        from graph.components.hybrid_routing.hybrid_routing import _perform_hybrid_analysis

        sig = inspect.signature(_perform_hybrid_analysis)
        param_names = list(sig.parameters.keys())

        assert "state" in param_names, (
            "_perform_hybrid_analysis must have 'state' parameter.\n"
            "This prevents NameError when calling _analyze_turn_classification_factor."
        )

    def test_perform_enhanced_analysis_has_state_param(self):
        """_perform_enhanced_analysis must have explicit state parameter."""
        from graph.components.hybrid_routing.hybrid_routing import _perform_enhanced_analysis

        sig = inspect.signature(_perform_enhanced_analysis)
        param_names = list(sig.parameters.keys())

        assert "state" in param_names, (
            "_perform_enhanced_analysis must have 'state' parameter.\n"
            "This prevents NameError when calling nested helpers."
        )

    def test_analyze_turn_classification_factor_has_state_param(self):
        """_analyze_turn_classification_factor must have explicit state parameter."""
        from graph.components.hybrid_routing.hybrid_routing import _analyze_turn_classification_factor

        sig = inspect.signature(_analyze_turn_classification_factor)
        param_names = list(sig.parameters.keys())

        assert "state" in param_names, (
            "_analyze_turn_classification_factor must have 'state' parameter.\n"
            "State is the first parameter (named 'state')."
        )

    def test_validate_decision_has_state_param(self):
        """_validate_decision must have explicit state parameter."""
        from graph.components.hybrid_routing.hybrid_routing import _validate_decision

        sig = inspect.signature(_validate_decision)
        param_names = list(sig.parameters.keys())

        assert "state" in param_names, (
            "_validate_decision must have 'state' parameter."
        )

    def test_apply_hybrid_decision_has_state_param(self):
        """_apply_hybrid_decision must have explicit state parameter."""
        from graph.components.hybrid_routing.hybrid_routing import _apply_hybrid_decision

        sig = inspect.signature(_apply_hybrid_decision)
        param_names = list(sig.parameters.keys())

        assert "state" in param_names, (
            "_apply_hybrid_decision must have 'state' parameter."
        )

    def test_gather_enhanced_inputs_has_state_param(self):
        """_gather_enhanced_inputs must have explicit state parameter."""
        from graph.components.hybrid_routing.hybrid_routing import _gather_enhanced_inputs

        sig = inspect.signature(_gather_enhanced_inputs)
        param_names = list(sig.parameters.keys())

        assert "state" in param_names, (
            "_gather_enhanced_inputs must have 'state' parameter."
        )

    def test_gather_hybrid_inputs_has_state_param(self):
        """_gather_hybrid_inputs must have explicit state parameter."""
        from graph.components.hybrid_routing.hybrid_routing import _gather_hybrid_inputs

        sig = inspect.signature(_gather_hybrid_inputs)
        param_names = list(sig.parameters.keys())

        assert "state" in param_names, (
            "_gather_hybrid_inputs must have 'state' parameter."
        )


class TestRoutingHelpersRunWithMinimalState:
    """
    Tests that routing helpers run without errors with minimal fake state.

    Each helper should handle missing optional fields gracefully.
    """

    def get_minimal_state(self) -> Dict[str, Any]:
        """Create minimal state for testing helpers."""
        return {
            "thread_id": "test-thread",
            "current_message": "test message",
            "messages": [],
            "profile": {},
            "extracted_fields": {},
            "normalized_fields": {},
            "extraction_metadata": {
                "intent": "search_companies",
                "confidence": 0.8,
                "turn_classification": {
                    "turn_type": "new_search",
                    "preserve_context": False,
                    "preserve_shown": False,
                }
            },
            "conversation_context": {
                "current_search": {},
                "shown_companies": [],
            },
            "semantic_analysis": {},
            "action_inference": {},
            "action_inference_result": {},
            "trajectory": {},
            "active_context": {},
            "routing_decision": {},
            "pending_clarifications": [],
            "shown_companies": [],
        }

    def test_analyze_intent_factor_runs(self):
        """_analyze_intent_factor runs without error."""
        from graph.components.hybrid_routing.hybrid_routing import _analyze_intent_factor

        result = _analyze_intent_factor(
            {"intent": "search_companies", "confidence": 0.8},
            "test-thread"
        )

        # Just check it returns a dict without error
        assert isinstance(result, dict)

    def test_analyze_semantic_factor_runs(self):
        """_analyze_semantic_factor runs without error."""
        from graph.components.hybrid_routing.hybrid_routing import _analyze_semantic_factor

        result = _analyze_semantic_factor(
            {"query_type": "search", "confidence": 0.7},
            "test-thread"
        )

        assert isinstance(result, dict)

    def test_analyze_action_factor_runs(self):
        """_analyze_action_factor runs without error."""
        from graph.components.hybrid_routing.hybrid_routing import _analyze_action_factor

        result = _analyze_action_factor(
            {"inferred_action": "search", "confidence": 0.8},
            "test-thread"
        )

        assert isinstance(result, dict)

    def test_analyze_turn_classification_factor_runs(self):
        """_analyze_turn_classification_factor runs without error."""
        from graph.components.hybrid_routing.hybrid_routing import _analyze_turn_classification_factor

        state = self.get_minimal_state()
        context_data = state["conversation_context"]

        result = _analyze_turn_classification_factor(state, context_data, "test-thread")

        assert isinstance(result, dict)

    def test_analyze_context_factor_runs(self):
        """_analyze_context_factor runs without error."""
        from graph.components.hybrid_routing.hybrid_routing import _analyze_context_factor

        result = _analyze_context_factor(
            {"current_search": {}, "shown_companies": []},
            "test-thread"
        )

        assert isinstance(result, dict)

    def test_perform_hybrid_analysis_runs(self):
        """_perform_hybrid_analysis runs without error."""
        from graph.components.hybrid_routing.hybrid_routing import _perform_hybrid_analysis

        state = self.get_minimal_state()
        inputs = {
            "intent_data": {"intent": "search_companies", "confidence": 0.8},
            "semantic_data": {},
            "action_data": {},
            "context_data": state["conversation_context"],
        }

        result = _perform_hybrid_analysis(inputs, "test-thread", state)

        assert isinstance(result, dict)

    def test_perform_enhanced_analysis_runs(self):
        """_perform_enhanced_analysis runs without error."""
        from graph.components.hybrid_routing.hybrid_routing import _perform_enhanced_analysis

        state = self.get_minimal_state()
        routing_inputs = {
            "intent_data": {"intent": "search_companies", "confidence": 0.8},
            "semantic_data": {},
            "action_data": {},
            "context_data": state["conversation_context"],
        }

        result = _perform_enhanced_analysis(routing_inputs, "test-thread", state)

        assert isinstance(result, dict)


class TestNoImplicitStateCapture:
    """
    Tests to verify helpers don't rely on implicit state capture.

    This is a static analysis test - we check that functions don't
    reference 'state' without having it as a parameter.
    """

    def test_no_free_state_variable(self):
        """
        Check that routing helpers don't have 'state' as a free variable.

        Free variables are captured from outer scope - this is dangerous.
        """
        import ast
        import os

        routing_path = os.path.join(
            os.path.dirname(__file__),
            "..", "..", "graph", "components", "hybrid_routing", "hybrid_routing.py"
        )

        with open(routing_path, "r") as f:
            source = f.read()

        tree = ast.parse(source)

        # Find all function definitions
        functions_with_issues = []

        class FreeVariableChecker(ast.NodeVisitor):
            def __init__(self):
                self.current_function = None
                self.function_params = set()
                self.local_vars = set()

            def visit_FunctionDef(self, node):
                # Save outer context
                outer_function = self.current_function
                outer_params = self.function_params.copy()
                outer_locals = self.local_vars.copy()

                # Set up for this function
                self.current_function = node.name
                self.function_params = {arg.arg for arg in node.args.args}
                self.local_vars = set()

                # Visit function body
                self.generic_visit(node)

                # Restore outer context
                self.current_function = outer_function
                self.function_params = outer_params
                self.local_vars = outer_locals

            def visit_Assign(self, node):
                # Track local variable assignments
                for target in node.targets:
                    if isinstance(target, ast.Name):
                        self.local_vars.add(target.id)
                self.generic_visit(node)

            def visit_Name(self, node):
                # Check if 'state' is used without being a parameter or local
                if node.id == "state" and isinstance(node.ctx, ast.Load):
                    if self.current_function:
                        if "state" not in self.function_params and "state" not in self.local_vars:
                            # This is a free variable - might be captured
                            functions_with_issues.append(self.current_function)
                self.generic_visit(node)

        FreeVariableChecker().visit(tree)

        # Remove duplicates
        unique_issues = list(set(functions_with_issues))

        if unique_issues:
            pytest.fail(
                f"Functions with potential free 'state' variable: {unique_issues}\n"
                f"These functions may capture 'state' from outer scope.\n"
                f"Add 'state' as an explicit parameter instead."
            )
