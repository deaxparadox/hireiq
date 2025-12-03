#!/usr/bin/env python3
"""
Direct Supabase query test to check if companies exist
"""

import os
from supabase import create_client, Client

# Load env
from dotenv import load_dotenv
load_dotenv()

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_ANON_KEY")

if not SUPABASE_URL or not SUPABASE_KEY:
    print("❌ Supabase credentials not found in .env")
    exit(1)

client: Client = create_client(SUPABASE_URL, SUPABASE_KEY)

print("=" * 60)
print("SUPABASE DIRECT QUERY TEST")
print("=" * 60)

# Test 1: Get total count of companies
print("\n1. Total companies in database:")
result = client.table("companies").select("*", count="exact").limit(1).execute()
print(f"   Total: {result.count} companies")

# Test 2: Get first 5 companies
print("\n2. First 5 companies:")
result = client.table("companies").select("name,location,industries").limit(5).execute()
for i, company in enumerate(result.data, 1):
    print(f"   {i}. {company.get('name')} - {company.get('location')}")
    print(f"      Industries: {company.get('industries')}")

# Test 3: Search for Amsterdam companies (any industry)
print("\n3. Amsterdam companies (any industry):")
result = client.table("companies").select("name,location,industries").ilike("location", "%Amsterdam%").limit(5).execute()
print(f"   Found: {len(result.data)} companies")
for company in result.data:
    print(f"   - {company.get('name')} ({company.get('industries')})")

# Test 4: Search for fintech companies (any location)
print("\n4. Fintech companies (any location):")
# Try multiple industry field searches
result = client.table("companies").select("name,location,industries").or_(
    "name.ilike.%fintech%,description.ilike.%fintech%,industries.cs.{Financial Technology},industries.cs.{Fintech},industries.cs.{fintech}"
).limit(5).execute()
print(f"   Found: {len(result.data)} companies")
for company in result.data:
    print(f"   - {company.get('name')} - {company.get('location')} ({company.get('industries')})")

# Test 5: EXACT QUERY FROM APPLICATION (fintech + Amsterdam)
print("\n5. Fintech companies in Amsterdam (EXACT APP QUERY):")
result = client.table("companies").select("name,location,industries").or_(
    "name.ilike.%Financial Technology%,description.ilike.%Financial Technology%,industries.cs.{Financial Technology},industries.cs.{financial technology},industries.cs.{Fintech}"
).or_(
    "location.ilike.%Amsterdam%,location.ilike.%Haarlem%,location.ilike.%Almere%"
).limit(10).execute()
print(f"   Found: {len(result.data)} companies")
for company in result.data:
    print(f"   - {company.get('name')} - {company.get('location')}")
    print(f"     Industries: {company.get('industries')}")

print("\n" + "=" * 60)
print("TEST COMPLETE")
print("=" * 60)
