# tests/integration/test_ontology_keyword_fallback.py
"""
Acceptance Tests for Ontology-Driven Keyword Fallback

PROBLEM SOLVED:
When searching "AI companies in London":
1. Normalizes to industry_key = 'artificial_intelligence'
2. DB has 0 companies with that key
3. Without fallback → falls to LLM → All Tier C companies

SOLUTION:
When key-based search returns 0 results:
1. DROP the industry_key hard filter
2. KEEP location scope
3. Search for ontology terms (synonyms + keywords) in text fields

This test verifies the ontology fallback mechanism works correctly.
"""

import pytest
import os
import sys

# Add backend to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '../..'))

from dotenv import load_dotenv
load_dotenv()


class TestOntologyFallbackHelpers:
    """Test the ontology fallback helper functions."""

    def test_get_ontology_fallback_terms_for_ai(self):
        """Verify ontology fallback returns terms for artificial_intelligence."""
        from graph.nodes.search.legacy import get_ontology_fallback_terms

        terms = get_ontology_fallback_terms("artificial_intelligence")

        assert terms is not None, "Should return terms list"
        assert len(terms) > 0, "Should have at least one term"

        # Should include common AI terms from ontology
        terms_lower = [t.lower() for t in terms]
        assert any("ai" in t for t in terms_lower), "Should include 'AI' term"

    def test_get_ontology_fallback_terms_empty_for_invalid_key(self):
        """Verify empty result for invalid key."""
        from graph.nodes.search.legacy import get_ontology_fallback_terms

        terms = get_ontology_fallback_terms("nonexistent_industry_xyz")

        assert terms == [], "Should return empty list for invalid key"

    def test_get_ontology_fallback_terms_handles_none(self):
        """Verify handles None gracefully."""
        from graph.nodes.search.legacy import get_ontology_fallback_terms

        terms = get_ontology_fallback_terms(None)
        assert terms == [], "Should return empty list for None"

        terms = get_ontology_fallback_terms("")
        assert terms == [], "Should return empty list for empty string"

    def test_build_text_fallback_conditions(self):
        """Verify text fallback conditions are built correctly."""
        from graph.nodes.search.legacy import _build_text_fallback_conditions

        terms = ["AI", "machine learning"]
        conditions = _build_text_fallback_conditions(terms, "test-thread")

        assert len(conditions) > 0, "Should generate conditions"

        # Should have conditions for industries, description, name
        condition_str = ",".join(conditions)
        assert "industries.cs" in condition_str, "Should search in industries"
        assert "description.ilike" in condition_str, "Should search in description"
        assert "name.ilike" in condition_str, "Should search in name"

    def test_escape_supabase_term(self):
        """Verify special characters are escaped."""
        from graph.nodes.search.legacy import _escape_supabase_term

        # Normal term
        assert _escape_supabase_term("AI") == "AI"

        # Term with comma
        assert _escape_supabase_term("AI, ML") == "AI\\, ML"

        # Term with parentheses
        assert _escape_supabase_term("AI (artificial)") == "AI \\(artificial\\)"


class TestTaxonomyCrosswalk:
    """Test the taxonomy crosswalk module."""

    def test_get_db_key_aliases_for_ai(self):
        """Verify DB key aliases for artificial_intelligence."""
        from graph.nodes.search.taxonomy_crosswalk import get_db_key_aliases

        aliases = get_db_key_aliases("artificial_intelligence")

        assert aliases is not None, "Should return aliases list"
        assert len(aliases) > 0, "Should have at least one alias"
        assert "computer_systems" in aliases, "Should include computer_systems as alias"

    def test_get_db_key_aliases_empty_for_unknown(self):
        """Verify empty result for unknown key."""
        from graph.nodes.search.taxonomy_crosswalk import get_db_key_aliases

        aliases = get_db_key_aliases("unknown_industry_xyz")
        assert aliases == [], "Should return empty list for unknown key"

    def test_get_all_db_keys_for_industry(self):
        """Verify combined primary + alias keys."""
        from graph.nodes.search.taxonomy_crosswalk import get_all_db_keys_for_industry

        keys = get_all_db_keys_for_industry("artificial_intelligence")

        assert keys is not None, "Should return keys list"
        assert keys[0] == "artificial_intelligence", "Primary key should be first"
        assert len(keys) > 1, "Should include aliases"

    def test_get_all_db_keys_deduplicates(self):
        """Verify keys are deduplicated."""
        from graph.nodes.search.taxonomy_crosswalk import get_all_db_keys_for_industry

        keys = get_all_db_keys_for_industry("machine_learning")

        # Should not have duplicates
        assert len(keys) == len(set(keys)), "Keys should be unique"


class TestOntologyFallbackIntegration:
    """Integration tests for ontology fallback with real DB queries."""

    @pytest.fixture
    def supabase_client(self):
        """Get Supabase client for testing."""
        from supabase import create_client
        url = os.getenv("SUPABASE_URL")
        key = os.getenv("SUPABASE_SERVICE_ROLE_KEY") or os.getenv("SUPABASE_ANON_KEY")
        if not url or not key:
            pytest.skip("Supabase credentials not available")
        return create_client(url, key)

    def test_fallback_query_structure(self, supabase_client):
        """Test that fallback query structure is valid."""
        from graph.nodes.search.legacy import (
            get_ontology_fallback_terms,
            _build_text_fallback_conditions
        )

        # Get ontology terms for AI
        terms = get_ontology_fallback_terms("artificial_intelligence")
        assert len(terms) > 0, "Should have fallback terms"

        # Build conditions
        conditions = _build_text_fallback_conditions(terms, "test-thread")
        assert len(conditions) > 0, "Should have conditions"

        # Build query (don't execute, just validate structure)
        try:
            combined = ",".join(conditions)
            query = supabase_client.table("companies").select("id, name").or_(combined).limit(1)
            # If we got here, query structure is valid
            assert True
        except Exception as e:
            pytest.fail(f"Query structure invalid: {e}")

    def test_fallback_does_not_include_industry_key(self):
        """
        CRITICAL: Verify fallback query does NOT retain industry_key filter.

        This is the key architectural requirement - when falling back,
        we DROP the industry_key filter and search via text only.
        """
        from graph.nodes.search.legacy import _build_text_fallback_conditions

        terms = ["AI", "machine learning"]
        conditions = _build_text_fallback_conditions(terms, "test-thread")

        # Conditions should only be text-based, not key-based
        for cond in conditions:
            assert "industry_key" not in cond, \
                f"Fallback should NOT include industry_key: {cond}"
            assert ".eq." not in cond or "location" in cond.lower(), \
                f"Fallback should not have .eq. except for location: {cond}"


class TestOntologyTermsQuality:
    """Test that ontology provides quality terms for common searches."""

    @pytest.mark.parametrize("industry_key,expected_terms", [
        ("artificial_intelligence", ["AI", "machine learning"]),
        ("fintech", ["fintech", "financial"]),  # ontology uses "financial technology"
        ("biotech", ["biotech", "biotechnology"]),
    ])
    def test_expected_terms_present(self, industry_key, expected_terms):
        """Verify expected terms are in ontology fallback."""
        from graph.nodes.search.legacy import get_ontology_fallback_terms

        terms = get_ontology_fallback_terms(industry_key)
        terms_lower = [t.lower() for t in terms]

        for expected in expected_terms:
            assert any(expected.lower() in t for t in terms_lower), \
                f"Expected '{expected}' in terms for {industry_key}, got: {terms}"

    def test_terms_capped_at_max(self):
        """Verify terms are capped to prevent query explosion."""
        from graph.nodes.search.legacy import get_ontology_fallback_terms, MAX_FALLBACK_TERMS

        terms = get_ontology_fallback_terms("artificial_intelligence")

        assert len(terms) <= MAX_FALLBACK_TERMS, \
            f"Terms should be capped at {MAX_FALLBACK_TERMS}, got {len(terms)}"
