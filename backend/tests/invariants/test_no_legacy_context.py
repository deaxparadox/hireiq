"""
CI Guardrail Tests: Prevent Legacy Context Access

These tests ensure that legacy state access patterns (current_search[, sticky_context[)
are not reintroduced into the codebase after the SearchContext migration.

Phase 6 of SearchContext Migration - Guardrail Tests
"""
import subprocess
import pytest
from pathlib import Path


# Path to backend directory
BACKEND_DIR = Path(__file__).parent.parent.parent


class TestNoLegacyContextAccess:
    """
    CI guardrails to prevent legacy context access patterns from being reintroduced.

    These tests run grep to find any direct access to current_search[] or sticky_context[]
    in the codebase, excluding:
    - Test files (allowed to test deprecated functions)
    - DEPRECATED wrapper functions (intentionally access legacy state)
    - __pycache__ directories
    """

    def test_no_direct_current_search_reads(self):
        """
        CI guardrail: No direct current_search[] reads outside deprecated wrappers.

        All reads should use get_search_context() instead of current_search[].
        """
        result = subprocess.run(
            ["grep", "-rn", "current_search\\[", str(BACKEND_DIR)],
            capture_output=True,
            text=True,
        )

        # Filter out allowed patterns
        violations = []
        for line in result.stdout.strip().split('\n'):
            if not line:
                continue
            # Skip test files
            if '/tests/' in line or '/test_' in line:
                continue
            # Skip deprecated wrappers
            if 'DEPRECATED' in line:
                continue
            # Skip pycache
            if '__pycache__' in line:
                continue
            violations.append(line)

        assert len(violations) == 0, (
            f"Found {len(violations)} legacy current_search[] accesses:\n"
            + "\n".join(violations[:10])  # Show first 10
            + "\n\nAll reads should use get_search_context() instead."
        )

    def test_no_direct_sticky_context_bracket_reads(self):
        """
        CI guardrail: No new sticky_context[] reads for search parameters.

        Note: Some sticky_context[] access is allowed in normalization.py for
        anchor persistence (different concern from search parameters).
        This test checks for NEW access patterns outside the anchor management layer.
        """
        result = subprocess.run(
            ["grep", "-rn", "sticky_context\\[", str(BACKEND_DIR)],
            capture_output=True,
            text=True,
        )

        # Filter out allowed patterns
        violations = []
        for line in result.stdout.strip().split('\n'):
            if not line:
                continue
            # Skip test files
            if '/tests/' in line or '/test_' in line:
                continue
            # Skip deprecated wrappers
            if 'DEPRECATED' in line:
                continue
            # Skip pycache
            if '__pycache__' in line:
                continue
            # Skip normalization.py (allowed for anchor management)
            if 'normalization.py' in line:
                continue
            # Skip state.py (initialization code)
            if 'state.py' in line:
                continue
            violations.append(line)

        assert len(violations) == 0, (
            f"Found {len(violations)} legacy sticky_context[] accesses:\n"
            + "\n".join(violations[:10])  # Show first 10
            + "\n\nFor search parameters, use get_search_context() instead."
            + "\nFor anchor management, updates should go through normalization.py."
        )

    def test_schema_version_is_defined(self):
        """
        Ensure schema version constant is defined and current.
        """
        from graph.state import CURRENT_SCHEMA_VERSION

        assert CURRENT_SCHEMA_VERSION is not None
        assert CURRENT_SCHEMA_VERSION == "2.0.0", (
            f"Expected schema version 2.0.0, got {CURRENT_SCHEMA_VERSION}"
        )

    def test_schema_version_field_in_state(self):
        """
        Ensure _schema_version field is declared in ConversationState.
        """
        from graph.state import ConversationState

        # TypedDict stores annotations in __annotations__
        assert "_schema_version" in ConversationState.__annotations__, (
            "_schema_version field not found in ConversationState"
        )

    def test_migration_functions_exist(self):
        """
        Ensure migration functions are available.
        """
        from graph.state import (
            get_schema_version,
            migrate_state_schema,
            ensure_current_schema,
        )

        # Verify they're callable
        assert callable(get_schema_version)
        assert callable(migrate_state_schema)
        assert callable(ensure_current_schema)

    def test_legacy_state_gets_version_1(self):
        """
        Ensure legacy states (without _schema_version) are detected as v1.0.0.
        """
        from graph.state import get_schema_version

        legacy_state = {
            "conversation_context": {"current_search": {"industry": "FinTech"}},
            "turn_count": 1,
        }

        version = get_schema_version(legacy_state)
        assert version == "1.0.0", f"Expected 1.0.0 for legacy state, got {version}"

    def test_migration_updates_schema_version(self):
        """
        Ensure migration function updates _schema_version.
        """
        from graph.state import migrate_state_schema

        legacy_state = {
            "conversation_context": {"current_search": {"industry": "FinTech"}},
            "turn_count": 1,
        }

        migrated = migrate_state_schema(legacy_state, "2.0.0")
        assert migrated.get("_schema_version") == "2.0.0"

    def test_migration_creates_search_context(self):
        """
        Ensure migration creates search_context from current_search.
        """
        from graph.state import migrate_state_schema

        legacy_state = {
            "conversation_context": {
                "current_search": {
                    "industry": "FinTech",
                    "location": "London",
                    "role": "Software Engineer",
                }
            },
            "turn_count": 5,
        }

        migrated = migrate_state_schema(legacy_state, "2.0.0")

        assert "search_context" in migrated
        assert migrated["search_context"]["industry"] == "FinTech"
        assert migrated["search_context"]["location"] == "London"
        assert migrated["search_context"]["role"] == "Software Engineer"
        assert migrated["search_context"]["source"] == "migrated_from_1.0.0"


class TestSearchContextAPIUsage:
    """
    Tests to verify correct usage of SearchContext API in the codebase.
    """

    def test_get_search_context_imported_where_needed(self):
        """
        Verify that files using search context import get_search_context.
        """
        # Key files that should import get_search_context
        key_files = [
            BACKEND_DIR / "graph" / "nodes" / "search" / "context.py",
        ]

        for filepath in key_files:
            if filepath.exists():
                content = filepath.read_text()
                assert "get_search_context" in content, (
                    f"{filepath} should import get_search_context"
                )

    def test_set_search_context_not_dual_writing(self):
        """
        Verify that set_search_context no longer does dual-writes.
        """
        search_context_file = BACKEND_DIR / "core" / "search_context.py"
        content = search_context_file.read_text()

        # The dual-write block should have been removed
        assert 'state["conversation_context"]["current_search"]' not in content, (
            "set_search_context should not write to conversation_context"
        )
