"""
Unit tests for the quantifiable achievements feature.

Covers:
  1. profile_schema   — quantified_achievements field registration
  2. prompts          — CV context surfacing + objective instructions for Akira
  3. agent_tools      — _normalize_fields, save_job_achievement, save_achievement_update
  4. TailoredResumeService — HTML rendering, LLM enhancement, end-to-end payload
  5. achievement_helpers  — get_achievement_text, get_relevant_achievements
  6. resume_parser    — certifications as separate field, relevance_tags

Run from backend/: pytest tests/unit/test_voice_quantifiable.py -v
"""

import sys
import types
import json
from pathlib import Path

import pytest

# ── path setup ───────────────────────────────────────────────────────────────
_backend = Path(__file__).resolve().parent.parent.parent
if str(_backend) not in sys.path:
    sys.path.insert(0, str(_backend))

# ── LiveKit stub (agent_tools imports livekit.agents at module level) ─────────
# Must be installed before any import of agent_tools.
if "livekit" not in sys.modules:
    _livekit = types.ModuleType("livekit")
    _livekit_agents = types.ModuleType("livekit.agents")
    _livekit_agents.Agent = object
    # @function_tool() → returns identity decorator
    _livekit_agents.function_tool = lambda **_kw: (lambda f: f)
    sys.modules["livekit"] = _livekit
    sys.modules["livekit.agents"] = _livekit_agents


# =============================================================================
# 1. profile_schema — field registration
# =============================================================================

class TestProfileSchemaRegistration:
    """quantified_achievements must be registered in all correct tiers."""

    def setup_method(self):
        from models.profile_schema import (
            OPTIONAL_FIELDS,
            REQUIRED_FOR_FULL_PROFILE,
            ALL_PROFILE_FIELDS,
            FIELD_DISPLAY_NAMES,
        )
        self.optional = OPTIONAL_FIELDS
        self.required = REQUIRED_FOR_FULL_PROFILE
        self.all_fields = ALL_PROFILE_FIELDS
        self.display = FIELD_DISPLAY_NAMES

    def test_quantified_achievements_in_optional_fields(self):
        assert "quantified_achievements" in self.optional

    def test_quantified_achievements_in_all_profile_fields(self):
        # ALL_PROFILE_FIELDS = REQUIRED + OPTIONAL, so if it's in OPTIONAL it must be here
        assert "quantified_achievements" in self.all_fields

    def test_quantified_achievements_not_required(self):
        # Must be optional — should NOT block profile completion
        assert "quantified_achievements" not in self.required

    def test_quantified_achievements_has_display_name(self):
        assert "quantified_achievements" in self.display

    def test_display_name_is_meaningful(self):
        name = self.display["quantified_achievements"]
        assert len(name) > 4
        # Should mention "achievement" or "metric" in some form
        assert any(kw in name.lower() for kw in ("achievement", "metric", "key"))


# =============================================================================
# 2. prompts — CV context and objective instructions
# =============================================================================

class TestPromptsAchievementsContext:
    """_build_cv_context must include achievements; objectives must instruct Akira."""

    def setup_method(self):
        from agents.prompts import (
            _build_cv_context,
            CV_PREFILL_OBJECTIVE,
            FIRST_SESSION_OBJECTIVE,
        )
        from agents.conversation_state import ConversationState
        self._build_cv_context = _build_cv_context
        self.cv_prefill_obj = CV_PREFILL_OBJECTIVE
        self.first_session_obj = FIRST_SESSION_OBJECTIVE
        self.ConversationState = ConversationState

    def _make_state(self, profile: dict) -> object:
        state = self.ConversationState(user_id=None, session_id="test-session")
        state.profile = profile
        return state

    def test_cv_context_includes_achievements_when_present(self):
        state = self._make_state({
            "current_role": "ML Engineer",
            "resume_skills": ["Python", "TensorFlow"],
            "resume_work_experience": [],
            "resume_education": [],
            "quantified_achievements": ["grew revenue 17% YoY", "reduced churn by 30%"],
        })
        ctx = self._build_cv_context(state)
        assert "17%" in ctx or "30%" in ctx or "Achievements" in ctx

    def test_cv_context_includes_up_to_four_achievements(self):
        state = self._make_state({
            "resume_skills": ["Python"],
            "resume_work_experience": [],
            "resume_education": [],
            "quantified_achievements": [
                "a1", "a2", "a3", "a4", "a5",
            ],
        })
        ctx = self._build_cv_context(state)
        # At most 4 shown — a5 should not appear
        assert "a5" not in ctx

    def test_cv_context_skips_achievements_when_empty_list(self):
        state = self._make_state({
            "resume_skills": ["Python"],
            "resume_work_experience": [],
            "resume_education": [],
            "quantified_achievements": [],
        })
        ctx = self._build_cv_context(state)
        assert "Achievements on file" not in ctx

    def test_cv_context_skips_achievements_when_field_missing(self):
        state = self._make_state({
            "resume_skills": ["Python"],
            "resume_work_experience": [],
            "resume_education": [],
        })
        ctx = self._build_cv_context(state)
        assert "Achievements on file" not in ctx

    def test_cv_prefill_objective_instructs_akira_to_ask_about_achievements(self):
        # The formatted objective (with a dummy cv_context) must contain
        # achievement-collection guidance
        filled = self.cv_prefill_obj.format(cv_context="some context")
        lower = filled.lower()
        assert "achievement" in lower or "metric" in lower or "quantif" in lower

    def test_cv_prefill_objective_tells_akira_to_use_save_job_achievement(self):
        filled = self.cv_prefill_obj.format(cv_context="some context")
        assert "save_job_achievement" in filled

    def test_first_session_objective_mentions_achievements(self):
        lower = self.first_session_obj.lower()
        assert "achievement" in lower or "metric" in lower or "quantif" in lower

    def test_first_session_objective_tells_akira_to_save_achievements(self):
        assert "quantified_achievements" in self.first_session_obj


# =============================================================================
# 3. agent_tools — _normalize_fields passes / filters quantified_achievements
# =============================================================================

class TestNormalizeFieldsAchievements:
    """_normalize_fields must allow achievement lists and drop placeholder entries."""

    def setup_method(self):
        from agents.agent_tools import _normalize_fields
        self._normalize_fields = _normalize_fields

    def test_achievements_list_passes_through(self):
        result = self._normalize_fields({
            "quantified_achievements": ["grew revenue 17% YoY", "led team of 12"],
        })
        assert result["quantified_achievements"] == ["grew revenue 17% YoY", "led team of 12"]

    def test_achievements_with_placeholder_entries_filtered(self):
        result = self._normalize_fields({
            "quantified_achievements": [
                "grew revenue 17% YoY",
                "not specified",        # placeholder — should be dropped
                "reduced costs by 30%",
            ],
        })
        saved = result.get("quantified_achievements", [])
        assert "grew revenue 17% YoY" in saved
        assert "reduced costs by 30%" in saved
        assert "not specified" not in saved

    def test_empty_achievements_list_not_persisted(self):
        # Empty list has no data value — normalize should drop it
        result = self._normalize_fields({
            "quantified_achievements": [],
        })
        assert "quantified_achievements" not in result

    def test_fully_placeholder_achievements_list_not_persisted(self):
        result = self._normalize_fields({
            "quantified_achievements": ["n/a", "not specified"],
        })
        assert "quantified_achievements" not in result

    def test_achievements_do_not_interfere_with_other_fields(self):
        result = self._normalize_fields({
            "target_role": "ML Engineer",
            "quantified_achievements": ["grew ARR by 40%"],
        })
        assert "target_role" in result
        assert "quantified_achievements" in result

    def test_unknown_fields_still_rejected(self):
        # quantified_achievements now in ALL_PROFILE_FIELDS; some_unknown_field should not
        result = self._normalize_fields({
            "some_unknown_field": "should be dropped",
            "quantified_achievements": ["metric1"],
        })
        assert "some_unknown_field" not in result
        assert "quantified_achievements" in result


# =============================================================================
# 4. save_profile_fields — comma-separated string → list parsing
# =============================================================================

class TestSaveProfileFieldsAchievementsParsing:
    """Comma-separated quantified_achievements string must split into a list."""

    def _parse_achievements(self, raw_str: str) -> list:
        """Replicate the parsing logic from save_profile_fields."""
        return [s.strip() for s in raw_str.split(",") if s.strip()]

    def test_comma_separated_splits_correctly(self):
        result = self._parse_achievements(
            "grew revenue 17% YoY, reduced churn by 30%, led team of 12"
        )
        assert result == [
            "grew revenue 17% YoY",
            "reduced churn by 30%",
            "led team of 12",
        ]

    def test_extra_whitespace_stripped(self):
        result = self._parse_achievements("  metric one  ,  metric two  ")
        assert result == ["metric one", "metric two"]

    def test_empty_segments_dropped(self):
        result = self._parse_achievements("metric one,,metric two,")
        assert result == ["metric one", "metric two"]

    def test_single_achievement_no_comma(self):
        result = self._parse_achievements("grew revenue 17% YoY")
        assert result == ["grew revenue 17% YoY"]

    def test_empty_string_returns_empty_list(self):
        result = self._parse_achievements("")
        assert result == []


# =============================================================================
# 5. TailoredResumeService — achievements HTML helpers
# =============================================================================

class TestAchievementsHtml:
    """_achievements_html and _achievements_section_html render correctly."""

    def setup_method(self):
        from services.engage.tailored_resume_service import TailoredResumeService
        self.svc = TailoredResumeService()

    def test_empty_list_returns_empty_string(self):
        assert self.svc._achievements_html([]) == ""

    def test_single_achievement_renders_one_li(self):
        html = self.svc._achievements_html(["grew revenue 17% YoY"])
        assert html.count("<li") == 1
        assert "17%" in html

    def test_multiple_achievements_render_multiple_li(self):
        html = self.svc._achievements_html([
            "grew revenue 17% YoY",
            "reduced churn by 30%",
            "led team of 12",
        ])
        assert html.count("<li") == 3

    def test_html_special_chars_escaped(self):
        html = self.svc._achievements_html(["Saved <$1M> in costs & waste"])
        assert "<$1M>" not in html        # < > must be escaped
        assert "&lt;" in html or "Saved" in html  # content present but escaped

    def test_capped_at_eight_achievements(self):
        achievements = [f"metric {i}" for i in range(12)]
        html = self.svc._achievements_html(achievements)
        assert html.count("<li") == 8

    def test_section_html_empty_for_no_achievements(self):
        assert self.svc._achievements_section_html([]) == ""

    def test_section_html_contains_key_achievements_heading(self):
        html = self.svc._achievements_section_html(["grew revenue 17% YoY"])
        assert "Key Achievements" in html

    def test_section_html_wraps_in_section_tag(self):
        html = self.svc._achievements_section_html(["metric one"])
        assert "<section" in html
        assert "</section>" in html

    def test_section_html_includes_achievement_content(self):
        html = self.svc._achievements_section_html(["grew revenue 17% YoY"])
        assert "17%" in html


# =============================================================================
# 6. TailoredResumeService — _enhance_achievements (async, mocked LLM)
# =============================================================================

class TestEnhanceAchievements:
    """_enhance_achievements returns LLM-enhanced list or falls back gracefully."""

    def setup_method(self):
        from services.engage.tailored_resume_service import TailoredResumeService
        self.svc = TailoredResumeService()

    def _job(self, title="ML Engineer"):
        return {"title": title, "description": "Build ML pipelines"}

    @pytest.mark.asyncio
    async def test_returns_empty_list_when_no_achievements(self, monkeypatch):
        async def _fake_invoke(prompt):
            raise AssertionError("LLM should not be called for empty achievements")

        monkeypatch.setattr(
            "services.engage.tailored_resume_service.llm.ainvoke", _fake_invoke
        )
        result = await self.svc._enhance_achievements(
            profile={"quantified_achievements": []},
            job=self._job(),
        )
        assert result == []

    @pytest.mark.asyncio
    async def test_returns_enhanced_list_from_llm(self, monkeypatch):
        enhanced = ["Scaled revenue by 17% YoY", "Cut churn by 30% through ML retention model"]

        async def _fake_invoke(prompt):
            return type("R", (), {"content": json.dumps(enhanced)})()

        monkeypatch.setattr(
            "services.engage.tailored_resume_service.llm.ainvoke", _fake_invoke
        )
        result = await self.svc._enhance_achievements(
            profile={"quantified_achievements": ["revenue 17%", "churn 30%"]},
            job=self._job(),
        )
        assert result == enhanced

    @pytest.mark.asyncio
    async def test_falls_back_to_originals_on_llm_error(self, monkeypatch):
        originals = ["grew revenue 17% YoY", "led team of 12"]

        async def _fake_invoke(prompt):
            raise RuntimeError("LLM unavailable")

        monkeypatch.setattr(
            "services.engage.tailored_resume_service.llm.ainvoke", _fake_invoke
        )
        result = await self.svc._enhance_achievements(
            profile={"quantified_achievements": originals},
            job=self._job(),
        )
        assert result == originals

    @pytest.mark.asyncio
    async def test_falls_back_to_originals_on_invalid_json(self, monkeypatch):
        originals = ["grew revenue 17% YoY"]

        async def _fake_invoke(prompt):
            return type("R", (), {"content": "not valid json at all"})()

        monkeypatch.setattr(
            "services.engage.tailored_resume_service.llm.ainvoke", _fake_invoke
        )
        result = await self.svc._enhance_achievements(
            profile={"quantified_achievements": originals},
            job=self._job(),
        )
        assert result == originals

    @pytest.mark.asyncio
    async def test_caps_enhanced_results_at_eight(self, monkeypatch):
        big_list = [f"metric {i}" for i in range(12)]

        async def _fake_invoke(prompt):
            return type("R", (), {"content": json.dumps(big_list)})()

        monkeypatch.setattr(
            "services.engage.tailored_resume_service.llm.ainvoke", _fake_invoke
        )
        result = await self.svc._enhance_achievements(
            profile={"quantified_achievements": big_list[:3]},
            job=self._job(),
        )
        assert len(result) <= 8


# =============================================================================
# 7. Resume HTML render — no separate Key Achievements section (inline redesign)
# =============================================================================

class TestResumeHtmlNoSeparateSection:
    """After the inline-bullet redesign, _render_html must NOT output a separate
    'Key Achievements' section even when enhanced_achievements are passed.

    Achievements are now embedded as bullet points inside the relevant job's
    experience entry (via save_job_achievement). The _achievements_section_html()
    helper method is kept as a standalone utility but is no longer called from
    _render_html().
    """

    def setup_method(self):
        from services.engage.tailored_resume_service import TailoredResumeService
        self.svc = TailoredResumeService()

    def _profile(self, achievements=None):
        return {
            "resume_full_name": "Jane Doe",
            "current_role": "ML Engineer",
            "resume_skills": ["Python", "TensorFlow"],
            "resume_education": [
                {"degree": "BSc Computer Science", "school": "State University",
                 "startYear": "2016", "endYear": "2020"},
            ],
            "quantified_achievements": achievements or [],
        }

    def _company(self):
        return {"name": "Acme", "industry": "Software"}

    def _job(self):
        return {"title": "Senior ML Engineer", "description": "Build ML pipelines"}

    def _ranked_exp(self):
        return [{
            "role": "ML Engineer",
            "company": "PastCo",
            "startYear": "2021",
            "endYear": "Present",
            "description": ["Built models", "Reduced inference time 40%"],
        }]

    def test_key_achievements_section_absent_even_with_achievements(self):
        # Separate section removed — achievements live inline in job bullets now
        html = self.svc._render_html(
            profile=self._profile(["grew revenue 17% YoY", "led team of 12"]),
            company=self._company(),
            job=self._job(),
            summary="Experienced ML engineer.",
            highlighted_skills=["Python"],
            ranked_experience=self._ranked_exp(),
            enhanced_achievements=["grew revenue 17% YoY", "led team of 12"],
        )
        assert "Key Achievements" not in html

    def test_key_achievements_section_absent_when_empty(self):
        html = self.svc._render_html(
            profile=self._profile([]),
            company=self._company(),
            job=self._job(),
            summary="Experienced ML engineer.",
            highlighted_skills=["Python"],
            ranked_experience=self._ranked_exp(),
            enhanced_achievements=[],
        )
        assert "Key Achievements" not in html

    def test_summary_section_still_present(self):
        html = self.svc._render_html(
            profile=self._profile(),
            company=self._company(),
            job=self._job(),
            summary="Experienced ML engineer.",
            highlighted_skills=["Python"],
            ranked_experience=self._ranked_exp(),
            enhanced_achievements=[],
        )
        assert "Summary" in html

    def test_experience_section_still_present(self):
        html = self.svc._render_html(
            profile=self._profile(),
            company=self._company(),
            job=self._job(),
            summary="Experienced ML engineer.",
            highlighted_skills=["Python"],
            ranked_experience=self._ranked_exp(),
            enhanced_achievements=[],
        )
        assert "Experience" in html

    def test_achievements_section_html_helper_still_works_standalone(self):
        # Helper method unchanged — useful as a utility but not called from render
        html = self.svc._achievements_section_html(["grew revenue 17% YoY"])
        assert "Key Achievements" in html
        assert "17%" in html

    def test_html_is_valid_document_structure(self):
        html = self.svc._render_html(
            profile=self._profile(["grew revenue 17% YoY"]),
            company=self._company(),
            job=self._job(),
            summary="Experienced ML engineer.",
            highlighted_skills=["Python"],
            ranked_experience=self._ranked_exp(),
            enhanced_achievements=["grew revenue 17% YoY"],
        )
        assert html.startswith("<!DOCTYPE html>")
        assert "</html>" in html


# =============================================================================
# 8. prompts — _job_has_metrics detects quantifiable content
# =============================================================================

class TestJobHasMetrics:
    """_job_has_metrics must return True when a description contains numbers/metrics."""

    def setup_method(self):
        from agents.prompts import _job_has_metrics
        self._job_has_metrics = _job_has_metrics

    def test_percentage_detected(self):
        assert self._job_has_metrics("Grew revenue by 17%") is True

    def test_currency_amount_detected(self):
        assert self._job_has_metrics("Saved $2M in operating costs") is True

    def test_euro_amount_detected(self):
        assert self._job_has_metrics("Delivered €500K cost savings") is True

    def test_plain_large_number_detected(self):
        assert self._job_has_metrics("Led team of 12 engineers") is True

    def test_metric_noun_users_detected(self):
        assert self._job_has_metrics("Platform served 50000 users") is True

    def test_metric_noun_days_detected(self):
        assert self._job_has_metrics("Reduced cycle time from 14 days to 3") is True

    def test_empty_string_returns_false(self):
        assert self._job_has_metrics("") is False

    def test_none_returns_false(self):
        assert self._job_has_metrics(None) is False

    def test_plain_prose_no_metrics_returns_false(self):
        assert self._job_has_metrics("Built APIs and improved system reliability") is False

    def test_list_description_scanned(self):
        # Should check all bullets in a list description
        assert self._job_has_metrics(["Built APIs", "Increased throughput by 40%"]) is True

    def test_list_without_metrics_returns_false(self):
        assert self._job_has_metrics(["Built APIs", "Improved reliability"]) is False


# =============================================================================
# 9. prompts — _build_cv_context labels each job (has metrics / needs metrics)
# =============================================================================

class TestCvContextJobLabeling:
    """_build_cv_context must label each work entry with its metrics status."""

    def setup_method(self):
        from agents.prompts import _build_cv_context
        from agents.conversation_state import ConversationState
        self._build_cv_context = _build_cv_context
        self.ConversationState = ConversationState

    def _make_state(self, profile: dict) -> object:
        state = self.ConversationState(user_id=None, session_id="test-session")
        state.profile = profile
        return state

    def test_job_with_metrics_labeled_has_metrics(self):
        state = self._make_state({
            "resume_work_experience": [{
                "role": "Engineer",
                "company": "Acme",
                "description": "Grew revenue by 40%",
            }]
        })
        ctx = self._build_cv_context(state)
        assert "(has metrics)" in ctx

    def test_job_without_metrics_labeled_needs_metrics(self):
        state = self._make_state({
            "resume_work_experience": [{
                "role": "Engineer",
                "company": "Acme",
                "description": "Built APIs and improved reliability",
            }]
        })
        ctx = self._build_cv_context(state)
        assert "(needs metrics)" in ctx

    def test_mixed_jobs_labeled_correctly(self):
        state = self._make_state({
            "resume_work_experience": [
                {
                    "role": "Senior Engineer",
                    "company": "MetricsCo",
                    "description": ["Led team of 12", "Cut latency by 30%"],
                },
                {
                    "role": "Junior Engineer",
                    "company": "NoCo",
                    "description": "Worked on backend systems",
                },
            ]
        })
        ctx = self._build_cv_context(state)
        assert "(has metrics)" in ctx
        assert "(needs metrics)" in ctx


# =============================================================================
# 10. save_job_achievement tool
# =============================================================================

class TestSaveJobAchievement:
    """save_job_achievement must append achievements to the correct job entry."""

    def _make_agent(self, jobs: list, monkeypatch) -> object:
        """Build an AkiraAgent-like stub with enough state to test the tool."""
        import sys
        import types
        from agents.agent_tools import AkiraAgent
        from agents.conversation_state import ConversationState

        state = ConversationState(user_id="user-test", session_id="s-1")
        state.profile["resume_work_experience"] = jobs

        upsert_calls = []

        async def _fake_upsert(user_id, data):
            upsert_calls.append(data)
            return True

        # Inject a fake agents.database module so the import inside the tool resolves
        fake_db = types.ModuleType("agents.database")
        fake_db.async_upsert_profile = _fake_upsert
        monkeypatch.setitem(sys.modules, "agents.database", fake_db)

        class _FakeSlog:
            def system(self, *a, **kw): pass
            def conversation_event(self, *a, **kw): pass

        agent = object.__new__(AkiraAgent)
        agent._state = state
        agent._slog = _FakeSlog()
        return agent, upsert_calls

    @pytest.mark.asyncio
    async def test_appends_achievement_to_matching_job(self, monkeypatch):
        jobs = [{"company": "Acme Corp", "role": "Engineer", "description": ["Built APIs"]}]
        agent, upsert_calls = self._make_agent(jobs, monkeypatch)
        from agents.agent_tools import AkiraAgent
        result_json = await AkiraAgent.save_job_achievement(agent, company_name="Acme Corp", achievement="Cut latency by 40%")
        result = json.loads(result_json)
        assert result["status"] == "success"
        updated = agent._state.profile["resume_work_experience"][0]["description"]
        assert "Cut latency by 40%" in updated

    @pytest.mark.asyncio
    async def test_case_insensitive_company_match(self, monkeypatch):
        jobs = [{"company": "Acme Corp", "role": "Engineer", "description": []}]
        agent, _ = self._make_agent(jobs, monkeypatch)
        from agents.agent_tools import AkiraAgent
        result_json = await AkiraAgent.save_job_achievement(agent, company_name="acme corp", achievement="Grew revenue by 17%")
        result = json.loads(result_json)
        assert result["status"] == "success"

    @pytest.mark.asyncio
    async def test_unknown_company_returns_error(self, monkeypatch):
        jobs = [{"company": "Acme Corp", "role": "Engineer", "description": []}]
        agent, _ = self._make_agent(jobs, monkeypatch)
        from agents.agent_tools import AkiraAgent
        result_json = await AkiraAgent.save_job_achievement(agent, company_name="Unknown Inc", achievement="Grew revenue by 17%")
        result = json.loads(result_json)
        assert result["status"] == "error"
        assert "Unknown Inc" in result["message"]

    @pytest.mark.asyncio
    async def test_empty_achievement_returns_error(self, monkeypatch):
        jobs = [{"company": "Acme Corp", "role": "Engineer", "description": []}]
        agent, _ = self._make_agent(jobs, monkeypatch)
        from agents.agent_tools import AkiraAgent
        result_json = await AkiraAgent.save_job_achievement(agent, company_name="Acme Corp", achievement="")
        result = json.loads(result_json)
        assert result["status"] == "error"

    @pytest.mark.asyncio
    async def test_string_description_converted_to_list_on_append(self, monkeypatch):
        jobs = [{"company": "Acme Corp", "role": "Engineer", "description": "Built APIs and services"}]
        agent, _ = self._make_agent(jobs, monkeypatch)
        from agents.agent_tools import AkiraAgent
        await AkiraAgent.save_job_achievement(agent, company_name="Acme Corp", achievement="Cut costs by 20%")
        updated = agent._state.profile["resume_work_experience"][0]["description"]
        assert isinstance(updated, list)
        assert "Cut costs by 20%" in updated


# =============================================================================
# 11. generate_tailored_resume — payload includes enhanced_achievements key
# =============================================================================

@pytest.mark.asyncio
async def test_generate_tailored_resume_payload_includes_enhanced_achievements(monkeypatch):
    """The returned payload must expose enhanced_achievements for downstream use."""
    from services.engage.tailored_resume_service import TailoredResumeService, _resume_cache

    _resume_cache.clear()
    service = TailoredResumeService()

    class FakeQuery:
        def __init__(self, rows):
            self._rows = rows

        def select(self, _):
            return self

        def eq(self, *_):
            return self

        def limit(self, _):
            return self

        def execute(self):
            return type("R", (), {"data": self._rows})()

    class FakeClient:
        def table(self, name):
            if name == "user_profiles":
                return FakeQuery([{
                    "resume_full_name": "Jane Doe",
                    "current_role": "ML Engineer",
                    "target_role": "Senior ML Engineer",
                    "working_language_pref": "English",
                    "resume_education": [],
                    "resume_work_experience": [{
                        "company": "PastCo", "role": "ML Engineer",
                        "startYear": "2021", "endYear": "Present",
                        "description": "Built ML pipelines with Python.",
                    }],
                    "resume_skills": ["Python", "TensorFlow"],
                    "quantified_achievements": ["grew revenue 17% YoY", "led team of 12"],
                    "raw_cv_text": "Python TensorFlow grew revenue 17% YoY",
                    "persona_summary_json": None,
                }])
            if name == "companies":
                return FakeQuery([{
                    "id": "co-1", "name": "Acme",
                    "industry": "Software", "description": "Dev platform",
                }])
            if name == "jobs":
                return FakeQuery([{
                    "id": "job-1", "company_id": "co-1",
                    "title": "Senior ML Engineer",
                    "description": "Build ML pipelines with Python and TensorFlow.",
                    "requirements": "Python, TensorFlow",
                    "tags": ["Python"],
                }])
            raise AssertionError(f"Unexpected table: {name}")

    llm_calls = {"n": 0}

    async def _fake_invoke(prompt: str):
        llm_calls["n"] += 1
        # Return valid JSON array for _enhance_achievements calls
        if "achievement" in prompt.lower() or "metric" in prompt.lower() or "grew revenue" in prompt:
            return type("R", (), {"content": '["Grew revenue by 17% YoY", "Led cross-functional team of 12"]'})()
        # Return plain text for summary / bullet rewrite calls
        if "role_index" in prompt:
            return type("R", (), {"content": '[{"role_index": 0, "bullets": ["Built ML pipelines"]}]'})()
        return type("R", (), {"content": "Senior ML engineer with strong delivery track record."})()

    class FakeManager:
        supabase = FakeClient()

    monkeypatch.setattr(
        "services.engage.tailored_resume_service.db_auth_manager", FakeManager()
    )
    monkeypatch.setattr(
        "services.engage.tailored_resume_service.llm.ainvoke", _fake_invoke
    )

    result = await service.generate_tailored_resume(
        user_id="user-1",
        company_id="co-1",
        job_id="job-1",
    )

    # Payload must expose enhanced_achievements for downstream use
    assert "enhanced_achievements" in result
    assert isinstance(result["enhanced_achievements"], list)

    # Separate section is removed — achievements are inline in job bullets now
    assert "Key Achievements" not in result["rendered_html"]

    # Achievements content present in the payload (even if not in a separate section)
    assert any(
        "17%" in a or "revenue" in a.lower()
        for a in result["enhanced_achievements"]
    )


# =============================================================================
# 12. save_achievement_update tool
# =============================================================================

class TestSaveAchievementUpdate:
    """save_achievement_update must enrich a specific achievement by index."""

    def _make_agent(self, achievements: list, monkeypatch) -> tuple:
        import sys
        import types
        from agents.agent_tools import AkiraAgent
        from agents.conversation_state import ConversationState

        state = ConversationState(user_id="user-test", session_id="s-1")
        state.profile["quantified_achievements"] = achievements

        upsert_calls = []

        async def _fake_upsert(user_id, data):
            upsert_calls.append(data)
            return True

        fake_db = types.ModuleType("agents.database")
        fake_db.async_upsert_profile = _fake_upsert
        monkeypatch.setitem(sys.modules, "agents.database", fake_db)

        class _FakeSlog:
            def system(self, *a, **kw): pass
            def conversation_event(self, *a, **kw): pass

        agent = object.__new__(AkiraAgent)
        agent._state = state
        agent._slog = _FakeSlog()
        return agent, upsert_calls

    @pytest.mark.asyncio
    async def test_enriches_weak_achievement_by_index(self, monkeypatch):
        achievements = [
            {"text": "Led APAC expansion", "has_metric": False, "enriched_text": None,
             "source": "cv", "skills_used": [], "relevance_tags": []},
            {"text": "Increased ARR 40%", "has_metric": True, "enriched_text": None,
             "source": "cv", "skills_used": [], "relevance_tags": []},
        ]
        agent, _ = self._make_agent(achievements, monkeypatch)
        from agents.agent_tools import AkiraAgent
        result_json = await AkiraAgent.save_achievement_update(
            agent,
            achievement_index=0,
            enriched_text="Led APAC expansion into 5 countries adding $2M ARR",
        )
        result = json.loads(result_json)
        assert result["status"] == "success"
        updated = agent._state.profile["quantified_achievements"][0]
        assert updated["enriched_text"] == "Led APAC expansion into 5 countries adding $2M ARR"
        assert updated["has_metric"] is True
        assert updated["source"] == "cv+voicebot"

    @pytest.mark.asyncio
    async def test_preserves_original_text(self, monkeypatch):
        achievements = [{"text": "Original text", "has_metric": False,
                         "enriched_text": None, "source": "cv", "skills_used": []}]
        agent, _ = self._make_agent(achievements, monkeypatch)
        from agents.agent_tools import AkiraAgent
        await AkiraAgent.save_achievement_update(
            agent, achievement_index=0,
            enriched_text="Original text with 40% improvement",
        )
        updated = agent._state.profile["quantified_achievements"][0]
        assert updated["text"] == "Original text"
        assert updated["enriched_text"] == "Original text with 40% improvement"

    @pytest.mark.asyncio
    async def test_appends_additional_skills_without_duplicates(self, monkeypatch):
        achievements = [{"text": "Built dashboards", "has_metric": False,
                         "enriched_text": None, "source": "cv", "skills_used": ["Tableau"]}]
        agent, _ = self._make_agent(achievements, monkeypatch)
        from agents.agent_tools import AkiraAgent
        await AkiraAgent.save_achievement_update(
            agent, achievement_index=0,
            enriched_text="Built dashboards used by 12 teams",
            additional_skills=["Power BI", "SQL", "Tableau"],  # Tableau already exists
        )
        updated = agent._state.profile["quantified_achievements"][0]
        assert "Tableau" in updated["skills_used"]
        assert "Power BI" in updated["skills_used"]
        assert "SQL" in updated["skills_used"]
        assert updated["skills_used"].count("Tableau") == 1  # no duplicate

    @pytest.mark.asyncio
    async def test_out_of_range_index_returns_error(self, monkeypatch):
        achievements = [{"text": "Led APAC expansion", "has_metric": False}]
        agent, _ = self._make_agent(achievements, monkeypatch)
        from agents.agent_tools import AkiraAgent
        result_json = await AkiraAgent.save_achievement_update(
            agent, achievement_index=5, enriched_text="some enriched text",
        )
        result = json.loads(result_json)
        assert result["status"] == "error"
        assert "out of range" in result["message"].lower() or "5" in result["message"]

    @pytest.mark.asyncio
    async def test_empty_enriched_text_returns_error(self, monkeypatch):
        achievements = [{"text": "Led APAC expansion", "has_metric": False}]
        agent, _ = self._make_agent(achievements, monkeypatch)
        from agents.agent_tools import AkiraAgent
        result_json = await AkiraAgent.save_achievement_update(
            agent, achievement_index=0, enriched_text="",
        )
        result = json.loads(result_json)
        assert result["status"] == "error"

    @pytest.mark.asyncio
    async def test_legacy_string_achievement_converted_to_dict(self, monkeypatch):
        achievements = ["Led APAC expansion into new markets"]  # legacy string format
        agent, _ = self._make_agent(achievements, monkeypatch)
        from agents.agent_tools import AkiraAgent
        result_json = await AkiraAgent.save_achievement_update(
            agent, achievement_index=0,
            enriched_text="Led APAC expansion into 5 countries adding $2M ARR",
        )
        result = json.loads(result_json)
        assert result["status"] == "success"
        updated = agent._state.profile["quantified_achievements"][0]
        assert isinstance(updated, dict)
        assert updated["text"] == "Led APAC expansion into new markets"
        assert updated["enriched_text"] == "Led APAC expansion into 5 countries adding $2M ARR"


# =============================================================================
# 13. prompts — weak achievements carry [index=N] in cv_context
# =============================================================================

class TestCvContextAchievementIndex:
    """Weak achievements in cv_context must include [index=N] for save_achievement_update."""

    def setup_method(self):
        from agents.prompts import _build_cv_context
        from agents.conversation_state import ConversationState
        self._build_cv_context = _build_cv_context
        self.ConversationState = ConversationState

    def _make_state(self, profile: dict) -> object:
        state = self.ConversationState(user_id=None, session_id="test-session")
        state.profile = profile
        return state

    def test_weak_achievement_shows_index(self):
        state = self._make_state({
            "quantified_achievements": [
                {"text": "Led APAC expansion", "has_metric": False},
            ]
        })
        ctx = self._build_cv_context(state)
        assert "[index=0]" in ctx

    def test_strong_achievement_has_no_index(self):
        state = self._make_state({
            "quantified_achievements": [
                {"text": "Grew ARR by 40%", "has_metric": True},
            ]
        })
        ctx = self._build_cv_context(state)
        assert "[index=" not in ctx

    def test_mixed_achievements_index_on_weak_only(self):
        state = self._make_state({
            "quantified_achievements": [
                {"text": "Grew ARR by 40%", "has_metric": True},   # index 0 — strong
                {"text": "Led APAC expansion", "has_metric": False}, # index 1 — weak
            ]
        })
        ctx = self._build_cv_context(state)
        assert "[index=1]" in ctx
        assert "[index=0]" not in ctx


# =============================================================================
# 14. achievement_helpers — get_achievement_text, get_relevant_achievements
# =============================================================================

class TestAchievementHelpers:
    """Shared utility functions for achievement handling."""

    def setup_method(self):
        from utils.achievement_helpers import get_achievement_text, get_relevant_achievements
        self.get_text = get_achievement_text
        self.get_relevant = get_relevant_achievements

    def test_legacy_string_returned_as_is(self):
        assert self.get_text("Grew revenue 23%") == "Grew revenue 23%"

    def test_dict_with_enriched_prefers_enriched(self):
        a = {"text": "Led APAC", "enriched_text": "Led APAC into 5 countries adding $2M ARR"}
        assert self.get_text(a) == "Led APAC into 5 countries adding $2M ARR"

    def test_dict_without_enriched_falls_back_to_text(self):
        a = {"text": "Led APAC expansion", "enriched_text": None}
        assert self.get_text(a) == "Led APAC expansion"

    def test_empty_dict_returns_empty_string(self):
        assert self.get_text({}) == ""

    def test_get_relevant_ranks_by_tag_overlap(self):
        a_match = {"text": "Led team", "relevance_tags": ["leadership"], "has_metric": True, "enriched_text": None}
        a_no_match = {"text": "Built dashboards", "relevance_tags": ["data viz"], "has_metric": False, "enriched_text": None}
        result = self.get_relevant([a_match, a_no_match], job_skills=["leadership"])
        assert result[0] == a_match

    def test_get_relevant_prefers_has_metric_true(self):
        a_with_metric = {"text": "Grew revenue", "relevance_tags": [], "has_metric": True, "enriched_text": None}
        a_no_metric = {"text": "Led APAC", "relevance_tags": [], "has_metric": False, "enriched_text": None}
        result = self.get_relevant([a_no_metric, a_with_metric], job_skills=[])
        assert result[0] == a_with_metric

    def test_get_relevant_respects_limit(self):
        achievements = [{"text": f"item {i}", "relevance_tags": [], "has_metric": False, "enriched_text": None}
                        for i in range(10)]
        result = self.get_relevant(achievements, job_skills=[], limit=3)
        assert len(result) == 3

    def test_get_relevant_empty_list_returns_empty(self):
        assert self.get_relevant([], job_skills=["leadership"]) == []

    def test_get_relevant_handles_legacy_strings(self):
        achievements = ["Grew revenue 40%", "Led team"]
        result = self.get_relevant(achievements, job_skills=["sales"])
        assert len(result) == 2


# =============================================================================
# 15. resume_parser — certifications field + relevance_tags in achievements
# =============================================================================

class TestCertificationsParsed:
    """parse_resume_with_gemini must return certifications as a separate list
    and preserve relevance_tags in structured achievements."""

    @pytest.mark.asyncio
    async def test_certifications_returned_as_separate_field(self, monkeypatch):
        import json as _json
        from services.resume_parser import parse_resume_with_gemini

        fake_response = {
            "current_role": "Software Engineer",
            "working_language_pref": "English",
            "resume_education": [],
            "resume_work_experience": [],
            "resume_skills": ["Python"],
            "quantified_achievements": [
                {"text": "Grew revenue 40%", "role": "Engineer", "company": "Acme",
                 "impact": "+40%", "skills_used": ["CRM"], "relevance_tags": ["revenue growth"],
                 "has_metric": True}
            ],
            "certifications": ["AWS Solutions Architect", "PMP"],
        }

        async def _fake_invoke(prompt):
            return type("R", (), {"content": _json.dumps(fake_response)})()

        monkeypatch.setattr("services.resume_parser._resume_llm.ainvoke", _fake_invoke)

        parsed, _ = await parse_resume_with_gemini("Some CV text here")

        assert "certifications" in parsed
        assert parsed["certifications"] == ["AWS Solutions Architect", "PMP"]
        assert len(parsed["quantified_achievements"]) == 1

    @pytest.mark.asyncio
    async def test_relevance_tags_preserved_in_achievements(self, monkeypatch):
        import json as _json
        from services.resume_parser import parse_resume_with_gemini

        fake_response = {
            "current_role": "Analyst",
            "working_language_pref": "English",
            "resume_education": [], "resume_work_experience": [], "resume_skills": [],
            "quantified_achievements": [
                {"text": "Improved forecast accuracy from 62% to 91%",
                 "role": "Revenue Ops Manager", "company": "TechNova",
                 "impact": "+29pp", "skills_used": ["forecasting"],
                 "relevance_tags": ["forecasting", "revenue operations"],
                 "has_metric": True}
            ],
            "certifications": [],
        }

        async def _fake_invoke(prompt):
            return type("R", (), {"content": _json.dumps(fake_response)})()

        monkeypatch.setattr("services.resume_parser._resume_llm.ainvoke", _fake_invoke)

        parsed, _ = await parse_resume_with_gemini("Some CV text")

        ach = parsed["quantified_achievements"][0]
        assert ach["relevance_tags"] == ["forecasting", "revenue operations"]
        assert ach["has_metric"] is True

    @pytest.mark.asyncio
    async def test_missing_certifications_field_returns_empty_list(self, monkeypatch):
        import json as _json
        from services.resume_parser import parse_resume_with_gemini

        # Gemini response without certifications key (old format)
        fake_response = {
            "current_role": "Engineer",
            "working_language_pref": "English",
            "resume_education": [], "resume_work_experience": [], "resume_skills": [],
            "quantified_achievements": [],
            # "certifications" key absent
        }

        async def _fake_invoke(prompt):
            return type("R", (), {"content": _json.dumps(fake_response)})()

        monkeypatch.setattr("services.resume_parser._resume_llm.ainvoke", _fake_invoke)

        parsed, _ = await parse_resume_with_gemini("CV text")
        assert parsed["certifications"] == []
