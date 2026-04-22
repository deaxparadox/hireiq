"""
Minimal test to verify new preference fields are in search_context dict.
"""
from graph.components.search.search_engine import _gather_search_context


def test_new_fields_present_in_continuation_context():
    """Verify 6 new fields are added to search_context in continuation branch."""

    # Minimal state with new preference fields
    state = {
        "extracted_fields": {
            "visa_sponsorship": "yes",
            "min_salary": 100000,
            "working_language": "English",
        },
        "normalized_fields": {
            "visa_sponsorship": "yes",
            "min_salary": 100000,
            "working_language": "English",
        },
        "extraction_metadata": {
            "intent": "get_more_results",
            "confidence": 0.9
        },
        "conversation_context": {
            "current_search": {
                "industry": "Financial Technology",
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

    # Call the function
    result = _gather_search_context(state)

    # Check the 6 new fields
    assert "visa_sponsorship" in result, "visa_sponsorship missing"
    assert result["visa_sponsorship"] == "yes"

    assert "min_salary" in result, "min_salary missing"
    assert result["min_salary"] == 100000

    assert "working_language" in result, "working_language missing"
    assert result["working_language"] == "English"

    # Priority fields might be None if not in extracted/normalized
    assert "culture_priority" in result, "culture_priority missing"
    assert "diversity_priority" in result, "diversity_priority missing"
    assert "work_life_priority" in result, "work_life_priority missing"
