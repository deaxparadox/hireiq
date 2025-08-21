#!/usr/bin/env python3
"""
Specific tests for the context refinement fix
Tests the exact bug scenario: "Show me companies in Amsterdam" → "filter medium size"
"""

import asyncio
import pytest
from typing import Dict, Any
from graph.nodes.context_memory import _detect_search_context_change, _create_search_context

def test_context_change_detection_fix():
    """Test that missing fields don't trigger context changes"""
    print("\n🧪 Testing Context Change Detection Fix")
    
    # Scenario 1: Adding size to existing Amsterdam search (should NOT change context)
    previous_search = {
        'location': 'Amsterdam, Netherlands', 
        'industry': 'Technology',
        'created_at': '2025-08-21T10:00:00'
    }
    normalized_fields = {'company_size': 'Mid-size'}  # Only size mentioned
    extracted_fields = {}
    
    context_changed = _detect_search_context_change(previous_search, normalized_fields, extracted_fields, 'test')
    
    assert not context_changed, f"Adding size to existing search should NOT trigger context change, but got: {context_changed}"
    print("✅ Test 1 PASSED: Adding size doesn't trigger context change")
    
    # Scenario 2: Changing location (should trigger context change)
    normalized_fields_2 = {'location': 'London'}
    context_changed_2 = _detect_search_context_change(previous_search, normalized_fields_2, extracted_fields, 'test')
    
    assert context_changed_2, f"Changing location should trigger context change, but got: {context_changed_2}"
    print("✅ Test 2 PASSED: Changing location triggers context change")
    
    # Scenario 3: Adding new field to empty context (should trigger context change)
    empty_previous = {}
    normalized_fields_3 = {'industry': 'Fintech'}
    context_changed_3 = _detect_search_context_change(empty_previous, normalized_fields_3, extracted_fields, 'test')
    
    assert context_changed_3, f"Adding field to empty context should trigger change, but got: {context_changed_3}"
    print("✅ Test 3 PASSED: Adding to empty context triggers change")
    
    # Scenario 4: No new fields mentioned (should NOT trigger context change)
    normalized_fields_4 = {}
    context_changed_4 = _detect_search_context_change(previous_search, normalized_fields_4, extracted_fields, 'test')
    
    assert not context_changed_4, f"No new fields should not trigger context change, but got: {context_changed_4}"
    print("✅ Test 4 PASSED: No new fields doesn't trigger change")

def test_search_context_merging():
    """Test that search context properly merges with previous context"""
    print("\n🧪 Testing Search Context Merging")
    
    # Previous context with Amsterdam location
    previous_context = {
        'location': 'Amsterdam, Netherlands',
        'industry': 'Technology', 
        'created_at': '2025-08-21T10:00:00',
        'search_type': 'user_initiated'
    }
    
    # New extraction: only company size
    normalized = {'company_size': 'Mid-size'}
    extracted = {}
    
    # Create merged context
    merged_context = _create_search_context(normalized, extracted, previous_context)
    
    # Validate merging
    assert merged_context['location'] == 'Amsterdam, Netherlands', f"Location should be preserved: {merged_context.get('location')}"
    assert merged_context['industry'] == 'Technology', f"Industry should be preserved: {merged_context.get('industry')}"
    assert merged_context['company_type'] == 'Mid-size', f"Company size should be added: {merged_context.get('company_type')}"
    assert merged_context['size_filter'] == 'Mid-size', f"Size filter should be added: {merged_context.get('size_filter')}"
    assert merged_context['search_type'] == 'refined', f"Search type should be 'refined': {merged_context.get('search_type')}"
    assert merged_context['created_at'] == '2025-08-21T10:00:00', f"Created time should be preserved: {merged_context.get('created_at')}"
    assert 'last_updated' in merged_context, "Should have last_updated timestamp"
    
    print("✅ Context merging PASSED: All fields properly merged")
    
    # Test creating context without previous (should work normally)
    new_context = _create_search_context({'location': 'Berlin'}, {})
    assert new_context['location'] == 'Berlin', "Should create new context when no previous context"
    assert new_context['search_type'] == 'user_initiated', "Should mark as user_initiated when new"
    
    print("✅ New context creation PASSED")

def test_company_size_field_support():
    """Test that company_size field is properly supported"""
    print("\n🧪 Testing Company Size Field Support")
    
    # Test company_size extraction and mapping
    normalized = {'company_size': 'Large'}
    extracted = {}
    
    context = _create_search_context(normalized, extracted)
    
    assert context['company_type'] == 'Large', f"company_size should map to company_type: {context.get('company_type')}"
    assert context['size_filter'] == 'Large', f"Should also keep size_filter: {context.get('size_filter')}"
    
    print("✅ Company size field support PASSED")

def test_the_exact_bug_scenario():
    """Test the exact bug scenario from the user's report"""
    print("\n🧪 Testing Exact Bug Scenario")
    
    print("Simulating:")
    print("Turn 8: 'I am director of operations at EVBox, amsterdam...'")
    print("Turn 9: 'just filter companies that are medium size'")
    
    # Turn 8 result: Amsterdam search context established
    amsterdam_context = {
        'location': 'Amsterdam, Netherlands',
        'industry': 'Technology',  # Inferred from EVBox context
        'created_at': '2025-08-21T15:20:00',
        'search_type': 'user_initiated'
    }
    
    # Turn 9: User says "filter medium size" - should only extract company_size
    turn9_normalized = {'company_size': 'medium'}
    turn9_extracted = {}
    
    # Test 1: Should NOT trigger context change
    context_changed = _detect_search_context_change(amsterdam_context, turn9_normalized, turn9_extracted, 'bug-test')
    assert not context_changed, f"Turn 9 should NOT trigger context change, but got: {context_changed}"
    print("✅ Context change detection: FIXED")
    
    # Test 2: Should preserve Amsterdam while adding size filter  
    merged_context = _create_search_context(turn9_normalized, turn9_extracted, amsterdam_context)
    
    assert merged_context['location'] == 'Amsterdam, Netherlands', "Should preserve Amsterdam location"
    assert merged_context['company_type'] == 'medium', "Should add medium size filter"  
    assert merged_context['size_filter'] == 'medium', "Should add size_filter field"
    assert merged_context['search_type'] == 'refined', "Should mark as refined search"
    
    print("✅ Context merging: FIXED")
    print("✅ Result: User will now get medium-sized companies in Amsterdam!")

def run_all_context_tests():
    """Run all context refinement tests"""
    print("\n" + "🔧" * 60)
    print("CONTEXT REFINEMENT FIX VALIDATION TESTS")
    print("Testing the specific bug: Amsterdam search → medium size filter")
    print("🔧" * 60)
    
    try:
        test_context_change_detection_fix()
        test_search_context_merging()
        test_company_size_field_support()
        test_the_exact_bug_scenario()
        
        print("\n" + "=" * 60)
        print("🎉 ALL CONTEXT REFINEMENT TESTS PASSED!")
        print("The bug is FIXED: Refinements now preserve previous search context")
        print("=" * 60)
        
        return True
        
    except AssertionError as e:
        print(f"\n❌ TEST FAILED: {str(e)}")
        return False
    except Exception as e:
        print(f"\n💥 UNEXPECTED ERROR: {str(e)}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    success = run_all_context_tests()
    exit(0 if success else 1)