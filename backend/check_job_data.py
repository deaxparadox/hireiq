#!/usr/bin/env python3
"""Check if companies have job-related data"""

import os
from supabase import create_client
from dotenv import load_dotenv

load_dotenv()

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_ANON_KEY")

if not SUPABASE_URL or not SUPABASE_KEY:
    print("❌ Supabase credentials not found")
    exit(1)

client = create_client(SUPABASE_URL, SUPABASE_KEY)

print("=" * 80)
print("CHECKING JOB DATA IN COMPANIES TABLE")
print("=" * 80)

# Check if job fields exist and have data
result = client.table("companies").select(
    "name, active_job_count, recent_job_postings, hiring_urgency_indicators"
).limit(20).execute()

print(f"\nTotal companies checked: {len(result.data)}")
print("\nCompanies with job data:")
print("-" * 80)

has_jobs = 0
for company in result.data:
    job_count = company.get('active_job_count')
    recent_jobs = company.get('recent_job_postings')
    hiring_urgency = company.get('hiring_urgency_indicators')
    
    if job_count or recent_jobs or hiring_urgency:
        has_jobs += 1
        print(f"\n{company['name']}:")
        print(f"  - active_job_count: {job_count}")
        print(f"  - recent_job_postings: {bool(recent_jobs)}")
        print(f"  - hiring_urgency: {hiring_urgency}")

print(f"\n" + "=" * 80)
print(f"SUMMARY: {has_jobs}/{len(result.data)} companies have job-related data")
print("=" * 80)
