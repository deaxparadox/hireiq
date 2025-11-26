#!/usr/bin/env python3
"""
Comprehensive Ontology Testing Suite
Tests difficult and complicated real-world scenarios to validate ontology completeness
"""

import json
import os
from typing import Dict, List, Tuple, Set

# Load all ontologies
ONTOLOGY_DIR = "ontologies"

def load_ontology(filename: str) -> Dict:
    """Load an ontology file"""
    filepath = os.path.join(ONTOLOGY_DIR, filename)
    if os.path.exists(filepath):
        with open(filepath, 'r') as f:
            return json.load(f)
    return {}

# Load all ontologies
industries = load_ontology("industries.json")
locations = load_ontology("locations.json")
skills = load_ontology("skills.json")
professions = load_ontology("professions.json")
education = load_ontology("education.json")
languages = load_ontology("languages.json")
skill_mappings = load_ontology("skill_profession_mappings.json")
career_levels = load_ontology("career_levels.json")

def build_lookup(ontology: Dict, key_path: str, synonym_key: str = "synonyms") -> Set[str]:
    """Build a lookup set from ontology"""
    lookup = set()

    def extract_synonyms(obj, path=""):
        if isinstance(obj, dict):
            # Add synonyms if present
            if synonym_key in obj:
                for syn in obj[synonym_key]:
                    lookup.add(syn.lower())
            # Add canonical name if present
            if "canonical_name" in obj:
                lookup.add(obj["canonical_name"].lower())
            # Add name if present (for skills)
            if "name" in obj and isinstance(obj["name"], str):
                lookup.add(obj["name"].lower())
            # Recurse
            for k, v in obj.items():
                extract_synonyms(v, f"{path}.{k}")
        elif isinstance(obj, list):
            for item in obj:
                extract_synonyms(item, path)

    if key_path:
        parts = key_path.split(".")
        data = ontology
        for part in parts:
            data = data.get(part, {})
        extract_synonyms(data)
    else:
        extract_synonyms(ontology)

    return lookup

def build_skills_lookup(skills_ontology: Dict) -> Set[str]:
    """Special handler for skills ontology structure"""
    lookup = set()

    # Extract from categories -> subcategories -> skills
    categories = skills_ontology.get("categories", {})
    for cat_name, cat_data in categories.items():
        subcats = cat_data.get("subcategories", {})
        for subcat_name, subcat_data in subcats.items():
            skills_list = subcat_data.get("skills", [])
            for skill in skills_list:
                if isinstance(skill, dict):
                    # Add skill name
                    if "name" in skill:
                        lookup.add(skill["name"].lower())
                    # Add synonyms
                    for syn in skill.get("synonyms", []):
                        lookup.add(syn.lower())
                    # Add abbreviations
                    for abbr in skill.get("abbreviations", []):
                        lookup.add(abbr.lower())

    return lookup

# Build lookups
industry_lookup = build_lookup(industries, "industries")
industry_themes = build_lookup(industries, "cross_sector_themes")
all_industries = industry_lookup | industry_themes

location_lookup = build_lookup(locations, "locations")
location_themes = build_lookup(locations, "cross_location_themes")
location_regions = build_lookup(locations, "global_regions")
all_locations = location_lookup | location_themes | location_regions

# Use special skills lookup
all_skills = build_skills_lookup(skills)

profession_lookup = build_lookup(professions, "professions")
language_lookup = build_lookup(languages, "languages")

print("=" * 70)
print("  COMPREHENSIVE ONTOLOGY VALIDATION TEST SUITE")
print("  Testing difficult real-world scenarios")
print("=" * 70)

# ============================================================================
# SCENARIO 1: Cross-border job search with language constraints
# ============================================================================
print("\n" + "=" * 70)
print("  SCENARIO 1: Cross-Border Job Search (Malaysia → Europe)")
print("=" * 70)

scenario1_tests = [
    {
        "description": "Malaysian developer wants English-speaking jobs in Netherlands",
        "query_terms": ["malaysia", "netherlands", "english", "software engineer", "remote"],
        "expected_found": {
            "locations": ["malaysia", "netherlands"],
            "languages": ["english"],
            "professions": ["software engineer"]
        }
    },
    {
        "description": "Indian data scientist looking for jobs in Germany (Berlin)",
        "query_terms": ["india", "bangalore", "germany", "berlin", "data scientist", "python", "machine learning"],
        "expected_found": {
            "locations": ["india", "bangalore", "germany", "berlin"],
            "skills": ["python", "machine learning"],
            "professions": ["data scientist"]
        }
    },
    {
        "description": "Sri Lankan developer wanting Singapore tech jobs",
        "query_terms": ["sri lanka", "colombo", "singapore", "full stack", "react", "node.js"],
        "expected_found": {
            "locations": ["sri lanka", "colombo", "singapore"],
            "skills": ["react", "node.js"]
        }
    }
]

for test in scenario1_tests:
    print(f"\n  Test: {test['description']}")
    all_found = True
    for category, terms in test['expected_found'].items():
        if category == "locations":
            lookup = all_locations
        elif category == "skills":
            lookup = all_skills
        elif category == "professions":
            lookup = profession_lookup
        elif category == "languages":
            lookup = language_lookup
        else:
            continue

        for term in terms:
            found = term.lower() in lookup
            status = "✅" if found else "❌"
            if not found:
                all_found = False
            print(f"    {status} {category}: '{term}' {'found' if found else 'MISSING'}")

    print(f"  Result: {'[PASS]' if all_found else '[FAIL]'}")

# ============================================================================
# SCENARIO 2: Complex skill combinations (AI/ML roles)
# ============================================================================
print("\n" + "=" * 70)
print("  SCENARIO 2: Complex AI/ML Skill Combinations")
print("=" * 70)

ai_ml_skills = [
    # From the image you shared
    "python", "pandas", "git", "github", "dsa", "data structures",
    "sql", "machine learning", "deep learning", "mlops", "fastapi",
    "nlp", "computer vision", "gen ai", "generative ai", "agentic ai",
    # Additional common terms
    "tensorflow", "pytorch", "keras", "scikit-learn", "sklearn",
    "huggingface", "transformers", "langchain", "llm", "large language models",
    "rag", "retrieval augmented generation", "vector database", "embeddings",
    "cuda", "gpu programming", "distributed training", "model deployment",
    "feature engineering", "eda", "exploratory data analysis"
]

print("\n  AI/ML Skills Coverage:")
found_count = 0
missing = []
for skill in ai_ml_skills:
    found = skill.lower() in all_skills
    if found:
        found_count += 1
    else:
        missing.append(skill)

coverage = (found_count / len(ai_ml_skills)) * 100
print(f"  Coverage: {coverage:.1f}% ({found_count}/{len(ai_ml_skills)})")
if missing:
    print(f"  Missing: {', '.join(missing[:10])}")
    if len(missing) > 10:
        print(f"           ... and {len(missing) - 10} more")

# ============================================================================
# SCENARIO 3: Career transition scenarios
# ============================================================================
print("\n" + "=" * 70)
print("  SCENARIO 3: Career Transition Scenarios")
print("=" * 70)

transition_tests = [
    {
        "description": "Marketing Manager → Product Manager transition",
        "from_role": "marketing manager",
        "to_role": "product manager",
        "bridging_skills": ["product strategy", "user research", "agile", "roadmap"]
    },
    {
        "description": "Software Engineer → Engineering Manager transition",
        "from_role": "software engineer",
        "to_role": "engineering manager",
        "bridging_skills": ["leadership", "people management", "team building", "mentoring"]
    },
    {
        "description": "Data Analyst → Data Scientist transition",
        "from_role": "data analyst",
        "to_role": "data scientist",
        "bridging_skills": ["machine learning", "python", "statistics", "modeling"]
    },
    {
        "description": "Backend Developer → DevOps Engineer transition",
        "from_role": "backend developer",
        "to_role": "devops engineer",
        "bridging_skills": ["kubernetes", "docker", "ci/cd", "terraform", "aws"]
    }
]

for test in transition_tests:
    print(f"\n  Test: {test['description']}")
    from_found = test['from_role'].lower() in profession_lookup
    to_found = test['to_role'].lower() in profession_lookup

    print(f"    From role '{test['from_role']}': {'✅' if from_found else '❌'}")
    print(f"    To role '{test['to_role']}': {'✅' if to_found else '❌'}")

    skills_found = sum(1 for s in test['bridging_skills'] if s.lower() in all_skills)
    print(f"    Bridging skills: {skills_found}/{len(test['bridging_skills'])} found")

# ============================================================================
# SCENARIO 4: Regional/Geographic edge cases
# ============================================================================
print("\n" + "=" * 70)
print("  SCENARIO 4: Geographic Edge Cases")
print("=" * 70)

geo_tests = [
    # Colloquial names
    ("silicon valley", "locations"),
    ("bay area", "locations"),
    ("the city", "locations"),  # NYC
    ("motor city", "locations"),  # Detroit

    # Abbreviations
    ("nyc", "locations"),
    ("sf", "locations"),
    ("la", "locations"),
    ("hk", "locations"),  # Hong Kong
    ("kl", "locations"),  # Kuala Lumpur
    ("bkk", "locations"),  # Bangkok

    # Regional groupings
    ("emea", "locations"),
    ("apac", "locations"),
    ("latam", "locations"),
    ("nordics", "locations"),
    ("dach", "locations"),  # Germany, Austria, Switzerland - might be missing
    ("mena", "locations"),
    ("gcc", "locations"),

    # Remote/work arrangements
    ("remote", "locations"),
    ("hybrid", "locations"),
    ("work from home", "locations"),
    ("wfh", "locations"),

    # New countries we added
    ("sri lanka", "locations"),
    ("pakistan", "locations"),
    ("bangladesh", "locations"),
    ("thailand", "locations"),
    ("malaysia", "locations"),
    ("turkey", "locations"),
    ("saudi arabia", "locations"),
    ("new zealand", "locations"),
]

print("\n  Geographic Terms Coverage:")
found = 0
missing_geo = []
for term, category in geo_tests:
    in_lookup = term.lower() in all_locations
    if in_lookup:
        found += 1
        print(f"    ✅ '{term}'")
    else:
        missing_geo.append(term)
        print(f"    ❌ '{term}' - MISSING")

print(f"\n  Coverage: {(found/len(geo_tests))*100:.1f}% ({found}/{len(geo_tests)})")

# ============================================================================
# SCENARIO 5: Industry variations and synonyms
# ============================================================================
print("\n" + "=" * 70)
print("  SCENARIO 5: Industry Variations")
print("=" * 70)

industry_tests = [
    # Tech sub-sectors
    "fintech", "healthtech", "edtech", "proptech", "insurtech", "legaltech",
    "cleantech", "greentech", "agritech", "foodtech", "biotech", "medtech",

    # Common variations
    "saas", "b2b saas", "enterprise software", "consumer tech",
    "e-commerce", "ecommerce", "marketplace",
    "ai", "artificial intelligence", "machine learning",
    "crypto", "blockchain", "web3", "defi",

    # Traditional industries
    "banking", "finance", "consulting", "manufacturing",
    "healthcare", "pharmaceutical", "retail", "automotive",

    # Emerging
    "climate tech", "sustainability", "renewable energy",
    "space tech", "defense tech", "govtech"
]

print("\n  Industry Terms Coverage:")
found = 0
missing_ind = []
for term in industry_tests:
    in_lookup = term.lower() in all_industries
    if in_lookup:
        found += 1
    else:
        missing_ind.append(term)

print(f"  Coverage: {(found/len(industry_tests))*100:.1f}% ({found}/{len(industry_tests)})")
if missing_ind:
    print(f"  Missing: {', '.join(missing_ind[:10])}")

# ============================================================================
# SCENARIO 6: Modern tech roles and titles
# ============================================================================
print("\n" + "=" * 70)
print("  SCENARIO 6: Modern Tech Roles & Titles")
print("=" * 70)

role_tests = [
    # Standard variations
    "software engineer", "swe", "sde", "developer", "programmer",
    "senior software engineer", "staff engineer", "principal engineer",

    # Specialized roles
    "machine learning engineer", "ml engineer", "mle",
    "data engineer", "analytics engineer", "mlops engineer",
    "site reliability engineer", "sre", "platform engineer",
    "devops engineer", "infrastructure engineer", "cloud engineer",
    "security engineer", "appsec engineer", "devsecops",

    # Leadership
    "engineering manager", "em", "tech lead", "team lead",
    "director of engineering", "vp engineering", "cto",
    "product manager", "pm", "technical product manager", "tpm",

    # Design
    "ux designer", "ui designer", "product designer",
    "ux researcher", "design lead",

    # Data
    "data scientist", "data analyst", "business analyst",
    "quantitative analyst", "quant",

    # AI specific
    "ai engineer", "prompt engineer", "llm engineer"
]

print("\n  Role/Title Coverage:")
found = 0
missing_roles = []
for term in role_tests:
    in_lookup = term.lower() in profession_lookup
    if in_lookup:
        found += 1
    else:
        missing_roles.append(term)

print(f"  Coverage: {(found/len(role_tests))*100:.1f}% ({found}/{len(role_tests)})")
if missing_roles:
    print(f"  Missing: {', '.join(missing_roles[:15])}")

# ============================================================================
# SCENARIO 7: Language requirements for cross-border
# ============================================================================
print("\n" + "=" * 70)
print("  SCENARIO 7: Language Support")
print("=" * 70)

language_tests = [
    "english", "spanish", "french", "german", "mandarin", "chinese",
    "japanese", "korean", "portuguese", "arabic", "hindi", "russian",
    "dutch", "italian", "polish", "turkish", "vietnamese", "thai",
    "indonesian", "malay", "tamil", "telugu", "bengali", "urdu",
    "swedish", "danish", "norwegian", "finnish", "hebrew"
]

print("\n  Language Coverage:")
found = 0
for lang in language_tests:
    in_lookup = lang.lower() in language_lookup
    status = "✅" if in_lookup else "❌"
    if in_lookup:
        found += 1
    print(f"    {status} {lang}")

print(f"\n  Coverage: {(found/len(language_tests))*100:.1f}%")

# ============================================================================
# FINAL SUMMARY
# ============================================================================
print("\n" + "=" * 70)
print("  FINAL ONTOLOGY COVERAGE SUMMARY")
print("=" * 70)

print(f"""
  Ontology Files Loaded:
    ✅ Industries: {len(all_industries)} terms
    ✅ Locations: {len(all_locations)} terms
    ✅ Skills: {len(all_skills)} terms
    ✅ Professions: {len(profession_lookup)} terms
    ✅ Languages: {len(language_lookup)} terms

  Critical Gaps Found:
""")

all_missing = []
if missing_geo:
    all_missing.extend([f"Location: {m}" for m in missing_geo])
if missing_ind:
    all_missing.extend([f"Industry: {m}" for m in missing_ind[:5]])
if missing_roles:
    all_missing.extend([f"Role: {m}" for m in missing_roles[:5]])

if all_missing:
    for m in all_missing[:15]:
        print(f"    ❌ {m}")
else:
    print("    None - All critical terms covered!")

print("\n" + "=" * 70)
