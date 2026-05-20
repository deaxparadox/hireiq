"""
SPEC-070 gray box tests — integration/data-flow tests for all 6 bug fixes.

Gray box = we know the interfaces and key internals, but test how components
wire together. Focus: data transformations across module boundaries, NormalizedContext
assembly, and how fixed bugs ripple through the pipeline.

Integration paths tested:
  - normalizer.normalize() → NormalizedContext.industry (compound name survives)
  - NormalizedContext → _build_user_profile() → _sig_location_proximity() (Remote stays neutral)
  - NormalizedContext → _build_industry_terms() → Path C ILIKE (no quotes injected)
  - profile.target_industry → _normalize_separators → _resolve_industry (compound name intact)
  - career_level → LEVEL_ORDER lookup → _is_level_compatible (consistent index)
  - user_preferences flow: fetched → passed → used in preference exclusion
"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch, call


# =============================================================================
# BUG-04 gray box: compound industry name through the full normalizer pipeline
#
# Flow: normalize(raw_fields={"target_industry": "Staffing and Recruiting"})
#       → _normalize_separators (must NOT split)
#       → _resolve_industry (must preserve value intact)
#       → NormalizedContext.industry.value (must equal full compound name)
#       → _build_industry_terms → industry search terms (must not produce broken halves)
# =============================================================================

class TestCompoundIndustryThroughNormalizerPipeline:
    """Compound industry name must survive from raw input to NormalizedContext.industry."""

    @pytest.mark.asyncio
    async def test_compound_name_in_raw_fields_preserved_in_context(self):
        """normalize() with raw_fields preserves 'Staffing and Recruiting' as a single value."""
        from services.search.normalizer import normalize
        ctx = await normalize(
            mode="chat",
            raw_fields={"target_industry": "Staffing and Recruiting"},
            explicit_fields={"target_industry"},
            thread_id="t-gray-01",
        )
        # Industry must be set and intact — not split into "Staffing" or "Recruiting"
        assert ctx.industry.is_set, "industry TaggedField must be set"
        assert ctx.industry.value is not None
        val_lower = ctx.industry.value.strip().lower()
        # BUG-04 invariant: must not be split into a bare fragment.
        # The normalizer may canonicalize to the ontology form ("Administrative & Support Services")
        # but must never produce just the first or second half of the compound.
        assert val_lower != "staffing", (
            "Industry was split — only 'Staffing' survived. "
            "BUG-04 fix (_normalize_separators compound guard) must prevent this."
        )
        assert val_lower != "recruiting", (
            "Industry was split — only 'Recruiting' survived."
        )
        # Must resolve to a non-trivial value (canonical or original compound)
        assert len(ctx.industry.value.strip()) > 5, (
            f"Industry resolved to a trivially short value: {ctx.industry.value!r}"
        )

    @pytest.mark.asyncio
    async def test_compound_name_in_profile_fallback_preserved_in_context(self):
        """When target_industry comes from profile fallback, compound name is preserved."""
        from services.search.normalizer import normalize
        ctx = await normalize(
            mode="browse",
            raw_fields={},
            user_profile={"target_industry": "Media and Entertainment"},
            explicit_fields=set(),
            thread_id="t-gray-02",
        )
        # Profile fallback must also preserve the compound name
        if ctx.industry.is_set and ctx.industry.value:
            assert ctx.industry.value.strip().lower() != "media", (
                "Profile industry was split — 'Media and Entertainment' became 'Media'. "
                "Profile separator normalisation runs before _resolve_industry."
            )

    @pytest.mark.asyncio
    async def test_non_compound_and_still_splits_in_pipeline(self):
        """'Finance and Technology' (user multi-industry query) must still split."""
        from services.search.normalizer import normalize
        ctx = await normalize(
            mode="chat",
            raw_fields={"target_industry": "Finance and Technology"},
            explicit_fields={"target_industry"},
            thread_id="t-gray-03",
        )
        # After splitting, industry value should contain "Finance" (first part)
        # or be comma-joined — it should NOT be the original "Finance and Technology"
        # (since it's not in the compound allowlist)
        if ctx.industry.is_set and ctx.industry.value:
            val = ctx.industry.value.lower()
            # Should have been split — original phrase should not survive as-is
            # (the first part "Finance" or "Technology" is what gets resolved)
            assert "finance and technology" not in val or "," in val, (
                "'Finance and Technology' should have been split by _normalize_separators"
            )

    def test_build_industry_terms_from_compound_context(self):
        """_build_industry_terms must not produce split halves of compound name."""
        from services.search.retriever import _build_industry_terms
        from services.search.normalized_context import NormalizedContext, TaggedField, FieldSource

        # Simulate a NormalizedContext where industry = "Staffing and Recruiting"
        # (as it would be after normalize() preserved the compound name)
        ctx = NormalizedContext(
            raw_industry="Staffing and Recruiting",
            industry=TaggedField(value="Staffing and Recruiting", source=FieldSource.EXPLICIT),
        )
        terms = _build_industry_terms(ctx)
        # Terms list must include the compound phrase or an ontology expansion — but
        # must NOT have "Staffing" and "Recruiting" as separate broken halves
        # (which would only match unrelated companies)
        for term in terms:
            assert term.strip().lower() != "recruiting", (
                f"'Recruiting' appeared as a standalone term in {terms} — "
                "compound name was split before reaching _build_industry_terms"
            )

    def test_raw_industry_split_by_comma_produces_two_terms(self):
        """Comma-separated industry (user explicitly multi-valued) produces multiple terms."""
        from services.search.retriever import _build_industry_terms
        from services.search.normalized_context import NormalizedContext, TaggedField, FieldSource

        ctx = NormalizedContext(
            raw_industry="Finance, Technology",
            industry=TaggedField(value="Finance, Technology", source=FieldSource.EXPLICIT),
        )
        terms = _build_industry_terms(ctx)
        # Comma split in _build_industry_terms should produce at least 2 terms
        assert len(terms) >= 2, f"Expected 2+ terms for comma-separated input, got: {terms}"
        lower_terms = [t.lower() for t in terms]
        assert any("finance" in t for t in lower_terms), f"'Finance' not in terms: {terms}"
        assert any("technolog" in t for t in lower_terms), f"'Technology' not in terms: {terms}"


# =============================================================================
# BUG-05 gray box: Remote/Hybrid location flows from profile → NormalizedContext
#                  → _build_user_profile → _sig_location_proximity
#
# Flow: profile.target_location = "Remote"
#       → normalize() → ctx.location (must be None/empty — non-geographic skipped)
#       → _build_user_profile(ctx) → user_profile["target_location"]
#       → _sig_location_proximity → (0.5, True)
# =============================================================================

class TestRemoteLocationThroughPipeline:
    """'Remote' in profile must produce neutral location score, not 0.2 penalty."""

    @pytest.mark.asyncio
    async def test_remote_location_stored_in_ctx_but_ranker_guards_it(self):
        """
        normalize() DOES store 'Remote' in ctx.location — the non-geographic skip
        happens inside the retriever's _resolve_location (DB filtering), not the normalizer.
        ctx.location.value = 'Remote' flows to _build_user_profile → user_profile['target_location'],
        which is why BUG-05 fix in _sig_location_proximity is the critical safety net.
        """
        from services.search.normalizer import normalize
        from services.search.ranker import _build_user_profile, _sig_location_proximity
        ctx = await normalize(
            mode="browse",
            raw_fields={},
            user_profile={"target_location": "Remote"},
            explicit_fields=set(),
            thread_id="t-gray-loc-01",
        )
        # Normalizer stores "Remote" — this is expected and correct
        # (retriever skips it for DB queries via _resolve_location)
        user_profile = _build_user_profile(ctx)
        location_val = user_profile.get("target_location")

        # BUG-05 fix must prevent penalty regardless of what value arrives
        if location_val:
            company = {
                "location": "Amsterdam, Netherlands",
                "location_data": [{"city": "amsterdam", "country": "netherlands"}],
            }
            score, is_null = _sig_location_proximity(company, user_profile)
            assert is_null is True, (
                f"target_location={location_val!r} arrived at ranker — "
                f"_sig_location_proximity must return neutral (0.5, True), "
                f"got ({score}, {is_null}). BUG-05 fix must guard here."
            )
            assert score == 0.5

    def test_build_user_profile_passes_location_to_ranker(self):
        """_build_user_profile maps ctx.location.value → user_profile['target_location']."""
        from services.search.ranker import _build_user_profile
        from services.search.normalized_context import NormalizedContext, TaggedField, FieldSource

        # Simulate ctx where location resolved to None (Remote was skipped)
        ctx = NormalizedContext(location=TaggedField())  # empty
        profile = _build_user_profile(ctx)
        assert profile["target_location"] is None

    def test_build_user_profile_with_real_location(self):
        """_build_user_profile preserves real geographic location."""
        from services.search.ranker import _build_user_profile
        from services.search.normalized_context import NormalizedContext, TaggedField, FieldSource

        ctx = NormalizedContext(
            location=TaggedField(value="Netherlands", source=FieldSource.PROFILE)
        )
        profile = _build_user_profile(ctx)
        assert profile["target_location"] == "Netherlands"

    def test_remote_profile_gets_neutral_score_end_to_end(self):
        """Full path: ctx with Remote location → user_profile → location signal neutral."""
        from services.search.ranker import _build_user_profile, _sig_location_proximity
        from services.search.normalized_context import NormalizedContext, TaggedField

        # If normalizer correctly dropped "Remote", ctx.location is empty
        ctx_no_loc = NormalizedContext(location=TaggedField())
        user_profile = _build_user_profile(ctx_no_loc)

        company = {
            "location": "Amsterdam, Netherlands",
            "location_data": [{"city": "amsterdam", "country": "netherlands"}],
        }
        score, is_null = _sig_location_proximity(company, user_profile)
        # No location in profile → neutral signal
        assert is_null is True
        assert score == 0.5

    def test_explicit_remote_location_gets_neutral_score(self):
        """When user explicitly passes target_location='Remote' via chat, still neutral."""
        from services.search.ranker import _sig_location_proximity

        # If somehow "Remote" slips through to user_profile (e.g. explicit chat field),
        # the BUG-05 fix must catch it in _sig_location_proximity itself.
        company = {
            "location": "Amsterdam, Netherlands",
            "location_data": [{"city": "amsterdam", "country": "netherlands"}],
        }
        score, is_null = _sig_location_proximity(company, {"target_location": "Remote"})
        assert is_null is True
        assert score == 0.5

    def test_geographic_location_in_profile_gets_real_score(self):
        """Netherlands in profile → location signal should score > 0.5."""
        from services.search.ranker import _build_user_profile, _sig_location_proximity
        from services.search.normalized_context import NormalizedContext, TaggedField, FieldSource

        ctx = NormalizedContext(
            location=TaggedField(value="Netherlands", source=FieldSource.PROFILE)
        )
        user_profile = _build_user_profile(ctx)

        company = {
            "location": "Amsterdam, Netherlands",
            "location_data": [{"city": "amsterdam", "country": "netherlands"}],
        }
        score, is_null = _sig_location_proximity(company, user_profile)
        assert is_null is False
        assert score >= 0.8


# =============================================================================
# BUG-06 gray box: industry_terms flow from NormalizedContext → _build_industry_terms
#                  → Path C ILIKE clause (no embedded quotes)
#
# Flow: ctx.raw_industry / ctx.industry.value
#       → _build_industry_terms(ctx)  → List[str]
#       → Path C:  f"industry.ilike.%{_sanitize_ilike(t)}%"  (must be unquoted)
# =============================================================================

class TestPathCIlikeIntegrationFlow:
    """industry_terms from NormalizedContext must produce valid PostgREST ILIKE clauses."""

    def test_build_industry_terms_then_format_ilike(self):
        """_build_industry_terms output → Path C ILIKE format must have no embedded quotes."""
        from services.search.retriever import _build_industry_terms, _sanitize_ilike
        from services.search.normalized_context import NormalizedContext, TaggedField, FieldSource

        ctx = NormalizedContext(
            raw_industry="Information Technology",
            industry=TaggedField(value="Information Technology", source=FieldSource.EXPLICIT),
        )
        terms = _build_industry_terms(ctx)
        assert terms, "Expected at least one industry term"

        ind_clauses = ",".join(
            f"industry.ilike.%{_sanitize_ilike(t)}%"
            for t in terms
            if _sanitize_ilike(t)
        )
        assert '"' not in ind_clauses, (
            f"Embedded quotes in ILIKE clause built from NormalizedContext: {ind_clauses!r}"
        )
        # All clauses must match PostgREST format
        for clause in ind_clauses.split(","):
            assert clause.startswith("industry.ilike.%"), f"Bad clause format: {clause!r}"
            assert clause.endswith("%"), f"Bad clause format: {clause!r}"

    def test_multi_term_industry_produces_comma_joined_clauses(self):
        """Multiple industry terms → comma-joined ILIKE clauses, all unquoted."""
        from services.search.retriever import _build_industry_terms, _sanitize_ilike
        from services.search.normalized_context import NormalizedContext, TaggedField, FieldSource

        ctx = NormalizedContext(
            raw_industry="Finance, Technology",
            industry=TaggedField(value="Finance, Technology", source=FieldSource.EXPLICIT),
        )
        terms = _build_industry_terms(ctx)
        ind_clauses = ",".join(
            f"industry.ilike.%{_sanitize_ilike(t)}%"
            for t in terms
            if _sanitize_ilike(t)
        )
        # Multiple terms → multiple clauses
        clauses = [c for c in ind_clauses.split(",") if c]
        assert len(clauses) >= 2, f"Expected 2+ clauses for multi-term industry, got: {clauses}"

        # None may contain embedded quotes
        for clause in clauses:
            assert '"' not in clause, f"Embedded quote in clause: {clause!r}"

    def test_compound_name_produces_single_term_not_two(self):
        """Compound industry name (BUG-04 fixed) must produce ONE ILIKE term, not two halves."""
        from services.search.retriever import _build_industry_terms, _sanitize_ilike
        from services.search.normalized_context import NormalizedContext, TaggedField, FieldSource

        # After BUG-04 fix, "Staffing and Recruiting" is NOT split
        ctx = NormalizedContext(
            raw_industry="Staffing and Recruiting",
            industry=TaggedField(value="Staffing and Recruiting", source=FieldSource.EXPLICIT),
        )
        terms = _build_industry_terms(ctx)
        lower_terms = [t.lower() for t in terms]
        # The broken halves must not appear as standalone terms
        assert "recruiting" not in lower_terms, (
            f"'Recruiting' is a standalone ILIKE term — compound name was split: {terms}"
        )


# =============================================================================
# BUG-01/03 gray box: LEVEL_ALIASES consistency → _is_level_compatible pipeline
#
# Flow: raw career level string → LEVEL_ALIASES lookup → LEVEL_ORDER index
#       → _is_level_compatible distance check
# =============================================================================

class TestLevelCompatibilityAliasIntegration:
    """Alias targets must resolve to valid LEVEL_ORDER indices."""

    def test_all_alias_targets_have_valid_level_order_index(self):
        """Every alias target value must be findable by _is_level_compatible's index lookup."""
        from services.filtering.constants import LEVEL_ALIASES, LEVEL_ORDER

        for alias_key, target in LEVEL_ALIASES.items():
            # Simulate _is_level_compatible normalisation: replace("_", " ")
            norm_target = target.replace("_", " ")
            idx = next((i for i, l in enumerate(LEVEL_ORDER) if l in norm_target), -1)
            assert idx >= 0, (
                f"Alias '{alias_key}' → '{target}' normalises to '{norm_target}' "
                f"which has no match in LEVEL_ORDER.\n"
                f"LEVEL_ORDER = {LEVEL_ORDER}\n"
                f"This means _is_level_compatible will return user_idx=-1 "
                f"for any user whose level resolves through this alias."
            )

    def test_c_level_alias_chain_resolves_correctly(self):
        """CTO/CEO/Chief aliases → 'c-level' → LEVEL_ORDER index 10 → compatible with VP."""
        from services.filtering.constants import LEVEL_ALIASES, LEVEL_ORDER
        from services.tiering.company_tiering_service import _is_level_compatible

        # Step 1: alias lookup
        assert LEVEL_ALIASES["cto"] == "c-level"
        assert LEVEL_ALIASES["ceo"] == "c-level"

        # Step 2: LEVEL_ORDER index
        c_level_idx = LEVEL_ORDER.index("c-level")
        vp_idx = LEVEL_ORDER.index("vp")
        assert abs(c_level_idx - vp_idx) == 1  # adjacent → compatible

        # Step 3: if a user's career_level is already normalised to "c-level",
        # _is_level_compatible should find it at index 10
        assert _is_level_compatible("c-level", "vp") is True
        assert _is_level_compatible("c-level", "executive") is True

    def test_lead_alias_removal_fixes_principal_level_gap(self):
        """Without 'lead':'senior' alias, lead jobs appear to principal/staff users."""
        from services.filtering.constants import LEVEL_ORDER
        from services.tiering.company_tiering_service import _is_level_compatible

        lead_idx = LEVEL_ORDER.index("lead")    # 5
        staff_idx = LEVEL_ORDER.index("staff")  # 6

        # lead(5) and staff(6) → distance 1 → compatible
        assert _is_level_compatible("staff", "lead") is True

        # principal(7) and lead(5) → distance 2 → just outside MAX_LEVEL_DISTANCE(1)
        # This is intended — principal is two steps above lead
        principal_idx = LEVEL_ORDER.index("principal")
        assert abs(principal_idx - lead_idx) == 2
        assert _is_level_compatible("principal", "lead") is False

    def test_executive_removed_from_aliases_uses_level_order_directly(self):
        """'executive' has no alias override — _is_level_compatible finds it at index 11."""
        from services.filtering.constants import LEVEL_ALIASES, LEVEL_ORDER
        from services.tiering.company_tiering_service import _is_level_compatible

        assert "executive" not in LEVEL_ALIASES
        exec_idx = LEVEL_ORDER.index("executive")  # 11
        c_level_idx = LEVEL_ORDER.index("c-level")  # 10
        assert abs(exec_idx - c_level_idx) == 1  # adjacent

        # executive and c-level are compatible as a result
        assert _is_level_compatible("executive", "c-level") is True


# =============================================================================
# BUG-02 gray box: user_preferences flow through to preference exclusion engine
#
# Flow: chat_agent fetches user_preferences
#       → passes to execute_core_search_with_retry
#       → into _execute_core_search_impl
#       → into rank_and_score_companies (preference exclusions applied)
# =============================================================================

class TestUserPreferencesFlowToExclusion:
    """user_preferences must reach the preference exclusion step in the pipeline."""

    def test_execute_core_search_with_retry_signature_accepts_user_preferences(self):
        """execute_core_search_with_retry must accept user_preferences= kwarg."""
        import inspect
        from services.search.core_search_service import execute_core_search_with_retry
        sig = inspect.signature(execute_core_search_with_retry)
        assert "user_preferences" in sig.parameters, (
            "execute_core_search_with_retry must accept user_preferences= kwarg "
            "so chat_agent can pass it explicitly."
        )

    def test_execute_core_search_signature_accepts_user_preferences(self):
        """execute_core_search (inner call) must also accept user_preferences=."""
        import inspect
        from services.search.core_search_service import execute_core_search
        sig = inspect.signature(execute_core_search)
        assert "user_preferences" in sig.parameters

    def test_inner_impl_signature_accepts_user_preferences(self):
        """_execute_core_search_impl must accept user_preferences= kwarg."""
        import inspect
        from services.search.core_search_service import _execute_core_search_impl
        sig = inspect.signature(_execute_core_search_impl)
        assert "user_preferences" in sig.parameters

    def test_user_preferences_passed_from_retry_to_inner(self):
        """Verify execute_core_search_with_retry forwards user_preferences to execute_core_search."""
        import inspect
        from services.search.core_search_service import execute_core_search_with_retry
        source = inspect.getsource(execute_core_search_with_retry)
        assert "user_preferences=user_preferences" in source, (
            "execute_core_search_with_retry must forward user_preferences= "
            "to execute_core_search, otherwise the explicit chat_agent fetch is wasted."
        )

    def test_chat_agent_user_preferences_kwarg_reaches_retry_function(self):
        """chat_agent._search_companies_tool passes user_preferences= to execute_core_search_with_retry."""
        import inspect
        from services.chat import chat_agent
        source = inspect.getsource(chat_agent._search_companies_tool)
        # Both the fetch and the pass must be present
        assert "get_user_preferences" in source
        assert "user_preferences=user_preferences" in source

    @pytest.mark.asyncio
    async def test_none_preferences_does_not_break_pipeline(self):
        """When user_preferences=None, the pipeline accepts it without crashing."""
        from services.search.core_search_service import execute_core_search_with_retry

        # retrieve and rank_and_filter are lazy-imported inside _execute_core_search_impl —
        # patch at their source module, not at core_search_service.
        ranked_mock = MagicMock(companies=[])
        with patch("services.search.retriever.retrieve", new=AsyncMock(return_value=[])), \
             patch("services.search.ranker.rank_and_filter", new=AsyncMock(return_value=ranked_mock)):
            result = await execute_core_search_with_retry(
                raw_fields={"target_role": "engineer"},
                explicit_fields={"target_role"},
                mode="chat",
                user_profile={"user_id": None},
                limit=1,
                thread_id="t-gray-pref-01",
                user_preferences=None,
            )
        assert result is not None
        assert hasattr(result, "success")

    @pytest.mark.asyncio
    async def test_empty_preferences_list_does_not_break_pipeline(self):
        """When user_preferences=[], the pipeline accepts it without crashing."""
        from services.search.core_search_service import execute_core_search_with_retry

        ranked_mock = MagicMock(companies=[])
        with patch("services.search.retriever.retrieve", new=AsyncMock(return_value=[])), \
             patch("services.search.ranker.rank_and_filter", new=AsyncMock(return_value=ranked_mock)):
            result = await execute_core_search_with_retry(
                raw_fields={"target_role": "engineer"},
                explicit_fields={"target_role"},
                mode="chat",
                user_profile={"user_id": None},
                limit=1,
                thread_id="t-gray-pref-02",
                user_preferences=[],
            )
        assert result is not None
        assert hasattr(result, "success")


# =============================================================================
# Cross-bug: compound industry → normalizer → _build_industry_terms → Path C
# Full integration of BUG-04 + BUG-06 together
# =============================================================================

class TestCompoundIndustryToIlikeEndToEnd:
    """
    Compound industry name must survive from raw input through:
      normalize() → NormalizedContext → _build_industry_terms → ILIKE clause
    without being split OR having embedded quotes injected.
    """

    @pytest.mark.asyncio
    async def test_staffing_and_recruiting_produces_valid_ilike(self):
        """Full flow: 'Staffing and Recruiting' → normalize → _build_industry_terms → ILIKE."""
        from services.search.normalizer import normalize
        from services.search.retriever import _build_industry_terms, _sanitize_ilike

        ctx = await normalize(
            mode="chat",
            raw_fields={"target_industry": "Staffing and Recruiting"},
            explicit_fields={"target_industry"},
            thread_id="t-gray-e2e-01",
        )

        terms = _build_industry_terms(ctx)
        assert terms, "Should have at least one industry term from 'Staffing and Recruiting'"

        # Build ILIKE clauses exactly as Path C does
        ind_clauses = ",".join(
            f"industry.ilike.%{_sanitize_ilike(t)}%"
            for t in terms
            if _sanitize_ilike(t)
        )
        # BUG-06 check: no embedded quotes
        assert '"' not in ind_clauses, f"Embedded quotes found: {ind_clauses!r}"

        # BUG-04 check: "recruiting" must not appear as a standalone ILIKE term
        clause_parts = [c.strip().lower() for c in ind_clauses.split(",") if c.strip()]
        standalone_recruiting = any(
            c == "industry.ilike.%recruiting%" for c in clause_parts
        )
        assert not standalone_recruiting, (
            f"'recruiting' appeared as a standalone ILIKE term: {ind_clauses}\n"
            "This means 'Staffing and Recruiting' was split — BUG-04 fix did not hold "
            "through the full pipeline."
        )

    @pytest.mark.asyncio
    async def test_non_compound_industry_still_works_end_to_end(self):
        """Single-value industry 'Information Technology' must produce clean ILIKE."""
        from services.search.normalizer import normalize
        from services.search.retriever import _build_industry_terms, _sanitize_ilike

        ctx = await normalize(
            mode="chat",
            raw_fields={"target_industry": "Information Technology"},
            explicit_fields={"target_industry"},
            thread_id="t-gray-e2e-02",
        )

        terms = _build_industry_terms(ctx)
        ind_clauses = ",".join(
            f"industry.ilike.%{_sanitize_ilike(t)}%"
            for t in terms
            if _sanitize_ilike(t)
        )
        assert '"' not in ind_clauses
        assert ind_clauses  # non-empty
