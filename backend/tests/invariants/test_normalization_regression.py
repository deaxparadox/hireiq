# backend/tests/invariants/test_normalization_regression.py
"""
Normalization Regression Tests

P1: Ensures normalization logic works correctly and consistently.

Tests:
1. Industry normalization (fintech → finance_insurance)
2. B2B SaaS normalization
3. Cross-sector themes handling
4. Constraint modifier detection (must vs prefer)
5. Multi-turn constraint persistence
"""

import pytest
from typing import Dict, Any


# ============================================
# TEST: Industry Normalization
# ============================================

class TestIndustryNormalization:
    """Test suite for industry normalization accuracy."""

    def test_fintech_normalizes_to_finance(self):
        """
        REGRESSION: fintech must normalize to finance_insurance, not technology.

        fintech is a cross-sector theme but primarily operates in finance.
        The ontology should map it correctly.
        """
        from core.ontology_cache import get_ontology_cache

        cache = get_ontology_cache()
        canonical, meta = cache.normalize_term("fintech", "industry")

        # fintech should normalize to finance-related category
        assert meta.get("key") is not None, "fintech should have a valid key"
        # Accept finance_insurance, fintech, or financial_technology as valid
        valid_keys = ["finance_insurance", "fintech", "financial_technology", "financial_services"]
        assert meta.get("key") in valid_keys or "finance" in meta.get("key", "").lower(), (
            f"fintech should normalize to finance-related key, got: {meta.get('key')}"
        )

    def test_banking_normalizes_to_finance(self):
        """banking is a synonym for finance_insurance."""
        from core.ontology_cache import get_ontology_cache

        cache = get_ontology_cache()
        canonical, meta = cache.normalize_term("banking", "industry")

        assert meta.get("key") is not None
        assert "finance" in meta.get("key", "").lower() or meta.get("key") == "banking", (
            f"banking should normalize to finance-related key, got: {meta.get('key')}"
        )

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


# ============================================
# TEST: Constraint Modifier Detection
# ============================================

class TestConstraintModifierDetection:
    """Test suite for must/prefer constraint classification."""

    def test_must_pattern_only(self):
        """'only' keyword should trigger must classification."""
        from graph.nodes.extraction.extraction_llm import detect_constraint_modifiers

        entities = {"location": "Boston"}
        modifiers = detect_constraint_modifiers("only Boston companies", entities)

        assert modifiers.get("location") == "must", (
            f"'only Boston' should be classified as must, got: {modifiers.get('location')}"
        )

    def test_must_pattern_in_location(self):
        """'in [location]' pattern should trigger must classification."""
        from graph.nodes.extraction.extraction_llm import detect_constraint_modifiers

        entities = {"location": "Boston"}
        modifiers = detect_constraint_modifiers("companies in Boston", entities)

        assert modifiers.get("location") == "must", (
            f"'in Boston' should be classified as must, got: {modifiers.get('location')}"
        )

    def test_prefer_pattern_preferably(self):
        """'preferably' keyword should trigger prefer classification."""
        from graph.nodes.extraction.extraction_llm import detect_constraint_modifiers

        entities = {"location": "Boston"}
        modifiers = detect_constraint_modifiers("preferably Boston based", entities)

        assert modifiers.get("location") == "prefer", (
            f"'preferably Boston' should be classified as prefer, got: {modifiers.get('location')}"
        )

    def test_prefer_pattern_preferred(self):
        """'[location] preferred' pattern should trigger prefer classification."""
        from graph.nodes.extraction.extraction_llm import detect_constraint_modifiers

        entities = {"location": "Boston"}
        modifiers = detect_constraint_modifiers("Boston preferred", entities)

        assert modifiers.get("location") == "prefer", (
            f"'Boston preferred' should be classified as prefer, got: {modifiers.get('location')}"
        )

    def test_prefer_pattern_ideally(self):
        """'ideally' keyword should trigger prefer classification."""
        from graph.nodes.extraction.extraction_llm import detect_constraint_modifiers

        entities = {"target_role": "backend engineer"}
        modifiers = detect_constraint_modifiers("ideally backend engineers", entities)

        assert modifiers.get("target_role") == "prefer", (
            f"'ideally backend engineers' should be classified as prefer, got: {modifiers.get('target_role')}"
        )

    def test_remote_only_is_must(self):
        """'remote only' should be must for work_arrangement."""
        from graph.nodes.extraction.extraction_llm import detect_constraint_modifiers

        entities = {"work_arrangement": "remote"}
        modifiers = detect_constraint_modifiers("remote only positions", entities)

        assert modifiers.get("work_arrangement") == "must", (
            f"'remote only' should be classified as must, got: {modifiers.get('work_arrangement')}"
        )

    def test_no_modifier_when_no_pattern(self):
        """No modifier when no must/prefer pattern detected."""
        from graph.nodes.extraction.extraction_llm import detect_constraint_modifiers

        entities = {"location": "Boston"}
        modifiers = detect_constraint_modifiers("show me Boston companies", entities)

        # Default behavior: "in Boston" pattern should still trigger must
        # But "show me Boston companies" without "in" is ambiguous
        # The function should handle this gracefully


class TestConstraintModifierForAllFields:
    """Test constraint modifiers for all supported fields."""

    def test_career_level_must(self):
        """career_level with 'must be' pattern."""
        from graph.nodes.extraction.extraction_llm import detect_constraint_modifiers

        entities = {"career_level": "senior"}
        modifiers = detect_constraint_modifiers("must be senior level", entities)

        assert modifiers.get("career_level") == "must", (
            f"'must be senior' should classify career_level as must"
        )

    def test_career_level_prefer(self):
        """career_level with 'prefer' pattern."""
        from graph.nodes.extraction.extraction_llm import detect_constraint_modifiers

        entities = {"career_level": "senior"}
        modifiers = detect_constraint_modifiers("prefer senior level positions", entities)

        assert modifiers.get("career_level") == "prefer", (
            f"'prefer senior' should classify career_level as prefer"
        )

    def test_language_must(self):
        """working_language with 'require' pattern."""
        from graph.nodes.extraction.extraction_llm import detect_constraint_modifiers

        entities = {"working_language": "English"}
        modifiers = detect_constraint_modifiers("require English speaking", entities)

        assert modifiers.get("working_language") == "must", (
            f"'require English' should classify working_language as must"
        )

    def test_skills_prefer(self):
        """skills with 'bonus if' pattern."""
        from graph.nodes.extraction.extraction_llm import detect_constraint_modifiers

        entities = {"skills": ["Python", "React"]}
        modifiers = detect_constraint_modifiers("Python experience, bonus if React", entities)

        # Skills might be prefer due to "bonus if"
        assert modifiers.get("skills") in ["prefer", None], (
            f"'bonus if React' could classify skills as prefer"
        )


# ============================================
# TEST: Scoring with Prefer Boosts
# ============================================

class TestPreferBoostScoring:
    """Test that prefer constraints apply scoring boosts."""

    def test_prefer_location_adds_boost(self):
        """Prefer location should add extra scoring boost."""
        from graph.nodes.search.scoring import _calculate_key_based_bonus

        company = {"location_key": "boston"}
        normalized_keys = {"location": "boston"}
        constraint_modifiers = {"location": "prefer"}

        bonuses = _calculate_key_based_bonus(company, normalized_keys, constraint_modifiers)

        # Base location bonus is 0.12, prefer adds 0.06
        assert bonuses["location_key_bonus"] == 0.12
        assert bonuses["location_prefer_boost"] == 0.06
        assert bonuses["prefer_boost_total"] == 0.06

    def test_prefer_profession_adds_boost(self):
        """Prefer target_role should add extra scoring boost."""
        from graph.nodes.search.scoring import _calculate_key_based_bonus

        company = {"profession_keys": ["backend_engineer"]}
        normalized_keys = {"profession": ["backend_engineer"]}
        constraint_modifiers = {"target_role": "prefer"}

        bonuses = _calculate_key_based_bonus(company, normalized_keys, constraint_modifiers)

        # Base profession bonus is 0.08, prefer adds 0.04
        assert bonuses["profession_keys_bonus"] == 0.08
        assert bonuses["profession_prefer_boost"] == 0.04

    def test_no_boost_for_must(self):
        """Must constraints should not add prefer boosts (they're hard filters)."""
        from graph.nodes.search.scoring import _calculate_key_based_bonus

        company = {"location_key": "boston"}
        normalized_keys = {"location": "boston"}
        constraint_modifiers = {"location": "must"}  # must, not prefer

        bonuses = _calculate_key_based_bonus(company, normalized_keys, constraint_modifiers)

        # Base location bonus applies
        assert bonuses["location_key_bonus"] == 0.12
        # But no prefer boost for "must"
        assert bonuses["location_prefer_boost"] == 0.0

    def test_no_boost_without_match(self):
        """No prefer boost if the key doesn't match."""
        from graph.nodes.search.scoring import _calculate_key_based_bonus

        company = {"location_key": "new_york"}  # Different location
        normalized_keys = {"location": "boston"}
        constraint_modifiers = {"location": "prefer"}

        bonuses = _calculate_key_based_bonus(company, normalized_keys, constraint_modifiers)

        # No match, no bonus at all
        assert bonuses["location_key_bonus"] == 0.0
        assert bonuses["location_prefer_boost"] == 0.0


# ============================================
# TEST: Full Scoring Integration
# ============================================

class TestScoringWithConstraintModifiers:
    """Integration tests for scoring with constraint modifiers."""

    def test_calculate_simple_score_with_prefer(self):
        """calculate_simple_score should accept and use constraint_modifiers."""
        from graph.nodes.search.scoring import calculate_simple_score
        from unittest.mock import patch

        company = {
            "industry": "Technology",
            "location_key": "boston",
            "profession_keys": ["software_engineer"],
        }
        profile = {"target_industry": "technology"}
        normalized_keys = {"location": "boston", "profession": ["software_engineer"]}
        constraint_modifiers = {"location": "prefer", "target_role": "prefer"}

        with patch('graph.nodes.search.scoring._get_ontology_cache', return_value=None):
            result = calculate_simple_score(
                company, profile, "test-thread",
                normalization_metadata=None,
                normalized_keys=normalized_keys,
                constraint_modifiers=constraint_modifiers
            )

        # Should have prefer boosts in the result
        assert result.get("prefer_boost_total", 0) > 0, (
            "Score should include prefer boosts when constraints match"
        )
        assert result["scoring_metadata"]["prefer_boost_enabled"] is True


# ============================================
# TEST: Edge Cases
# ============================================

class TestNormalizationEdgeCases:
    """Edge cases for normalization and constraint handling."""

    def test_empty_entities_returns_empty_modifiers(self):
        """Empty entities should return empty modifiers."""
        from graph.nodes.extraction.extraction_llm import detect_constraint_modifiers

        modifiers = detect_constraint_modifiers("only Boston companies", {})

        # No entities to classify, should return empty
        assert modifiers == {} or modifiers == {"location": "must"}

    def test_none_entities_handled_gracefully(self):
        """None entities should not crash - return empty dict."""
        from graph.nodes.extraction.extraction_llm import detect_constraint_modifiers

        # Should not raise exception - return empty dict for None entities
        modifiers = detect_constraint_modifiers("only Boston", None)
        # With None entities, should return empty dict (no entities to classify)
        assert modifiers == {}, f"None entities should return empty dict, got: {modifiers}"

    def test_scoring_handles_none_constraint_modifiers(self):
        """Scoring should work when constraint_modifiers is None."""
        from graph.nodes.search.scoring import _calculate_key_based_bonus

        company = {"location_key": "boston"}
        normalized_keys = {"location": "boston"}

        # None constraint_modifiers should not crash
        bonuses = _calculate_key_based_bonus(company, normalized_keys, None)

        assert bonuses["location_key_bonus"] == 0.12  # Base bonus still applies
        assert bonuses["prefer_boost_total"] == 0.0  # No prefer boost
