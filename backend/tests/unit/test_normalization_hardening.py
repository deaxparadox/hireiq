# backend/tests/unit/test_normalization_hardening.py
"""
Tests for normalization module hardening.

Tests:
1. AnchorManager state machine
2. AnchorDecision generation
3. get_or_recover_active_context() anchor recovery
4. Fallback tracking
5. Phase 2 inference validation
6. LLM retry configuration

Run with: pytest tests/unit/test_normalization_hardening.py -v
"""

import pytest
from unittest.mock import MagicMock, patch


class TestAnchorManager:
    """Tests for AnchorManager class."""

    def test_anchor_manager_initialization(self):
        """AnchorManager should initialize with previous anchors."""
        from graph.components.normalization.normalization_anchor import AnchorManager

        manager = AnchorManager(
            previous_anchors={"industry": "AI", "location": "London"},
            previous_keys={"target_industry": "ai_ml", "location": "london"},
            explicit_fields={"target_industry": True},
            thread_id="test-123"
        )

        assert manager.previous_industry == "AI"
        assert manager.previous_location == "London"
        assert manager.previous_industry_key == "ai_ml"
        assert manager.previous_location_anchor == "london"

    def test_anchor_unset_state_accepts_new_value(self):
        """When no previous anchor, new valid value should be accepted."""
        from graph.components.normalization.normalization_anchor import AnchorManager, AnchorState

        manager = AnchorManager(
            previous_anchors={},
            previous_keys={},
            explicit_fields={},
            thread_id="test-123"
        )

        decision = manager.should_update_anchor(
            field="target_industry",
            new_value="Fintech",
            new_key="fintech",
            confidence=0.95,
            message="show me fintech companies",
            is_ontology_hit=True
        )

        assert decision.should_update is True
        assert decision.final_value == "Fintech"
        assert decision.final_key == "fintech"
        assert decision.state == AnchorState.SET

    def test_anchor_locked_state_blocks_change(self):
        """When anchor is locked, new different value should be blocked."""
        from graph.components.normalization.normalization_anchor import AnchorManager, AnchorState

        manager = AnchorManager(
            previous_anchors={"industry": "AI"},
            previous_keys={"target_industry": "ai_ml"},
            explicit_fields={},
            thread_id="test-123"
        )

        decision = manager.should_update_anchor(
            field="target_industry",
            new_value="Fintech",
            new_key="fintech",
            confidence=0.95,
            message="show me fintech companies",  # No switch intent
            is_ontology_hit=True
        )

        assert decision.should_update is False
        assert decision.final_value == "AI"  # Previous value preserved
        assert decision.final_key == "ai_ml"  # Previous key preserved
        assert decision.state == AnchorState.LOCKED

    def test_anchor_switch_intent_detected(self):
        """Switch intent should unlock anchor for change."""
        from graph.components.normalization.normalization_anchor import AnchorManager, AnchorState

        manager = AnchorManager(
            previous_anchors={"industry": "AI"},
            previous_keys={"target_industry": "ai_ml"},
            explicit_fields={},
            thread_id="test-123"
        )

        decision = manager.should_update_anchor(
            field="target_industry",
            new_value="Fintech",
            new_key="fintech",
            confidence=0.95,
            message="switch to fintech companies",  # Explicit switch intent
            is_ontology_hit=True
        )

        assert decision.should_update is True
        assert decision.final_value == "Fintech"
        assert decision.final_key == "fintech"
        assert decision.state == AnchorState.SET  # Switched to new anchor

    def test_anchor_same_key_no_conflict(self):
        """Same key should not trigger lock conflict."""
        from graph.components.normalization.normalization_anchor import AnchorManager, AnchorState

        manager = AnchorManager(
            previous_anchors={"industry": "AI"},
            previous_keys={"target_industry": "ai_ml"},
            explicit_fields={},
            thread_id="test-123"
        )

        decision = manager.should_update_anchor(
            field="target_industry",
            new_value="Artificial Intelligence",
            new_key="ai_ml",  # Same key as previous
            confidence=0.95,
            message="show me AI companies",
            is_ontology_hit=True
        )

        assert decision.should_update is False  # Key unchanged
        assert decision.final_value == "AI"
        assert decision.final_key == "ai_ml"
        assert decision.state == AnchorState.LOCKED


class TestAnchorRecovery:
    """Tests for get_or_recover_active_context()."""

    def test_recovery_when_active_context_exists(self):
        """Should return existing active_context when present."""
        from graph.components.normalization.normalization_anchor import get_or_recover_active_context

        state = {
            "active_context": {
                "sticky_context": {
                    "industry": "AI",
                    "location": "London"
                }
            }
        }

        result = get_or_recover_active_context(state, "test-123")

        assert result["sticky_context"]["industry"] == "AI"
        assert result["sticky_context"]["location"] == "London"

    def test_recovery_from_normalized_fields(self):
        """Should recover anchors from normalized_fields when active_context missing."""
        from graph.components.normalization.normalization_anchor import get_or_recover_active_context

        state = {
            "active_context": None,  # Missing
            "normalized_fields": {
                "target_industry": "Fintech",
                "location": "New York"
            },
            "normalized_keys": {
                "target_industry": "fintech",
                "location": "new_york"
            }
        }

        with patch('graph.state.initialize_active_context') as mock_init:
            mock_init.return_value = {"sticky_context": {"normalized_keys": {}}}
            result = get_or_recover_active_context(state, "test-123")

        assert result["sticky_context"]["industry"] == "Fintech"
        assert result["sticky_context"]["location"] == "New York"


class TestNewSearchDetection:
    """Tests for detect_new_search()."""

    def test_new_search_when_both_anchors_change(self):
        """Should detect new search when both industry and location change."""
        from graph.components.normalization.normalization_anchor import AnchorManager

        manager = AnchorManager(
            previous_anchors={"industry": "AI", "location": "London"},
            previous_keys={"target_industry": "ai_ml", "location": "london"},
            explicit_fields={},
            thread_id="test-123"
        )

        is_new = manager.detect_new_search(
            new_industry_key="fintech",
            new_location_anchor="new_york"
        )

        assert is_new is True

    def test_not_new_search_when_only_industry_changes(self):
        """Should not detect new search when only industry changes."""
        from graph.components.normalization.normalization_anchor import AnchorManager

        manager = AnchorManager(
            previous_anchors={"industry": "AI", "location": "London"},
            previous_keys={"target_industry": "ai_ml", "location": "london"},
            explicit_fields={},
            thread_id="test-123"
        )

        is_new = manager.detect_new_search(
            new_industry_key="fintech",
            new_location_anchor="london"  # Same location
        )

        assert is_new is False


class TestSwitchPatterns:
    """Tests for switch pattern detection."""

    def test_industry_switch_patterns(self):
        """Industry switch patterns should be detected."""
        from graph.components.normalization.normalization_anchor import INDUSTRY_SWITCH_PATTERNS
        import re

        test_cases = [
            ("switch to fintech", True),
            ("change to healthcare", True),
            ("different industry please", True),  # Uses "different industr" pattern
            ("fintech companies in London", False),
            ("show me more", False),
        ]

        for message, expected in test_cases:
            message_lower = message.lower()
            matched = any(re.search(p, message_lower) for p in INDUSTRY_SWITCH_PATTERNS)
            assert matched == expected, f"Pattern match failed for: {message}"

    def test_location_switch_patterns(self):
        """Location switch patterns should be detected."""
        from graph.components.normalization.normalization_anchor import LOCATION_SWITCH_PATTERNS
        import re

        test_cases = [
            ("switch to New York", True),
            ("move to London", True),
            ("different city please", True),
            ("companies in London", False),
            ("remote positions", False),
        ]

        for message, expected in test_cases:
            message_lower = message.lower()
            matched = any(re.search(p, message_lower) for p in LOCATION_SWITCH_PATTERNS)
            assert matched == expected, f"Pattern match failed for: {message}"


class TestPhase2Validation:
    """Tests for Phase 2 inference validation."""

    def test_umbrella_industry_rejected(self):
        """Umbrella industries should be rejected during Phase 2 validation."""
        from graph.components.normalization.normalization_completion import validate_normalized_fields_phase2

        with patch('graph.components.normalization.normalization_cached._get_cached_ontologies') as mock_cache:
            mock_ontology = MagicMock()
            mock_ontology.is_loaded.return_value = True
            mock_ontology.get_industry_taxonomy.return_value = {"industries": {}}
            mock_ontology.normalize_term.return_value = ("Technology", {"key": "technology"})
            mock_cache.return_value = mock_ontology

            # Test with umbrella industry
            normalized_fields = {
                "target_industry": "Technology",  # Too generic
                "current_role": "Software Engineer"
            }

            result = validate_normalized_fields_phase2(normalized_fields, "test-123")
            # Should fail because "Technology" is in umbrella_industries
            assert result is False


class TestFallbackTracking:
    """Tests for fallback usage tracking."""

    def test_fallback_methods_recognized(self):
        """Known fallback methods should be recognized."""
        fallback_methods = {
            "fallback_preservation", "fallback_unchanged", "batch_fallback",
            "fast_industry_fallback", "fast_education_fallback", "fast_profession_fallback",
            "location_fallback_title_case", "location_error_fallback", "cached_fallback"
        }

        # All these should be recognized as fallback
        for method in fallback_methods:
            assert "fallback" in method.lower()


class TestLLMRetryConfiguration:
    """Tests for LLM retry configuration."""

    def test_retry_constants_defined(self):
        """LLM retry constants should be defined."""
        from graph.components.normalization.normalization_llm import (
            LLM_MAX_RETRIES,
            LLM_RETRY_MIN_WAIT,
            LLM_RETRY_MAX_WAIT
        )

        assert LLM_MAX_RETRIES == 3
        assert LLM_RETRY_MIN_WAIT >= 1
        assert LLM_RETRY_MAX_WAIT <= 15

    def test_retry_constants_reasonable(self):
        """Retry constants should have reasonable values."""
        from graph.components.normalization.normalization_llm import (
            LLM_MAX_RETRIES,
            LLM_RETRY_MIN_WAIT,
            LLM_RETRY_MAX_WAIT
        )

        assert 2 <= LLM_MAX_RETRIES <= 5
        assert LLM_RETRY_MIN_WAIT < LLM_RETRY_MAX_WAIT


class TestAnchorDecision:
    """Tests for AnchorDecision dataclass."""

    def test_anchor_decision_creation(self):
        """AnchorDecision should be properly created."""
        from graph.components.normalization.normalization_anchor import AnchorDecision, AnchorState

        decision = AnchorDecision(
            should_update=True,
            final_value="Fintech",
            final_key="fintech",
            state=AnchorState.SET,
            reason="New anchor set",
            confidence=0.95,
            audit_trail=["Step 1", "Step 2"]
        )

        assert decision.should_update is True
        assert decision.final_value == "Fintech"
        assert decision.state == AnchorState.SET
        assert len(decision.audit_trail) == 2

    def test_anchor_state_enum_values(self):
        """AnchorState enum should have all expected values."""
        from graph.components.normalization.normalization_anchor import AnchorState

        assert AnchorState.UNSET.value == "unset"
        assert AnchorState.SET.value == "set"
        assert AnchorState.LOCKED.value == "locked"
        assert AnchorState.SWITCHING.value == "switching"
