"""Tests for employer/services/reverse_matching_service.py — Story 8."""

import pytest
from employer.services.reverse_matching_service import (
    _skills_overlap,
    _experience_fit,
    _location_match,
    _assessment_strength,
    _profile_freshness,
    _check_dealbreakers,
    _apply_signal_boost,
    CandidateMatchResult,
    ReverseMatchingService,
)
from unittest.mock import AsyncMock, MagicMock


# ── _skills_overlap ───────────────────────────────────────────────────────────

class TestSkillsOverlap:
    def test_all_must_haves_matched(self):
        score, matched, missing = _skills_overlap(
            ["Python", "SQL", "FastAPI"],
            must_haves=["Python", "SQL"],
            nice_to_haves=[],
        )
        assert score == 1.0
        assert set(matched) == {"Python", "SQL"}
        assert missing == []

    def test_no_must_haves_matched(self):
        score, matched, missing = _skills_overlap(
            ["Java", "Spring"],
            must_haves=["Python", "SQL"],
            nice_to_haves=[],
        )
        assert score <= 0.3   # 0%*0.7 + 100%*0.3 (no nice-to-haves penalty) = 0.3
        assert matched == []
        assert set(missing) == {"Python", "SQL"}

    def test_partial_must_haves(self):
        score, matched, missing = _skills_overlap(
            ["Python"],
            must_haves=["Python", "SQL"],
            nice_to_haves=[],
        )
        assert 0.3 < score < 0.8
        assert "Python" in matched
        assert "SQL" in missing

    def test_nice_to_haves_boost_score(self):
        score_without, _, _ = _skills_overlap(
            ["Python", "SQL"],
            must_haves=["Python", "SQL"],
            nice_to_haves=[],
        )
        score_with, _, _ = _skills_overlap(
            ["Python", "SQL", "Docker"],
            must_haves=["Python", "SQL"],
            nice_to_haves=["Docker"],
        )
        assert score_with >= score_without

    def test_no_requirements_returns_neutral(self):
        score, matched, missing = _skills_overlap(["Python"], [], [])
        assert score == 0.5

    def test_case_insensitive_matching(self):
        score, matched, _ = _skills_overlap(
            ["python", "SQL"],
            must_haves=["Python", "sql"],
            nice_to_haves=[],
        )
        assert score == 1.0
        assert len(matched) == 2

    def test_empty_candidate_skills_zero_match(self):
        score, matched, missing = _skills_overlap(
            [],
            must_haves=["Python", "SQL"],
            nice_to_haves=[],
        )
        assert score <= 0.3   # 0%*0.7 + 100%*0.3 = 0.3
        assert matched == []


# ── _experience_fit ───────────────────────────────────────────────────────────

class TestExperienceFit:
    def test_exact_required_years(self):
        score = _experience_fit(5, required_years=5, seniority_level="senior")
        assert score >= 0.8

    def test_over_required_years(self):
        score = _experience_fit(8, required_years=5, seniority_level="senior")
        assert score >= 0.8

    def test_under_required_years(self):
        score = _experience_fit(2, required_years=5, seniority_level="senior")
        assert score < 0.7

    def test_zero_required_years_uses_seniority_range(self):
        score_in_range = _experience_fit(3, required_years=0, seniority_level="mid")
        score_out_range = _experience_fit(0, required_years=0, seniority_level="senior")
        assert score_in_range > score_out_range

    def test_none_candidate_years_returns_neutral(self):
        score = _experience_fit(None, required_years=5, seniority_level="senior")
        assert score == 0.5


# ── _location_match ───────────────────────────────────────────────────────────

class TestLocationMatch:
    def test_remote_role_always_matches(self):
        score = _location_match("Tokyo", "Amsterdam", work_mode="remote")
        assert score == 1.0

    def test_exact_city_match(self):
        score = _location_match("Amsterdam", "Amsterdam", work_mode="hybrid")
        assert score == 1.0

    def test_partial_city_match(self):
        score = _location_match("Amsterdam", "Amsterdam, Netherlands", work_mode="hybrid")
        assert score >= 0.8

    def test_same_country_partial_match(self):
        score = _location_match("Rotterdam, Netherlands", "Amsterdam, Netherlands", work_mode="onsite")
        assert 0.4 < score < 0.9

    def test_different_country_low_score(self):
        score = _location_match("Tokyo, Japan", "Amsterdam, Netherlands", work_mode="onsite")
        assert score <= 0.3

    def test_flexible_candidate_high_score(self):
        score = _location_match("flexible", "Amsterdam", work_mode="hybrid")
        assert score >= 0.7

    def test_missing_candidate_location_neutral(self):
        score = _location_match(None, "Amsterdam", work_mode="hybrid")
        assert score == 0.5


# ── _assessment_strength ──────────────────────────────────────────────────────

class TestAssessmentStrength:
    def test_high_credibility(self):
        score = _assessment_strength({"overall_credibility": 0.9})
        assert score == 0.9

    def test_low_credibility(self):
        score = _assessment_strength({"overall_credibility": 0.2})
        assert score == 0.2

    def test_no_assessment_returns_neutral(self):
        assert _assessment_strength(None) == 0.5
        assert _assessment_strength({}) == 0.5

    def test_invalid_value_returns_neutral(self):
        assert _assessment_strength({"overall_credibility": "bad"}) == 0.5

    def test_clamped_to_zero_one(self):
        assert _assessment_strength({"overall_credibility": 1.5}) == 1.0
        assert _assessment_strength({"overall_credibility": -0.5}) == 0.0


# ── _check_dealbreakers ───────────────────────────────────────────────────────

class TestCheckDealbreakers:
    def _profile(self, **kwargs):
        base = {
            "target_industry": "Technology",
            "target_location": "Amsterdam",
            "remote_preference": "hybrid",
            "current_role": "Software Engineer",
            "resume_skills": ["Python", "SQL"],
        }
        base.update(kwargs)
        return base

    def test_no_dealbreakers_returns_none(self):
        assert _check_dealbreakers(self._profile(), []) is None

    def test_matching_dealbreaker_returns_it(self):
        profile = self._profile(target_industry="Tobacco")
        result = _check_dealbreakers(profile, ["no tobacco"])
        assert result == "no tobacco"

    def test_non_matching_dealbreaker_returns_none(self):
        result = _check_dealbreakers(self._profile(), ["no finance"])
        assert result is None

    def test_dealbreaker_without_prefix(self):
        profile = self._profile(target_location="London")
        result = _check_dealbreakers(profile, ["london"])
        assert result == "london"

    def test_multiple_dealbreakers_returns_first_hit(self):
        profile = self._profile(target_industry="Finance")
        result = _check_dealbreakers(profile, ["no tobacco", "no finance"])
        assert result == "no finance"


# ── _apply_signal_boost ───────────────────────────────────────────────────────

class TestSignalBoost:
    def test_interested_boosts_score(self):
        assert _apply_signal_boost(70.0, "interested") == 75.0

    def test_skipped_reduces_score(self):
        assert _apply_signal_boost(70.0, "skipped") == 65.0

    def test_no_signal_unchanged(self):
        assert _apply_signal_boost(70.0, None) == 70.0
        assert _apply_signal_boost(70.0, "saved") == 70.0

    def test_clamped_at_100(self):
        assert _apply_signal_boost(98.0, "interested") == 100.0

    def test_clamped_at_zero(self):
        assert _apply_signal_boost(2.0, "skipped") == 0.0


# ── ReverseMatchingService integration ───────────────────────────────────────

class TestReverseMatchingService:
    def _make_db(self, profiles, assessments=None, signals=None):
        db = MagicMock()
        chain = MagicMock()

        def _chain_execute_profiles():
            c = MagicMock()
            c.execute = AsyncMock(return_value=MagicMock(data=profiles))
            c.select.return_value = c
            c.neq.return_value = c
            c.not_ = c
            c.is_.return_value = c
            c.limit.return_value = c
            c.in_.return_value = c
            c.eq.return_value = c
            return c

        assessment_data = assessments or []
        signal_data = signals or []

        call_count = [0]

        def table_side_effect(name):
            c = MagicMock()
            if name == "employer_orgs":
                c.execute = AsyncMock(return_value=MagicMock(
                    data=[{"verification_status": "verified"}]
                ))
            elif name == "user_profiles":
                c.execute = AsyncMock(return_value=MagicMock(data=profiles))
            elif name == "user_assessments":
                c.execute = AsyncMock(return_value=MagicMock(data=assessment_data))
            elif name == "employer_candidate_signals":
                c.execute = AsyncMock(return_value=MagicMock(data=signal_data))
            else:
                c.execute = AsyncMock(return_value=MagicMock(data=[]))
            for m in ("select", "neq", "not_", "is_", "limit", "in_", "eq"):
                getattr(c, m).return_value = c
            c.not_ = c
            return c

        db.table.side_effect = table_side_effect
        return db

    def _profile(self, user_id="u1", skills=None, years=5, level="senior",
                 location="Amsterdam, Netherlands", opt_out=False):
        return {
            "user_id": user_id,
            "target_role": "Software Engineer",
            "target_industry": "Technology",
            "target_location": location,
            "resume_skills": skills or ["Python", "SQL"],
            "years_experience": years,
            "experience_level": level,
            "remote_preference": "hybrid",
            "working_language_pref": "English",
            "updated_at": "2026-05-01T00:00:00Z",
            "employer_discovery_opt_out": opt_out,
        }

    def _jd(self, must_haves=None, nice_to_haves=None, dealbreakers=None):
        return {
            "required_skills": must_haves or ["Python"],
            "preferred_skills": nice_to_haves or [],
            "dealbreakers": dealbreakers or [],
            "required_experience_years": 3,
            "seniority_level": "senior",
            "location": "Amsterdam",
            "remote_policy": "hybrid",
        }

    @pytest.mark.asyncio
    async def test_returns_matching_candidates(self):
        svc = ReverseMatchingService(self._make_db([self._profile()]))
        results = await svc.score_candidates_for_role(
            "role-1", "org-1", self._jd(), limit=10
        )
        assert len(results) == 1
        assert results[0].user_id == "u1"

    @pytest.mark.asyncio
    async def test_filters_candidate_with_no_must_have_match(self):
        profile = self._profile(skills=["Java", "Spring"])
        svc = ReverseMatchingService(self._make_db([profile]))
        results = await svc.score_candidates_for_role(
            "role-1", "org-1", self._jd(must_haves=["Python"]), limit=10
        )
        assert len(results) == 0

    @pytest.mark.asyncio
    async def test_filters_candidate_with_dealbreaker(self):
        profile = self._profile()
        profile["target_industry"] = "Tobacco"
        svc = ReverseMatchingService(self._make_db([profile]))
        results = await svc.score_candidates_for_role(
            "role-1", "org-1", self._jd(dealbreakers=["no tobacco"]), limit=10
        )
        assert len(results) == 0

    @pytest.mark.asyncio
    async def test_results_sorted_by_score_descending(self):
        profiles = [
            self._profile(user_id="u1", skills=["Python"], years=2),
            self._profile(user_id="u2", skills=["Python", "SQL", "FastAPI"], years=8),
            self._profile(user_id="u3", skills=["Python", "SQL"], years=5),
        ]
        svc = ReverseMatchingService(self._make_db(profiles))
        results = await svc.score_candidates_for_role(
            "role-1", "org-1", self._jd(), limit=10
        )
        scores = [r.score for r in results]
        assert scores == sorted(scores, reverse=True)

    @pytest.mark.asyncio
    async def test_excludes_already_seen_hashes(self):
        from employer.services.anonymization_service import _make_candidate_hash
        profile = self._profile(user_id="u1")
        h = _make_candidate_hash("u1", "org-1")
        svc = ReverseMatchingService(self._make_db([profile]))
        results = await svc.score_candidates_for_role(
            "role-1", "org-1", self._jd(), limit=10, exclude_hashes=[h]
        )
        assert len(results) == 0

    @pytest.mark.asyncio
    async def test_limit_respected(self):
        profiles = [self._profile(user_id=f"u{i}") for i in range(10)]
        svc = ReverseMatchingService(self._make_db(profiles))
        results = await svc.score_candidates_for_role(
            "role-1", "org-1", self._jd(), limit=3
        )
        assert len(results) <= 3

    @pytest.mark.asyncio
    async def test_signal_boost_applied(self):
        from employer.services.anonymization_service import _make_candidate_hash
        profile = self._profile(user_id="u1")
        h = _make_candidate_hash("u1", "org-1")
        signals = [{"candidate_hash": h, "signal": "interested"}]
        svc = ReverseMatchingService(self._make_db([profile], signals=signals))
        results = await svc.score_candidates_for_role(
            "role-1", "org-1", self._jd(), limit=10
        )
        assert len(results) == 1
        # Score should be boosted by 5 points vs no signal
        svc2 = ReverseMatchingService(self._make_db([profile]))
        results2 = await svc2.score_candidates_for_role(
            "role-1", "org-1", self._jd(), limit=10
        )
        assert results[0].score > results2[0].score

    @pytest.mark.asyncio
    async def test_empty_pool_returns_empty(self):
        svc = ReverseMatchingService(self._make_db([]))
        results = await svc.score_candidates_for_role(
            "role-1", "org-1", self._jd(), limit=10
        )
        assert results == []
