"""
Seed Test Data for Golden Journey Tests

Seeds minimal test data into Supabase for golden journey test validation:
- 3 fintech companies in Amsterdam
- 2 medical device companies in Germany
- 2 recruiters in London
"""

import os
from supabase import create_client, Client
from dotenv import load_dotenv

load_dotenv()

# Supabase connection
SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_ANON_KEY = os.getenv("SUPABASE_ANON_KEY")

if not SUPABASE_URL or not SUPABASE_ANON_KEY:
    raise ValueError("SUPABASE_URL and SUPABASE_ANON_KEY must be set in .env")

supabase: Client = create_client(SUPABASE_URL, SUPABASE_ANON_KEY)

# Test data
FINTECH_AMSTERDAM = [
    {
        "name": "PayFlow Netherlands",
        "industries": ["Financial Technology", "Payments"],
        "location": "Amsterdam, Netherlands",
        "description": "Leading payment processing platform in Europe",
        "website": "https://payflow.example.com",
        "flexibility": "remote",
        "employee_count": 350,
        "founded": 2015,
    },
    {
        "name": "CryptoVault Amsterdam",
        "industries": ["Financial Technology", "Cryptocurrency"],
        "location": "Amsterdam, Netherlands",
        "description": "Secure cryptocurrency exchange and wallet provider",
        "website": "https://cryptovault.example.com",
        "flexibility": "hybrid",
        "employee_count": 120,
        "founded": 2017,
    },
    {
        "name": "FinanceAI Solutions",
        "industries": ["Financial Technology", "Artificial Intelligence"],
        "location": "Amsterdam, Netherlands",
        "description": "AI-powered financial analytics for SMEs",
        "website": "https://financeai.example.com",
        "flexibility": "onsite",
        "employee_count": 35,
        "founded": 2019,
    },
]

MEDICAL_DEVICE_GERMANY = [
    {
        "name": "MediTech Munich",
        "industries": ["Medical Devices", "Healthcare"],
        "location": "Munich, Germany",
        "description": "Precision surgical instruments and devices",
        "website": "https://meditech-munich.example.com",
        "flexibility": "onsite",
        "employee_count": 750,
        "founded": 2005,
    },
    {
        "name": "BioScan Berlin",
        "industries": ["Medical Devices", "Diagnostic Equipment"],
        "location": "Berlin, Germany",
        "description": "Advanced diagnostic imaging equipment",
        "website": "https://bioscan.example.com",
        "flexibility": "hybrid",
        "employee_count": 400,
        "founded": 2010,
    },
]

RECRUITERS_LONDON = [
    {
        "name": "TechRecruit London",
        "industries": ["Staffing and Recruiting", "Technology"],
        "location": "London, United Kingdom",
        "description": "Specialized fintech recruitment agency",
        "website": "https://techrecruit.example.com",
        "flexibility": "remote",
        "employee_count": 25,
        "founded": 2012,
    },
    {
        "name": "Executive Search Partners",
        "industries": ["Staffing and Recruiting", "Executive Search"],
        "location": "London, United Kingdom",
        "description": "C-level executive recruitment for tech companies",
        "website": "https://execsearch.example.com",
        "flexibility": "hybrid",
        "employee_count": 80,
        "founded": 2008,
    },
]


def seed_companies():
    """Seed test companies into Supabase."""
    print("🌱 Seeding test data into Supabase...")

    all_companies = FINTECH_AMSTERDAM + MEDICAL_DEVICE_GERMANY + RECRUITERS_LONDON

    try:
        # Check if companies already exist
        existing = supabase.table("companies").select("name").execute()
        existing_names = {c["name"] for c in existing.data} if existing.data else set()

        # Filter out companies that already exist
        new_companies = [c for c in all_companies if c["name"] not in existing_names]

        if not new_companies:
            print("✅ All test companies already exist in database")
            return

        # Insert new companies
        result = supabase.table("companies").insert(new_companies).execute()

        print(f"✅ Seeded {len(new_companies)} companies:")
        print(f"   - {len([c for c in new_companies if 'Financial Technology' in c['industries']])} fintech in Amsterdam")
        print(f"   - {len([c for c in new_companies if 'Medical Devices' in c['industries']])} medical device in Germany")
        print(f"   - {len([c for c in new_companies if 'Staffing and Recruiting' in c['industries']])} recruiters in London")

    except Exception as e:
        print(f"❌ Error seeding data: {e}")
        raise


def verify_seed():
    """Verify seeded data exists."""
    print("\n🔍 Verifying seeded data...")

    try:
        # Check fintech in Amsterdam (industries is an array, so use contains)
        fintech = supabase.table("companies").select("*").contains("industries", ["Financial Technology"]).ilike("location", "%Amsterdam%").execute()
        print(f"✅ Found {len(fintech.data)} fintech companies in Amsterdam")

        # Check medical device in Germany
        medical = supabase.table("companies").select("*").contains("industries", ["Medical Devices"]).ilike("location", "%Germany%").execute()
        print(f"✅ Found {len(medical.data)} medical device companies in Germany")

        # Check recruiters in London
        recruiters = supabase.table("companies").select("*").contains("industries", ["Staffing and Recruiting"]).ilike("location", "%London%").execute()
        print(f"✅ Found {len(recruiters.data)} recruiters in London")

        print("\n✅ Database ready for golden journey tests!")
        print("   Run: DATABASE_SEEDED=1 pytest test_golden_journeys.py -v")

    except Exception as e:
        print(f"❌ Error verifying data: {e}")
        raise


if __name__ == "__main__":
    seed_companies()
    verify_seed()
