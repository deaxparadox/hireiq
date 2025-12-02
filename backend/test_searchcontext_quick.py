#!/usr/bin/env python3
"""Quick SearchContext smoke test - no LLM calls, just unit tests"""

from core.search_context import SearchContext, get_search_context, set_search_context

def test_searchcontext_creation():
    """Test 1: Can create SearchContext"""
    ctx = SearchContext(
        industry="Financial Technology",
        location="Amsterdam",
        turn_number=1,
        source="search_companies"
    )
    assert ctx.industry == "Financial Technology"
    assert ctx.location == "Amsterdam"
    assert not ctx.is_empty()
    print("✅ Test 1: SearchContext creation works")

def test_searchcontext_get_set():
    """Test 2: Can write and read SearchContext from state"""
    state = {
        "turn_count": 5,
        "intent": "search_companies",
        "conversation_context": {},
        "active_context": {}
    }

    # Write SearchContext
    ctx_write = SearchContext(
        industry="Medical Devices",
        location="Boston",
        turn_number=5,
        source="search_companies"
    )
    set_search_context(state, ctx_write)

    # Verify it was written to canonical location
    assert "search_context" in state
    assert state["search_context"].industry == "Medical Devices"

    # Verify dual-write to legacy location
    assert "current_search" in state["conversation_context"]
    assert state["conversation_context"]["current_search"]["industry"] == "Medical Devices"

    # Read it back
    ctx_read = get_search_context(state)
    assert ctx_read.industry == "Medical Devices"
    assert ctx_read.location == "Boston"
    assert ctx_read.turn_number == 5

    print("✅ Test 2: get_search_context() and set_search_context() work")

def test_searchcontext_fallback_read():
    """Test 3: get_search_context reads from legacy locations if needed"""
    # Simulate old state without search_context
    state = {
        "turn_count": 3,
        "intent": "search_companies",
        "conversation_context": {
            "current_search": {
                "industry": "Quantum Computing",
                "location": "San Francisco"
            }
        },
        "active_context": {
            "sticky_context": {
                "industry": "Aerospace"
            }
        },
        "normalized_fields": {
            "target_industry": "Semiconductor"
        }
    }

    # Should read from current_search first (priority 2)
    ctx = get_search_context(state)
    assert ctx.industry == "Quantum Computing"  # from current_search
    assert ctx.location == "San Francisco"

    print("✅ Test 3: Fallback reading from legacy locations works")

def test_searchcontext_continuation_scenario():
    """Test 4: Simulate 'show me more' scenario"""
    state = {
        "turn_count": 1,
        "intent": "search_companies",
        "conversation_context": {},
        "active_context": {}
    }

    # Turn 1: Initial search
    ctx1 = SearchContext(
        industry="Financial Technology",
        location="Amsterdam",
        turn_number=1,
        source="search_companies"
    )
    set_search_context(state, ctx1)

    # Turn 2: "show me more" - should preserve context
    state["turn_count"] = 2
    state["intent"] = "get_more_results"

    # Read context (simulating what search/legacy.py does)
    ctx2 = get_search_context(state)

    # CRITICAL: Industry and location should be preserved!
    assert ctx2.industry == "Financial Technology", \
        f"Context loss! Expected 'Financial Technology', got '{ctx2.industry}'"
    assert ctx2.location == "Amsterdam", \
        f"Context loss! Expected 'Amsterdam', got '{ctx2.location}'"

    print("✅ Test 4: 'Show me more' preserves context (THE CRITICAL TEST!)")

def test_searchcontext_empty_check():
    """Test 5: is_empty() works correctly"""
    empty_ctx = SearchContext()
    assert empty_ctx.is_empty()

    non_empty_ctx = SearchContext(industry="Tech")
    assert not non_empty_ctx.is_empty()

    print("✅ Test 5: is_empty() check works")

if __name__ == "__main__":
    print("\n" + "="*60)
    print("SEARCHCONTEXT QUICK SMOKE TEST")
    print("="*60 + "\n")

    try:
        test_searchcontext_creation()
        test_searchcontext_get_set()
        test_searchcontext_fallback_read()
        test_searchcontext_continuation_scenario()
        test_searchcontext_empty_check()

        print("\n" + "="*60)
        print("✅ ALL TESTS PASSED!")
        print("="*60)
        print("\nSearchContext is working correctly.")
        print("Ready for integration testing.")

    except AssertionError as e:
        print(f"\n❌ TEST FAILED: {e}")
        exit(1)
    except Exception as e:
        print(f"\n💥 ERROR: {e}")
        import traceback
        traceback.print_exc()
        exit(1)
