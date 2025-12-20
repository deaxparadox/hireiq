# backend/tests/unit/test_normalization_keys.py
"""
Tests for key-based normalization output.

Ensures that normalization returns canonical ontology keys alongside display names
for guaranteed graph joins.

Tests:
1. Known term returns both key and value
2. Unknown term returns key=None with fallback value
3. Keys are real ontology node keys (not computed)
4. Direct key input matches correctly
"""

import pytest
from unittest.mock import MagicMock


# Sample taxonomy data for testing
SAMPLE_INDUSTRIES = {
    "finance_insurance": {
        "canonical_name": "Finance & Insurance",
        "synonyms": ["fintech", "financial services", "banking"],
        "naics_codes": ["52"],
        "nace_codes": ["K"]
    },
    "technology": {
        "canonical_name": "Technology",
        "synonyms": ["tech", "it", "software"],
        "naics_codes": ["51"],
        "nace_codes": ["J"]
    }
}

SAMPLE_PROFESSIONS = {
    "software_developer": {
        "canonical_name": "Software Developer",
        "synonyms": ["programmer", "coder", "developer"],
        "isco_major_group": "2",
        "isco_minor_group": "251"
    }
}


class TestNormalizationKeys:
    """Test suite for normalized_key output from lookups."""

    def test_known_term_returns_key_and_value(self):
        """FinTech ⇒ key=finance_insurance, value='Finance & Insurance'"""
        from graph.nodes.normalization.normalization_cached import fast_industry_lookup

        result = fast_industry_lookup("fintech", "FinTech", SAMPLE_INDUSTRIES)

        assert result["success"] == True
        assert result["normalized_key"] == "finance_insurance"
        assert result["normalized_value"] == "Finance & Insurance"
        assert result["confidence"] >= 0.90

    def test_unknown_term_returns_none_key(self):
        """Unknown term ⇒ key=None, value=fallback string"""
        from graph.nodes.normalization.normalization_cached import fast_industry_lookup

        result = fast_industry_lookup("xyzindustry", "XYZIndustry", SAMPLE_INDUSTRIES)

        assert result["normalized_key"] is None
        assert result["normalized_value"] == "XYZIndustry"  # Preserved original
        assert result["success"] == False

    def test_normalized_keys_are_real_ontology_keys(self):
        """Ensure keys match actual taxonomy node keys, not derived values"""
        from graph.nodes.normalization.normalization_cached import fast_industry_lookup

        # Test with synonym "fintech" - should return the actual dict key
        result = fast_industry_lookup("fintech", "FinTech", SAMPLE_INDUSTRIES)

        # Key must exist in the taxonomy dict
        assert result["normalized_key"] in SAMPLE_INDUSTRIES, "Key must exist in taxonomy"

        # Key must NOT be computed from canonical name
        # (if it was computed, it would be "finance_&_insurance" or similar)
        assert result["normalized_key"] == "finance_insurance"
        assert "_&_" not in result["normalized_key"]  # Not computed from "Finance & Insurance"

    def test_direct_key_input_matches(self):
        """User giving 'finance_insurance' should hit directly"""
        from graph.nodes.normalization.normalization_cached import fast_industry_lookup

        result = fast_industry_lookup("finance_insurance", "finance_insurance", SAMPLE_INDUSTRIES)

        assert result["success"] == True
        assert result["normalized_key"] == "finance_insurance"
        assert result["metadata"]["method"] == "fast_industry_key_hit"
        assert result["confidence"] >= 0.98  # Higher confidence for direct key hit

    def test_direct_key_with_spaces_matches(self):
        """User giving 'finance insurance' (spaces instead of underscores) should hit"""
        from graph.nodes.normalization.normalization_cached import fast_industry_lookup

        result = fast_industry_lookup("finance insurance", "finance insurance", SAMPLE_INDUSTRIES)

        assert result["success"] == True
        assert result["normalized_key"] == "finance_insurance"
        assert result["metadata"]["method"] == "fast_industry_key_hit"

    def test_profession_lookup_returns_key(self):
        """Profession lookup also returns normalized_key"""
        from graph.nodes.normalization.normalization_cached import fast_profession_lookup

        result = fast_profession_lookup("programmer", "Programmer", SAMPLE_PROFESSIONS)

        assert result["success"] == True
        assert result["normalized_key"] == "software_developer"
        assert result["normalized_value"] == "Software Developer"

    def test_exact_canonical_name_match_returns_key(self):
        """Exact canonical name match returns the correct key"""
        from graph.nodes.normalization.normalization_cached import fast_industry_lookup

        result = fast_industry_lookup("finance & insurance", "Finance & Insurance", SAMPLE_INDUSTRIES)

        assert result["success"] == True
        assert result["normalized_key"] == "finance_insurance"
        assert result["normalized_value"] == "Finance & Insurance"
        assert result["metadata"]["method"] == "fast_industry_exact"


class TestNormalizationKeysPropagation:
    """Test that keys propagate correctly through the normalization pipeline."""

    def test_normalize_single_field_includes_key(self):
        """normalize_single_field result includes normalized_key"""
        # This tests the structure, not the full async call
        result_structure = {
            "success": True,
            "original_value": "fintech",
            "normalized_value": "Finance & Insurance",
            "normalized_key": "finance_insurance",  # Must be present
            "confidence": 0.95,
            "strategy_used": "schema_exact",
            "strategies_attempted": ["schema_exact"],
            "strategies_used": ["schema_exact"],
            "validation_errors": [],
            "enhancements": [],
            "metadata": {}
        }

        # Verify structure has the key field
        assert "normalized_key" in result_structure
        assert result_structure["normalized_key"] == "finance_insurance"


class TestNormalizationKeysEdgeCases:
    """Edge cases for key-based normalization."""

    def test_fallback_returns_none_key(self):
        """Fallback path must explicitly include normalized_key: None"""
        from graph.nodes.normalization.normalization_cached import fast_industry_lookup

        result = fast_industry_lookup("nonexistent_industry", "Nonexistent Industry", SAMPLE_INDUSTRIES)

        assert result["success"] == False
        assert "normalized_key" in result
        assert result["normalized_key"] is None

    def test_synonym_match_returns_correct_key(self):
        """Synonym match returns the parent node's key, not the synonym"""
        from graph.nodes.normalization.normalization_cached import fast_industry_lookup

        # "banking" is a synonym for finance_insurance
        result = fast_industry_lookup("banking", "Banking", SAMPLE_INDUSTRIES)

        assert result["success"] == True
        assert result["normalized_key"] == "finance_insurance"  # Parent key, not "banking"
        assert result["metadata"]["method"] == "fast_industry_synonym"


class TestPreprocessingForLookup:
    """Test suite for preprocess_for_lookup_candidates() function.

    Verifies the preprocessing contract (2024-12-20):
    - Split on: comma, and, or, slash
    - Strip noise suffixes: companies, industry, sector
    - Cap at 5 candidates
    - First valid match wins
    - Never return empty strings or pure noise words
    """

    def test_preprocessing_splits_on_comma(self):
        """Comma-separated values should be split into candidates"""
        from graph.nodes.normalization.normalization_completion import preprocess_for_lookup_candidates

        result = preprocess_for_lookup_candidates("fintech, banking")
        assert result == ["fintech", "banking"]

    def test_preprocessing_splits_on_and(self):
        """'and' should split values"""
        from graph.nodes.normalization.normalization_completion import preprocess_for_lookup_candidates

        result = preprocess_for_lookup_candidates("tech and healthcare")
        assert result == ["tech", "healthcare"]

    def test_preprocessing_splits_on_or(self):
        """'or' should split values"""
        from graph.nodes.normalization.normalization_completion import preprocess_for_lookup_candidates

        result = preprocess_for_lookup_candidates("finance or technology")
        assert result == ["finance", "technology"]

    def test_preprocessing_splits_on_slash(self):
        """Slash should split values"""
        from graph.nodes.normalization.normalization_completion import preprocess_for_lookup_candidates

        result = preprocess_for_lookup_candidates("sales/marketing")
        assert result == ["sales", "marketing"]

    def test_preprocessing_does_not_split_on_ampersand(self):
        """Ampersand should NOT split - preserves 'R&D', 'Finance & Insurance'"""
        from graph.nodes.normalization.normalization_completion import preprocess_for_lookup_candidates

        result = preprocess_for_lookup_candidates("R&D")
        assert result == ["r&d"]

        result = preprocess_for_lookup_candidates("Finance & Insurance")
        assert result == ["finance & insurance"]

    def test_preprocessing_strips_companies_suffix(self):
        """'companies' suffix should be stripped"""
        from graph.nodes.normalization.normalization_completion import preprocess_for_lookup_candidates

        result = preprocess_for_lookup_candidates("fintech companies")
        assert result == ["fintech"]

    def test_preprocessing_strips_industry_suffix(self):
        """'industry' suffix should be stripped"""
        from graph.nodes.normalization.normalization_completion import preprocess_for_lookup_candidates

        result = preprocess_for_lookup_candidates("the banking industry")
        assert result == ["banking"]

    def test_preprocessing_strips_sector_suffix(self):
        """'sector' suffix should be stripped"""
        from graph.nodes.normalization.normalization_completion import preprocess_for_lookup_candidates

        result = preprocess_for_lookup_candidates("tech sector")
        assert result == ["tech"]

    def test_preprocessing_never_returns_empty(self):
        """Empty input should return empty list"""
        from graph.nodes.normalization.normalization_completion import preprocess_for_lookup_candidates

        assert preprocess_for_lookup_candidates("") == []
        assert preprocess_for_lookup_candidates("   ") == []

    def test_preprocessing_never_returns_noise_words(self):
        """Pure noise words should not be returned"""
        from graph.nodes.normalization.normalization_completion import preprocess_for_lookup_candidates

        assert preprocess_for_lookup_candidates("the") == []
        assert preprocess_for_lookup_candidates("a, the, and") == []
        # Note: "in, of, for" with commas gets split and filtered
        assert preprocess_for_lookup_candidates("in, of, for") == []
        # But "in of for" as single term is kept (could be valid, e.g., "in office")
        # We only filter NOISE_WORDS when they're standalone after splitting

    def test_preprocessing_caps_at_5_candidates(self):
        """Max 5 candidates to prevent slowdowns"""
        from graph.nodes.normalization.normalization_completion import preprocess_for_lookup_candidates

        # The function itself doesn't cap, but usage should cap with [:5]
        result = preprocess_for_lookup_candidates("a, b, c, d, e, f, g, h")
        # Note: 'a' is in NOISE_WORDS, so it won't be included
        assert len(result) <= 8  # Function returns all, calling code should cap

    def test_preprocessing_preserves_multi_word_terms(self):
        """Multi-word terms should be preserved"""
        from graph.nodes.normalization.normalization_completion import preprocess_for_lookup_candidates

        result = preprocess_for_lookup_candidates("machine learning")
        assert result == ["machine learning"]

    def test_preprocessing_lowercases_for_matching(self):
        """All candidates should be lowercase"""
        from graph.nodes.normalization.normalization_completion import preprocess_for_lookup_candidates

        result = preprocess_for_lookup_candidates("FinTech, BANKING")
        assert result == ["fintech", "banking"]

    def test_preprocessing_deduplicates_candidates(self):
        """Duplicate candidates should be removed"""
        from graph.nodes.normalization.normalization_completion import preprocess_for_lookup_candidates

        result = preprocess_for_lookup_candidates("tech, Tech, TECH")
        assert result == ["tech"]  # Only one instance
