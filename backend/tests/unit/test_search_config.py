"""Validation tests for central search config."""

from config.search_config import (
    WEIGHT_ROLE, WEIGHT_SKILLS, WEIGHT_SENIORITY, WEIGHT_SALARY,
    WEIGHT_LOCATION, WEIGHT_LANGUAGE, WEIGHT_FRESHNESS, WEIGHT_COMPANY_TYPE,
    SKILLS_BAND_FULL, SKILLS_BAND_HIGH, SKILLS_BAND_MID,
    SKILLS_SCORE_FULL, SKILLS_SCORE_HIGH, SKILLS_SCORE_MID, SKILLS_SCORE_ZERO,
    FRESHNESS_RECENT_DAYS, FRESHNESS_MODERATE_DAYS,
    FRESHNESS_SCORE_RECENT, FRESHNESS_SCORE_MODERATE, FRESHNESS_SCORE_OLD,
    ROLE_MATCH_ONET_EXACT, ROLE_MATCH_ONET_FAMILY, ROLE_MATCH_CATEGORY,
    ROLE_MATCH_TITLE, ROLE_MATCH_SKILLS_BOOST,
    TIER_DEFAULT_SCORES,
    SENIORITY_MISALIGNMENT_PENALTY,
    LOCATION_CONTINENT_MATCH_SCORE,
    STARTUP_MAX_EMPLOYEES, ENTERPRISE_MIN_EMPLOYEES,
    MODE_FILTER_CONFIG, MODE_FILTER_DEFAULT,
    SEARCH_CACHE_TTL_SECONDS, SEARCH_CACHE_MAX_ENTRIES,
    SEARCH_PIPELINE_TIMEOUT, RETRIEVAL_TIMEOUT,
    MAX_COMPANIES_PER_SEARCH, MIN_DB_RESULTS_BEFORE_LLM_FALLBACK,
    TIERING_MAX_TOTAL_JOBS, TIERING_MAX_JOBS_PER_COMPANY,
    JOB_MATCHING_MAX_TOTAL_JOBS, JOB_MATCHING_MAX_JOBS_PER_COMPANY,
)


class TestWeights:
    def test_weights_sum_to_one(self):
        total = (
            WEIGHT_ROLE + WEIGHT_SKILLS + WEIGHT_SENIORITY + WEIGHT_SALARY
            + WEIGHT_LOCATION + WEIGHT_LANGUAGE + WEIGHT_FRESHNESS + WEIGHT_COMPANY_TYPE
        )
        assert abs(total - 1.0) < 1e-9, f"Weights sum to {total}, expected 1.0"

    def test_all_weights_positive(self):
        for name, w in [
            ("role", WEIGHT_ROLE), ("skills", WEIGHT_SKILLS),
            ("seniority", WEIGHT_SENIORITY), ("salary", WEIGHT_SALARY),
            ("location", WEIGHT_LOCATION), ("language", WEIGHT_LANGUAGE),
            ("freshness", WEIGHT_FRESHNESS), ("company_type", WEIGHT_COMPANY_TYPE),
        ]:
            assert w > 0, f"{name} weight must be positive, got {w}"


class TestSkillsBands:
    def test_bands_ordered(self):
        assert SKILLS_BAND_FULL > SKILLS_BAND_HIGH > SKILLS_BAND_MID

    def test_scores_ordered(self):
        assert SKILLS_SCORE_FULL > SKILLS_SCORE_HIGH > SKILLS_SCORE_MID > SKILLS_SCORE_ZERO

    def test_scores_in_range(self):
        for s in [SKILLS_SCORE_FULL, SKILLS_SCORE_HIGH, SKILLS_SCORE_MID, SKILLS_SCORE_ZERO]:
            assert 0 <= s <= 1.0


class TestFreshness:
    def test_days_ordered(self):
        assert FRESHNESS_MODERATE_DAYS > FRESHNESS_RECENT_DAYS

    def test_scores_ordered(self):
        assert FRESHNESS_SCORE_RECENT > FRESHNESS_SCORE_MODERATE > FRESHNESS_SCORE_OLD


class TestModeFilterConfig:
    def test_all_modes_present(self):
        assert set(MODE_FILTER_CONFIG.keys()) == {"browse", "chat", "auto_draft"}

    def test_required_keys_per_mode(self):
        required = {"composite_floor", "threshold_auto", "threshold_show", "threshold_watch"}
        for mode, cfg in MODE_FILTER_CONFIG.items():
            missing = required - set(cfg.keys())
            assert not missing, f"Mode '{mode}' missing keys: {missing}"

    def test_default_is_chat(self):
        assert MODE_FILTER_DEFAULT == MODE_FILTER_CONFIG["chat"]


class TestThresholds:
    def test_all_positive(self):
        for name, val in [
            ("SEARCH_CACHE_TTL_SECONDS", SEARCH_CACHE_TTL_SECONDS),
            ("SEARCH_CACHE_MAX_ENTRIES", SEARCH_CACHE_MAX_ENTRIES),
            ("SEARCH_PIPELINE_TIMEOUT", SEARCH_PIPELINE_TIMEOUT),
            ("RETRIEVAL_TIMEOUT", RETRIEVAL_TIMEOUT),
            ("MAX_COMPANIES_PER_SEARCH", MAX_COMPANIES_PER_SEARCH),
            ("MIN_DB_RESULTS_BEFORE_LLM_FALLBACK", MIN_DB_RESULTS_BEFORE_LLM_FALLBACK),
            ("SENIORITY_MISALIGNMENT_PENALTY", SENIORITY_MISALIGNMENT_PENALTY),
            ("LOCATION_CONTINENT_MATCH_SCORE", LOCATION_CONTINENT_MATCH_SCORE),
            ("STARTUP_MAX_EMPLOYEES", STARTUP_MAX_EMPLOYEES),
            ("ENTERPRISE_MIN_EMPLOYEES", ENTERPRISE_MIN_EMPLOYEES),
            ("TIERING_MAX_TOTAL_JOBS", TIERING_MAX_TOTAL_JOBS),
            ("TIERING_MAX_JOBS_PER_COMPANY", TIERING_MAX_JOBS_PER_COMPANY),
            ("JOB_MATCHING_MAX_TOTAL_JOBS", JOB_MATCHING_MAX_TOTAL_JOBS),
            ("JOB_MATCHING_MAX_JOBS_PER_COMPANY", JOB_MATCHING_MAX_JOBS_PER_COMPANY),
        ]:
            assert val > 0, f"{name} must be positive, got {val}"

    def test_startup_below_enterprise(self):
        assert STARTUP_MAX_EMPLOYEES < ENTERPRISE_MIN_EMPLOYEES


class TestRoleMatchScoring:
    def test_scores_ordered(self):
        assert ROLE_MATCH_ONET_EXACT > ROLE_MATCH_ONET_FAMILY > ROLE_MATCH_CATEGORY > ROLE_MATCH_TITLE > ROLE_MATCH_SKILLS_BOOST

    def test_scores_in_range(self):
        for s in [ROLE_MATCH_ONET_EXACT, ROLE_MATCH_ONET_FAMILY, ROLE_MATCH_CATEGORY,
                  ROLE_MATCH_TITLE, ROLE_MATCH_SKILLS_BOOST]:
            assert 0 < s <= 1.0


class TestTierDefaults:
    def test_all_tiers_present(self):
        assert set(TIER_DEFAULT_SCORES.keys()) == {"A", "B", "C"}

    def test_scores_ordered(self):
        assert TIER_DEFAULT_SCORES["A"] > TIER_DEFAULT_SCORES["B"] > TIER_DEFAULT_SCORES["C"]
