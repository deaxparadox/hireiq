# backend/tests/unit/test_normalizer.py
"""
Tests for Layer 1 normalize() — NormalizedContext assembly.

Covers: full profile, empty profile, chat mode (no role fallback),
browse mode (role fallback), industry-only, role-only, raw fields
preserved, soft preferences.
"""

import pytest
from unittest.mock import patch, AsyncMock

from services.search.normalized_context import FieldSource, NormalizedContext, TaggedField
from services.search.normalizer import normalize


# ── helpers ────────────────────────────────────────────────────────

def _full_profile():
    return {
        "target_industry": "Finance",
        "target_location": "London",
        "target_role": "Analyst",
        "current_role": "Junior Analyst",
        "target_company_type": "Enterprise",
        "resume_skills": ["Python", "SQL", "Excel"],
        "visa_sponsorship_required": True,
        "min_salary_fulltime": 50000,
        "working_language_pref": "English",
        "remote_preference": "hybrid",
        "profession": "Financial Analyst",
    }


def _disable_expansion():
    """Mock settings to disable industry hierarchy expansion."""
    mock_settings = type("S", (), {"industry_hierarchy_expansion_enabled": False})()
    return patch("services.search.normalizer.settings", mock_settings, create=True)


# Patch out KG transferable industries and industry expansion for all tests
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


# ── TaggedField unit tests ────────────────────────────────────────

class TestTaggedField:
    def test_default_is_unset(self):
        tf = TaggedField()
        assert not tf.is_set
        assert not tf
        assert tf.value is None
        assert tf.source == FieldSource.NONE

    def test_set_field_is_truthy(self):
        tf = TaggedField(value="Tech", source=FieldSource.EXPLICIT)
        assert tf.is_set
        assert bool(tf)

    def test_none_value_with_source_is_unset(self):
        tf = TaggedField(value=None, source=FieldSource.PROFILE)
        assert not tf.is_set


# ── Full profile ─────────────────────────────────────────────────

class TestNormalizeFullProfile:
    @pytest.mark.asyncio
    async def test_chat_full_profile_explicit_fields(self):
        ctx = await normalize(
            mode="chat",
            normalized_fields={
                "target_industry": "Technology",
                "location": "Berlin",
                "target_role": "Engineer",
            },
            explicit_fields={"target_industry", "location", "target_role"},
            user_profile=_full_profile(),
            thread_id="test-full",
        )
        assert isinstance(ctx, NormalizedContext)
        assert ctx.industry.value == "Technology"
        assert ctx.industry.source == FieldSource.EXPLICIT
        assert ctx.location.value == "Berlin"
        assert ctx.location.source == FieldSource.EXPLICIT
        assert ctx.role.value == "Engineer"
        assert ctx.role.source == FieldSource.EXPLICIT
        assert ctx.mode == "chat"

    @pytest.mark.asyncio
    async def test_browse_full_profile_explicit_fields(self):
        ctx = await normalize(
            mode="browse",
            raw_fields={
                "target_industry": "Healthcare",
                "location": "Amsterdam",
            },
            explicit_fields={"target_industry", "location"},
            user_profile=_full_profile(),
            thread_id="test-browse-full",
        )
        assert ctx.industry.value == "Healthcare"
        assert ctx.industry.source == FieldSource.EXPLICIT
        assert ctx.location.value == "Amsterdam"
        assert ctx.location.source == FieldSource.EXPLICIT
        # Role falls back to profile in browse
        assert ctx.role.value == "Analyst"
        assert ctx.role.source == FieldSource.PROFILE
        assert "role" in ctx.profile_fallback_fields


# ── Empty profile ────────────────────────────────────────────────

class TestNormalizeEmptyProfile:
    @pytest.mark.asyncio
    async def test_chat_no_profile_no_fields(self):
        ctx = await normalize(
            mode="chat",
            normalized_fields={},
            user_profile={},
            thread_id="test-empty",
        )
        assert not ctx.industry.is_set
        assert not ctx.role.is_set
        assert not ctx.location.is_set
        assert not ctx.skills.is_set
        assert ctx.profile_fallback_fields == []

    @pytest.mark.asyncio
    async def test_browse_no_profile_no_fields(self):
        ctx = await normalize(
            mode="browse",
            raw_fields={},
            user_profile={},
            thread_id="test-empty-browse",
        )
        assert not ctx.industry.is_set
        assert not ctx.role.is_set
        assert not ctx.location.is_set


# ── Chat mode: role never falls back to profile ──────────────────

class TestChatModeRoleNoFallback:
    @pytest.mark.asyncio
    async def test_chat_no_role_in_fields_skips_profile(self):
        ctx = await normalize(
            mode="chat",
            normalized_fields={"target_industry": "Technology"},
            explicit_fields={"target_industry"},
            user_profile={"target_role": "CEO", "current_role": "CTO"},
            thread_id="test-chat-no-role",
        )
        assert not ctx.role.is_set
        assert "role" not in ctx.profile_fallback_fields

    @pytest.mark.asyncio
    async def test_chat_role_from_fields_not_profile(self):
        ctx = await normalize(
            mode="chat",
            normalized_fields={"target_role": "Data Scientist"},
            explicit_fields={"target_role"},
            user_profile={"target_role": "CEO"},
            thread_id="test-chat-role-from-fields",
        )
        assert ctx.role.value == "Data Scientist"
        assert ctx.role.source == FieldSource.EXPLICIT


# ── Browse mode: role falls back to profile ──────────────────────

class TestBrowseModeRoleFallback:
    @pytest.mark.asyncio
    async def test_browse_role_fallback_to_profile(self):
        ctx = await normalize(
            mode="browse",
            raw_fields={},
            user_profile={"target_role": "Designer"},
            thread_id="test-browse-role-fb",
        )
        assert ctx.role.value == "Designer"
        assert ctx.role.source == FieldSource.PROFILE
        assert "role" in ctx.profile_fallback_fields

    @pytest.mark.asyncio
    async def test_browse_location_fallback_to_profile(self):
        ctx = await normalize(
            mode="browse",
            raw_fields={},
            user_profile={"target_location": "Paris"},
            thread_id="test-browse-loc-fb",
        )
        assert ctx.location.value == "Paris"
        assert ctx.location.source == FieldSource.PROFILE
        assert "location" in ctx.profile_fallback_fields

    @pytest.mark.asyncio
    async def test_browse_explicit_overrides_profile(self):
        ctx = await normalize(
            mode="browse",
            raw_fields={"location": "Tokyo"},
            explicit_fields={"location"},
            user_profile={"target_location": "Paris"},
            thread_id="test-browse-override",
        )
        assert ctx.location.value == "Tokyo"
        assert ctx.location.source == FieldSource.EXPLICIT
        assert "location" not in ctx.profile_fallback_fields


# ── Industry-only search ─────────────────────────────────────────

class TestIndustryOnlySearch:
    @pytest.mark.asyncio
    async def test_industry_only_sets_industry(self):
        ctx = await normalize(
            mode="chat",
            normalized_fields={"target_industry": "Healthcare"},
            explicit_fields={"target_industry"},
            user_profile={},
            thread_id="test-ind-only",
        )
        assert ctx.industry.value == "Healthcare"
        assert ctx.industry.source == FieldSource.EXPLICIT
        assert not ctx.role.is_set
        assert not ctx.location.is_set

    @pytest.mark.asyncio
    async def test_industry_broadening_with_location(self):
        """When no industry but location+company_type set, defaults to Technology."""
        ctx = await normalize(
            mode="chat",
            normalized_fields={"location": "Berlin", "target_company_type": "Startup"},
            explicit_fields={"location", "target_company_type"},
            user_profile={},
            thread_id="test-broadening",
        )
        assert ctx.industry.value == "Technology"
        assert ctx.industry.source == FieldSource.INFERRED


# ── Role-only search ─────────────────────────────────────────────

class TestRoleOnlySearch:
    @pytest.mark.asyncio
    async def test_role_only_sets_role(self):
        ctx = await normalize(
            mode="chat",
            normalized_fields={"target_role": "Product Manager"},
            explicit_fields={"target_role"},
            user_profile={},
            thread_id="test-role-only",
        )
        assert ctx.role.value == "Product Manager"
        assert ctx.role.source == FieldSource.EXPLICIT
        assert not ctx.industry.is_set

    @pytest.mark.asyncio
    async def test_current_role_fallback(self):
        ctx = await normalize(
            mode="chat",
            normalized_fields={"current_role": "Backend Dev"},
            explicit_fields={"current_role"},
            user_profile={},
            thread_id="test-current-role",
        )
        assert ctx.role.value == "Backend Dev"
        assert ctx.role.source == FieldSource.EXPLICIT


# ── Raw fields preserved ─────────────────────────────────────────

class TestRawFieldsPreserved:
    @pytest.mark.asyncio
    async def test_raw_fields_from_normalization_metadata(self):
        ctx = await normalize(
            mode="chat",
            normalized_fields={"target_industry": "information_technology"},
            normalization_metadata={
                "field_results": {
                    "target_industry": {"raw_input": "tech startups"},
                    "current_role": {"raw_input": "software dev"},
                    "location": {"raw_input": "the bay area"},
                }
            },
            user_profile={},
            thread_id="test-raw",
        )
        assert ctx.raw_industry == "tech startups"
        assert ctx.raw_role == "software dev"
        assert ctx.raw_location == "the bay area"

    @pytest.mark.asyncio
    async def test_raw_user_term_from_raw_extractions(self):
        ctx = await normalize(
            mode="chat",
            normalized_fields={},
            raw_extractions=[
                {"field_hint": "industry", "type_hint": "industry", "term": "fintech"},
            ],
            user_profile={},
            thread_id="test-raw-term",
        )
        assert ctx.raw_user_term == "fintech"

    @pytest.mark.asyncio
    async def test_raw_fields_fallback_to_extracted(self):
        ctx = await normalize(
            mode="chat",
            normalized_fields={},
            extracted_fields={
                "target_industry": "AI",
                "current_role": "ML Engineer",
                "location": "San Francisco",
            },
            user_profile={},
            thread_id="test-raw-ef",
        )
        assert ctx.raw_industry == "AI"
        assert ctx.raw_role == "ML Engineer"
        assert ctx.raw_location == "San Francisco"


# ── Soft preferences ─────────────────────────────────────────────

class TestSoftPreferences:
    @pytest.mark.asyncio
    async def test_soft_prefs_exclude_hard_filters(self):
        ctx = await normalize(
            mode="chat",
            normalized_fields={"target_industry": "Finance"},
            explicit_fields={"target_industry"},
            user_profile={
                "target_industry": "Finance",
                "target_location": "London",
                "visa_sponsorship_required": True,
            },
            thread_id="test-soft",
        )
        # industry is a hard filter, should NOT be in soft_preferences
        assert "industry" not in ctx.soft_preferences
        # location is NOT a hard filter, should be in soft_preferences
        assert ctx.soft_preferences.get("location") == "London"
        # visa is NOT a hard filter, should be in soft_preferences
        assert ctx.soft_preferences.get("visa_sponsorship") is True

    @pytest.mark.asyncio
    async def test_soft_prefs_empty_when_all_hardened(self):
        ctx = await normalize(
            mode="chat",
            normalized_fields={
                "target_industry": "Tech",
                "location": "Berlin",
                "visa_sponsorship": True,
            },
            explicit_fields={"target_industry", "location", "visa_sponsorship"},
            user_profile={
                "target_industry": "Tech",
                "target_location": "Berlin",
                "visa_sponsorship_required": True,
            },
            thread_id="test-soft-all-hard",
        )
        assert ctx.soft_preferences.get("industry") is None
        assert ctx.soft_preferences.get("location") is None
        assert ctx.soft_preferences.get("visa_sponsorship") is None


# ── Skills resolution ────────────────────────────────────────────

class TestSkillsResolution:
    @pytest.mark.asyncio
    async def test_skills_from_fields(self):
        ctx = await normalize(
            mode="chat",
            normalized_fields={"skills": ["React", "TypeScript"]},
            explicit_fields={"skills"},
            user_profile={"resume_skills": ["Python"]},
            thread_id="test-skills-fields",
        )
        assert ctx.skills.value == ["React", "TypeScript"]
        assert ctx.skills.source == FieldSource.EXPLICIT

    @pytest.mark.asyncio
    async def test_skills_fallback_to_profile(self):
        ctx = await normalize(
            mode="chat",
            normalized_fields={},
            user_profile={"resume_skills": ["Java", "Spring"]},
            thread_id="test-skills-profile",
        )
        assert ctx.skills.value == ["Java", "Spring"]
        assert ctx.skills.source == FieldSource.PROFILE
        assert "skills" in ctx.profile_fallback_fields


# ── Source tagging ───────────────────────────────────────────────

class TestSourceTagging:
    @pytest.mark.asyncio
    async def test_chat_non_explicit_is_inferred(self):
        ctx = await normalize(
            mode="chat",
            normalized_fields={"target_industry": "Tech"},
            explicit_fields=set(),  # nothing explicit
            user_profile={},
            thread_id="test-src-inferred",
        )
        assert ctx.industry.source == FieldSource.INFERRED

    @pytest.mark.asyncio
    async def test_browse_non_explicit_is_profile(self):
        ctx = await normalize(
            mode="browse",
            raw_fields={"target_industry": "Tech"},
            explicit_fields=set(),  # nothing explicit
            user_profile={},
            thread_id="test-src-profile",
        )
        assert ctx.industry.source == FieldSource.PROFILE

    @pytest.mark.asyncio
    async def test_work_env_from_profile(self):
        ctx = await normalize(
            mode="chat",
            normalized_fields={},
            user_profile={"remote_preference": "remote"},
            thread_id="test-wenv",
        )
        assert ctx.work_env_type.value == "remote"
        assert ctx.work_env_type.source == FieldSource.PROFILE
        assert "work_env_type" in ctx.profile_fallback_fields


# ── Cross-industry enrichments ───────────────────────────────────

class TestCrossIndustryEnrichments:
    @pytest.mark.asyncio
    async def test_explicit_industry_skips_enrichments(self):
        ctx = await normalize(
            mode="chat",
            normalized_fields={"target_industry": "Finance"},
            extracted_fields={"target_industry": "Finance"},
            normalization_metadata={},
            user_profile={},
            thread_id="test-cross-skip",
        )
        assert "skip_reason" in ctx.cross_industry_enrichments

    @pytest.mark.asyncio
    async def test_enrichments_from_metadata(self):
        ctx = await normalize(
            mode="chat",
            normalized_fields={},
            extracted_fields={},
            normalization_metadata={
                "field_results": {
                    "current_role": {
                        "enrichments": {
                            "industries_to_search": ["Tech", "Finance"],
                            "primary_industries": ["Tech"],
                            "secondary_industries": ["Finance"],
                        }
                    }
                }
            },
            user_profile={},
            thread_id="test-cross-enrich",
        )
        assert "Tech" in ctx.cross_industry_enrichments.get("industries_to_search", [])
        assert "Finance" in ctx.cross_industry_enrichments.get("industries_to_search", [])


# ── Thread ID passthrough ────────────────────────────────────────

class TestThreadId:
    @pytest.mark.asyncio
    async def test_thread_id_passed_through(self):
        ctx = await normalize(
            mode="chat",
            normalized_fields={},
            user_profile={},
            thread_id="my-thread-123",
        )
        assert ctx.thread_id == "my-thread-123"
