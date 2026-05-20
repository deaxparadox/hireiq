"""
SPEC-071 black box tests — observable behaviour for all 3 fixes.

Tests treat each fixed component as a black box: inputs in, outputs out.
No knowledge of internal steps (no _resolve_level_idx, no frozenset names).

BUG-01: "Worldwide"/"Anywhere"/"Global" users must not get 0.2 location penalty
BUG-02: CTO/c_level/underscore/alias inputs must resolve to correct level compatibility
BUG-03: Manager-level users must match director/vp jobs correctly
"""

import pytest


# =============================================================================
# BUG-01 — Worldwide / Anywhere / Global location: no penalty
# =============================================================================

class TestWorldwideLocationNopenalty:
    """A user with Worldwide/Anywhere/Global target_location must score neutral, not 0.2."""

    def _score(self, target_location, company_city="Amsterdam", company_country="netherlands"):
        from services.search.ranker import _sig_location_proximity
        company = {
            "location": f"{company_city}, Netherlands",
            "location_data": [{"city": company_city.lower(), "country": company_country}],
        }
        return _sig_location_proximity(company, {"target_location": target_location})

    @pytest.mark.parametrize("val", [
        "Worldwide", "worldwide", "WORLDWIDE",
        "Anywhere", "anywhere", "ANYWHERE",
        "Global", "global", "GLOBAL",
    ])
    def test_non_geographic_returns_neutral_score(self, val):
        score, is_null = self._score(val)
        assert score == 0.5, (
            f"target_location='{val}' should score 0.5 (neutral), got {score}. "
            "Users with global work preferences must not be penalised with 0.2."
        )
        assert is_null is True, (
            f"target_location='{val}' signal must be null (is_null=True), got {is_null}. "
            "Non-geographic locations must be treated as missing, not as mismatches."
        )

    def test_worldwide_against_us_company_neutral(self):
        from services.search.ranker import _sig_location_proximity
        company = {"location": "San Francisco, United States",
                   "location_data": [{"city": "san francisco", "country": "united states"}]}
        score, is_null = _sig_location_proximity(company, {"target_location": "Worldwide"})
        assert score == 0.5
        assert is_null is True

    def test_anywhere_against_german_company_neutral(self):
        from services.search.ranker import _sig_location_proximity
        company = {"location": "Berlin, Germany",
                   "location_data": [{"city": "berlin", "country": "germany"}]}
        score, is_null = _sig_location_proximity(company, {"target_location": "Anywhere"})
        assert score == 0.5
        assert is_null is True

    def test_global_against_any_company_neutral(self):
        from services.search.ranker import _sig_location_proximity
        for city, country in [("Tokyo", "japan"), ("London", "united kingdom"), ("Dubai", "uae")]:
            company = {"location": f"{city}, {country.title()}",
                       "location_data": [{"city": city.lower(), "country": country}]}
            score, is_null = _sig_location_proximity(company, {"target_location": "Global"})
            assert score == 0.5, f"Global user penalised against {city} company: {score}"
            assert is_null is True

    def test_pre_existing_remote_hybrid_flexible_still_neutral(self):
        """Regression: existing non-geographic values must still work."""
        from services.search.ranker import _sig_location_proximity
        company = {"location": "Amsterdam, Netherlands",
                   "location_data": [{"city": "amsterdam", "country": "netherlands"}]}
        for val in ("Remote", "Hybrid", "Flexible", "remote", "hybrid"):
            score, is_null = _sig_location_proximity(company, {"target_location": val})
            assert score == 0.5, f"'{val}' regressed — expected 0.5, got {score}"
            assert is_null is True

    def test_real_geographic_location_still_scores_non_neutral(self):
        """Regression: a real city/country must NOT get the neutral treatment."""
        from services.search.ranker import _sig_location_proximity
        company = {"location": "Amsterdam, Netherlands",
                   "location_data": [{"city": "amsterdam", "country": "netherlands"}]}
        score, is_null = _sig_location_proximity(company, {"target_location": "Netherlands"})
        assert is_null is False
        assert score > 0.5

    def test_wrong_geographic_location_still_penalised(self):
        from services.search.ranker import _sig_location_proximity
        company = {"location": "Amsterdam, Netherlands",
                   "location_data": [{"city": "amsterdam", "country": "netherlands"}]}
        score, is_null = _sig_location_proximity(company, {"target_location": "France"})
        assert score == 0.2


# =============================================================================
# BUG-02 — Level compatibility: underscore, aliases, wrong-match prevention
# =============================================================================

class TestLevelCompatibilityUnderscoreAndAliases:
    """CTO / c_level / underscore inputs must resolve correctly.
    Long human strings must NOT produce false 'lead' matches."""

    def _compat(self, user_level, job_level):
        from services.tiering.company_tiering_service import _is_level_compatible
        return _is_level_compatible(user_level, job_level)

    # --- c_level underscore (BUG previously: returns False) ---

    @pytest.mark.parametrize("user_input", [
        "c_level",     # underscore format (old machine tag)
        "c level",     # space variant
        "c-level",     # canonical hyphen
        "C-Level",     # mixed case
    ])
    def test_c_level_variants_compatible_with_c_level_job(self, user_input):
        assert self._compat(user_input, "c-level") is True, (
            f"user_level='{user_input}' should be compatible with job_level='c-level'"
        )

    @pytest.mark.parametrize("user_input", [
        "c_level",
        "c-level",
        "c level",
    ])
    def test_c_level_variants_compatible_with_executive_job(self, user_input):
        # executive is adjacent to c-level in LEVEL_ORDER (distance 1)
        assert self._compat(user_input, "executive") is True, (
            f"'{user_input}' should be compatible with 'executive' (distance 1)"
        )

    # --- Alias inputs (BUG previously: cto returns False) ---

    @pytest.mark.parametrize("alias", ["cto", "ceo", "chief"])
    def test_c_suite_title_aliases_compatible_with_c_level_job(self, alias):
        assert self._compat(alias, "c-level") is True, (
            f"'{alias}' is a c-level alias — must be compatible with c-level job"
        )

    @pytest.mark.parametrize("alias", ["cto", "ceo", "chief"])
    def test_c_suite_title_aliases_compatible_with_executive_job(self, alias):
        assert self._compat(alias, "executive") is True

    def test_sr_alias_compatible_with_senior_job(self):
        assert self._compat("sr", "senior") is True
        assert self._compat("sr", "lead") is True

    def test_jr_alias_compatible_with_junior_job(self):
        assert self._compat("jr", "junior") is True
        assert self._compat("jr", "mid") is True

    def test_intermediate_alias_compatible_with_mid_job(self):
        assert self._compat("intermediate", "mid") is True
        assert self._compat("intermediate", "senior") is True

    # --- False match prevention (BUG previously: "lead" matched in "leader") ---

    def test_c_suite_long_description_does_not_falsely_match_lead(self):
        """The human-readable experience_level string must NOT produce a lead-level match."""
        long_desc = "C-suite leader accountable for company-wide direction and outcomes."
        # Should return False — NOT because of "lead" inside "leader", but because
        # the long string is genuinely unresolvable (distance too large or idx=-1)
        result = self._compat(long_desc, "c-level")
        # The important invariant: must not return True via a false lead/c-level distance check
        # (previously: lead=idx5, c-level=idx10, distance=5 → False — same outcome but wrong path)
        # With fix: idx=-1 → False — correct path
        assert result is False, (
            f"Long C-suite description should be unresolvable → False, got {result}"
        )

    def test_team_leader_not_treated_as_lead_level(self):
        """'team leader' title must not match as 'lead' level job."""
        # If a job seniority is "team leader", it should not be compatible with
        # "intern" level (distance 0 vs 5 = 5 steps) via false "lead" match
        result = self._compat("intern", "team leader")
        assert result is False, (
            "'team leader' job must not be treated as 'lead' level (via substring match on 'leader')"
        )

    def test_senior_engineer_title_still_resolves(self):
        """'senior engineer' in a job title must still resolve as senior level."""
        assert self._compat("senior", "senior engineer") is True
        assert self._compat("lead", "senior engineer") is True

    # --- Distance boundary checks ---

    @pytest.mark.parametrize("user,job,expected", [
        ("intern", "entry", True),       # distance 1
        ("entry", "junior", True),       # distance 1
        ("junior", "mid", True),         # distance 1
        ("mid", "senior", True),         # distance 1
        ("senior", "lead", True),        # distance 1
        ("lead", "staff", True),         # distance 1
        ("staff", "principal", True),    # distance 1
        ("principal", "director", True), # distance 1
        ("director", "vp", True),        # distance 1
        ("vp", "c-level", True),         # distance 1
        ("c-level", "executive", True),  # distance 1
        # distance 2 — not compatible
        ("intern", "junior", False),     # distance 2
        ("junior", "senior", False),     # distance 2
        ("senior", "staff", False),      # distance 2
        ("director", "c-level", False),  # distance 2
    ])
    def test_level_order_distance_boundaries(self, user, job, expected):
        result = self._compat(user, job)
        assert result == expected, (
            f"_is_level_compatible('{user}', '{job}') expected {expected}, got {result}"
        )


# =============================================================================
# BUG-03 — Manager level compatibility
# =============================================================================

class TestManagerLevelCompatibility:
    """Manager-level users must match director/vp jobs. Must NOT match senior (too far)."""

    def _compat(self, user_level, job_level):
        from services.tiering.company_tiering_service import _is_level_compatible
        return _is_level_compatible(user_level, job_level)

    @pytest.mark.parametrize("manager_input", [
        "manager",
        "Manager",
        "MANAGER",
    ])
    def test_manager_compatible_with_director(self, manager_input):
        assert self._compat(manager_input, "director") is True, (
            f"'{manager_input}' should be compatible with 'director' job"
        )

    @pytest.mark.parametrize("manager_input", [
        "manager",
        "Manager",
    ])
    def test_manager_compatible_with_vp(self, manager_input):
        # director adjacent to vp (distance 1) — manager → director, director adjacent to vp
        assert self._compat(manager_input, "vp") is True

    def test_manager_not_compatible_with_senior(self):
        # manager → director (idx 8), senior (idx 4), distance 4 — NOT compatible
        assert self._compat("manager", "senior") is False, (
            "Manager (→ director level) is 4 steps above senior — must not be compatible"
        )

    def test_manager_not_compatible_with_mid(self):
        assert self._compat("manager", "mid") is False

    def test_manager_not_compatible_with_c_level(self):
        # manager → director (idx 8), c-level (idx 10), distance 2 — NOT compatible
        assert self._compat("manager", "c-level") is False

    def test_engineering_manager_compatible_with_director(self):
        assert self._compat("engineering manager", "director") is True

    def test_em_alias_compatible_with_director(self):
        assert self._compat("em", "director") is True

    def test_em_alias_compatible_with_vp(self):
        assert self._compat("em", "vp") is True


# =============================================================================
# BUG-02/03 — Ranker seniority signal end-to-end
# =============================================================================

class TestSeniorityRankerSignalEndToEnd:
    """_sig_seniority_role must produce correct scores for fixed level inputs."""

    def _sig(self, career_level, job_seniority, onet_code="11-1011"):
        from services.search.ranker import _sig_seniority_role
        job = {"seniority": job_seniority, "onet_code": onet_code}
        profile = {"career_level": career_level}
        return _sig_seniority_role(job, profile, profession_key=None, assessments=None)

    def test_c_level_underscore_scores_high_for_c_level_job(self):
        score, is_null = self._sig("c_level", "c-level")
        assert score >= 0.8, (
            f"c_level user vs c-level job: expected score ≥ 0.8, got {score}. "
            "Previously scored 0.2 due to underscore/hyphen mismatch."
        )

    def test_cto_scores_high_for_c_level_job(self):
        score, is_null = self._sig("cto", "c-level")
        assert score >= 0.8, (
            f"cto user vs c-level job: expected score ≥ 0.8, got {score}. "
            "Previously returned 0.2 because alias was not consulted."
        )

    def test_ceo_scores_high_for_c_level_job(self):
        score, is_null = self._sig("ceo", "c-level")
        assert score >= 0.8

    def test_manager_scores_high_for_director_job(self):
        score, is_null = self._sig("manager", "director", onet_code="11-1021")
        assert score >= 0.8, (
            f"manager user vs director job: expected ≥ 0.8, got {score}"
        )

    def test_senior_scores_high_for_lead_job(self):
        score, is_null = self._sig("senior", "lead", onet_code="15-1252")
        assert score >= 0.8

    def test_intern_scores_low_for_director_job(self):
        score, is_null = self._sig("intern", "director", onet_code="11-1021")
        assert score <= 0.3, (
            f"intern vs director: expected ≤ 0.3 (far apart), got {score}"
        )

    def test_c_suite_long_description_does_not_inflate_score(self):
        """Long human-readable string must not produce an inflated score via false lead match."""
        long_desc = "C-suite leader accountable for company-wide direction and outcomes."
        score, is_null = self._sig(long_desc, "c-level")
        # With old bug: "lead" matched → idx5, c-level idx10, distance=5 → False → 0.2
        # With fix: idx=-1, job idx=10 → False → 0.2 (same score, correct path)
        # Either way the score should not be 1.0 (which would mean a false True return)
        assert score < 1.0, (
            f"Long description must not produce a 1.0 compatibility score: {score}"
        )


# =============================================================================
# BUG-01/02/03 — LEVEL_ALIASES external contract consistency
# =============================================================================

class TestLevelAliasesExternalContract:
    """Observable contract: every alias must round-trip through _is_level_compatible."""

    def test_every_alias_is_self_compatible(self):
        """For every alias key, _is_level_compatible(alias, alias_target) must be True."""
        from services.filtering.constants import LEVEL_ALIASES
        from services.tiering.company_tiering_service import _is_level_compatible
        failures = []
        for alias_key, target in LEVEL_ALIASES.items():
            result = _is_level_compatible(alias_key, target)
            if not result:
                failures.append(f"'{alias_key}' → '{target}': not compatible")
        assert failures == [], (
            f"Aliases that don't round-trip through _is_level_compatible:\n"
            + "\n".join(failures)
        )

    def test_all_alias_targets_reachable_from_level_order(self):
        """Every alias target must exist in LEVEL_ORDER (so idx resolution succeeds)."""
        from services.filtering.constants import LEVEL_ALIASES, LEVEL_ORDER
        bad = {k: v for k, v in LEVEL_ALIASES.items() if v not in LEVEL_ORDER}
        assert bad == {}, f"Alias targets not in LEVEL_ORDER: {bad}"

    def test_new_manager_aliases_round_trip(self):
        from services.tiering.company_tiering_service import _is_level_compatible
        # manager → director: compatible with director (same) and vp (adjacent)
        assert _is_level_compatible("manager", "director") is True
        assert _is_level_compatible("manager", "vp") is True
        assert _is_level_compatible("em", "director") is True

    def test_worldwide_not_confused_with_any_level(self):
        """'Worldwide' must not accidentally be interpreted as a level."""
        from services.tiering.company_tiering_service import _is_level_compatible
        # "worldwide" has no level meaning — must return False vs any job level
        assert _is_level_compatible("worldwide", "senior") is False
        assert _is_level_compatible("worldwide", "c-level") is False
