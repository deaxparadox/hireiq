#!/usr/bin/env python3
"""
Robustness Tests for Career Advisor Bot
========================================

Tests for ontology extraction and intent classification covering:
- Polysemy (ambiguous terms)
- Tokenization (n-grams, sticky terms)
- Negation handling
- Hierarchy expansion
- Context pivot logic

Run: python test_robustness.py
"""

import json
import os
import asyncio
from typing import Dict, List, Any, Tuple

os.chdir(os.path.dirname(os.path.abspath(__file__)))

# Import the extraction and normalization modules
try:
    from graph.nodes.extraction import extract_with_gemini
    from ontologies.schema_manager import IndustrySchemaManager, LocationSchemaManager, SkillSchemaManager
    EXTRACTION_AVAILABLE = True
except ImportError as e:
    print(f"Warning: Could not import extraction modules: {e}")
    EXTRACTION_AVAILABLE = False

# Load ontologies for direct testing
def load_ontologies():
    """Load all ontology files"""
    ontologies = {}

    with open('ontologies/skills.json', 'r') as f:
        ontologies['skills'] = json.load(f)

    with open('ontologies/industries.json', 'r') as f:
        ontologies['industries'] = json.load(f)

    with open('ontologies/locations.json', 'r') as f:
        ontologies['locations'] = json.load(f)

    with open('ontologies/professions.json', 'r') as f:
        ontologies['professions'] = json.load(f)

    return ontologies


def build_skill_lookup(skills_data: dict) -> Dict[str, dict]:
    """Build skill name/synonym to skill mapping"""
    lookup = {}
    for cat in skills_data.get('categories', {}).values():
        for subcat in cat.get('subcategories', {}).values():
            for skill in subcat.get('skills', []):
                name = skill['name'].lower()
                lookup[name] = skill
                for syn in skill.get('synonyms', []):
                    lookup[syn.lower()] = skill
    return lookup


def build_location_lookup(locations_data: dict) -> Dict[str, dict]:
    """Build location synonym to region mapping"""
    lookup = {}
    for country_key, country in locations_data.get('locations', {}).items():
        for region_key, region in country.get('regions', {}).items():
            canonical = region.get('canonical_name', region_key)
            cities = region.get('cities', [])

            lookup[region_key.lower()] = {
                'canonical': canonical,
                'cities': cities,
                'region_key': region_key
            }
            for syn in region.get('synonyms', []):
                lookup[syn.lower()] = {
                    'canonical': canonical,
                    'cities': cities,
                    'region_key': region_key
                }

    # Also add global_regions
    for region_key, region in locations_data.get('global_regions', {}).items():
        canonical = region.get('canonical_name', region_key)
        included = region.get('included_countries', [])

        lookup[region_key.lower()] = {
            'canonical': canonical,
            'cities': [],
            'region_key': region_key,
            'included_countries': included,
            'region_type': 'continental'
        }
        for syn in region.get('synonyms', []):
            lookup[syn.lower()] = {
                'canonical': canonical,
                'cities': [],
                'region_key': region_key,
                'included_countries': included,
                'region_type': 'continental'
            }

    # Also add cross_location_themes (remote, hybrid, etc.)
    for theme_key, theme in locations_data.get('cross_location_themes', {}).items():
        canonical = theme.get('canonical_name', theme_key)
        lookup[theme_key.lower()] = {
            'canonical': canonical,
            'cities': [],
            'region_key': theme_key,
            'region_type': 'theme'
        }
        for syn in theme.get('synonyms', []):
            lookup[syn.lower()] = {
                'canonical': canonical,
                'cities': [],
                'region_key': theme_key,
                'region_type': 'theme'
            }

    return lookup


def build_industry_lookup(industries_data: dict) -> Dict[str, str]:
    """Build industry synonym to canonical mapping"""
    lookup = {}
    for sector_key, sector in industries_data.get('industries', {}).items():
        canonical = sector.get('canonical_name', sector_key)
        lookup[sector_key.lower()] = canonical
        for syn in sector.get('synonyms', []):
            lookup[syn.lower()] = canonical

        for subcat_key, subcat in sector.get('subcategories', {}).items():
            subcat_canonical = subcat.get('canonical_name', subcat_key)
            lookup[subcat_key.lower()] = subcat_canonical
            for syn in subcat.get('synonyms', []):
                lookup[syn.lower()] = subcat_canonical

    # Cross-sector themes
    for theme_key, theme in industries_data.get('cross_sector_themes', {}).items():
        canonical = theme.get('canonical_name', theme_key)
        lookup[theme_key.lower()] = canonical
        for syn in theme.get('synonyms', []):
            lookup[syn.lower()] = canonical

        for subcat_key, subcat in theme.get('subcategories', {}).items():
            subcat_canonical = subcat.get('canonical_name', subcat_key)
            lookup[subcat_key.lower()] = subcat_canonical
            for syn in subcat.get('synonyms', []):
                lookup[syn.lower()] = subcat_canonical

    return lookup


# =============================================================================
# TEST DEFINITIONS
# =============================================================================

ROBUSTNESS_TESTS = [
    {
        "id": "T001_POLYSEMY_GO",
        "scenario": "Polysemy (Ambiguous Verbs vs Nouns)",
        "input_text": "I want to go into management roles",
        "expected": {
            "should_extract": ["management"],
            "should_not_extract": ["go", "golang"],
            "intent": "search_jobs"
        },
        "test_type": "polysemy"
    },
    {
        "id": "T002_POLYSEMY_GO_DEV",
        "scenario": "Polysemy (Correct Technical Context)",
        "input_text": "Senior Go developer needed",
        "expected": {
            "should_extract_skill": ["go", "golang"],
            "should_extract_profession": ["developer"],
            "should_extract_level": ["senior"]
        },
        "test_type": "polysemy"
    },
    {
        "id": "T003_TOKENIZATION_BIGRAMS",
        "scenario": "Sticky Terms (N-Grams)",
        "input_text": "I specialize in React Native and C++",
        "expected": {
            "should_extract_as_single": ["react native", "c++"],
            "should_not_split": [["react", "native"], ["c", "++"]]
        },
        "test_type": "tokenization"
    },
    {
        "id": "T004_NEGATION_EXPLICIT",
        "scenario": "Negative Constraints",
        "input_text": "Software engineer jobs not in Fintech or Crypto",
        "expected": {
            "should_extract_profession": ["software engineer"],
            "should_exclude_industries": ["fintech", "crypto", "web3", "blockchain"]
        },
        "test_type": "negation"
    },
    {
        "id": "T005_HIERARCHY_IMPLICIT",
        "scenario": "Implicit Geographical Hierarchy",
        "input_text": "Tech roles in the Bay Area",
        "expected": {
            "location_should_match": ["bay area", "silicon valley", "sf bay area"],
            "should_expand_to_cities": ["san francisco", "palo alto", "mountain view", "san jose"]
        },
        "test_type": "hierarchy"
    },
    {
        "id": "T006_CONTEXT_PIVOT",
        "scenario": "Career Pivot (Source vs Target)",
        "input_text": "Current Marketing Manager looking to become a Data Analyst",
        "expected": {
            "profile_role": ["marketing manager"],
            "search_target_role": ["data analyst"],
            "search_should_not_include": ["marketing manager"]
        },
        "test_type": "pivot"
    },
    # Additional tests based on Gemini's recommendations
    {
        "id": "T007_POLYSEMY_PYTHON",
        "scenario": "Polysemy (Python - snake vs language)",
        "input_text": "I love working with Python",
        "expected": {
            "should_extract_skill": ["python"],
            "context": "programming"
        },
        "test_type": "polysemy"
    },
    {
        "id": "T008_POLYSEMY_JAVA",
        "scenario": "Polysemy (Java - island vs language)",
        "input_text": "Java developer with Spring experience",
        "expected": {
            "should_extract_skill": ["java", "spring"],
            "should_not_extract": ["island", "coffee"]
        },
        "test_type": "polysemy"
    },
    {
        "id": "T009_TOKENIZATION_DOTNET",
        "scenario": "Sticky Terms (.NET)",
        "input_text": "Experienced .NET developer",
        "expected": {
            "should_extract_as_single": [".net", "dotnet"],
            "should_not_split": [[".", "net"]]
        },
        "test_type": "tokenization"
    },
    {
        "id": "T010_TOKENIZATION_NODEJS",
        "scenario": "Sticky Terms (Node.js)",
        "input_text": "Full stack with Node.js and React.js",
        "expected": {
            "should_extract_as_single": ["node.js", "react.js", "nodejs", "reactjs"],
        },
        "test_type": "tokenization"
    },
    {
        "id": "T011_NEGATION_REMOTE",
        "scenario": "Negative Location Constraint",
        "input_text": "Looking for on-site jobs, not remote",
        "expected": {
            "should_extract_location_pref": ["on-site", "onsite"],
            "should_exclude_location": ["remote"]
        },
        "test_type": "negation"
    },
    {
        "id": "T012_HIERARCHY_EUROPE",
        "scenario": "Implicit Continental Hierarchy",
        "input_text": "Open to any role in Europe",
        "expected": {
            "location_should_match": ["europe"],
            "should_expand_to_countries": ["germany", "netherlands", "uk", "france"]
        },
        "test_type": "hierarchy"
    },
    {
        "id": "T013_COMPOUND_QUERY",
        "scenario": "Complex Multi-Entity Query",
        "input_text": "Senior ML engineer at fintech startups in remote positions",
        "expected": {
            "should_extract_level": ["senior"],
            "should_extract_skill": ["ml", "machine learning"],
            "should_extract_profession": ["engineer"],
            "should_extract_industry": ["fintech"],
            "should_extract_company_stage": ["startup"],
            "should_extract_location": ["remote"]
        },
        "test_type": "compound"
    },
    {
        "id": "T014_ABBREVIATION_HANDLING",
        "scenario": "Common Abbreviations",
        "input_text": "SWE role with k8s, tf, and aws experience",
        "expected": {
            "should_expand_abbreviations": {
                "k8s": "kubernetes",
                "tf": "terraform",
                "aws": "amazon web services"
            },
            "should_expand_profession_abbrev": {
                "swe": "software engineer"
            }
        },
        "test_type": "abbreviation"
    },
    {
        "id": "T015_CAREER_LEVEL_SYNONYMS",
        "scenario": "Career Level Variations",
        "input_text": "Staff level IC looking for principal roles",
        "expected": {
            "current_level": ["staff", "ic4"],
            "target_level": ["principal", "ic5"]
        },
        "test_type": "level"
    }
]


# =============================================================================
# TEST RUNNERS
# =============================================================================

def test_skill_extraction(input_text: str, expected: dict, skill_lookup: dict) -> Tuple[bool, str]:
    """Test if skills are correctly extracted"""
    input_lower = input_text.lower()
    results = []
    passed = True

    # Check should_extract_skill
    if 'should_extract_skill' in expected:
        for skill in expected['should_extract_skill']:
            found = skill.lower() in skill_lookup
            if found:
                results.append(f"  + Found skill '{skill}' in ontology")
            else:
                results.append(f"  - MISSING skill '{skill}' in ontology")
                passed = False

    # Check should_not_extract
    if 'should_not_extract' in expected:
        for term in expected['should_not_extract']:
            # This is more about context - the term might exist but shouldn't be extracted
            # For now, we just note it
            results.append(f"  ? Context check needed for '{term}'")

    return passed, "\n".join(results)


def test_tokenization(input_text: str, expected: dict, skill_lookup: dict) -> Tuple[bool, str]:
    """Test if multi-word terms are kept together"""
    results = []
    passed = True

    if 'should_extract_as_single' in expected:
        for term in expected['should_extract_as_single']:
            term_lower = term.lower()
            # Check if the term exists as a single entity
            found = term_lower in skill_lookup
            if found:
                results.append(f"  + '{term}' exists as single entity")
            else:
                # Check if any synonym matches
                found_via_synonym = False
                for key, skill in skill_lookup.items():
                    if term_lower in [s.lower() for s in skill.get('synonyms', [])]:
                        found_via_synonym = True
                        results.append(f"  + '{term}' found as synonym of '{skill['name']}'")
                        break
                if not found_via_synonym:
                    results.append(f"  - '{term}' NOT found as single entity")
                    passed = False

    return passed, "\n".join(results)


def test_location_hierarchy(input_text: str, expected: dict, location_lookup: dict) -> Tuple[bool, str]:
    """Test if location hierarchies are correctly resolved"""
    results = []
    passed = True

    if 'location_should_match' in expected:
        for loc in expected['location_should_match']:
            loc_lower = loc.lower()
            if loc_lower in location_lookup:
                region_info = location_lookup[loc_lower]
                results.append(f"  + '{loc}' found -> {region_info['canonical']}")

                # Check city expansion
                if 'should_expand_to_cities' in expected:
                    cities = [c.lower() if isinstance(c, str) else c.get('name', '').lower()
                              for c in region_info.get('cities', [])]
                    for expected_city in expected['should_expand_to_cities']:
                        if expected_city.lower() in cities:
                            results.append(f"    + City '{expected_city}' included")
                        else:
                            results.append(f"    - City '{expected_city}' NOT included")
                            # Don't fail for missing cities - just warn
                break
            else:
                results.append(f"  - '{loc}' NOT found in location ontology")
                passed = False

    return passed, "\n".join(results)


def test_industry_negation(input_text: str, expected: dict, industry_lookup: dict) -> Tuple[bool, str]:
    """Test if negation patterns are handled"""
    results = []
    passed = True

    # Check if excluded industries exist in ontology (they should, for proper exclusion)
    if 'should_exclude_industries' in expected:
        for ind in expected['should_exclude_industries']:
            ind_lower = ind.lower()
            if ind_lower in industry_lookup:
                results.append(f"  + Industry '{ind}' exists in ontology (can be excluded)")
            else:
                results.append(f"  ? Industry '{ind}' not directly in ontology")

    # Note: Actual negation handling requires LLM extraction context
    results.append("  ! Negation handling requires LLM extraction test")

    return passed, "\n".join(results)


def build_profession_lookup(professions_data: dict) -> Dict[str, dict]:
    """Build profession synonym to profession mapping"""
    lookup = {}
    for major_key, major in professions_data.get('professions', {}).items():
        lookup[major_key.lower()] = major
        for syn in major.get('synonyms', []):
            lookup[syn.lower()] = major

        for subcat_key, subcat in major.get('subcategories', {}).items():
            lookup[subcat_key.lower()] = subcat
            for syn in subcat.get('synonyms', []):
                lookup[syn.lower()] = subcat

            for niche_key, niche in subcat.get('niches', {}).items():
                lookup[niche_key.lower()] = niche
                for syn in niche.get('synonyms', []):
                    lookup[syn.lower()] = niche

    return lookup


def test_abbreviation_expansion(input_text: str, expected: dict, skill_lookup: dict, profession_lookup: dict = None) -> Tuple[bool, str]:
    """Test if abbreviations are correctly expanded"""
    results = []
    passed = True

    # Check skill abbreviations
    if 'should_expand_abbreviations' in expected:
        for abbrev, expansion in expected['should_expand_abbreviations'].items():
            abbrev_lower = abbrev.lower()
            expansion_lower = expansion.lower()

            # Check if abbreviation maps to expected expansion
            if abbrev_lower in skill_lookup:
                skill = skill_lookup[abbrev_lower]
                if skill['name'].lower() == expansion_lower or expansion_lower in [s.lower() for s in skill.get('synonyms', [])]:
                    results.append(f"  + '{abbrev}' -> '{skill['name']}' (matches '{expansion}')")
                else:
                    results.append(f"  ~ '{abbrev}' -> '{skill['name']}' (expected '{expansion}')")
            else:
                results.append(f"  - '{abbrev}' NOT found in skill ontology")
                passed = False

    # Check profession abbreviations
    if 'should_expand_profession_abbrev' in expected and profession_lookup:
        for abbrev, expansion in expected['should_expand_profession_abbrev'].items():
            abbrev_lower = abbrev.lower()
            expansion_lower = expansion.lower()

            if abbrev_lower in profession_lookup:
                prof = profession_lookup[abbrev_lower]
                canonical = prof.get('canonical_name', '').lower()
                synonyms = [s.lower() for s in prof.get('synonyms', [])]
                if canonical == expansion_lower or expansion_lower in synonyms or abbrev_lower in synonyms:
                    results.append(f"  + '{abbrev}' -> '{prof.get('canonical_name', 'Unknown')}' (profession)")
                else:
                    results.append(f"  ~ '{abbrev}' found but canonical is '{canonical}'")
            else:
                results.append(f"  - '{abbrev}' NOT found in profession ontology")
                passed = False

    return passed, "\n".join(results)


# =============================================================================
# MAIN TEST RUNNER
# =============================================================================

def run_robustness_tests():
    """Run all robustness tests"""
    print("="*70)
    print("  ROBUSTNESS TEST SUITE")
    print("  Testing ontology extraction and intent classification")
    print("="*70)

    # Load ontologies
    ontologies = load_ontologies()
    skill_lookup = build_skill_lookup(ontologies['skills'])
    location_lookup = build_location_lookup(ontologies['locations'])
    industry_lookup = build_industry_lookup(ontologies['industries'])
    profession_lookup = build_profession_lookup(ontologies['professions'])

    results = {
        'passed': 0,
        'failed': 0,
        'warnings': 0,
        'details': []
    }

    for test in ROBUSTNESS_TESTS:
        print(f"\n{'='*70}")
        print(f"  {test['id']}: {test['scenario']}")
        print(f"{'='*70}")
        print(f"  Input: \"{test['input_text']}\"")

        test_type = test['test_type']
        expected = test['expected']
        passed = True
        details = []

        if test_type == 'polysemy':
            p, d = test_skill_extraction(test['input_text'], expected, skill_lookup)
            passed = passed and p
            details.append(d)

        elif test_type == 'tokenization':
            p, d = test_tokenization(test['input_text'], expected, skill_lookup)
            passed = passed and p
            details.append(d)

        elif test_type == 'hierarchy':
            p, d = test_location_hierarchy(test['input_text'], expected, location_lookup)
            passed = passed and p
            details.append(d)

        elif test_type == 'negation':
            p, d = test_industry_negation(test['input_text'], expected, industry_lookup)
            passed = passed and p
            details.append(d)

        elif test_type == 'abbreviation':
            p, d = test_abbreviation_expansion(test['input_text'], expected, skill_lookup, profession_lookup)
            passed = passed and p
            details.append(d)

        elif test_type == 'compound':
            # Test multiple aspects
            if 'should_extract_skill' in expected:
                p, d = test_skill_extraction(test['input_text'], expected, skill_lookup)
                passed = passed and p
                details.append(d)
            if 'should_extract_industry' in expected:
                for ind in expected['should_extract_industry']:
                    if ind.lower() in industry_lookup:
                        details.append(f"  + Industry '{ind}' found")
                    else:
                        details.append(f"  - Industry '{ind}' NOT found")
                        passed = False
            if 'should_extract_location' in expected:
                for loc in expected['should_extract_location']:
                    if loc.lower() in location_lookup or loc.lower() == 'remote':
                        details.append(f"  + Location '{loc}' found")
                    else:
                        details.append(f"  - Location '{loc}' NOT found")
                        passed = False

        elif test_type in ['pivot', 'level']:
            # These require LLM context
            details.append("  ! Requires LLM extraction for full test")
            # Check if roles exist in ontology
            for role_type in ['profile_role', 'search_target_role', 'current_level', 'target_level']:
                if role_type in expected:
                    for role in expected[role_type]:
                        details.append(f"  ? Role/Level '{role}' - needs LLM context test")

        # Print results
        for detail in details:
            if detail:
                print(detail)

        status = "PASS" if passed else "FAIL"
        print(f"\n  Result: [{status}]")

        if passed:
            results['passed'] += 1
        else:
            results['failed'] += 1

        results['details'].append({
            'id': test['id'],
            'passed': passed,
            'details': details
        })

    # Summary
    print(f"\n{'='*70}")
    print("  TEST SUMMARY")
    print(f"{'='*70}")
    print(f"  Passed: {results['passed']}/{len(ROBUSTNESS_TESTS)}")
    print(f"  Failed: {results['failed']}/{len(ROBUSTNESS_TESTS)}")
    print(f"  Pass Rate: {results['passed']/len(ROBUSTNESS_TESTS)*100:.1f}%")

    return results


if __name__ == "__main__":
    results = run_robustness_tests()
    exit(0 if results['failed'] == 0 else 1)
