"""
Tests that profile fallback keys match the live user_profiles schema.

These tests would have caught every bug in the audit:
- "skills" vs "resume_skills"
- "career_level" vs "experience_level"
- "working_languages" vs "working_language_pref"

Two test classes:
1. TestBrowseProfileFallbacks — browse_service reads correct profile keys
2. TestNormalizerProfileFallbacks — normalizer falls back to correct profile keys
"""

import pytest
from unittest.mock import patch, AsyncMock

from services.user.browse_service import _build_browse_explicitness
from services.search.normalizer import normalize
from services.search.normalized_context import FieldSource


# ── Live DB column names (verified via Supabase 2026-04-14) ──────

PROFILE_WITH_ALL_FIELDS = {
    "target_industry": "Finance",
    "target_location": "Netherlands",
    "target_role": "Full Stack Developer",
    "resume_skills": ["Python", "React", "TypeScript"],
    "visa_sponsorship_required": "yes",
    "experience_level": "Senior",
    "working_language_pref": "English",
    "remote_preference": "hybrid",
    "deal_breakers": ["no_relocation"],
    "min_salary_fulltime": 60000,
    "target_salary": 80000,
    "target_company_type": "Enterprise",
    "career_priority": "Growth",
}


# ── browse_service: _build_browse_explicitness ───────────────────

class TestBrowseProfileFallbacks:
    """When no UI filter is selected, browse_service should read the
    correct profile key and put its value into raw_fields."""

    def _build_with_no_ui_filters(self):
        ui_filters = {}
        raw_fields, explicit_fields = _build_browse_explicitness(
            ui_filters, PROFILE_WITH_ALL_FIELDS
        )
        return raw_fields, explicit_fields

    def test_industry_falls_back_to_target_industry(self):
        raw, expl = self._build_with_no_ui_filters()
        assert raw.get("target_industry") == "Finance"
        assert "target_industry" not in expl

    def test_location_falls_back_to_target_location(self):
        raw, expl = self._build_with_no_ui_filters()
        assert raw.get("location") == "Netherlands"
        assert "location" not in expl

    def test_role_falls_back_to_target_role(self):
        raw, expl = self._build_with_no_ui_filters()
        assert raw.get("target_role") == "Full Stack Developer"
        assert "target_role" not in expl

    def test_skills_falls_back_to_resume_skills(self):
        raw, expl = self._build_with_no_ui_filters()
        assert raw.get("skills") == ["Python", "React", "TypeScript"]
        assert "skills" not in expl

    def test_visa_falls_back_to_visa_sponsorship_required(self):
        raw, expl = self._build_with_no_ui_filters()
        assert raw.get("visa_sponsorship") == "yes"
        assert "visa_sponsorship" not in expl

    def test_career_level_falls_back_to_experience_level(self):
        raw, expl = self._build_with_no_ui_filters()
        assert raw.get("career_level") == "Senior"
        assert "career_level" not in expl

    def test_languages_falls_back_to_working_language_pref(self):
        raw, expl = self._build_with_no_ui_filters()
        assert raw.get("languages") == "English"
        assert "languages" not in expl

    def test_work_arrangement_falls_back_to_remote_preference(self):
        raw, expl = self._build_with_no_ui_filters()
        assert raw.get("work_arrangement") == "hybrid"
        assert "work_arrangement" not in expl

    def test_ui_filter_overrides_profile_and_is_explicit(self):
        ui_filters = {"industry": "Healthcare"}
        raw, expl = _build_browse_explicitness(
            ui_filters, PROFILE_WITH_ALL_FIELDS
        )
        assert raw.get("target_industry") == "Healthcare"
        assert "target_industry" in expl

    def test_empty_profile_produces_no_raw_fields(self):
        raw, expl = _build_browse_explicitness({}, {})
        assert len(raw) == 0
        assert len(expl) == 0


# ── normalizer: profile fallback for each field ──────────────────

@pytest.fixture(autouse=True)
def _no_external_deps():
    with patch(
        "services.search.normalizer._resolve_transferable_industries",
        new_callable=AsyncMock,
        return_value=[],
    ), patch(
        "services.search.normalizer._resolve_industry_expansion",
        return_value=[],
    ):
        yield


class TestNormalizerProfileFallbacks:
    """When raw_fields is empty, normalizer should fall back to profile
    values for every field that has a fallback path."""

    @pytest.mark.asyncio
    async def _ctx_from_empty_raw(self):
        return await normalize(
            mode="browse",
            raw_fields={},
            explicit_fields=set(),
            user_profile=PROFILE_WITH_ALL_FIELDS,
            thread_id="test-fallback",
        )

    @pytest.mark.asyncio
    async def test_industry_from_profile(self):
        ctx = await self._ctx_from_empty_raw()
        assert ctx.industry.value is not None
        assert ctx.industry.source == FieldSource.PROFILE

    @pytest.mark.asyncio
    async def test_location_from_profile(self):
        ctx = await self._ctx_from_empty_raw()
        assert ctx.location.value == "Netherlands"
        assert ctx.location.source == FieldSource.PROFILE

    @pytest.mark.asyncio
    async def test_role_from_profile(self):
        ctx = await self._ctx_from_empty_raw()
        assert ctx.role.value == "Full Stack Developer"
        assert ctx.role.source == FieldSource.PROFILE

    @pytest.mark.asyncio
    async def test_skills_from_profile(self):
        ctx = await self._ctx_from_empty_raw()
        assert ctx.skills.is_set
        assert ctx.skills.source == FieldSource.PROFILE
        assert "Python" in ctx.skills.value

    @pytest.mark.asyncio
    async def test_visa_from_profile(self):
        ctx = await self._ctx_from_empty_raw()
        assert ctx.visa_sponsorship.is_set
        assert ctx.visa_sponsorship.source == FieldSource.PROFILE

    @pytest.mark.asyncio
    async def test_career_level_from_profile(self):
        ctx = await self._ctx_from_empty_raw()
        assert ctx.career_level.is_set
        assert ctx.career_level.value == "Senior"
        assert ctx.career_level.source == FieldSource.PROFILE

    @pytest.mark.asyncio
    async def test_working_language_from_profile(self):
        ctx = await self._ctx_from_empty_raw()
        assert ctx.working_language.is_set
        assert ctx.working_language.value == "English"
        assert ctx.working_language.source == FieldSource.PROFILE

    @pytest.mark.asyncio
    async def test_work_env_from_profile(self):
        ctx = await self._ctx_from_empty_raw()
        assert ctx.work_env_type.is_set
        assert ctx.work_env_type.value == "hybrid"
        assert ctx.work_env_type.source == FieldSource.PROFILE

    @pytest.mark.asyncio
    async def test_deal_breakers_from_profile(self):
        ctx = await self._ctx_from_empty_raw()
        assert ctx.deal_breakers.is_set
        assert ctx.deal_breakers.source == FieldSource.PROFILE

    @pytest.mark.asyncio
    async def test_company_type_from_profile(self):
        ctx = await self._ctx_from_empty_raw()
        assert ctx.company_type.is_set
        assert ctx.company_type.value == "Enterprise"
        assert ctx.company_type.source == FieldSource.PROFILE

    @pytest.mark.asyncio
    async def test_career_priority_from_profile(self):
        ctx = await self._ctx_from_empty_raw()
        assert ctx.career_priority.is_set
        assert ctx.career_priority.value == "Growth"
        assert ctx.career_priority.source == FieldSource.PROFILE

    @pytest.mark.asyncio
    async def test_all_fallback_fields_tracked(self):
        ctx = await self._ctx_from_empty_raw()
        for field_name in ["role", "location", "industry", "skills",
                           "visa_sponsorship", "career_level",
                           "working_language", "work_env_type",
                           "deal_breakers", "target_company_type",
                           "career_priority"]:
            assert field_name in ctx.profile_fallback_fields, (
                f"{field_name} not in profile_fallback_fields"
            )
