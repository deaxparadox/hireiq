"""
Clarification vs Search Boundary Tests

Enforces: Rule 1, Rule 5 from CODE_INTEGRITY_RULES.md
- Rule 1: Turn Classification Single Source of Truth
- Rule 5: Workflow Changes Require Tests

These tests lock down the decision boundary between routing to "clarification" vs "search".
The boundary is determined by:
1. Turn classification from domains/conversation/turn_classification.py (Rule 1)
2. Confidence thresholds in core/routing_config.py
3. The `needs_clarification` flag from extraction

Key thresholds being tested:
- Confidence < 0.4 with non-greeting intent → clarification
- Intent == "unclear" → clarification
- Intent == "ambiguous_refinement" → clarification
- Valid search intent with confidence >= 0.5 → search

Implementation Locations (v3.1 Architecture):
- Turn classification: domains/conversation/turn_classification.py
- Routing decision: domains/conversation/routing.py
- Clarification generation: domains/response/clarification.py
- Routing thresholds: core/routing_config.py
- Orchestration: graph/nodes_v3/decide_route.py, graph/nodes_v3/clarify_user.py

Guarantees:
- Clarification boundary thresholds are stable
- Route selection between clarify_user and execute_search is consistent

Not Covered:
- Actual clarification message quality
- Edge cases with multiple ambiguous signals

Reference: docs/CODE_INTEGRITY_RULES.md - Rules 1, 5
"""

import pytest
from typing import Dict, Any


class TestClarificationBoundary:
    """Tests for the clarification vs search decision boundary."""

    @pytest.fixture
    def empty_context(self) -> Dict[str, Any]:
        """Empty conversation context (first turn)."""
        return {
            "current_search": {},
            "shown_companies": [],
        }

    @pytest.fixture
    def search_context(self) -> Dict[str, Any]:
        """Context with previous search results."""
        return {
            "current_search": {
                "industry": "fintech",
                "location": "Amsterdam",
            },
            "shown_companies": [
                {"id": "c1", "name": "Company A"},
                {"id": "c2", "name": "Company B"},
            ],
        }


class TestShouldRequestClarification:
    """
    Tests for the should_request_clarification helper function.

    Enforces: Rule 1 (turn_utils is the source of truth, but extraction_metadata
    drives the clarification decision in routing)
    """

    def test_needs_clarification_flag_triggers_clarification(self):
        """
        When extraction_metadata.needs_clarification is True,
        should_request_clarification returns True.
        """
        from graph.components.clarification import should_request_clarification

        state = {
            "extraction_metadata": {
                "needs_clarification": True,
                "intent": "search_companies",
                "confidence": 0.8,
            }
        }

        assert should_request_clarification(state) is True

    def test_ambiguous_refinement_intent_triggers_clarification(self):
        """
        When intent is "ambiguous_refinement", should request clarification.
        """
        from graph.components.clarification import should_request_clarification

        state = {
            "extraction_metadata": {
                "needs_clarification": False,
                "intent": "ambiguous_refinement",
                "confidence": 0.7,
            }
        }

        assert should_request_clarification(state) is True

    def test_low_confidence_triggers_clarification(self):
        """
        When confidence < 0.4 (and not greeting), should request clarification.

        This locks the threshold: confidence < 0.4 → clarification
        """
        from graph.components.clarification import should_request_clarification

        state = {
            "extraction_metadata": {
                "needs_clarification": False,
                "intent": "search_companies",
                "confidence": 0.35,  # Below 0.4 threshold
            }
        }

        assert should_request_clarification(state) is True

    def test_confidence_at_boundary_does_not_trigger_clarification(self):
        """
        When confidence == 0.4 (exactly at boundary), should NOT trigger clarification.

        This locks the threshold: confidence >= 0.4 → no clarification from this rule
        """
        from graph.components.clarification import should_request_clarification

        state = {
            "extraction_metadata": {
                "needs_clarification": False,
                "intent": "search_companies",
                "confidence": 0.4,  # Exactly at threshold
            }
        }

        assert should_request_clarification(state) is False

    def test_greeting_with_low_confidence_does_not_trigger_clarification(self):
        """
        Greetings should not trigger clarification even with low confidence.
        """
        from graph.components.clarification import should_request_clarification

        state = {
            "extraction_metadata": {
                "needs_clarification": False,
                "intent": "greeting",
                "confidence": 0.3,  # Below 0.4 but it's a greeting
            }
        }

        assert should_request_clarification(state) is False

    def test_high_confidence_search_does_not_trigger_clarification(self):
        """
        High confidence search intent should NOT trigger clarification.
        """
        from graph.components.clarification import should_request_clarification

        state = {
            "extraction_metadata": {
                "needs_clarification": False,
                "intent": "search_companies",
                "confidence": 0.85,
            }
        }

        assert should_request_clarification(state) is False


class TestIntentFactorClarificationScoring:
    """
    Tests for clarification scoring in _analyze_intent_factor.

    Enforces: Rule 4 (Workflow Changes Require Tests) - These tests lock the
    scoring thresholds used in hybrid routing.
    """

    def test_unclear_intent_has_high_clarification_score(self):
        """
        Intent == "unclear" should produce high clarification score (>= 0.8).
        """
        from graph.components.hybrid_routing.hybrid_routing import _analyze_intent_factor

        intent_data = {
            "intent": "unclear",
            "confidence": 0.5,
            "success": True,
        }

        result = _analyze_intent_factor(intent_data, "test")

        route_prefs = result["route_preferences"]

        # Clarification should be high for unclear intent
        assert route_prefs.get("clarification", 0) >= 0.8
        # Search should be zero for unclear intent
        assert route_prefs.get("search", 0) == 0.0

    def test_unclear_intent_high_confidence_maximizes_clarification(self):
        """
        Intent == "unclear" with confidence > 0.7 should maximize clarification score.
        """
        from graph.components.hybrid_routing.hybrid_routing import _analyze_intent_factor

        intent_data = {
            "intent": "unclear",
            "confidence": 0.75,  # Above 0.7 threshold
            "success": True,
        }

        result = _analyze_intent_factor(intent_data, "test")

        route_prefs = result["route_preferences"]

        # Clarification should be very high (0.95)
        assert route_prefs.get("clarification", 0) == 0.95
        # Search must be zero
        assert route_prefs.get("search", 0) == 0.0

    def test_search_intent_low_confidence_adds_clarification_score(self):
        """
        Search intent with confidence < 0.5 should add small clarification score.

        This tests the line: confidence * 0.2 if confidence < 0.5 else 0.0
        """
        from graph.components.hybrid_routing.hybrid_routing import _analyze_intent_factor

        intent_data = {
            "intent": "search_companies",
            "confidence": 0.45,  # Below 0.5
            "success": True,
        }

        result = _analyze_intent_factor(intent_data, "test")

        route_prefs = result["route_preferences"]

        # Clarification should have some score (0.45 * 0.2 = 0.09)
        assert route_prefs.get("clarification", 0) > 0
        # Search should still have higher score
        assert route_prefs.get("search", 0) > route_prefs.get("clarification", 0)

    def test_search_intent_high_confidence_no_clarification(self):
        """
        Search intent with confidence >= 0.5 should have zero clarification score.

        This locks the boundary: confidence >= 0.5 → no clarification for search intents
        """
        from graph.components.hybrid_routing.hybrid_routing import _analyze_intent_factor

        intent_data = {
            "intent": "search_companies",
            "confidence": 0.5,  # Exactly at boundary
            "success": True,
        }

        result = _analyze_intent_factor(intent_data, "test")

        route_prefs = result["route_preferences"]

        # Clarification should be zero at this boundary
        assert route_prefs.get("clarification", 0) == 0.0
        # Search should have strong score
        assert route_prefs.get("search", 0) > 0


class TestRoutingBoundaryScenarios:
    """
    End-to-end boundary scenarios that test the full routing decision.

    Enforces: Rule 1, Rule 4

    These scenarios represent the critical boundary cases where the system
    must decide between clarification and search.
    """

    @pytest.fixture
    def minimal_state_for_routing(self) -> Dict[str, Any]:
        """Minimal state required for routing decision."""
        return {
            "thread_id": "test",
            "current_message": "",
            "extraction_metadata": {},
            "extracted_fields": {},
            "conversation_context": {
                "current_search": {},
                "shown_companies": [],
            },
            "semantic_analysis": {},
            "action_inference": {},
            "reference_resolution": {},
        }

    def test_scenario_vague_query_must_clarify(self, minimal_state_for_routing):
        """
        SCENARIO: User says "help me find something"
        EXPECTED: Route to clarification (too vague)

        This is a near-boundary case where the query is clearly too vague.
        """
        from graph.components.clarification import should_request_clarification

        state = minimal_state_for_routing.copy()
        state["current_message"] = "help me find something"
        state["extraction_metadata"] = {
            "intent": "unclear",
            "confidence": 0.3,
            "needs_clarification": True,
        }
        state["extracted_fields"] = {}  # No concrete fields extracted

        # This should definitely trigger clarification
        assert should_request_clarification(state) is True

    def test_scenario_specific_search_must_search(self, minimal_state_for_routing):
        """
        SCENARIO: User says "show me fintech companies in Amsterdam"
        EXPECTED: Route to search (clear intent + fields)

        This is a near-boundary case where the query is clearly a search.
        """
        from graph.components.clarification import should_request_clarification

        state = minimal_state_for_routing.copy()
        state["current_message"] = "show me fintech companies in Amsterdam"
        state["extraction_metadata"] = {
            "intent": "search_companies",
            "confidence": 0.85,
            "needs_clarification": False,
        }
        state["extracted_fields"] = {
            "target_industry": "fintech",
            "location": "Amsterdam",
        }

        # This should NOT trigger clarification
        assert should_request_clarification(state) is False

    def test_scenario_borderline_query_confidence_decides(self, minimal_state_for_routing):
        """
        SCENARIO: User says "companies" (minimal query)

        At confidence 0.39 → clarification
        At confidence 0.41 → no clarification from this check

        This locks the exact boundary.
        """
        from graph.components.clarification import should_request_clarification

        # Below boundary (0.39) → clarification
        state_low = minimal_state_for_routing.copy()
        state_low["extraction_metadata"] = {
            "intent": "search_companies",
            "confidence": 0.39,
            "needs_clarification": False,
        }
        assert should_request_clarification(state_low) is True

        # Above boundary (0.41) → no clarification
        state_high = minimal_state_for_routing.copy()
        state_high["extraction_metadata"] = {
            "intent": "search_companies",
            "confidence": 0.41,
            "needs_clarification": False,
        }
        assert should_request_clarification(state_high) is False


class TestConfigThresholds:
    """
    Tests that verify routing config constants affect behavior.

    Enforces: Rule 4 (Workflow Changes Require Tests)

    These tests ensure the thresholds in core.routing_config are actually used.
    """

    def test_config_constants_are_used_in_should_request_clarification(self):
        """
        Verify that CLARIFICATION_CONFIDENCE_MIN from config is used.
        """
        from core.routing_config import CLARIFICATION_CONFIDENCE_MIN
        from graph.components.clarification import should_request_clarification

        # Value just below threshold should trigger clarification
        state_below = {
            "extraction_metadata": {
                "needs_clarification": False,
                "intent": "search_companies",
                "confidence": CLARIFICATION_CONFIDENCE_MIN - 0.01,
            }
        }
        assert should_request_clarification(state_below) is True

        # Value at or above threshold should NOT trigger clarification
        state_at = {
            "extraction_metadata": {
                "needs_clarification": False,
                "intent": "search_companies",
                "confidence": CLARIFICATION_CONFIDENCE_MIN,
            }
        }
        assert should_request_clarification(state_at) is False

    def test_config_constants_are_used_in_intent_factor(self):
        """
        Verify that thresholds from config are used in _analyze_intent_factor.
        """
        from core.routing_config import (
            SEARCH_INTENT_CONFIDENCE_THRESHOLD,
            UNCLEAR_INTENT_MAX_CLARIFICATION_SCORE,
        )
        from graph.components.hybrid_routing.hybrid_routing import _analyze_intent_factor

        # Below threshold should add clarification score
        result_below = _analyze_intent_factor(
            {"intent": "search_companies", "confidence": SEARCH_INTENT_CONFIDENCE_THRESHOLD - 0.01, "success": True},
            "test"
        )
        assert result_below["route_preferences"].get("clarification", 0) > 0

        # At or above threshold should NOT add clarification score
        result_at = _analyze_intent_factor(
            {"intent": "search_companies", "confidence": SEARCH_INTENT_CONFIDENCE_THRESHOLD, "success": True},
            "test"
        )
        assert result_at["route_preferences"].get("clarification", 0) == 0

        # Unclear with high confidence uses MAX score
        result_unclear = _analyze_intent_factor(
            {"intent": "unclear", "confidence": 0.8, "success": True},
            "test"
        )
        assert result_unclear["route_preferences"]["clarification"] == UNCLEAR_INTENT_MAX_CLARIFICATION_SCORE


class TestTurnClassificationAffectsRouting:
    """
    Tests that turn classification from turn_utils affects routing decisions.

    Enforces: Rule 1 (turn_utils is single source of truth)

    These tests verify that routing respects the turn_classification output.
    """

    def test_clarification_answer_with_search_criteria_becomes_new_search(self):
        """
        When user answers a clarification with valid search criteria,
        the system should treat it as a new_search (not clarification_answer).

        This is correct behavior: the clarification was answered with actionable
        data, so we proceed to search rather than asking more questions.

        This tests that turn classification drives routing behavior.
        """
        from graph.components.turn_utils import classify_turn_structural

        # User answers clarification with valid industry
        result = classify_turn_structural(
            message="fintech",
            intent="search_companies",
            extracted_fields={"target_industry": "fintech"},
            conversation_context={"current_search": {}, "shown_companies": []},
            pending_clarifications=[
                {
                    "question_id": "q1",
                    "asked_field": "target_industry",
                    "status": "open",
                }
            ],
            shown_companies=[],
            thread_id="test",
        )

        # When clarification answer provides search criteria, it becomes new_search
        # This ensures we proceed to search rather than asking more questions
        assert result["turn_type"] == "new_search"
        # Context is not preserved (this is a fresh search)
        assert result["preserve_context"] is False

    def test_new_search_classification_clears_context(self):
        """
        When turn_type is "new_search", context should be cleared.
        This ensures subsequent routing doesn't inherit stale state.
        """
        from graph.components.turn_utils import classify_turn_structural

        result = classify_turn_structural(
            message="Show me AI companies in Berlin",
            intent="search_companies",
            extracted_fields={"target_industry": "AI", "location": "Berlin"},
            conversation_context={
                "current_search": {"industry": "fintech"},
                "shown_companies": [{"id": "c1"}],
            },
            pending_clarifications=[],
            shown_companies=[{"id": "c1"}],
            thread_id="test",
        )

        assert result["turn_type"] == "new_search"
        assert result["preserve_context"] is False
        assert result["preserve_shown"] is False
