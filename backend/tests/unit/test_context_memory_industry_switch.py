"""
Tests for context_memory industry-switch bug fixes.

Bug 1: should_merge=True (refinement) + different industry → override to new_search
Bug 2: force_fresh_search=True → no sticky industry fallback
"""

import pytest
from unittest.mock import patch
from copy import deepcopy

from graph.components.context_memory.context_memory import _manage_search_context
from core.search_context import get_search_context, set_search_context, SearchContext


def _make_state(
    current_search=None,
    sticky_industry=None,
    sticky_location=None,
    turn_classification=None,
    intent="search_companies",
):
    """Build a minimal state + inputs pair for _manage_search_context."""
    context = {
        "turn_count": 2,
        "search_history": [],
        "context_warnings": [],
        "shown_companies": [],
        "shown_company_names": [],
    }
    if current_search:
        context["current_search"] = current_search

    state = {
        "conversation_context": context,
        "extraction_metadata": {
            "turn_classification": turn_classification or {},
        },
        "active_context": {
            "sticky_context": {
                "industry": sticky_industry,
                "location": sticky_location,
            },
        },
    }

    # Write current_search into canonical SearchContext location too
    if current_search:
        sc = SearchContext(
            industry=current_search.get("industry"),
            location=current_search.get("location"),
            role=current_search.get("role"),
            turn_number=1,
            source="test",
        )
        set_search_context(state, sc)

    return state, context


def _make_inputs(
    intent="search_companies",
    extracted_industry=None,
    extracted_location=None,
    normalized_industry=None,
    normalized_location=None,
):
    return {
        "intent": intent,
        "extracted_fields": {
            "target_industry": extracted_industry,
            "location": extracted_location,
        },
        "normalized_fields": {
            "target_industry": normalized_industry or extracted_industry,
            "location": normalized_location or extracted_location,
        },
        "search_performed": False,
        "search_results": [],
        "current_message": f"show me {extracted_industry or 'companies'}",
        "timestamp": "2026-04-19T00:00:00Z",
    }


# ── Turn 1: Initial search ────────────────────────────────────────

class TestTurn1InitialSearch:
    @pytest.mark.asyncio
    async def test_initial_search_sets_industry(self):
        """Turn 1: 'software engineer roles in NL' → industry=Software Engineering"""
        state, context = _make_state(
            current_search=None,
            intent="search_companies",
            turn_classification={"turn_type": "new_search", "preserve_context": False},
        )
        inputs = _make_inputs(
            intent="search_companies",
            extracted_industry="Software Engineering",
            extracted_location="Netherlands",
        )

        result = await _manage_search_context(context, inputs, "t1", state)

        sc = get_search_context(state)
        assert sc.industry == "Software Engineering"
        assert sc.location == "Netherlands"


# ── Turn 2: Industry switch (the core bug) ─────────────────────────

class TestTurn2IndustrySwitchOverridesMerge:
    @pytest.mark.asyncio
    async def test_refinement_with_industry_change_becomes_new_search(self):
        """Turn 2: 'staffing companies in NL' classified as refinement, but industry
        changed from Software Engineering → Staffing. Must NOT merge. Must set
        force_fresh_search=True."""
        state, context = _make_state(
            current_search={"industry": "Software Engineering", "location": "Netherlands"},
            sticky_industry="Software Engineering",
            sticky_location="Netherlands",
            intent="search_companies",
            turn_classification={"turn_type": "refinement", "preserve_context": True},
        )
        inputs = _make_inputs(
            intent="search_companies",
            extracted_industry="Staffing",
            extracted_location="Netherlands",
            normalized_industry="Administrative & Support Services",
        )

        result = await _manage_search_context(context, inputs, "t2", state)

        sc = get_search_context(state)
        # Industry must be the NEW one, not old
        assert sc.industry in ("Administrative & Support Services", "Staffing"), \
            f"Expected staffing industry, got '{sc.industry}'"
        assert sc.industry != "Software Engineering", \
            "Old industry leaked through merge"
        # Location should persist (same in both turns)
        assert sc.location == "Netherlands"
        # Must be flagged as fresh search
        assert result.get("force_fresh_search") is True
        # Shown companies must be reset
        assert result.get("shown_companies") == []

    @pytest.mark.asyncio
    async def test_continuation_with_industry_change_becomes_new_search(self):
        """Same scenario but turn_type=continuation. Industry change must still
        override the merge."""
        state, context = _make_state(
            current_search={"industry": "Software Engineering", "location": "Netherlands"},
            sticky_industry="Software Engineering",
            sticky_location="Netherlands",
            intent="search_companies",
            turn_classification={"turn_type": "continuation", "preserve_context": True},
        )
        inputs = _make_inputs(
            intent="search_companies",
            extracted_industry="Healthcare",
            extracted_location="Netherlands",
        )

        result = await _manage_search_context(context, inputs, "t2b", state)

        sc = get_search_context(state)
        assert sc.industry == "Healthcare"
        assert result.get("force_fresh_search") is True


# ── Turn 3: Show me more (continuation keeps new context) ──────────

class TestTurn3ContinuationKeepsNewIndustry:
    @pytest.mark.asyncio
    async def test_show_me_more_preserves_staffing(self):
        """Turn 3: 'show me more' after switching to staffing. Must keep staffing,
        NOT revert to Software Engineering."""
        state, context = _make_state(
            current_search={"industry": "Staffing", "location": "Netherlands"},
            sticky_industry="Staffing",
            sticky_location="Netherlands",
            intent="get_more_results",
        )
        inputs = _make_inputs(intent="get_more_results")

        result = await _manage_search_context(context, inputs, "t3", state)

        sc = get_search_context(state)
        assert sc.industry == "Staffing"
        assert sc.location == "Netherlands"


# ── Turn 4: Another industry switch ────────────────────────────────

class TestTurn4AnotherIndustrySwitch:
    @pytest.mark.asyncio
    async def test_staffing_to_healthcare(self):
        """Turn 4: 'what about healthcare?' Must switch from Staffing to Healthcare."""
        state, context = _make_state(
            current_search={"industry": "Staffing", "location": "Netherlands"},
            sticky_industry="Staffing",
            sticky_location="Netherlands",
            intent="search_companies",
            turn_classification={"turn_type": "new_search", "preserve_context": False},
        )
        inputs = _make_inputs(
            intent="search_companies",
            extracted_industry="Healthcare",
            extracted_location="Netherlands",
        )

        result = await _manage_search_context(context, inputs, "t4", state)

        sc = get_search_context(state)
        assert sc.industry == "Healthcare"
        assert sc.location == "Netherlands"
        assert result.get("force_fresh_search") is True


# ── Bug 2: Sticky industry suppression ─────────────────────────────

class TestStickyIndustryNotUsedOnFreshSearch:
    @pytest.mark.asyncio
    async def test_no_sticky_industry_when_force_fresh(self):
        """When extraction produces no industry but force_fresh_search=True,
        industry must be None — NOT the old sticky value."""
        state, context = _make_state(
            current_search={"industry": "Software Engineering", "location": "Netherlands"},
            sticky_industry="Software Engineering",
            sticky_location="Netherlands",
            intent="search_companies",
            turn_classification={"turn_type": "new_search", "preserve_context": False},
        )
        # Extraction has location but NOT industry
        inputs = _make_inputs(
            intent="search_companies",
            extracted_industry=None,
            extracted_location="Germany",
        )

        result = await _manage_search_context(context, inputs, "t_sticky", state)

        sc = get_search_context(state)
        # Location changed → force_fresh_search=True → industry must NOT inherit sticky
        assert sc.industry is None, \
            f"Sticky industry leaked: got '{sc.industry}', expected None"
        assert sc.location == "Germany"
        assert result.get("force_fresh_search") is True

    @pytest.mark.asyncio
    async def test_sticky_industry_kept_when_no_context_change(self):
        """When there's no context change (same location), sticky industry
        should still be used as fallback."""
        state, context = _make_state(
            current_search={"industry": "Software Engineering", "location": "Netherlands"},
            sticky_industry="Software Engineering",
            sticky_location="Netherlands",
            intent="search_companies",
            turn_classification={"turn_type": "new_search", "preserve_context": False},
        )
        # Same location, no industry in extraction
        inputs = _make_inputs(
            intent="search_companies",
            extracted_industry=None,
            extracted_location="Netherlands",
        )

        result = await _manage_search_context(context, inputs, "t_sticky2", state)

        sc = get_search_context(state)
        # No context change → force_fresh_search=False → sticky industry preserved
        assert sc.industry == "Software Engineering"
        assert result.get("force_fresh_search") is False


# ── Edge case: same industry refinement still merges ───────────────

class TestSameIndustryRefinementStillMerges:
    @pytest.mark.asyncio
    async def test_refinement_same_industry_merges(self):
        """'only startups' after 'fintech companies' — same industry, should merge."""
        state, context = _make_state(
            current_search={"industry": "Financial Technology", "location": "Netherlands"},
            sticky_industry="Financial Technology",
            sticky_location="Netherlands",
            intent="search_companies",
            turn_classification={"turn_type": "refinement", "preserve_context": True},
        )
        inputs = _make_inputs(
            intent="search_companies",
            extracted_industry="Financial Technology",
            extracted_location="Netherlands",
        )
        inputs["extracted_fields"]["target_company_type"] = "startup"

        result = await _manage_search_context(context, inputs, "t_same", state)

        sc = get_search_context(state)
        assert sc.industry == "Financial Technology"
        # force_fresh_search should be False (merge, not new search)
        assert result.get("force_fresh_search") is False
