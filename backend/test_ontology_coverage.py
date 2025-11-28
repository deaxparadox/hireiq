#!/usr/bin/env python3
"""
Comprehensive Ontology Coverage Test Suite
==========================================

This test suite validates that our ontologies cover common real-world user queries
similar to how Google's Knowledge Graph covers entities comprehensively.

Tests cover:
1. Industries - Common industry terms users would search for
2. Locations - Cities, regions, countries, and work arrangements
3. Skills - Technical and soft skills with common variations
4. Professions - Job titles and role variations
5. Education - Degrees, fields of study, certifications

Run: python test_ontology_coverage.py
"""

import json
import os
from typing import Dict, List, Set, Tuple
from collections import defaultdict

# Change to backend directory
os.chdir(os.path.dirname(os.path.abspath(__file__)))


# =============================================================================
# COMMON USER QUERY TERMS - Based on real search patterns
# =============================================================================

# Industries that users commonly search for
COMMON_INDUSTRY_QUERIES = [
    # Tech sectors
    "tech", "technology", "software", "saas", "paas", "iaas",
    "ai", "artificial intelligence", "machine learning", "ml", "deep learning",
    "data", "big data", "analytics", "data science",
    "cloud", "cloud computing", "aws", "azure", "gcp",
    "cybersecurity", "security", "infosec", "information security",
    "fintech", "financial technology", "payments", "banking tech",
    "healthtech", "health tech", "medtech", "digital health", "biotech",
    "edtech", "education technology", "e-learning",
    "proptech", "real estate tech", "construction tech",
    "insurtech", "insurance technology",
    "regtech", "regulatory technology",
    "legaltech", "legal technology",
    "hrtech", "hr technology", "people tech",
    "martech", "marketing technology", "adtech",
    "cleantech", "clean technology", "greentech", "green tech",
    "agtech", "agriculture technology", "foodtech", "food tech",

    # Hardware/Manufacturing
    "semiconductor", "semiconductors", "chips", "chipmaker",
    "hardware", "electronics", "consumer electronics",
    "ev", "electric vehicles", "electric cars", "automotive",
    "robotics", "automation", "manufacturing",
    "aerospace", "space", "defense",
    "iot", "internet of things", "embedded systems",

    # Traditional industries
    "finance", "financial services", "banking", "investment",
    "consulting", "management consulting", "strategy consulting",
    "healthcare", "health", "pharma", "pharmaceutical",
    "retail", "e-commerce", "ecommerce", "commerce",
    "media", "entertainment", "gaming", "games",
    "telecom", "telecommunications", "telco",
    "energy", "oil", "gas", "renewable", "solar", "wind",
    "logistics", "supply chain", "transportation",
    "real estate", "property", "construction",
    "insurance", "legal", "law",
    "education", "academia", "research",
    "nonprofit", "non-profit", "ngo",
    "government", "public sector", "govtech",

    # Business models
    "startup", "startups", "scaleup", "unicorn",
    "enterprise", "b2b", "b2c", "saas", "marketplace",
    "platform", "api", "developer tools", "devtools",

    # Emerging sectors
    "web3", "blockchain", "crypto", "cryptocurrency", "defi",
    "metaverse", "vr", "ar", "xr", "virtual reality", "augmented reality",
    "quantum", "quantum computing",
    "nft", "nfts",
]

# Locations users commonly search for
COMMON_LOCATION_QUERIES = [
    # US Cities
    "san francisco", "sf", "bay area", "silicon valley",
    "new york", "nyc", "manhattan", "brooklyn",
    "los angeles", "la", "socal",
    "seattle", "boston", "austin", "denver", "chicago",
    "miami", "atlanta", "washington dc", "dc",
    "san diego", "portland", "phoenix", "dallas",
    "raleigh", "charlotte", "minneapolis", "detroit",

    # US Regions/States
    "california", "texas", "new york state", "florida",
    "east coast", "west coast", "midwest", "south",

    # Europe
    "london", "uk", "united kingdom", "england",
    "berlin", "munich", "germany",
    "amsterdam", "netherlands", "holland",
    "paris", "france",
    "dublin", "ireland",
    "stockholm", "sweden",
    "zurich", "switzerland",
    "barcelona", "madrid", "spain",
    "lisbon", "portugal",
    "milan", "italy",
    "vienna", "austria",
    "copenhagen", "denmark",
    "oslo", "norway",
    "helsinki", "finland",
    "prague", "czech republic",
    "warsaw", "poland",
    "brussels", "belgium",
    "eindhoven", "rotterdam", "the hague",

    # Asia Pacific
    "singapore",
    "tokyo", "japan",
    "bangalore", "bengaluru", "mumbai", "delhi", "india", "hyderabad",
    "sydney", "melbourne", "australia",
    "hong kong",
    "seoul", "south korea",
    "shanghai", "beijing", "shenzhen", "china",
    "taipei", "taiwan",

    # Canada
    "toronto", "vancouver", "montreal", "canada",

    # Middle East
    "dubai", "uae", "abu dhabi",
    "tel aviv", "israel",

    # Latin America
    "sao paulo", "brazil",
    "mexico city", "mexico",
    "buenos aires", "argentina",

    # Work arrangements
    "remote", "remote work", "work from home", "wfh",
    "hybrid", "onsite", "on-site", "in-office",
    "anywhere", "global", "worldwide", "international",
    "distributed", "fully remote",

    # Regions
    "emea", "apac", "latam", "north america", "europe", "asia",
]

# Skills users commonly have or search for
COMMON_SKILL_QUERIES = [
    # Programming Languages
    "python", "python3", "javascript", "js", "typescript", "ts",
    "java", "c++", "cpp", "c#", "csharp", "c",
    "go", "golang", "rust", "ruby", "php", "swift", "kotlin",
    "scala", "r", "matlab", "perl", "bash", "shell",
    "sql", "nosql", "html", "css", "sass", "less",

    # Frameworks & Libraries
    "react", "reactjs", "react.js", "angular", "vue", "vuejs", "vue.js",
    "node", "nodejs", "node.js", "express", "expressjs",
    "django", "flask", "fastapi", "spring", "spring boot",
    "rails", "ruby on rails", "laravel", ".net", "dotnet",
    "next.js", "nextjs", "nuxt", "gatsby", "svelte",

    # Data & ML
    "tensorflow", "pytorch", "keras", "scikit-learn", "sklearn",
    "pandas", "numpy", "scipy", "matplotlib",
    "spark", "pyspark", "hadoop", "hive", "kafka",
    "airflow", "dbt", "snowflake", "databricks", "redshift",
    "tableau", "power bi", "looker", "metabase",
    "nlp", "natural language processing", "computer vision", "cv",
    "llm", "large language models", "gpt", "transformers",

    # Cloud & DevOps
    "aws", "amazon web services", "azure", "gcp", "google cloud",
    "docker", "kubernetes", "k8s", "terraform", "ansible",
    "jenkins", "ci/cd", "cicd", "github actions", "gitlab ci",
    "linux", "unix", "windows server",
    "nginx", "apache", "load balancing",

    # Databases
    "postgresql", "postgres", "mysql", "mongodb", "redis",
    "elasticsearch", "cassandra", "dynamodb", "oracle",
    "sql server", "sqlite", "neo4j", "graphql",

    # Mobile
    "ios", "android", "react native", "flutter", "xamarin",
    "swift", "objective-c", "kotlin",

    # Design
    "figma", "sketch", "adobe xd", "photoshop", "illustrator",
    "ui design", "ux design", "ui/ux", "product design",
    "wireframing", "prototyping", "user research",

    # Soft Skills
    "leadership", "management", "communication", "presentation",
    "problem solving", "critical thinking", "analytical",
    "teamwork", "collaboration", "agile", "scrum",
    "project management", "product management", "stakeholder management",
    "negotiation", "conflict resolution", "mentoring",

    # Business Skills
    "excel", "powerpoint", "word", "google sheets",
    "salesforce", "hubspot", "jira", "confluence",
    "data analysis", "business analysis", "financial modeling",
    "strategy", "consulting", "client management",
]

# Professions/Job titles users search for
COMMON_PROFESSION_QUERIES = [
    # Engineering
    "software engineer", "software developer", "swe", "sde",
    "frontend engineer", "front-end developer", "frontend developer",
    "backend engineer", "back-end developer", "backend developer",
    "fullstack engineer", "full-stack developer", "fullstack developer",
    "mobile engineer", "mobile developer", "ios developer", "android developer",
    "devops engineer", "sre", "site reliability engineer", "platform engineer",
    "cloud engineer", "infrastructure engineer", "systems engineer",
    "qa engineer", "test engineer", "sdet", "quality assurance",
    "security engineer", "cybersecurity engineer", "infosec engineer",
    "embedded engineer", "firmware engineer", "hardware engineer",

    # Data
    "data scientist", "data analyst", "business analyst",
    "data engineer", "analytics engineer", "bi developer",
    "machine learning engineer", "ml engineer", "ai engineer",
    "research scientist", "applied scientist", "research engineer",

    # Product & Design
    "product manager", "pm", "product owner", "po",
    "program manager", "technical program manager", "tpm",
    "ux designer", "ui designer", "product designer", "ux researcher",
    "graphic designer", "visual designer", "interaction designer",

    # Management
    "engineering manager", "em", "tech lead", "team lead",
    "director of engineering", "vp engineering", "vp of engineering",
    "cto", "chief technology officer", "cio",
    "head of product", "vp product", "cpo",

    # Business
    "consultant", "management consultant", "strategy consultant",
    "business development", "bd", "sales engineer", "solutions architect",
    "account executive", "ae", "account manager", "customer success",
    "marketing manager", "growth manager", "product marketing",

    # Other tech roles
    "technical writer", "developer advocate", "developer relations", "devrel",
    "scrum master", "agile coach", "project manager",
    "solutions engineer", "pre-sales engineer", "implementation engineer",
]

# Education fields and degrees
COMMON_EDUCATION_QUERIES = [
    # Degrees
    "bachelor", "bachelors", "bs", "ba", "bsc",
    "master", "masters", "ms", "ma", "msc", "mba",
    "phd", "doctorate", "doctoral",
    "associate", "associates",
    "bootcamp", "coding bootcamp", "certificate", "certification",

    # Fields
    "computer science", "cs", "software engineering",
    "electrical engineering", "ee", "ece",
    "mechanical engineering", "me",
    "data science", "machine learning", "artificial intelligence",
    "information technology", "it", "information systems", "mis",
    "mathematics", "math", "statistics", "applied math",
    "physics", "chemistry", "biology",
    "business", "finance", "economics", "accounting",
    "marketing", "management", "mba",
    "design", "graphic design", "industrial design", "hci",
    "psychology", "cognitive science",

    # Schools (top tech employers recruit from)
    "stanford", "mit", "berkeley", "cmu", "carnegie mellon",
    "harvard", "princeton", "yale", "cornell", "columbia",
    "caltech", "georgia tech", "university of washington",
    "uiuc", "university of michigan", "ut austin",
    "oxford", "cambridge", "imperial", "eth zurich",
    "iit", "iisc", "bits", "nit",
]


# =============================================================================
# TEST FUNCTIONS
# =============================================================================

def load_ontology(filename: str) -> dict:
    """Load an ontology file"""
    filepath = f"ontologies/{filename}"
    if not os.path.exists(filepath):
        print(f"  WARNING: {filepath} not found")
        return {}
    with open(filepath, 'r') as f:
        return json.load(f)


def build_industry_lookup(data: dict) -> Dict[str, str]:
    """Build a lookup from all industry terms to canonical names"""
    lookup = {}

    # Main industries
    for sector_key, sector in data.get('industries', {}).items():
        canonical = sector.get('canonical_name', sector_key)
        lookup[sector_key.lower()] = canonical
        for syn in sector.get('synonyms', []):
            lookup[syn.lower()] = canonical
        for kw in sector.get('keywords', []):
            lookup[kw.lower()] = canonical

        # Subcategories
        for subcat_key, subcat in sector.get('subcategories', {}).items():
            subcat_canonical = subcat.get('canonical_name', subcat_key)
            lookup[subcat_key.lower()] = subcat_canonical
            for syn in subcat.get('synonyms', []):
                lookup[syn.lower()] = subcat_canonical
            for kw in subcat.get('keywords', []):
                lookup[kw.lower()] = subcat_canonical

    # Cross-sector themes
    for theme_key, theme in data.get('cross_sector_themes', {}).items():
        canonical = theme.get('canonical_name', theme_key)
        lookup[theme_key.lower()] = canonical
        for syn in theme.get('synonyms', []):
            lookup[syn.lower()] = canonical
        for kw in theme.get('keywords', []):
            lookup[kw.lower()] = canonical

        # Theme subcategories
        for subcat_key, subcat in theme.get('subcategories', {}).items():
            subcat_canonical = subcat.get('canonical_name', subcat_key)
            lookup[subcat_key.lower()] = subcat_canonical
            for syn in subcat.get('synonyms', []):
                lookup[syn.lower()] = subcat_canonical

    # Emerging sectors
    for sector_key, sector in data.get('emerging_sectors', {}).items():
        canonical = sector.get('canonical_name', sector_key)
        lookup[sector_key.lower()] = canonical
        for syn in sector.get('synonyms', []):
            lookup[syn.lower()] = canonical

        for subcat_key, subcat in sector.get('subcategories', {}).items():
            subcat_canonical = subcat.get('canonical_name', subcat_key)
            lookup[subcat_key.lower()] = subcat_canonical
            for syn in subcat.get('synonyms', []):
                lookup[syn.lower()] = subcat_canonical

    return lookup


def build_location_lookup(data: dict) -> Dict[str, str]:
    """Build a lookup from all location terms to canonical names"""
    lookup = {}

    # Countries and regions
    for country_key, country in data.get('locations', {}).items():
        # Country level
        lookup[country_key.lower()] = country.get('canonical_name', country_key)
        for syn in country.get('synonyms', []):
            lookup[syn.lower()] = country.get('canonical_name', country_key)

        # Regions within country
        for region_key, region in country.get('regions', {}).items():
            canonical = region.get('canonical_name', region_key)
            lookup[region_key.lower()] = canonical
            for syn in region.get('synonyms', []):
                lookup[syn.lower()] = canonical

            # Cities within region
            for city in region.get('cities', []):
                if isinstance(city, str):
                    lookup[city.lower()] = canonical
                elif isinstance(city, dict):
                    city_name = city.get('name', '')
                    lookup[city_name.lower()] = canonical
                    for syn in city.get('synonyms', []):
                        lookup[syn.lower()] = canonical

    # Cross-location themes (remote, hybrid, etc.)
    for theme_key, theme in data.get('cross_location_themes', {}).items():
        canonical = theme.get('canonical_name', theme_key)
        lookup[theme_key.lower()] = canonical
        for syn in theme.get('synonyms', []):
            lookup[syn.lower()] = canonical

    # Global regions
    for region_key, region in data.get('global_regions', {}).items():
        canonical = region.get('canonical_name', region_key)
        lookup[region_key.lower()] = canonical
        for syn in region.get('synonyms', []):
            lookup[syn.lower()] = canonical

    return lookup


def build_skill_lookup(data: dict) -> Dict[str, str]:
    """Build a lookup from all skill terms to canonical names"""
    lookup = {}

    for cat_key, category in data.get('categories', {}).items():
        for subcat_key, subcategory in category.get('subcategories', {}).items():
            for skill in subcategory.get('skills', []):
                name = skill.get('name', '')
                lookup[name.lower()] = name
                for syn in skill.get('synonyms', []):
                    lookup[syn.lower()] = name

    return lookup


def build_profession_lookup(data: dict) -> Dict[str, str]:
    """Build a lookup from all profession terms to canonical names"""
    lookup = {}

    for major_key, major in data.get('professions', {}).items():
        canonical = major.get('canonical_name', major_key)
        lookup[major_key.lower()] = canonical
        for syn in major.get('synonyms', []):
            lookup[syn.lower()] = canonical

        for subcat_key, subcat in major.get('subcategories', {}).items():
            subcat_canonical = subcat.get('canonical_name', subcat_key)
            lookup[subcat_key.lower()] = subcat_canonical
            for syn in subcat.get('synonyms', []):
                lookup[syn.lower()] = subcat_canonical

            # Niches
            for niche_key, niche in subcat.get('niches', {}).items():
                niche_canonical = niche.get('canonical_name', niche_key)
                lookup[niche_key.lower()] = niche_canonical
                for syn in niche.get('synonyms', []):
                    lookup[syn.lower()] = niche_canonical

    return lookup


def test_coverage(lookup: Dict[str, str], queries: List[str], category: str) -> Tuple[List[str], List[str], float]:
    """Test which queries are covered and which are missing"""
    covered = []
    missing = []

    for query in queries:
        query_lower = query.lower()
        if query_lower in lookup:
            covered.append(query)
        else:
            missing.append(query)

    coverage_rate = len(covered) / len(queries) * 100 if queries else 0
    return covered, missing, coverage_rate


def print_section(title: str):
    print(f"\n{'='*70}")
    print(f"  {title}")
    print(f"{'='*70}")


def print_results(category: str, covered: List[str], missing: List[str], coverage_rate: float):
    """Print test results for a category"""
    print(f"\n  {category} Coverage: {coverage_rate:.1f}% ({len(covered)}/{len(covered)+len(missing)})")

    if missing:
        print(f"\n  MISSING TERMS ({len(missing)}):")
        # Group missing terms for readability
        for i in range(0, len(missing), 5):
            chunk = missing[i:i+5]
            print(f"    {', '.join(chunk)}")
    else:
        print("  All terms covered!")


def generate_fix_suggestions(category: str, missing: List[str], lookup: Dict[str, str]) -> List[Dict]:
    """Generate suggestions for fixing missing terms"""
    suggestions = []

    for term in missing:
        # Try to find similar existing terms
        similar = []
        term_lower = term.lower()
        for existing in lookup.keys():
            # Check for partial matches
            if term_lower in existing or existing in term_lower:
                similar.append(existing)
            # Check for word overlap
            term_words = set(term_lower.split())
            existing_words = set(existing.split())
            if term_words & existing_words:
                similar.append(existing)

        similar = list(set(similar))[:3]  # Top 3 similar

        suggestions.append({
            'term': term,
            'similar_existing': similar,
            'suggestion': f"Add '{term}' as synonym to existing category" if similar else f"Create new entry for '{term}'"
        })

    return suggestions


# =============================================================================
# MAIN TEST RUNNER
# =============================================================================

def run_comprehensive_tests():
    """Run all coverage tests"""
    print("="*70)
    print("  COMPREHENSIVE ONTOLOGY COVERAGE TEST")
    print("  Testing against common real-world user queries")
    print("="*70)

    results = {}
    all_missing = {}

    # Test Industries
    print_section("INDUSTRY COVERAGE")
    industries_data = load_ontology('industries.json')
    industry_lookup = build_industry_lookup(industries_data)
    print(f"  Total industry terms in ontology: {len(industry_lookup)}")

    covered, missing, rate = test_coverage(industry_lookup, COMMON_INDUSTRY_QUERIES, "Industries")
    print_results("Industries", covered, missing, rate)
    results['industries'] = rate
    all_missing['industries'] = missing

    # Test Locations
    print_section("LOCATION COVERAGE")
    locations_data = load_ontology('locations.json')
    location_lookup = build_location_lookup(locations_data)
    print(f"  Total location terms in ontology: {len(location_lookup)}")

    covered, missing, rate = test_coverage(location_lookup, COMMON_LOCATION_QUERIES, "Locations")
    print_results("Locations", covered, missing, rate)
    results['locations'] = rate
    all_missing['locations'] = missing

    # Test Skills
    print_section("SKILL COVERAGE")
    skills_data = load_ontology('skills.json')
    skill_lookup = build_skill_lookup(skills_data)
    print(f"  Total skill terms in ontology: {len(skill_lookup)}")

    covered, missing, rate = test_coverage(skill_lookup, COMMON_SKILL_QUERIES, "Skills")
    print_results("Skills", covered, missing, rate)
    results['skills'] = rate
    all_missing['skills'] = missing

    # Test Professions
    print_section("PROFESSION COVERAGE")
    professions_data = load_ontology('professions.json')
    profession_lookup = build_profession_lookup(professions_data)
    print(f"  Total profession terms in ontology: {len(profession_lookup)}")

    covered, missing, rate = test_coverage(profession_lookup, COMMON_PROFESSION_QUERIES, "Professions")
    print_results("Professions", covered, missing, rate)
    results['professions'] = rate
    all_missing['professions'] = missing

    # Summary
    print_section("COVERAGE SUMMARY")
    overall_rate = sum(results.values()) / len(results)

    for category, rate in results.items():
        status = "PASS" if rate >= 80 else "WARN" if rate >= 60 else "FAIL"
        icon = "+" if rate >= 80 else "~" if rate >= 60 else "-"
        print(f"  [{icon}] {category.title()}: {rate:.1f}%")

    print(f"\n  Overall Coverage: {overall_rate:.1f}%")

    # Target coverage recommendation
    print(f"\n  TARGET: 90%+ coverage for production-ready ontologies")

    if overall_rate < 90:
        print("\n  RECOMMENDED ACTIONS:")
        total_missing = sum(len(m) for m in all_missing.values())
        print(f"  - {total_missing} total terms need to be added")
        for category, missing in all_missing.items():
            if missing:
                print(f"  - {category.title()}: Add {len(missing)} missing terms")

    # Return results for programmatic use
    return {
        'results': results,
        'missing': all_missing,
        'overall_rate': overall_rate,
        'passed': overall_rate >= 80
    }


def export_missing_terms(filename: str = "missing_ontology_terms.json"):
    """Export all missing terms to a JSON file for easy fixing"""
    print(f"\nExporting missing terms to {filename}...")

    # Run tests silently
    industries_data = load_ontology('industries.json')
    industry_lookup = build_industry_lookup(industries_data)
    _, ind_missing, _ = test_coverage(industry_lookup, COMMON_INDUSTRY_QUERIES, "Industries")

    locations_data = load_ontology('locations.json')
    location_lookup = build_location_lookup(locations_data)
    _, loc_missing, _ = test_coverage(location_lookup, COMMON_LOCATION_QUERIES, "Locations")

    skills_data = load_ontology('skills.json')
    skill_lookup = build_skill_lookup(skills_data)
    _, skill_missing, _ = test_coverage(skill_lookup, COMMON_SKILL_QUERIES, "Skills")

    professions_data = load_ontology('professions.json')
    profession_lookup = build_profession_lookup(professions_data)
    _, prof_missing, _ = test_coverage(profession_lookup, COMMON_PROFESSION_QUERIES, "Professions")

    export_data = {
        "industries": {
            "missing": ind_missing,
            "suggestions": generate_fix_suggestions("industries", ind_missing, industry_lookup)
        },
        "locations": {
            "missing": loc_missing,
            "suggestions": generate_fix_suggestions("locations", loc_missing, location_lookup)
        },
        "skills": {
            "missing": skill_missing,
            "suggestions": generate_fix_suggestions("skills", skill_missing, skill_lookup)
        },
        "professions": {
            "missing": prof_missing,
            "suggestions": generate_fix_suggestions("professions", prof_missing, profession_lookup)
        }
    }

    with open(filename, 'w') as f:
        json.dump(export_data, f, indent=2)

    print(f"  Exported to {filename}")
    return export_data


if __name__ == "__main__":
    results = run_comprehensive_tests()

    # Export missing terms if coverage is below target
    if results['overall_rate'] < 90:
        print("\n")
        export_missing_terms()

    # Exit with appropriate code
    exit(0 if results['passed'] else 1)
