"""
Unit tests for deprecation tracking layer in core/search_context.py.

These tests verify that the deprecation tracking system:
1. Correctly logs deprecated access patterns
2. Tracks caller locations for migration planning
3. Generates accurate reports for prioritization
"""
import pytest
import logging
from typing import Dict, Any

# Import the deprecation tracking functions
from core.search_context import (
    get_current_search_DEPRECATED,
    get_sticky_context_DEPRECATED,
    get_deprecation_report,
    reset_deprecation_tracker,
)


@pytest.fixture(autouse=True)
def reset_tracker():
    """Reset the deprecation tracker before each test."""
    reset_deprecation_tracker()
    yield
    reset_deprecation_tracker()


class TestDeprecationTracking:
    """Test suite for deprecation tracking functionality."""

    def test_current_search_deprecated_logs_warning(self, caplog):
        """Verify that get_current_search_DEPRECATED logs a warning."""
        state = {
            "conversation_context": {
                "current_search": {"industry": "FinTech", "location": "London"}
            }
        }

        with caplog.at_level(logging.WARNING, logger="deprecated.state_access"):
            result = get_current_search_DEPRECATED(state)

        # Should return the legacy data
        assert result == {"industry": "FinTech", "location": "London"}

        # Should log a deprecation warning
        assert len(caplog.records) == 1
        assert "[DEPRECATED]" in caplog.text
        assert "current_search" in caplog.text
        assert "get_search_context()" in caplog.text

    def test_sticky_context_deprecated_logs_warning(self, caplog):
        """Verify that get_sticky_context_DEPRECATED logs a warning."""
        state = {
            "active_context": {
                "sticky_context": {"industry": "AI", "location": "Berlin"}
            }
        }

        with caplog.at_level(logging.WARNING, logger="deprecated.state_access"):
            result = get_sticky_context_DEPRECATED(state)

        # Should return the legacy data
        assert result == {"industry": "AI", "location": "Berlin"}

        # Should log a deprecation warning
        assert len(caplog.records) == 1
        assert "[DEPRECATED]" in caplog.text
        assert "sticky_context" in caplog.text

    def test_deprecation_report_tracks_accesses(self):
        """Verify that the deprecation report correctly tracks access counts."""
        state = {"conversation_context": {"current_search": {}}}

        # Make multiple accesses from different lines
        get_current_search_DEPRECATED(state)
        get_current_search_DEPRECATED(state)
        get_current_search_DEPRECATED(state)

        report = get_deprecation_report()

        # Should track 3 total accesses
        assert report["total_accesses"] == 3
        # Each call on different line = different location (file:line is the key)
        # This is the expected behavior - we want to know exactly which lines access deprecated APIs
        assert report["unique_locations"] == 3

    def test_deprecation_report_tracks_multiple_types(self):
        """Verify that the report tracks both current_search and sticky_context."""
        state = {
            "conversation_context": {"current_search": {}},
            "active_context": {"sticky_context": {}}
        }

        get_current_search_DEPRECATED(state)
        get_sticky_context_DEPRECATED(state)

        report = get_deprecation_report()

        # Should track 2 total accesses
        assert report["total_accesses"] == 2
        # From 2 different locations (different lines in this test file)
        assert report["unique_locations"] == 2

    def test_deprecation_report_includes_file_list(self):
        """Verify that the report includes a list of files needing migration."""
        state = {"conversation_context": {"current_search": {}}}

        get_current_search_DEPRECATED(state)

        report = get_deprecation_report()

        # Should include this test file in the migration list
        assert len(report["files_needing_migration"]) >= 1
        # At least one file path should contain 'test_deprecation'
        assert any("test_deprecation" in f for f in report["files_needing_migration"])

    def test_empty_state_returns_empty_dict(self):
        """Verify that deprecated functions handle empty state gracefully."""
        state: Dict[str, Any] = {}

        result1 = get_current_search_DEPRECATED(state)
        result2 = get_sticky_context_DEPRECATED(state)

        assert result1 == {}
        assert result2 == {}

    def test_reset_tracker_clears_counts(self):
        """Verify that reset_deprecation_tracker clears all data."""
        state = {"conversation_context": {"current_search": {}}}

        get_current_search_DEPRECATED(state)
        assert get_deprecation_report()["total_accesses"] == 1

        reset_deprecation_tracker()

        assert get_deprecation_report()["total_accesses"] == 0
        assert get_deprecation_report()["unique_locations"] == 0

    def test_report_structure_is_complete(self):
        """Verify that the report contains all expected fields."""
        report = get_deprecation_report()

        # Check all required fields exist
        assert "started_at" in report
        assert "total_accesses" in report
        assert "unique_locations" in report
        assert "by_location" in report
        assert "files_needing_migration" in report

        # Check types
        assert isinstance(report["started_at"], str)
        assert isinstance(report["total_accesses"], int)
        assert isinstance(report["unique_locations"], int)
        assert isinstance(report["by_location"], dict)
        assert isinstance(report["files_needing_migration"], list)


class TestDeprecationIntegration:
    """Integration tests for deprecation tracking with real state structures."""

    def test_current_search_with_full_state(self):
        """Test deprecated access with a realistic state structure."""
        state = {
            "thread_id": "test-123",
            "turn_count": 5,
            "conversation_context": {
                "current_search": {
                    "industry": "Healthcare Technology",
                    "location": "New York",
                    "company_type": "Startup",
                    "skills": ["Python", "ML"]
                },
                "shown_companies": [{"name": "HealthCorp", "id": "hc-1"}]
            },
            "active_context": {
                "sticky_context": {
                    "industry": "Healthcare Technology",
                    "location": "New York"
                }
            }
        }

        result = get_current_search_DEPRECATED(state)

        assert result["industry"] == "Healthcare Technology"
        assert result["location"] == "New York"
        assert result["company_type"] == "Startup"
        assert result["skills"] == ["Python", "ML"]

    def test_sticky_context_with_full_state(self):
        """Test deprecated sticky context access with a realistic state."""
        state = {
            "thread_id": "test-456",
            "turn_count": 3,
            "active_context": {
                "sticky_context": {
                    "industry": "FinTech",
                    "location": "Singapore",
                    "last_updated_turn": 2,
                    "explicit_when_set": {
                        "industry": True,
                        "location": False
                    }
                },
                "active_filters": {},
                "filter_stack": []
            }
        }

        result = get_sticky_context_DEPRECATED(state)

        assert result["industry"] == "FinTech"
        assert result["location"] == "Singapore"
        assert result["last_updated_turn"] == 2
        assert result["explicit_when_set"]["industry"] is True
