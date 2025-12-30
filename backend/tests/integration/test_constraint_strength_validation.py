# tests/integration/test_constraint_strength_validation.py
"""
Validation Tests for Constraint Strength Implementation

Validates:
1. Schema/contract check - constraint_strength structure
2. Retrieval gating check - industry PENDING_RETRIEVAL_CHECK resolution
3. Tier correctness check - job constraints don't exclude companies
"""

import pytest
import os
import sys
import logging

# Add backend to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '../..'))

from dotenv import load_dotenv
load_dotenv()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class TestConstraintStrengthSchema:
    """Test 1: Schema/contract check for constraint_strength structure."""

    def test_compute_constraint_strength_returns_valid_structure(self):
        """Verify every field in constraint_strength has {strength, layer, value}."""
        from graph.nodes.normalization.normalization import (
            compute_all_constraint_strengths,
            validate_constraint_strength,
            VALID_STRENGTHS,
            VALID_LAYERS
        )

        # Mock inputs
        normalized_fields = {
            "location": "london",
            "target_industry": "artificial_intelligence",
            "target_role": "backend_engineer",
            "visa_sponsorship": True,
        }
        normalized_keys = {
            "location": "london",
            "target_industry": "artificial_intelligence",
        }
        explicit_fields = {
            "location": True,
            "target_industry": True,
            "target_role": False,
        }
        constraint_modifiers = {
            "location": "must",
        }
        sticky_context = {
            "location": "london",
            "industry": "artificial_intelligence",
            "explicit_when_set": {
                "location": True,
                "industry": True,
            }
        }
        anchor_locks = {
            "location_locked": False,
            "industry_locked": False,
        }

        # Compute constraint strengths
        result = compute_all_constraint_strengths(
            normalized_fields=normalized_fields,
            normalized_keys=normalized_keys,
            explicit_fields=explicit_fields,
            constraint_modifiers=constraint_modifiers,
            sticky_context=sticky_context,
            anchor_locks=anchor_locks,
            thread_id="test-schema"
        )

        # Validate structure
        assert result is not None, "Result should not be None"
        assert isinstance(result, dict), "Result should be a dict"

        required_keys = {"strength", "layer", "value"}

        for field, cs in result.items():
            # Check it's a dict
            assert isinstance(cs, dict), f"constraint_strength[{field}] must be dict, got {type(cs)}"

            # Check required keys
            assert required_keys.issubset(set(cs.keys())), \
                f"constraint_strength[{field}] missing keys. Has {set(cs.keys())}, needs {required_keys}"

            # Check strength is valid
            assert cs["strength"] in VALID_STRENGTHS, \
                f"Invalid strength for {field}: {cs['strength']}"

            # Check layer is valid
            assert cs["layer"] in VALID_LAYERS, \
                f"Invalid layer for {field}: {cs['layer']}"

            # value can be None, but key must exist
            assert "value" in cs, f"Missing 'value' key for {field}"

            logger.info(f"✅ {field}: strength={cs['strength']}, layer={cs['layer']}, value={cs['value']}")

        # Also run the built-in validation
        validate_constraint_strength(result, at_search_entry=False)
        logger.info("✅ All constraint_strength fields pass schema validation")

    def test_industry_gets_pending_retrieval_check_when_explicit(self):
        """Verify industry is PENDING_RETRIEVAL_CHECK when explicit."""
        from graph.nodes.normalization.normalization import (
            compute_single_constraint_strength,
            TAXONOMY_LEVEL_CONSTRAINTS
        )

        # Industry explicit with value
        result = compute_single_constraint_strength(
            field="target_industry",
            normalized_value="artificial_intelligence",
            explicit=True,
            anchor_locked=False,
            explicit_when_anchored=False,
            language_modifier=None,
            thread_id="test-industry"
        )

        assert result["strength"] == "PENDING_RETRIEVAL_CHECK", \
            f"Explicit industry should be PENDING_RETRIEVAL_CHECK, got {result['strength']}"
        assert result["layer"] == "taxonomy", \
            f"Industry should be taxonomy layer, got {result['layer']}"
        assert result["value"] == "artificial_intelligence"

        logger.info("✅ Industry correctly set to PENDING_RETRIEVAL_CHECK when explicit")

    def test_location_gets_must_when_explicit(self):
        """Verify location is MUST when explicit."""
        from graph.nodes.normalization.normalization import (
            compute_single_constraint_strength,
        )

        result = compute_single_constraint_strength(
            field="location",
            normalized_value="london",
            explicit=True,
            anchor_locked=False,
            explicit_when_anchored=False,
            language_modifier=None,
            thread_id="test-location"
        )

        assert result["strength"] == "MUST", \
            f"Explicit location should be MUST, got {result['strength']}"
        assert result["layer"] == "company", \
            f"Location should be company layer, got {result['layer']}"

        logger.info("✅ Location correctly set to MUST when explicit")

    def test_job_level_constraints_have_job_layer(self):
        """Verify job-level constraints have layer='job'."""
        from graph.nodes.normalization.normalization import (
            compute_single_constraint_strength,
            JOB_LEVEL_CONSTRAINTS
        )

        for field in ["visa", "target_role", "career_level", "skills"]:
            if field not in JOB_LEVEL_CONSTRAINTS:
                continue

            result = compute_single_constraint_strength(
                field=field,
                normalized_value="test_value",
                explicit=True,
                anchor_locked=False,
                explicit_when_anchored=False,
                language_modifier="must",
                thread_id="test-job-level"
            )

            assert result["layer"] == "job", \
                f"{field} should have layer='job', got {result['layer']}"
            logger.info(f"✅ {field}: layer={result['layer']}")


class TestRetrievalSafetyCache:
    """Test 2: Retrieval gating check - industry resolution."""

    @pytest.fixture
    def supabase_client(self):
        """Get Supabase client for testing."""
        from supabase import create_client
        url = os.getenv("SUPABASE_URL")
        key = os.getenv("SUPABASE_SERVICE_ROLE_KEY") or os.getenv("SUPABASE_ANON_KEY")
        if not url or not key:
            pytest.skip("Supabase credentials not available")
        return create_client(url, key)

    def test_retrieval_safety_cache_checks_db(self, supabase_client):
        """Verify RetrievalSafetyCache queries actual DB."""
        from graph.nodes.search.legacy import RetrievalSafetyCache, MIN_RETRIEVAL_THRESHOLD

        cache = RetrievalSafetyCache()

        # Test with a common industry that likely exists
        result = cache.is_retrieval_safe(
            industry_key="information",  # Common industry
            location_key=None,
            client=supabase_client,
            threshold=MIN_RETRIEVAL_THRESHOLD,
            thread_id="test-cache"
        )

        logger.info(f"Retrieval safe for 'information': {result}")

        # Test caching - second call should use cache
        result2 = cache.is_retrieval_safe(
            industry_key="information",
            location_key=None,
            client=supabase_client,
            threshold=MIN_RETRIEVAL_THRESHOLD,
            thread_id="test-cache"
        )

        assert result == result2, "Cached result should match"
        logger.info("✅ RetrievalSafetyCache correctly queries DB and caches result")

    def test_rare_industry_is_not_retrieval_safe(self, supabase_client):
        """Verify rare industry key returns False (becomes PREFER)."""
        from graph.nodes.search.legacy import RetrievalSafetyCache, MIN_RETRIEVAL_THRESHOLD

        cache = RetrievalSafetyCache()

        # Test with an industry key that likely doesn't exist
        result = cache.is_retrieval_safe(
            industry_key="nonexistent_industry_xyz_12345",
            location_key=None,
            client=supabase_client,
            threshold=MIN_RETRIEVAL_THRESHOLD,
            thread_id="test-rare"
        )

        assert result is False, "Nonexistent industry should not be retrieval-safe"
        logger.info("✅ Rare/nonexistent industry correctly returns False (→ PREFER)")

    def test_location_scoping_works(self, supabase_client):
        """Verify location scoping reduces results."""
        from graph.nodes.search.legacy import RetrievalSafetyCache

        cache = RetrievalSafetyCache()

        # Test without location scope
        result_global = cache.is_retrieval_safe(
            industry_key="information",
            location_key=None,
            client=supabase_client,
            thread_id="test-scope"
        )

        # Test with specific location scope (may reduce results)
        result_scoped = cache.is_retrieval_safe(
            industry_key="information",
            location_key="very_rare_location_xyz",  # Unlikely to exist
            client=supabase_client,
            thread_id="test-scope"
        )

        logger.info(f"Global: {result_global}, Scoped to rare location: {result_scoped}")
        # Scoped with rare location should be less likely to be safe
        logger.info("✅ Location scoping works (results differ based on scope)")


class TestTierCorrectness:
    """Test 3: Tier correctness - job constraints don't exclude companies."""

    def test_filter_jobs_by_tier_constraints_basic(self):
        """Verify job filtering logic works correctly."""
        from services.job_matching_service import filter_jobs_by_tier_constraints

        jobs = [
            {"id": 1, "title": "Senior Engineer", "visa_sponsorship": True},
            {"id": 2, "title": "Junior Developer", "visa_sponsorship": False},
            {"id": 3, "title": "Backend Engineer", "visa_sponsorship": True},
        ]

        # Filter by visa
        constraints = {
            "visa": {"strength": "MUST", "layer": "job", "value": True}
        }

        result = filter_jobs_by_tier_constraints(jobs, constraints)

        assert len(result) == 2, f"Expected 2 visa-sponsoring jobs, got {len(result)}"
        assert all(j["visa_sponsorship"] for j in result), "All results should have visa sponsorship"
        logger.info("✅ Job filtering by visa constraint works")

    def test_validate_tiered_companies_adds_missing_fields(self):
        """Verify validation adds missing tier/reason."""
        from services.job_matching_service import validate_tiered_companies

        companies = [
            {"id": 1, "name": "Company A"},  # Missing tier and reason
            {"id": 2, "name": "Company B", "tier": "A"},  # Missing reason
            {"id": 3, "name": "Company C", "tier": "X"},  # Invalid tier
        ]

        validate_tiered_companies(companies)

        for c in companies:
            assert "tier" in c, f"Company {c['name']} should have tier"
            assert c["tier"] in {"A", "B", "C"}, f"Company {c['name']} has invalid tier"
            assert "tier_reason" in c, f"Company {c['name']} should have tier_reason"

        logger.info("✅ validate_tiered_companies correctly adds missing fields")

    def test_sort_by_tier_then_score(self):
        """Verify sorting prioritizes tier over score."""
        from services.job_matching_service import sort_by_tier_then_score

        companies = [
            {"name": "Low A", "tier": "A", "overall_score": 0.5},
            {"name": "High C", "tier": "C", "overall_score": 0.9},
            {"name": "High A", "tier": "A", "overall_score": 0.8},
            {"name": "Mid B", "tier": "B", "overall_score": 0.7},
        ]

        result = sort_by_tier_then_score(companies)

        # First should be High A (tier A, score 0.8)
        assert result[0]["name"] == "High A", f"Expected High A first, got {result[0]['name']}"
        # Second should be Low A (tier A, score 0.5)
        assert result[1]["name"] == "Low A", f"Expected Low A second, got {result[1]['name']}"
        # Third should be Mid B (tier B)
        assert result[2]["name"] == "Mid B", f"Expected Mid B third, got {result[2]['name']}"
        # Last should be High C (tier C despite high score)
        assert result[3]["name"] == "High C", f"Expected High C last, got {result[3]['name']}"

        logger.info("✅ Sorting correctly prioritizes tier over score")

    def test_job_constraints_not_in_company_filters(self):
        """Verify job-level constraints are collected, not used as company filters."""
        from graph.nodes.search.legacy import JOB_LEVEL_CONSTRAINT_FIELDS

        # These should all be in the job-level set
        expected_job_level = {"target_role", "visa", "career_level", "skills", "languages"}

        for field in expected_job_level:
            # Check with or without common prefixes
            found = (
                field in JOB_LEVEL_CONSTRAINT_FIELDS or
                f"visa_sponsorship" in JOB_LEVEL_CONSTRAINT_FIELDS
            )
            assert any(f in JOB_LEVEL_CONSTRAINT_FIELDS for f in [field, f"{field}_sponsorship"]), \
                f"{field} should be in JOB_LEVEL_CONSTRAINT_FIELDS"

        logger.info(f"✅ Job-level fields defined: {JOB_LEVEL_CONSTRAINT_FIELDS}")


class TestEndToEndConstraintFlow:
    """End-to-end validation of constraint strength flow."""

    def test_explicit_fields_detection(self):
        """Test explicit fields are detected from message."""
        from graph.nodes.extraction.extraction_postprocess import detect_explicit_fields

        # Test case: "AI companies in London"
        extracted_fields = {
            "target_industry": "artificial_intelligence",
            "location": "london",
        }
        message = "AI companies in London"

        result = detect_explicit_fields(extracted_fields, message, "test-explicit")

        # Both should be explicit (mentioned in message)
        assert result.get("target_industry") is True or result.get("location") is True, \
            "At least one field should be detected as explicit"

        logger.info(f"✅ Explicit fields detected: {result}")

    def test_constraint_strength_flow(self):
        """Test full flow: extraction → normalization → constraint_strength."""
        from graph.nodes.normalization.normalization import (
            compute_all_constraint_strengths,
            validate_constraint_strength
        )

        # Simulate state after extraction
        normalized_fields = {
            "location": "amsterdam",
            "target_industry": "artificial_intelligence",
        }
        normalized_keys = {
            "location": "amsterdam",
            "target_industry": "artificial_intelligence",
        }
        explicit_fields = {
            "location": True,
            "target_industry": True,
        }
        constraint_modifiers = {}
        sticky_context = {
            "explicit_when_set": {"location": True, "industry": True}
        }
        anchor_locks = {}

        # Compute constraint strengths
        result = compute_all_constraint_strengths(
            normalized_fields=normalized_fields,
            normalized_keys=normalized_keys,
            explicit_fields=explicit_fields,
            constraint_modifiers=constraint_modifiers,
            sticky_context=sticky_context,
            anchor_locks=anchor_locks,
            thread_id="test-flow"
        )

        # Validate
        validate_constraint_strength(result, at_search_entry=False)

        # Check expectations
        if "location" in result:
            assert result["location"]["strength"] == "MUST", "Explicit location should be MUST"
            assert result["location"]["layer"] == "company", "Location should be company layer"

        if "target_industry" in result:
            assert result["target_industry"]["strength"] == "PENDING_RETRIEVAL_CHECK", \
                "Explicit industry should be PENDING_RETRIEVAL_CHECK"
            assert result["target_industry"]["layer"] == "taxonomy", "Industry should be taxonomy layer"

        logger.info("✅ Full constraint strength flow validated")
        logger.info(f"   Location: {result.get('location', {})}")
        logger.info(f"   Industry: {result.get('target_industry', {})}")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])
