"""Tests for Story 13 — Ask Arika about a candidate."""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from employer.services.arika_candidate_chat_service import (
    _build_system_prompt,
    ArikaCandidateChatService,
)


def _jd(**kwargs):
    base = {
        "title": "Senior Python Engineer",
        "seniority_level": "senior",
        "required_skills": ["Python", "FastAPI"],
        "location": "Amsterdam",
        "remote_policy": "hybrid",
        "dealbreakers": ["no consultancies"],
    }
    base.update(kwargs)
    return base


def _candidate(**kwargs):
    base = {
        "skills": ["Python", "FastAPI", "Docker"],
        "experience_years": 6,
        "seniority": "senior",
        "location": "Amsterdam",
        "industry": "Technology",
        "work_mode": "hybrid",
        "why_relevant": "Strong Python match.",
        "strengths": ["6 years Python", "FastAPI expertise"],
        "risks": ["Missing PostgreSQL"],
        "suggested_conversation_angle": "Ask about async patterns.",
    }
    base.update(kwargs)
    return base


class TestBuildSystemPrompt:
    def test_prompt_contains_role_title(self):
        p = _build_system_prompt(_jd(), _candidate(), 75.0, ["Python"], ["FastAPI"])
        assert "Senior Python Engineer" in p

    def test_prompt_contains_match_score(self):
        p = _build_system_prompt(_jd(), _candidate(), 82.0, [], [])
        assert "82.0" in p

    def test_prompt_contains_matched_skills(self):
        p = _build_system_prompt(_jd(), _candidate(), 75.0, ["Python", "FastAPI"], [])
        assert "Python" in p

    def test_prompt_contains_why_relevant(self):
        p = _build_system_prompt(_jd(), _candidate(), 75.0, [], [])
        assert "Strong Python match" in p

    def test_no_pii_instruction_present(self):
        p = _build_system_prompt(_jd(), _candidate(), 75.0, [], [])
        assert "Never reveal" in p or "no PII" in p.lower() or "anonymous" in p.lower()

    def test_dealbreakers_included(self):
        p = _build_system_prompt(_jd(dealbreakers=["no tobacco"]), _candidate(), 75.0, [], [])
        assert "no tobacco" in p

    def test_empty_matched_skills_shows_none(self):
        p = _build_system_prompt(_jd(), _candidate(), 75.0, [], [])
        assert "none" in p.lower()


class TestArikaCandidateChatService:
    @pytest.mark.asyncio
    async def test_returns_answer_string(self):
        mock_response = MagicMock()
        mock_response.content = "This candidate looks like a strong fit for the role."

        with patch("employer.services.arika_candidate_chat_service.llm_no_think") as mock_llm:
            mock_llm.ainvoke = AsyncMock(return_value=mock_response)
            svc = ArikaCandidateChatService()
            answer = await svc.ask(
                question="Why is this candidate a good fit?",
                enriched_jd=_jd(),
                candidate_data=_candidate(),
                match_score=75.0,
            )

        assert isinstance(answer, str)
        assert len(answer) > 0

    @pytest.mark.asyncio
    async def test_llm_failure_returns_fallback(self):
        with patch("employer.services.arika_candidate_chat_service.llm_no_think") as mock_llm:
            mock_llm.ainvoke = AsyncMock(side_effect=RuntimeError("LLM down"))
            svc = ArikaCandidateChatService()
            answer = await svc.ask(
                question="Is this candidate available?",
                enriched_jd=_jd(),
                candidate_data=_candidate(),
            )

        assert isinstance(answer, str)
        assert "trouble" in answer.lower() or "try again" in answer.lower()

    @pytest.mark.asyncio
    async def test_history_included_in_messages(self):
        captured_messages = []

        async def capture_invoke(messages):
            captured_messages.extend(messages)
            m = MagicMock()
            m.content = "Answer"
            return m

        with patch("employer.services.arika_candidate_chat_service.llm_no_think") as mock_llm:
            mock_llm.ainvoke = capture_invoke
            svc = ArikaCandidateChatService()
            history = [
                {"role": "user", "content": "Previous question"},
                {"role": "assistant", "content": "Previous answer"},
            ]
            await svc.ask(
                question="Follow-up question",
                enriched_jd=_jd(),
                candidate_data=_candidate(),
                history=history,
            )

        # System + 2 history + 1 new question = 4 messages
        assert len(captured_messages) == 4

    @pytest.mark.asyncio
    async def test_empty_history_works(self):
        mock_response = MagicMock()
        mock_response.content = "Fine answer."

        with patch("employer.services.arika_candidate_chat_service.llm_no_think") as mock_llm:
            mock_llm.ainvoke = AsyncMock(return_value=mock_response)
            svc = ArikaCandidateChatService()
            answer = await svc.ask(
                question="What is this candidate's strength?",
                enriched_jd=_jd(),
                candidate_data=_candidate(),
                history=[],
            )

        assert answer == "Fine answer."


class TestAskEndpoint:
    def _mock_org(self):
        org = MagicMock()
        org.id = "org-1"
        return org

    def _mock_role(self):
        from employer.models.employer import EnrichedJD
        role = MagicMock()
        role.org_id = "org-1"
        role.enriched_jd = EnrichedJD(
            title="Engineer", seniority_level="senior",
            employment_type="full_time", location="Amsterdam",
            remote_policy="hybrid", intake_branch="HAS_JD", confidence=0.9,
        )
        return role

    def _mock_user(self):
        user = MagicMock()
        user.id = "user-abc"
        return user

    @pytest.mark.asyncio
    async def test_empty_question_raises_400(self):
        from fastapi import HTTPException
        from employer.routes.arika_chat_routes import ask_arika, AskRequest

        with patch("employer.routes.arika_chat_routes.OrgService") as os, \
             patch("employer.routes.arika_chat_routes.RoleService") as rs:
            os.return_value.get_org_for_user = AsyncMock(return_value=self._mock_org())
            rs.return_value.get_role = AsyncMock(return_value=self._mock_role())

            body = AskRequest(role_id="r-1", candidate_hash="h-1", question="  ")
            with pytest.raises(HTTPException) as exc:
                await ask_arika(body, self._mock_user())
            assert exc.value.status_code == 400

    @pytest.mark.asyncio
    async def test_no_org_raises_400(self):
        from fastapi import HTTPException
        from employer.routes.arika_chat_routes import ask_arika, AskRequest

        with patch("employer.routes.arika_chat_routes.OrgService") as os:
            os.return_value.get_org_for_user = AsyncMock(return_value=None)
            body = AskRequest(role_id="r-1", candidate_hash="h-1", question="What?")
            with pytest.raises(HTTPException) as exc:
                await ask_arika(body, self._mock_user())
            assert exc.value.status_code == 400
