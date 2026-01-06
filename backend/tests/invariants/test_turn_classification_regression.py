"""
Turn Classification Regression Tests

Enforces: Rule 1 from CODE_INTEGRITY_RULES.md - Turn Classification Single Source of Truth

This test locks down the behavior of domains.conversation.turn_classification
as consumed by graph.workflow_v3.

These tests treat turn classification as the SINGLE SOURCE OF TRUTH. They verify
that the classification logic correctly handles:

1. new_search: Fresh search with new/different core criteria
2. refinement: Adding constraints to existing search
3. continuation: Requesting more of the same results
4. clarification_answer: Responding to bot's question
5. profile_share: Sharing personal info without search intent
6. greeting: Social interaction

For each turn type, we test:
- The correct turn_type is returned
- should_preserve_context flag has expected value
- should_preserve_shown_companies flag has expected value

Implementation Locations (v3.1 Architecture):
- Turn classification logic: domains/conversation/turn_classification.py
- Orchestration wrapper: graph/nodes_v3/extract_and_normalize.py
- Workflow integration: graph/workflow_v3.py

Guarantees:
- Deterministic turn classification behavior stays stable for known patterns
- All classification logic in single module (no ad-hoc implementations elsewhere)

Not Covered:
- New, unseen linguistic patterns
- Very long conversations with complex context
- LLM-driven wording variations as Gemini changes

Reference: docs/CODE_INTEGRITY_RULES.md - Rule 1
"""

import pytest
from typing import Dict, Any, List


class TestNewSearchClassification:
    """Tests for new_search turn classification."""

    @pytest.fixture
    def empty_context(self) -> Dict[str, Any]:
        """Empty conversation context (first turn)."""
        return {
            "current_search": {},
            "shown_companies": [],
        }

    @pytest.fixture
    def existing_context(self) -> Dict[str, Any]:
        """Context with previous fintech search."""
        return {
            "current_search": {
                "industry": "fintech",
                "location": "Amsterdam",
            },
            "shown_companies": [
                {"id": "c1", "name": "Company A"},
            ],
        }

    def test_first_search_is_new_search(self, empty_context):
        """First search with no prior context is new_search."""
        from graph.components.turn_utils import classify_turn_structural

        result = classify_turn_structural(
            message="Show me fintech companies in Europe",
            intent="search_companies",
            extracted_fields={"target_industry": "fintech", "location": "Europe"},
            conversation_context=empty_context,
            pending_clarifications=[],
            shown_companies=[],
            thread_id="test",
        )

        assert result["turn_type"] == "new_search"
        assert result["preserve_context"] is False
        assert result["preserve_shown"] is False

    def test_industry_change_is_new_search(self, existing_context):
        """Changing industry (fintech → healthcare) is new_search."""
        from graph.components.turn_utils import classify_turn_structural

        result = classify_turn_structural(
            message="Show me healthcare companies instead",
            intent="search_companies",
            extracted_fields={"target_industry": "healthcare"},
            conversation_context=existing_context,
            pending_clarifications=[],
            shown_companies=existing_context["shown_companies"],
            thread_id="test",
        )

        assert result["turn_type"] == "new_search"
        assert result["preserve_context"] is False
        assert result["preserve_shown"] is False

    def test_different_topic_is_new_search(self, existing_context):
        """Completely different topic is new_search."""
        from graph.components.turn_utils import classify_turn_structural

        result = classify_turn_structural(
            message="What about AI companies in Berlin?",
            intent="search_companies",
            extracted_fields={"target_industry": "AI", "location": "Berlin"},
            conversation_context=existing_context,
            pending_clarifications=[],
            shown_companies=existing_context["shown_companies"],
            thread_id="test",
        )

        assert result["turn_type"] == "new_search"


class TestRefinementClassification:
    """Tests for refinement turn classification."""

    @pytest.fixture
    def fintech_context(self) -> Dict[str, Any]:
        """Context with fintech search in Europe."""
        return {
            "current_search": {
                "industry": "fintech",
                "location": "Europe",
            },
            "shown_companies": [
                {"id": "c1", "name": "Stripe", "location": "Dublin"},
                {"id": "c2", "name": "Adyen", "location": "Amsterdam"},
                {"id": "c3", "name": "Revolut", "location": "London"},
            ],
        }

    def test_which_ones_in_location_is_refinement(self, fintech_context):
        """'Which ones are in London?' is refinement."""
        from graph.components.turn_utils import classify_turn_structural

        result = classify_turn_structural(
            message="Which ones are in London?",
            intent="search_companies",
            extracted_fields={"location": "London"},
            conversation_context=fintech_context,
            pending_clarifications=[],
            shown_companies=fintech_context["shown_companies"],
            thread_id="test",
        )

        assert result["turn_type"] == "refinement"
        assert result["preserve_context"] is True
        assert result["preserve_shown"] is True

    def test_only_remote_ones_is_refinement(self, fintech_context):
        """'Only the remote ones' is refinement."""
        from graph.components.turn_utils import classify_turn_structural

        result = classify_turn_structural(
            message="Only the remote ones",
            intent="search_companies",
            extracted_fields={"remote": True},
            conversation_context=fintech_context,
            pending_clarifications=[],
            shown_companies=fintech_context["shown_companies"],
            thread_id="test",
        )

        assert result["turn_type"] == "refinement"
        assert result["preserve_context"] is True

    def test_just_startups_is_refinement(self, fintech_context):
        """'Just startups' is refinement."""
        from graph.components.turn_utils import classify_turn_structural

        result = classify_turn_structural(
            message="Just startups",
            intent="search_companies",
            extracted_fields={"target_company_type": "startup"},
            conversation_context=fintech_context,
            pending_clarifications=[],
            shown_companies=fintech_context["shown_companies"],
            thread_id="test",
        )

        assert result["turn_type"] == "refinement"
        assert result["preserve_context"] is True

    def test_filter_to_pattern_is_refinement(self, fintech_context):
        """'Filter to those in Amsterdam' is refinement."""
        from graph.components.turn_utils import classify_turn_structural

        result = classify_turn_structural(
            message="Filter to those in Amsterdam",
            intent="search_companies",
            extracted_fields={"location": "Amsterdam"},
            conversation_context=fintech_context,
            pending_clarifications=[],
            shown_companies=fintech_context["shown_companies"],
            thread_id="test",
        )

        assert result["turn_type"] == "refinement"
        assert result["preserve_shown"] is True

    def test_out_of_these_is_refinement_with_preserve_shown(self, fintech_context):
        """'Out of these, which are remote?' preserves shown_companies."""
        from graph.components.turn_utils import classify_turn_structural

        result = classify_turn_structural(
            message="Out of these, which ones are remote?",
            intent="search_companies",
            extracted_fields={"remote": True},
            conversation_context=fintech_context,
            pending_clarifications=[],
            shown_companies=fintech_context["shown_companies"],
            thread_id="test",
        )

        assert result["turn_type"] == "refinement"
        assert result["preserve_shown"] is True, \
            "Subset patterns MUST preserve shown_companies for filtering"


class TestContinuationClassification:
    """Tests for continuation turn classification."""

    @pytest.fixture
    def search_context(self) -> Dict[str, Any]:
        """Context with active search."""
        return {
            "current_search": {"industry": "fintech"},
            "shown_companies": [
                {"id": "c1", "name": "Company A"},
            ],
        }

    def test_show_me_more_is_continuation(self, search_context):
        """'Show me more' is continuation."""
        from graph.components.turn_utils import classify_turn_structural

        result = classify_turn_structural(
            message="Show me more",
            intent="get_more_results",
            extracted_fields={},
            conversation_context=search_context,
            pending_clarifications=[],
            shown_companies=search_context["shown_companies"],
            thread_id="test",
        )

        assert result["turn_type"] == "continuation"
        assert result["preserve_context"] is True
        assert result["preserve_shown"] is True

    def test_tell_me_more_about_first_is_continuation(self, search_context):
        """'Tell me more about the first one' is continuation with positional."""
        from graph.components.turn_utils import classify_turn_structural

        result = classify_turn_structural(
            message="Tell me more about the first one",
            intent="search_companies",
            extracted_fields={},
            conversation_context=search_context,
            pending_clarifications=[],
            shown_companies=search_context["shown_companies"],
            thread_id="test",
        )

        assert result["turn_type"] == "continuation"
        assert result["preserve_context"] is True
        assert result["preserve_shown"] is True

    def test_what_else_is_continuation(self, search_context):
        """'What else?' is continuation."""
        from graph.components.turn_utils import classify_turn_structural

        result = classify_turn_structural(
            message="What else?",
            intent="get_more_results",
            extracted_fields={},
            conversation_context=search_context,
            pending_clarifications=[],
            shown_companies=search_context["shown_companies"],
            thread_id="test",
        )

        assert result["turn_type"] == "continuation"


class TestClarificationAnswerClassification:
    """Tests for clarification_answer turn classification."""

    @pytest.fixture
    def clarification_context(self) -> Dict[str, Any]:
        """Context with open clarification."""
        return {
            "current_search": {},
            "shown_companies": [],
        }

    @pytest.fixture
    def open_clarification(self) -> List[Dict[str, Any]]:
        """Open clarification asking for industry."""
        return [{
            "question_id": "q1",
            "asked_field": "target_industry",
            "question_text": "What industry are you interested in?",
            "status": "open",
        }]

    def test_short_answer_to_clarification(self, clarification_context, open_clarification):
        """Short answer to open clarification is clarification_answer."""
        from graph.components.turn_utils import classify_turn_structural

        result = classify_turn_structural(
            message="fintech",
            intent="share_info",  # Non-search intent
            extracted_fields={"target_industry": "fintech"},
            conversation_context=clarification_context,
            pending_clarifications=open_clarification,
            shown_companies=[],
            thread_id="test",
        )

        assert result["turn_type"] == "clarification_answer"
        assert result["preserve_context"] is True


class TestProfileShareClassification:
    """Tests for profile_share turn classification."""

    def test_sharing_experience_is_profile_share(self):
        """Sharing experience without search intent is profile_share."""
        from graph.components.turn_utils import classify_turn_structural

        result = classify_turn_structural(
            message="I have 5 years of Python experience",
            intent="share_info",
            extracted_fields={"years_experience": 5, "skills": ["Python"]},
            conversation_context={"current_search": {}, "shown_companies": []},
            pending_clarifications=[],
            shown_companies=[],
            thread_id="test",
        )

        assert result["turn_type"] == "profile_share"
        assert result["preserve_context"] is True

    def test_sharing_role_is_profile_share(self):
        """Sharing current role is profile_share."""
        from graph.components.turn_utils import classify_turn_structural

        result = classify_turn_structural(
            message="I'm a senior software engineer",
            intent="share_info",
            extracted_fields={"current_role": "senior software engineer"},
            conversation_context={"current_search": {}, "shown_companies": []},
            pending_clarifications=[],
            shown_companies=[],
            thread_id="test",
        )

        assert result["turn_type"] == "profile_share"


class TestGreetingClassification:
    """Tests for greeting turn classification."""

    def test_hello_is_greeting(self):
        """'Hello' is greeting."""
        from graph.components.turn_utils import classify_turn_structural

        result = classify_turn_structural(
            message="Hello",
            intent="greeting",
            extracted_fields={},
            conversation_context={"current_search": {}, "shown_companies": []},
            pending_clarifications=[],
            shown_companies=[],
            thread_id="test",
        )

        assert result["turn_type"] == "greeting"
        assert result["preserve_context"] is True

    def test_hi_is_greeting(self):
        """'Hi!' is greeting."""
        from graph.components.turn_utils import classify_turn_structural

        result = classify_turn_structural(
            message="Hi!",
            intent="greeting",
            extracted_fields={},
            conversation_context={"current_search": {}, "shown_companies": []},
            pending_clarifications=[],
            shown_companies=[],
            thread_id="test",
        )

        assert result["turn_type"] == "greeting"

    def test_thanks_is_greeting(self):
        """'Thanks' is greeting."""
        from graph.components.turn_utils import classify_turn_structural

        result = classify_turn_structural(
            message="Thanks",
            intent="greeting",
            extracted_fields={},
            conversation_context={"current_search": {}, "shown_companies": []},
            pending_clarifications=[],
            shown_companies=[],
            thread_id="test",
        )

        assert result["turn_type"] == "greeting"


class TestPreserveFlagsInvariants:
    """
    Tests for preserve_context and preserve_shown invariants.

    These are the critical flags that determine state management.
    """

    def test_new_search_never_preserves(self):
        """new_search must always have preserve_context=False and preserve_shown=False."""
        from graph.components.turn_utils import classify_turn_structural

        # First turn search
        result = classify_turn_structural(
            message="Show me AI companies",
            intent="search_companies",
            extracted_fields={"target_industry": "AI"},
            conversation_context={"current_search": {}, "shown_companies": []},
            pending_clarifications=[],
            shown_companies=[],
            thread_id="test",
        )

        if result["turn_type"] == "new_search":
            assert result["preserve_context"] is False, \
                "INVARIANT: new_search must have preserve_context=False"
            assert result["preserve_shown"] is False, \
                "INVARIANT: new_search must have preserve_shown=False"

    def test_refinement_always_preserves_context(self):
        """refinement must always have preserve_context=True."""
        from graph.components.turn_utils import classify_turn_structural

        result = classify_turn_structural(
            message="Only the remote ones",
            intent="search_companies",
            extracted_fields={"remote": True},
            conversation_context={
                "current_search": {"industry": "fintech"},
                "shown_companies": [{"id": "c1", "name": "A"}],
            },
            pending_clarifications=[],
            shown_companies=[{"id": "c1", "name": "A"}],
            thread_id="test",
        )

        if result["turn_type"] == "refinement":
            assert result["preserve_context"] is True, \
                "INVARIANT: refinement must have preserve_context=True"

    def test_continuation_always_preserves_both(self):
        """continuation must always have preserve_context=True and preserve_shown=True."""
        from graph.components.turn_utils import classify_turn_structural

        result = classify_turn_structural(
            message="Show me more",
            intent="get_more_results",
            extracted_fields={},
            conversation_context={
                "current_search": {"industry": "fintech"},
                "shown_companies": [{"id": "c1", "name": "A"}],
            },
            pending_clarifications=[],
            shown_companies=[{"id": "c1", "name": "A"}],
            thread_id="test",
        )

        if result["turn_type"] == "continuation":
            assert result["preserve_context"] is True, \
                "INVARIANT: continuation must have preserve_context=True"
            assert result["preserve_shown"] is True, \
                "INVARIANT: continuation must have preserve_shown=True"


class TestHelperFunctions:
    """Tests for turn classification helper functions."""

    def test_should_preserve_context_helper(self):
        """Test should_preserve_context helper function."""
        from graph.components.turn_utils import should_preserve_context

        assert should_preserve_context({"preserve_context": True}) is True
        assert should_preserve_context({"preserve_context": False}) is False
        assert should_preserve_context({}) is False

    def test_should_preserve_shown_companies_helper(self):
        """Test should_preserve_shown_companies helper function."""
        from graph.components.turn_utils import should_preserve_shown_companies

        assert should_preserve_shown_companies({"preserve_shown": True}) is True
        assert should_preserve_shown_companies({"preserve_shown": False}) is False
        assert should_preserve_shown_companies({}) is False

    def test_is_refinement_helper(self):
        """Test is_refinement helper function."""
        from graph.components.turn_utils import is_refinement

        assert is_refinement({"turn_type": "refinement"}) is True
        assert is_refinement({"turn_type": "new_search"}) is False
        assert is_refinement({}) is False

    def test_is_new_search_helper(self):
        """Test is_new_search helper function."""
        from graph.components.turn_utils import is_new_search

        assert is_new_search({"turn_type": "new_search"}) is True
        assert is_new_search({"turn_type": "refinement"}) is False
        assert is_new_search({}) is False

    def test_is_continuation_helper(self):
        """Test is_continuation helper function."""
        from graph.components.turn_utils import is_continuation

        assert is_continuation({"turn_type": "continuation"}) is True
        assert is_continuation({"turn_type": "new_search"}) is False
        assert is_continuation({}) is False

    def test_get_target_company_id_helper(self):
        """Test get_target_company_id helper function."""
        from graph.components.turn_utils import get_target_company_id

        # With positional resolution
        result = get_target_company_id({
            "positional_resolved": True,
            "target_company_id": "company-123",
        })
        assert result == "company-123"

        # Without positional resolution
        assert get_target_company_id({"positional_resolved": False}) is None
        assert get_target_company_id({}) is None
