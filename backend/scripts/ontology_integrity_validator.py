#!/usr/bin/env python3
"""
Ontology Referential Integrity Validator

Validates that all cross-references between ontology files are resolvable:
1. Profession keys in mapping files exist in professions.json
2. Industry labels in mapping files exist in industries.json
3. Skills in skill_profession_mappings exist in skills.json

Outputs a detailed coverage and mismatch report.

Author: System Architect
Date: 2025-12-18
"""

import json
from pathlib import Path
from typing import Dict, List, Set, Any, Tuple
from collections import defaultdict
from datetime import datetime

ONTOLOGY_DIR = Path(__file__).parent.parent / "ontologies"


def load_json(filename: str) -> Dict:
    """Load a JSON file from the ontologies directory."""
    filepath = ONTOLOGY_DIR / filename
    with open(filepath, 'r', encoding='utf-8') as f:
        return json.load(f)


# ============================================================================
# CANONICAL KEY EXTRACTORS
# ============================================================================

def extract_profession_keys(professions_data: Dict) -> Tuple[Set[str], Dict[str, str]]:
    """
    Extract all valid profession keys from professions.json.

    Returns:
        - Set of all valid keys (category keys + subcategory keys)
        - Dict mapping keys to canonical names for lookup
    """
    valid_keys = set()
    key_to_name = {}

    professions = professions_data.get("professions", {})

    for category_key, category_data in professions.items():
        # Add category key
        valid_keys.add(category_key)
        key_to_name[category_key] = category_data.get("canonical_name", category_key)

        # Add subcategory keys
        subcategories = category_data.get("subcategories", {})
        for subcat_key, subcat_data in subcategories.items():
            valid_keys.add(subcat_key)
            key_to_name[subcat_key] = subcat_data.get("canonical_name", subcat_key)

            # Add synonyms as valid lookups (normalized to lowercase)
            for synonym in subcat_data.get("synonyms", []):
                normalized = synonym.lower().replace(" ", "_")
                key_to_name[normalized] = subcat_data.get("canonical_name", subcat_key)

    return valid_keys, key_to_name


def extract_industry_keys(industries_data: Dict) -> Tuple[Set[str], Dict[str, str]]:
    """
    Extract all valid industry keys and canonical names from industries.json.

    Returns:
        - Set of all valid keys
        - Dict mapping canonical names (lowercase) to keys for reverse lookup
    """
    valid_keys = set()
    name_to_key = {}
    key_to_name = {}

    industries = industries_data.get("industries", {})

    for category_key, category_data in industries.items():
        valid_keys.add(category_key)
        canonical_name = category_data.get("canonical_name", category_key)
        key_to_name[category_key] = canonical_name
        name_to_key[canonical_name.lower()] = category_key

        # Add subcategory keys
        subcategories = category_data.get("subcategories", {})
        for subcat_key, subcat_data in subcategories.items():
            valid_keys.add(subcat_key)
            subcat_name = subcat_data.get("canonical_name", subcat_key)
            key_to_name[subcat_key] = subcat_name
            name_to_key[subcat_name.lower()] = subcat_key

            # Add synonyms
            for synonym in subcat_data.get("synonyms", []):
                name_to_key[synonym.lower()] = subcat_key

    return valid_keys, name_to_key


def extract_skill_ids_and_names(skills_data: Dict) -> Tuple[Set[str], Set[str], Dict[str, str]]:
    """
    Extract all valid skill IDs and names from skills.json.

    Returns:
        - Set of valid skill IDs
        - Set of valid skill names (lowercase)
        - Dict mapping skill names (lowercase) to IDs
    """
    skill_ids = set()
    skill_names = set()
    name_to_id = {}

    categories = skills_data.get("categories", {})

    for cat_key, cat_data in categories.items():
        subcategories = cat_data.get("subcategories", {})
        for subcat_key, subcat_data in subcategories.items():
            skills = subcat_data.get("skills", [])
            for skill in skills:
                skill_id = skill.get("id")
                skill_name = skill.get("name", "")

                if skill_id:
                    skill_ids.add(skill_id)
                if skill_name:
                    skill_names.add(skill_name.lower())
                    if skill_id:
                        name_to_id[skill_name.lower()] = skill_id

                # Add synonyms
                for synonym in skill.get("synonyms", []):
                    skill_names.add(synonym.lower())
                    if skill_id:
                        name_to_id[synonym.lower()] = skill_id

    return skill_ids, skill_names, name_to_id


# ============================================================================
# VALIDATORS
# ============================================================================

def validate_profession_to_industries(
    p2i_data: Dict,
    valid_profession_keys: Set[str],
    industry_name_to_key: Dict[str, str]
) -> Dict[str, Any]:
    """
    Validate profession_to_industries.json.

    Checks:
    1. All profession keys exist in professions.json
    2. All industry names resolve to industries.json
    """
    results = {
        "file": "profession_to_industries.json",
        "total_mappings": 0,
        "valid_profession_keys": 0,
        "invalid_profession_keys": [],
        "valid_industry_refs": 0,
        "invalid_industry_refs": [],
    }

    mappings = p2i_data.get("mappings", {})
    results["total_mappings"] = len(mappings)

    for prof_key, prof_data in mappings.items():
        # Check profession key
        if prof_key in valid_profession_keys:
            results["valid_profession_keys"] += 1
        else:
            results["invalid_profession_keys"].append(prof_key)

        # Check industry references
        industry_dist = prof_data.get("industry_distribution", {})
        for industry_list in [industry_dist.get("primary_industries", []),
                              industry_dist.get("secondary_industries", [])]:
            for industry_ref in industry_list:
                industry_name = industry_ref.get("industry", "")
                if industry_name.lower() in industry_name_to_key:
                    results["valid_industry_refs"] += 1
                else:
                    results["invalid_industry_refs"].append({
                        "profession": prof_key,
                        "industry": industry_name
                    })

    return results


def validate_skill_profession_mappings(
    spm_data: Dict,
    valid_profession_keys: Set[str],
    skill_ids: Set[str],
    skill_names: Set[str]
) -> Dict[str, Any]:
    """
    Validate skill_profession_mappings.json.

    Checks:
    1. All profession keys exist in professions.json
    2. All skill_ids exist in skills.json
    3. All skill_names exist in skills.json
    """
    results = {
        "file": "skill_profession_mappings.json",
        "total_mappings": 0,
        "valid_profession_keys": 0,
        "invalid_profession_keys": [],
        "valid_skill_refs": 0,
        "invalid_skill_refs": [],
        "skills_by_name_only": [],  # Have name but no valid ID
    }

    mappings = spm_data.get("profession_skill_requirements", {})
    results["total_mappings"] = len(mappings)

    for prof_key, prof_data in mappings.items():
        # Check profession key
        if prof_key in valid_profession_keys:
            results["valid_profession_keys"] += 1
        else:
            results["invalid_profession_keys"].append(prof_key)

        # Check skill references in career_levels
        career_levels = prof_data.get("career_levels", {})
        for level_key, level_data in career_levels.items():
            for skill_list_key in ["required_skills", "preferred_skills", "nice_to_have_skills"]:
                skills = level_data.get(skill_list_key, [])
                for skill_ref in skills:
                    skill_id = skill_ref.get("skill_id")
                    skill_name = skill_ref.get("skill_name", "")

                    # Check by ID first (preferred)
                    if skill_id and skill_id in skill_ids:
                        results["valid_skill_refs"] += 1
                    # Fall back to name check
                    elif skill_name.lower() in skill_names:
                        results["valid_skill_refs"] += 1
                        if skill_id and skill_id not in skill_ids:
                            results["skills_by_name_only"].append({
                                "profession": prof_key,
                                "skill_id": skill_id,
                                "skill_name": skill_name
                            })
                    else:
                        results["invalid_skill_refs"].append({
                            "profession": prof_key,
                            "level": level_key,
                            "skill_id": skill_id,
                            "skill_name": skill_name
                        })

    return results


def validate_industry_to_professions(
    i2p_data: Dict,
    valid_industry_keys: Set[str],
    profession_key_to_name: Dict[str, str]
) -> Dict[str, Any]:
    """
    Validate industry_to_professions.json.

    Checks:
    1. All industry keys exist in industries.json
    2. All profession names can be resolved
    """
    results = {
        "file": "industry_to_professions.json",
        "total_mappings": 0,
        "valid_industry_keys": 0,
        "invalid_industry_keys": [],
        "valid_profession_refs": 0,
        "invalid_profession_refs": [],
    }

    mappings = i2p_data.get("mappings", {})
    results["total_mappings"] = len(mappings)

    # Build reverse lookup: canonical name -> key
    name_to_key = {v.lower(): k for k, v in profession_key_to_name.items()}

    for industry_key, industry_data in mappings.items():
        # Check industry key
        if industry_key in valid_industry_keys:
            results["valid_industry_keys"] += 1
        else:
            results["invalid_industry_keys"].append(industry_key)

        # Check profession references
        prof_opps = industry_data.get("profession_opportunities", {})
        for category_key, category_data in prof_opps.items():
            professions = category_data.get("professions", [])
            for prof_ref in professions:
                prof_name = prof_ref.get("profession", "")
                # Check if profession name resolves
                if prof_name.lower() in name_to_key or prof_name.lower().replace(" ", "_") in profession_key_to_name:
                    results["valid_profession_refs"] += 1
                else:
                    results["invalid_profession_refs"].append({
                        "industry": industry_key,
                        "profession": prof_name
                    })

    return results


def validate_education_to_professions(
    e2p_data: Dict,
    valid_profession_keys: Set[str],
    profession_key_to_name: Dict[str, str]
) -> Dict[str, Any]:
    """
    Validate education_to_professions.json.
    """
    results = {
        "file": "education_to_professions.json",
        "total_mappings": 0,
        "valid_profession_refs": 0,
        "invalid_profession_refs": [],
    }

    # Build reverse lookup
    name_to_key = {v.lower(): k for k, v in profession_key_to_name.items()}

    mappings = e2p_data.get("mappings", {})
    results["total_mappings"] = len(mappings)

    for edu_key, edu_data in mappings.items():
        career_paths = edu_data.get("career_paths", {})
        for path_key, path_data in career_paths.items():
            professions = path_data.get("professions", [])
            for prof_ref in professions:
                prof_name = prof_ref.get("profession", "")
                if (prof_name.lower() in name_to_key or
                    prof_name.lower().replace(" ", "_") in valid_profession_keys):
                    results["valid_profession_refs"] += 1
                else:
                    results["invalid_profession_refs"].append({
                        "education": edu_key,
                        "profession": prof_name
                    })

    return results


def validate_education_to_industries(
    e2i_data: Dict,
    industry_name_to_key: Dict[str, str]
) -> Dict[str, Any]:
    """
    Validate education_to_industries.json.
    """
    results = {
        "file": "education_to_industries.json",
        "total_mappings": 0,
        "valid_industry_refs": 0,
        "invalid_industry_refs": [],
    }

    mappings = e2i_data.get("mappings", {})
    results["total_mappings"] = len(mappings)

    for edu_key, edu_data in mappings.items():
        industry_paths = edu_data.get("industry_paths", {})
        for path_key, path_data in industry_paths.items():
            industries = path_data.get("industries", [])
            for ind_ref in industries:
                ind_name = ind_ref.get("industry", "")
                if ind_name.lower() in industry_name_to_key:
                    results["valid_industry_refs"] += 1
                else:
                    results["invalid_industry_refs"].append({
                        "education": edu_key,
                        "industry": ind_name
                    })

    return results


# ============================================================================
# MAIN VALIDATOR
# ============================================================================

def run_full_validation() -> Dict[str, Any]:
    """
    Run complete referential integrity validation across all ontology files.
    """
    print("\n" + "="*80)
    print("ONTOLOGY REFERENTIAL INTEGRITY VALIDATOR")
    print(f"Started: {datetime.now().isoformat()}")
    print("="*80)

    # Load source files
    print("\nLoading source ontologies...")
    professions_data = load_json("professions.json")
    industries_data = load_json("industries.json")
    skills_data = load_json("skills.json")

    # Extract canonical keys
    print("Extracting canonical keys...")
    profession_keys, profession_key_to_name = extract_profession_keys(professions_data)
    industry_keys, industry_name_to_key = extract_industry_keys(industries_data)
    skill_ids, skill_names, skill_name_to_id = extract_skill_ids_and_names(skills_data)

    print(f"  - Profession keys: {len(profession_keys)}")
    print(f"  - Industry keys: {len(industry_keys)}")
    print(f"  - Skill IDs: {len(skill_ids)}")
    print(f"  - Skill names: {len(skill_names)}")

    # Load mapping files
    print("\nLoading mapping files...")
    p2i_data = load_json("profession_to_industries.json")
    spm_data = load_json("skill_profession_mappings.json")
    i2p_data = load_json("industry_to_professions.json")
    e2p_data = load_json("education_to_professions.json")
    e2i_data = load_json("education_to_industries.json")

    # Run validations
    print("\nRunning validations...")

    results = {
        "validation_timestamp": datetime.now().isoformat(),
        "source_counts": {
            "profession_keys": len(profession_keys),
            "industry_keys": len(industry_keys),
            "skill_ids": len(skill_ids),
            "skill_names": len(skill_names),
        },
        "validations": []
    }

    # Validate profession_to_industries
    print("\n1. Validating profession_to_industries.json...")
    p2i_results = validate_profession_to_industries(p2i_data, profession_keys, industry_name_to_key)
    results["validations"].append(p2i_results)
    print(f"   Profession keys: {p2i_results['valid_profession_keys']}/{p2i_results['total_mappings']} valid")
    print(f"   Industry refs: {p2i_results['valid_industry_refs']} valid, {len(p2i_results['invalid_industry_refs'])} invalid")

    # Validate skill_profession_mappings
    print("\n2. Validating skill_profession_mappings.json...")
    spm_results = validate_skill_profession_mappings(spm_data, profession_keys, skill_ids, skill_names)
    results["validations"].append(spm_results)
    print(f"   Profession keys: {spm_results['valid_profession_keys']}/{spm_results['total_mappings']} valid")
    print(f"   Skill refs: {spm_results['valid_skill_refs']} valid, {len(spm_results['invalid_skill_refs'])} invalid")

    # Validate industry_to_professions
    print("\n3. Validating industry_to_professions.json...")
    i2p_results = validate_industry_to_professions(i2p_data, industry_keys, profession_key_to_name)
    results["validations"].append(i2p_results)
    print(f"   Industry keys: {i2p_results['valid_industry_keys']}/{i2p_results['total_mappings']} valid")
    print(f"   Profession refs: {i2p_results['valid_profession_refs']} valid, {len(i2p_results['invalid_profession_refs'])} invalid")

    # Validate education_to_professions
    print("\n4. Validating education_to_professions.json...")
    e2p_results = validate_education_to_professions(e2p_data, profession_keys, profession_key_to_name)
    results["validations"].append(e2p_results)
    print(f"   Profession refs: {e2p_results['valid_profession_refs']} valid, {len(e2p_results['invalid_profession_refs'])} invalid")

    # Validate education_to_industries
    print("\n5. Validating education_to_industries.json...")
    e2i_results = validate_education_to_industries(e2i_data, industry_name_to_key)
    results["validations"].append(e2i_results)
    print(f"   Industry refs: {e2i_results['valid_industry_refs']} valid, {len(e2i_results['invalid_industry_refs'])} invalid")

    # Summary
    print("\n" + "="*80)
    print("VALIDATION SUMMARY")
    print("="*80)

    total_issues = 0
    for v in results["validations"]:
        issues = (
            len(v.get("invalid_profession_keys", [])) +
            len(v.get("invalid_industry_keys", [])) +
            len(v.get("invalid_industry_refs", [])) +
            len(v.get("invalid_profession_refs", [])) +
            len(v.get("invalid_skill_refs", []))
        )
        total_issues += issues
        status = "✓ PASS" if issues == 0 else f"✗ {issues} issues"
        print(f"  {v['file']}: {status}")

    print(f"\nTotal issues: {total_issues}")

    if total_issues > 0:
        print("\n" + "="*80)
        print("DETAILED ISSUES")
        print("="*80)

        for v in results["validations"]:
            file_issues = []

            if v.get("invalid_profession_keys"):
                file_issues.append(("Missing profession keys", v["invalid_profession_keys"][:10]))
            if v.get("invalid_industry_keys"):
                file_issues.append(("Missing industry keys", v["invalid_industry_keys"][:10]))
            if v.get("invalid_industry_refs"):
                file_issues.append(("Unresolvable industry names",
                    [r["industry"] for r in v["invalid_industry_refs"][:10]]))
            if v.get("invalid_profession_refs"):
                file_issues.append(("Unresolvable profession names",
                    [r["profession"] for r in v["invalid_profession_refs"][:10]]))
            if v.get("invalid_skill_refs"):
                file_issues.append(("Unresolvable skills",
                    [f"{r['skill_name']} ({r['skill_id']})" for r in v["invalid_skill_refs"][:10]]))

            if file_issues:
                print(f"\n{v['file']}:")
                for issue_type, items in file_issues:
                    print(f"  {issue_type}:")
                    for item in items:
                        print(f"    - {item}")
                    if len(items) < len(v.get(issue_type.lower().replace(" ", "_"), [])):
                        print(f"    ... and more")

    results["total_issues"] = total_issues
    results["status"] = "PASS" if total_issues == 0 else "FAIL"

    return results


def main():
    """Main entry point."""
    results = run_full_validation()

    # Save detailed results to JSON
    output_path = ONTOLOGY_DIR / "integrity_report.json"
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    print(f"\nDetailed report saved to: {output_path}")

    # Exit with appropriate code
    exit(0 if results["status"] == "PASS" else 1)


if __name__ == "__main__":
    main()
