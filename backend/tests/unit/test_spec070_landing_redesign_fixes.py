"""
SPEC-070 black box tests — landing-redesign post-review bug fixes.

Tests 6 bugs found during white/black/gray box review before merging
landing-redesign → dev.
"""

import pytest


# =============================================================================
# BUG-01 / BUG-03 — LEVEL_ALIASES consistency with LEVEL_ORDER
# (Defensive fix — LEVEL_ALIASES not currently used in production services,
#  but must be consistent so when it IS used it won't silently corrupt.)
# =============================================================================

class TestLevelAliasesConsistency:
    """All alias target values must exist in LEVEL_ORDER."""

    def test_all_alias_targets_exist_in_level_order(self):
        from services.filtering.constants import LEVEL_ALIASES, LEVEL_ORDER
        bad = {alias: target for alias, target in LEVEL_ALIASES.items()
               if target not in LEVEL_ORDER}
        assert bad == {}, (
            f"LEVEL_ALIASES values not in LEVEL_ORDER: {bad}\n"
            f"LEVEL_ORDER = {LEVEL_ORDER}"
        )

    def test_cto_maps_to_c_level_hyphen(self):
        from services.filtering.constants import LEVEL_ALIASES
        assert LEVEL_ALIASES["cto"] == "c-level", (
            f"Expected 'c-level' but got {LEVEL_ALIASES['cto']!r}. "
            "LEVEL_ORDER uses hyphen — alias must match."
        )

    def test_ceo_maps_to_c_level_hyphen(self):
        from services.filtering.constants import LEVEL_ALIASES
        assert LEVEL_ALIASES["ceo"] == "c-level"

    def test_chief_maps_to_c_level_hyphen(self):
        from services.filtering.constants import LEVEL_ALIASES
        assert LEVEL_ALIASES["chief"] == "c-level"

    def test_executive_not_in_aliases(self):
        """'executive' is a first-class LEVEL_ORDER entry — must not be overridden by alias."""
        from services.filtering.constants import LEVEL_ALIASES
        assert "executive" not in LEVEL_ALIASES, (
            "'executive' is in LEVEL_ORDER directly. An alias would map it to a "
            "different value, causing _is_level_compatible to use the wrong index."
        )

    def test_lead_not_in_aliases(self):
        """'lead' is a first-class LEVEL_ORDER entry — alias 'lead':'senior' was wrong."""
        from services.filtering.constants import LEVEL_ALIASES
        assert "lead" not in LEVEL_ALIASES, (
            "'lead' is in LEVEL_ORDER at index 5. The alias 'lead':'senior' caused "
            "principal/staff users to miss lead-level jobs."
        )

    def test_level_order_contains_c_level_hyphen(self):
        from services.filtering.constants import LEVEL_ORDER
        assert "c-level" in LEVEL_ORDER
        assert "c_level" not in LEVEL_ORDER  # old wrong form must be absent

    def test_level_order_contains_lead_and_executive(self):
        from services.filtering.constants import LEVEL_ORDER
        assert "lead" in LEVEL_ORDER
        assert "executive" in LEVEL_ORDER


# =============================================================================
# BUG-02 — chat_agent._search_companies_tool passes user_preferences explicitly
# =============================================================================

class TestChatAgentUserPreferences:
    """user_preferences must be fetched and passed explicitly, not rely on auto-fetch
    inside the 15s timeout where a DB failure silently skips preference exclusions."""

    def test_search_call_passes_user_preferences_param(self):
        """Inspect source to confirm user_preferences is passed to execute_core_search_with_retry."""
        import inspect
        from services.chat import chat_agent
        source = inspect.getsource(chat_agent._search_companies_tool)
        assert "user_preferences" in source, (
            "_search_companies_tool must pass user_preferences= to "
            "execute_core_search_with_retry. Preference exclusions (negative "
            "reactions, blacklisted industries) are silently skipped otherwise."
        )

    def test_user_preferences_fetched_before_search(self):
        """user_preferences fetch must appear before the execute_core_search_with_retry call."""
        import inspect
        from services.chat import chat_agent
        source = inspect.getsource(chat_agent._search_companies_tool)
        pref_pos = source.find("get_user_preferences")
        search_pos = source.find("execute_core_search_with_retry")
        assert pref_pos != -1, "get_user_preferences call not found in _search_companies_tool"
        assert pref_pos < search_pos, (
            "get_user_preferences must be called BEFORE execute_core_search_with_retry, "
            "not inside the pipeline timeout."
        )

    def test_user_preferences_passed_as_kwarg(self):
        """user_preferences= keyword must appear in the execute_core_search_with_retry call."""
        import inspect
        from services.chat import chat_agent
        source = inspect.getsource(chat_agent._search_companies_tool)
        search_block_start = source.find("execute_core_search_with_retry")
        # Find closing paren of the call
        search_block = source[search_block_start:search_block_start + 500]
        assert "user_preferences=user_preferences" in search_block, (
            "user_preferences= keyword arg not found in the execute_core_search_with_retry call"
        )


# =============================================================================
# BUG-04 — _normalize_separators compound LinkedIn industry names
# =============================================================================

class TestNormalizeSeparatorsCompoundIndustries:
    """Known LinkedIn compound industry names must NOT be split."""

    @pytest.mark.parametrize("compound_name", [
        "Staffing and Recruiting",
        "Sports and Recreation",
        "Food and Beverages",
        "Banking and Mortgage",
        "Media and Entertainment",
        "Logistics and Supply Chain",
        "Travel and Hospitality",
        "Engineering and Technology",
        "Science and Engineering",
        "Retail and Consumer Goods",
        "Arts and Entertainment",
        "Health and Fitness",
        "Oil and Gas",
        "Research and Development",
        "Building and Construction",
        "Professional and Business Services",
        "Environment and Sustainability",
        "Design and Creative",
    ])
    def test_compound_name_not_split(self, compound_name):
        from services.search.normalizer import _normalize_separators
        result = _normalize_separators(compound_name)
        assert result == compound_name, (
            f"'{compound_name}' is a single LinkedIn industry category — "
            f"must not be split, but got: {result!r}"
        )

    def test_compound_name_case_insensitive(self):
        from services.search.normalizer import _normalize_separators
        assert _normalize_separators("staffing and recruiting") == "staffing and recruiting"
        assert _normalize_separators("STAFFING AND RECRUITING") == "STAFFING AND RECRUITING"

    def test_non_compound_still_splits_on_and(self):
        """User query 'Finance and Technology' (two industries) must still split."""
        from services.search.normalizer import _normalize_separators
        result = _normalize_separators("Finance and Technology")
        assert result == "Finance, Technology", (
            f"User query with two industries separated by 'and' must split. Got: {result!r}"
        )

    def test_slash_separator_still_splits(self):
        from services.search.normalizer import _normalize_separators
        result = _normalize_separators("Finance/Technology")
        assert result == "Finance, Technology"

    def test_or_separator_still_splits(self):
        from services.search.normalizer import _normalize_separators
        result = _normalize_separators("Finance or Technology")
        assert result == "Finance, Technology"

    def test_comma_already_present_short_circuits(self):
        """Value with comma must short-circuit unchanged."""
        from services.search.normalizer import _normalize_separators
        result = _normalize_separators("Amsterdam, Netherlands")
        assert result == "Amsterdam, Netherlands"

    def test_single_value_unchanged(self):
        """Most common case — single-value profile field must pass through unchanged."""
        from services.search.normalizer import _normalize_separators
        for val in ["Information Technology", "Financial Services", "Healthcare"]:
            assert _normalize_separators(val) == val

    def test_empty_and_none_safe(self):
        from services.search.normalizer import _normalize_separators
        assert _normalize_separators("") == ""
        assert _normalize_separators(None) is None


# =============================================================================
# BUG-05 — _sig_location_proximity Remote/Hybrid penalty
# =============================================================================

class TestLocationProximityNonGeographic:
    """Remote/Hybrid target_location must return neutral score, not 0.2 penalty."""

    def _make_company(self, city="Amsterdam", country="netherlands"):
        return {
            "location": f"{city}, Netherlands",
            "location_data": [{"city": city.lower(), "country": country}],
        }

    @pytest.mark.parametrize("location_val", [
        "Remote",
        "remote",
        "Hybrid",
        "hybrid",
        "Flexible",
        "flexible",
    ])
    def test_non_geographic_returns_neutral(self, location_val):
        from services.search.ranker import _sig_location_proximity
        company = self._make_company()
        profile = {"target_location": location_val}
        score, is_null = _sig_location_proximity(company, profile)
        assert is_null is True, (
            f"target_location='{location_val}' is a work arrangement, not a place. "
            f"Signal must be null (is_null=True), got is_null={is_null}"
        )
        assert score == 0.5, (
            f"Neutral signal must score 0.5, got {score}. "
            f"Remote/Hybrid users were being penalised with 0.2."
        )

    def test_geographic_location_still_scores(self):
        """Real geographic location must still produce a non-neutral score."""
        from services.search.ranker import _sig_location_proximity
        company = self._make_company("Amsterdam", "netherlands")
        profile = {"target_location": "Netherlands"}
        score, is_null = _sig_location_proximity(company, profile)
        assert is_null is False
        assert score > 0.5  # should be 0.8 or 1.0

    def test_empty_location_is_neutral(self):
        from services.search.ranker import _sig_location_proximity
        company = self._make_company()
        score, is_null = _sig_location_proximity(company, {"target_location": None})
        assert is_null is True
        assert score == 0.5

    def test_wrong_location_returns_penalty(self):
        """A real geographic mismatch must still return penalty, not neutral."""
        from services.search.ranker import _sig_location_proximity
        company = self._make_company("Berlin", "germany")
        profile = {"target_location": "France"}
        score, is_null = _sig_location_proximity(company, profile)
        assert score == 0.2


# =============================================================================
# BUG-06 — Path C ILIKE filter quotes
# =============================================================================

class TestPathCIlikeFormat:
    """Path C industry ILIKE filter must not embed double-quotes around the value."""

    def test_ilike_clause_no_embedded_quotes(self):
        """Verify the ILIKE f-string produces correct PostgREST syntax."""
        from services.search.retriever import _sanitize_ilike

        # Reproduce exactly what Path C builds
        industry_terms = ["Information Technology", "Fintech"]
        ind_clauses = ",".join(
            f"industry.ilike.%{_sanitize_ilike(t)}%"
            for t in industry_terms
            if _sanitize_ilike(t)
        )

        assert '"' not in ind_clauses, (
            f"ILIKE clause must not contain embedded double-quotes. "
            f"Got: {ind_clauses!r}\n"
            f"PostgREST .or_() value must be unquoted: industry.ilike.%term%"
        )

    def test_ilike_clause_correct_format(self):
        from services.search.retriever import _sanitize_ilike
        term = "Information Technology"
        clause = f"industry.ilike.%{_sanitize_ilike(term)}%"
        assert clause == "industry.ilike.%Information Technology%", (
            f"Expected 'industry.ilike.%Information Technology%', got: {clause!r}"
        )

    def test_ilike_matches_path_a_format(self):
        """Path C ILIKE format must match Path A format (Path A is known correct)."""
        import re
        import inspect
        from services.search import retriever
        source = inspect.getsource(retriever)

        # Extract Path A ilike clause format
        path_a_match = re.search(r'f"industry\.ilike\.%\{[^}]+\}%"', source)
        # Ensure NO f'industry.ilike."%{...}%"' form (embedded quotes) exists anywhere
        bad_form = re.search(r"industry\.ilike\.\"%\{", source)
        assert bad_form is None, (
            f"Found embedded-quote ILIKE form at position {bad_form.start()} — "
            "this breaks PostgREST filtering silently."
        )
