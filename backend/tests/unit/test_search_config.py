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
    BUCKET_WEIGHTS,
    SENIORITY_MISALIGNMENT_PENALTY,
    LOCATION_CONTINENT_MATCH_SCORE,
    STARTUP_MAX_EMPLOYEES, ENTERPRISE_MIN_EMPLOYEES,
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


class TestBucketWeights:
    def test_all_buckets_present(self):
        assert set(BUCKET_WEIGHTS.keys()) == {"A", "B", "C"}

    def test_each_bucket_sums_to_one(self):
        for bucket, weights in BUCKET_WEIGHTS.items():
            total = sum(weights.values())
            assert abs(total - 1.0) < 1e-9, f"Bucket {bucket} weights sum to {total}"

    def test_all_values_positive(self):
        for bucket, weights in BUCKET_WEIGHTS.items():
            for signal, w in weights.items():
                assert w > 0, f"BUCKET_WEIGHTS[{bucket}][{signal}] must be positive"

    def test_industry_alignment_only_in_watchlist(self):
        assert "industry_alignment" not in BUCKET_WEIGHTS["A"]
        assert "industry_alignment" not in BUCKET_WEIGHTS["B"]
        assert "industry_alignment" in BUCKET_WEIGHTS["C"]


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
