# backend/tests/unit/test_build_search_parameters.py
"""
Regression tests for build_search_parameters() — all 5 branches.

Tests capture CURRENT behavior (including bugs) so we can refactor safely.
Bug-documenting tests are marked xfail — they fail against current code,
documenting the bugs we intend to fix.

Branch map:
  1A: get_more_results + current_search exists
  1B: get_more_results + no current_search (SearchContext fallback)
  2:  search_companies + current_search (not force_fresh)
  3:  search_companies + force_fresh_search
  4:  search_companies (default) — no current_search, no force_fresh
  5:  post-processing — runs after ALL branches
"""

import pytest
from typing import Dict, Any
from graph.components.search.context import build_search_parameters
from graph.components.search.config import MAX_COMPANIES_PER_SEARCH


# ============================================
# TEST HELPERS
# ============================================

def _make_state(
    *,
    current_search: Dict = None,
    force_fresh: bool = False,
    profile: Dict = None,
    search_context: Dict = None,
    sticky_context: Dict = None,
    normalized_fields: Dict = None,
    extracted_fields: Dict = None,
    normalized_keys: Dict = None,
    normalization_metadata: Dict = None,
    raw_extractions: list = None,
) -> Dict[str, Any]:
    """Build a minimal ConversationState dict for testing."""
    conv_ctx = {}
    if current_search is not None:
        conv_ctx["current_search"] = current_search
    if force_fresh:
        conv_ctx["force_fresh_search"] = True

    state = {
        "thread_id": "test-bsp",
        "profile": profile or {},
        "conversation_context": conv_ctx,
        "active_context": {},
        "normalized_fields": normalized_fields or {},
        "extracted_fields": extracted_fields or {},
        "normalized_keys": normalized_keys or {},
        "normalization_metadata": normalization_metadata or {},
        "raw_extractions": raw_extractions or [],
    }

    if sticky_context:
        state["active_context"]["sticky_context"] = sticky_context
    if search_context:
        state["search_context"] = search_context

    return state


def _make_context(
    *,
    intent: str = "search_companies",
    target_industry: str = None,
    location: str = None,
    company_type: str = None,
    company: str = None,
    target_role: str = None,
    current_role: str = None,
    education: str = None,
    shown_companies: list = None,
    cross_industry_enrichments: Dict = None,
    turn_type: str = "",
    strict_industry: bool = None,
    visa_sponsorship: str = None,
    min_salary: int = None,
    working_language: str = None,
    user_profile: Dict = None,
) -> Dict[str, Any]:
    """Build a context dict as returned by gather_search_context()."""
    ctx = {"intent": intent}
    if target_industry is not None:
        ctx["target_industry"] = target_industry
    if location is not None:
        ctx["location"] = location
    if company_type is not None:
        ctx["company_type"] = company_type
    if company is not None:
        ctx["company"] = company
    if target_role is not None:
        ctx["target_role"] = target_role
    if current_role is not None:
        ctx["current_role"] = current_role
    if education is not None:
        ctx["education"] = education
    if shown_companies is not None:
        ctx["shown_companies"] = shown_companies
    if cross_industry_enrichments is not None:
        ctx["cross_industry_enrichments"] = cross_industry_enrichments
    if turn_type:
        ctx["turn_type"] = turn_type
    if strict_industry is not None:
        ctx["strict_industry"] = strict_industry
    if visa_sponsorship is not None:
        ctx["visa_sponsorship"] = visa_sponsorship
    if min_salary is not None:
        ctx["min_salary"] = min_salary
    if working_language is not None:
        ctx["working_language"] = working_language
    if user_profile is not None:
        ctx["user_profile"] = user_profile
    return ctx


# ============================================
# BRANCH 1A: get_more_results + current_search
# ============================================

class TestBranch1A_GetMoreWithCurrentSearch:
    """Branch 1A: intent=get_more_results, current_search exists."""

    def test_copies_current_search_to_filters(self):
        state = _make_state(current_search={
            "industry": "AI",
            "location": "London",
        })
        context = _make_context(intent="get_more_results")
        params = build_search_parameters(context, state, "t-1a")

        assert params["filters"]["industry"] == "AI"
        assert params["filters"]["location"] == "London"

    def test_excludes_metadata_fields_from_copy(self):
        state = _make_state(current_search={
            "industry": "AI",
            "created_at": "2025-01-01",
            "timestamp": "2025-01-01",
            "intent": "search_companies",
            "confidence": 0.9,
        })
        context = _make_context(intent="get_more_results")
        params = build_search_parameters(context, state, "t-1a-meta")

        assert "created_at" not in params["filters"]
        assert "timestamp" not in params["filters"]
        assert "intent" not in params["filters"]
        assert "confidence" not in params["filters"]
        assert params["filters"]["industry"] == "AI"

    def test_applies_refinements_from_normalized(self):
        state = _make_state(
            current_search={"industry": "AI"},
            normalized_fields={"location": "Berlin"},
        )
        context = _make_context(intent="get_more_results")
        params = build_search_parameters(context, state, "t-1a-refine")

        assert params["filters"]["location"] == "Berlin"

    def test_shown_companies_become_exclusions(self):
        state = _make_state(current_search={"industry": "AI"})
        context = _make_context(
            intent="get_more_results",
            shown_companies=[{"name": "Acme"}, {"name": "WidgetCo"}],
        )
        params = build_search_parameters(context, state, "t-1a-excl")

        assert "Acme" in params["exclusions"]
        assert "WidgetCo" in params["exclusions"]

    def test_offset_is_zero(self):
        state = _make_state(current_search={"industry": "AI"})
        context = _make_context(intent="get_more_results")
        params = build_search_parameters(context, state, "t-1a-offset")

        assert params["offset"] == 0


# ============================================
# BRANCH 1B: get_more_results + no current_search
# ============================================

class TestBranch1B_GetMoreNoCurrentSearch:
    """Branch 1B: intent=get_more_results, no current_search, uses SearchContext."""

    def test_uses_search_context_when_available(self):
        state = _make_state(search_context={
            "industry": "Fintech",
            "location": "Amsterdam",
            "turn_number": 1,
            "source": "search_companies",
        })
        context = _make_context(intent="get_more_results")
        params = build_search_parameters(context, state, "t-1b")

        assert params["filters"]["industry"] == "Fintech"
        assert params["filters"]["location"] == "Amsterdam"

    def test_search_context_role_forwarded(self):
        state = _make_state(search_context={
            "industry": "AI",
            "role": "Data Scientist",
            "turn_number": 1,
            "source": "search_companies",
        })
        context = _make_context(intent="get_more_results")
        params = build_search_parameters(context, state, "t-1b-role")

        assert params["filters"]["role"] == "Data Scientist"

    def test_fallback_to_technology_when_empty(self):
        state = _make_state()  # No search_context, no current_search
        context = _make_context(intent="get_more_results")
        params = build_search_parameters(context, state, "t-1b-empty")

        assert params["filters"]["industry"] == "Technology"

    def test_strict_mode_no_fallback(self):
        state = _make_state()
        context = _make_context(
            intent="get_more_results",
            target_industry="Quantum Computing",
            strict_industry=True,
        )
        params = build_search_parameters(context, state, "t-1b-strict")

        # strict mode: target_industry is set in initial params, but branch 1B
        # with empty search context should NOT add Technology fallback
        # The initial params already set filters["industry"] = target_industry
        assert params["filters"].get("industry") == "Quantum Computing"


# ============================================
# BRANCH 2: search_companies + current_search
# ============================================

class TestBranch2_SearchWithCurrentSearch:
    """Branch 2: intent=search_companies, current_search exists, not force_fresh."""

    def test_uses_search_context_industry(self):
        state = _make_state(
            current_search={"industry": "Old AI"},
            search_context={
                "industry": "Artificial Intelligence",
                "turn_number": 1,
                "source": "search_companies",
            },
        )
        context = _make_context(intent="search_companies")
        params = build_search_parameters(context, state, "t-2-ind")

        assert params["filters"]["industry"] == "Artificial Intelligence"

    def test_fallback_to_context_target_industry(self):
        state = _make_state(
            current_search={"location": "London"},
            # No search_context with industry
        )
        context = _make_context(intent="search_companies", target_industry="Healthcare")
        params = build_search_parameters(context, state, "t-2-ctx")

        assert params["filters"]["industry"] == "Healthcare"

    def test_education_as_industry_fallback(self):
        state = _make_state(current_search={"location": "London"})
        context = _make_context(intent="search_companies", education="Computer Science")
        params = build_search_parameters(context, state, "t-2-edu")

        assert params["filters"]["industry"] == "Computer Science"

    def test_location_from_search_context(self):
        state = _make_state(
            current_search={"industry": "AI"},
            search_context={
                "industry": "AI",
                "location": "Berlin",
                "turn_number": 1,
                "source": "search_companies",
            },
        )
        context = _make_context(intent="search_companies")
        params = build_search_parameters(context, state, "t-2-loc")

        assert params["filters"]["location"] == "Berlin"

    def test_target_role_from_context(self):
        state = _make_state(current_search={"industry": "AI"})
        context = _make_context(
            intent="search_companies",
            target_role="ML Engineer",
        )
        params = build_search_parameters(context, state, "t-2-role")

        assert params["filters"]["target_role"] == "ML Engineer"

    def test_current_role_as_target_role_fallback(self):
        state = _make_state(current_search={"industry": "AI"})
        context = _make_context(
            intent="search_companies",
            current_role="Software Engineer",
        )
        params = build_search_parameters(context, state, "t-2-role-fb")

        assert params["filters"]["target_role"] == "Software Engineer"

    def test_cross_industry_enrichment_applied(self):
        state = _make_state(current_search={"industry": "AI"})
        context = _make_context(
            intent="search_companies",
            cross_industry_enrichments={
                "industries_to_search": ["AI", "Robotics", "Data Science"],
            },
        )
        params = build_search_parameters(context, state, "t-2-cross")

        # cross-industry should replace "industry" with "industries"
        assert "industries" in params["filters"]
        assert "AI" in params["filters"]["industries"]


# ============================================
# BRANCH 3: search_companies + force_fresh
# ============================================

class TestBranch3_ForceFresh:
    """Branch 3: intent=search_companies, force_fresh_search=True."""

    def test_uses_fresh_context_industry(self):
        state = _make_state(
            force_fresh=True,
            current_search={"industry": "Old Industry"},
        )
        context = _make_context(
            intent="search_companies",
            target_industry="Healthcare",
        )
        params = build_search_parameters(context, state, "t-3-fresh")

        assert params["filters"]["industry"] == "Healthcare"

    def test_falls_back_to_search_context(self):
        state = _make_state(
            force_fresh=True,
            search_context={
                "industry": "Preserved Industry",
                "turn_number": 1,
                "source": "search_companies",
            },
        )
        context = _make_context(intent="search_companies")
        params = build_search_parameters(context, state, "t-3-fb")

        assert params["filters"]["industry"] == "Preserved Industry"

    def test_fresh_location(self):
        state = _make_state(force_fresh=True)
        context = _make_context(
            intent="search_companies",
            target_industry="AI",
            location="Tokyo",
        )
        params = build_search_parameters(context, state, "t-3-loc")

        assert params["filters"]["location"] == "Tokyo"

    def test_location_falls_back_to_search_context(self):
        state = _make_state(
            force_fresh=True,
            search_context={
                "industry": "AI",
                "location": "Berlin",
                "turn_number": 1,
                "source": "search_companies",
            },
        )
        context = _make_context(intent="search_companies", target_industry="AI")
        params = build_search_parameters(context, state, "t-3-loc-fb")

        assert params["filters"]["location"] == "Berlin"

    def test_target_role_forwarded(self):
        state = _make_state(force_fresh=True)
        context = _make_context(
            intent="search_companies",
            target_industry="AI",
            target_role="ML Engineer",
        )
        params = build_search_parameters(context, state, "t-3-role")

        assert params["filters"]["target_role"] == "ML Engineer"

    def test_cross_industry_enrichment_applied(self):
        state = _make_state(force_fresh=True)
        context = _make_context(
            intent="search_companies",
            target_industry="AI",
            cross_industry_enrichments={
                "industries_to_search": ["AI", "Robotics"],
            },
        )
        params = build_search_parameters(context, state, "t-3-cross")

        assert "industries" in params["filters"]


# ============================================
# BRANCH 4: search_companies (default)
# ============================================

class TestBranch4_Default:
    """Branch 4: intent=search_companies, no current_search, no force_fresh."""

    def test_explicit_industry_and_location(self):
        state = _make_state()
        context = _make_context(
            intent="search_companies",
            target_industry="Fintech",
            location="Amsterdam",
        )
        params = build_search_parameters(context, state, "t-4-basic")

        assert params["filters"]["industry"] == "Fintech"
        assert params["filters"]["location"] == "Amsterdam"

    def test_browse_mode_profile_fallback(self):
        state = _make_state(profile={
            "target_industry": "Healthcare",
            "target_location": "Munich",
        })
        context = _make_context(intent="search_companies")
        params = build_search_parameters(context, state, "t-4-browse", mode="browse")

        assert params["filters"]["industry"] == "Healthcare"
        assert params["filters"]["location"] == "Munich"

    def test_chat_mode_no_profile_industry_in_filters(self):
        state = _make_state(profile={"target_industry": "Healthcare"})
        context = _make_context(intent="search_companies")
        params = build_search_parameters(context, state, "t-4-chat", mode="chat")

        # In chat mode, profile industry should NOT be in hard filters
        assert params["filters"].get("industry") != "Healthcare"

    def test_chat_mode_technology_default(self):
        state = _make_state()
        context = _make_context(
            intent="search_companies",
            location="London",
        )
        params = build_search_parameters(context, state, "t-4-tech", mode="chat")

        assert params["filters"]["industry"] == "Technology"

    def test_strict_mode_no_technology_default(self):
        state = _make_state()
        context = _make_context(
            intent="search_companies",
            location="London",
            strict_industry=True,
        )
        params = build_search_parameters(context, state, "t-4-strict", mode="chat")

        # strict mode: no Technology default, but initial params may set industry
        # if target_industry was set. Here it wasn't, so no industry filter.
        # The initial block sets params["filters"]["industry"] = target_industry
        # only if target_industry is truthy. No target_industry here.
        assert params["filters"].get("industry") is None

    def test_soft_preferences_built(self):
        state = _make_state(profile={
            "target_industry": "Healthcare",
            "target_location": "Berlin",
            "target_company_type": "Startup",
            "visa_sponsorship_required": "yes",
        })
        context = _make_context(
            intent="search_companies",
            target_industry="AI",
            location="London",
        )
        params = build_search_parameters(context, state, "t-4-soft")

        # AI and London are hard filters, so they should NOT be in soft_preferences
        soft = params.get("soft_preferences", {})
        assert "industry" not in soft  # Already in hard filters
        assert "location" not in soft  # Already in hard filters
        # But company_type and visa_sponsorship should be soft
        assert soft.get("company_type") == "Startup"
        assert soft.get("visa_sponsorship") == "yes"

    def test_target_role_no_profile_leak_in_chat(self):
        """In chat mode, profile current_role should NOT leak into filters (stale role fix)."""
        state = _make_state(profile={
            "current_role": "Mechanical Engineer",
        })
        context = _make_context(
            intent="search_companies",
            target_industry="AI",
        )
        params = build_search_parameters(context, state, "t-4-role-chain")

        # FIX: profile role no longer leaks in chat mode
        assert "target_role" not in params["filters"]

    def test_target_role_profile_fallback_in_browse(self):
        """In browse mode, profile role IS used as fallback."""
        state = _make_state(profile={
            "current_role": "Mechanical Engineer",
        })
        context = _make_context(
            intent="search_companies",
            target_industry="AI",
        )
        params = build_search_parameters(context, state, "t-4-role-browse", mode="browse")

        assert params["filters"]["target_role"] == "Mechanical Engineer"

    def test_explicit_visa_as_hard_filter(self):
        state = _make_state()
        context = _make_context(
            intent="search_companies",
            target_industry="AI",
            visa_sponsorship="yes",
        )
        params = build_search_parameters(context, state, "t-4-visa")

        assert params["filters"]["visa_sponsorship"] == "yes"

    def test_explicit_working_language_as_hard_filter(self):
        state = _make_state()
        context = _make_context(
            intent="search_companies",
            target_industry="AI",
            working_language="German",
        )
        params = build_search_parameters(context, state, "t-4-lang")

        assert params["filters"]["working_language"] == "German"

    def test_cross_industry_enrichment_applied(self):
        state = _make_state()
        context = _make_context(
            intent="search_companies",
            target_industry="AI",
            cross_industry_enrichments={
                "industries_to_search": ["AI", "ML", "Data Science"],
            },
        )
        params = build_search_parameters(context, state, "t-4-cross")

        assert "industries" in params["filters"]

    def test_search_context_location_fallback(self):
        state = _make_state(search_context={
            "industry": "AI",
            "location": "Sticky London",
            "turn_number": 1,
            "source": "search_companies",
        })
        context = _make_context(intent="search_companies", target_industry="AI")
        params = build_search_parameters(context, state, "t-4-sticky-loc")

        assert params["filters"]["location"] == "Sticky London"

    def test_education_as_industry(self):
        state = _make_state()
        context = _make_context(intent="search_companies", education="Medicine")
        params = build_search_parameters(context, state, "t-4-edu")

        assert params["filters"]["industry"] == "Medicine"


# ============================================
# BRANCH 5: POST-PROCESSING (all branches)
# ============================================

class TestBranch5_PostProcessing:
    """Post-processing runs after ALL branches."""

    def test_limit_is_max_companies(self):
        state = _make_state()
        context = _make_context(intent="search_companies", target_industry="AI")
        params = build_search_parameters(context, state, "t-5-limit")

        assert params["limit"] == MAX_COMPANIES_PER_SEARCH

    def test_search_strategies_set(self):
        state = _make_state()
        context = _make_context(intent="search_companies", target_industry="AI")
        params = build_search_parameters(context, state, "t-5-strat")

        assert "text_search" in params["search_strategies"]
        assert "exact_match" in params["search_strategies"]
        assert "fuzzy_match" in params["search_strategies"]

    def test_empty_filters_stripped(self):
        state = _make_state()
        context = _make_context(
            intent="search_companies",
            target_industry="AI",
            company_type="",  # empty string
        )
        params = build_search_parameters(context, state, "t-5-strip")

        assert "" not in params["filters"].values()

    def test_normalized_keys_passed_through(self):
        state = _make_state(normalized_keys={
            "target_industry": "artificial_intelligence",
            "location": "london_uk",
        })
        context = _make_context(intent="search_companies", target_industry="AI")
        params = build_search_parameters(context, state, "t-5-keys")

        assert params["filters"]["_normalized_keys"]["target_industry"] == "artificial_intelligence"

    def test_explicit_fields_passed_through(self):
        state = _make_state(normalization_metadata={
            "explicit_fields": {"target_industry": True, "location": True},
        })
        context = _make_context(intent="search_companies", target_industry="AI")
        params = build_search_parameters(context, state, "t-5-explicit")

        assert params["filters"]["_explicit_fields"]["target_industry"] is True

    def test_refinement_keywords_passed_through(self):
        state = _make_state()
        state["refinement_keywords"] = ["startup", "small"]
        context = _make_context(intent="search_companies", target_industry="AI")
        params = build_search_parameters(context, state, "t-5-refine")

        assert params["filters"]["_refinement_keywords"] == ["startup", "small"]

    def test_raw_user_term_from_raw_extractions(self):
        state = _make_state(raw_extractions=[
            {"field_hint": "target_industry", "type_hint": "industry", "term": "semiconductor"},
        ])
        context = _make_context(intent="search_companies", target_industry="AI")
        params = build_search_parameters(context, state, "t-5-raw")

        assert params["raw_user_term"] == "semiconductor"

    def test_raw_user_term_from_normalization_metadata(self):
        state = _make_state(normalization_metadata={
            "field_results": {
                "target_industry": {"raw_input": "chip companies"},
            },
        })
        context = _make_context(intent="search_companies", target_industry="AI")
        params = build_search_parameters(context, state, "t-5-raw-meta")

        assert params["raw_user_term"] == "chip companies"

    def test_exclusions_applied_for_new_search(self):
        state = _make_state()
        context = _make_context(
            intent="search_companies",
            target_industry="AI",
            shown_companies=[{"name": "Acme"}, {"name": "WidgetCo"}],
            turn_type="new_search",
        )
        params = build_search_parameters(context, state, "t-5-excl-new")

        assert "Acme" in params["exclusions"]

    def test_exclusions_skipped_for_refinement(self):
        state = _make_state()
        context = _make_context(
            intent="search_companies",
            target_industry="AI",
            shown_companies=[{"name": "Acme"}],
            turn_type="refinement",
        )
        params = build_search_parameters(context, state, "t-5-excl-ref")

        assert params["exclusions"] == []

    def test_strict_industry_mode_from_target(self):
        state = _make_state()
        context = _make_context(
            intent="search_companies",
            target_industry="Quantum Computing",
        )
        params = build_search_parameters(context, state, "t-5-strict")

        assert params["strict_industry"] is True
        assert params["original_industry"] == "Quantum Computing"

    def test_no_strict_without_target_industry(self):
        state = _make_state()
        context = _make_context(
            intent="search_companies",
            location="London",
        )
        params = build_search_parameters(context, state, "t-5-nostrict")

        assert params["strict_industry"] is False


# ============================================
# CROSS-BRANCH: mode behavior
# ============================================

class TestModeBehavior:
    """Tests that mode=chat vs mode=browse affects profile fallback correctly."""

    def test_browse_adds_profile_industry(self):
        state = _make_state(profile={"target_industry": "Healthcare"})
        context = _make_context(intent="search_companies")
        params = build_search_parameters(context, state, "t-mode-browse", mode="browse")

        assert params["filters"].get("industry") == "Healthcare"

    def test_chat_does_not_add_profile_industry(self):
        state = _make_state(profile={"target_industry": "Healthcare"})
        context = _make_context(intent="search_companies")
        params = build_search_parameters(context, state, "t-mode-chat", mode="chat")

        assert params["filters"].get("industry") != "Healthcare"

    def test_browse_adds_profile_location(self):
        state = _make_state(profile={"target_location": "Munich"})
        context = _make_context(intent="search_companies")
        params = build_search_parameters(context, state, "t-mode-browse-loc", mode="browse")

        assert params["filters"].get("location") == "Munich"

    def test_chat_does_not_add_profile_location(self):
        state = _make_state(profile={"target_location": "Munich"})
        context = _make_context(intent="search_companies")
        params = build_search_parameters(context, state, "t-mode-chat-loc", mode="chat")

        assert params["filters"].get("location") is None


# ============================================
# BUG-DOCUMENTING TESTS (xfail)
# ============================================

class TestFixed_StaleRole:
    """FIXED: Stale profile role no longer leaks into unrelated searches."""

    def test_profile_role_does_not_leak_in_chat(self):
        """User searches 'AI companies in Netherlands' but has profile current_role='Mechanical Engineer'.
        In chat mode, the ME role should NOT become a hard filter."""
        state = _make_state(profile={
            "current_role": "Mechanical Engineer",
        })
        context = _make_context(
            intent="search_companies",
            target_industry="Artificial Intelligence",
            location="Netherlands",
        )
        params = build_search_parameters(context, state, "t-fixed-stale")

        assert "target_role" not in params["filters"]

    def test_profile_role_used_in_browse(self):
        """In browse mode, profile role IS used as fallback."""
        state = _make_state(profile={
            "current_role": "Mechanical Engineer",
        })
        context = _make_context(
            intent="search_companies",
            target_industry="AI",
        )
        params = build_search_parameters(context, state, "t-fixed-stale-browse", mode="browse")

        assert params["filters"]["target_role"] == "Mechanical Engineer"


class TestFixed_SoftPreferences:
    """FIXED: soft_preferences now built in ALL branches."""

    def test_get_more_has_soft_preferences(self):
        state = _make_state(
            current_search={"industry": "AI"},
            profile={
                "target_company_type": "Startup",
                "visa_sponsorship_required": "yes",
            },
        )
        context = _make_context(intent="get_more_results")
        params = build_search_parameters(context, state, "t-fixed-soft")

        assert "soft_preferences" in params
        assert params["soft_preferences"].get("company_type") == "Startup"

    def test_search_with_current_search_has_soft_preferences(self):
        state = _make_state(
            current_search={"industry": "AI"},
            profile={"target_company_type": "Startup"},
        )
        context = _make_context(intent="search_companies")
        params = build_search_parameters(context, state, "t-fixed-soft-2")

        assert "soft_preferences" in params

    def test_force_fresh_has_soft_preferences(self):
        state = _make_state(
            force_fresh=True,
            profile={"target_company_type": "Startup"},
        )
        context = _make_context(intent="search_companies", target_industry="AI")
        params = build_search_parameters(context, state, "t-fixed-soft-3")

        assert "soft_preferences" in params


class TestFixed_CrossIndustry:
    """FIXED: get_more_results branches now apply cross-industry enrichment."""

    def test_get_more_with_current_search_enriches(self):
        state = _make_state(current_search={"industry": "AI"})
        context = _make_context(
            intent="get_more_results",
            cross_industry_enrichments={
                "industries_to_search": ["AI", "Robotics", "Data Science"],
            },
        )
        params = build_search_parameters(context, state, "t-fixed-cross-1a")

        assert "industries" in params["filters"]

    def test_get_more_no_current_search_enriches(self):
        state = _make_state(search_context={
            "industry": "AI",
            "turn_number": 1,
            "source": "search_companies",
        })
        context = _make_context(
            intent="get_more_results",
            cross_industry_enrichments={
                "industries_to_search": ["AI", "Robotics"],
            },
        )
        params = build_search_parameters(context, state, "t-fixed-cross-1b")

        assert "industries" in params["filters"]


# ============================================
# STALE ROLE LEAK IN gather_search_context()
# ============================================

from graph.components.search.context import gather_search_context


class TestGatherSearchContextStaleRole:
    """Profile current_role must NOT leak into target_role in gather_search_context."""

    def _make_gather_state(self, *, intent="search_companies", profile=None,
                           normalized=None, extracted=None, turn_type="other"):
        return {
            "normalized_fields": normalized or {},
            "extracted_fields": extracted or {},
            "conversation_context": {},
            "extraction_metadata": {
                "intent": intent,
                "turn_classification": {"turn_type": turn_type},
            },
            "dimensions": {},
            "thread_id": "t-gather-test",
            "profile": profile or {},
            "normalization_metadata": {},
        }

    def test_profile_role_does_not_leak_into_target_role(self):
        """User has profile role 'Mechanical Engineer', asks about AI companies.
        target_role should be None, NOT 'Mechanical Engineer'."""
        state = self._make_gather_state(
            profile={"current_role": "Mechanical Engineer"},
            normalized={"target_industry": "AI"},
        )
        ctx = gather_search_context(state)
        assert ctx.get("target_role") is None, (
            f"Profile role leaked into target_role: {ctx.get('target_role')}"
        )

    def test_extracted_role_wins_over_profile(self):
        """When LLM extracts a role, it should appear in target_role."""
        state = self._make_gather_state(
            profile={"current_role": "Mechanical Engineer"},
            normalized={"target_role": "Data Scientist", "target_industry": "AI"},
        )
        ctx = gather_search_context(state)
        assert ctx.get("target_role") == "Data Scientist"

    def test_current_role_still_available_from_profile(self):
        """current_role should still be populated from profile (for resolve_target_role browse fallback)."""
        state = self._make_gather_state(
            profile={"current_role": "Mechanical Engineer"},
            normalized={"target_industry": "AI"},
        )
        ctx = gather_search_context(state)
        assert ctx.get("current_role") == "Mechanical Engineer"
        assert ctx.get("target_role") is None
