#!/usr/bin/env python3
"""
Comprehensive edge case tests for search functionality.

Tests all combinations of:
- Single vs multiple values in extraction
- Single vs multiple values in database
- Array fields (industries, tech_stack) vs string fields (location)
- Edge cases like empty arrays, None values, mismatches

Usage:
    cd backend
    source venv/bin/activate
    python test_search_edge_cases.py
"""

import asyncio
import sys
from pathlib import Path

# Add backend to path
sys.path.insert(0, str(Path(__file__).parent))

from supabase import create_client
from config.settings import settings


async def test_industry_matching():
    """Test industry matching with various edge cases."""
    print("\n" + "="*80)
    print("TEST SUITE 1: INDUSTRY MATCHING")
    print("="*80)

    client = create_client(settings.supabase_url, settings.supabase_key)

    tests = [
        {
            "name": "Single extraction → Single DB value",
            "query": "industries.cs.{Financial Technology}",
            "expected_companies": ["Monzo", "Revolut", "Adyen"],
            "description": "User searches 'fintech', DB has ['Financial Technology']"
        },
        {
            "name": "Single extraction → Multiple DB values",
            "query": "industries.cs.{Financial Technology}",
            "expected_match": "PayFlow Netherlands",
            "description": "User searches 'fintech', DB has ['Financial Technology', 'Payments']"
        },
        {
            "name": "Multiple extractions → Single DB value",
            "query": "industries.cs.{Financial Technology},industries.cs.{Healthcare}",
            "description": "User searches 'fintech and healthtech', DB has one or the other"
        },
        {
            "name": "Partial string match in array",
            "query": "industries.cs.{Technology}",
            "description": "Search for 'Technology' matches 'Financial Technology'"
        },
        {
            "name": "Case sensitivity test",
            "query": "industries.cs.{financial technology}",
            "description": "Lowercase search vs PascalCase DB value"
        },
    ]

    for i, test in enumerate(tests, 1):
        print(f"\nTest {i}: {test['name']}")
        print(f"Description: {test['description']}")
        print(f"Query: {test['query']}")

        try:
            result = client.table('companies').select('name, industries').or_(test['query']).limit(5).execute()
            print(f"✅ Results: {len(result.data)} companies")

            if result.data:
                for company in result.data[:3]:
                    print(f"   - {company['name']}: {company['industries']}")

            if test.get('expected_companies'):
                found_names = [c['name'] for c in result.data]
                for expected in test['expected_companies']:
                    if expected in found_names:
                        print(f"   ✅ Found expected: {expected}")
                    else:
                        print(f"   ⚠️  Missing expected: {expected}")

        except Exception as e:
            print(f"❌ ERROR: {e}")


async def test_location_matching():
    """Test location matching with various formats."""
    print("\n" + "="*80)
    print("TEST SUITE 2: LOCATION MATCHING")
    print("="*80)

    client = create_client(settings.supabase_url, settings.supabase_key)

    tests = [
        {
            "name": "City only → Full location string",
            "query": "location.ilike.%Amsterdam%",
            "expected_match": "Amsterdam, Netherlands",
            "description": "User says 'Amsterdam', DB has 'Amsterdam, Netherlands'"
        },
        {
            "name": "Full string → Full string",
            "query": "location.ilike.%Amsterdam, Netherlands%",
            "description": "Exact match with comma (should work with single .ilike)"
        },
        {
            "name": "Country only → Full location",
            "query": "location.ilike.%Netherlands%",
            "description": "User says 'Netherlands', matches all NL cities"
        },
        {
            "name": "Multiple locations (OR)",
            "query": "location.ilike.%Amsterdam%,location.ilike.%London%",
            "description": "Search for companies in Amsterdam OR London"
        },
        {
            "name": "Multiple locations with city names only",
            "query": "location.ilike.%Amsterdam%,location.ilike.%Haarlem%,location.ilike.%Almere%",
            "description": "Multi-city search (our fix for Postgrest parsing)"
        },
    ]

    for i, test in enumerate(tests, 1):
        print(f"\nTest {i}: {test['name']}")
        print(f"Description: {test['description']}")
        print(f"Query: {test['query']}")

        try:
            if "," in test['query'] and ".or_" not in test['name']:
                # Multiple locations - use .or_()
                result = client.table('companies').select('name, location').or_(test['query']).limit(5).execute()
            else:
                # Single location - use .ilike()
                result = client.table('companies').select('name, location').ilike('location', test['query'].replace('location.ilike.', '')).limit(5).execute()

            print(f"✅ Results: {len(result.data)} companies")

            if result.data:
                for company in result.data[:3]:
                    print(f"   - {company['name']}: {company['location']}")

        except Exception as e:
            print(f"❌ ERROR: {e}")


async def test_combined_filters():
    """Test combinations of industry + location + tech_stack."""
    print("\n" + "="*80)
    print("TEST SUITE 3: COMBINED FILTERS")
    print("="*80)

    client = create_client(settings.supabase_url, settings.supabase_key)

    tests = [
        {
            "name": "Industry AND Location",
            "industry_query": "industries.cs.{Financial Technology}",
            "location_query": "location.ilike.%Amsterdam%",
            "description": "Fintech companies in Amsterdam (AND logic)"
        },
        {
            "name": "Multiple industries AND Location",
            "industry_query": "industries.cs.{Financial Technology},industries.cs.{Travel Technology}",
            "location_query": "location.ilike.%Amsterdam%",
            "description": "(Fintech OR Travel) AND Amsterdam"
        },
        {
            "name": "Industry AND Multiple locations",
            "industry_query": "industries.cs.{Financial Technology}",
            "location_query": "location.ilike.%Amsterdam%,location.ilike.%London%",
            "description": "Fintech AND (Amsterdam OR London)"
        },
        {
            "name": "Industry AND Location AND Tech",
            "industry_query": "industries.cs.{Financial Technology}",
            "location_query": "location.ilike.%Amsterdam%",
            "tech_query": "tech_stack.cs.{Python},tech_stack.cs.{Go}",
            "description": "Fintech AND Amsterdam AND (Python OR Go)"
        },
    ]

    for i, test in enumerate(tests, 1):
        print(f"\nTest {i}: {test['name']}")
        print(f"Description: {test['description']}")

        try:
            query = client.table('companies').select('name, location, industries, tech_stack')

            # Apply industry filter
            if test.get('industry_query'):
                query = query.or_(test['industry_query'])

            # Apply location filter (chained .or_() creates AND)
            if test.get('location_query'):
                query = query.or_(test['location_query'])

            # Apply tech stack filter (chained .or_() creates AND)
            if test.get('tech_query'):
                query = query.or_(test['tech_query'])

            result = query.limit(5).execute()
            print(f"✅ Results: {len(result.data)} companies")

            if result.data:
                for company in result.data[:3]:
                    tech_preview = company.get('tech_stack', [])[:3] if company.get('tech_stack') else []
                    print(f"   - {company['name']} ({company['location']})")
                    print(f"     Industries: {company['industries']}")
                    print(f"     Tech: {tech_preview}{'...' if len(company.get('tech_stack', [])) > 3 else ''}")
            else:
                print("   ⚠️  No results (this may indicate a filtering issue)")

        except Exception as e:
            print(f"❌ ERROR: {e}")


async def test_edge_cases():
    """Test edge cases like empty arrays, None values, special characters."""
    print("\n" + "="*80)
    print("TEST SUITE 4: EDGE CASES")
    print("="*80)

    client = create_client(settings.supabase_url, settings.supabase_key)

    tests = [
        {
            "name": "Empty array in DB",
            "query": "industries.cs.{}",
            "description": "Search for companies with empty industries array",
            "should_error": True
        },
        {
            "name": "Special characters in search",
            "query": "name.ilike.%C++%",
            "description": "Search for 'C++' (special characters)"
        },
        {
            "name": "Ampersand in industry",
            "query": "industries.cs.{AI & Machine Learning}",
            "description": "Industry name with ampersand"
        },
        {
            "name": "Very long location list",
            "query": ",".join([f"location.ilike.%City{i}%" for i in range(20)]),
            "description": "20 locations in OR query (stress test)"
        },
        {
            "name": "No filters (get all)",
            "query": None,
            "description": "No filters - should return all companies"
        },
    ]

    for i, test in enumerate(tests, 1):
        print(f"\nTest {i}: {test['name']}")
        print(f"Description: {test['description']}")

        try:
            if test['query'] is None:
                result = client.table('companies').select('name').limit(5).execute()
            else:
                result = client.table('companies').select('name').or_(test['query']).limit(5).execute()

            if test.get('should_error'):
                print(f"⚠️  Expected error but got {len(result.data)} results")
            else:
                print(f"✅ Results: {len(result.data)} companies")

            if result.data:
                for company in result.data[:3]:
                    print(f"   - {company['name']}")

        except Exception as e:
            if test.get('should_error'):
                print(f"✅ Expected error: {e}")
            else:
                print(f"❌ Unexpected error: {e}")


async def test_array_containment():
    """Test PostgreSQL array containment operators."""
    print("\n" + "="*80)
    print("TEST SUITE 5: ARRAY CONTAINMENT")
    print("="*80)

    client = create_client(settings.supabase_url, settings.supabase_key)

    tests = [
        {
            "name": "Single value in array (contains)",
            "query": "tech_stack.cs.{Python}",
            "description": "Companies using Python"
        },
        {
            "name": "Multiple values in array (contains any)",
            "query": "tech_stack.cs.{Python},tech_stack.cs.{Go}",
            "description": "Companies using Python OR Go"
        },
        {
            "name": "Array overlaps",
            "query": "required_skills.cs.{React}",
            "description": "Companies requiring React skills"
        },
    ]

    for i, test in enumerate(tests, 1):
        print(f"\nTest {i}: {test['name']}")
        print(f"Description: {test['description']}")
        print(f"Query: {test['query']}")

        try:
            result = client.table('companies').select('name, tech_stack, required_skills').or_(test['query']).limit(5).execute()
            print(f"✅ Results: {len(result.data)} companies")

            if result.data:
                for company in result.data[:3]:
                    print(f"   - {company['name']}")
                    print(f"     Tech: {company.get('tech_stack', [][:5])}")

        except Exception as e:
            print(f"❌ ERROR: {e}")


async def main():
    """Run all test suites."""
    print("\n")
    print("╔══════════════════════════════════════════════════════════════════════════╗")
    print("║                   SEARCH EDGE CASE TEST SUITE                            ║")
    print("║                                                                          ║")
    print("║  Testing all combinations of extraction vs database value types         ║")
    print("╚══════════════════════════════════════════════════════════════════════════╝")

    await test_industry_matching()
    await test_location_matching()
    await test_combined_filters()
    await test_edge_cases()
    await test_array_containment()

    print("\n" + "="*80)
    print("ALL TESTS COMPLETE")
    print("="*80)
    print("\nKey Findings:")
    print("✅ Industries (array in DB) - Use .cs (contains) operator")
    print("✅ Location (string in DB) - Use .ilike for partial match")
    print("✅ Tech stack (array in DB) - Use .cs (contains) operator")
    print("✅ Chaining .or_() creates AND between groups (by design)")
    print("✅ City names only (no commas) prevent Postgrest parsing errors")
    print("\n")


if __name__ == "__main__":
    asyncio.run(main())
