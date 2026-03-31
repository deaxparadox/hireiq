"""
Seed 10 test companies into Supabase - one from each hot sector.
"""

import os
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from supabase import create_client
from dotenv import load_dotenv
import pathlib

root_env = pathlib.Path(__file__).parent.parent.parent / ".env"
load_dotenv(root_env)

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY")  # Use service role to bypass RLS

if not SUPABASE_URL or not SUPABASE_KEY:
    print("ERROR: SUPABASE_URL and SUPABASE_KEY must be set")
    sys.exit(1)

supabase = create_client(SUPABASE_URL, SUPABASE_KEY)

# 10 companies - 1-2 per hot sector
COMPANIES = [
    # AI/ML
    {
        "name": "OpenAI",
        "description": "AI research company building safe AGI. Creators of GPT-4, ChatGPT, and DALL-E.",
        "website": "https://openai.com",
        "industries": ["Artificial Intelligence", "Machine Learning"],
        "company_type": "private",
        "employee_count": 2500,
        "founded": 2015,
        "location": "San Francisco, CA, USA",
        "work_env_type": "hybrid",
        "working_language": ["English"],
        "visa_sponsorship": "yes",
        "required_skills": ["Machine Learning", "Deep Learning", "Python"],
        "tech_stack": ["Python", "PyTorch", "Kubernetes"],
        "active_job_count": 45,
        "salary_ranges": {"min": 200000, "max": 500000, "currency": "USD"},
        "perks": ["Equity", "Health Insurance", "Unlimited PTO"],
        "revenue_band": "$1B+",
        "culture_keywords": ["innovation", "research-driven", "mission-focused"],
        "diversity_inclusion": {"initiatives": ["Women in AI"]},
        "funding_status": "Series F",
        "review_scores": {"overall": 4.5, "culture": 4.6, "compensation": 4.8},
    },
    # EV/Clean Energy
    {
        "name": "Tesla",
        "description": "Electric vehicles, energy storage, and solar. Leading the EV revolution.",
        "website": "https://tesla.com",
        "industries": ["Electric Vehicles", "Clean Energy"],
        "company_type": "public",
        "employee_count": 15000,
        "founded": 2003,
        "location": "Austin, TX, USA",
        "work_env_type": "onsite",
        "working_language": ["English"],
        "visa_sponsorship": "yes",
        "required_skills": ["Electrical Engineering", "Software", "Automotive"],
        "tech_stack": ["Python", "C++", "React"],
        "active_job_count": 200,
        "salary_ranges": {"min": 120000, "max": 300000, "currency": "USD"},
        "perks": ["Stock Options", "EV Discount", "Health Insurance"],
        "revenue_band": "$1B+",
        "culture_keywords": ["innovative", "fast-paced", "mission-driven"],
        "funding_status": "Public",
        "review_scores": {"overall": 3.8, "culture": 3.5, "compensation": 4.0},
    },
    # Fintech
    {
        "name": "Stripe",
        "description": "Financial infrastructure for the internet. Payments, billing, and financial services.",
        "website": "https://stripe.com",
        "industries": ["Fintech", "Payments"],
        "company_type": "private",
        "employee_count": 7500,
        "founded": 2010,
        "location": "San Francisco, CA, USA",
        "work_env_type": "remote",
        "working_language": ["English"],
        "visa_sponsorship": "yes",
        "required_skills": ["Ruby", "Go", "Distributed Systems"],
        "tech_stack": ["Ruby", "Go", "AWS", "PostgreSQL"],
        "active_job_count": 150,
        "salary_ranges": {"min": 180000, "max": 450000, "currency": "USD"},
        "perks": ["Equity", "Remote-first", "Learning Budget"],
        "revenue_band": "$1B+",
        "culture_keywords": ["developer-focused", "rigorous", "global"],
        "funding_status": "Series I",
        "review_scores": {"overall": 4.4, "culture": 4.5, "compensation": 4.6},
    },
    # Medtech
    {
        "name": "Moderna",
        "description": "mRNA technology company. Pioneer in mRNA vaccines and therapeutics.",
        "website": "https://modernatx.com",
        "industries": ["Biotech", "Pharmaceuticals"],
        "company_type": "public",
        "employee_count": 7500,
        "founded": 2010,
        "location": "Cambridge, MA, USA",
        "work_env_type": "hybrid",
        "working_language": ["English"],
        "visa_sponsorship": "yes",
        "required_skills": ["Molecular Biology", "Bioinformatics", "Clinical Research"],
        "tech_stack": ["Python", "R", "AWS"],
        "active_job_count": 150,
        "salary_ranges": {"min": 120000, "max": 300000, "currency": "USD"},
        "perks": ["Stock Options", "Health Insurance", "Research Freedom"],
        "revenue_band": "$1B+",
        "culture_keywords": ["scientific", "mission-driven", "innovative"],
        "funding_status": "Public",
        "review_scores": {"overall": 4.2, "culture": 4.3, "compensation": 4.4},
    },
    # Supply Chain
    {
        "name": "Flexport",
        "description": "Digital freight forwarder. Full-stack supply chain platform.",
        "website": "https://flexport.com",
        "industries": ["Supply Chain", "Logistics"],
        "company_type": "private",
        "employee_count": 7500,
        "founded": 2013,
        "location": "San Francisco, CA, USA",
        "work_env_type": "hybrid",
        "working_language": ["English"],
        "visa_sponsorship": "yes",
        "required_skills": ["Supply Chain", "Python", "Data"],
        "tech_stack": ["Python", "Go", "PostgreSQL", "AWS"],
        "active_job_count": 80,
        "salary_ranges": {"min": 130000, "max": 280000, "currency": "USD"},
        "perks": ["Equity", "Health Insurance", "Learning Budget"],
        "revenue_band": "$1B+",
        "culture_keywords": ["logistics", "global", "fast-paced"],
        "funding_status": "Series E",
        "review_scores": {"overall": 3.9, "culture": 4.0, "compensation": 3.9},
    },
    # Banking
    {
        "name": "Goldman Sachs",
        "description": "Global investment bank. Leading in M&A, trading, and asset management.",
        "website": "https://goldmansachs.com",
        "industries": ["Investment Banking", "Trading"],
        "company_type": "public",
        "employee_count": 15000,
        "founded": 1869,
        "location": "New York, NY, USA",
        "work_env_type": "hybrid",
        "working_language": ["English"],
        "visa_sponsorship": "yes",
        "required_skills": ["Finance", "Python", "Trading"],
        "tech_stack": ["Python", "Java", "AWS"],
        "active_job_count": 300,
        "salary_ranges": {"min": 150000, "max": 400000, "currency": "USD"},
        "perks": ["Bonus", "Health Insurance", "401k Match"],
        "revenue_band": "$1B+",
        "culture_keywords": ["prestigious", "demanding", "high-performance"],
        "funding_status": "Public",
        "review_scores": {"overall": 4.0, "culture": 3.7, "compensation": 4.5},
    },
    # Cybersecurity
    {
        "name": "CrowdStrike",
        "description": "Cloud-native endpoint security. AI-powered threat detection.",
        "website": "https://crowdstrike.com",
        "industries": ["Cybersecurity", "Cloud Security"],
        "company_type": "public",
        "employee_count": 7500,
        "founded": 2011,
        "location": "Austin, TX, USA",
        "work_env_type": "remote",
        "working_language": ["English"],
        "visa_sponsorship": "yes",
        "required_skills": ["Security", "Go", "Machine Learning"],
        "tech_stack": ["Go", "Python", "AWS", "Kafka"],
        "active_job_count": 120,
        "salary_ranges": {"min": 150000, "max": 350000, "currency": "USD"},
        "perks": ["Stock Options", "Remote Work", "Health Insurance"],
        "revenue_band": "$1B+",
        "culture_keywords": ["security", "remote", "fast-growth"],
        "funding_status": "Public",
        "review_scores": {"overall": 4.2, "culture": 4.3, "compensation": 4.3},
    },
    # Cloud/SaaS
    {
        "name": "Snowflake",
        "description": "Cloud data platform. Data warehousing and data sharing.",
        "website": "https://snowflake.com",
        "industries": ["Cloud", "Data Platform"],
        "company_type": "public",
        "employee_count": 7500,
        "founded": 2012,
        "location": "Bozeman, MT, USA",
        "work_env_type": "hybrid",
        "working_language": ["English"],
        "visa_sponsorship": "yes",
        "required_skills": ["SQL", "Python", "Data Engineering"],
        "tech_stack": ["Java", "Python", "AWS", "Azure"],
        "active_job_count": 150,
        "salary_ranges": {"min": 170000, "max": 400000, "currency": "USD"},
        "perks": ["Stock Options", "Health Insurance", "401k"],
        "revenue_band": "$1B+",
        "culture_keywords": ["data", "cloud", "high-performance"],
        "funding_status": "Public",
        "review_scores": {"overall": 4.1, "culture": 4.0, "compensation": 4.4},
    },
    # European Fintech
    {
        "name": "Adyen",
        "description": "Global payments platform for enterprise merchants.",
        "website": "https://adyen.com",
        "industries": ["Fintech", "Payments"],
        "company_type": "public",
        "employee_count": 2500,
        "founded": 2006,
        "location": "Amsterdam, Netherlands",
        "work_env_type": "hybrid",
        "working_language": ["English"],
        "visa_sponsorship": "yes",
        "required_skills": ["Java", "C++", "Payments"],
        "tech_stack": ["Java", "C++", "PostgreSQL"],
        "active_job_count": 65,
        "salary_ranges": {"min": 70000, "max": 180000, "currency": "EUR"},
        "perks": ["Stock Options", "Sabbatical", "Health Insurance"],
        "revenue_band": "$1B+",
        "culture_keywords": ["formula", "ownership", "craftsmanship"],
        "funding_status": "Public",
        "review_scores": {"overall": 4.3, "culture": 4.4, "compensation": 4.2},
    },
    # Developer Tools
    {
        "name": "Vercel",
        "description": "Frontend cloud platform. Creators of Next.js.",
        "website": "https://vercel.com",
        "industries": ["Cloud", "Developer Tools"],
        "company_type": "private",
        "employee_count": 750,
        "founded": 2015,
        "location": "San Francisco, CA, USA",
        "work_env_type": "remote",
        "working_language": ["English"],
        "visa_sponsorship": "yes",
        "required_skills": ["TypeScript", "React", "Next.js"],
        "tech_stack": ["TypeScript", "Go", "Rust", "AWS"],
        "active_job_count": 45,
        "salary_ranges": {"min": 170000, "max": 380000, "currency": "USD"},
        "perks": ["Equity", "Remote-first", "Health Insurance"],
        "revenue_band": "$50M-100M",
        "culture_keywords": ["developer", "frontend", "open-source"],
        "funding_status": "Series D",
        "review_scores": {"overall": 4.5, "culture": 4.7, "compensation": 4.4},
    },
]


def seed_companies():
    """Insert 10 test companies into Supabase."""
    print(f"Seeding {len(COMPANIES)} companies into Supabase...")

    now = datetime.now(timezone.utc).isoformat()

    success = 0
    for i, company in enumerate(COMPANIES):
        # Add metadata
        company["created_at"] = now
        company["updated_at"] = now
        company["data_sources"] = ["seed_script"]
        company["confidence_scores"] = {"overall": 0.9}

        try:
            result = supabase.table("companies").insert(company).execute()
            print(f"[{i+1}/{len(COMPANIES)}] ✓ {company['name']}")
            success += 1
        except (RuntimeError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; Supabase insert can fail for expected schema/shape issues.
            print(f"[{i+1}/{len(COMPANIES)}] ✗ {company['name']}: {e}")

    print(f"\nDone! Successfully seeded {success}/{len(COMPANIES)} companies.")


if __name__ == "__main__":
    seed_companies()
