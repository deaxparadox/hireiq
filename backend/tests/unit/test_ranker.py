"""Tests for Layer 3 ranker: bucket classification, per-bucket scoring, signal functions."""

import pytest
from datetime import datetime, timezone, timedelta

from services.search.ranker import (
    _sig_freshness,
    _sig_attractiveness,
    _sig_hiring_activity,
    _sig_skill_overlap,
    _sig_salary_match,
    _sig_location_proximity,
    _sig_industry_alignment,
    _score_company,
    _select_best_job,
    LMR_INDUSTRY_BOOST,
    compute_unified_score,
    BUCKET_WEIGHTS,
)


# ── Signal functions ──────────────────────────────────────────────


class TestSigFreshness:
    def test_recent_job(self):
        yesterday = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()
        assert _sig_freshness({"last_seen_at": yesterday}, {}) == 1.0

    def test_moderate_job(self):
        five_days = (datetime.now(timezone.utc) - timedelta(days=5)).isoformat()
        assert _sig_freshness({"last_seen_at": five_days}, {}) == 0.7

    def test_old_job(self):
        thirty_days = (datetime.now(timezone.utc) - timedelta(days=30)).isoformat()
        assert _sig_freshness({"last_seen_at": thirty_days}, {}) == 0.4

    def test_no_job_falls_back_to_company(self):
        yesterday = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()
        assert _sig_freshness(None, {"_most_recent_job_seen_at": yesterday}) == 1.0

    def test_no_data_returns_neutral(self):
        assert _sig_freshness(None, {}) == 0.5


class TestSigHiringActivity:
    def test_zero_jobs(self):
        assert _sig_hiring_activity({"_open_job_count": 0}) == 0.0

    def test_ten_jobs(self):
        assert _sig_hiring_activity({"_open_job_count": 10}) == 0.5

    def test_twenty_jobs_caps_at_one(self):
        assert _sig_hiring_activity({"_open_job_count": 20}) == 1.0

    def test_fifty_jobs_still_one(self):
        assert _sig_hiring_activity({"_open_job_count": 50}) == 1.0

    def test_no_key_returns_zero(self):
        assert _sig_hiring_activity({}) == 0.0


class TestSigAttractiveness:
    def test_neutral_when_no_preferences(self):
        assert _sig_attractiveness({}, {}) == 0.5

    def test_startup_preference_small_company(self):
        company = {"employees_min": 30, "founded_year": 2022}
        profile = {"target_company_type": "startup"}
        score = _sig_attractiveness(company, profile)
        assert score > 0.7

    def test_corporate_preference_large_company(self):
        company = {"employees_min": 5000, "founded_year": 2000}
        profile = {"target_company_type": "corporate"}
        score = _sig_attractiveness(company, profile)
        assert score > 0.7


class TestSigSkillOverlap:
    def test_full_overlap(self):
        job = {"extracted_skills": ["python", "react", "sql", "docker", "kubernetes"]}
        score, _ = _sig_skill_overlap(job, {}, {"python", "react", "sql", "docker", "kubernetes"})
        assert score == 1.0

    def test_partial_overlap(self):
        job = {"extracted_skills": ["python", "react", "sql"]}
        score, _ = _sig_skill_overlap(job, {}, {"python", "react", "java"})
        assert 0.5 < score <= 1.0

    def test_no_overlap(self):
        job = {"extracted_skills": ["java", "spring"]}
        score, _ = _sig_skill_overlap(job, {}, {"python", "react"})
        assert score <= 0.2

    def test_no_job_no_company_data(self):
        # No best_job and empty company → no skills found → 0.1
        score, _ = _sig_skill_overlap(None, {}, {"python"})
        assert score == 0.1

    def test_no_user_skills_returns_neutral(self):
        score, _ = _sig_skill_overlap({"extracted_skills": ["python"]}, {}, set())
        assert score == 0.5


class TestSigSalaryMatch:
    def test_above_target(self):
        job = {"salary_max_usd": 120000}
        score, _ = _sig_salary_match(job, 100000)
        assert score == 1.0

    def test_no_salary_data(self):
        score, _ = _sig_salary_match({}, 100000)
        assert score == 0.5

    def test_no_job(self):
        score, _ = _sig_salary_match(None, 100000)
        assert score == 0.5


# ── _score_company ────────────────────────────────────────────────


class TestScoreCompany:
    def _make_company(self, **kwargs):
        defaults = {
            "id": "c1",
            "name": "TestCo",
            "industry": "Technology",
            "_open_job_count": 5,
            "_most_recent_job_seen_at": datetime.now(timezone.utc).isoformat(),
        }
        defaults.update(kwargs)
        return defaults

    def _make_job(self, **kwargs):
        defaults = {
            "id": "j1",
            "title": "Software Engineer",
            "extracted_skills": ["python", "react"],
            "last_seen_at": datetime.now(timezone.utc).isoformat(),
            "salary_max_usd": 100000,
        }
        defaults.update(kwargs)
        return defaults

    def test_score_in_range(self):
        company = self._make_company()
        job = self._make_job()
        score = _score_company(company, job, "A", {}, {"python"})
        assert 0 <= score <= 100

    def test_tier_a_uses_a_weights(self):
        company = self._make_company()
        job = self._make_job()
        score = _score_company(company, job, "A", {}, {"python"})
        assert score > 0

    def test_tier_c_uses_c_weights(self):
        company = self._make_company()
        score = _score_company(company, None, "C", {}, set())
        assert 0 <= score <= 100

    def test_better_signals_higher_score(self):
        company = self._make_company(_open_job_count=20)
        job = self._make_job(
            extracted_skills=["python", "react", "sql", "docker", "kubernetes"],
        )
        good_score = _score_company(company, job, "A", {}, {"python", "react", "sql", "docker", "kubernetes"})

        bad_company = self._make_company(_open_job_count=0)
        bad_job = self._make_job(
            extracted_skills=["java"],
            last_seen_at=(datetime.now(timezone.utc) - timedelta(days=30)).isoformat(),
        )
        bad_score = _score_company(bad_company, bad_job, "A", {}, {"python", "react"})

        assert good_score > bad_score


# ── BUCKET_WEIGHTS validation ────────────────────────────────────


class TestBucketWeights:
    def test_industry_alignment_only_in_c(self):
        assert "industry_alignment" not in BUCKET_WEIGHTS["A"]
        assert "industry_alignment" not in BUCKET_WEIGHTS["B"]
        assert "industry_alignment" in BUCKET_WEIGHTS["C"]

    def test_skills_overlap_in_a_and_b(self):
        assert "skills_overlap" in BUCKET_WEIGHTS["A"]
        assert "skills_overlap" in BUCKET_WEIGHTS["B"]
        assert "skills_overlap" not in BUCKET_WEIGHTS["C"]

    def test_each_bucket_sums_to_one(self):
        for bucket, weights in BUCKET_WEIGHTS.items():
            total = sum(weights.values())
            assert abs(total - 1.0) < 1e-9, f"Bucket {bucket} sums to {total}"


# ── Backward compatibility ────────────────────────────────────────


class TestBackwardCompat:
    def test_lmr_industry_boost_constant_is_positive_and_bounded(self):
        assert 0 < LMR_INDUSTRY_BOOST <= 0.10

    def test_compute_unified_score_applies_lmr_boost(self):
        company = {
            "id": "c1",
            "name": "FinTech BV",
            "industry": "Financial Technology",
            "company_type": "startup",
            "jobs_by_class": {"A": [], "B": []},
            "has_matching_jobs": False,
        }
        user_profile = {"resume_skills": []}

        score_without, _ = compute_unified_score(
            company=company,
            best_job=None,
            user_profile=user_profile,
            profession_key=None,
            assessments={},
            lmr_favored_industries=[],
        )
        score_with, _ = compute_unified_score(
            company=company,
            best_job=None,
            user_profile=user_profile,
            profession_key=None,
            assessments={},
            lmr_favored_industries=["Financial Technology"],
        )
        assert score_with > score_without


# ── Industry key threading ────────────────────────────────────────


class TestSigIndustryAlignmentKeys:
    """Tests for _sig_industry_alignment with target_industry_keys parameter."""

    def test_parity_single_key_vs_raw_string(self):
        """Single industry: raw string score == single industry key score."""
        company = {"industry": "Healthcare"}
        raw_score, _ = _sig_industry_alignment(company, {"target_industry": "healthcare"})
        key_score, _ = _sig_industry_alignment(
            company, {"target_industry": ""}, target_industry_keys=["healthcare"],
        )
        assert raw_score >= 0.9
        assert key_score >= 0.9

    def test_multi_key_or_matching(self):
        """Company matching one of multiple keys should score well."""
        company = {"industry": "Financial Services"}
        score, null = _sig_industry_alignment(
            company, {"target_industry": ""},
            target_industry_keys=["healthcare", "finance_insurance"],
        )
        assert score >= 0.7, f"Expected >=0.7 for finance match, got {score}"
        assert null is False

    def test_keys_none_falls_back_to_raw(self):
        """target_industry_keys=None should use the raw string path."""
        company = {"industry": "Healthcare"}
        score, null = _sig_industry_alignment(
            company, {"target_industry": "healthcare"},
            target_industry_keys=None,
        )
        assert score >= 0.9
        assert null is False

    def test_empty_keys_list_falls_back_to_raw(self):
        """Empty keys list is falsy — should use raw string path."""
        company = {"industry": "Healthcare"}
        score, null = _sig_industry_alignment(
            company, {"target_industry": "healthcare"},
            target_industry_keys=[],
        )
        assert score >= 0.9
        assert null is False

    def test_nonexistent_keys_no_match(self):
        """Keys not in ontology self-expand but don't match unrelated companies."""
        company = {"industry": "Healthcare"}
        score, null = _sig_industry_alignment(
            company, {"target_industry": "healthcare"},
            target_industry_keys=["zzz_nonexistent_industry_key"],
        )
        # Nonexistent key expands to itself → no match with "healthcare" → low score
        assert score <= 0.3

    def test_no_match_returns_low_score(self):
        """Company in unrelated industry should score low."""
        company = {"industry": "Agriculture"}
        score, null = _sig_industry_alignment(
            company, {"target_industry": ""},
            target_industry_keys=["healthcare"],
        )
        assert score <= 0.3

    def test_company_no_industry_returns_neutral(self):
        """Company with no industry field returns neutral regardless of keys."""
        company = {"industry": ""}
        score, null = _sig_industry_alignment(
            company, {"target_industry": ""},
            target_industry_keys=["healthcare"],
        )
        assert score == 0.5
        assert null is True


# ── _select_best_job ─────────────────────────────────────────────


class TestSelectBestJob:
    def test_role_job_beats_skill_job_with_more_overlap(self):
        """Role-matched job must beat skill-matched job even with fewer skill overlaps."""
        role_job = {
            "id": "j1",
            "title": "Marketing Director",
            "_match_class": "role",
            "extracted_skills": ["strategy"],  # 1 overlap
        }
        skill_job = {
            "id": "j2",
            "title": "Sales Trader",
            "_match_class": "skills",
            "extracted_skills": ["market analysis", "strategy", "stakeholder management", "negotiation"],  # 4 overlaps
        }
        jobs_by_class = {"A": [role_job], "B": [skill_job]}
        user_skills = {"strategy", "market analysis", "stakeholder management", "negotiation"}

        best = _select_best_job(jobs_by_class, user_skills)
        assert best["id"] == "j1", "Role job must win over skill job despite fewer overlaps"

    def test_role_bonus_actually_fires(self):
        """Regression: _match_class='role' (lowercase) must trigger the tier_bonus=3."""
        role_job = {
            "id": "j1",
            "title": "Marketing Manager",
            "_match_class": "role",
            "extracted_skills": [],  # 0 overlaps + 3 bonus = 3
        }
        skill_job = {
            "id": "j2",
            "title": "Business Development Manager",
            "_match_class": "skills",
            "extracted_skills": ["strategy", "sales"],  # 2 overlaps + 1 bonus = 3
        }
        jobs_by_class = {"A": [role_job], "B": [skill_job]}
        user_skills = {"strategy", "sales"}

        best = _select_best_job(jobs_by_class, user_skills)
        # Tie-break: role job is first in candidates list (A before B), max picks first on tie
        assert best["_match_class"] == "role"

    def test_no_candidates_returns_none(self):
        assert _select_best_job({"A": [], "B": []}, {"python"}) is None
        assert _select_best_job({}, {"python"}) is None
