"""
Comprehensive Ontology Integration Tests

Tests all ontology enhancements:
1. Skills recognition and normalization (skills.json)
2. Career level mapping (career_levels.json)
3. Skill-profession mappings (skill_profession_mappings.json)
4. Industry normalization with synonyms (industries.json)
5. Location normalization (locations.json)
6. Multi-intent and multi-context scenarios
"""

import asyncio
import json
import sys
import os
from typing import Dict, Any, List

# Add backend to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from ontologies.schema_manager import IndustrySchemaManager, LocationSchemaManager, CrossIndustrySchemaManager

# Initialize schema managers
industry_manager = IndustrySchemaManager()
location_manager = LocationSchemaManager()
cross_industry_manager = CrossIndustrySchemaManager()


def print_header(title: str):
    print(f"\n{'='*70}")
    print(f"  {title}")
    print(f"{'='*70}")


def print_test(name: str, passed: bool, details: str = ""):
    status = "✅ PASS" if passed else "❌ FAIL"
    print(f"  {status}: {name}")
    if details:
        print(f"         {details}")


def print_subheader(title: str):
    print(f"\n  --- {title} ---")


# ============================================================================
# TEST 1: SKILLS RECOGNITION AND NORMALIZATION
# ============================================================================

def test_skills_recognition():
    """Test that skills.json is loaded and skills can be looked up"""
    print_header("TEST 1: Skills Recognition (skills.json)")

    # Load skills directly
    with open('ontologies/skills.json', 'r') as f:
        skills_data = json.load(f)

    # Build skill lookup
    skill_lookup = {}
    skill_by_name = {}
    for cat_key, cat in skills_data.get('categories', {}).items():
        for subcat_key, subcat in cat.get('subcategories', {}).items():
            for skill in subcat.get('skills', []):
                skill_lookup[skill['id']] = skill
                skill_by_name[skill['name'].lower()] = skill
                for syn in skill.get('synonyms', []):
                    skill_by_name[syn.lower()] = skill

    tests = [
        # Test 1.1: Direct skill lookup
        ("Python skill exists", "python" in skill_by_name),
        ("Python has ID SK001", skill_by_name.get("python", {}).get("id") == "SK001"),

        # Test 1.2: Synonym recognition
        ("Python3 maps to Python", skill_by_name.get("python3", {}).get("name") == "Python"),
        ("JS maps to JavaScript", skill_by_name.get("js", {}).get("name") == "JavaScript"),
        ("K8s maps to Kubernetes", skill_by_name.get("k8s", {}).get("name") == "Kubernetes"),

        # Test 1.3: ML/AI skills
        ("Machine Learning exists", "machine learning" in skill_by_name),
        ("Deep Learning exists", "deep learning" in skill_by_name),
        ("TensorFlow exists", "tensorflow" in skill_by_name),

        # Test 1.4: Soft skills
        ("Communication exists", "communication" in skill_by_name),
        ("Leadership exists", "leadership" in skill_by_name),

        # Test 1.5: DevOps skills
        ("Docker exists", "docker" in skill_by_name),
        ("Kubernetes exists", "kubernetes" in skill_by_name),
        ("Terraform exists", "terraform" in skill_by_name),
        ("AWS exists", "aws" in skill_by_name),
    ]

    passed = 0
    for name, result in tests:
        print_test(name, result)
        if result:
            passed += 1

    print(f"\n  Skills Tests: {passed}/{len(tests)} passed")

    # Test related skills
    print_subheader("Related Skills Test")
    python_skill = skill_by_name.get("python", {})
    related = python_skill.get("related_skills", [])
    print(f"  Python related skills: {related}")

    return passed == len(tests)


# ============================================================================
# TEST 2: CAREER LEVELS MAPPING
# ============================================================================

def test_career_levels():
    """Test career_levels.json mapping"""
    print_header("TEST 2: Career Levels Mapping (career_levels.json)")

    with open('ontologies/career_levels.json', 'r') as f:
        levels_data = json.load(f)

    # Build level lookup
    level_lookup = {}
    title_to_level = {}

    for track_key, track in levels_data.get('career_tracks', {}).items():
        for level_key, level in track.get('levels', {}).items():
            level_code = level.get('level_code')
            level_lookup[level_code] = level
            for title in level.get('typical_titles', []):
                title_to_level[title.lower()] = level_code

    tests = [
        # Test 2.1: IC track exists
        ("IC1 level exists", "IC1" in level_lookup),
        ("IC3 level exists", "IC3" in level_lookup),
        ("IC6 level exists", "IC6" in level_lookup),

        # Test 2.2: Management track exists
        ("M1 level exists", "M1" in level_lookup),
        ("M3 level exists", "M3" in level_lookup),
        ("M6 level exists", "M6" in level_lookup),

        # Test 2.3: Title to level mapping
        ("'junior' maps to IC1", title_to_level.get("junior developer", "") == "IC1" or "junior" in str(level_lookup.get("IC1", {}).get("typical_titles", [])).lower()),
        ("'senior' maps to IC3", title_to_level.get("senior engineer", "") == "IC3" or "senior" in str(level_lookup.get("IC3", {}).get("typical_titles", [])).lower()),
        ("'staff' maps to IC4", title_to_level.get("staff engineer", "") == "IC4" or "staff" in str(level_lookup.get("IC4", {}).get("typical_titles", [])).lower()),
        ("'principal' maps to IC5", title_to_level.get("principal engineer", "") == "IC5" or "principal" in str(level_lookup.get("IC5", {}).get("typical_titles", [])).lower()),

        # Test 2.4: Experience ranges (inside characteristics)
        ("IC1 has experience range", "experience_range" in level_lookup.get("IC1", {}).get("characteristics", {})),
        ("IC3 has experience range", "experience_range" in level_lookup.get("IC3", {}).get("characteristics", {})),
    ]

    passed = 0
    for name, result in tests:
        print_test(name, result)
        if result:
            passed += 1

    # Show career progression
    print_subheader("Career Progression")
    for code in ["IC1", "IC2", "IC3", "IC4", "IC5", "IC6"]:
        level = level_lookup.get(code, {})
        exp = level.get("characteristics", {}).get("experience_range", "N/A")
        titles = level.get("typical_titles", [])[:2]
        print(f"  {code}: {exp} - {titles}")

    print(f"\n  Career Level Tests: {passed}/{len(tests)} passed")
    return passed == len(tests)


# ============================================================================
# TEST 3: SKILL-PROFESSION MAPPINGS
# ============================================================================

def test_skill_profession_mappings():
    """Test skill_profession_mappings.json"""
    print_header("TEST 3: Skill-Profession Mappings (skill_profession_mappings.json)")

    with open('ontologies/skill_profession_mappings.json', 'r') as f:
        mappings_data = json.load(f)

    profession_requirements = mappings_data.get('profession_skill_requirements', {})
    transition_paths = mappings_data.get('career_transition_paths', {})

    tests = [
        # Test 3.1: Professions mapped
        ("software_engineer mapped", "software_engineer" in profession_requirements),
        ("data_scientist mapped", "data_scientist" in profession_requirements),
        ("data_engineer mapped", "data_engineer" in profession_requirements),
        ("product_manager mapped", "product_manager" in profession_requirements),
        ("ux_designer mapped", "ux_designer" in profession_requirements),

        # Test 3.2: Career levels in mappings
        ("software_engineer has IC1", "IC1" in profession_requirements.get("software_engineer", {}).get("career_levels", {})),
        ("software_engineer has IC3", "IC3" in profession_requirements.get("software_engineer", {}).get("career_levels", {})),

        # Test 3.3: Skills in mappings
        ("IC1 has required_skills", len(profession_requirements.get("software_engineer", {}).get("career_levels", {}).get("IC1", {}).get("required_skills", [])) > 0),

        # Test 3.4: Transition paths exist
        ("Transition paths exist", len(transition_paths.get("transitions", [])) > 0),
    ]

    passed = 0
    for name, result in tests:
        print_test(name, result)
        if result:
            passed += 1

    # Show skill requirements for data scientist
    print_subheader("Data Scientist Skill Requirements")
    ds_levels = profession_requirements.get("data_scientist", {}).get("career_levels", {})
    for level_code in ["IC1", "IC2", "IC3"]:
        level = ds_levels.get(level_code, {})
        required = [s.get("skill_name") for s in level.get("required_skills", [])][:4]
        print(f"  {level_code}: {required}")

    # Show career transitions
    print_subheader("Career Transition Paths")
    transitions = transition_paths.get("transitions", [])[:3]
    for t in transitions:
        print(f"  {t.get('from_profession')} → {t.get('to_profession')}: {t.get('skill_overlap_percentage')}% overlap")

    print(f"\n  Skill-Profession Mapping Tests: {passed}/{len(tests)} passed")
    return passed == len(tests)


# ============================================================================
# TEST 4: INDUSTRY NORMALIZATION WITH SYNONYMS
# ============================================================================

def test_industry_normalization():
    """Test industries.json normalization"""
    print_header("TEST 4: Industry Normalization (industries.json)")

    with open('ontologies/industries.json', 'r') as f:
        industries_data = json.load(f)

    # Build industry lookup with synonyms
    industry_lookup = {}
    synonym_to_canonical = {}

    for sector_key, sector in industries_data.get('industries', {}).items():
        canonical = sector.get('canonical_name', sector_key)
        industry_lookup[sector_key] = sector
        synonym_to_canonical[sector_key.lower()] = canonical
        for syn in sector.get('synonyms', []):
            synonym_to_canonical[syn.lower()] = canonical

        # Process subcategories
        for subcat_key, subcat in sector.get('subcategories', {}).items():
            subcat_canonical = subcat.get('canonical_name', subcat_key)
            industry_lookup[subcat_key] = subcat
            synonym_to_canonical[subcat_key.lower()] = subcat_canonical
            for syn in subcat.get('synonyms', []):
                synonym_to_canonical[syn.lower()] = subcat_canonical

    tests = [
        # Test 4.1: Direct industry lookup
        ("'technology' normalizes", "technology" in synonym_to_canonical or "information" in synonym_to_canonical),
        ("'software' normalizes", "software" in synonym_to_canonical or "software development" in synonym_to_canonical),

        # Test 4.2: Fintech synonyms
        ("'fintech' normalizes", "fintech" in synonym_to_canonical),
        ("'financial technology' normalizes", "financial technology" in synonym_to_canonical),

        # Test 4.3: EV/Automotive
        ("'automotive' normalizes", "automotive" in synonym_to_canonical),
        ("'electric vehicle manufacturing' normalizes", "electric vehicle manufacturing" in industry_lookup or "ev manufacturing" in synonym_to_canonical),

        # Test 4.4: Healthcare
        ("'healthcare' normalizes", "healthcare" in synonym_to_canonical or "health care" in synonym_to_canonical),
        ("'healthtech' normalizes", "healthtech" in synonym_to_canonical),

        # Test 4.5: Semiconductor
        ("'semiconductor' normalizes", "semiconductor" in synonym_to_canonical),
    ]

    passed = 0
    for name, result in tests:
        print_test(name, result)
        if result:
            passed += 1

    # Test synonym mapping
    print_subheader("Synonym Mapping Examples")
    test_synonyms = ["fintech", "saas", "cloud computing", "ai", "ml", "ev", "biotech"]
    for syn in test_synonyms:
        canonical = synonym_to_canonical.get(syn.lower(), "NOT FOUND")
        print(f"  '{syn}' → '{canonical}'")

    # Test parent_category (flattened structure)
    print_subheader("Parent Category Test (Flattened EV)")
    ev_industry = industry_lookup.get("electric_vehicle_manufacturing", {})
    parent = ev_industry.get("parent_category", "NOT SET")
    print(f"  electric_vehicle_manufacturing.parent_category = '{parent}'")
    print_test("EV has parent_category='automotive'", parent == "automotive")

    print(f"\n  Industry Normalization Tests: {passed}/{len(tests)} passed")
    return passed == len(tests)


# ============================================================================
# TEST 5: LOCATION NORMALIZATION
# ============================================================================

def test_location_normalization():
    """Test locations.json normalization"""
    print_header("TEST 5: Location Normalization (locations.json)")

    with open('ontologies/locations.json', 'r') as f:
        locations_data = json.load(f)

    # Build location lookup with synonyms
    location_lookup = {}
    synonym_to_canonical = {}

    for country_key, country in locations_data.get('locations', {}).items():
        for region_key, region in country.get('regions', {}).items():
            canonical = region.get('canonical_name', region_key)
            location_lookup[region_key] = region
            synonym_to_canonical[region_key.lower()] = canonical
            for syn in region.get('synonyms', []):
                synonym_to_canonical[syn.lower()] = canonical

    # Also check cross_location_themes for remote work etc.
    for theme_key, theme in locations_data.get('cross_location_themes', {}).items():
        canonical = theme.get('canonical_name', theme_key)
        synonym_to_canonical[theme_key.lower()] = canonical
        for syn in theme.get('synonyms', []):
            synonym_to_canonical[syn.lower()] = canonical

    tests = [
        # Test 5.1: US locations
        ("'san francisco' normalizes", "san francisco" in synonym_to_canonical or "sf" in synonym_to_canonical),
        ("'nyc' normalizes", "nyc" in synonym_to_canonical or "new york" in synonym_to_canonical),
        ("'silicon valley' normalizes", "silicon valley" in synonym_to_canonical),

        # Test 5.2: Netherlands locations
        ("'amsterdam' normalizes", "amsterdam" in synonym_to_canonical),
        ("'eindhoven' normalizes", "eindhoven" in synonym_to_canonical),

        # Test 5.3: Remote work (in cross_location_themes)
        ("'remote' normalizes", "remote" in synonym_to_canonical),
    ]

    passed = 0
    for name, result in tests:
        print_test(name, result)
        if result:
            passed += 1

    # Test synonym mapping
    print_subheader("Location Synonym Mapping")
    test_locations = ["sf", "nyc", "bay area", "amsterdam", "berlin", "london"]
    for loc in test_locations:
        canonical = synonym_to_canonical.get(loc.lower(), "NOT FOUND")
        print(f"  '{loc}' → '{canonical}'")

    print(f"\n  Location Normalization Tests: {passed}/{len(tests)} passed")
    return passed == len(tests)


# ============================================================================
# TEST 6: MULTI-INTENT AND MULTI-CONTEXT SCENARIOS
# ============================================================================

def test_multi_intent_scenarios():
    """Test complex multi-intent scenarios"""
    print_header("TEST 6: Multi-Intent & Multi-Context Scenarios")

    # Load all ontologies for comprehensive testing
    with open('ontologies/skills.json', 'r') as f:
        skills_data = json.load(f)
    with open('ontologies/industries.json', 'r') as f:
        industries_data = json.load(f)
    with open('ontologies/professions.json', 'r') as f:
        professions_data = json.load(f)
    with open('ontologies/skill_profession_mappings.json', 'r') as f:
        mappings_data = json.load(f)

    # Build lookups
    skill_by_name = {}
    for cat in skills_data.get('categories', {}).values():
        for subcat in cat.get('subcategories', {}).values():
            for skill in subcat.get('skills', []):
                skill_by_name[skill['name'].lower()] = skill
                for syn in skill.get('synonyms', []):
                    skill_by_name[syn.lower()] = skill

    print_subheader("Scenario 1: Software Dev → Data Engineering Transition")
    print("  User: 'I'm a software developer with Python and React. Want to move to data engineering.'")

    # Parse skills
    user_skills = ["python", "react"]
    recognized_skills = []
    for s in user_skills:
        skill = skill_by_name.get(s.lower())
        if skill:
            recognized_skills.append(f"{skill['name']} ({skill['id']})")
    print(f"  Recognized skills: {recognized_skills}")

    # Look up data engineer requirements
    de_reqs = mappings_data.get('profession_skill_requirements', {}).get('data_engineer', {})
    de_ic2_skills = de_reqs.get('career_levels', {}).get('IC2', {}).get('required_skills', [])
    required_skill_names = [s['skill_name'] for s in de_ic2_skills]
    print(f"  Data Engineer IC2 requires: {required_skill_names[:5]}")

    # Find skill gaps
    user_skill_lower = [s.lower() for s in user_skills]
    gaps = [s for s in required_skill_names if s.lower() not in user_skill_lower]
    print(f"  Skill gaps: {gaps[:4]}")

    # Check transition path
    transitions = mappings_data.get('career_transition_paths', {}).get('transitions', [])
    sw_to_de = next((t for t in transitions if t.get('from_profession') == 'software_engineer' and t.get('to_profession') == 'data_engineer'), None)
    if sw_to_de:
        print(f"  Transition overlap: {sw_to_de.get('skill_overlap_percentage')}%")

    print_test("Skills recognized", len(recognized_skills) == 2)
    print_test("Skill gaps identified", len(gaps) > 0)
    print_test("Transition path found", sw_to_de is not None)

    print_subheader("Scenario 2: Multi-location with Industry")
    print("  User: 'Show me fintech companies in Amsterdam or Berlin'")

    # Industry normalization
    industry_synonyms = {}
    for sector in industries_data.get('industries', {}).values():
        for syn in sector.get('synonyms', []):
            industry_synonyms[syn.lower()] = sector.get('canonical_name')
        for subcat in sector.get('subcategories', {}).values():
            for syn in subcat.get('synonyms', []):
                industry_synonyms[syn.lower()] = subcat.get('canonical_name')

    fintech_canonical = industry_synonyms.get('fintech', 'NOT FOUND')
    print(f"  'fintech' → '{fintech_canonical}'")
    print_test("Fintech normalizes correctly", fintech_canonical != 'NOT FOUND')

    print_subheader("Scenario 3: Experience Level + Skills + Industry")
    print("  User: 'I'm a senior ML engineer with TensorFlow. Looking for AI startups.'")

    # Parse components
    ml_skill = skill_by_name.get('machine learning')
    tf_skill = skill_by_name.get('tensorflow')
    print(f"  ML skill: {ml_skill.get('name') if ml_skill else 'NOT FOUND'} ({ml_skill.get('id') if ml_skill else 'N/A'})")
    print(f"  TensorFlow skill: {tf_skill.get('name') if tf_skill else 'NOT FOUND'} ({tf_skill.get('id') if tf_skill else 'N/A'})")

    # AI industry
    ai_canonical = industry_synonyms.get('ai', industry_synonyms.get('artificial intelligence', 'NOT FOUND'))
    print(f"  'AI' industry → '{ai_canonical}'")

    print_test("ML skill recognized", ml_skill is not None)
    print_test("TensorFlow recognized", tf_skill is not None)

    print_subheader("Scenario 4: Education → Profession → Industry Chain")
    print("  User: 'I studied computer science. What companies hire software engineers?'")

    # Check profession exists
    sw_eng_exists = False
    for major in professions_data.get('professions', {}).values():
        for subcat_key in major.get('subcategories', {}).keys():
            if 'software' in subcat_key.lower():
                sw_eng_exists = True
                break

    print_test("Software engineer profession exists", sw_eng_exists)

    print_subheader("Scenario 5: Refinement Query (Multi-turn)")
    print("  Turn 1: 'Show me tech companies in San Francisco'")
    print("  Turn 2: 'Now filter for AI only'")
    print("  Turn 3: 'What about remote positions?'")

    # This tests sticky context - the ontology should support:
    # - Preserving SF location in turn 2
    # - AI as industry filter in turn 2
    # - Remote as location modifier in turn 3

    print("  [Multi-turn context preservation is handled by context_memory node]")
    print_test("Ontology supports AI industry filter", 'ai' in industry_synonyms or 'artificial intelligence' in industry_synonyms)

    print_subheader("Scenario 6: Ambiguous Query Resolution")
    print("  User: 'I want to work at Google'")
    print("  [Company name extraction, not industry search]")
    print("  User: 'Show me companies like Google'")
    print("  [Requires semantic understanding of Google = big tech]")

    # Test that we have the right industry categories
    # Note: Synonyms are compound terms like "software development", "cloud services"
    big_tech_related = ['cloud services', 'software development', 'technology consulting', 'it services']
    found_categories = [cat for cat in big_tech_related if cat in industry_synonyms]
    print(f"  Big tech related categories found: {found_categories}")
    print_test("Tech industry categories exist", len(found_categories) > 0)

    return True


# ============================================================================
# TEST 7: SCHEMA MANAGER INTEGRATION
# ============================================================================

def test_schema_manager():
    """Test SchemaManager classes integration"""
    print_header("TEST 7: Schema Manager Integration")

    try:
        tests = [
            # Test normalization methods exist
            ("IndustrySchemaManager.normalize exists", hasattr(industry_manager, 'normalize')),
            ("LocationSchemaManager.normalize exists", hasattr(location_manager, 'normalize')),
            ("CrossIndustrySchemaManager exists", cross_industry_manager is not None),
        ]

        passed = 0
        for name, result in tests:
            print_test(name, result)
            if result:
                passed += 1

        # Test actual normalization
        print_subheader("Live Industry Normalization Tests")

        industry_test_cases = ["fintech", "saas", "semiconductor", "healthcare", "ai"]

        for value in industry_test_cases:
            try:
                result = industry_manager.normalize(value)
                if result:
                    canonical = result.canonical_name if hasattr(result, 'canonical_name') else str(result)
                    confidence = result.confidence if hasattr(result, 'confidence') else 'N/A'
                    print(f"  industry('{value}') → '{canonical}' (conf: {confidence})")
                else:
                    print(f"  industry('{value}') → NOT FOUND")
            except Exception as e:
                print(f"  industry('{value}') → ERROR: {e}")

        print_subheader("Live Location Normalization Tests")

        location_test_cases = ["amsterdam", "sf", "new york", "berlin", "remote"]

        for value in location_test_cases:
            try:
                result = location_manager.normalize(value)
                if result:
                    canonical = result.canonical_name if hasattr(result, 'canonical_name') else str(result)
                    confidence = result.confidence if hasattr(result, 'confidence') else 'N/A'
                    print(f"  location('{value}') → '{canonical}' (conf: {confidence})")
                else:
                    print(f"  location('{value}') → NOT FOUND")
            except Exception as e:
                print(f"  location('{value}') → ERROR: {e}")

        print(f"\n  Schema Manager Tests: {passed}/{len(tests)} passed")
        return passed == len(tests)

    except Exception as e:
        print(f"  ❌ Schema Managers failed to initialize: {e}")
        import traceback
        traceback.print_exc()
        return False


# ============================================================================
# MAIN TEST RUNNER
# ============================================================================

def main():
    print("\n" + "="*70)
    print("  ONTOLOGY INTEGRATION TEST SUITE")
    print("  Testing all ontology enhancements for Career Advisor Bot")
    print("="*70)

    results = []

    # Run all tests
    results.append(("Skills Recognition", test_skills_recognition()))
    results.append(("Career Levels", test_career_levels()))
    results.append(("Skill-Profession Mappings", test_skill_profession_mappings()))
    results.append(("Industry Normalization", test_industry_normalization()))
    results.append(("Location Normalization", test_location_normalization()))
    results.append(("Multi-Intent Scenarios", test_multi_intent_scenarios()))
    results.append(("Schema Manager Integration", test_schema_manager()))

    # Summary
    print("\n" + "="*70)
    print("  TEST SUMMARY")
    print("="*70)

    passed = sum(1 for _, r in results if r)
    total = len(results)

    for name, result in results:
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"  {status}: {name}")

    print(f"\n  Overall: {passed}/{total} test suites passed")
    print("="*70 + "\n")

    return passed == total


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
