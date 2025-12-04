"""
Direct unit test for profile-based search field integration.

Tests that the 6 new preference fields (visa_sponsorship, min_salary,
working_language, culture_priority, diversity_priority, work_life_priority)
are properly added to search_context dictionary and flow through to
_build_search_parameters() for profile fallback.

This is a FAST unit test that directly calls the functions without HTTP.
"""

import pytest
from unittest.mock import Mock, patch
from datetime import datetime


def test_new_fields_added_to_search_context_continuation():
    """
    Test that new preference fields are added to search_context
    in the CONTINUATION branch of _gather_search_context().

    Lines 2376-2388 in backend/graph/nodes/search/legacy.py
    """
    from graph.nodes.search.legacy import _gather_search_context

    # Mock state with extracted preference fields
    state = {
        "extracted_fields": {
            "target_industry": "fintech",
            "visa_sponsorship": "yes",
            "min_salary": 100000,
            "working_language": "English",
            "culture_priority": "Important",
            "diversity_priority": "Very Important",
            "work_life_priority": "Important"
        },
        "normalized_fields": {
            "target_industry": "Financial Technology",
            "visa_sponsorship": "yes",
            "min_salary": 100000,
            "working_language": "English",
            "culture_priority": "Important",
            "diversity_priority": "Very Important",
            "work_life_priority": "Important"
        },
        "extraction_metadata": {
            "intent": "get_more_results",
            "confidence": 0.9
        },
        "conversation_context": {
            "current_search": {
                "industry": "Financial Technology",
                "location": "Amsterdam",
                "shown_company_ids": []
            }
        },
        "active_context": {
            "shown_companies": []
        },
        "profile": {},
        "turn_count": 2,
        "thread_id": "test-thread"
    }

    # Call _gather_search_context
    search_context = _gather_search_context(state)

    # Verify the 6 new fields are in search_context
    assert "visa_sponsorship" in search_context, "visa_sponsorship missing from search_context"
    assert search_context["visa_sponsorship"] == "yes", f"Expected 'yes', got {search_context['visa_sponsorship']}"

    assert "min_salary" in search_context, "min_salary missing from search_context"
    assert search_context["min_salary"] == 100000, f"Expected 100000, got {search_context['min_salary']}"

    assert "working_language" in search_context, "working_language missing from search_context"
    assert search_context["working_language"] == "English", f"Expected 'English', got {search_context['working_language']}"

    assert "culture_priority" in search_context, "culture_priority missing from search_context"
    assert search_context["culture_priority"] == "Important", f"Expected 'Important', got {search_context['culture_priority']}"

    assert "diversity_priority" in search_context, "diversity_priority missing from search_context"
    assert search_context["diversity_priority"] == "Very Important", f"Expected 'Very Important', got {search_context['diversity_priority']}"

    assert "work_life_priority" in search_context, "work_life_priority missing from search_context"
    assert search_context["work_life_priority"] == "Important", f"Expected 'Important', got {search_context['work_life_priority']}"

    print("✅ All 6 new fields present in search_context (continuation branch)")


def test_new_fields_added_to_search_context_fresh():
    """
    Test that new preference fields are added to search_context
    in the FRESH SEARCH branch of _gather_search_context().

    Lines 2561-2573 in backend/graph/nodes/search/legacy.py
    """
    from graph.nodes.search.legacy import _gather_search_context

    # Mock state for fresh search (no current_search)
    state = {
        "extracted_fields": {
            "target_industry": "fintech",
            "visa_sponsorship": "no",
            "min_salary": 80000,
            "working_language": "Dutch"
        },
        "normalized_fields": {
            "target_industry": "Financial Technology",
            "visa_sponsorship": "no",
            "min_salary": 80000,
            "working_language": "Dutch"
        },
        "extraction_metadata": {
            "intent": "search_companies",
            "confidence": 0.85
        },
        "conversation_context": {
            "current_search": None  # Fresh search
        },
        "active_context": {
            "shown_companies": []
        },
        "profile": {},
        "turn_count": 1,
        "thread_id": "test-thread"
    }

    # Call _gather_search_context
    search_context = _gather_search_context(state)

    # Verify the new fields are in search_context
    assert "visa_sponsorship" in search_context, "visa_sponsorship missing from search_context"
    assert search_context["visa_sponsorship"] == "no", f"Expected 'no', got {search_context['visa_sponsorship']}"

    assert "min_salary" in search_context, "min_salary missing from search_context"
    assert search_context["min_salary"] == 80000, f"Expected 80000, got {search_context['min_salary']}"

    assert "working_language" in search_context, "working_language missing from search_context"
    assert search_context["working_language"] == "Dutch", f"Expected 'Dutch', got {search_context['working_language']}"

    print("✅ All new fields present in search_context (fresh search branch)")


def test_profile_fallback_triggers_when_field_empty():
    """
    Test that profile fallback logic in _build_search_parameters()
    triggers when context field is None and profile has value.

    Lines 2853-2882 in backend/graph/nodes/search/legacy.py
    """
    from graph.nodes.search.legacy import _build_search_parameters

    # Mock context WITHOUT visa field (should trigger profile fallback)
    context = {
        "intent": "search_companies",
        "target_industry": "Financial Technology",
        "location": "Amsterdam",
        "visa_sponsorship": None,  # Empty - should use profile
        "min_salary": None,  # Empty - should use profile
        "working_language": None,  # Empty - should use profile
        "user_profile": {
            "visa_sponsorship_required": "yes",
            "minimum_salary": 95000,
            "preferred_working_languages": ["English", "Dutch"]
        }
    }

    # Call _build_search_parameters
    params = _build_search_parameters(context)

    # Verify profile fallback was used
    assert "visa_sponsorship" in params, "visa_sponsorship not in params"
    assert params["visa_sponsorship"] == "yes", f"Expected 'yes' from profile, got {params.get('visa_sponsorship')}"

    assert "min_salary" in params, "min_salary not in params"
    assert params["min_salary"] == 95000, f"Expected 95000 from profile, got {params.get('min_salary')}"

    assert "working_language" in params, "working_language not in params"
    assert params["working_language"] == "English", f"Expected 'English' from profile, got {params.get('working_language')}"

    print("✅ Profile fallback triggered correctly when context fields are None")


def test_query_overrides_profile():
    """
    Test that query values override profile values when both are present.
    """
    from graph.nodes.search.legacy import _build_search_parameters

    # Mock context WITH visa field (should override profile)
    context = {
        "intent": "search_companies",
        "target_industry": "Financial Technology",
        "location": "Amsterdam",
        "visa_sponsorship": "no",  # Query value - should override profile
        "min_salary": 120000,  # Query value - should override profile
        "working_language": "German",  # Query value - should override profile
        "user_profile": {
            "visa_sponsorship_required": "yes",
            "minimum_salary": 95000,
            "preferred_working_languages": ["English", "Dutch"]
        }
    }

    # Call _build_search_parameters
    params = _build_search_parameters(context)

    # Verify query values were used (NOT profile)
    assert params["visa_sponsorship"] == "no", f"Expected 'no' from query, got {params.get('visa_sponsorship')}"
    assert params["min_salary"] == 120000, f"Expected 120000 from query, got {params.get('min_salary')}"
    assert params["working_language"] == "German", f"Expected 'German' from query, got {params.get('working_language')}"

    print("✅ Query values correctly override profile values")


if __name__ == "__main__":
    print("\n" + "="*80)
    print("PROFILE-BASED SEARCH FIELD INTEGRATION TEST")
    print("="*80 + "\n")

    print("Test 1: New fields in search_context (continuation branch)")
    try:
        test_new_fields_added_to_search_context_continuation()
        print("PASSED ✅\n")
    except Exception as e:
        print(f"FAILED ❌: {e}\n")

    print("Test 2: New fields in search_context (fresh search branch)")
    try:
        test_new_fields_added_to_search_context_fresh()
        print("PASSED ✅\n")
    except Exception as e:
        print(f"FAILED ❌: {e}\n")

    print("Test 3: Profile fallback triggers when field is None")
    try:
        test_profile_fallback_triggers_when_field_empty()
        print("PASSED ✅\n")
    except Exception as e:
        print(f"FAILED ❌: {e}\n")

    print("Test 4: Query values override profile values")
    try:
        test_query_overrides_profile()
        print("PASSED ✅\n")
    except Exception as e:
        print(f"FAILED ❌: {e}\n")

    print("="*80)
