"""
Regression test for _generate_match_reasons None handling.

Invariants:
- Function must not throw when company fields are None
- Function must not trigger fallback due to TypeError on None slicing
"""

import pytest
from unittest.mock import patch, AsyncMock


@pytest.mark.asyncio
async def test_generate_match_reasons_handles_none_tech_stack():
    """
    Regression test: tech_stack=None must not cause TypeError.

    Bug: company.get("tech_stack", [])[:8] raises TypeError when
    tech_stack key exists but value is None (.get returns None, not default).

    Fix: (company.get("tech_stack") or [])[:8]
    """
    from domains.response.enrichment import _generate_match_reasons

    company = {
        "name": "TestCorp",
        "description": "A test company",
        "industry": "Technology",
        "tech_stack": None,  # Key exists but value is None - the bug trigger
        "required_skills": None,  # Also test other potential None fields
    }
    user_context = {
        "profile": {"profession": "Engineer"},
        "extracted_fields": {},
        "current_message": "test query",
    }

    mock_reasons = ["Great culture fit", "Strong tech alignment"]

    with patch(
        "domains.response.enrichment._generate_llm_match_reasons",
        new_callable=AsyncMock,
        return_value=mock_reasons
    ) as mock_llm:
        result = await _generate_match_reasons(company, user_context)

        # Invariant 1: LLM function was called (no exception before call)
        mock_llm.assert_called_once()

        # Invariant 2: Returned LLM result, not fallback
        assert result == mock_reasons[:2]
        assert "based on your search criteria" not in str(result)


@pytest.mark.asyncio
async def test_generate_match_reasons_fallback_only_on_llm_failure():
    """Fallback should only trigger when LLM raises exception, not on None fields."""
    from domains.response.enrichment import _generate_match_reasons

    company = {"name": "FailCorp", "tech_stack": None}
    user_context = {"profile": {}, "extracted_fields": {}, "current_message": ""}

    with patch(
        "domains.response.enrichment._generate_llm_match_reasons",
        new_callable=AsyncMock,
        side_effect=RuntimeError("LLM unavailable")
    ) as mock_llm:
        result = await _generate_match_reasons(company, user_context)

        # LLM was attempted (None handling didn't prevent call)
        mock_llm.assert_called_once()

        # Fallback triggered due to LLM error, not None TypeError
        assert len(result) == 1
        assert "FailCorp" in result[0]
        assert "based on your search criteria" in result[0]
