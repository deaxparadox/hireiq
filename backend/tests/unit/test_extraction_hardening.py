# backend/tests/unit/test_extraction_hardening.py
"""
Tests for extraction module hardening (Phase 1-4).

Tests:
1. Case sensitivity fixes (Phase 1)
2. Multi-field validation (Phase 2)
3. Negative context pattern detection (Phase 4)

Run with: pytest tests/unit/test_extraction_hardening.py -v
"""

import pytest
import re


class TestCaseSensitivity:
    """Phase 1 Hardening: Case insensitivity in detection functions."""

    def test_acronym_case_insensitive(self):
        """Both 'PM' and 'pm' should be detected."""
        from graph.components.extraction.extraction_predetect import KNOWN_ACRONYMS

        # Test that lookup works case-insensitively
        acronym_lower_map = {k.lower(): v for k, v in KNOWN_ACRONYMS.items()}

        assert "pm" in acronym_lower_map or "PM" in KNOWN_ACRONYMS
        assert "ai" in acronym_lower_map or "AI" in KNOWN_ACRONYMS

    def test_specialized_terms_case_insensitive(self):
        """Specialized terms like 'startup' should match regardless of case."""
        from graph.components.extraction.extraction_predetect import SPECIALIZED_TERMS

        # Build lowercase map
        term_lower_map = {k.lower(): v for k, v in SPECIALIZED_TERMS.items()}

        # Common terms should be findable
        assert "startup" in term_lower_map or "Startup" in SPECIALIZED_TERMS


class TestMultiFieldValidation:
    """Phase 2 Hardening: Multi-field validation."""

    def test_validation_config_has_all_fields(self):
        """All 7 critical fields should have validation config."""
        from graph.components.extraction.extraction_validate import VALIDATION_CONFIG

        expected_fields = [
            "target_industry",
            "location",
            "target_role",
            "current_role",
            "target_company_type",
            "work_arrangement",
            "visa_sponsorship",
        ]

        for field in expected_fields:
            assert field in VALIDATION_CONFIG, f"Missing validation config for {field}"

    def test_validation_config_has_required_keys(self):
        """Each field config should have validator, valid_values/ontology_type, and fallback."""
        from graph.components.extraction.extraction_validate import VALIDATION_CONFIG

        for field_name, config in VALIDATION_CONFIG.items():
            assert "validator" in config, f"Missing 'validator' in {field_name}"
            assert "fallback" in config, f"Missing 'fallback' in {field_name}"

            validator_type = config["validator"]
            if validator_type == "ontology_check":
                assert "ontology_type" in config, f"Missing 'ontology_type' in {field_name}"
            elif validator_type == "enum_check":
                assert "valid_values" in config, f"Missing 'valid_values' in {field_name}"
            elif validator_type == "boolean_check":
                assert "valid_values" in config, f"Missing 'valid_values' in {field_name}"

    def test_validate_all_fields_returns_dict(self):
        """validate_all_fields should return a dict with validation results."""
        from graph.components.extraction.extraction_validate import validate_all_fields

        test_extraction = {
            "target_industry": "fintech",
            "location": "London",
        }

        result = validate_all_fields(test_extraction, "test message", "test-thread", {})

        assert isinstance(result, dict)
        # Should have entries for fields that were validated
        assert "target_industry" in result or "location" in result

    def test_enum_validation_accepts_valid_values(self):
        """Enum validator should accept valid values."""
        from graph.components.extraction.extraction_validate import VALIDATION_CONFIG

        company_type_config = VALIDATION_CONFIG.get("target_company_type", {})
        valid_values = company_type_config.get("valid_values", [])

        assert "startup" in valid_values
        assert "enterprise" in valid_values

    def test_work_arrangement_validation_values(self):
        """Work arrangement should have remote/hybrid/onsite options."""
        from graph.components.extraction.extraction_validate import VALIDATION_CONFIG

        work_config = VALIDATION_CONFIG.get("work_arrangement", {})
        valid_values = work_config.get("valid_values", [])

        assert "remote" in valid_values
        assert "hybrid" in valid_values
        assert "onsite" in valid_values


class TestNegativeContextPatterns:
    """Phase 4 Hardening: Negative context pattern detection."""

    def test_negative_context_patterns_exist(self):
        """NEGATIVE_CONTEXT_PATTERNS should be defined and non-empty."""
        from graph.components.extraction.extraction_predetect import NEGATIVE_CONTEXT_PATTERNS

        assert len(NEGATIVE_CONTEXT_PATTERNS) > 0
        assert len(NEGATIVE_CONTEXT_PATTERNS) >= 15  # Should have 15+ patterns

    def test_exclusion_patterns_present(self):
        """Key exclusion patterns like 'except' and 'other than' should be present."""
        from graph.components.extraction.extraction_predetect import NEGATIVE_CONTEXT_PATTERNS

        pattern_text = " ".join(NEGATIVE_CONTEXT_PATTERNS)

        assert "except" in pattern_text, "Missing 'except' pattern"
        assert "other" in pattern_text, "Missing 'other than' pattern"
        assert "excluding" in pattern_text, "Missing 'excluding' pattern"

    def test_negation_patterns_present(self):
        """Basic negation patterns like 'not' and 'no' should be present."""
        from graph.components.extraction.extraction_predetect import NEGATIVE_CONTEXT_PATTERNS

        pattern_text = " ".join(NEGATIVE_CONTEXT_PATTERNS)

        assert "not" in pattern_text, "Missing 'not' pattern"
        assert "no" in pattern_text, "Missing 'no' pattern"

    def test_avoidance_patterns_present(self):
        """Avoidance patterns like 'avoid' and 'skip' should be present."""
        from graph.components.extraction.extraction_predetect import NEGATIVE_CONTEXT_PATTERNS

        pattern_text = " ".join(NEGATIVE_CONTEXT_PATTERNS)

        assert "avoid" in pattern_text, "Missing 'avoid' pattern"
        assert "skip" in pattern_text, "Missing 'skip' pattern"

    def test_except_fintech_detected(self):
        """'except fintech' should match exclusion pattern."""
        from graph.components.extraction.extraction_predetect import NEGATIVE_CONTEXT_PATTERNS

        test_message = "show me companies in any industry except fintech"

        match_found = False
        for pattern in NEGATIVE_CONTEXT_PATTERNS:
            if re.search(pattern, test_message, re.IGNORECASE):
                match_found = True
                break

        assert match_found, "Failed to detect 'except fintech' as exclusion"

    def test_not_london_detected(self):
        """'not in London' should match negation pattern."""
        from graph.components.extraction.extraction_predetect import NEGATIVE_CONTEXT_PATTERNS

        test_message = "companies not in London"

        match_found = False
        for pattern in NEGATIVE_CONTEXT_PATTERNS:
            if re.search(pattern, test_message, re.IGNORECASE):
                match_found = True
                break

        assert match_found, "Failed to detect 'not in London' as exclusion"

    def test_other_than_healthcare_detected(self):
        """'other than healthcare' should match exclusion pattern."""
        from graph.components.extraction.extraction_predetect import NEGATIVE_CONTEXT_PATTERNS

        test_message = "any industry other than healthcare"

        match_found = False
        for pattern in NEGATIVE_CONTEXT_PATTERNS:
            if re.search(pattern, test_message, re.IGNORECASE):
                match_found = True
                break

        assert match_found, "Failed to detect 'other than healthcare' as exclusion"


class TestLLMRetryConfiguration:
    """Phase 1 Hardening: LLM retry configuration."""

    def test_retry_constants_defined(self):
        """LLM retry constants should be defined in extraction module."""
        from graph.components.extraction import extraction

        assert hasattr(extraction, 'LLM_MAX_RETRIES')
        assert hasattr(extraction, 'LLM_RETRY_MIN_WAIT')
        assert hasattr(extraction, 'LLM_RETRY_MAX_WAIT')

    def test_retry_constants_reasonable_values(self):
        """Retry constants should have reasonable values."""
        from graph.components.extraction.extraction import (
            LLM_MAX_RETRIES,
            LLM_RETRY_MIN_WAIT,
            LLM_RETRY_MAX_WAIT
        )

        assert LLM_MAX_RETRIES >= 2, "Should retry at least twice"
        assert LLM_MAX_RETRIES <= 5, "Should not retry more than 5 times"
        assert LLM_RETRY_MIN_WAIT >= 1, "Min wait should be at least 1 second"
        assert LLM_RETRY_MAX_WAIT <= 30, "Max wait should not exceed 30 seconds"


class TestValidationIntegration:
    """Integration tests for validation in extraction pipeline."""

    def test_validate_all_fields_handles_empty_input(self):
        """validate_all_fields should handle empty extraction gracefully."""
        from graph.components.extraction.extraction_validate import validate_all_fields

        result = validate_all_fields({}, "test message", "test-thread", {})

        assert isinstance(result, dict)
        # Empty input should produce empty result
        assert len(result) == 0

    def test_validate_all_fields_handles_unknown_field(self):
        """validate_all_fields should ignore fields not in VALIDATION_CONFIG."""
        from graph.components.extraction.extraction_validate import validate_all_fields

        test_extraction = {
            "unknown_field": "some value",
            "another_unknown": 123
        }

        result = validate_all_fields(test_extraction, "test message", "test-thread", {})

        assert isinstance(result, dict)
        # Unknown fields should not produce validation entries
        assert "unknown_field" not in result
        assert "another_unknown" not in result


class TestConfidenceWeightedMerge:
    """Phase 3 Hardening: Confidence-weighted merge tests."""

    def test_merge_function_exists(self):
        """merge_extraction_results should be importable."""
        from graph.components.extraction.extraction_postprocess import merge_extraction_results
        assert callable(merge_extraction_results)

    def test_high_confidence_llm_overrides_predetection(self):
        """LLM with confidence >= 0.8 should override pre-detection."""
        from graph.components.extraction.extraction_postprocess import merge_extraction_results

        pre = {'target_industry': 'Technology'}
        llm = {'target_industry': 'Fintech'}

        merged, log = merge_extraction_results(pre, llm, 0.85, 'fintech startups', 'test')

        assert merged['target_industry'] == 'Fintech'
        assert any('LLM override' in entry for entry in log)

    def test_low_confidence_prefers_predetection(self):
        """Low confidence LLM should defer to pre-detection when value in message."""
        from graph.components.extraction.extraction_postprocess import merge_extraction_results

        pre = {'target_industry': 'Fintech'}
        llm = {'target_industry': 'Technology'}

        merged, log = merge_extraction_results(pre, llm, 0.5, 'fintech startups', 'test')

        assert merged['target_industry'] == 'Fintech'
        assert any('pre-detection' in entry for entry in log)

    def test_no_conflict_uses_llm(self):
        """When values match, no conflict resolution needed."""
        from graph.components.extraction.extraction_postprocess import merge_extraction_results

        pre = {'target_industry': 'AI'}
        llm = {'target_industry': 'Artificial Intelligence', 'location': 'London'}

        merged, log = merge_extraction_results(pre, llm, 0.9, 'AI companies in London', 'test')

        # Both AI and Artificial Intelligence are considered matching
        assert 'location' in merged
        assert merged['location'] == 'London'

    def test_predetection_fills_missing_llm_fields(self):
        """Pre-detection should fill in fields LLM missed."""
        from graph.components.extraction.extraction_postprocess import merge_extraction_results

        pre = {'target_industry': 'Fintech', 'target_company_type': 'startup'}
        llm = {'location': 'London'}

        merged, log = merge_extraction_results(pre, llm, 0.7, 'fintech startups in London', 'test')

        assert merged['target_industry'] == 'Fintech'
        assert merged['target_company_type'] == 'startup'
        assert merged['location'] == 'London'


class TestPredetectionRoleGuard:
    """Regression: pre-detection must not inject bogus roles from short tokens."""

    def test_me_does_not_become_mechanical_engineer(self):
        """'what about healthcare?' — 'me' in 'healthcare' must NOT inject Mechanical Engineer."""
        from graph.components.extraction.extraction_postprocess import merge_extraction_results

        pre = {
            'target_role': 'Mechanical Engineer',
            '_raw_target_role_token': 'me',
            'target_industry': 'Healthcare',
        }
        llm = {'target_industry': 'healthcare'}

        merged, log = merge_extraction_results(
            pre, llm, 0.95, 'what about healthcare?', 'test'
        )

        assert 'target_role' not in merged or merged.get('target_role') is None, \
            f"Bogus role leaked: {merged.get('target_role')}"

    def test_show_me_more_no_role(self):
        """'show me more' — 'me' must NOT inject Mechanical Engineer."""
        from graph.components.extraction.extraction_postprocess import merge_extraction_results

        pre = {
            'target_role': 'Mechanical Engineer',
            '_raw_target_role_token': 'me',
        }
        llm = {}

        merged, log = merge_extraction_results(
            pre, llm, 0.5, 'show me more', 'test'
        )

        assert 'target_role' not in merged, \
            f"Bogus role leaked: {merged.get('target_role')}"

    def test_real_role_mention_still_works(self):
        """'software engineer jobs' — real role token should still be accepted."""
        from graph.components.extraction.extraction_postprocess import merge_extraction_results

        pre = {
            'target_role': 'Software Engineer',
            '_raw_target_role_token': 'software engineer',
        }
        llm = {'location': 'London'}

        merged, log = merge_extraction_results(
            pre, llm, 0.7, 'software engineer jobs in London', 'test'
        )

        assert merged.get('target_role') == 'Software Engineer'

    def test_short_token_not_word_boundary(self):
        """A 3+ char token that only appears as substring should be rejected."""
        from graph.components.extraction.extraction_postprocess import merge_extraction_results

        pre = {
            'target_role': 'Project Manager',
            '_raw_target_role_token': 'man',  # substring of "management"
        }
        llm = {'target_industry': 'Management Consulting'}

        merged, log = merge_extraction_results(
            pre, llm, 0.8, 'management consulting companies', 'test'
        )

        assert 'target_role' not in merged, \
            f"Bogus role from substring match: {merged.get('target_role')}"
