"""
Contract tests for turn_utils module.

These tests ensure architectural boundaries are respected:
1. Other nodes should NOT import pattern constants from turn_utils
2. Other nodes should ONLY use the helper functions
3. turn_utils is the SINGLE SOURCE OF TRUTH for turn classification

This prevents turn logic from spreading across the codebase.
"""

import pytest
import ast
from pathlib import Path


# Modules that should NOT import pattern constants
RESTRICTED_MODULES = [
    "graph/nodes/context_memory.py",
    "graph/nodes/hybrid_routing.py",
    "graph/nodes/routing.py",
    "graph/nodes/search.py",
    "graph/nodes/context_filter.py",
    "graph/nodes/response.py",
]

# Pattern constants that should NOT be imported by other modules
FORBIDDEN_IMPORTS = [
    "REFERENCE_FILTER_PATTERNS",
    "SUBSET_FROM_PREVIOUS_PATTERNS",
    "EXCLUSION_PATTERNS",
    "PREFERENCE_PATTERNS",
    "POSITIONAL_REFERENCE_PATTERNS",
    "CONTINUATION_PATTERNS",
    "GREETING_PATTERNS",
    "REFINEMENT_QUALIFIERS",
    "ORDINAL_TO_INDEX",
    "POSITIONAL_REGEX",
]

# Allowed imports from turn_utils (helper functions only)
ALLOWED_IMPORTS = [
    # Main classification functions
    "classify_turn_structural",
    "classify_turn_with_fallback",
    # Helper functions for reading turn_classification
    "should_preserve_context",
    "should_preserve_shown_companies",
    "is_refinement",
    "is_refinement_turn",  # alias
    "is_continuation",
    "is_continuation_turn",  # alias
    "is_new_search",
    "is_new_search_turn",  # alias
    "is_clarification_answer",
    "is_greeting",
    "is_profile_share",
    "get_turn_type",
    "get_target_company_id",
    "get_target_company_name",
    "was_llm_fallback_used",
    "was_ambiguous",
    # Telemetry
    "get_turn_telemetry",
    "reset_turn_telemetry",
    # Internal helpers that may be imported for testing
    "compute_search_field_diff",
    "detect_reference_patterns",
    "resolve_positional_reference",
    "is_ambiguous",
    "llm_classify_turn",
]


class TestTurnUtilsContract:
    """Contract tests ensuring turn_utils is the single source of truth."""

    def get_backend_path(self) -> Path:
        """Get the backend directory path."""
        # Navigate from tests/unit to backend root
        current = Path(__file__).resolve()
        # Go up: test_turn_utils_contract.py -> unit -> tests -> backend
        return current.parent.parent.parent

    def test_no_pattern_imports_in_restricted_modules(self):
        """Verify restricted modules don't import pattern constants."""
        backend_path = self.get_backend_path()

        violations = []

        for module_path in RESTRICTED_MODULES:
            full_path = backend_path / module_path
            if not full_path.exists():
                continue  # Skip if file doesn't exist

            with open(full_path, "r") as f:
                content = f.read()

            try:
                tree = ast.parse(content)
            except SyntaxError:
                continue  # Skip files with syntax errors

            for node in ast.walk(tree):
                # Check import statements
                if isinstance(node, ast.ImportFrom):
                    if node.module and "turn_utils" in node.module:
                        for alias in node.names:
                            imported_name = alias.name
                            if imported_name in FORBIDDEN_IMPORTS:
                                violations.append(
                                    f"{module_path}: imports forbidden '{imported_name}' from turn_utils"
                                )
                            elif imported_name == "*":
                                violations.append(
                                    f"{module_path}: uses 'from turn_utils import *' (forbidden)"
                                )

        if violations:
            violation_list = "\n  - ".join(violations)
            pytest.fail(
                f"Pattern imports detected in restricted modules:\n  - {violation_list}\n\n"
                f"These modules should use helper functions like is_refinement(), "
                f"should_preserve_context(), etc. instead of pattern constants."
            )

    def test_no_direct_string_matching_in_restricted_modules(self):
        """Verify restricted modules don't do direct string matching for turn detection."""
        backend_path = self.get_backend_path()

        # Patterns that suggest direct string matching (should use turn_utils instead)
        forbidden_patterns = [
            "which ones",
            "which one",
            "any of them",
            "any of those",
            "out of these",
            "from the list",
            "show me more",
            "more companies",
            "the first one",
            "the second one",
        ]

        violations = []

        for module_path in RESTRICTED_MODULES:
            full_path = backend_path / module_path
            if not full_path.exists():
                continue

            with open(full_path, "r") as f:
                content = f.read()
                lines = content.split("\n")

            for line_num, line in enumerate(lines, 1):
                # Skip comments and docstrings
                stripped = line.strip()
                if stripped.startswith("#") or stripped.startswith('"""') or stripped.startswith("'''"):
                    continue

                line_lower = line.lower()
                for pattern in forbidden_patterns:
                    # Check if pattern is used in string comparison context
                    if f'"{pattern}"' in line_lower or f"'{pattern}'" in line_lower:
                        # Check if it's in an 'if' or 'in' statement (string matching)
                        if " in " in line_lower or " if " in line_lower:
                            violations.append(
                                f"{module_path}:{line_num}: direct string match '{pattern}'"
                            )

        if violations:
            # Only fail if there are clear violations (not logging/comments)
            clear_violations = [v for v in violations if "log" not in v.lower()]
            if clear_violations:
                violation_list = "\n  - ".join(clear_violations[:10])  # Show first 10
                pytest.fail(
                    f"Direct string matching detected (should use turn_utils helpers):\n  - {violation_list}\n\n"
                    f"Use is_refinement(turn_classification) instead of checking message strings."
                )

    def test_turn_utils_exports_required_helpers(self):
        """Verify turn_utils exports all required helper functions."""
        from graph.components import turn_utils

        required_exports = [
            # Main classification
            "classify_turn_structural",
            "classify_turn_with_fallback",
            # Boolean helpers
            "should_preserve_context",
            "should_preserve_shown_companies",
            "is_refinement",
            "is_continuation",
            "is_new_search",
            "is_clarification_answer",
            "is_greeting",
            "is_profile_share",
            # Getters
            "get_turn_type",
            "get_target_company_id",
            "get_target_company_name",
            "was_llm_fallback_used",
            "was_ambiguous",
            # Telemetry
            "get_turn_telemetry",
            "reset_turn_telemetry",
        ]

        missing = []
        for export in required_exports:
            if not hasattr(turn_utils, export):
                missing.append(export)

        if missing:
            pytest.fail(
                f"turn_utils missing required exports: {missing}\n"
                f"These functions must be available for other nodes to use."
            )

    def test_helper_functions_are_callable(self):
        """Verify all helper functions are callable."""
        from graph.components.turn_utils import (
            should_preserve_context,
            should_preserve_shown_companies,
            is_refinement,
            is_continuation,
            is_new_search,
            is_clarification_answer,
            is_greeting,
            is_profile_share,
            get_turn_type,
            get_target_company_id,
            get_target_company_name,
            was_llm_fallback_used,
            was_ambiguous,
        )

        # Test with empty dict
        empty_class = {}

        assert should_preserve_context(empty_class) == False
        assert should_preserve_shown_companies(empty_class) == False
        assert is_refinement(empty_class) == False
        assert is_continuation(empty_class) == False
        assert is_new_search(empty_class) == False
        assert is_clarification_answer(empty_class) == False
        assert is_greeting(empty_class) == False
        assert is_profile_share(empty_class) == False
        assert get_turn_type(empty_class) == "other"
        assert get_target_company_id(empty_class) is None
        assert get_target_company_name(empty_class) is None
        assert was_llm_fallback_used(empty_class) == False
        assert was_ambiguous(empty_class) == False

    def test_helper_functions_return_correct_types(self):
        """Verify helper functions return correct types for valid input."""
        from graph.components.turn_utils import (
            should_preserve_context,
            should_preserve_shown_companies,
            is_refinement,
            get_turn_type,
            get_target_company_id,
            was_llm_fallback_used,
        )

        refinement_class = {
            "turn_type": "refinement",
            "preserve_context": True,
            "preserve_shown": True,
            "positional_resolved": True,
            "target_company_id": "abc123",
            "llm_fallback_used": True,
        }

        # Boolean helpers should return bool
        assert isinstance(should_preserve_context(refinement_class), bool)
        assert should_preserve_context(refinement_class) == True

        assert isinstance(should_preserve_shown_companies(refinement_class), bool)
        assert should_preserve_shown_companies(refinement_class) == True

        assert isinstance(is_refinement(refinement_class), bool)
        assert is_refinement(refinement_class) == True

        # String helpers should return string or None
        assert isinstance(get_turn_type(refinement_class), str)
        assert get_turn_type(refinement_class) == "refinement"

        assert isinstance(get_target_company_id(refinement_class), str)
        assert get_target_company_id(refinement_class) == "abc123"

        # LLM flag
        assert isinstance(was_llm_fallback_used(refinement_class), bool)
        assert was_llm_fallback_used(refinement_class) == True


class TestTurnUtilsTelemetryContract:
    """Contract tests for telemetry functionality."""

    def test_telemetry_functions_exist(self):
        """Verify telemetry functions are exported."""
        from graph.components import turn_utils

        assert hasattr(turn_utils, "get_turn_telemetry")
        assert hasattr(turn_utils, "reset_turn_telemetry")
        assert callable(turn_utils.get_turn_telemetry)
        assert callable(turn_utils.reset_turn_telemetry)

    def test_telemetry_returns_dict(self):
        """Verify get_turn_telemetry returns a dict with expected keys."""
        from graph.components.turn_utils import get_turn_telemetry, reset_turn_telemetry

        # Reset first
        reset_turn_telemetry()

        telemetry = get_turn_telemetry()

        assert isinstance(telemetry, dict)
        assert "turn_classifications_total" in telemetry
        assert "turn_llm_fallback_invocations" in telemetry
        assert "turn_llm_fallback_latency_ms_sum" in telemetry
        assert "turn_ambiguous_detections" in telemetry

    def test_telemetry_is_isolated(self):
        """Verify get_turn_telemetry returns a copy (not the original dict)."""
        from graph.components.turn_utils import get_turn_telemetry, reset_turn_telemetry

        reset_turn_telemetry()

        telemetry1 = get_turn_telemetry()
        telemetry1["turn_classifications_total"] = 999  # Modify copy

        telemetry2 = get_turn_telemetry()

        # Original should be unchanged
        assert telemetry2["turn_classifications_total"] != 999


class TestConfigurationContract:
    """Contract tests for configuration."""

    def test_use_turn_llm_fallback_exists(self):
        """Verify USE_TURN_LLM_FALLBACK config exists."""
        from graph.components import turn_utils

        assert hasattr(turn_utils, "USE_TURN_LLM_FALLBACK")
        assert isinstance(turn_utils.USE_TURN_LLM_FALLBACK, bool)

    def test_max_llm_calls_per_turn_exists(self):
        """Verify MAX_LLM_CALLS_PER_TURN config exists."""
        from graph.components import turn_utils

        assert hasattr(turn_utils, "MAX_LLM_CALLS_PER_TURN")
        assert isinstance(turn_utils.MAX_LLM_CALLS_PER_TURN, int)
        assert turn_utils.MAX_LLM_CALLS_PER_TURN >= 1
