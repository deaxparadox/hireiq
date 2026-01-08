# backend/tests/invariants/test_query_rewrite_invariants.py
"""
Query Rewriting Integration Invariants (QR1-QR4)

QR1: Elliptical query uses SearchContext
QR2: Rewritten query is used for extraction
QR3: query_rewrite_metadata stored in state
QR4: Non-elliptical queries pass through unchanged
"""

import pytest
from typing import Dict, Any

from tests.invariants.conftest import create_initial_state


class TestQR1_SearchContextUsedForRewriting:
    """QR1: Elliptical query must read from SearchContext."""

    def test_rewrite_inherits_location(self):
        """Elliptical query should inherit location from SearchContext."""
        from services.extraction.query_rewrite_service import rewrite_query
        from core.search_context import SearchContext
        
        ctx = SearchContext(
            industry="Artificial Intelligence",
            location="London, UK",
            turn_number=1,
            source="search_companies"
        )
        
        result = rewrite_query("What about fintech?", ctx, "test-qr1")
        
        assert result.is_elliptical
        assert "fintech" in result.rewritten.lower()
        assert "london" in result.rewritten.lower()

    def test_rewrite_inherits_industry_on_location_switch(self):
        """Location switch should inherit industry from SearchContext."""
        from services.extraction.query_rewrite_service import rewrite_query
        from core.search_context import SearchContext
        
        ctx = SearchContext(
            industry="Financial Technology",
            location="London, UK",
            turn_number=1,
            source="search_companies"
        )
        
        result = rewrite_query("In Berlin", ctx, "test-qr1-loc")
        
        assert result.is_elliptical
        # Should have both new location and inherited industry
        rewritten_lower = result.rewritten.lower()
        assert "berlin" in rewritten_lower
        # Industry should be inherited
        assert "financial" in rewritten_lower or "fintech" in rewritten_lower

    def test_rewrite_empty_context_passthrough(self):
        """Empty SearchContext should result in passthrough."""
        from services.extraction.query_rewrite_service import rewrite_query
        from core.search_context import SearchContext
        
        ctx = SearchContext()  # Empty
        
        result = rewrite_query("What about fintech?", ctx, "test-qr1-empty")
        
        # Without context, can't fully rewrite
        # May or may not be marked elliptical, but shouldn't crash
        assert result.rewritten is not None


class TestQR2_RewrittenQueryUsedForExtraction:
    """QR2: Extraction must process the rewritten query, not original."""

    @pytest.mark.asyncio
    async def test_extraction_receives_rewritten_query(self):
        """Extraction should find entities from rewritten query."""
        from graph.workflow.nodes.extract_and_normalize import extract_and_normalize_node
        
        state = create_initial_state("test-qr2")
        
        # Turn 1: Establish context
        state["current_message"] = "Show me AI companies in London"
        state["turn_count"] = 1
        state = await extract_and_normalize_node(state)
        
        # Verify turn 1 extracted correctly
        assert "AI" in str(state["extracted_fields"].get("target_industry", ""))
        
        # Turn 2: Elliptical query
        state["current_message"] = "What about fintech?"
        state["turn_count"] = 2
        state = await extract_and_normalize_node(state)
        
        # Extraction should find "fintech" (from rewritten query)
        extracted = state["extracted_fields"]
        extracted_industry = str(extracted.get("target_industry", "")).lower()
        
        assert "fintech" in extracted_industry or "financial" in extracted_industry

    @pytest.mark.asyncio
    async def test_location_inherited_in_extraction(self):
        """Extraction should see location from rewritten query."""
        from graph.workflow.nodes.extract_and_normalize import extract_and_normalize_node
        
        state = create_initial_state("test-qr2-loc")
        
        # Turn 1
        state["current_message"] = "Show me AI companies in London"
        state["turn_count"] = 1
        state = await extract_and_normalize_node(state)
        
        # Turn 2: Just industry switch
        state["current_message"] = "What about fintech?"
        state["turn_count"] = 2
        state = await extract_and_normalize_node(state)
        
        # Location should be preserved (rewritten query includes it)
        normalized = state["normalized_fields"]
        location = str(normalized.get("location", ""))
        
        assert "London" in location


class TestQR3_MetadataStoredInState:
    """QR3: query_rewrite_metadata stored in state."""

    @pytest.mark.asyncio
    async def test_metadata_present_after_extraction(self):
        """query_rewrite_metadata should be present in state."""
        from graph.workflow.nodes.extract_and_normalize import extract_and_normalize_node
        
        state = create_initial_state("test-qr3")
        state["current_message"] = "Show me AI companies"
        state["turn_count"] = 1
        
        result = await extract_and_normalize_node(state)
        
        assert "query_rewrite_metadata" in result
        
        qr = result["query_rewrite_metadata"]
        assert "original" in qr
        assert "rewritten" in qr
        assert "is_elliptical" in qr
        assert "ellipsis_type" in qr

    @pytest.mark.asyncio
    async def test_metadata_has_switched_field_on_switch(self):
        """switched_field should be set when field is switched."""
        from graph.workflow.nodes.extract_and_normalize import extract_and_normalize_node
        
        state = create_initial_state("test-qr3-switch")
        
        # Turn 1
        state["current_message"] = "Show me AI companies in London"
        state["turn_count"] = 1
        state = await extract_and_normalize_node(state)
        
        # Turn 2: Industry switch
        state["current_message"] = "What about fintech?"
        state["turn_count"] = 2
        state = await extract_and_normalize_node(state)
        
        qr = state["query_rewrite_metadata"]
        
        assert qr["is_elliptical"] == True
        assert qr["switched_field"] == "industry"
        assert qr["switched_value"] is not None

    @pytest.mark.asyncio
    async def test_metadata_has_confidence(self):
        """Metadata should include confidence score."""
        from graph.workflow.nodes.extract_and_normalize import extract_and_normalize_node
        
        state = create_initial_state("test-qr3-conf")
        state["current_message"] = "Show me AI companies"
        state["turn_count"] = 1
        
        result = await extract_and_normalize_node(state)
        
        qr = result["query_rewrite_metadata"]
        assert "confidence" in qr
        assert isinstance(qr["confidence"], (int, float))


class TestQR4_NonEllipticalPassthrough:
    """QR4: Non-elliptical queries should not be rewritten."""

    def test_complete_query_not_rewritten(self):
        """Complete query should pass through unchanged."""
        from services.extraction.query_rewrite_service import rewrite_query
        from core.search_context import SearchContext
        
        ctx = SearchContext(
            industry="AI",
            location="London"
        )
        
        message = "Show me healthcare companies in Berlin"
        result = rewrite_query(message, ctx, "test-qr4")
        
        assert result.is_elliptical == False
        assert result.rewritten == message

    def test_new_search_not_rewritten(self):
        """New search with all fields should not be rewritten."""
        from services.extraction.query_rewrite_service import rewrite_query
        from core.search_context import SearchContext
        
        # Empty context (new conversation)
        ctx = SearchContext()
        
        message = "Show me AI companies in London"
        result = rewrite_query(message, ctx, "test-qr4-new")
        
        assert result.is_elliptical == False
        assert result.rewritten == message

    @pytest.mark.asyncio
    async def test_metadata_reflects_no_rewrite(self):
        """Non-elliptical query should have is_elliptical=False."""
        from graph.workflow.nodes.extract_and_normalize import extract_and_normalize_node
        
        state = create_initial_state("test-qr4-meta")
        state["current_message"] = "Show me AI companies in London"
        state["turn_count"] = 1
        
        result = await extract_and_normalize_node(state)
        
        qr = result["query_rewrite_metadata"]
        
        assert qr["is_elliptical"] == False
        assert qr["original"] == qr["rewritten"]
        assert qr["switched_field"] is None

    def test_greeting_not_rewritten(self):
        """Greeting should not be rewritten."""
        from services.extraction.query_rewrite_service import rewrite_query
        from core.search_context import SearchContext
        
        ctx = SearchContext(industry="AI", location="London")
        
        result = rewrite_query("Hello!", ctx, "test-qr4-greet")
        
        assert result.is_elliptical == False
        assert result.rewritten == "Hello!"
