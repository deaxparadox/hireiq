# backend/tests/unit/test_normalizer.py
"""
Tests for Layer 1 normalize() — NormalizedContext assembly.

Covers: full profile, empty profile, chat mode (no role fallback),
browse mode (role fallback), industry-only, role-only, raw fields
preserved, soft preferences.
"""

import pytest
from unittest.mock import patch, AsyncMock, MagicMock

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
        assert ctx.industry.is_set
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
        assert ctx.industry.is_set
        assert ctx.industry.source == FieldSource.EXPLICIT
        assert ctx.location.value == "Amsterdam"
        assert ctx.location.source == FieldSource.EXPLICIT
        # Role falls back to profile in both modes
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


# ── Chat mode: role falls back to profile (unified with browse) ──

class TestChatModeRoleFallback:
    @pytest.mark.asyncio
    async def test_chat_no_role_in_fields_falls_back_to_profile(self):
        ctx = await normalize(
            mode="chat",
            normalized_fields={"target_industry": "Technology"},
            explicit_fields={"target_industry"},
            user_profile={"target_role": "CEO", "current_role": "CTO"},
            thread_id="test-chat-no-role",
        )
        assert ctx.role.is_set
        assert ctx.role.value == "CEO"
        assert ctx.role.source == FieldSource.PROFILE
        assert "role" in ctx.profile_fallback_fields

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
        assert ctx.industry.is_set
        assert ctx.industry.source == FieldSource.EXPLICIT
        assert not ctx.role.is_set
        assert not ctx.location.is_set

    @pytest.mark.asyncio
    async def test_no_industry_no_broadening(self):
        """When no industry, no fake broadening to Technology."""
        ctx = await normalize(
            mode="chat",
            normalized_fields={"location": "Berlin", "target_company_type": "Startup"},
            explicit_fields={"location", "target_company_type"},
            user_profile={},
            thread_id="test-broadening",
        )
        assert not ctx.industry.is_set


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
        # location now falls back from profile → hard filter, NOT in soft_preferences
        assert "location" not in ctx.soft_preferences
        assert ctx.location.is_set
        assert ctx.location.value == "London"
        assert ctx.location.source == FieldSource.PROFILE
        # visa is now resolved from profile → hard filter, NOT in soft_preferences
        assert "visa_sponsorship" not in ctx.soft_preferences
        assert ctx.visa_sponsorship.is_set
        assert ctx.visa_sponsorship.value is True
        assert ctx.visa_sponsorship.source == FieldSource.PROFILE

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
    async def test_non_explicit_is_profile_chat(self):
        ctx = await normalize(
            mode="chat",
            normalized_fields={"target_industry": "Tech"},
            explicit_fields=set(),  # nothing explicit
            user_profile={},
            thread_id="test-src-profile-chat",
        )
        assert ctx.industry.source == FieldSource.PROFILE

    @pytest.mark.asyncio
    async def test_non_explicit_is_profile_browse(self):
        ctx = await normalize(
            mode="browse",
            raw_fields={"target_industry": "Tech"},
            explicit_fields=set(),  # nothing explicit
            user_profile={},
            thread_id="test-src-profile-browse",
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


# ── Layer 1→2 contract tests ────────────────────────────────────
# These verify that Layer 2 (retrieve) gets what it needs:
# every resolved field MUST have a corresponding normalized_keys entry.


def _mock_ontology_cache(industry_map=None, profession_map=None):
    """
    Return patches for ontology key resolution.
    industry_map: {"Healthcare": "healthcare_social", ...}
    profession_map: {"software engineer": "software_developers", ...}
    """
    industry_map = industry_map or {}
    profession_map = profession_map or {}

    def fake_normalize_term(term, ontology_type=None):
        key = industry_map.get(term)
        if key:
            return term, {"key": key, "method": "exact", "confidence": 1.0, "type": "industries"}
        return term, {"key": None, "method": "passthrough", "confidence": 0.5, "type": ontology_type}

    def fake_profession_lookup(val_lower, original, professions):
        key = profession_map.get(val_lower)
        if key:
            return {"normalized_key": key}
        return None

    mock_cache = MagicMock()
    mock_cache.normalize_term.side_effect = fake_normalize_term
    mock_cache.profession_taxonomy = {"professions": {}}

    # Patch at source modules (local imports in normalizer resolve there)
    return (
        patch("core.ontology_cache.get_ontology_cache", return_value=mock_cache),
        patch("graph.components.normalization.fast_profession_lookup", side_effect=fake_profession_lookup),
    )


class TestLayer2Contract:
    """
    Contract tests: Layer 1 output must give Layer 2 retrieve() everything
    it needs. Every set TaggedField must have a corresponding normalized_keys
    entry so Path A (ontology-translated) has fuel.
    """

    @pytest.mark.asyncio
    async def test_browse_healthcare_produces_both_raw_and_key(self):
        ind_patch, role_patch = _mock_ontology_cache(
            industry_map={"Healthcare": "healthcare_social"},
        )
        with ind_patch, role_patch:
            ctx = await normalize(
                mode="browse",
                raw_fields={"target_industry": "Healthcare"},
                explicit_fields={"target_industry"},
                user_profile={},
                thread_id="contract-healthcare",
            )
        assert ctx.raw_industry == "Healthcare"
        assert ctx.normalized_keys.get("target_industry") == "healthcare_social"

    @pytest.mark.asyncio
    async def test_browse_staffing_produces_both_raw_and_key(self):
        ind_patch, role_patch = _mock_ontology_cache(
            industry_map={"staffing and recruiting": "staffing_recruiting"},
        )
        with ind_patch, role_patch:
            ctx = await normalize(
                mode="browse",
                raw_fields={"target_industry": "staffing and recruiting"},
                explicit_fields={"target_industry"},
                user_profile={},
                thread_id="contract-staffing",
            )
        assert ctx.raw_industry == "staffing and recruiting"
        assert ctx.normalized_keys.get("target_industry") == "staffing_recruiting"

    @pytest.mark.asyncio
    async def test_chat_industry_produces_both_raw_and_key(self):
        """Chat mode with industry but no pre-populated normalized_keys."""
        ind_patch, role_patch = _mock_ontology_cache(
            industry_map={"Finance": "financial_services"},
        )
        with ind_patch, role_patch:
            ctx = await normalize(
                mode="chat",
                normalized_fields={"target_industry": "Finance"},
                explicit_fields={"target_industry"},
                normalized_keys={},  # empty — ontology fallback must fill
                # Chat populates raw_industry from normalization_metadata
                normalization_metadata={
                    "field_results": {"target_industry": {"raw_input": "Finance"}}
                },
                user_profile={},
                thread_id="contract-chat-ind",
            )
        assert ctx.raw_industry == "Finance"
        assert ctx.normalized_keys.get("target_industry") == "financial_services"

    @pytest.mark.asyncio
    async def test_chat_industry_preserves_existing_key(self):
        """When normalized_keys already has the key, don't overwrite."""
        ind_patch, role_patch = _mock_ontology_cache(
            industry_map={"Finance": "wrong_key"},
        )
        with ind_patch, role_patch:
            ctx = await normalize(
                mode="chat",
                normalized_fields={"target_industry": "Finance"},
                explicit_fields={"target_industry"},
                normalized_keys={"target_industry": "financial_services"},
                user_profile={},
                thread_id="contract-chat-preserve",
            )
        # Existing key preserved, ontology fallback NOT called
        assert ctx.normalized_keys["target_industry"] == "financial_services"

    @pytest.mark.asyncio
    async def test_browse_role_produces_both_raw_and_key(self):
        ind_patch, role_patch = _mock_ontology_cache(
            profession_map={"software engineer": "software_developers"},
        )
        with ind_patch, role_patch:
            ctx = await normalize(
                mode="browse",
                raw_fields={"target_role": "Software Engineer"},
                explicit_fields={"target_role"},
                user_profile={},
                thread_id="contract-role",
            )
        assert ctx.raw_role == "Software Engineer"
        assert ctx.normalized_keys.get("target_role") == "software_developers"

    @pytest.mark.asyncio
    async def test_browse_industry_and_role_both_keyed(self):
        """Both fields set → both normalized_keys populated."""
        ind_patch, role_patch = _mock_ontology_cache(
            industry_map={"Healthcare": "healthcare_social"},
            profession_map={"data scientist": "data_scientists"},
        )
        with ind_patch, role_patch:
            ctx = await normalize(
                mode="browse",
                raw_fields={
                    "target_industry": "Healthcare",
                    "target_role": "Data Scientist",
                },
                explicit_fields={"target_industry", "target_role"},
                user_profile={},
                thread_id="contract-both",
            )
        assert ctx.normalized_keys.get("target_industry") == "healthcare_social"
        assert ctx.normalized_keys.get("target_role") == "data_scientists"

    @pytest.mark.asyncio
    async def test_set_field_without_ontology_match_still_has_raw(self):
        """Unknown industry → no key, but raw_industry still set for Path B."""
        ind_patch, role_patch = _mock_ontology_cache()  # empty maps
        with ind_patch, role_patch:
            ctx = await normalize(
                mode="browse",
                raw_fields={"target_industry": "Underwater Basket Weaving"},
                explicit_fields={"target_industry"},
                user_profile={},
                thread_id="contract-unknown",
            )
        assert ctx.raw_industry == "Underwater Basket Weaving"
        # No ontology match → key absent, but Path B still has fuel via raw_industry
        assert ctx.normalized_keys.get("target_industry") is None

    @pytest.mark.asyncio
    async def test_generic_contract_industry_set_implies_key(self):
        """Generic: if industry TaggedField is set and ontology matches, key exists."""
        test_cases = [
            ("Technology", "information_technology"),
            ("Healthcare", "healthcare_social"),
            ("Finance", "financial_services"),
        ]
        for display_val, expected_key in test_cases:
            ind_patch, role_patch = _mock_ontology_cache(
                industry_map={display_val: expected_key},
            )
            with ind_patch, role_patch:
                ctx = await normalize(
                    mode="browse",
                    raw_fields={"target_industry": display_val},
                    explicit_fields={"target_industry"},
                    user_profile={},
                    thread_id=f"contract-generic-{display_val}",
                )
            assert ctx.industry.is_set, f"industry should be set for {display_val}"
            assert ctx.normalized_keys.get("target_industry") == expected_key, (
                f"normalized_keys['target_industry'] should be {expected_key} for {display_val}"
            )

    @pytest.mark.asyncio
    async def test_generic_contract_role_set_implies_key(self):
        """Generic: if role TaggedField is set and ontology matches, key exists."""
        test_cases = [
            ("product manager", "product_managers"),
            ("data analyst", "data_analysts"),
        ]
        for display_val, expected_key in test_cases:
            ind_patch, role_patch = _mock_ontology_cache(
                profession_map={display_val: expected_key},
            )
            with ind_patch, role_patch:
                ctx = await normalize(
                    mode="browse",
                    raw_fields={"target_role": display_val.title()},
                    explicit_fields={"target_role"},
                    user_profile={},
                    thread_id=f"contract-generic-{display_val}",
                )
            assert ctx.role.is_set, f"role should be set for {display_val}"
            assert ctx.normalized_keys.get("target_role") == expected_key, (
                f"normalized_keys['target_role'] should be {expected_key} for {display_val}"
            )
