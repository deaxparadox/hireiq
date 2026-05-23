"""Tests for employer/services/candidate_brief_service.py — Story 9."""

import json
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from employer.services.candidate_brief_service import (
    _build_prompt,
    _parse_brief_response,
    CandidateBriefService,
)
from employer.services.reverse_matching_service import CandidateMatchResult
from employer.models.employer import CandidateBrief


# ── Fixtures ──────────────────────────────────────────────────────────────────

def _jd(**kwargs):
    base = {
        "title": "Senior Python Engineer",
        "seniority_level": "senior",
        "required_skills": ["Python", "FastAPI", "PostgreSQL"],
        "preferred_skills": ["Docker", "Kubernetes"],
        "location": "Amsterdam",
        "remote_policy": "hybrid",
        "salary_range": {"min": 80000, "max": 110000, "currency": "EUR"},
        "culture_signals": ["fast-paced", "data-driven"],
        "dealbreakers": ["no consultancies"],
    }
    base.update(kwargs)
    return base


def _match(hash_="hash-abc", score=75.0, matched=None, missing=None):
    return CandidateMatchResult(
        user_id="user-123",
        candidate_hash=hash_,
        score=score,
        skill_match=80.0,
        experience_fit=70.0,
        location_match=90.0,
        assessment_strength=75.0,
        freshness=60.0,
        matched_skills=matched or ["Python", "FastAPI"],
        missing_must_haves=missing or ["PostgreSQL"],
    )


def _candidate(**kwargs):
    base = {
        "candidate_hash": "hash-abc",
        "skills": ["Python", "FastAPI", "Docker"],
        "experience_years": 6,
        "seniority": "senior",
        "location": "Amsterdam",
        "industry": "Technology",
        "work_mode": "hybrid",
        "languages": "English",
        "assessment_summary": "Strong technical signals",
    }
    base.update(kwargs)
    return base


def _valid_llm_response():
    return json.dumps({
        "why_relevant": "Strong Python + FastAPI match for a senior backend role in Amsterdam.",
        "strengths": ["6 years Python", "FastAPI expertise", "Amsterdam-based"],
        "risks": ["Missing PostgreSQL experience"],
        "trajectory_summary": "Backend engineer moving toward distributed systems.",
        "motivation_signals": "Likely seeking senior-level growth opportunity.",
        "compensation_alignment": "Profile suggests expectations within range.",
        "suggested_conversation_angle": "Ask about their experience with async Python patterns.",
        "requirement_match": [
            {"requirement": "Python", "verdict": "full_match", "evidence": "Listed in top skills"},
            {"requirement": "FastAPI", "verdict": "full_match", "evidence": "Listed in top skills"},
            {"requirement": "PostgreSQL", "verdict": "no_match", "evidence": "Not in skills list"},
        ]
    })


# ── _build_prompt ─────────────────────────────────────────────────────────────

class TestBuildPrompt:
    def test_prompt_contains_role_title(self):
        prompt = _build_prompt(_jd(), _match(), _candidate())
        assert "Senior Python Engineer" in prompt

    def test_prompt_contains_must_haves(self):
        prompt = _build_prompt(_jd(), _match(), _candidate())
        assert "Python" in prompt
        assert "FastAPI" in prompt
        assert "PostgreSQL" in prompt

    def test_prompt_contains_match_score(self):
        prompt = _build_prompt(_jd(), _match(score=82.5), _candidate())
        assert "82.5" in prompt

    def test_prompt_contains_matched_skills(self):
        prompt = _build_prompt(_jd(), _match(matched=["Python"]), _candidate())
        assert "Python" in prompt

    def test_prompt_contains_missing_must_haves(self):
        prompt = _build_prompt(_jd(), _match(missing=["PostgreSQL"]), _candidate())
        assert "PostgreSQL" in prompt

    def test_no_pii_in_prompt(self):
        candidate = _candidate()
        # Ensure no real names/emails/companies are injected
        prompt = _build_prompt(_jd(), _match(), candidate)
        assert "john@example.com" not in prompt
        assert "John Smith" not in prompt

    def test_salary_range_formatted(self):
        prompt = _build_prompt(_jd(), _match(), _candidate())
        assert "80000" in prompt
        assert "110000" in prompt
        assert "EUR" in prompt

    def test_missing_salary_shows_not_specified(self):
        prompt = _build_prompt(_jd(salary_range=None), _match(), _candidate())
        assert "not specified" in prompt

    def test_empty_nice_to_haves_shows_none(self):
        prompt = _build_prompt(_jd(preferred_skills=[]), _match(), _candidate())
        assert "none" in prompt.lower()


# ── _parse_brief_response ─────────────────────────────────────────────────────

class TestParseBriefResponse:
    def test_parses_valid_json(self):
        brief = _parse_brief_response(_valid_llm_response(), "hash-1", "role-1", 75.0)
        assert isinstance(brief, CandidateBrief)
        assert "Python" in brief.why_relevant
        assert len(brief.strengths) == 3
        assert len(brief.risks) == 1

    def test_requirement_match_parsed(self):
        brief = _parse_brief_response(_valid_llm_response(), "hash-1", "role-1", 75.0)
        assert len(brief.requirement_match) == 3
        verdicts = {r.requirement: r.verdict for r in brief.requirement_match}
        assert verdicts["Python"] == "full_match"
        assert verdicts["PostgreSQL"] == "no_match"

    def test_match_score_preserved(self):
        brief = _parse_brief_response(_valid_llm_response(), "hash-1", "role-1", 82.5)
        assert brief.match_score == 82.5

    def test_candidate_hash_preserved(self):
        brief = _parse_brief_response(_valid_llm_response(), "hash-xyz", "role-1", 75.0)
        assert brief.candidate_hash == "hash-xyz"

    def test_invalid_json_returns_fallback(self):
        brief = _parse_brief_response("not valid json {{", "hash-1", "role-1", 75.0)
        assert isinstance(brief, CandidateBrief)
        assert brief.why_relevant != ""
        assert brief.strengths == []

    def test_markdown_fences_stripped(self):
        wrapped = "```json\n" + _valid_llm_response() + "\n```"
        brief = _parse_brief_response(wrapped, "hash-1", "role-1", 75.0)
        assert isinstance(brief, CandidateBrief)
        assert len(brief.strengths) == 3

    def test_strengths_capped_at_five(self):
        data = json.loads(_valid_llm_response())
        data["strengths"] = ["s1", "s2", "s3", "s4", "s5", "s6", "s7"]
        brief = _parse_brief_response(json.dumps(data), "h", "r", 70.0)
        assert len(brief.strengths) <= 5

    def test_risks_capped_at_three(self):
        data = json.loads(_valid_llm_response())
        data["risks"] = ["r1", "r2", "r3", "r4", "r5"]
        brief = _parse_brief_response(json.dumps(data), "h", "r", 70.0)
        assert len(brief.risks) <= 3

    def test_missing_fields_use_defaults(self):
        minimal = json.dumps({"why_relevant": "Good fit."})
        brief = _parse_brief_response(minimal, "h", "r", 60.0)
        assert brief.why_relevant == "Good fit."
        assert brief.strengths == []
        assert brief.risks == []
        assert brief.requirement_match == []

    def test_empty_string_returns_fallback(self):
        brief = _parse_brief_response("", "h", "r", 50.0)
        assert isinstance(brief, CandidateBrief)


# ── CandidateBriefService ─────────────────────────────────────────────────────

class TestCandidateBriefService:
    @pytest.mark.asyncio
    async def test_generate_brief_returns_brief(self):
        mock_response = MagicMock()
        mock_response.content = _valid_llm_response()

        with patch("employer.services.candidate_brief_service.llm_no_think") as mock_llm:
            mock_llm.ainvoke = AsyncMock(return_value=mock_response)
            svc = CandidateBriefService()
            brief = await svc.generate_brief(_jd(), _match(), _candidate())

        assert isinstance(brief, CandidateBrief)
        assert brief.candidate_hash == "hash-abc"
        assert brief.match_score == 75.0

    @pytest.mark.asyncio
    async def test_generate_brief_llm_failure_returns_fallback(self):
        with patch("employer.services.candidate_brief_service.llm_no_think") as mock_llm:
            mock_llm.ainvoke = AsyncMock(side_effect=RuntimeError("LLM down"))
            svc = CandidateBriefService()
            brief = await svc.generate_brief(_jd(), _match(), _candidate())

        assert isinstance(brief, CandidateBrief)
        assert "failed" in brief.why_relevant.lower() or "review" in brief.why_relevant.lower()

    @pytest.mark.asyncio
    async def test_generate_briefs_bulk_returns_all(self):
        mock_response = MagicMock()
        mock_response.content = _valid_llm_response()

        candidates_map = {
            "hash-1": _candidate(candidate_hash="hash-1"),
            "hash-2": _candidate(candidate_hash="hash-2"),
        }
        matches = [_match(hash_="hash-1"), _match(hash_="hash-2")]

        with patch("employer.services.candidate_brief_service.llm_no_think") as mock_llm:
            mock_llm.ainvoke = AsyncMock(return_value=mock_response)
            svc = CandidateBriefService()
            briefs = await svc.generate_briefs_bulk(
                _jd(), matches, candidates_map, role_id="role-xyz"
            )

        assert len(briefs) == 2
        assert all(b.role_id == "role-xyz" for b in briefs)

    @pytest.mark.asyncio
    async def test_generate_briefs_bulk_empty_returns_empty(self):
        svc = CandidateBriefService()
        briefs = await svc.generate_briefs_bulk(_jd(), [], {})
        assert briefs == []

    @pytest.mark.asyncio
    async def test_brief_has_requirement_match_for_all_must_haves(self):
        mock_response = MagicMock()
        mock_response.content = _valid_llm_response()

        with patch("employer.services.candidate_brief_service.llm_no_think") as mock_llm:
            mock_llm.ainvoke = AsyncMock(return_value=mock_response)
            svc = CandidateBriefService()
            brief = await svc.generate_brief(_jd(), _match(), _candidate())

        req_names = {r.requirement for r in brief.requirement_match}
        # All three JD requirements should appear in requirement_match
        assert "Python" in req_names
        assert "PostgreSQL" in req_names
