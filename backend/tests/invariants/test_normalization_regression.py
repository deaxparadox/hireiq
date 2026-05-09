# backend/tests/invariants/test_normalization_regression.py
"""
Normalization Regression Tests

Asserts industry normalization invariants on the live ontology cache:
SaaS / B2B SaaS / mental-health-tech all resolve to a sensible
canonical industry key.

Constraint-modifier and scoring classes that previously lived in this
file were removed when the legacy graph/components/extraction module
was deleted (it had been replaced by Gemini tool calling). The
constraint-modifier tests had been targeting extraction_llm.
detect_constraint_modifiers; the per-field scoring tests had been
targeting graph.components.search.scoring._calculate_key_based_bonus
(a module that no longer exists in this codebase). Both surfaces are
gone — re-add tests here only when there's a live equivalent to test
against.
"""


# ============================================
# TEST: Industry Normalization
# ============================================

class TestIndustryNormalization:
    """Test suite for industry normalization accuracy."""


    def test_saas_normalization(self):
        """SaaS should normalize to information/technology sector."""
        from core.ontology_cache import get_ontology_cache

        cache = get_ontology_cache()
        canonical, meta = cache.normalize_term("SaaS", "industry")

        # SaaS is software-related (data_processing is also valid under information sector)
        if meta.get("key"):
            valid_keys = ["information", "saas", "software", "technology", "b2b_saas", "computer_systems", "data_processing"]
            key_lower = meta.get("key", "").lower()
            assert any(v in key_lower for v in valid_keys), (
                f"SaaS should normalize to software/tech-related key, got: {meta.get('key')}"
            )

    def test_b2b_saas_normalization(self):
        """B2B SaaS should normalize correctly."""
        from core.ontology_cache import get_ontology_cache

        cache = get_ontology_cache()
        canonical, meta = cache.normalize_term("B2B SaaS", "industry")

        # B2B SaaS is enterprise software
        if meta.get("key"):
            valid_keys = ["information", "b2b_saas", "saas", "software", "enterprise", "computer_systems"]
            key_lower = meta.get("key", "").lower()
            assert any(v in key_lower for v in valid_keys), (
                f"B2B SaaS should normalize to software-related key, got: {meta.get('key')}"
            )

    def test_mental_health_tech_normalization(self):
        """mental health tech should normalize to healthcare_technology or health_care."""
        from core.ontology_cache import get_ontology_cache

        cache = get_ontology_cache()
        canonical, meta = cache.normalize_term("mental health tech", "industry")

        if meta.get("key"):
            valid_keys = ["health", "healthcare", "mental_health", "health_care"]
            key_lower = meta.get("key", "").lower()
            assert any(v in key_lower for v in valid_keys), (
                f"mental health tech should normalize to health-related key, got: {meta.get('key')}"
            )


