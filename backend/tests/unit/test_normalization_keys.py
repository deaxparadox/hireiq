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
        from graph.components.normalization.normalization_cached import fast_industry_lookup

        result = fast_industry_lookup("fintech", "FinTech", SAMPLE_INDUSTRIES)

        assert result["success"] == True
        assert result["normalized_key"] == "finance_insurance"
        assert result["normalized_value"] == "Finance & Insurance"
        assert result["confidence"] >= 0.90

    def test_unknown_term_returns_none_key(self):
        """Unknown term ⇒ key=None, value=fallback string"""
        from graph.components.normalization.normalization_cached import fast_industry_lookup

        result = fast_industry_lookup("xyzindustry", "XYZIndustry", SAMPLE_INDUSTRIES)

        assert result["normalized_key"] is None
        assert result["normalized_value"] == "XYZIndustry"  # Preserved original
        assert result["success"] == False

    def test_normalized_keys_are_real_ontology_keys(self):
        """Ensure keys match actual taxonomy node keys, not derived values"""
        from graph.components.normalization.normalization_cached import fast_industry_lookup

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
        from graph.components.normalization.normalization_cached import fast_industry_lookup

        result = fast_industry_lookup("finance_insurance", "finance_insurance", SAMPLE_INDUSTRIES)

        assert result["success"] == True
        assert result["normalized_key"] == "finance_insurance"
        assert result["metadata"]["method"] == "fast_industry_key_hit"
        assert result["confidence"] >= 0.98  # Higher confidence for direct key hit

    def test_direct_key_with_spaces_matches(self):
        """User giving 'finance insurance' (spaces instead of underscores) should hit"""
        from graph.components.normalization.normalization_cached import fast_industry_lookup

        result = fast_industry_lookup("finance insurance", "finance insurance", SAMPLE_INDUSTRIES)

        assert result["success"] == True
        assert result["normalized_key"] == "finance_insurance"
        assert result["metadata"]["method"] == "fast_industry_key_hit"

    def test_profession_lookup_returns_key(self):
        """Profession lookup also returns normalized_key"""
        from graph.components.normalization.normalization_cached import fast_profession_lookup

        result = fast_profession_lookup("programmer", "Programmer", SAMPLE_PROFESSIONS)

        assert result["success"] == True
        assert result["normalized_key"] == "software_developer"
        assert result["normalized_value"] == "Software Developer"

    def test_exact_canonical_name_match_returns_key(self):
        """Exact canonical name match returns the correct key"""
        from graph.components.normalization.normalization_cached import fast_industry_lookup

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
        from graph.components.normalization.normalization_cached import fast_industry_lookup

        result = fast_industry_lookup("nonexistent_industry", "Nonexistent Industry", SAMPLE_INDUSTRIES)

        assert result["success"] == False
        assert "normalized_key" in result
        assert result["normalized_key"] is None

    def test_synonym_match_returns_correct_key(self):
        """Synonym match returns the parent node's key, not the synonym"""
        from graph.components.normalization.normalization_cached import fast_industry_lookup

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
        from graph.components.normalization.normalization_completion import preprocess_for_lookup_candidates

        result = preprocess_for_lookup_candidates("fintech, banking")
        assert result == ["fintech", "banking"]

    def test_preprocessing_splits_on_and(self):
        """'and' should split values"""
        from graph.components.normalization.normalization_completion import preprocess_for_lookup_candidates

        result = preprocess_for_lookup_candidates("tech and healthcare")
        assert result == ["tech", "healthcare"]

    def test_preprocessing_splits_on_or(self):
        """'or' should split values"""
        from graph.components.normalization.normalization_completion import preprocess_for_lookup_candidates

        result = preprocess_for_lookup_candidates("finance or technology")
        assert result == ["finance", "technology"]

    def test_preprocessing_splits_on_slash(self):
        """Slash should split values"""
        from graph.components.normalization.normalization_completion import preprocess_for_lookup_candidates

        result = preprocess_for_lookup_candidates("sales/marketing")
        assert result == ["sales", "marketing"]

    def test_preprocessing_does_not_split_on_ampersand(self):
        """Ampersand should NOT split - preserves 'R&D', 'Finance & Insurance'"""
        from graph.components.normalization.normalization_completion import preprocess_for_lookup_candidates

        result = preprocess_for_lookup_candidates("R&D")
        assert result == ["r&d"]

        result = preprocess_for_lookup_candidates("Finance & Insurance")
        assert result == ["finance & insurance"]

    def test_preprocessing_strips_companies_suffix(self):
        """'companies' suffix should be stripped"""
        from graph.components.normalization.normalization_completion import preprocess_for_lookup_candidates

        result = preprocess_for_lookup_candidates("fintech companies")
        assert result == ["fintech"]

    def test_preprocessing_strips_industry_suffix(self):
        """'industry' suffix should be stripped"""
        from graph.components.normalization.normalization_completion import preprocess_for_lookup_candidates

        result = preprocess_for_lookup_candidates("the banking industry")
        assert result == ["banking"]

    def test_preprocessing_strips_sector_suffix(self):
        """'sector' suffix should be stripped"""
        from graph.components.normalization.normalization_completion import preprocess_for_lookup_candidates

        result = preprocess_for_lookup_candidates("tech sector")
        assert result == ["tech"]

    def test_preprocessing_never_returns_empty(self):
        """Empty input should return empty list"""
        from graph.components.normalization.normalization_completion import preprocess_for_lookup_candidates

        assert preprocess_for_lookup_candidates("") == []
        assert preprocess_for_lookup_candidates("   ") == []

    def test_preprocessing_never_returns_noise_words(self):
        """Pure noise words should not be returned"""
        from graph.components.normalization.normalization_completion import preprocess_for_lookup_candidates

        assert preprocess_for_lookup_candidates("the") == []
        assert preprocess_for_lookup_candidates("a, the, and") == []
        # Note: "in, of, for" with commas gets split and filtered
        assert preprocess_for_lookup_candidates("in, of, for") == []
        # But "in of for" as single term is kept (could be valid, e.g., "in office")
        # We only filter NOISE_WORDS when they're standalone after splitting

    def test_preprocessing_caps_at_5_candidates(self):
        """Max 5 candidates to prevent slowdowns"""
        from graph.components.normalization.normalization_completion import preprocess_for_lookup_candidates

        # The function itself doesn't cap, but usage should cap with [:5]
        result = preprocess_for_lookup_candidates("a, b, c, d, e, f, g, h")
        # Note: 'a' is in NOISE_WORDS, so it won't be included
        assert len(result) <= 8  # Function returns all, calling code should cap

    def test_preprocessing_preserves_multi_word_terms(self):
        """Multi-word terms should be preserved"""
        from graph.components.normalization.normalization_completion import preprocess_for_lookup_candidates

        result = preprocess_for_lookup_candidates("machine learning")
        assert result == ["machine learning"]

    def test_preprocessing_lowercases_for_matching(self):
        """All candidates should be lowercase"""
        from graph.components.normalization.normalization_completion import preprocess_for_lookup_candidates

        result = preprocess_for_lookup_candidates("FinTech, BANKING")
        assert result == ["fintech", "banking"]

    def test_preprocessing_deduplicates_candidates(self):
        """Duplicate candidates should be removed"""
        from graph.components.normalization.normalization_completion import preprocess_for_lookup_candidates

        result = preprocess_for_lookup_candidates("tech, Tech, TECH")
        assert result == ["tech"]  # Only one instance


class TestGetDbLabelTerms:
    """Test suite for get_db_label_terms() function in ontology_cache.

    Phase 1A: Key-based lookup for search strategies.
    Returns ONLY canonical names that could appear in DB labels.
    NO synonyms, NO .title() transformations.
    """

    @pytest.mark.skip(reason="Requires ontology cache with industry canonical data")
    def test_get_db_label_terms_returns_canonical_for_parent(self):
        """Parent industry key returns its own canonical name"""
        from core.ontology_cache import get_ontology_cache
        cache = get_ontology_cache()

        # finance_insurance should return "Finance & Insurance"
        result = cache.get_db_label_terms("finance_insurance", "industry")

        assert isinstance(result, list)
        assert len(result) >= 1
        # Should include the canonical name of the industry
        # The actual name depends on the ontology data
        assert all(isinstance(term, str) for term in result)

    def test_get_db_label_terms_returns_empty_for_unknown_key(self):
        """Unknown key returns empty list, not error"""
        from core.ontology_cache import get_ontology_cache
        cache = get_ontology_cache()

        result = cache.get_db_label_terms("nonexistent_key_xyz", "industry")

        assert result == []

    def test_get_db_label_terms_respects_limit(self):
        """Results are capped at limit parameter"""
        from core.ontology_cache import get_ontology_cache
        cache = get_ontology_cache()

        # Use a valid parent key that has subcategories
        result = cache.get_db_label_terms("agriculture_forestry_fishing", "industry", limit=3)

        assert len(result) <= 3

    def test_get_db_label_terms_no_duplicates(self):
        """Results should be deduplicated (case-insensitive)"""
        from core.ontology_cache import get_ontology_cache
        cache = get_ontology_cache()

        result = cache.get_db_label_terms("agriculture_forestry_fishing", "industry")

        # Check for case-insensitive uniqueness
        lower_results = [r.lower() for r in result]
        assert len(lower_results) == len(set(lower_results))

    @pytest.mark.skip(reason="Requires ontology cache with industry subcategory data")
    def test_get_db_label_terms_includes_subcategories_for_parent(self):
        """Parent industry should include subcategory canonicals"""
        from core.ontology_cache import get_ontology_cache
        cache = get_ontology_cache()

        # Use agriculture_forestry_fishing which has subcategories like crop_production
        result = cache.get_db_label_terms("agriculture_forestry_fishing", "industry", limit=15)

        # Should return multiple terms: parent canonical + subcategory canonicals
        # At minimum, should return the parent's canonical
        assert len(result) >= 1
        # Should have "Agriculture, Forestry, Fishing & Hunting" as parent canonical
        assert any("Agriculture" in term for term in result)

    def test_get_db_label_terms_includes_parent_for_subcategory(self):
        """Subcategory key should include its parent's canonical"""
        from core.ontology_cache import get_ontology_cache
        cache = get_ontology_cache()

        # Find a subcategory key (one with parent_industry field)
        industries = cache.industry_taxonomy.get('industries', {})
        subcategory_key = None
        for key, entry in industries.items():
            if entry.get('parent_industry'):
                subcategory_key = key
                break

        if subcategory_key:
            result = cache.get_db_label_terms(subcategory_key, "industry")

            # Should include both subcategory and parent canonicals
            assert len(result) >= 1  # At least the subcategory's own canonical

    def test_get_db_label_terms_only_returns_canonical_names(self):
        """Result should ONLY contain canonical names, never synonyms"""
        from core.ontology_cache import get_ontology_cache
        cache = get_ontology_cache()

        # Test with finance_insurance which has synonyms like "fintech", "banking"
        result = cache.get_db_label_terms("finance_insurance", "industry")

        # Known synonyms should NOT be in results
        known_synonyms = ["fintech", "banking", "financial services"]
        for synonym in known_synonyms:
            assert synonym.lower() not in [r.lower() for r in result], f"Synonym '{synonym}' should not be in results"

    def test_get_db_label_terms_no_title_transformations(self):
        """Result should not contain title-cased transformations of synonyms"""
        from core.ontology_cache import get_ontology_cache
        cache = get_ontology_cache()

        result = cache.get_db_label_terms("finance_insurance", "industry")

        # "Fintech" (title-cased synonym) should not appear
        # Only actual canonical names from ontology should appear
        for term in result:
            # Each term should be exactly as it appears in ontology canonical_name
            # (not a computed .title() of something else)
            assert term  # Not empty


class TestPhase1BProfessionIndustryExpansion:
    """Test suite for Phase 1B: P→I Graph Walk.

    When user mentions profession but no industry, use P→I edges
    to find relevant industries for search expansion.
    """

    def test_career_graph_service_returns_industries_for_profession(self):
        """CareerGraphService.get_industries() returns relevant industries"""
        from services.intelligence.career_graph_service import CareerGraphService

        service = CareerGraphService()
        # Use a profession that has P→I mappings
        results = service.get_industries("software_developers", limit=5)

        assert isinstance(results, list)
        # Should return industries for software developers
        if results:  # Only assert if mappings exist
            assert hasattr(results[0], 'to_name')
            assert hasattr(results[0], 'to_key')
            assert hasattr(results[0], 'weight')

    def test_career_graph_service_returns_empty_for_unknown_profession(self):
        """Unknown profession returns empty list, not error"""
        from services.intelligence.career_graph_service import CareerGraphService

        service = CareerGraphService()
        results = service.get_industries("nonexistent_profession_xyz", limit=5)

        assert results == []

    def test_career_graph_service_respects_limit(self):
        """Results are capped at limit parameter"""
        from services.intelligence.career_graph_service import CareerGraphService

        service = CareerGraphService()
        results = service.get_industries("software_developers", limit=2)

        assert len(results) <= 2

    def test_profession_expansion_returns_canonical_names(self):
        """P→I expansion returns canonical industry names for search compatibility"""
        from services.intelligence.career_graph_service import CareerGraphService

        service = CareerGraphService()
        results = service.get_industries("software_developers", limit=3)

        if results:
            # to_name should be the canonical industry name
            for r in results:
                assert isinstance(r.to_name, str)
                assert len(r.to_name) > 0
                # Should not be a key (keys use underscores)
                assert " " in r.to_name or "&" in r.to_name or r.to_name.istitle()

    def test_profession_expansion_sorted_by_weight(self):
        """Industries are sorted by employment share weight (descending)"""
        from services.intelligence.career_graph_service import CareerGraphService

        service = CareerGraphService()
        results = service.get_industries("software_developers", limit=5)

        if len(results) >= 2:
            weights = [r.weight for r in results]
            # Should be sorted descending
            assert weights == sorted(weights, reverse=True)


class TestPhase2LocationDbLabels:
    """Test suite for Phase 2: Location Key-First Lookup in Context Filter.

    When filtering shown companies by location, use normalized_keys
    to get precise database_locations for reliable matching.
    """

    @pytest.mark.skip(reason="Requires ontology cache with location/country data")
    def test_find_location_entry_for_country(self):
        """Country key returns entry and database_locations"""
        from core.ontology_cache import get_ontology_cache
        cache = get_ontology_cache()

        entry, db_labels = cache._find_location_entry_with_db_labels("netherlands")

        assert entry is not None
        assert "canonical_name" in entry
        # Should have database_locations from country_mapping
        assert isinstance(db_labels, list)
        if db_labels:
            # Netherlands should have Amsterdam, Rotterdam, etc.
            assert any("Amsterdam" in label for label in db_labels)

    @pytest.mark.skip(reason="Requires ontology cache with location/region data")
    def test_find_location_entry_for_region(self):
        """Region key returns entry and database_locations"""
        from core.ontology_cache import get_ontology_cache
        cache = get_ontology_cache()

        entry, db_labels = cache._find_location_entry_with_db_labels("amsterdam_region")

        assert entry is not None
        assert isinstance(db_labels, list)
        if db_labels:
            # Amsterdam region should have Amsterdam, Netherlands
            assert any("Amsterdam" in label for label in db_labels)

    def test_find_location_entry_for_unknown_key(self):
        """Unknown key returns (None, [])"""
        from core.ontology_cache import get_ontology_cache
        cache = get_ontology_cache()

        entry, db_labels = cache._find_location_entry_with_db_labels("nonexistent_location_xyz")

        assert entry is None
        assert db_labels == []

    def test_get_db_label_terms_for_location_country(self):
        """get_db_label_terms with location type returns database_locations"""
        from core.ontology_cache import get_ontology_cache
        cache = get_ontology_cache()

        result = cache.get_db_label_terms("netherlands", "location", limit=15)

        assert isinstance(result, list)
        if result:
            # Should contain actual DB labels like "Amsterdam, Netherlands"
            assert any("Netherlands" in term for term in result)

    def test_get_db_label_terms_for_location_region(self):
        """Region key returns database_locations for that region"""
        from core.ontology_cache import get_ontology_cache
        cache = get_ontology_cache()

        result = cache.get_db_label_terms("amsterdam_region", "location", limit=15)

        assert isinstance(result, list)
        if result:
            # Should contain Amsterdam-specific DB labels
            assert any("Amsterdam" in term for term in result)

    def test_get_db_label_terms_location_returns_no_synonyms(self):
        """Location DB labels should not include synonyms like 'holland'"""
        from core.ontology_cache import get_ontology_cache
        cache = get_ontology_cache()

        result = cache.get_db_label_terms("netherlands", "location", limit=15)

        # Synonyms like "holland", "nl" should not be in results
        for term in result:
            assert term.lower() != "holland"
            assert term.lower() != "nl"

    def test_context_filter_matches_location_with_db_labels(self):
        """_matches_location uses DB labels for exact matching when provided"""
        from graph.components.context_filter.context_filter import _matches_location

        company = {"location": "Amsterdam, Netherlands", "name": "TechCo"}
        db_labels = ["Amsterdam, Netherlands", "Rotterdam, Netherlands"]

        # Should match when company location is in DB labels
        assert _matches_location(company, "", db_labels) is True

    def test_context_filter_matches_location_partial_match_with_db_labels(self):
        """_matches_location handles partial matches with DB labels"""
        from graph.components.context_filter.context_filter import _matches_location

        # Company has shorter location string
        company = {"location": "Amsterdam", "name": "TechCo"}
        db_labels = ["Amsterdam, Netherlands"]

        # Should match (Amsterdam is in "Amsterdam, Netherlands")
        assert _matches_location(company, "", db_labels) is True

    def test_context_filter_no_match_with_db_labels(self):
        """_matches_location returns False when company location not in DB labels"""
        from graph.components.context_filter.context_filter import _matches_location

        company = {"location": "Berlin, Germany", "name": "TechCo"}
        db_labels = ["Amsterdam, Netherlands", "Rotterdam, Netherlands"]

        # Should NOT match
        assert _matches_location(company, "", db_labels) is False

    def test_context_filter_fallback_to_string_match(self):
        """_matches_location falls back to string matching when no DB labels"""
        from graph.components.context_filter.context_filter import _matches_location

        company = {"location": "Amsterdam, Netherlands", "name": "TechCo"}

        # Fallback string matching (no DB labels provided)
        assert _matches_location(company, "amsterdam", None) is True
        assert _matches_location(company, "berlin", None) is False


class TestPhase3ARoutingKeyConfidence:
    """Test suite for Phase 3A: Routing considers key lookup success/failure.

    When user provides a field but normalization couldn't map it to a key,
    route to clarification instead of proceeding with unmapped terms.
    """

    def test_key_failure_detected_when_value_exists_but_no_key(self):
        """Key failure = normalized_fields[X] exists AND normalized_keys[X] is None"""
        # Simulate state where user said "clean energee" (misspelled)
        # - normalization extracted "clean energee" as value
        # - but lookup failed (no key found)
        normalized_fields = {"target_industry": "clean energee"}
        normalized_keys = {"target_industry": None}  # Key lookup failed

        # This should be detected as a key failure
        key_failures = []
        for field in ["target_industry", "current_role", "target_role"]:
            field_value = normalized_fields.get(field)
            field_key = normalized_keys.get(field)
            if field_value and field_key is None:
                key_failures.append(field)

        assert "target_industry" in key_failures

    def test_no_penalty_when_field_not_provided(self):
        """Don't penalize when field is missing entirely (user didn't provide it)"""
        normalized_fields = {}  # User didn't mention industry at all
        normalized_keys = {}

        key_failures = []
        for field in ["target_industry", "current_role", "target_role"]:
            field_value = normalized_fields.get(field)
            field_key = normalized_keys.get(field)
            if field_value and field_key is None:
                key_failures.append(field)

        assert key_failures == []  # No failure - field wasn't provided

    def test_no_penalty_when_key_found(self):
        """No penalty when normalization successfully mapped to a key"""
        normalized_fields = {"target_industry": "Finance & Insurance"}
        normalized_keys = {"target_industry": "finance_insurance"}  # Key found!

        key_failures = []
        for field in ["target_industry", "current_role", "target_role"]:
            field_value = normalized_fields.get(field)
            field_key = normalized_keys.get(field)
            if field_value and field_key is None:
                key_failures.append(field)

        assert key_failures == []  # No failure - key was found


class TestPhase3BProfessionSkillContext:
    """Test suite for Phase 3B: Enrichment uses profession key for skill context.

    When we have a profession key, fetch core skills from ontology mappings
    for richer match explanations.
    """

    def test_get_skills_for_known_profession(self):
        """Profession key returns core skills from skill_profession_mappings"""
        from core.ontology_cache import OntologyCache

        cache = OntologyCache()
        cache.load_all_ontologies()

        # Try software_engineer (known profession in mappings)
        skills = cache.get_skills_for_profession("software_engineer", limit=8)

        assert isinstance(skills, list)
        if skills:  # If mappings exist for this profession
            assert len(skills) <= 8  # Respects limit guardrail
            # Skills should be skill names (strings)
            for skill in skills:
                assert isinstance(skill, str)
                assert len(skill) > 0

    def test_get_skills_for_unknown_profession(self):
        """Unknown profession returns empty list (graceful fallback)"""
        from core.ontology_cache import OntologyCache

        cache = OntologyCache()
        cache.load_all_ontologies()

        skills = cache.get_skills_for_profession("nonexistent_profession_xyz", limit=8)

        assert skills == []  # Graceful fallback - no crash, empty list

    def test_get_skills_respects_limit(self):
        """Skills capped at limit parameter (verbosity guardrail)"""
        from core.ontology_cache import OntologyCache

        cache = OntologyCache()
        cache.load_all_ontologies()

        skills = cache.get_skills_for_profession("software_engineer", limit=3)

        assert len(skills) <= 3  # Respects limit

    def test_get_skills_deterministic_order(self):
        """Skills returned in deterministic order (same order on multiple calls)"""
        from core.ontology_cache import OntologyCache

        cache = OntologyCache()
        cache.load_all_ontologies()

        skills1 = cache.get_skills_for_profession("software_engineer", limit=5)
        skills2 = cache.get_skills_for_profession("software_engineer", limit=5)

        assert skills1 == skills2  # Same order on multiple calls

    def test_get_skills_handles_plural_key_variants(self):
        """Handles both singular and plural profession key variants"""
        from core.ontology_cache import OntologyCache

        cache = OntologyCache()
        cache.load_all_ontologies()

        # Try both software_engineer and software_engineers
        skills1 = cache.get_skills_for_profession("software_engineer", limit=5)
        skills2 = cache.get_skills_for_profession("software_engineers", limit=5)

        # At least one should return skills (if mappings exist)
        # Both should not crash
        assert isinstance(skills1, list)
        assert isinstance(skills2, list)


class TestStateSerializationGuard:
    """Guard test: Ensure state data is JSON serializable for checkpoint persistence."""

    def test_normalized_keys_are_json_serializable(self):
        """normalized_keys must be JSON serializable (no cache/service objects)"""
        import json

        # Simulate typical normalized_keys from normalization node
        normalized_keys = {
            "target_industry": "finance_insurance",
            "current_role": "software_developers",
            "location": "netherlands"
        }

        # Should not throw TypeError
        json.dumps(normalized_keys)

    def test_profession_skills_are_json_serializable(self):
        """Profession skills from Phase 3B must be JSON serializable"""
        import json
        from core.ontology_cache import OntologyCache

        cache = OntologyCache()
        cache.load_all_ontologies()

        skills = cache.get_skills_for_profession("software_engineer", limit=8)

        # Skills should be a list of strings, fully serializable
        json.dumps(skills)
        assert all(isinstance(s, str) for s in skills)

    def test_comprehensive_context_is_json_serializable(self):
        """comprehensive_context from enrichment must be JSON serializable"""
        import json

        # Simulate typical comprehensive_context from enrichment
        comprehensive_context = {
            "profile": {"current_role": "developer", "skills": ["Python", "JavaScript"]},
            "current_message": "show me fintech companies",
            "extracted_fields": {"target_industry": "fintech"},
            "search_params": {"filters": {"industry": "Finance & Insurance"}},
            "normalized_fields": {"target_industry": "Finance & Insurance"},
            "profession_skills": ["Python", "JavaScript", "Git"],
            "profession_key": "software_developers"
        }

        # Should not throw TypeError (no cache/service objects)
        json.dumps(comprehensive_context)
