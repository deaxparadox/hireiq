"""Tests for prompt context improvements — P-130, P-131."""
import pytest
from unittest.mock import AsyncMock, patch, MagicMock


class TestSummaryPromptJobContext:
    """CV summary prompt must include job context for role-specific emphasis (P-130)."""

    @pytest.mark.asyncio
    async def test_summary_prompt_includes_job_title(self):
        from services.engage.tailored_resume_service import TailoredResumeService
        svc = TailoredResumeService()
        captured = {}

        async def fake_ainvoke(prompt):
            captured["prompt"] = str(prompt)
            m = MagicMock()
            m.content = "Experienced engineer."
            return m

        with patch("services.engage.tailored_resume_service.llm") as mock_llm:
            mock_llm.ainvoke = fake_ainvoke
            await svc._generate_summary(
                profile={"current_role": "Engineer", "quantified_achievements": []},
                company={"name": "Acme Corp", "industry": "Fintech"},
                job={"title": "Senior Backend Engineer", "requirements": "Go, distributed systems"},
                highlighted_skills=["Python"],
                ranked_experience=[],
            )

        assert "Senior Backend Engineer" in captured["prompt"]
        assert "Acme Corp" in captured["prompt"]

    @pytest.mark.asyncio
    async def test_summary_prompt_includes_emphasis_instruction(self):
        from services.engage.tailored_resume_service import TailoredResumeService
        svc = TailoredResumeService()
        captured = {}

        async def fake_ainvoke(prompt):
            captured["prompt"] = str(prompt)
            m = MagicMock()
            m.content = "Experienced engineer."
            return m

        with patch("services.engage.tailored_resume_service.llm") as mock_llm:
            mock_llm.ainvoke = fake_ainvoke
            await svc._generate_summary(
                profile={"current_role": "Engineer", "quantified_achievements": []},
                company={"name": "Acme Corp"},
                job={"title": "Data Engineer", "requirements": "Spark, Python"},
                highlighted_skills=["Python"],
                ranked_experience=[],
            )

        prompt_lower = captured["prompt"].lower()
        assert "emphasis" in prompt_lower or "relevant" in prompt_lower


class TestBulletRewritePromptRoleContext:
    """Bullet rewrite prompt must include target role for emphasis (P-131)."""

    @pytest.mark.asyncio
    async def test_rewrite_bullets_prompt_includes_job_title(self):
        from services.engage.tailored_resume_service import TailoredResumeService
        svc = TailoredResumeService()
        captured = {}

        async def fake_ainvoke(prompt):
            captured["prompt"] = str(prompt)
            m = MagicMock()
            m.content = '[{"role_index": 0, "bullets": ["Built pipeline"]}]'
            return m

        with patch("services.engage.tailored_resume_service.llm") as mock_llm:
            mock_llm.ainvoke = fake_ainvoke
            await svc._rewrite_bullets(
                experiences=[{"role": "Eng", "company": "Acme", "description": "Built stuff"}],
                job={"title": "Data Engineer", "requirements": "Apache Kafka, Python"},
            )

        assert "Data Engineer" in captured["prompt"]


# ---------------------------------------------------------------------------
# Fix 2.3 / P-129: cover letter must have thesis pre-step
# ---------------------------------------------------------------------------

class TestCoverLetterThesis:
    """generate_cover_letter must make two LLM calls: thesis then sections."""

    @pytest.mark.asyncio
    async def test_cover_letter_makes_two_llm_calls_thesis_then_sections(self):
        from unittest.mock import MagicMock, patch, AsyncMock
        from services.engage.cover_letter_service import CoverLetterService
        svc = CoverLetterService()
        call_count = {"n": 0}

        async def fake_ainvoke(prompt):
            call_count["n"] += 1
            m = MagicMock()
            m.content = (
                "A thesis sentence." if call_count["n"] == 1
                else '{"opening":"A","value_proposition":"B","achievements":"C","closing":"D"}'
            )
            return m

        fake_ctx = MagicMock()
        fake_ctx.profile = {"current_role": "Engineer", "target_role": "Backend Eng",
                            "quantified_achievements": [], "resume_skills": ["Python"]}
        fake_ctx.company = {"name": "Acme", "industry": "Tech", "description": ""}
        fake_ctx.job = {"title": "Backend Engineer", "requirements": "Go, Python"}

        with patch.object(svc, "_load_context", return_value=fake_ctx), \
             patch("services.engage.cover_letter_service.llm") as mock_llm:
            mock_llm.ainvoke = fake_ainvoke
            await svc.generate_cover_letter(
                user_id="test", company_id="c1", job_id="j1", tone="professional"
            )

        assert call_count["n"] == 2, f"Expected 2 LLM calls (thesis+sections), got {call_count['n']}"
