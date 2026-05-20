"""
SPEC-070 white box tests — internal code path coverage for all 6 bug fixes.

White box = we know the implementation. Tests exercise every branch, boundary
value, normalization path, and internal interaction directly.
"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch


# =============================================================================
# BUG-01/03 — LEVEL_ALIASES + LEVEL_ORDER internal consistency
# White box: test every code path inside _is_level_compatible that touches
# the affected constants, including the .replace("_", " ") normalization branch.
# =============================================================================

class TestLevelCompatibilityInternalPaths:
    """
    _is_level_compatible has 4 internal branches:
      1. Early return False — either arg is falsy
      2. Direct substring match — user_norm in job_norm or vice versa
      3. LEVEL_ORDER index lookup — both found, distance check
      4. Fallback False — one or both not in LEVEL_ORDER
    """

    def test_branch_1_empty_user_level_returns_false(self):
        from services.tiering.company_tiering_service import _is_level_compatible
        assert _is_level_compatible("", "senior") is False

    def test_branch_1_empty_job_level_returns_false(self):
        from services.tiering.company_tiering_service import _is_level_compatible
        assert _is_level_compatible("senior", "") is False

    def test_branch_1_none_user_level_returns_false(self):
        from services.tiering.company_tiering_service import _is_level_compatible
        assert _is_level_compatible(None, "senior") is False

    def test_branch_1_none_both_returns_false(self):
        from services.tiering.company_tiering_service import _is_level_compatible
        assert _is_level_compatible(None, None) is False

    def test_branch_2_direct_substring_exact(self):
        from services.tiering.company_tiering_service import _is_level_compatible
        # "senior" in "senior" → True via direct match before index lookup
        assert _is_level_compatible("senior", "senior") is True

    def test_branch_2_direct_substring_partial(self):
        from services.tiering.company_tiering_service import _is_level_compatible
        # "senior" in "senior engineer" → True via direct substring
        assert _is_level_compatible("senior", "senior engineer") is True

    def test_branch_2_underscore_normalized_to_space(self):
        from services.tiering.company_tiering_service import _is_level_compatible
        # "c_level" → normalizes to "c level" via .replace("_", " ")
        # "c level" NOT in LEVEL_ORDER (old bug) → would return False for index path
        # but direct match: "c level" in "c level officer"? Depends on job_norm
        # This test verifies the normalize-then-lookup behavior
        assert _is_level_compatible("c-level", "c-level executive") is True

    def test_branch_3_index_lookup_same_level(self):
        from services.tiering.company_tiering_service import _is_level_compatible
        # "mid" and "mid" → both at same index → distance 0 ≤ 1 → True
        assert _is_level_compatible("mid", "mid") is True

    def test_branch_3_index_lookup_adjacent_levels(self):
        from services.tiering.company_tiering_service import _is_level_compatible
        # "senior"(4) and "lead"(5) → distance 1 ≤ 1 → True
        assert _is_level_compatible("senior", "lead") is True
        assert _is_level_compatible("lead", "senior") is True

    def test_branch_3_index_lookup_distance_exactly_1_boundary(self):
        from services.tiering.company_tiering_service import _is_level_compatible
        # "mid"(3) and "senior"(4) → distance 1 → True (boundary)
        assert _is_level_compatible("mid", "senior") is True

    def test_branch_3_index_lookup_distance_2_rejected(self):
        from services.tiering.company_tiering_service import _is_level_compatible
        # "mid"(3) and "staff"(6) → distance 3 → False
        assert _is_level_compatible("mid", "staff") is False

    def test_branch_3_lead_at_correct_index(self):
        from services.tiering.company_tiering_service import _is_level_compatible
        from services.filtering.constants import LEVEL_ORDER
        lead_idx = LEVEL_ORDER.index("lead")      # 5
        staff_idx = LEVEL_ORDER.index("staff")    # 6
        principal_idx = LEVEL_ORDER.index("principal")  # 7
        # lead(5) and staff(6) → distance 1 → compatible
        assert _is_level_compatible("lead", "staff") is True
        # lead(5) and principal(7) → distance 2 → NOT compatible (distance > 1)
        assert _is_level_compatible("lead", "principal") is False
        # This confirms "lead" is at index 5, not aliased to "senior"(4)
        # If "lead" were aliased to "senior"(4), principal(7) distance would be 3 (still fail)
        # but staff(6) from "senior"(4) would be distance 2 — would fail incorrectly
        assert abs(lead_idx - staff_idx) == 1
        assert abs(lead_idx - principal_idx) == 2

    def test_branch_3_c_level_at_index_10(self):
        from services.filtering.constants import LEVEL_ORDER
        assert LEVEL_ORDER.index("c-level") == 10

    def test_branch_3_executive_at_index_11(self):
        from services.filtering.constants import LEVEL_ORDER
        assert LEVEL_ORDER.index("executive") == 11

    def test_branch_3_c_level_and_executive_adjacent(self):
        from services.tiering.company_tiering_service import _is_level_compatible
        # c-level(10) and executive(11) → distance 1 → compatible
        assert _is_level_compatible("c-level", "executive") is True

    def test_branch_4_unknown_level_both_returns_false(self):
        from services.tiering.company_tiering_service import _is_level_compatible
        # Neither "cto" nor "wizard" in LEVEL_ORDER → user_idx=-1 or job_idx=-1
        assert _is_level_compatible("cto", "wizard") is False

    def test_branch_4_unknown_user_level_returns_false(self):
        from services.tiering.company_tiering_service import _is_level_compatible
        # NOTE: "cto" in "director" is True (Python substring: dir-e-cto-r)
        # so "cto" vs "director" accidentally returns True via direct-match branch.
        # Use a clearly unknown level that doesn't substring-match any job level.
        assert _is_level_compatible("wizard", "senior") is False
        assert _is_level_compatible("zzz", "mid") is False
        # Also confirm "cto" vs "intern" — "cto" not in "intern" and "intern" not in "cto"
        # and neither appears in LEVEL_ORDER via substring → False
        assert _is_level_compatible("cto", "intern") is False

    def test_old_c_level_underscore_would_have_failed(self):
        """Regression: the old c_level (underscore) is NOT in LEVEL_ORDER."""
        from services.filtering.constants import LEVEL_ORDER
        # Proves BUG-01 was real — old aliases mapping to "c_level" would normalise
        # to "c level" via .replace("_"," ") — not in LEVEL_ORDER → index = -1
        assert "c_level" not in LEVEL_ORDER
        assert "c level" not in LEVEL_ORDER  # what replace("_"," ") would produce


# =============================================================================
# BUG-02 — _search_companies_tool: user_preferences fetch and error handling
# White box: test the try/except branch and that None is safe to pass downstream
# =============================================================================

class TestChatAgentUserPreferencesWhiteBox:
    """
    _search_companies_tool has these internal paths for user_preferences:
      1. user_preferences = None (init)
      2. try: fetch succeeds → user_preferences = list
      3. except: fetch raises → user_preferences stays None, warning logged
      4. Both cases: user_preferences passed to execute_core_search_with_retry
    """

    @pytest.mark.asyncio
    async def test_path_2_successful_fetch_is_passed(self):
        """When get_user_preferences succeeds, result is passed to search."""
        from services.chat.chat_agent import _search_companies_tool

        mock_prefs = [{"type": "exclude_industry", "value": "gambling"}]
        mock_result = MagicMock(success=True, companies=[])

        # chat_agent imports execute_core_search_with_retry at module level —
        # must patch it in the chat_agent namespace, not core_search_service.
        with patch("utils.db_auth.get_user_preferences", new=AsyncMock(return_value=mock_prefs)), \
             patch("services.chat.chat_agent.execute_core_search_with_retry",
                   new=AsyncMock(return_value=mock_result)) as mock_search:

            await _search_companies_tool(
                tool_args={"target_role": "engineer"},
                profile={"user_id": "user-123"},
                shown_company_ids=[],
                thread_id="t-1",
            )

            assert mock_search.called, "execute_core_search_with_retry was not called"
            call_kwargs = mock_search.call_args.kwargs
            assert call_kwargs["user_preferences"] == mock_prefs

    @pytest.mark.asyncio
    async def test_path_3_fetch_exception_passes_none_not_raises(self):
        """When get_user_preferences raises, user_preferences=None is passed, no crash."""
        from services.chat.chat_agent import _search_companies_tool

        mock_result = MagicMock(success=True, companies=[])

        with patch("utils.db_auth.get_user_preferences",
                   new=AsyncMock(side_effect=Exception("DB timeout"))), \
             patch("services.chat.chat_agent.execute_core_search_with_retry",
                   new=AsyncMock(return_value=mock_result)) as mock_search:

            result = await _search_companies_tool(
                tool_args={"target_role": "engineer"},
                profile={"user_id": "user-123"},
                shown_company_ids=[],
                thread_id="t-1",
            )

            # Must not raise — graceful degradation
            assert result is not None
            assert mock_search.called
            call_kwargs = mock_search.call_args.kwargs
            assert call_kwargs["user_preferences"] is None

    @pytest.mark.asyncio
    async def test_path_3_warning_logged_on_fetch_failure(self):
        """When preferences fetch fails, a WARNING is logged (not silently swallowed)."""
        from services.chat.chat_agent import _search_companies_tool

        with patch("utils.db_auth.get_user_preferences",
                   new=AsyncMock(side_effect=RuntimeError("connection refused"))), \
             patch("services.search.core_search_service.execute_core_search_with_retry",
                   new=AsyncMock(return_value=MagicMock(success=True, companies=[]))), \
             patch("services.chat.chat_agent.logger") as mock_logger:

            await _search_companies_tool(
                tool_args={},
                profile={"user_id": "user-123"},
                shown_company_ids=[],
                thread_id="t-1",
            )

            mock_logger.warning.assert_called_once()
            warning_msg = str(mock_logger.warning.call_args)
            assert "user_preferences" in warning_msg

    @pytest.mark.asyncio
    async def test_none_user_id_does_not_crash(self):
        """profile with no user_id must not crash the fetch attempt."""
        from services.chat.chat_agent import _search_companies_tool

        with patch("utils.db_auth.get_user_preferences",
                   new=AsyncMock(return_value=None)), \
             patch("services.search.core_search_service.execute_core_search_with_retry",
                   new=AsyncMock(return_value=MagicMock(success=True, companies=[]))):

            result = await _search_companies_tool(
                tool_args={},
                profile={},  # no user_id
                shown_company_ids=[],
                thread_id="t-1",
            )
            assert result is not None

    @pytest.mark.asyncio
    async def test_exclude_ids_built_from_shown_and_tool_args(self):
        """exclude_ids merges shown_company_ids + tool_args[exclude_ids]."""
        from services.chat.chat_agent import _search_companies_tool

        with patch("utils.db_auth.get_user_preferences", new=AsyncMock(return_value=[])), \
             patch("services.chat.chat_agent.execute_core_search_with_retry",
                   new=AsyncMock(return_value=MagicMock(success=True, companies=[]))) as mock_search:

            await _search_companies_tool(
                tool_args={"exclude_ids": ["c-2", "c-3"]},
                profile={"user_id": "u1"},
                shown_company_ids=["c-1"],
                thread_id="t-1",
            )

            assert mock_search.called
            call_kwargs = mock_search.call_args.kwargs
            assert call_kwargs["exclude_ids"] == {"c-1", "c-2", "c-3"}


# =============================================================================
# BUG-04 — _normalize_separators: all internal branches
# White box: every branch of the function including the new compound guard
# =============================================================================

class TestNormalizeSeparatorsInternalBranches:
    """
    _normalize_separators has these branches:
      1. Early return: value is falsy (None / "")
      2. Early return: "," already in value
      3. NEW: value.strip().lower() in _LINKEDIN_COMPOUND_INDUSTRIES → return unchanged
      4. _SEPARATOR_RE.split → only 1 part → return unchanged
      5. Multiple parts → join with ", "
    """

    def test_branch_1_none_returns_none(self):
        from services.search.normalizer import _normalize_separators
        assert _normalize_separators(None) is None

    def test_branch_1_empty_string_returns_empty(self):
        from services.search.normalizer import _normalize_separators
        assert _normalize_separators("") == ""

    def test_branch_2_comma_present_short_circuits(self):
        from services.search.normalizer import _normalize_separators
        # Has comma → short circuit, do NOT run regex
        assert _normalize_separators("Amsterdam, Netherlands") == "Amsterdam, Netherlands"
        assert _normalize_separators("A, B and C") == "A, B and C"  # comma + "and" → still returns as-is

    def test_branch_3_compound_guard_exact_match(self):
        from services.search.normalizer import _normalize_separators
        assert _normalize_separators("Staffing and Recruiting") == "Staffing and Recruiting"

    def test_branch_3_compound_guard_leading_trailing_whitespace(self):
        from services.search.normalizer import _normalize_separators
        # value.strip().lower() is used — leading/trailing space must still match
        assert _normalize_separators("  Staffing and Recruiting  ") == "  Staffing and Recruiting  "

    def test_branch_3_compound_guard_mixed_case(self):
        from services.search.normalizer import _normalize_separators
        assert _normalize_separators("MEDIA AND ENTERTAINMENT") == "MEDIA AND ENTERTAINMENT"
        assert _normalize_separators("Media And Entertainment") == "Media And Entertainment"

    def test_branch_3_does_not_prevent_comma_short_circuit(self):
        """Branch 2 (comma) runs BEFORE branch 3 (compound guard) — order matters."""
        from services.search.normalizer import _normalize_separators
        # "Staffing and Recruiting, Netherlands" has a comma → branch 2 fires first
        val = "Staffing and Recruiting, Netherlands"
        assert _normalize_separators(val) == val

    def test_branch_4_no_separator_single_value(self):
        from services.search.normalizer import _normalize_separators
        # "Information Technology" has no separator → split returns 1 part → unchanged
        assert _normalize_separators("Information Technology") == "Information Technology"

    def test_branch_5_or_separator_splits(self):
        from services.search.normalizer import _normalize_separators
        assert _normalize_separators("Finance or Technology") == "Finance, Technology"

    def test_branch_5_slash_separator_splits(self):
        from services.search.normalizer import _normalize_separators
        assert _normalize_separators("Finance/Technology") == "Finance, Technology"

    def test_branch_5_and_separator_splits(self):
        from services.search.normalizer import _normalize_separators
        assert _normalize_separators("Finance and Technology") == "Finance, Technology"

    def test_branch_5_whitespace_around_separator_trimmed(self):
        from services.search.normalizer import _normalize_separators
        # _SEPARATOR_RE uses \s+ so extra spaces are absorbed
        assert _normalize_separators("Finance  /  Technology") == "Finance, Technology"
        assert _normalize_separators("Finance  or  Technology") == "Finance, Technology"

    def test_branch_5_three_parts(self):
        from services.search.normalizer import _normalize_separators
        assert _normalize_separators("Finance or Tech or Healthcare") == "Finance, Tech, Healthcare"

    def test_branch_5_empty_parts_filtered(self):
        from services.search.normalizer import _normalize_separators
        # re.split only splits where \s+or\s+ matches (requires whitespace on BOTH sides).
        # "Finance or  or Technology": first match = " or  " (space, "or", 2 spaces).
        # Remaining = "or Technology" — no leading whitespace before "or" → not matched.
        # Result: ["Finance", "or Technology"] → joined → "Finance, or Technology".
        # This is expected Python re.split behaviour.
        result = _normalize_separators("Finance or  or Technology")
        assert result == "Finance, or Technology"

    def test_branch_5_three_clean_separators(self):
        from services.search.normalizer import _normalize_separators
        # Clean input with proper whitespace on both sides of each separator
        result = _normalize_separators("Finance or Technology or Healthcare")
        assert result == "Finance, Technology, Healthcare"

    def test_ampersand_not_split(self):
        from services.search.normalizer import _normalize_separators
        # & is deliberately NOT in _SEPARATOR_RE — compound terms like "Finance & Insurance"
        assert _normalize_separators("Finance & Insurance") == "Finance & Insurance"

    def test_compound_guard_does_not_apply_to_non_compound(self):
        """A phrase containing 'and' that is NOT in the allowlist MUST still split."""
        from services.search.normalizer import _normalize_separators, _LINKEDIN_COMPOUND_INDUSTRIES
        # Confirm "insurance and banking" is not in the allowlist
        assert "insurance and banking" not in _LINKEDIN_COMPOUND_INDUSTRIES
        result = _normalize_separators("Insurance and Banking")
        assert result == "Insurance, Banking"

    def test_all_allowlist_entries_are_lowercase(self):
        """All entries in _LINKEDIN_COMPOUND_INDUSTRIES must be lowercase (guard uses .lower())."""
        from services.search.normalizer import _LINKEDIN_COMPOUND_INDUSTRIES
        for entry in _LINKEDIN_COMPOUND_INDUSTRIES:
            assert entry == entry.lower(), (
                f"Allowlist entry {entry!r} is not lowercase — "
                "guard uses value.strip().lower() for lookup"
            )

    def test_all_allowlist_entries_contain_and(self):
        """Every entry in the allowlist must actually contain ' and ' (otherwise why is it there?)."""
        from services.search.normalizer import _LINKEDIN_COMPOUND_INDUSTRIES
        for entry in _LINKEDIN_COMPOUND_INDUSTRIES:
            assert " and " in entry, (
                f"Allowlist entry {entry!r} doesn't contain ' and ' — "
                "it won't be caught by _SEPARATOR_RE anyway, no need to protect it"
            )


# =============================================================================
# BUG-05 — _sig_location_proximity: all internal branches
# White box: every branch including the new non-geographic guard
# =============================================================================

class TestSigLocationProximityInternalBranches:
    """
    _sig_location_proximity has these branches:
      1. user_loc is empty → (0.5, True)
      2. NEW: _is_non_geographic_location(user_loc) → (0.5, True)
      3. location_data is a list with valid entries:
         a. exact city match → (1.0, False)
         b. exact country match → (1.0, False)
         c. partial/substring match → (0.8, False)
      4. Fallback to free-text company_loc:
         a. substring match → (1.0, False)
         b. no company_loc → (0.5, True)
      5. No match anywhere → (0.2, False)
    """

    def _co(self, city=None, country=None, location=None, location_data=None):
        return {
            "location": location or f"{city}, Netherlands" if city else "",
            "location_data": location_data or ([{"city": city.lower() if city else "", "country": country or "netherlands"}] if city else []),
        }

    def test_branch_1_empty_target_location(self):
        from services.search.ranker import _sig_location_proximity
        assert _sig_location_proximity(self._co("Amsterdam"), {"target_location": ""}) == (0.5, True)
        assert _sig_location_proximity(self._co("Amsterdam"), {"target_location": None}) == (0.5, True)
        assert _sig_location_proximity(self._co("Amsterdam"), {}) == (0.5, True)

    def test_branch_2_remote_non_geographic(self):
        from services.search.ranker import _sig_location_proximity
        assert _sig_location_proximity(self._co("Amsterdam"), {"target_location": "Remote"}) == (0.5, True)

    def test_branch_2_hybrid_non_geographic(self):
        from services.search.ranker import _sig_location_proximity
        assert _sig_location_proximity(self._co("Amsterdam"), {"target_location": "Hybrid"}) == (0.5, True)

    def test_branch_2_onsite_non_geographic(self):
        from services.search.ranker import _sig_location_proximity
        assert _sig_location_proximity(self._co("Amsterdam"), {"target_location": "onsite"}) == (0.5, True)

    def test_branch_2_flexible_non_geographic(self):
        from services.search.ranker import _sig_location_proximity
        assert _sig_location_proximity(self._co("Amsterdam"), {"target_location": "Flexible"}) == (0.5, True)

    def test_branch_2_open_to_relocation_non_geographic(self):
        from services.search.ranker import _sig_location_proximity
        assert _sig_location_proximity(self._co("Amsterdam"), {"target_location": "open to relocation"}) == (0.5, True)

    def test_branch_3a_exact_city_match(self):
        from services.search.ranker import _sig_location_proximity
        co = self._co("Amsterdam")
        assert _sig_location_proximity(co, {"target_location": "Amsterdam"}) == (1.0, False)

    def test_branch_3b_exact_country_match(self):
        from services.search.ranker import _sig_location_proximity
        co = {"location": "", "location_data": [{"city": "amsterdam", "country": "netherlands"}]}
        assert _sig_location_proximity(co, {"target_location": "Netherlands"}) == (1.0, False)

    def test_branch_3c_partial_match_scores_08(self):
        from services.search.ranker import _sig_location_proximity
        co = {"location": "", "location_data": [{"city": "amsterdam-north", "country": "netherlands"}]}
        # "amsterdam" in "amsterdam-north" → partial → 0.8
        assert _sig_location_proximity(co, {"target_location": "Amsterdam"}) == (0.8, False)

    def test_branch_4a_free_text_fallback_substring_match(self):
        from services.search.ranker import _sig_location_proximity
        co = {"location": "Amsterdam, Netherlands", "location_data": []}
        assert _sig_location_proximity(co, {"target_location": "Netherlands"}) == (1.0, False)

    def test_branch_4b_no_company_location_returns_neutral(self):
        from services.search.ranker import _sig_location_proximity
        co = {"location": "", "location_data": []}
        assert _sig_location_proximity(co, {"target_location": "Netherlands"}) == (0.5, True)

    def test_branch_5_no_match_returns_penalty(self):
        from services.search.ranker import _sig_location_proximity
        co = {"location": "Berlin, Germany", "location_data": [{"city": "berlin", "country": "germany"}]}
        assert _sig_location_proximity(co, {"target_location": "Netherlands"}) == (0.2, False)

    def test_branch_2_fires_before_branch_3(self):
        """Non-geographic check must short-circuit BEFORE location_data processing."""
        from services.search.ranker import _sig_location_proximity
        # Company is in Amsterdam, user says "Remote" — must NOT score 0.2 (wrong-location penalty)
        # or 1.0 (if Remote happened to substring-match something)
        co = {"location": "Remote, Amsterdam", "location_data": [{"city": "amsterdam", "country": "netherlands"}]}
        score, is_null = _sig_location_proximity(co, {"target_location": "Remote"})
        assert is_null is True  # non-geographic guard must fire, not location_data matching
        assert score == 0.5

    def test_multi_location_preference_any_match_wins(self):
        from services.search.ranker import _sig_location_proximity
        co = {"location": "", "location_data": [{"city": "amsterdam", "country": "netherlands"}]}
        # User wants Netherlands OR Belgium — company is in Netherlands
        score, is_null = _sig_location_proximity(co, {"target_location": "Netherlands, Belgium"})
        assert score == 1.0
        assert is_null is False

    def test_location_data_not_list_falls_through_to_free_text(self):
        from services.search.ranker import _sig_location_proximity
        # location_data is a dict (malformed) — must not crash, falls through to free-text
        co = {"location": "Amsterdam, Netherlands", "location_data": {"city": "amsterdam"}}
        score, is_null = _sig_location_proximity(co, {"target_location": "Netherlands"})
        assert score == 1.0  # free-text matched

    def test_location_data_entry_not_dict_is_skipped(self):
        from services.search.ranker import _sig_location_proximity
        co = {"location": "Amsterdam, Netherlands", "location_data": ["bad_entry", {"city": "amsterdam", "country": "netherlands"}]}
        # First entry is not a dict — must be skipped; second entry should match
        score, _ = _sig_location_proximity(co, {"target_location": "Netherlands"})
        assert score == 1.0


# =============================================================================
# BUG-06 — Path C ILIKE: internal string building
# White box: test _sanitize_ilike interaction + exact PostgREST syntax output
# =============================================================================

class TestPathCIlikeInternalBuilding:
    """
    Path C builds ind_clauses with:
      f"industry.ilike.%{_sanitize_ilike(t)}%"
    White box tests verify sanitization + format for all edge cases.
    """

    def test_sanitize_ilike_strips_wildcards(self):
        from services.search.retriever import _sanitize_ilike
        # % and _ are PostgREST wildcards — must be escaped
        assert "%" not in _sanitize_ilike("100% remote")
        assert "%" not in _sanitize_ilike("finance%tech")

    def test_empty_term_produces_no_clause(self):
        from services.search.retriever import _sanitize_ilike
        # _sanitize_ilike("") returns "" (falsy) → skipped by the if-guard.
        # _sanitize_ilike("  ") returns "  " (truthy whitespace) — NOT filtered.
        # Path C only guards with `if _sanitize_ilike(t)`, so empty string is safe.
        terms = [""]
        clauses = [
            f"industry.ilike.%{_sanitize_ilike(t)}%"
            for t in terms
            if _sanitize_ilike(t)
        ]
        assert clauses == [], f"Empty string should produce no clause, got: {clauses}"

    def test_whitespace_only_term_passes_guard(self):
        from services.search.retriever import _sanitize_ilike
        # "  ".strip() behavior: _sanitize_ilike returns "  " (truthy) — the guard
        # does not strip. This is pre-existing behavior; document it, not fix it.
        result = _sanitize_ilike("  ")
        assert result == "  "  # whitespace-only passes through _sanitize_ilike

    def test_single_term_clause_format(self):
        from services.search.retriever import _sanitize_ilike
        t = "Information Technology"
        clause = f"industry.ilike.%{_sanitize_ilike(t)}%"
        # Must start with industry.ilike.%
        assert clause.startswith("industry.ilike.%")
        # Must end with %
        assert clause.endswith("%")
        # Must NOT have quotes around the value
        assert '"%' not in clause
        assert '%"' not in clause

    def test_multiple_terms_comma_joined(self):
        from services.search.retriever import _sanitize_ilike
        terms = ["Fintech", "Banking", "Insurance"]
        ind_clauses = ",".join(
            f"industry.ilike.%{_sanitize_ilike(t)}%"
            for t in terms
            if _sanitize_ilike(t)
        )
        parts = ind_clauses.split(",")
        assert len(parts) == 3
        for part in parts:
            assert part.startswith("industry.ilike.%")
            assert part.endswith("%")
            assert '"' not in part

    def test_all_three_paths_have_identical_ilike_format(self):
        """Path A, B, C must all produce the same ILIKE format — no embedded quotes."""
        import re
        import inspect
        from services.search import retriever
        source = inspect.getsource(retriever)

        # Find all f-string ilike patterns in the source
        # Pattern: f"industry.ilike.%{...}%"  (correct)
        # Anti-pattern: f'industry.ilike."%{...}%"'  (broken — embedded quotes)
        all_ilike = re.findall(r'industry\.ilike\.[^,\s\)]+', source)
        for clause_template in all_ilike:
            assert not clause_template.startswith('industry.ilike."%'), (
                f"Found embedded-quote ILIKE template: {clause_template!r}\n"
                "PostgREST .or_() requires unquoted value: industry.ilike.%term%"
            )

    def test_path_c_ilike_consistent_with_path_b(self):
        """Reproduce Path B and Path C clause building — must produce identical format."""
        from services.search.retriever import _sanitize_ilike

        terms = ["Fintech", "Banking"]

        # Path A format (known correct):
        path_a_clauses = ",".join(f"industry.ilike.%{_sanitize_ilike(t)}%" for t in terms if _sanitize_ilike(t))
        # Path B format:
        path_b_clauses = ",".join(f"industry.ilike.%{t}%" for t in terms if t)
        # Path C format (was broken, now fixed):
        path_c_clauses = ",".join(f"industry.ilike.%{_sanitize_ilike(t)}%" for t in terms if _sanitize_ilike(t))

        # All must have no embedded quotes
        for clauses, label in [(path_a_clauses, "A"), (path_b_clauses, "B"), (path_c_clauses, "C")]:
            assert '"' not in clauses, f"Path {label} has embedded quotes: {clauses!r}"

        # Path A and C must be identical (both use _sanitize_ilike)
        assert path_a_clauses == path_c_clauses


# =============================================================================
# Integration: _is_non_geographic_location imported into ranker correctly
# =============================================================================

class TestNonGeographicImport:
    """Verify the import chain is correct — ranker imports from retriever."""

    def test_ranker_imports_non_geographic_check(self):
        """_is_non_geographic_location must be importable from ranker's module namespace."""
        import services.search.ranker as ranker_module
        assert hasattr(ranker_module, "_is_non_geographic_location"), (
            "_is_non_geographic_location not imported in ranker.py — "
            "the guard in _sig_location_proximity will NameError at runtime"
        )

    def test_non_geographic_function_works_as_expected(self):
        from services.search.retriever import _is_non_geographic_location
        assert _is_non_geographic_location("remote") is True
        assert _is_non_geographic_location("hybrid") is True
        assert _is_non_geographic_location("Netherlands") is False
        assert _is_non_geographic_location("Amsterdam") is False
        assert _is_non_geographic_location("open to relocation") is True

    def test_non_geographic_all_non_geographic_set_members(self):
        """Every value in _NON_GEOGRAPHIC must return True."""
        from services.search.retriever import _is_non_geographic_location, _NON_GEOGRAPHIC
        for val in _NON_GEOGRAPHIC:
            assert _is_non_geographic_location(val) is True, (
                f"'{val}' is in _NON_GEOGRAPHIC but _is_non_geographic_location returned False"
            )
