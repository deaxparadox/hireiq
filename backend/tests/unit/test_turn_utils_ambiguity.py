"""
Unit tests for is_ambiguous() function in turn_utils.py

Tests verify that ambiguity detection correctly identifies:
- Clear signals (NOT ambiguous) → deterministic path
- Truly ambiguous cases → LLM fallback path
"""

import pytest
from graph.nodes.turn_utils import is_ambiguous


class TestIsAmbiguousClearSignals:
    """Tests for cases that should NOT be ambiguous (deterministic path)."""

    def test_additive_refinement_not_ambiguous(self):
        """Clear additive refinement (adding 'remote') → NOT ambiguous."""
        message = "only remote ones please"
        state_diff = {
            "is_additive": True,
            "added_fields": {"remote"},
            "is_replacement": False,
            "core_changed": set(),
        }
        reference_analysis = {
            "has_filter_reference": False,
            "has_continuation_reference": False,
            "has_subset_reference": False,
            "has_exclusion": False,
            "has_preference": False,
            "has_positional": False,
            "qualifier_matches": [],
        }
        intent = "search_companies"
        has_search_context = True

        result = is_ambiguous(message, state_diff, reference_analysis, intent, has_search_context)
        assert result is False, "Additive refinement should NOT be ambiguous"

    def test_core_replacement_not_ambiguous(self):
        """Clear new search (core field changed) → NOT ambiguous."""
        message = "Show me biotech companies in Berlin"
        state_diff = {
            "is_additive": False,
            "added_fields": set(),
            "is_replacement": True,
            "core_changed": {"industry"},
        }
        reference_analysis = {
            "has_filter_reference": False,
            "has_continuation_reference": False,
            "has_subset_reference": False,
            "has_exclusion": False,
            "has_preference": False,
            "has_positional": False,
            "qualifier_matches": [],
        }
        intent = "search_companies"
        has_search_context = True

        result = is_ambiguous(message, state_diff, reference_analysis, intent, has_search_context)
        assert result is False, "Core replacement should NOT be ambiguous"

    def test_subset_reference_not_ambiguous(self):
        """Subset reference pattern detected → NOT ambiguous."""
        message = "Out of these, which are remote?"
        state_diff = {
            "is_additive": False,
            "added_fields": set(),
            "is_replacement": False,
            "core_changed": set(),
        }
        reference_analysis = {
            "has_filter_reference": False,
            "has_continuation_reference": False,
            "has_subset_reference": True,  # Clear signal
            "has_exclusion": False,
            "has_preference": False,
            "has_positional": False,
            "qualifier_matches": [],
        }
        intent = "search_companies"
        has_search_context = True

        result = is_ambiguous(message, state_diff, reference_analysis, intent, has_search_context)
        assert result is False, "Subset reference should NOT be ambiguous"

    def test_filter_reference_not_ambiguous(self):
        """Filter reference pattern ('which ones') → NOT ambiguous."""
        message = "which ones are in Amsterdam?"
        state_diff = {
            "is_additive": False,
            "added_fields": set(),
            "is_replacement": False,
            "core_changed": set(),
        }
        reference_analysis = {
            "has_filter_reference": True,  # Clear signal
            "has_continuation_reference": False,
            "has_subset_reference": False,
            "has_exclusion": False,
            "has_preference": False,
            "has_positional": False,
            "qualifier_matches": [],
        }
        intent = "search_companies"
        has_search_context = True

        result = is_ambiguous(message, state_diff, reference_analysis, intent, has_search_context)
        assert result is False, "Filter reference should NOT be ambiguous"

    def test_exclusion_pattern_not_ambiguous(self):
        """Exclusion pattern ('but not') → NOT ambiguous."""
        message = "fintech but not banks"
        state_diff = {
            "is_additive": False,
            "added_fields": set(),
            "is_replacement": False,
            "core_changed": set(),
        }
        reference_analysis = {
            "has_filter_reference": False,
            "has_continuation_reference": False,
            "has_subset_reference": False,
            "has_exclusion": True,  # Clear signal
            "has_preference": False,
            "has_positional": False,
            "qualifier_matches": [],
        }
        intent = "search_companies"
        has_search_context = True

        result = is_ambiguous(message, state_diff, reference_analysis, intent, has_search_context)
        assert result is False, "Exclusion pattern should NOT be ambiguous"

    def test_preference_pattern_not_ambiguous(self):
        """Preference pattern ('sort by') → NOT ambiguous."""
        message = "sort by salary"
        state_diff = {
            "is_additive": False,
            "added_fields": set(),
            "is_replacement": False,
            "core_changed": set(),
        }
        reference_analysis = {
            "has_filter_reference": False,
            "has_continuation_reference": False,
            "has_subset_reference": False,
            "has_exclusion": False,
            "has_preference": True,  # Clear signal
            "has_positional": False,
            "qualifier_matches": [],
        }
        intent = "search_companies"
        has_search_context = True

        result = is_ambiguous(message, state_diff, reference_analysis, intent, has_search_context)
        assert result is False, "Preference pattern should NOT be ambiguous"

    def test_positional_reference_not_ambiguous(self):
        """Positional reference ('the second one') → NOT ambiguous."""
        message = "tell me about the second one"
        state_diff = {
            "is_additive": False,
            "added_fields": set(),
            "is_replacement": False,
            "core_changed": set(),
        }
        reference_analysis = {
            "has_filter_reference": False,
            "has_continuation_reference": False,
            "has_subset_reference": False,
            "has_exclusion": False,
            "has_preference": False,
            "has_positional": True,  # Clear signal
            "qualifier_matches": [],
        }
        intent = "search_companies"
        has_search_context = True

        result = is_ambiguous(message, state_diff, reference_analysis, intent, has_search_context)
        assert result is False, "Positional reference should NOT be ambiguous"

    def test_qualifier_matches_not_ambiguous(self):
        """Refinement qualifiers present ('only', 'just') → NOT ambiguous."""
        message = "only startups please"
        state_diff = {
            "is_additive": False,
            "added_fields": set(),
            "is_replacement": False,
            "core_changed": set(),
        }
        reference_analysis = {
            "has_filter_reference": False,
            "has_continuation_reference": False,
            "has_subset_reference": False,
            "has_exclusion": False,
            "has_preference": False,
            "has_positional": False,
            "qualifier_matches": ["only"],  # Clear signal
        }
        intent = "search_companies"
        has_search_context = True

        result = is_ambiguous(message, state_diff, reference_analysis, intent, has_search_context)
        assert result is False, "Qualifier matches should NOT be ambiguous"


class TestIsAmbiguousNoContext:
    """Tests for cases without prior context (always NOT ambiguous)."""

    def test_no_search_context_not_ambiguous(self):
        """No prior search context → NOT ambiguous (definitely new search)."""
        message = "Show me fintech companies in Berlin"
        state_diff = {
            "is_additive": False,
            "added_fields": set(),
            "is_replacement": False,
            "core_changed": set(),
        }
        reference_analysis = {
            "has_filter_reference": False,
            "has_continuation_reference": False,
            "has_subset_reference": False,
            "has_exclusion": False,
            "has_preference": False,
            "has_positional": False,
            "qualifier_matches": [],
        }
        intent = "search_companies"
        has_search_context = False  # No prior context

        result = is_ambiguous(message, state_diff, reference_analysis, intent, has_search_context)
        assert result is False, "No context should NOT be ambiguous"


class TestIsAmbiguousNonSearchIntent:
    """Tests for non-search intents (always NOT ambiguous)."""

    def test_share_info_intent_not_ambiguous(self):
        """Non-search intent (share_info) → NOT ambiguous."""
        message = "I have 5 years of Python experience"
        state_diff = {
            "is_additive": False,
            "added_fields": set(),
            "is_replacement": False,
            "core_changed": set(),
        }
        reference_analysis = {}
        intent = "share_info"  # Not a search intent
        has_search_context = True

        result = is_ambiguous(message, state_diff, reference_analysis, intent, has_search_context)
        assert result is False, "Non-search intent should NOT be ambiguous"

    def test_greeting_intent_not_ambiguous(self):
        """Non-search intent (greeting) → NOT ambiguous."""
        message = "Hello there"
        state_diff = {}
        reference_analysis = {}
        intent = "greeting"  # Not a search intent
        has_search_context = True

        result = is_ambiguous(message, state_diff, reference_analysis, intent, has_search_context)
        assert result is False, "Greeting intent should NOT be ambiguous"


class TestIsAmbiguousShortMessages:
    """Tests for short messages (always NOT ambiguous)."""

    def test_short_message_not_ambiguous(self):
        """Short message (≤3 words) → NOT ambiguous."""
        message = "more companies"  # 2 words
        state_diff = {
            "is_additive": False,
            "added_fields": set(),
            "is_replacement": False,
            "core_changed": set(),
        }
        reference_analysis = {
            "has_filter_reference": False,
            "has_continuation_reference": False,
            "has_subset_reference": False,
            "has_exclusion": False,
            "has_preference": False,
            "has_positional": False,
            "qualifier_matches": [],
        }
        intent = "search_companies"
        has_search_context = True

        result = is_ambiguous(message, state_diff, reference_analysis, intent, has_search_context)
        assert result is False, "Short message should NOT be ambiguous"

    def test_three_word_message_not_ambiguous(self):
        """Exactly 3 words → NOT ambiguous."""
        message = "fintech in Berlin"  # 3 words
        state_diff = {
            "is_additive": False,
            "added_fields": set(),
            "is_replacement": False,
            "core_changed": set(),
        }
        reference_analysis = {
            "has_filter_reference": False,
            "has_continuation_reference": False,
            "has_subset_reference": False,
            "has_exclusion": False,
            "has_preference": False,
            "has_positional": False,
            "qualifier_matches": [],
        }
        intent = "search_companies"
        has_search_context = True

        result = is_ambiguous(message, state_diff, reference_analysis, intent, has_search_context)
        assert result is False, "3-word message should NOT be ambiguous"


class TestIsAmbiguousTrueAmbiguous:
    """Tests for truly ambiguous cases that should trigger LLM fallback."""

    def test_true_ambiguous_no_signals(self):
        """No clear signals with search context → SHOULD be ambiguous."""
        message = "maybe filter them a bit more"  # >3 words, no patterns
        state_diff = {
            "is_additive": False,
            "added_fields": set(),
            "is_replacement": False,
            "core_changed": set(),
        }
        reference_analysis = {
            "has_filter_reference": False,
            "has_continuation_reference": False,
            "has_subset_reference": False,
            "has_exclusion": False,
            "has_preference": False,
            "has_positional": False,
            "qualifier_matches": [],
        }
        intent = "search_companies"
        has_search_context = True

        result = is_ambiguous(message, state_diff, reference_analysis, intent, has_search_context)
        assert result is True, "No signals should be ambiguous"

    def test_ambiguous_same_industry_mentioned(self):
        """Same industry mentioned again without clear patterns → ambiguous."""
        message = "I want to see more fintech options please"  # 7 words
        state_diff = {
            "is_additive": False,
            "added_fields": set(),
            "is_replacement": False,
            "core_changed": set(),
        }
        reference_analysis = {
            "has_filter_reference": False,
            "has_continuation_reference": False,
            "has_subset_reference": False,
            "has_exclusion": False,
            "has_preference": False,
            "has_positional": False,
            "qualifier_matches": [],
        }
        intent = "search_companies"
        has_search_context = True

        result = is_ambiguous(message, state_diff, reference_analysis, intent, has_search_context)
        assert result is True, "Vague request should be ambiguous"

    def test_ambiguous_different_industry_unclear_intent(self):
        """Different industry mentioned but unclear if new search or add → ambiguous."""
        message = "what about some healthcare companies too"  # 6 words, "too" but no filter pattern
        state_diff = {
            "is_additive": False,
            "added_fields": set(),
            "is_replacement": False,
            "core_changed": set(),
        }
        reference_analysis = {
            "has_filter_reference": False,  # " too" is in REFERENCE_FILTER_PATTERNS but detect_reference_patterns might not catch "too" alone
            "has_continuation_reference": False,
            "has_subset_reference": False,
            "has_exclusion": False,
            "has_preference": False,
            "has_positional": False,
            "qualifier_matches": [],
        }
        intent = "search_companies"
        has_search_context = True

        result = is_ambiguous(message, state_diff, reference_analysis, intent, has_search_context)
        assert result is True, "Unclear industry switch should be ambiguous"


class TestIsAmbiguousEdgeCases:
    """Edge case tests."""

    def test_empty_reference_analysis(self):
        """Empty reference_analysis dict → ambiguous if has context and >3 words."""
        message = "show me something interesting"  # 4 words
        state_diff = {
            "is_additive": False,
            "added_fields": set(),
            "is_replacement": False,
            "core_changed": set(),
        }
        reference_analysis = {}  # Empty dict
        intent = "search_companies"
        has_search_context = True

        result = is_ambiguous(message, state_diff, reference_analysis, intent, has_search_context)
        assert result is True, "Empty reference_analysis should be ambiguous"

    def test_refine_search_intent_can_be_ambiguous(self):
        """refine_search intent with no signals → ambiguous."""
        message = "can you adjust the results somehow"
        state_diff = {
            "is_additive": False,
            "added_fields": set(),
            "is_replacement": False,
            "core_changed": set(),
        }
        reference_analysis = {
            "has_filter_reference": False,
            "has_continuation_reference": False,
            "has_subset_reference": False,
            "has_exclusion": False,
            "has_preference": False,
            "has_positional": False,
            "qualifier_matches": [],
        }
        intent = "refine_search"  # Also a search-like intent
        has_search_context = True

        result = is_ambiguous(message, state_diff, reference_analysis, intent, has_search_context)
        assert result is True, "refine_search with no signals should be ambiguous"

    def test_search_recruiters_can_be_ambiguous(self):
        """search_recruiters intent with no signals → ambiguous."""
        message = "maybe find some recruiters for this area"
        state_diff = {
            "is_additive": False,
            "added_fields": set(),
            "is_replacement": False,
            "core_changed": set(),
        }
        reference_analysis = {
            "has_filter_reference": False,
            "has_continuation_reference": False,
            "has_subset_reference": False,
            "has_exclusion": False,
            "has_preference": False,
            "has_positional": False,
            "qualifier_matches": [],
        }
        intent = "search_recruiters"  # Recruiter search
        has_search_context = True

        result = is_ambiguous(message, state_diff, reference_analysis, intent, has_search_context)
        assert result is True, "search_recruiters with no signals should be ambiguous"
