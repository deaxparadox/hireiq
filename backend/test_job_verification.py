#!/usr/bin/env python3
"""
Test script for Serper.dev job verification feature.

This script tests the job verification functionality by:
1. Testing the Serper service directly
2. Testing the full integration with company search

Usage:
    # Make sure SERPER_API_KEY is set in .env
    python test_job_verification.py
"""

import asyncio
import os
import sys
from pathlib import Path

# Add backend to path
sys.path.insert(0, str(Path(__file__).parent))

from services.serper_service import serper_service
from config.settings import settings


async def test_serper_search():
    """Test Serper.dev job search for a single company."""
    print("\n" + "="*80)
    print("TEST 1: Direct Serper.dev Job Search")
    print("="*80)

    if not settings.serper_api_key:
        print("❌ SERPER_API_KEY not configured")
        print("   Please add SERPER_API_KEY=<your_key> to .env file")
        print("   Get a key at https://serper.dev/")
        return False

    print(f"✅ SERPER_API_KEY configured: {settings.serper_api_key[:10]}...")

    # Test search for Adyen (known fintech company in Amsterdam)
    print("\nSearching for jobs at Adyen in Amsterdam (fintech)...")
    result = await serper_service.search_jobs(
        company_name="Adyen",
        location="Amsterdam",
        industry="fintech",
        role=None
    )

    print(f"\nResults:")
    print(f"  has_jobs: {result['has_jobs']}")
    print(f"  job_count: {result['job_count']}")
    print(f"  confidence: {result['confidence']}")
    print(f"  search_query: {result['search_query']}")
    print(f"  sample_titles: {result['sample_titles'][:3]}")  # First 3
    print(f"  error: {result.get('error')}")

    if result['has_jobs']:
        print("\n✅ Job verification working - found jobs at Adyen!")
        return True
    else:
        print("\n⚠️  No jobs found at Adyen (unexpected)")
        return False


async def test_batch_verification():
    """Test batch job verification for multiple companies."""
    print("\n" + "="*80)
    print("TEST 2: Batch Job Verification")
    print("="*80)

    if not settings.serper_api_key:
        print("❌ Skipping - SERPER_API_KEY not configured")
        return False

    # Mock companies list
    companies = [
        {"name": "Adyen", "id": "1", "industry": "Financial Technology"},
        {"name": "Booking.com", "id": "2", "industry": "Travel Technology"},
        {"name": "DeepL", "id": "3", "industry": "Artificial Intelligence"},
    ]

    search_context = {
        "location": "Amsterdam",
        "target_industry": "Technology",
        "target_role": None
    }

    print(f"\nVerifying {len(companies)} companies...")
    companies_with_jobs = await serper_service.verify_companies_have_jobs(
        companies=companies,
        search_context=search_context,
        thread_id="test-batch-001"
    )

    print(f"\nResults: {len(companies_with_jobs)}/{len(companies)} companies have matching jobs\n")

    for company in companies_with_jobs:
        verification = company.get("job_verification", {})
        print(f"✅ {company['name']}:")
        print(f"     confidence: {verification.get('confidence')}")
        print(f"     job_count: {verification.get('job_count')}")
        print(f"     sample_titles: {verification.get('sample_titles', [])[:2]}")

    if companies_with_jobs:
        print(f"\n✅ Batch verification working - {len(companies_with_jobs)} companies verified!")
        return True
    else:
        print("\n⚠️  No companies with jobs found")
        return False


async def test_settings_integration():
    """Test that settings are correctly configured."""
    print("\n" + "="*80)
    print("TEST 3: Settings Integration")
    print("="*80)

    print(f"enable_job_verification: {settings.enable_job_verification}")
    print(f"serper_api_key: {'✅ Set' if settings.serper_api_key else '❌ Not set'}")
    print(f"job_verification_timeout: {settings.job_verification_timeout}s")
    print(f"min_companies_with_jobs: {settings.min_companies_with_jobs}")

    if settings.enable_job_verification and settings.serper_api_key:
        print("\n✅ Job verification is ENABLED and configured")
        return True
    elif settings.serper_api_key:
        print("\n⚠️  Job verification is DISABLED (set ENABLE_JOB_VERIFICATION=True)")
        return True
    else:
        print("\n❌ Job verification not configured (missing SERPER_API_KEY)")
        return False


async def main():
    """Run all tests."""
    print("\n")
    print("╔════════════════════════════════════════════════════════════════╗")
    print("║           SERPER.DEV JOB VERIFICATION TEST SUITE              ║")
    print("╚════════════════════════════════════════════════════════════════╝")

    # Test 1: Settings
    settings_ok = await test_settings_integration()

    # Test 2: Direct search (only if API key configured)
    if settings.serper_api_key:
        search_ok = await test_serper_search()
        batch_ok = await test_batch_verification()
    else:
        print("\n⚠️  Skipping API tests - SERPER_API_KEY not configured")
        search_ok = False
        batch_ok = False

    # Summary
    print("\n" + "="*80)
    print("TEST SUMMARY")
    print("="*80)
    print(f"Settings Integration: {'✅ PASS' if settings_ok else '❌ FAIL'}")
    print(f"Direct Job Search:    {'✅ PASS' if search_ok else '⚠️  SKIP' if not settings.serper_api_key else '❌ FAIL'}")
    print(f"Batch Verification:   {'✅ PASS' if batch_ok else '⚠️  SKIP' if not settings.serper_api_key else '❌ FAIL'}")

    all_passed = settings_ok and (search_ok or not settings.serper_api_key)

    if all_passed:
        print("\n✅ All tests passed!")
    else:
        print("\n⚠️  Some tests failed or were skipped")

    print("\nTo enable job verification:")
    print("  1. Get a Serper.dev API key from https://serper.dev/")
    print("  2. Add to .env: SERPER_API_KEY=<your_key>")
    print("  3. Add to .env: ENABLE_JOB_VERIFICATION=True")
    print("\n")


if __name__ == "__main__":
    asyncio.run(main())
