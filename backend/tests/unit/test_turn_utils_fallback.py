"""
Unit tests for classify_turn_with_fallback() function in turn_utils.py

Tests verify:
- Non-ambiguous cases → LLM NOT called
- Ambiguous cases → LLM IS called and result used
- Positional resolution preserved across LLM fallback
- Config flag disables LLM fallback
"""

import pytest
from graph.components import turn_utils
# NOTE: We must patch services.turn_classification_service (not turn_utils)
# because classify_turn_with_fallback() calls classify_turn_structural() via
# local module reference. The turn_utils shim only re-exports; patching it
# doesn't intercept calls within the actual implementation module.
from services.conversation import turn_classification_service as turn_classification


@pytest.fixture
def clear_state_diff():
    """State diff indicating clear additive refinement."""
    return {
        "is_additive": True,
        "added_fields": {"remote"},
        "is_replacement": False,
        "core_changed": set(),
        "has_previous": True,
    }


@pytest.fixture
def ambiguous_state_diff():
    """State diff with no clear signals."""
    return {
        "is_additive": False,
        "added_fields": set(),
        "is_replacement": False,
        "core_changed": set(),
        "has_previous": True,
    }


@pytest.fixture
def clear_reference_analysis():
    """Reference analysis with clear filter pattern."""
    return {
        "has_filter_reference": True,
        "has_continuation_reference": False,
        "has_subset_reference": False,
        "has_exclusion": False,
        "has_preference": False,
        "has_positional": False,
        "qualifier_matches": [],
    }


@pytest.fixture
def empty_reference_analysis():
    """Reference analysis with no patterns detected."""
    return {
        "has_filter_reference": False,
        "has_continuation_reference": False,
        "has_subset_reference": False,
        "has_exclusion": False,
        "has_preference": False,
        "has_positional": False,
        "qualifier_matches": [],
    }


class TestFallbackNotUsed:
    """Tests verifying LLM is NOT called for clear cases."""

    @pytest.mark.asyncio
    async def test_llm_not_called_for_clear_additive(self, monkeypatch):
        """Non-ambiguous additive refinement → LLM NOT called."""
        calls = {"structural": 0, "llm": 0}

        def fake_structural(*args, **kwargs):
            calls["structural"] += 1
            return {
                "turn_type": "refinement",
                "preserve_context": True,
                "preserve_shown": True,
                "reasoning": "Additive refinement",
                "signals": {
                    "state_diff": {
                        "is_additive": True,
                        "added_fields": {"remote"},
                        "is_replacement": False,
                        "core_changed": set(),
                    },
                    "reference_analysis": {
                        "has_filter_reference": False,
                        "has_continuation_reference": False,
                        "has_subset_reference": False,
                        "has_exclusion": False,
                        "has_preference": False,
                        "has_positional": False,
                        "qualifier_matches": ["only"],
                    },
                },
            }

        async def fake_llm(*args, **kwargs):
            calls["llm"] += 1
            return {
                "turn_type": "new_search",
                "preserve_context": False,
                "preserve_shown": False,
                "llm_fallback_used": True,
            }

        monkeypatch.setattr(turn_classification, "classify_turn_structural", fake_structural)
        monkeypatch.setattr(turn_classification, "llm_classify_turn", fake_llm)
        monkeypatch.setattr(turn_classification, "USE_TURN_LLM_FALLBACK", True)

        result = await turn_classification.classify_turn_with_fallback(
            message="only remote ones",
            intent="search_companies",
            extracted_fields={"remote": True},
            conversation_context={"current_search": {"industry": "fintech"}},
            pending_clarifications=[],
            shown_companies=[{"id": "c1", "name": "Stripe"}],
            thread_id="t1",
        )

        assert calls["structural"] == 1, "Structural should be called once"
        assert calls["llm"] == 0, "LLM should NOT be called for clear case"
        assert result["turn_type"] == "refinement"
        assert result.get("llm_fallback_used") is False

    @pytest.mark.asyncio
    async def test_llm_not_called_for_filter_reference(self, monkeypatch):
        """Filter reference pattern detected → LLM NOT called."""
        calls = {"llm": 0}

        def fake_structural(*args, **kwargs):
            return {
                "turn_type": "refinement",
                "preserve_context": True,
                "preserve_shown": True,
                "reasoning": "Reference-based filter",
                "signals": {
                    "state_diff": {
                        "is_additive": False,
                        "added_fields": set(),
                        "is_replacement": False,
                        "core_changed": set(),
                    },
                    "reference_analysis": {
                        "has_filter_reference": True,  # Clear signal
                        "has_continuation_reference": False,
                        "has_subset_reference": False,
                        "has_exclusion": False,
                        "has_preference": False,
                        "has_positional": False,
                        "qualifier_matches": [],
                    },
                },
            }

        async def fake_llm(*args, **kwargs):
            calls["llm"] += 1
            return {"turn_type": "new_search", "llm_fallback_used": True}

        monkeypatch.setattr(turn_classification, "classify_turn_structural", fake_structural)
        monkeypatch.setattr(turn_classification, "llm_classify_turn", fake_llm)
        monkeypatch.setattr(turn_classification, "USE_TURN_LLM_FALLBACK", True)

        result = await turn_classification.classify_turn_with_fallback(
            message="which ones are in Amsterdam?",
            intent="search_companies",
            extracted_fields={"location": "Amsterdam"},
            conversation_context={"current_search": {"industry": "fintech"}},
            pending_clarifications=[],
            shown_companies=[{"id": "c1"}],
            thread_id="t2",
        )

        assert calls["llm"] == 0, "LLM should NOT be called when filter reference detected"
        assert result["turn_type"] == "refinement"

    @pytest.mark.asyncio
    async def test_llm_not_called_when_disabled(self, monkeypatch):
        """USE_TURN_LLM_FALLBACK=False → LLM NEVER called."""
        calls = {"llm": 0}

        def fake_structural(*args, **kwargs):
            return {
                "turn_type": "new_search",  # Even with ambiguous result
                "preserve_context": False,
                "preserve_shown": False,
                "reasoning": "Default",
                "signals": {
                    "state_diff": {},
                    "reference_analysis": {},
                },
            }

        async def fake_llm(*args, **kwargs):
            calls["llm"] += 1
            return {"turn_type": "refinement", "llm_fallback_used": True}

        monkeypatch.setattr(turn_classification, "classify_turn_structural", fake_structural)
        monkeypatch.setattr(turn_classification, "llm_classify_turn", fake_llm)
        monkeypatch.setattr(turn_classification, "USE_TURN_LLM_FALLBACK", False)  # Disabled!

        result = await turn_classification.classify_turn_with_fallback(
            message="something ambiguous here",
            intent="search_companies",
            extracted_fields={},
            conversation_context={"current_search": {"industry": "fintech"}},
            pending_clarifications=[],
            shown_companies=[{"id": "c1"}],
            thread_id="t3",
        )

        assert calls["llm"] == 0, "LLM should NEVER be called when disabled"
        assert result.get("llm_fallback_used") is False


class TestFallbackUsed:
    """Tests verifying LLM IS called for ambiguous cases."""

    @pytest.mark.asyncio
    async def test_llm_called_for_ambiguous_case(self, monkeypatch):
        """Truly ambiguous case → LLM IS called and result used."""
        calls = {"structural": 0, "llm": 0}

        def fake_structural(*args, **kwargs):
            calls["structural"] += 1
            return {
                "turn_type": "new_search",  # Structural can't decide well
                "preserve_context": False,
                "preserve_shown": False,
                "reasoning": "No signals",
                "signals": {
                    "state_diff": {
                        "is_additive": False,
                        "added_fields": set(),
                        "is_replacement": False,
                        "core_changed": set(),
                    },
                    "reference_analysis": {
                        "has_filter_reference": False,
                        "has_continuation_reference": False,
                        "has_subset_reference": False,
                        "has_exclusion": False,
                        "has_preference": False,
                        "has_positional": False,
                        "qualifier_matches": [],
                    },
                },
            }

        async def fake_llm(*args, **kwargs):
            calls["llm"] += 1
            return {
                "turn_type": "refinement",  # LLM decides refinement
                "preserve_context": True,
                "preserve_shown": True,
                "reasoning": "LLM classified as refinement",
                "llm_fallback_used": True,
            }

        monkeypatch.setattr(turn_classification, "classify_turn_structural", fake_structural)
        monkeypatch.setattr(turn_classification, "llm_classify_turn", fake_llm)
        monkeypatch.setattr(turn_classification, "USE_TURN_LLM_FALLBACK", True)

        result = await turn_classification.classify_turn_with_fallback(
            message="maybe filter them a bit more please",  # >3 words, no patterns
            intent="search_companies",
            extracted_fields={},
            conversation_context={"current_search": {"industry": "fintech"}},
            pending_clarifications=[],
            shown_companies=[{"id": "c1"}],
            thread_id="t4",
        )

        assert calls["structural"] == 1, "Structural should be called first"
        assert calls["llm"] == 1, "LLM SHOULD be called for ambiguous case"
        assert result["turn_type"] == "refinement", "LLM result should be used"
        assert result["llm_fallback_used"] is True
        assert result.get("ambiguous") is True

    @pytest.mark.asyncio
    async def test_llm_result_overrides_structural(self, monkeypatch):
        """LLM result overrides structural classification."""

        def fake_structural(*args, **kwargs):
            return {
                "turn_type": "new_search",  # Structural says new_search
                "preserve_context": False,
                "preserve_shown": False,
                "signals": {
                    "state_diff": {"is_additive": False, "added_fields": set(), "is_replacement": False, "core_changed": set()},
                    "reference_analysis": {"has_filter_reference": False, "qualifier_matches": []},
                },
            }

        async def fake_llm(*args, **kwargs):
            return {
                "turn_type": "refinement",  # LLM says refinement
                "preserve_context": True,
                "preserve_shown": True,
                "llm_fallback_used": True,
            }

        monkeypatch.setattr(turn_classification, "classify_turn_structural", fake_structural)
        monkeypatch.setattr(turn_classification, "llm_classify_turn", fake_llm)
        monkeypatch.setattr(turn_classification, "USE_TURN_LLM_FALLBACK", True)

        result = await turn_classification.classify_turn_with_fallback(
            message="I want to see more fintech options please",
            intent="search_companies",
            extracted_fields={"target_industry": "fintech"},
            conversation_context={"current_search": {"industry": "fintech"}},
            pending_clarifications=[],
            shown_companies=[{"id": "c1"}],
            thread_id="t5",
        )

        # LLM result should override structural
        assert result["turn_type"] == "refinement", "LLM result should override"
        assert result["preserve_context"] is True


class TestPositionalResolutionPreserved:
    """Tests verifying positional resolution is preserved across LLM fallback."""

    @pytest.mark.asyncio
    async def test_positional_preserved_when_llm_called(self, monkeypatch):
        """Positional resolution from structural is preserved even when LLM overrides."""

        def fake_structural(*args, **kwargs):
            return {
                "turn_type": "continuation",
                "preserve_context": True,
                "preserve_shown": True,
                "positional_resolved": True,  # Structural resolved "the second one"
                "target_company_id": "company_2",
                "target_company_name": "Adyen",
                "signals": {
                    "state_diff": {"is_additive": False, "added_fields": set(), "is_replacement": False, "core_changed": set()},
                    "reference_analysis": {"has_positional": True},
                    "positional_resolution": {"resolved": True, "index": 1},
                },
            }

        async def fake_llm(*args, **kwargs):
            return {
                "turn_type": "new_search",  # LLM might disagree
                "preserve_context": False,
                "preserve_shown": False,
                "llm_fallback_used": True,
                # Note: LLM doesn't return positional info
            }

        # Force ambiguity to trigger LLM
        monkeypatch.setattr(turn_classification, "classify_turn_structural", fake_structural)
        monkeypatch.setattr(turn_classification, "llm_classify_turn", fake_llm)
        monkeypatch.setattr(turn_classification, "is_ambiguous", lambda *a, **k: True)
        monkeypatch.setattr(turn_classification, "USE_TURN_LLM_FALLBACK", True)

        result = await turn_classification.classify_turn_with_fallback(
            message="Tell me more about the second one",
            intent="search_companies",
            extracted_fields={},
            conversation_context={"current_search": {"industry": "fintech"}},
            pending_clarifications=[],
            shown_companies=[
                {"id": "company_1", "name": "Stripe"},
                {"id": "company_2", "name": "Adyen"},
            ],
            thread_id="t6",
        )

        # Positional resolution should be preserved from structural
        assert result["positional_resolved"] is True, "Positional should be preserved"
        assert result["target_company_id"] == "company_2", "Target company ID should be preserved"
        assert result["target_company_name"] == "Adyen", "Target company name should be preserved"

    @pytest.mark.asyncio
    async def test_positional_not_added_when_not_present(self, monkeypatch):
        """No positional resolution → don't add fake positional data."""

        def fake_structural(*args, **kwargs):
            return {
                "turn_type": "new_search",
                "preserve_context": False,
                "preserve_shown": False,
                "positional_resolved": False,  # No positional
                "signals": {
                    "state_diff": {},
                    "reference_analysis": {},
                },
            }

        async def fake_llm(*args, **kwargs):
            return {
                "turn_type": "refinement",
                "preserve_context": True,
                "preserve_shown": True,
                "llm_fallback_used": True,
            }

        monkeypatch.setattr(turn_classification, "classify_turn_structural", fake_structural)
        monkeypatch.setattr(turn_classification, "llm_classify_turn", fake_llm)
        monkeypatch.setattr(turn_classification, "is_ambiguous", lambda *a, **k: True)
        monkeypatch.setattr(turn_classification, "USE_TURN_LLM_FALLBACK", True)

        result = await turn_classification.classify_turn_with_fallback(
            message="maybe filter them a bit more",
            intent="search_companies",
            extracted_fields={},
            conversation_context={"current_search": {"industry": "fintech"}},
            pending_clarifications=[],
            shown_companies=[{"id": "c1"}],
            thread_id="t7",
        )

        # Should not have positional data
        assert result.get("positional_resolved") is not True
        assert result.get("target_company_id") is None


class TestSignalsPreserved:
    """Tests verifying signals are preserved in result."""

    @pytest.mark.asyncio
    async def test_signals_preserved_when_llm_called(self, monkeypatch):
        """Signals from structural are preserved in LLM result."""
        original_signals = {
            "state_diff": {"is_additive": False, "added_fields": set()},
            "reference_analysis": {"has_filter_reference": False},
        }

        def fake_structural(*args, **kwargs):
            return {
                "turn_type": "new_search",
                "preserve_context": False,
                "preserve_shown": False,
                "signals": original_signals,
            }

        async def fake_llm(*args, **kwargs):
            return {
                "turn_type": "refinement",
                "preserve_context": True,
                "preserve_shown": True,
                "llm_fallback_used": True,
            }

        monkeypatch.setattr(turn_classification, "classify_turn_structural", fake_structural)
        monkeypatch.setattr(turn_classification, "llm_classify_turn", fake_llm)
        monkeypatch.setattr(turn_classification, "is_ambiguous", lambda *a, **k: True)
        monkeypatch.setattr(turn_classification, "USE_TURN_LLM_FALLBACK", True)

        result = await turn_classification.classify_turn_with_fallback(
            message="something ambiguous here please",
            intent="search_companies",
            extracted_fields={},
            conversation_context={"current_search": {"industry": "fintech"}},
            pending_clarifications=[],
            shown_companies=[{"id": "c1"}],
            thread_id="t8",
        )

        assert "signals" in result, "Signals should be in result"
        assert result["signals"] == original_signals, "Original signals should be preserved"


class TestLLMUsageRateRegression:
    """Regression test to ensure LLM is not called too often."""

    @pytest.mark.asyncio
    async def test_llm_not_called_for_common_patterns(self, monkeypatch):
        """Simulate sequence of common patterns → LLM should never be called."""
        llm_calls = 0

        def fake_structural(message, intent, extracted_fields, conversation_context,
                           pending_clarifications, shown_companies, thread_id):
            # Simulate realistic structural classification
            msg_lower = message.lower()

            # Detect patterns that structural would catch
            if "which ones" in msg_lower or "those in" in msg_lower:
                ref = {"has_filter_reference": True}
            elif "out of these" in msg_lower:
                ref = {"has_subset_reference": True}
            elif "show me more" in msg_lower:
                ref = {"has_continuation_reference": True}
            elif "only" in msg_lower or "just" in msg_lower:
                ref = {"qualifier_matches": ["only"]}
            else:
                ref = {}

            return {
                "turn_type": "refinement",
                "preserve_context": True,
                "preserve_shown": True,
                "signals": {
                    "state_diff": {"is_additive": True, "added_fields": {"location"}, "is_replacement": False, "core_changed": set()},
                    "reference_analysis": {
                        "has_filter_reference": ref.get("has_filter_reference", False),
                        "has_subset_reference": ref.get("has_subset_reference", False),
                        "has_continuation_reference": ref.get("has_continuation_reference", False),
                        "has_exclusion": False,
                        "has_preference": False,
                        "has_positional": False,
                        "qualifier_matches": ref.get("qualifier_matches", []),
                    },
                },
            }

        async def fake_llm(*args, **kwargs):
            nonlocal llm_calls
            llm_calls += 1
            return {"turn_type": "refinement", "llm_fallback_used": True}

        monkeypatch.setattr(turn_classification, "classify_turn_structural", fake_structural)
        monkeypatch.setattr(turn_classification, "llm_classify_turn", fake_llm)
        monkeypatch.setattr(turn_classification, "USE_TURN_LLM_FALLBACK", True)

        # Common patterns that should NOT trigger LLM
        common_messages = [
            "which ones are in Amsterdam?",
            "those in Berlin",
            "out of these, which are startups?",
            "show me more",
            "only remote ones",
            "just startups please",
            "the ones with Python",
            "filter to Germany",
        ]

        for msg in common_messages:
            await turn_classification.classify_turn_with_fallback(
                message=msg,
                intent="search_companies",
                extracted_fields={"location": "Amsterdam"},
                conversation_context={"current_search": {"industry": "fintech"}},
                pending_clarifications=[],
                shown_companies=[{"id": "c1"}],
                thread_id="regression_test",
            )

        assert llm_calls == 0, f"LLM should not be called for common patterns, but was called {llm_calls} times"
