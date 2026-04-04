"""Stress test: identify ontology passthrough gaps for real-world user inputs."""
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
os.chdir(os.path.join(os.path.dirname(__file__), '..'))

from core.ontology_cache import OntologyCache

cache = OntologyCache()
cache.load_all_ontologies()

TESTS = {
    "industry": [
        "tech", "IT", "SaaS", "B2B software", "enterprise software", "startups",
        "unicorns", "Big 4", "MBB", "FAANG", "MAANG", "Big Tech", "Web3", "crypto",
        "DeFi", "NFT", "gaming", "esports", "social media", "creator economy",
        "gig economy", "sharing economy", "ecommerce", "D2C", "marketplace",
        "cleantech", "climate", "impact", "social enterprise", "non-profit",
        "government", "public sector", "defense", "intel", "space",
        "biotech", "medtech", "healthtech", "femtech", "agritech", "foodtech",
        "fintech", "insurtech", "proptech", "edtech", "legaltech", "martech",
        "adtech", "regtech", "govtech", "deep tech", "hardware",
        "automotive", "pharma", "telecom", "media", "retail", "logistics",
        "real estate", "construction", "mining", "oil and gas", "energy",
        "renewable energy", "solar", "wind energy", "nuclear",
        "consulting", "professional services", "staffing", "recruiting",
        "hospitality", "travel", "aviation", "shipping", "defense tech",
    ],
    "profession": [
        "developer", "dev", "coder", "programmer", "engineer", "SWE", "SDE",
        "full stack", "frontend dev", "backend dev", "mobile dev", "iOS developer",
        "Android developer", "data engineer", "ML engineer", "AI researcher",
        "prompt engineer", "solutions architect", "cloud architect", "tech lead",
        "engineering manager", "VP Eng", "CTO", "founder", "co-founder", "CEO",
        "product person", "PMM", "growth", "growth hacker", "content creator",
        "influencer", "social media manager", "community manager", "DevRel",
        "sales engineer", "SE", "AE", "account exec", "BDR", "SDR",
        "recruiter", "talent acquisition", "HR business partner", "HRBP",
        "scrum master", "agile coach", "delivery manager",
        "data analyst", "business analyst", "data scientist", "statistician",
        "QA engineer", "QA", "SDET", "test engineer", "automation engineer",
        "security engineer", "penetration tester", "SOC analyst",
        "network engineer", "sysadmin", "system administrator",
        "database administrator", "DBA", "site reliability engineer", "SRE",
        "technical writer", "UX researcher", "UX designer", "UI designer",
        "product designer", "graphic designer", "motion designer",
        "project manager", "program manager", "TPM", "chief of staff",
        "management consultant", "strategy consultant", "associate",
        "investment banker", "trader", "quant", "portfolio manager",
        "financial analyst", "accountant", "auditor", "tax specialist",
        "lawyer", "attorney", "paralegal", "legal counsel",
        "doctor", "nurse", "pharmacist", "clinical researcher",
        "teacher", "professor", "instructional designer",
        "copywriter", "content writer", "journalist", "editor",
        "marketing manager", "brand manager", "digital marketer", "SEO specialist",
        "customer success manager", "account manager", "customer support",
        "operations manager", "supply chain manager", "procurement",
        "civil engineer", "mechanical engineer", "electrical engineer",
        "chemical engineer", "biomedical engineer", "aerospace engineer",
    ],
    "skill": [
        "Python", "JS", "TS", "Go", "Rust", "Java", "C++", "C#", "Ruby",
        "React", "Vue", "Angular", "Next.js", "Svelte", "Tailwind",
        "AWS", "GCP", "Azure", "Docker", "K8s", "Terraform",
        "SQL", "NoSQL", "Mongo", "Redis", "Postgres", "MySQL",
        "LLMs", "GPT", "Claude API", "LangChain", "vector DB", "RAG",
        "Figma", "Photoshop", "Illustrator", "After Effects",
        "Excel", "PowerPoint", "Tableau", "Power BI", "Looker",
        "Jira", "Confluence", "Notion", "Linear", "Asana",
        "Git", "CI/CD", "GitHub Actions", "Jenkins",
        "Kafka", "Spark", "Airflow", "dbt", "Snowflake",
        "Kubernetes", "Helm", "Prometheus", "Grafana", "Datadog",
        "TensorFlow", "PyTorch", "scikit-learn", "pandas", "NumPy",
        "Spring Boot", "Django", "Flask", "FastAPI", "Express",
        "GraphQL", "REST API", "gRPC", "WebSocket",
        "Selenium", "Cypress", "Playwright",
        "Agile", "Scrum", "Kanban", "Lean",
        "leadership", "communication", "problem solving", "teamwork",
        "project management", "stakeholder management", "negotiation",
        "machine learning", "deep learning", "NLP", "computer vision",
        "data analysis", "data visualization", "statistical analysis",
        "product management", "user research", "A/B testing",
        "financial modeling", "valuation", "risk management",
        "salesforce", "hubspot", "marketo",
    ],
    "education": [
        "CS degree", "computer science", "comp sci", "EE", "math degree",
        "MBA", "business school", "law degree", "JD", "medical school", "MD",
        "PhD in AI", "masters in data science", "bootcamp grad",
        "self-taught developer", "liberal arts", "humanities",
        "economics", "finance", "accounting", "marketing",
        "psychology", "sociology", "political science", "philosophy",
        "biology", "chemistry", "physics", "mathematics",
        "statistics", "applied mathematics", "pure mathematics",
        "information systems", "information technology", "MIS",
        "electrical engineering", "mechanical engineering", "civil engineering",
        "chemical engineering", "biomedical engineering", "industrial engineering",
        "architecture", "urban planning", "environmental science",
        "communications", "journalism", "media studies",
        "graphic design", "fine arts", "music", "film studies",
        "nursing", "public health", "nutrition",
        "education", "teaching", "special education",
        "international relations", "public policy", "public administration",
        "data science", "artificial intelligence", "cybersecurity",
        "software engineering", "computer engineering",
    ],
    "location": [
        "SF", "NYC", "LA", "Austin", "Seattle", "Boston", "Denver", "Miami",
        "London", "Berlin", "Amsterdam", "Paris", "Dublin", "Zurich",
        "Bangalore", "Hyderabad", "Singapore", "Tokyo", "Sydney",
        "Toronto", "Vancouver", "remote", "anywhere", "hybrid",
        "DACH", "Nordics", "LATAM", "APAC", "EMEA",
        "Chicago", "Dallas", "Houston", "Atlanta", "Phoenix",
        "Portland", "Minneapolis", "Raleigh", "Nashville", "Charlotte",
        "San Diego", "Pittsburgh", "Detroit", "Philadelphia", "DC",
        "Munich", "Hamburg", "Frankfurt", "Barcelona", "Madrid",
        "Milan", "Rome", "Lisbon", "Stockholm", "Copenhagen",
        "Oslo", "Helsinki", "Warsaw", "Prague", "Budapest",
        "Vienna", "Brussels", "Edinburgh", "Manchester", "Tel Aviv",
        "Dubai", "Riyadh", "Shanghai", "Beijing", "Shenzhen",
        "Seoul", "Taipei", "Bangkok", "Jakarta", "Ho Chi Minh City",
        "Melbourne", "Auckland", "Sao Paulo", "Mexico City", "Bogota",
        "Lagos", "Nairobi", "Cape Town", "Cairo",
        "Pune", "Chennai", "Gurugram", "Noida", "Kolkata",
        "Bay Area", "Silicon Valley", "New York", "Los Angeles",
        "work from home", "WFH", "distributed",
    ],
}

print("=" * 80)
print("ONTOLOGY STRESS TEST — REAL-WORLD USER INPUTS")
print("=" * 80)

all_gaps = {}
total_tested = 0
total_matched = 0

for ontology_type, terms in TESTS.items():
    matched = []
    passthrough = []

    for term in terms:
        result = cache.lookup_term(term, ontology_type)
        total_tested += 1
        if result:
            matched.append((term, result.get('canonical', ''), result.get('method', ''), result.get('confidence', 0)))
            total_matched += 1
        else:
            passthrough.append(term)

    all_gaps[ontology_type] = passthrough

    print(f"\n{'─' * 60}")
    print(f"  {ontology_type.upper()}: {len(matched)}/{len(terms)} matched ({100*len(matched)/len(terms):.0f}%)")
    print(f"{'─' * 60}")

    if passthrough:
        print(f"  PASSTHROUGH ({len(passthrough)}):")
        for t in passthrough:
            print(f"    ✗ \"{t}\"")

    if matched:
        print(f"\n  MATCHED ({len(matched)}):")
        for term, canonical, method, conf in matched:
            flag = "" if term.lower() == canonical.lower() else f" → {canonical}"
            print(f"    ✓ \"{term}\"{flag} [{method}, {conf:.2f}]")

print(f"\n{'=' * 80}")
print(f"OVERALL: {total_matched}/{total_tested} matched ({100*total_matched/total_tested:.1f}%)")
print(f"GAPS: {total_tested - total_matched} terms need fixing")
print(f"{'=' * 80}")

print("\n\nGAP SUMMARY BY TYPE:")
for ontology_type, gaps in all_gaps.items():
    if gaps:
        print(f"\n{ontology_type}: {len(gaps)} gaps")
        for g in gaps:
            print(f"  - \"{g}\"")
