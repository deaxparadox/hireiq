"""
Integration tests for turn classification through extraction node.

Tests verify:
- _update_state_with_results is async and properly awaited
- classify_turn_with_fallback is called correctly
- state gets turn_classification set properly
- Turn classification flows correctly to downstream nodes
"""

import pytest
from graph.components import turn_utils


class TestExtractionTurnClassificationIntegration:
    """Integration tests for extraction → turn classification flow."""

    @pytest.mark.asyncio
    async def test_update_state_with_results_is_async(self):
        """Verify _update_state_with_results is async function."""
        from graph.components.extraction import _update_state_with_results
        import asyncio

        assert asyncio.iscoroutinefunction(_update_state_with_results), \
            "_update_state_with_results should be an async function"

    @pytest.mark.asyncio
    async def test_extraction_calls_classify_turn_with_fallback(self, monkeypatch):
        """Verify extraction calls classify_turn_with_fallback (not old sync version)."""
        calls = {"classify": 0}

        async def fake_classify(message, intent, extracted_fields, conversation_context,
                               pending_clarifications, shown_companies, thread_id):
            calls["classify"] += 1
            return {
                "turn_type": "refinement",
                "preserve_context": True,
                "preserve_shown": True,
                "llm_fallback_used": False,
                "reasoning": "Test classification",
            }

        monkeypatch.setattr(turn_utils, "classify_turn_with_fallback", fake_classify)

        # Import after monkeypatch
        from graph.components.extraction import _update_state_with_results

        # Create minimal state
        state = {
            "extracted_fields": {},
            "extraction_metadata": {},
            "pending_clarifications": [],
        }

        results = {
            "success": True,
            "intent": "search_companies",
            "confidence": 0.9,
            "confidence_level": "high",
            "reasoning": "Test",
            "gemini_calls": 1,
            "processing_time": 0.5,
            "fallback_used": False,
            "validation_errors": [],
            "extracted_fields": {"target_industry": "fintech"},
        }

        await _update_state_with_results(
            state=state,
            results=results,
            thread_id="test_thread",
            message="Show me fintech companies",
            conversation_context={"current_search": {}, "shown_companies": []},
        )

        assert calls["classify"] == 1, "classify_turn_with_fallback should be called once"

    @pytest.mark.asyncio
    async def test_turn_classification_written_to_state(self, monkeypatch):
        """Verify turn_classification is written to extraction_metadata."""

        expected_classification = {
            "turn_type": "refinement",
            "preserve_context": True,
            "preserve_shown": True,
            "llm_fallback_used": False,
            "reasoning": "Filter reference detected",
        }

        async def fake_classify(*args, **kwargs):
            return expected_classification

        monkeypatch.setattr(turn_utils, "classify_turn_with_fallback", fake_classify)

        from graph.components.extraction import _update_state_with_results

        state = {
            "extracted_fields": {},
            "extraction_metadata": {},
            "pending_clarifications": [],
        }

        results = {
            "success": True,
            "intent": "search_companies",
            "confidence": 0.9,
            "confidence_level": "high",
            "reasoning": "Test",
            "gemini_calls": 1,
            "processing_time": 0.5,
            "fallback_used": False,
            "validation_errors": [],
            "extracted_fields": {"location": "Amsterdam"},
        }

        await _update_state_with_results(
            state=state,
            results=results,
            thread_id="test_thread",
            message="which ones are in Amsterdam?",
            conversation_context={"current_search": {"industry": "fintech"}, "shown_companies": []},
        )

        assert "turn_classification" in state["extraction_metadata"], \
            "turn_classification should be in extraction_metadata"
        assert state["extraction_metadata"]["turn_classification"] == expected_classification

    @pytest.mark.asyncio
    async def test_turn_classification_with_llm_fallback_flag(self, monkeypatch):
        """Verify llm_fallback_used flag is properly propagated."""

        async def fake_classify(*args, **kwargs):
            return {
                "turn_type": "refinement",
                "preserve_context": True,
                "preserve_shown": True,
                "llm_fallback_used": True,  # LLM was used
                "ambiguous": True,
                "reasoning": "LLM classified as refinement",
            }

        monkeypatch.setattr(turn_utils, "classify_turn_with_fallback", fake_classify)

        from graph.components.extraction import _update_state_with_results

        state = {
            "extracted_fields": {},
            "extraction_metadata": {},
            "pending_clarifications": [],
        }

        results = {
            "success": True,
            "intent": "search_companies",
            "confidence": 0.9,
            "confidence_level": "high",
            "reasoning": "Test",
            "gemini_calls": 1,
            "processing_time": 0.5,
            "fallback_used": False,
            "validation_errors": [],
            "extracted_fields": {},
        }

        await _update_state_with_results(
            state=state,
            results=results,
            thread_id="test_thread",
            message="maybe filter them a bit more",
            conversation_context={"current_search": {"industry": "fintech"}, "shown_companies": [{"id": "c1"}]},
        )

        turn_class = state["extraction_metadata"]["turn_classification"]
        assert turn_class["llm_fallback_used"] is True
        assert turn_class["ambiguous"] is True

    @pytest.mark.asyncio
    async def test_no_classification_without_message(self, monkeypatch):
        """Verify turn_classification is NOT set when message is empty."""
        calls = {"classify": 0}

        async def fake_classify(*args, **kwargs):
            calls["classify"] += 1
            return {"turn_type": "refinement"}

        monkeypatch.setattr(turn_utils, "classify_turn_with_fallback", fake_classify)

        from graph.components.extraction import _update_state_with_results

        state = {
            "extracted_fields": {},
            "extraction_metadata": {},
            "pending_clarifications": [],
        }

        results = {
            "success": True,
            "intent": "empty_message",
            "confidence": 0.0,
            "confidence_level": "low",
            "reasoning": "Empty",
            "gemini_calls": 0,
            "processing_time": 0.0,
            "fallback_used": False,
            "validation_errors": [],
            "extracted_fields": {},
        }

        await _update_state_with_results(
            state=state,
            results=results,
            thread_id="test_thread",
            message="",  # Empty message
            conversation_context={"current_search": {}},
        )

        assert calls["classify"] == 0, "classify should not be called for empty message"
        assert "turn_classification" not in state["extraction_metadata"]

    @pytest.mark.asyncio
    async def test_no_classification_without_context(self, monkeypatch):
        """Verify turn_classification is NOT set when conversation_context is None."""
        calls = {"classify": 0}

        async def fake_classify(*args, **kwargs):
            calls["classify"] += 1
            return {"turn_type": "refinement"}

        monkeypatch.setattr(turn_utils, "classify_turn_with_fallback", fake_classify)

        from graph.components.extraction import _update_state_with_results

        state = {
            "extracted_fields": {},
            "extraction_metadata": {},
            "pending_clarifications": [],
        }

        results = {
            "success": True,
            "intent": "search_companies",
            "confidence": 0.9,
            "confidence_level": "high",
            "reasoning": "Test",
            "gemini_calls": 1,
            "processing_time": 0.5,
            "fallback_used": False,
            "validation_errors": [],
            "extracted_fields": {"target_industry": "fintech"},
        }

        await _update_state_with_results(
            state=state,
            results=results,
            thread_id="test_thread",
            message="Show me fintech companies",
            conversation_context=None,  # No context
        )

        assert calls["classify"] == 0, "classify should not be called without context"


class TestTurnClassificationDownstreamUsage:
    """Tests verifying turn_classification is usable by downstream nodes."""

    @pytest.mark.asyncio
    async def test_context_memory_can_read_turn_classification(self, monkeypatch):
        """Verify context_memory helper functions work with turn_classification."""
        from graph.components.turn_utils import (
            should_preserve_context,
            should_preserve_shown_companies,
            is_refinement_turn,
            is_new_search_turn,
        )

        # Refinement classification
        refinement_class = {
            "turn_type": "refinement",
            "preserve_context": True,
            "preserve_shown": True,
        }

        assert should_preserve_context(refinement_class) is True
        assert should_preserve_shown_companies(refinement_class) is True
        assert is_refinement_turn(refinement_class) is True
        assert is_new_search_turn(refinement_class) is False

        # New search classification
        new_search_class = {
            "turn_type": "new_search",
            "preserve_context": False,
            "preserve_shown": False,
        }

        assert should_preserve_context(new_search_class) is False
        assert should_preserve_shown_companies(new_search_class) is False
        assert is_refinement_turn(new_search_class) is False
        assert is_new_search_turn(new_search_class) is True

    @pytest.mark.asyncio
    async def test_positional_resolution_accessible_downstream(self, monkeypatch):
        """Verify positional resolution data is accessible in turn_classification."""

        async def fake_classify(*args, **kwargs):
            return {
                "turn_type": "continuation",
                "preserve_context": True,
                "preserve_shown": True,
                "positional_resolved": True,
                "target_company_id": "company_123",
                "target_company_name": "Stripe",
                "llm_fallback_used": False,
            }

        monkeypatch.setattr(turn_utils, "classify_turn_with_fallback", fake_classify)

        from graph.components.extraction import _update_state_with_results

        state = {
            "extracted_fields": {},
            "extraction_metadata": {},
            "pending_clarifications": [],
        }

        results = {
            "success": True,
            "intent": "search_companies",
            "confidence": 0.9,
            "confidence_level": "high",
            "reasoning": "Test",
            "gemini_calls": 1,
            "processing_time": 0.5,
            "fallback_used": False,
            "validation_errors": [],
            "extracted_fields": {},
        }

        await _update_state_with_results(
            state=state,
            results=results,
            thread_id="test_thread",
            message="Tell me about the first one",
            conversation_context={
                "current_search": {"industry": "fintech"},
                "shown_companies": [{"id": "company_123", "name": "Stripe"}],
            },
        )

        turn_class = state["extraction_metadata"]["turn_classification"]
        assert turn_class["positional_resolved"] is True
        assert turn_class["target_company_id"] == "company_123"
        assert turn_class["target_company_name"] == "Stripe"


class TestRealClassificationEndToEnd:
    """End-to-end tests using real classify_turn_with_fallback (no mocks)."""

    @pytest.mark.asyncio
    async def test_real_refinement_detection(self, monkeypatch):
        """Real test: 'which ones are in Amsterdam?' should be refinement."""
        # Disable LLM fallback for deterministic test
        monkeypatch.setattr(turn_utils, "USE_TURN_LLM_FALLBACK", False)

        from graph.components.extraction import _update_state_with_results

        state = {
            "extracted_fields": {},
            "extraction_metadata": {},
            "pending_clarifications": [],
        }

        results = {
            "success": True,
            "intent": "search_companies",
            "confidence": 0.9,
            "confidence_level": "high",
            "reasoning": "Location filter",
            "gemini_calls": 1,
            "processing_time": 0.5,
            "fallback_used": False,
            "validation_errors": [],
            "extracted_fields": {"location": "Amsterdam"},
        }

        await _update_state_with_results(
            state=state,
            results=results,
            thread_id="test_real",
            message="which ones are in Amsterdam?",
            conversation_context={
                "current_search": {"industry": "fintech"},
                "shown_companies": [{"id": "c1", "name": "Stripe"}],
            },
        )

        turn_class = state["extraction_metadata"]["turn_classification"]
        assert turn_class["turn_type"] == "refinement", \
            "'which ones' should trigger refinement"
        assert turn_class["preserve_context"] is True
        assert turn_class["preserve_shown"] is True

    @pytest.mark.asyncio
    async def test_real_new_search_detection(self, monkeypatch):
        """Real test: changing industry should be new_search."""
        monkeypatch.setattr(turn_utils, "USE_TURN_LLM_FALLBACK", False)

        from graph.components.extraction import _update_state_with_results

        state = {
            "extracted_fields": {},
            "extraction_metadata": {},
            "pending_clarifications": [],
        }

        results = {
            "success": True,
            "intent": "search_companies",
            "confidence": 0.9,
            "confidence_level": "high",
            "reasoning": "Industry search",
            "gemini_calls": 1,
            "processing_time": 0.5,
            "fallback_used": False,
            "validation_errors": [],
            "extracted_fields": {"target_industry": "healthcare"},  # Different industry
        }

        await _update_state_with_results(
            state=state,
            results=results,
            thread_id="test_real",
            message="Show me healthcare companies instead",
            conversation_context={
                "current_search": {"industry": "fintech"},  # Was fintech
                "shown_companies": [{"id": "c1", "name": "Stripe"}],
            },
        )

        turn_class = state["extraction_metadata"]["turn_classification"]
        assert turn_class["turn_type"] == "new_search", \
            "Changing industry should trigger new_search"
        assert turn_class["preserve_context"] is False

    @pytest.mark.asyncio
    async def test_real_positional_resolution(self, monkeypatch):
        """Real test: 'the second one' should resolve to company index 1."""
        monkeypatch.setattr(turn_utils, "USE_TURN_LLM_FALLBACK", False)

        from graph.components.extraction import _update_state_with_results

        state = {
            "extracted_fields": {},
            "extraction_metadata": {},
            "pending_clarifications": [],
        }

        results = {
            "success": True,
            "intent": "search_companies",
            "confidence": 0.9,
            "confidence_level": "high",
            "reasoning": "Reference",
            "gemini_calls": 1,
            "processing_time": 0.5,
            "fallback_used": False,
            "validation_errors": [],
            "extracted_fields": {},
        }

        await _update_state_with_results(
            state=state,
            results=results,
            thread_id="test_real",
            message="Tell me more about the second one",
            conversation_context={
                "current_search": {"industry": "fintech"},
                "shown_companies": [
                    {"id": "c1", "name": "Stripe"},
                    {"id": "c2", "name": "Adyen"},
                    {"id": "c3", "name": "Mollie"},
                ],
            },
        )

        turn_class = state["extraction_metadata"]["turn_classification"]
        assert turn_class.get("positional_resolved") is True, \
            "'the second one' should resolve positionally"
        assert turn_class.get("target_company_id") == "c2", \
            "Should resolve to second company (index 1)"
        assert turn_class.get("target_company_name") == "Adyen"
