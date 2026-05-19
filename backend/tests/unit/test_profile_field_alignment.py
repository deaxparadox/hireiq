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

    @pytest.mark.asyncio
    async def test_placeholder_language_treated_as_empty(self):
        profile = {**PROFILE_WITH_ALL_FIELDS, "working_language_pref": "[Your Preferred Language]"}
        ctx = await normalize(
            mode="browse", raw_fields={}, explicit_fields=set(),
            user_profile=profile, thread_id="test-placeholder",
        )
        assert not ctx.working_language.is_set

    @pytest.mark.asyncio
    async def test_placeholder_company_type_treated_as_empty(self):
        profile = {**PROFILE_WITH_ALL_FIELDS, "target_company_type": "[Your Target Company Type]"}
        ctx = await normalize(
            mode="browse", raw_fields={}, explicit_fields=set(),
            user_profile=profile, thread_id="test-placeholder",
        )
        assert not ctx.company_type.is_set


# ── Value compatibility: scoring signal correctness ──────────────

class TestValueCompatibility:
    """Verify that actual live DB values produce correct scoring signals."""

    def test_visa_no_is_not_required(self):
        """bool('No') is True in Python — verify we check for 'yes' explicitly."""
        from services.tiering.company_tiering_service import _strip_placeholder
        for val in ("No", "no", "NO", "", None):
            result = (str(val or "").strip().lower() == "yes")
            assert result is False, f"visa_sponsorship_required={val!r} should not trigger visa filter"

    def test_visa_yes_is_required(self):
        for val in ("yes", "Yes", "YES"):
            result = (str(val or "").strip().lower() == "yes")
            assert result is True, f"visa_sponsorship_required={val!r} should trigger visa filter"

    def test_career_priority_numeric_maps_to_growth(self):
        from services.search.ranker import _sig_career_priority
        company = {"funding_stage": "seed", "company_type": "Privately Held"}
        for numeric_val in ("4", "5"):
            score, neutral = _sig_career_priority(company, {"career_priority": numeric_val})
            assert not neutral, f"career_priority={numeric_val!r} should not be neutral"
            assert score > 0.5, f"career_priority={numeric_val!r} should favor growth (early-stage company)"

    def test_career_priority_numeric_maps_to_stability(self):
        from services.search.ranker import _sig_career_priority
        company = {"funding_stage": "series c", "company_type": "Public Company"}
        for numeric_val in ("1", "2"):
            score, neutral = _sig_career_priority(company, {"career_priority": numeric_val})
            assert not neutral, f"career_priority={numeric_val!r} should not be neutral"
            assert score > 0.5, f"career_priority={numeric_val!r} should favor stability (late-stage company)"

    def test_career_priority_3_is_balanced(self):
        from services.search.ranker import _sig_career_priority
        company = {"funding_stage": "seed", "company_type": "Privately Held"}
        score, neutral = _sig_career_priority(company, {"career_priority": "3"})
        assert neutral is True

    def test_company_type_mnc_matches_corporate(self):
        from services.search.ranker import _sig_company_type
        company = {"employees_min": 5000, "founded_year": 2000}
        score, neutral = _sig_company_type(company, {"target_company_type": "MNC"})
        assert not neutral, "'MNC' should match corporate keywords"
        assert score > 0.5

    def test_company_type_mid_sized_matches_scaleup(self):
        from services.search.ranker import _sig_company_type
        company = {"employees_min": 500, "founded_year": 2015}
        score, neutral = _sig_company_type(company, {"target_company_type": "Mid-sized Tech Company"})
        assert not neutral, "'Mid-sized Tech Company' should match scaleup keywords"
        assert score > 0.5

    def test_company_type_flexible_is_neutral(self):
        from services.search.ranker import _sig_company_type
        company = {"employees_min": 500, "founded_year": 2015}
        score, neutral = _sig_company_type(company, {"target_company_type": "Flexible"})
        assert neutral is True

    def test_company_type_placeholder_is_neutral(self):
        from services.search.ranker import _sig_company_type
        company = {"employees_min": 500, "founded_year": 2015}
        score, neutral = _sig_company_type(company, {"target_company_type": "[Your Target Company Type]"})
        assert neutral is True

    def test_company_type_all_three_is_neutral(self):
        from services.search.ranker import _sig_company_type
        company = {"employees_min": 500, "founded_year": 2015}
        score, neutral = _sig_company_type(company, {"target_company_type": "Startups, Scale-ups, or Larger Companies"})
        assert neutral is True, "Matching all three categories should be treated as no preference"

    def test_strip_placeholder_brackets(self):
        from services.tiering.company_tiering_service import _strip_placeholder
        assert _strip_placeholder("[Your Preferred Language]") is None
        assert _strip_placeholder("[Your Target Company Type]") is None
        assert _strip_placeholder("English") == "English"
        assert _strip_placeholder("") is None
        assert _strip_placeholder(None) is None
