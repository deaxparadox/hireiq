# backend/tests/unit/test_persona_summary.py
"""
Comprehensive tests for the lean persona summary system.

Covers:
- Pure helpers: _build_headline, _build_interview_profile, _sanitize_skills
- New pure helpers: _match_label, _is_certification, _why_it_matters,
  _build_interview_summary, _build_recruiter_view, _get_role_family,
  _map_to_vertical, _should_boost_stem
- Skill gap wrapping (mocked GraphInsightsService)
- Transferable industries mapping (mocked career_graph_service)
- Full generate_persona_summary orchestration (mocked I/O)
- Response shape validation (no old fields)
"""

import pytest
import asyncio
import logging
from unittest.mock import AsyncMock, MagicMock, patch

# Import pure helpers directly
from services.user.portfolio_service import (
    _build_headline,
    _build_interview_profile,
    _sanitize_skills,
    _match_label,
    _is_certification,
    _why_it_matters,
    _build_interview_summary,
    _build_recruiter_view,
    _get_role_family,
    _map_to_vertical,
    _should_boost_stem,
    PortfolioGeneratorService,
    ROLE_FAMILY_HINTS,
    INDUSTRY_VERTICAL_MAP,
)
from models.portfolio_schemas import (
    PersonaSummaryResponse,
    InterviewProfile,
    InterviewProfileHint,
    RecruiterView,
    StrengthItem,
    GrowthEdge,
    SkillPlan,
    SkillGapItem,
    IndustryFit,
    TransferableIndustries,
    PersonaMetadata,
    PersonaBlock,
)
from config.dimension_templates import DIMENSION_TEMPLATES


# ═══════════════════════════════════════════════════════════════════════════════
# 1. _build_headline tests
# ═══════════════════════════════════════════════════════════════════════════════

class TestBuildHeadline:
    """Test all headline generation cases — pure function, no LLM."""

    def test_all_three_fields(self):
        result = _build_headline("Operations Director", "CTO", "Deep Tech")
        assert result == "Operations Director → CTO in Deep Tech"

    def test_current_and_target_role_only(self):
        result = _build_headline("Operations Director", "CTO", None)
        assert result == "Operations Director → CTO"

    def test_target_role_only(self):
        result = _build_headline(None, "Data Scientist", None)
        assert result == "Aspiring Data Scientist"

    def test_current_role_only(self):
        result = _build_headline("Software Engineer", None, None)
        assert result == "Software Engineer exploring new opportunities"

    def test_no_roles(self):
        result = _build_headline(None, None, None)
        assert result == "Career explorer"

    def test_empty_strings_treated_as_falsy(self):
        result = _build_headline("", "", "")
        assert result == "Career explorer"

    def test_current_and_industry_no_target(self):
        """Industry alone without target_role doesn't get used."""
        result = _build_headline("PM", None, "Healthcare")
        assert result == "PM exploring new opportunities"

    def test_target_role_and_industry_no_current(self):
        """Without current_role, falls to 'Aspiring target_role'."""
        result = _build_headline(None, "UX Designer", "E-commerce")
        assert result == "Aspiring UX Designer"


# ═══════════════════════════════════════════════════════════════════════════════
# 2. _build_interview_profile tests
# ═══════════════════════════════════════════════════════════════════════════════

class TestBuildInterviewProfile:
    """Test interview profile construction from assessment scores."""

    def _make_scores(self, **overrides):
        """Helper: build a full score dict with defaults at 0.5, then override."""
        base = {dim: 0.5 for dim in DIMENSION_TEMPLATES}
        base.update(overrides)
        return base

    def test_all_high_scores(self):
        """All scores >= 0.7 → 3 strengths (capped), no growth_edge."""
        scores = {dim: 0.9 for dim in DIMENSION_TEMPLATES}
        result = _build_interview_profile(scores)
        assert result is not None
        assert len(result.strengths) == 3  # capped at 3
        assert result.growth_edge is None  # lowest is 0.9 > 0.6

    def test_all_low_scores(self):
        """All scores < 0.7 → no strengths → returns None."""
        scores = {dim: 0.4 for dim in DIMENSION_TEMPLATES}
        result = _build_interview_profile(scores)
        assert result is None

    def test_mixed_scores(self):
        """Mix of high and low → strengths from high, growth_edge from lowest."""
        scores = self._make_scores(
            communication_clarity=0.85,
            technical_depth=0.75,
            problem_solving_rigor=0.3,
        )
        result = _build_interview_profile(scores)
        assert result is not None
        assert len(result.strengths) >= 2
        # Strengths should be communication_clarity and technical_depth
        strength_dims = [s.dimension for s in result.strengths]
        assert "communication_clarity" in strength_dims
        assert "technical_depth" in strength_dims
        # Growth edge should be the lowest
        assert result.growth_edge is not None
        assert result.growth_edge.dimension == "problem_solving_rigor"
        assert result.growth_edge.score == 0.3

    def test_threshold_exactly_0_7(self):
        """Score of exactly 0.7 is >= 0.7, so counts as a strength."""
        scores = self._make_scores(
            communication_clarity=0.7,
            technical_depth=0.7,
        )
        result = _build_interview_profile(scores)
        assert result is not None
        strength_dims = [s.dimension for s in result.strengths]
        assert "communication_clarity" in strength_dims
        assert "technical_depth" in strength_dims

    def test_threshold_exactly_0_6(self):
        """Score of exactly 0.6 is <= 0.6, so is eligible for growth_edge."""
        scores = self._make_scores(
            communication_clarity=0.8,
            technical_depth=0.8,
            impact_evidence=0.6,
        )
        result = _build_interview_profile(scores)
        assert result is not None
        # impact_evidence may or may not be the lowest — depends on other defaults
        # but 0.6 should qualify as growth_edge if it's the lowest
        # (base scores are 0.5, so 0.5 is lower)
        # Check that growth_edge exists and its score <= 0.6
        if result.growth_edge:
            assert result.growth_edge.score <= 0.6

    def test_fewer_than_2_valid_dims_returns_none(self, caplog):
        """< 2 valid float dimensions → None + warning log."""
        scores = {"communication_clarity": 0.8}  # only 1 dimension
        with caplog.at_level(logging.WARNING):
            result = _build_interview_profile(scores)
        assert result is None
        assert "< 2 valid dimension scores" in caplog.text

    def test_non_numeric_scores_ignored(self):
        """Non-float values are silently skipped."""
        scores = {
            "communication_clarity": 0.9,
            "technical_depth": "not_a_number",
            "domain_expertise": None,
            "problem_solving_rigor": 0.8,
        }
        result = _build_interview_profile(scores)
        assert result is not None
        # Only 2 valid dims (comm + problem_solving), both >= 0.7
        assert len(result.strengths) == 2

    def test_empty_scores_returns_none(self, caplog):
        """Empty dict → None."""
        with caplog.at_level(logging.WARNING):
            result = _build_interview_profile({})
        assert result is None

    def test_strength_labels_match_templates(self):
        """Verify strength labels come from DIMENSION_TEMPLATES."""
        scores = self._make_scores(communication_clarity=0.9, technical_depth=0.85)
        result = _build_interview_profile(scores)
        assert result is not None
        for s in result.strengths:
            tmpl = DIMENSION_TEMPLATES[s.dimension]
            assert s.label == tmpl["strength_label"]
            assert s.description == tmpl["strength_desc"]

    def test_growth_edge_uses_weak_copy(self):
        """Growth edge uses weak_label, weak_diagnosis, weak_tip from templates."""
        scores = self._make_scores(
            communication_clarity=0.9,
            technical_depth=0.8,
            impact_evidence=0.2,
        )
        result = _build_interview_profile(scores)
        assert result is not None
        assert result.growth_edge is not None
        dim = result.growth_edge.dimension
        tmpl = DIMENSION_TEMPLATES[dim]
        assert result.growth_edge.label == tmpl["weak_label"]
        assert result.growth_edge.diagnosis == tmpl["weak_diagnosis"]
        assert result.growth_edge.tip == tmpl["weak_tip"]


# ═══════════════════════════════════════════════════════════════════════════════
# 3. _sanitize_skills tests
# ═══════════════════════════════════════════════════════════════════════════════

class TestSanitizeSkills:
    """Test resume_skills sanitization — edge cases that the plan specified."""

    def test_none(self):
        assert _sanitize_skills(None) == []

    def test_empty_list(self):
        assert _sanitize_skills([]) == []

    def test_empty_string(self):
        assert _sanitize_skills("") == []

    def test_comma_separated_string(self):
        result = _sanitize_skills("Python, Java, Rust")
        assert result == ["Python", "Java", "Rust"]

    def test_list_of_strings(self):
        result = _sanitize_skills(["Python", "Java", "Rust"])
        assert result == ["Python", "Java", "Rust"]

    def test_list_with_empty_strings(self):
        result = _sanitize_skills(["Python", "", "  ", "Rust"])
        assert result == ["Python", "Rust"]

    def test_list_with_none_values(self):
        result = _sanitize_skills(["Python", None, "Rust"])
        assert result == ["Python", "Rust"]

    def test_integer_input(self):
        """Non-string, non-list → empty."""
        assert _sanitize_skills(42) == []

    def test_dict_input(self):
        """Dict input → empty."""
        assert _sanitize_skills({"key": "val"}) == []

    def test_strips_whitespace(self):
        result = _sanitize_skills(["  Python  ", " Java "])
        assert result == ["Python", "Java"]


# ═══════════════════════════════════════════════════════════════════════════════
# 4. _match_label tests
# ═══════════════════════════════════════════════════════════════════════════════

class TestMatchLabel:
    """Test match percentage → label mapping at key thresholds."""

    def test_zero_percent(self):
        assert _match_label(0.0) == "Early in journey"

    def test_19_percent(self):
        assert _match_label(19.0) == "Early in journey"

    def test_20_percent(self):
        assert _match_label(20.0) == "Developing fit"

    def test_49_percent(self):
        assert _match_label(49.0) == "Developing fit"

    def test_50_percent(self):
        assert _match_label(50.0) == "Strong emerging fit"

    def test_79_percent(self):
        assert _match_label(79.0) == "Strong emerging fit"

    def test_80_percent(self):
        assert _match_label(80.0) == "High fit"

    def test_100_percent(self):
        assert _match_label(100.0) == "High fit"


# ═══════════════════════════════════════════════════════════════════════════════
# 5. Skill dedup + cert filter tests
# ═══════════════════════════════════════════════════════════════════════════════

class TestSkillDedupAndCertFilter:
    """Test skill deduplication and certification filtering."""

    def test_is_certification_true(self):
        assert _is_certification("AWS ML Specialty") is True
        assert _is_certification("Certified Kubernetes Admin") is True
        assert _is_certification("Google Cloud Professional Certificate") is True

    def test_is_certification_false(self):
        assert _is_certification("Python") is False
        assert _is_certification("Docker") is False
        assert _is_certification("Machine Learning") is False

    def test_skill_dedup_removes_duplicates(self):
        """Integration: _build_skill_plan deduplicates skills by name."""
        # Tested via mocked _build_skill_plan below
        pass

    def test_cert_filter_removes_certifications(self):
        """Integration: _build_skill_plan filters certifications."""
        # Tested via mocked _build_skill_plan below
        pass


# ═══════════════════════════════════════════════════════════════════════════════
# 6. _why_it_matters tests
# ═══════════════════════════════════════════════════════════════════════════════

class TestWhyItMatters:
    """Test static and generic fallback why_it_matters text."""

    def test_known_skill_mlops(self):
        result = _why_it_matters("MLOps", "ML Engineer")
        assert "production pipelines" in result

    def test_known_skill_docker(self):
        result = _why_it_matters("Docker", "ML Engineer")
        assert "containerization" in result

    def test_known_skill_kubernetes(self):
        result = _why_it_matters("Kubernetes", "ML Engineer")
        assert "deploying" in result or "scaling" in result

    def test_unknown_skill_generic_fallback(self):
        result = _why_it_matters("Obscure Framework XYZ", "Data Scientist")
        assert "Data Scientist" in result
        assert "Frequently required" in result

    def test_case_insensitive_match(self):
        result = _why_it_matters("DOCKER", "DevOps Engineer")
        assert "containerization" in result


# ═══════════════════════════════════════════════════════════════════════════════
# 7. _build_interview_summary tests
# ═══════════════════════════════════════════════════════════════════════════════

class TestBuildInterviewSummary:
    """Test deterministic interview summary generation."""

    def test_two_strengths_one_edge(self):
        strengths = [
            StrengthItem(label="Clear communication", description="", dimension="communication_clarity", score=0.85),
            StrengthItem(label="Deep technical knowledge", description="", dimension="technical_depth", score=0.80),
        ]
        growth_edge = GrowthEdge(label="Show more impact", diagnosis="", tip="", dimension="impact_evidence", score=0.4)
        result = _build_interview_summary(strengths, growth_edge)
        assert result.startswith("Comes across as")
        assert "clear communication" in result
        assert "deep technical knowledge" in result
        assert "show more impact" in result
        assert result.endswith(".")

    def test_one_strength_no_edge(self):
        strengths = [
            StrengthItem(label="Strong ownership", description="", dimension="ownership_accountability", score=0.75),
        ]
        result = _build_interview_summary(strengths, None)
        assert result.startswith("Demonstrates")
        assert "strong ownership" in result
        assert result.endswith(".")

    def test_no_strengths(self):
        result = _build_interview_summary([], None)
        assert "no standout strengths" in result


# ═══════════════════════════════════════════════════════════════════════════════
# 8. _build_recruiter_view tests
# ═══════════════════════════════════════════════════════════════════════════════

class TestBuildRecruiterView:
    """Test recruiter view generation from assessment scores."""

    def test_strengths_and_concerns(self):
        """High scores → strengths, low scores → concern."""
        assessment = {
            "communication_clarity": 0.9,
            "technical_depth": 0.85,
            "impact_evidence": 0.3,
        }
        result = _build_recruiter_view(assessment, DIMENSION_TEMPLATES)
        assert len(result.key_strengths) == 2
        assert len(result.concerns) == 1
        assert "communicator" in result.key_strengths[0].lower() or "technical" in result.key_strengths[0].lower()

    def test_all_high_no_concerns(self):
        """All scores >= 0.7 → 2 strengths, 0 concerns."""
        assessment = {dim: 0.9 for dim in DIMENSION_TEMPLATES}
        result = _build_recruiter_view(assessment, DIMENSION_TEMPLATES)
        assert len(result.key_strengths) == 2
        assert len(result.concerns) == 0

    def test_empty_assessment(self):
        """No valid scores → empty strengths and concerns."""
        result = _build_recruiter_view({}, DIMENSION_TEMPLATES)
        assert result.key_strengths == []
        assert result.concerns == []


# ═══════════════════════════════════════════════════════════════════════════════
# 9. Interview hints tests
# ═══════════════════════════════════════════════════════════════════════════════

class TestInterviewHints:
    """Test role family detection and interview hints."""

    def test_data_ml_role(self):
        assert _get_role_family("Machine Learning Engineer") == "data_ml"
        assert _get_role_family("Data Scientist") == "data_ml"

    def test_engineering_role(self):
        assert _get_role_family("Software Engineer") == "engineering"
        assert _get_role_family("DevOps Engineer") == "engineering"

    def test_product_role(self):
        assert _get_role_family("Product Manager") == "product"

    def test_design_role(self):
        assert _get_role_family("UX Designer") == "design"

    def test_default_role(self):
        assert _get_role_family("Business Analyst") == "default"
        assert _get_role_family(None) == "default"

    def test_hints_exist_for_all_families(self):
        for family in ["engineering", "data_ml", "product", "design", "default"]:
            hints = ROLE_FAMILY_HINTS[family]
            assert len(hints) >= 2
            for hint in hints:
                assert len(hint) > 10


# ═══════════════════════════════════════════════════════════════════════════════
# 10. Industry vertical mapping tests
# ═══════════════════════════════════════════════════════════════════════════════

class TestIndustryVerticalMapping:
    """Test taxonomy key → real vertical name mapping."""

    def test_machine_learning_maps_to_technology(self):
        name, hint = _map_to_vertical("machine_learning", "Machine Learning")
        assert name == "Technology"
        assert hint is not None
        assert "demand" in hint.lower()

    def test_finance_insurance_maps(self):
        name, hint = _map_to_vertical("finance_insurance", "Finance/Insurance")
        assert name == "Finance & Insurance"
        assert hint is not None

    def test_unmapped_key_returns_none(self):
        """Unmapped keys return (None, None) — no raw taxonomy pass-through."""
        name, hint = _map_to_vertical("religious_admin", "Religious Administration")
        assert name is None
        assert hint is None

    def test_case_insensitive_lookup(self):
        name, hint = _map_to_vertical("MACHINE_LEARNING", "ml")
        # Key is lowered inside the function
        assert name == "Technology"

    def test_substring_fallback_defense_only(self):
        """'defense_systems' contains 'defense' → maps to Aerospace & Defense."""
        name, hint = _map_to_vertical("defense_systems", "Defense Systems")
        assert name == "Aerospace & Defense"
        assert hint is not None

    def test_substring_fallback_retail_analytics(self):
        """'retail_analytics' contains 'retail' → maps to Retail & E-Commerce."""
        name, hint = _map_to_vertical("retail_analytics", "Retail Analytics")
        assert name == "Retail & E-Commerce"

    def test_new_keys_technology_subcategories(self):
        """Verify newly added technology subcategories resolve correctly."""
        for key in ["computer_systems", "data_analytics", "cybersecurity", "b2b_saas"]:
            name, hint = _map_to_vertical(key, key)
            assert name == "Technology", f"{key} should map to Technology"

    def test_new_keys_education_subcategories(self):
        """Verify education subcategories resolve correctly."""
        name, _ = _map_to_vertical("business_schools", "Business Schools")
        assert name == "Education & EdTech"
        name, _ = _map_to_vertical("colleges_universities", "Colleges & Universities")
        assert name == "Education & EdTech"


# ═══════════════════════════════════════════════════════════════════════════════
# 11. STEM boost tests
# ═══════════════════════════════════════════════════════════════════════════════

class TestStemBoost:
    """Test STEM education + ML skills boost detection."""

    def test_stem_with_ml_skills(self):
        profile = {
            "resume_education": [{"degree": "MSc in Computer Engineering"}],
            "resume_skills": ["Python", "TensorFlow", "Docker"],
        }
        assert _should_boost_stem(profile) is True

    def test_stem_without_ml_skills(self):
        profile = {
            "resume_education": [{"degree": "BSc in Physics"}],
            "resume_skills": ["Excel", "PowerPoint"],
        }
        assert _should_boost_stem(profile) is False

    def test_ml_skills_without_stem_edu(self):
        profile = {
            "resume_education": [{"degree": "BA in History"}],
            "resume_skills": ["Python", "PyTorch", "Deep Learning"],
        }
        assert _should_boost_stem(profile) is False

    def test_no_education(self):
        profile = {
            "resume_skills": ["Python", "TensorFlow"],
        }
        assert _should_boost_stem(profile) is False

    def test_no_skills(self):
        profile = {
            "resume_education": [{"degree": "MSc in Computer Science"}],
        }
        assert _should_boost_stem(profile) is False


# ═══════════════════════════════════════════════════════════════════════════════
# 11b. Also-fits cap and STEM boost integration tests
# ═══════════════════════════════════════════════════════════════════════════════

class TestAlsoFitsCapAndStemBoost:
    """Test that also_fits is capped at 4 and STEM boost fires regardless of list size."""

    @pytest.fixture
    def service(self):
        svc = PortfolioGeneratorService.__new__(PortfolioGeneratorService)
        svc.llm = MagicMock()
        return svc

    def _make_industry_match(self, key, name, rank=1):
        match = MagicMock()
        match.to_key = key
        match.to_name = name
        match.weight = 0.8
        match.rank = rank
        return match

    @pytest.mark.asyncio
    async def test_also_fits_capped_at_4(self, service):
        """Even if E→I + E→P→I produce many entries, also_fits is capped at 4."""
        mock_ontology = MagicMock()
        mock_ontology.normalize_term.return_value = ("se", {"key": "PROF_SE"})
        mock_graph = MagicMock()
        mock_graph.get_industries.return_value = []  # no P→I
        # E→I returns 5 mapped industries
        mock_graph.get_industries_from_education.return_value = [
            {"industry_key": "software", "industry_name": "Software", "why": "CS degree"},
            {"industry_key": "finance", "industry_name": "Finance", "why": "Quant"},
            {"industry_key": "healthcare", "industry_name": "Healthcare", "why": "Data"},
            {"industry_key": "manufacturing", "industry_name": "Manufacturing", "why": "Automation"},
            {"industry_key": "retail", "industry_name": "Retail", "why": "Analytics"},
        ]
        mock_graph.get_education_career_path.return_value = {"error": "none"}

        with patch("core.ontology_cache.get_ontology_cache", return_value=mock_ontology), \
             patch("services.intelligence.career_graph_service.get_career_graph_service", return_value=mock_graph):
            result = await service._build_transferable_industries(
                {"target_role": "Software Engineer", "resume_education": [{"field": "CS"}]}
            )

        assert result is not None
        assert len(result.also_fits) <= 4

    @pytest.mark.asyncio
    async def test_stem_boost_fires_with_many_also_fits(self, service):
        """STEM boost should fire even when also_fits already has entries (old guard removed)."""
        mock_ontology = MagicMock()
        mock_ontology.normalize_term.return_value = ("mle", {"key": "mle"})
        mock_graph = MagicMock()
        mock_graph.get_industries.return_value = [
            self._make_industry_match("machine_learning", "ML", rank=1),
        ]
        # E→I produces entries that map to known verticals
        mock_graph.get_industries_from_education.return_value = [
            {"industry_key": "software", "industry_name": "Software", "why": "CS degree"},
            {"industry_key": "finance", "industry_name": "Finance", "why": "Quant"},
        ]
        mock_graph.get_education_career_path.return_value = {"error": "none"}

        stem_profile = {
            "target_role": "ML Engineer",
            "resume_education": [{"degree": "MSc in Computer Engineering"}],
            "resume_skills": ["Python", "TensorFlow", "Docker"],
        }

        with patch("core.ontology_cache.get_ontology_cache", return_value=mock_ontology), \
             patch("services.intelligence.career_graph_service.get_career_graph_service", return_value=mock_graph):
            result = await service._build_transferable_industries(stem_profile)

        assert result is not None
        # STEM boost should have added industries from STEM_BOOST_INDUSTRIES
        all_industries = [f.industry for f in result.primary] + [f.industry for f in result.also_fits]
        from services.user.portfolio_service import STEM_BOOST_INDUSTRIES
        boost_names = [name for name, _, _ in STEM_BOOST_INDUSTRIES]
        # At least one boost industry should be present (that wasn't already in the list)
        boost_found = sum(1 for b in boost_names if b in all_industries)
        assert boost_found >= 1, f"Expected at least 1 STEM boost industry, found {boost_found} in {all_industries}"


# ═══════════════════════════════════════════════════════════════════════════════
# 12. Education key extraction tests
# ═══════════════════════════════════════════════════════════════════════════════

class TestEducationKeyExtraction:
    """Test _extract_education_key with various degree formats."""

    @pytest.fixture
    def service(self):
        svc = PortfolioGeneratorService.__new__(PortfolioGeneratorService)
        svc.llm = MagicMock()
        return svc

    def test_degree_parsing_msc_in_aerospace(self, service):
        """'MSc in Aerospace engineering' extracts 'Aerospace engineering' as candidate."""
        mock_cache = MagicMock()
        # First call with field/degree → no key
        # Second call with extracted "Aerospace engineering" → returns key
        call_count = [0]
        def side_effect(term, category):
            call_count[0] += 1
            if "aerospace" in term.lower():
                return ("aerospace_engineering", {"key": "aerospace_engineering"})
            return (term, {})
        mock_cache.normalize_term.side_effect = side_effect

        profile = {
            "resume_education": [{"degree": "MSc in Aerospace engineering"}],
        }
        result = service._extract_education_key(profile, mock_cache)
        assert result == "aerospace_engineering"

    def test_explicit_field(self, service):
        """Explicit 'field' key is tried first."""
        mock_cache = MagicMock()
        mock_cache.normalize_term.return_value = ("computer_science", {"key": "computer_science"})

        profile = {
            "resume_education": [{"field": "Computer Science", "degree": "BS"}],
        }
        result = service._extract_education_key(profile, mock_cache)
        assert result == "computer_science"

    def test_no_education_returns_none(self, service):
        mock_cache = MagicMock()
        result = service._extract_education_key({}, mock_cache)
        assert result is None

    def test_empty_education_list(self, service):
        mock_cache = MagicMock()
        result = service._extract_education_key({"resume_education": []}, mock_cache)
        assert result is None


# ═══════════════════════════════════════════════════════════════════════════════
# 13. Skill gap wrapping tests (mocked GraphInsightsService)
# ═══════════════════════════════════════════════════════════════════════════════

class TestBuildSkillPlan:
    """Test _build_skill_plan with mocked dependencies."""

    @pytest.fixture
    def service(self):
        svc = PortfolioGeneratorService.__new__(PortfolioGeneratorService)
        svc.llm = MagicMock()
        return svc

    @pytest.mark.asyncio
    async def test_no_target_role_returns_none(self, service):
        result = await service._build_skill_plan({}, None, None)
        assert result is None

    @pytest.mark.asyncio
    async def test_skill_gap_with_missing_skills(self, service):
        """Non-empty missing_skills → mapped into SkillGapItems with reason + providers + why_it_matters."""
        mock_gap = {
            "target_role": "Software Engineer",
            "missing_skills": [
                {"skill_id": "sk_python", "name": "Python", "weight": 0.9},
                {"skill_id": "sk_docker", "name": "Docker", "weight": 0.7},
            ],
            "match_pct": 65.0,
        }
        mock_ontology = MagicMock()
        mock_ontology.normalize_term.return_value = ("Software Engineer", {"key": "PROF_SE"})

        mock_graph_insights = MagicMock()
        mock_graph_insights.skill_gap.return_value = mock_gap

        with patch("core.ontology_cache.get_ontology_cache", return_value=mock_ontology), \
             patch("services.intelligence.graph_insights_service.get_graph_insights_service", return_value=mock_graph_insights):
            result = await service._build_skill_plan(
                {"resume_skills": ["JavaScript", "React"]},
                "Software Engineer",
                "Technology",
            )

        assert result is not None
        assert result.target_role == "Software Engineer"
        assert result.match_pct == 65.0
        assert result.match_label == "Strong emerging fit"
        assert len(result.hard_skill_gaps) == 2
        assert result.hard_skill_gaps[0].skill == "Python"
        assert "Technology" in result.hard_skill_gaps[0].reason
        assert result.hard_skill_gaps[0].suggested_providers == ["Coursera", "Udemy"]
        # why_it_matters should be populated
        assert len(result.hard_skill_gaps[0].why_it_matters) > 0
        assert len(result.hard_skill_gaps[1].why_it_matters) > 0

    @pytest.mark.asyncio
    async def test_skill_gap_dedup_and_cert_filter(self, service):
        """Duplicate skills removed, certifications filtered."""
        mock_gap = {
            "target_role": "ML Engineer",
            "missing_skills": [
                {"name": "TensorFlow", "weight": 0.9},
                {"name": "tensorflow", "weight": 0.8},  # duplicate (case-insensitive)
                {"name": "AWS ML Specialty", "weight": 0.7},  # certification
                {"name": "Docker", "weight": 0.6},
            ],
            "match_pct": 40.0,
        }
        mock_ontology = MagicMock()
        mock_ontology.normalize_term.return_value = ("Machine Learning Engineer", {"key": "mle"})

        mock_graph_insights = MagicMock()
        mock_graph_insights.skill_gap.return_value = mock_gap

        with patch("core.ontology_cache.get_ontology_cache", return_value=mock_ontology), \
             patch("services.intelligence.graph_insights_service.get_graph_insights_service", return_value=mock_graph_insights):
            result = await service._build_skill_plan(
                {"resume_skills": ["Python"]},
                "Machine Learning Engineer",
                None,
            )

        assert result is not None
        skill_names = [g.skill for g in result.hard_skill_gaps]
        # TensorFlow appears once (dedup), AWS ML Specialty filtered
        assert skill_names.count("TensorFlow") == 1
        assert "AWS ML Specialty" not in skill_names
        assert "Docker" in skill_names

    @pytest.mark.asyncio
    async def test_profession_key_fallback(self, service):
        """When primary key returns match_pct=0, fallback to alt_key."""
        mock_ontology = MagicMock()
        mock_ontology.normalize_term.return_value = ("Machine Learning Engineer", {"key": "mle"})

        mock_graph_insights = MagicMock()
        # First call with "mle" → 0% match
        # Second call with "machine_learning_engineer" → 60% match
        def skill_gap_side_effect(user_skills, target_role_key):
            if target_role_key == "mle":
                return {"target_role": "mle", "missing_skills": [], "match_pct": 0.0}
            elif target_role_key == "machine_learning_engineer":
                return {
                    "target_role": "machine_learning_engineer",
                    "missing_skills": [{"name": "MLOps", "weight": 0.8}],
                    "match_pct": 60.0,
                }
            return None
        mock_graph_insights.skill_gap.side_effect = skill_gap_side_effect

        with patch("core.ontology_cache.get_ontology_cache", return_value=mock_ontology), \
             patch("services.intelligence.graph_insights_service.get_graph_insights_service", return_value=mock_graph_insights):
            result = await service._build_skill_plan(
                {"resume_skills": ["Python", "TensorFlow"]},
                "Machine Learning Engineer",
                None,
            )

        assert result is not None
        assert result.match_pct == 60.0
        assert result.target_role == "Machine Learning Engineer"  # human-readable display

    @pytest.mark.asyncio
    async def test_skill_gap_empty_missing_skills(self, service):
        """Empty missing_skills → hard_skill_gaps=[], but match_pct preserved."""
        mock_gap = {
            "target_role": "Software Engineer",
            "missing_skills": [],
            "match_pct": 100.0,
        }
        mock_ontology = MagicMock()
        mock_ontology.normalize_term.return_value = ("Software Engineer", {"key": "PROF_SE"})
        mock_graph_insights = MagicMock()
        mock_graph_insights.skill_gap.return_value = mock_gap

        with patch("core.ontology_cache.get_ontology_cache", return_value=mock_ontology), \
             patch("services.intelligence.graph_insights_service.get_graph_insights_service", return_value=mock_graph_insights):
            result = await service._build_skill_plan(
                {"resume_skills": ["Python", "Docker"]},
                "Software Engineer",
                None,
            )

        assert result is not None
        assert result.match_pct == 100.0
        assert result.match_label == "High fit"
        assert result.hard_skill_gaps == []

    @pytest.mark.asyncio
    async def test_skill_gap_service_fails_returns_none(self, service):
        """GraphInsightsService raises → skill_plan=None, no crash."""
        mock_ontology = MagicMock()
        mock_ontology.normalize_term.return_value = ("se", {"key": "PROF_SE"})
        mock_graph_insights = MagicMock()
        mock_graph_insights.skill_gap.side_effect = RuntimeError("Graph DB down")

        with patch("core.ontology_cache.get_ontology_cache", return_value=mock_ontology), \
             patch("services.intelligence.graph_insights_service.get_graph_insights_service", return_value=mock_graph_insights):
            result = await service._build_skill_plan(
                {"resume_skills": ["Python"]},
                "Software Engineer",
                None,
            )

        assert result is None

    @pytest.mark.asyncio
    async def test_normalization_fails_returns_none(self, service):
        """Ontology normalize_term raises → skill_plan=None."""
        mock_ontology = MagicMock()
        mock_ontology.normalize_term.side_effect = KeyError("Unknown profession")

        with patch("core.ontology_cache.get_ontology_cache", return_value=mock_ontology):
            result = await service._build_skill_plan(
                {"resume_skills": ["Python"]},
                "UnknownRole123",
                None,
            )

        assert result is None


# ═══════════════════════════════════════════════════════════════════════════════
# 14. Transferable industries mapping tests
# ═══════════════════════════════════════════════════════════════════════════════

class TestBuildTransferableIndustries:
    """Test _build_transferable_industries with mocked career_graph_service."""

    @pytest.fixture
    def service(self):
        svc = PortfolioGeneratorService.__new__(PortfolioGeneratorService)
        svc.llm = MagicMock()
        return svc

    def _make_industry_match(self, key, name, weight=0.8, rank=1):
        match = MagicMock()
        match.to_key = key
        match.to_name = name
        match.weight = weight
        match.rank = rank
        return match

    @pytest.mark.asyncio
    async def test_only_p2i(self, service):
        """Only P→I available → primary populated, also_fits empty."""
        mock_ontology = MagicMock()
        mock_ontology.normalize_term.return_value = ("Software Engineer", {"key": "PROF_SE"})
        mock_graph = MagicMock()
        mock_graph.get_industries.return_value = [
            self._make_industry_match("information_technology", "Information Technology", rank=1),
        ]
        mock_graph.get_industries_from_education.side_effect = Exception("no edu")
        mock_graph.get_education_career_path.side_effect = Exception("no edu")

        with patch("core.ontology_cache.get_ontology_cache", return_value=mock_ontology), \
             patch("services.intelligence.career_graph_service.get_career_graph_service", return_value=mock_graph):
            result = await service._build_transferable_industries(
                {"target_role": "Software Engineer"}
            )

        assert result is not None
        assert len(result.primary) == 1
        assert result.primary[0].source == "profession"
        # Should be mapped to "Technology" via INDUSTRY_VERTICAL_MAP
        assert result.primary[0].industry == "Technology"
        assert result.primary[0].demand_hint is not None

    @pytest.mark.asyncio
    async def test_p2i_plus_e2i_deduplicated(self, service):
        """P→I + E→I → both populated and deduplicated."""
        mock_ontology = MagicMock()
        mock_ontology.normalize_term.return_value = ("se", {"key": "PROF_SE"})
        mock_graph = MagicMock()
        mock_graph.get_industries.return_value = [
            self._make_industry_match("information_technology", "Information Technology", rank=1),
        ]
        mock_graph.get_industries_from_education.return_value = [
            {"industry_key": "information_technology", "industry_name": "IT", "why": "CS degree"},  # duplicate (same mapped vertical)
            {"industry_key": "finance", "industry_name": "Finance", "why": "Quant skills"},
        ]
        mock_graph.get_education_career_path.return_value = {"error": "no data"}

        with patch("core.ontology_cache.get_ontology_cache", return_value=mock_ontology), \
             patch("services.intelligence.career_graph_service.get_career_graph_service", return_value=mock_graph):
            result = await service._build_transferable_industries(
                {"target_role": "Software Engineer", "resume_education": [{"field": "CS"}]}
            )

        assert result is not None
        assert len(result.primary) == 1  # information_technology → Technology
        assert result.primary[0].industry == "Technology"
        assert len(result.also_fits) == 1  # finance → Finance & Insurance (IT deduplicated)
        assert result.also_fits[0].industry == "Finance & Insurance"

    @pytest.mark.asyncio
    async def test_all_graph_calls_fail_returns_none(self, service):
        """All graph calls throw → transferable_industries=None."""
        mock_ontology = MagicMock()
        mock_ontology.normalize_term.side_effect = Exception("Ontology down")

        with patch("core.ontology_cache.get_ontology_cache", return_value=mock_ontology):
            result = await service._build_transferable_industries(
                {"target_role": "PM"}
            )

        assert result is None

    @pytest.mark.asyncio
    async def test_no_target_role_no_education(self, service):
        """No target_role and no education → None."""
        mock_ontology = MagicMock()
        mock_graph = MagicMock()
        mock_graph.get_industries.return_value = []

        with patch("core.ontology_cache.get_ontology_cache", return_value=mock_ontology), \
             patch("services.intelligence.career_graph_service.get_career_graph_service", return_value=mock_graph):
            result = await service._build_transferable_industries({})

        assert result is None


# ═══════════════════════════════════════════════════════════════════════════════
# 15. Full generate_persona_summary orchestration tests
# ═══════════════════════════════════════════════════════════════════════════════

class TestGeneratePersonaSummary:
    """Test the full orchestration with all I/O mocked."""

    @pytest.fixture
    def service(self):
        svc = PortfolioGeneratorService.__new__(PortfolioGeneratorService)
        # Mock LLM
        mock_llm = AsyncMock()
        mock_llm.ainvoke.return_value = MagicMock(content="A seasoned professional with strong expertise.")
        svc.llm = mock_llm
        return svc

    def _full_profile(self):
        return {
            "current_role": "Senior Software Engineer",
            "target_role": "Engineering Manager",
            "target_industry": "FinTech",
            "resume_skills": ["Python", "Leadership", "System Design"],
            "resume_education": [{"field": "Computer Science", "degree": "BS CS"}],
            "resume_full_name": "Jane Doe",
            "resume_email": "jane@example.com",
            "resume_work_experience": [{"title": "Senior SWE", "company": "BigCo"}],
        }

    def _full_assessment(self):
        return {
            "communication_clarity": 0.85,
            "technical_depth": 0.9,
            "domain_expertise": 0.75,
            "problem_solving_rigor": 0.8,
            "ownership_accountability": 0.7,
            "experience_consistency": 0.65,
            "impact_evidence": 0.4,
            "overall_credibility": 0.78,
        }

    @pytest.mark.asyncio
    async def test_full_profile_with_assessment(self, service):
        """Full profile + assessment → all blocks populated, including new fields."""
        assessment = self._full_assessment()

        with patch("utils.db_auth.get_user_assessments", new_callable=AsyncMock, return_value=assessment), \
             patch.object(service, "_build_skill_plan", new_callable=AsyncMock, return_value=SkillPlan(
                 target_role="Engineering Manager",
                 match_pct=72.0,
                 match_label="Strong emerging fit",
                 hard_skill_gaps=[SkillGapItem(skill="People Management", reason="Key requirement.", why_it_matters="Essential for leading teams.", suggested_providers=["Coursera", "Udemy"])],
             )), \
             patch.object(service, "_build_transferable_industries", new_callable=AsyncMock, return_value=TransferableIndustries(
                 primary=[IndustryFit(industry="FinTech", reason="Top match", source="profession")],
                 also_fits=[],
             )):
            result = await service.generate_persona_summary(
                profile_data=self._full_profile(),
                user_id="user_123",
            )

        # Response shape
        assert isinstance(result, PersonaSummaryResponse)
        assert result.persona.headline == "Senior Software Engineer → Engineering Manager in FinTech"
        assert len(result.persona.pitch) > 10
        assert result.persona.ai_verified is True
        assert result.persona.credibility_score == 0.78
        assert result.persona.ai_verified_description is not None
        assert "clarity" in result.persona.ai_verified_description.lower()

        # Interview profile with new fields
        assert result.interview_profile is not None
        assert len(result.interview_profile.strengths) >= 2
        assert result.interview_profile.growth_edge is not None
        assert result.interview_profile.growth_edge.dimension == "impact_evidence"
        assert result.interview_profile.summary is not None
        assert result.interview_profile.recruiter_view is not None
        assert len(result.interview_profile.recruiter_view.key_strengths) >= 1

        # No interview hints when assessment exists
        assert result.interview_profile_hints is None

        # Skill plan
        assert result.skill_plan is not None
        assert result.skill_plan.match_pct == 72.0
        assert result.skill_plan.match_label == "Strong emerging fit"
        assert len(result.skill_plan.hard_skill_gaps) == 1

        # Transferable industries
        assert result.transferable_industries is not None
        assert len(result.transferable_industries.primary) == 1

        # Metadata
        assert result.metadata.has_assessment is True
        assert result.metadata.llm_calls == 1
        assert result.metadata.generation_time_ms >= 0

        # NO old fields
        result_dict = result.dict()
        assert "template" not in result_dict
        assert "sections" not in result_dict
        assert "field_order" not in result_dict
        assert "confidence" not in result_dict

    @pytest.mark.asyncio
    async def test_no_assessment_gets_hints(self, service):
        """No assessment row → interview_profile=None, interview_profile_hints populated."""
        with patch("utils.db_auth.get_user_assessments", new_callable=AsyncMock, return_value=None), \
             patch.object(service, "_build_skill_plan", new_callable=AsyncMock, return_value=None), \
             patch.object(service, "_build_transferable_industries", new_callable=AsyncMock, return_value=None):
            result = await service.generate_persona_summary(
                profile_data=self._full_profile(),
                user_id="user_123",
            )

        assert result.interview_profile is None
        assert result.interview_profile_hints is not None
        assert len(result.interview_profile_hints) >= 2
        assert result.metadata.has_assessment is False
        assert result.persona.ai_verified is False
        assert result.persona.credibility_score is None
        assert result.persona.ai_verified_description is None

    @pytest.mark.asyncio
    async def test_no_target_role(self, service):
        """No target_role → headline fallback, skill_plan=None."""
        profile = {"current_role": "Analyst"}

        with patch("utils.db_auth.get_user_assessments", new_callable=AsyncMock, return_value=None), \
             patch.object(service, "_build_skill_plan", new_callable=AsyncMock, return_value=None), \
             patch.object(service, "_build_transferable_industries", new_callable=AsyncMock, return_value=None):
            result = await service.generate_persona_summary(
                profile_data=profile,
                user_id="user_123",
            )

        assert result.persona.headline == "Analyst exploring new opportunities"
        assert result.skill_plan is None

    @pytest.mark.asyncio
    async def test_no_roles_at_all(self, service):
        """Neither current nor target role → 'Career explorer'."""
        with patch("utils.db_auth.get_user_assessments", new_callable=AsyncMock, return_value=None), \
             patch.object(service, "_build_skill_plan", new_callable=AsyncMock, return_value=None), \
             patch.object(service, "_build_transferable_industries", new_callable=AsyncMock, return_value=None):
            result = await service.generate_persona_summary(
                profile_data={},
                user_id=None,
            )

        assert result.persona.headline == "Career explorer"

    @pytest.mark.asyncio
    async def test_llm_failure_falls_back_to_headline(self, service):
        """LLM fails → pitch equals headline."""
        service.llm.ainvoke.side_effect = RuntimeError("LLM down")

        with patch("utils.db_auth.get_user_assessments", new_callable=AsyncMock, return_value=None), \
             patch.object(service, "_build_skill_plan", new_callable=AsyncMock, return_value=None), \
             patch.object(service, "_build_transferable_industries", new_callable=AsyncMock, return_value=None):
            result = await service.generate_persona_summary(
                profile_data={"current_role": "PM", "target_role": "VP"},
                user_id=None,
            )

        assert result.persona.headline == "PM → VP"
        assert result.persona.pitch == "PM → VP"  # fallback to headline
        assert result.metadata.llm_calls == 0

    @pytest.mark.asyncio
    async def test_all_dependencies_fail(self, service):
        """All external deps fail → still returns 200-equivalent with partial data."""
        service.llm.ainvoke.side_effect = RuntimeError("LLM down")

        with patch("utils.db_auth.get_user_assessments", new_callable=AsyncMock, side_effect=Exception("DB down")), \
             patch.object(service, "_build_skill_plan", new_callable=AsyncMock, return_value=None), \
             patch.object(service, "_build_transferable_industries", new_callable=AsyncMock, return_value=None):
            result = await service.generate_persona_summary(
                profile_data={"current_role": "Engineer"},
                user_id="user_123",
            )

        # Should not raise — returns partial response
        assert isinstance(result, PersonaSummaryResponse)
        assert result.persona.headline == "Engineer exploring new opportunities"
        assert result.interview_profile is None
        assert result.skill_plan is None
        assert result.transferable_industries is None
        assert result.metadata.has_assessment is False

    @pytest.mark.asyncio
    async def test_assessment_with_few_valid_dims(self, service):
        """Assessment with < 2 valid float dimensions → interview_profile=None."""
        assessment = {"communication_clarity": 0.9}  # only 1 valid

        with patch("utils.db_auth.get_user_assessments", new_callable=AsyncMock, return_value=assessment), \
             patch.object(service, "_build_skill_plan", new_callable=AsyncMock, return_value=None), \
             patch.object(service, "_build_transferable_industries", new_callable=AsyncMock, return_value=None):
            result = await service.generate_persona_summary(
                profile_data=self._full_profile(),
                user_id="user_123",
            )

        assert result.interview_profile is None
        assert result.metadata.has_assessment is True  # row existed
        assert result.persona.ai_verified is True  # row existed

    @pytest.mark.asyncio
    async def test_exactly_1_llm_call(self, service):
        """Verify metadata.llm_calls === 1 in normal operation."""
        with patch("utils.db_auth.get_user_assessments", new_callable=AsyncMock, return_value=None), \
             patch.object(service, "_build_skill_plan", new_callable=AsyncMock, return_value=None), \
             patch.object(service, "_build_transferable_industries", new_callable=AsyncMock, return_value=None):
            result = await service.generate_persona_summary(
                profile_data=self._full_profile(),
                user_id=None,
            )

        assert result.metadata.llm_calls == 1
        service.llm.ainvoke.assert_called_once()

    @pytest.mark.asyncio
    async def test_name_stripped_from_prompt(self, service):
        """Profile with name → LLM prompt doesn't contain the name."""
        profile = self._full_profile()
        profile["resume_full_name"] = "Jane Doe"

        captured_prompt = []
        async def capture_ainvoke(prompt):
            captured_prompt.append(prompt)
            return MagicMock(content="A seasoned professional.")
        service.llm.ainvoke.side_effect = capture_ainvoke

        with patch("utils.db_auth.get_user_assessments", new_callable=AsyncMock, return_value=None), \
             patch.object(service, "_build_skill_plan", new_callable=AsyncMock, return_value=None), \
             patch.object(service, "_build_transferable_industries", new_callable=AsyncMock, return_value=None):
            await service.generate_persona_summary(
                profile_data=profile,
                user_id=None,
            )

        assert len(captured_prompt) == 1
        assert "Jane Doe" not in captured_prompt[0]
        assert "Do not include the person's name" in captured_prompt[0]


# ═══════════════════════════════════════════════════════════════════════════════
# 16. Response shape validation — no old fields
# ═══════════════════════════════════════════════════════════════════════════════

class TestResponseShapeInvariant:
    """Verify PersonaSummaryResponse has NO old portfolio fields."""

    def test_no_old_fields_in_model(self):
        """PersonaSummaryResponse model fields contain no legacy artifacts."""
        fields = set(PersonaSummaryResponse.model_fields.keys())
        old_fields = {"template", "sections", "field_order", "confidence", "professional_summary"}
        assert fields.isdisjoint(old_fields), f"Found old fields: {fields & old_fields}"

    def test_response_serialization_clean(self):
        """Serialized response has exact expected keys, nothing else."""
        response = PersonaSummaryResponse(
            persona=PersonaBlock(headline="Test", pitch="Test pitch", ai_verified=False, credibility_score=None),
            interview_profile=None,
            interview_profile_hints=None,
            skill_plan=None,
            transferable_industries=None,
            market_view=None,
            metadata=PersonaMetadata(has_assessment=False, profile_completion=0.0, llm_calls=1, generation_time_ms=100),
        )
        data = response.dict()
        top_keys = set(data.keys())
        expected = {"persona", "interview_profile", "interview_profile_hints", "skill_plan", "transferable_industries", "market_view", "metadata"}
        assert top_keys == expected
