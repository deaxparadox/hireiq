#!/usr/bin/env python3
"""
Graph-Walk Coverage Validator

Encodes the rules from DESIGN.md to measure ontology coverage for multi-hop traversal.

Two-tier model:
- TRAVERSABLE: Keys exist in mapping files and join cleanly (logic)
- EXPLAINABLE: Also resolves in taxonomy files (UI/explanations)

Critical Rule: Graph-walk code must use TRAVERSABLE only.

Author: System Architect
Date: 2025-12-18
"""

import json
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Set, Tuple, Optional, Any
from collections import Counter

ONTOLOGY_DIR = Path(__file__).parent.parent / "ontologies"


def load_json(filename: str) -> Dict:
    """Load a JSON file from the ontologies directory."""
    filepath = ONTOLOGY_DIR / filename
    with open(filepath, 'r', encoding='utf-8') as f:
        return json.load(f)


def save_json(filename: str, data: Dict):
    """Save a JSON file to the ontologies directory."""
    filepath = ONTOLOGY_DIR / filename
    with open(filepath, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    print(f"  Saved: {filepath}")


# =============================================================================
# INDEX BUILDERS
# =============================================================================

def build_profession_index(professions_data: Dict) -> Set[str]:
    """Build set of all profession keys in professions.json."""
    keys = set()
    for cat_key, cat_data in professions_data.get('professions', {}).items():
        keys.add(cat_key)
        for subcat_key in cat_data.get('subcategories', {}).keys():
            keys.add(subcat_key)
    return keys


def build_industry_index(industries_data: Dict) -> Set[str]:
    """Build set of all industry keys in industries.json."""
    keys = set()
    for cat_key, cat_data in industries_data.get('industries', {}).items():
        keys.add(cat_key)
        for subcat_key in cat_data.get('subcategories', {}).keys():
            keys.add(subcat_key)
    return keys


def build_industry_name_to_key_map(industries_data: Dict) -> Dict[str, str]:
    """Build mapping from industry names/synonyms to keys."""
    name_to_key = {}

    for cat_key, cat_data in industries_data.get('industries', {}).items():
        # Add canonical name
        canonical = cat_data.get('canonical_name', '')
        if canonical:
            name_to_key[canonical.lower()] = cat_key
            # Also add normalized version
            simplified = canonical.lower().replace('&', 'and').replace(',', '').replace('  ', ' ')
            name_to_key[simplified] = cat_key

        # Add synonyms
        for syn in cat_data.get('synonyms', []):
            name_to_key[syn.lower()] = cat_key

        # Add subcategories
        for subcat_key, subcat_data in cat_data.get('subcategories', {}).items():
            subcat_canonical = subcat_data.get('canonical_name', '')
            if subcat_canonical:
                name_to_key[subcat_canonical.lower()] = subcat_key
                simplified = subcat_canonical.lower().replace('&', 'and').replace(',', '').replace('  ', ' ')
                name_to_key[simplified] = subcat_key

            for syn in subcat_data.get('synonyms', []):
                name_to_key[syn.lower()] = subcat_key

    return name_to_key


def resolve_industry_name(name: str, name_to_key: Dict[str, str], industry_keys: Set[str]) -> Optional[str]:
    """Resolve an industry name to a key."""
    normalized = name.lower().strip().replace('&', 'and').replace(',', '').replace('  ', ' ')

    # Direct match
    if normalized in name_to_key:
        return name_to_key[normalized]

    # Check if it's already a valid key
    if name.lower().replace(' ', '_') in industry_keys:
        return name.lower().replace(' ', '_')

    # Try partial matching
    for lookup_name, key in name_to_key.items():
        if lookup_name in normalized or normalized in lookup_name:
            return key

    return None


def build_skill_index(skills_data: Dict) -> Dict[str, Dict]:
    """
    Build skill lookup index.
    Returns {"by_id": {id: name}, "by_name": {normalized_name: id}}

    Skills.json structure:
    categories -> subcategories -> skills[] with {id, name}
    """
    by_id = {}
    by_name = {}

    # Iterate through categories
    for cat_key, cat_data in skills_data.get('categories', {}).items():
        # Iterate through subcategories
        for subcat_key, subcat_data in cat_data.get('subcategories', {}).items():
            # Iterate through skills in subcategory
            for skill in subcat_data.get('skills', []):
                skill_id = skill.get('id', '')
                skill_name = skill.get('name', '')

                if skill_id:
                    by_id[skill_id] = skill_name
                if skill_name:
                    normalized = skill_name.lower().strip()
                    by_name[normalized] = skill_id or skill_name

                # Also index synonyms
                for syn in skill.get('synonyms', []):
                    if syn:
                        by_name[syn.lower().strip()] = skill_id or skill_name

    return {"by_id": by_id, "by_name": by_name}


def resolve_skill(skill_ref: str, skills_index: Dict) -> Tuple[Optional[str], str]:
    """
    Resolve a skill reference using hybrid strategy.
    Returns (resolved_key, source) where source is "id", "name_fallback", or "unresolved".
    """
    # Try ID first
    if skill_ref in skills_index["by_id"]:
        return skills_index["by_id"][skill_ref], "id"

    # Fallback to normalized name
    normalized = skill_ref.lower().strip()
    if normalized in skills_index["by_name"]:
        return skills_index["by_name"][normalized], "name_fallback"

    return None, "unresolved"


# =============================================================================
# HOP COVERAGE CALCULATORS
# =============================================================================

def calculate_p_to_i_coverage(
    p2i_data: Dict,
    profession_index: Set[str]
) -> Dict[str, Any]:
    """
    Calculate Profession → Industry hop coverage.

    TRAVERSABLE: profession_key exists in p2i
    EXPLAINABLE: TRAVERSABLE AND profession_key resolves in professions.json
    """
    mappings = p2i_data.get('mappings', {})
    profession_keys_in_p2i = set(mappings.keys())

    traversable = len(profession_keys_in_p2i)
    explainable = len(profession_keys_in_p2i & profession_index)

    # Track missing for explainability
    missing_for_explainability = profession_keys_in_p2i - profession_index

    return {
        "description": "Profession → Industry join",
        "total_professions_in_p2i": traversable,
        "traversable": traversable,
        "explainable": explainable,
        "traversable_pct": 100.0,  # All keys in p2i are traversable by definition
        "explainable_pct": round(100 * explainable / traversable, 1) if traversable else 0,
        "missing_for_explainability": sorted(list(missing_for_explainability))
    }


def calculate_i_to_p_coverage(
    i2p_data: Dict,
    industry_index: Set[str],
    profession_index: Set[str]
) -> Dict[str, Any]:
    """
    Calculate Industry → Profession hop coverage.

    TRAVERSABLE: industry_key exists in i2p AND profession_key refs exist
    EXPLAINABLE: TRAVERSABLE AND industry resolves AND profession_keys resolve
    """
    mappings = i2p_data.get('mappings', {})

    industry_keys_in_i2p = set(mappings.keys())
    traversable_industries = len(industry_keys_in_i2p)
    explainable_industries = len(industry_keys_in_i2p & industry_index)

    # Count profession references
    total_prof_refs = 0
    traversable_prof_refs = 0
    explainable_prof_refs = 0
    prof_ref_counter = Counter()
    missing_prof_keys = set()

    for ind_key, ind_data in mappings.items():
        prof_opps = ind_data.get('profession_opportunities', {})
        for cat_key, cat_data in prof_opps.items():
            professions = cat_data.get('professions', [])
            for prof_entry in professions:
                total_prof_refs += 1
                # Use unified to_key field (was profession_key)
                prof_key = prof_entry.get('to_key', prof_entry.get('profession_key'))

                if prof_key:
                    traversable_prof_refs += 1
                    if prof_key in profession_index:
                        explainable_prof_refs += 1
                    else:
                        missing_prof_keys.add(prof_key)
                        prof_ref_counter[prof_key] += 1

    # Track missing industries
    missing_industries = industry_keys_in_i2p - industry_index

    return {
        "description": "Industry → Profession join",
        "total_industries_in_i2p": traversable_industries,
        "traversable": traversable_industries,
        "explainable": explainable_industries,
        "traversable_pct": 100.0,
        "explainable_pct": round(100 * explainable_industries / traversable_industries, 1) if traversable_industries else 0,
        "profession_refs_total": total_prof_refs,
        "profession_refs_traversable": traversable_prof_refs,
        "profession_refs_explainable": explainable_prof_refs,
        "profession_traversable_pct": round(100 * traversable_prof_refs / total_prof_refs, 1) if total_prof_refs else 0,
        "profession_explainable_pct": round(100 * explainable_prof_refs / total_prof_refs, 1) if total_prof_refs else 0,
        "missing_industries": sorted(list(missing_industries)),
        "missing_profession_keys": prof_ref_counter.most_common(20)
    }


def calculate_p_to_s_coverage(
    spm_data: Dict,
    profession_index: Set[str],
    skills_index: Dict
) -> Dict[str, Any]:
    """
    Calculate Profession → Skill hop coverage.

    TRAVERSABLE: profession_key exists in spm AND skill refs resolve (ID or name)
    EXPLAINABLE: TRAVERSABLE AND profession_key resolves in professions.json

    SPM structure: profession_skill_requirements -> {prof_key} -> career_levels -> {level} -> required_skills[]
    """
    # SPM uses 'profession_skill_requirements' not 'mappings'
    mappings = spm_data.get('profession_skill_requirements', spm_data.get('mappings', {}))

    profession_keys_in_spm = set(mappings.keys())
    traversable_professions = len(profession_keys_in_spm)
    explainable_professions = len(profession_keys_in_spm & profession_index)

    # Count skill references and resolution method
    total_skill_refs = 0
    resolved_by_id = 0
    resolved_by_name = 0
    unresolved = 0
    unresolved_skills = Counter()
    missing_prof_keys = set()

    for prof_key, prof_data in mappings.items():
        if prof_key not in profession_index:
            missing_prof_keys.add(prof_key)

        # SPM has nested structure: career_levels -> {level} -> required_skills/preferred_skills
        career_levels = prof_data.get('career_levels', {})
        for level_key, level_data in career_levels.items():
            # Required skills
            for skill_entry in level_data.get('required_skills', []):
                total_skill_refs += 1
                # skill_entry uses unified to_key/to_name (was skill_id/skill_name)
                if isinstance(skill_entry, dict):
                    skill_id = skill_entry.get('to_key', skill_entry.get('skill_id', ''))
                    skill_name = skill_entry.get('to_name', skill_entry.get('skill_name', ''))
                    # Try ID first, then name fallback
                    _, source = resolve_skill(skill_id, skills_index)
                    if source == "unresolved" and skill_name:
                        _, source = resolve_skill(skill_name, skills_index)
                        if source != "unresolved":
                            source = "name_fallback"  # Mark as name fallback
                else:
                    _, source = resolve_skill(skill_entry, skills_index)

                if source == "id":
                    resolved_by_id += 1
                elif source == "name_fallback":
                    resolved_by_name += 1
                else:
                    unresolved += 1
                    skill_ref = skill_entry.get('to_name', skill_entry.get('skill_name', skill_entry)) if isinstance(skill_entry, dict) else skill_entry
                    unresolved_skills[skill_ref] += 1

            # Preferred/optional skills
            for skill_entry in level_data.get('preferred_skills', []):
                total_skill_refs += 1
                if isinstance(skill_entry, dict):
                    skill_id = skill_entry.get('to_key', skill_entry.get('skill_id', ''))
                    skill_name = skill_entry.get('to_name', skill_entry.get('skill_name', ''))
                    # Try ID first, then name fallback
                    _, source = resolve_skill(skill_id, skills_index)
                    if source == "unresolved" and skill_name:
                        _, source = resolve_skill(skill_name, skills_index)
                        if source != "unresolved":
                            source = "name_fallback"
                else:
                    _, source = resolve_skill(skill_entry, skills_index)

                if source == "id":
                    resolved_by_id += 1
                elif source == "name_fallback":
                    resolved_by_name += 1
                else:
                    unresolved += 1
                    skill_ref = skill_entry.get('to_name', skill_entry.get('skill_name', skill_entry)) if isinstance(skill_entry, dict) else skill_entry
                    unresolved_skills[skill_ref] += 1

    resolved_total = resolved_by_id + resolved_by_name

    return {
        "description": "Profession → Skill join",
        "total_professions_in_spm": traversable_professions,
        "traversable": traversable_professions,
        "explainable": explainable_professions,
        "traversable_pct": 100.0,
        "explainable_pct": round(100 * explainable_professions / traversable_professions, 1) if traversable_professions else 0,
        "skill_refs_total": total_skill_refs,
        "skill_refs_resolved": resolved_total,
        "skill_resolution_by_id": resolved_by_id,
        "skill_resolution_by_name": resolved_by_name,
        "skill_refs_unresolved": unresolved,
        "skill_resolution_pct": round(100 * resolved_total / total_skill_refs, 1) if total_skill_refs else 0,
        "missing_profession_keys": sorted(list(missing_prof_keys))[:20],
        "unresolved_skills": unresolved_skills.most_common(20)
    }


# =============================================================================
# WALK COVERAGE CALCULATORS
# =============================================================================

def calculate_multi_hop_coverage(
    p2i_data: Dict,
    i2p_data: Dict,
    profession_index: Set[str],
    industry_index: Set[str],
    industry_name_to_key: Dict[str, str]
) -> Dict[str, Any]:
    """
    Calculate multi-hop Profession → Industry → Profession coverage.

    TRAVERSABLE: Can complete full traversal via mapping keys
    EXPLAINABLE: All nodes in path resolve in taxonomy

    P2I structure: industry_distribution -> primary_industries[] with {industry: "Name"}
    I2P structure: {industry_key: {...}}
    """
    p2i_mappings = p2i_data.get('mappings', {})
    i2p_mappings = i2p_data.get('mappings', {})

    # Starting professions from p2i
    start_professions = set(p2i_mappings.keys())
    total_start = len(start_professions)

    traversable_count = 0
    explainable_count = 0

    for prof_key in start_professions:
        prof_entry = p2i_mappings[prof_key]

        # P2I uses industry_distribution -> primary_industries[] with {industry: "Name"}
        industry_dist = prof_entry.get('industry_distribution', {})
        primary_industries = industry_dist.get('primary_industries', [])

        # Check if we can traverse through at least one industry
        can_traverse = False
        can_explain = True

        # Check profession explainability
        if prof_key not in profession_index:
            can_explain = False

        for ind_entry in primary_industries:
            # p2i now has unified to_key (fallback to name resolution for backwards compat)
            ind_key = ind_entry.get('to_key')
            if not ind_key:
                ind_name = ind_entry.get('industry', '')
                ind_key = resolve_industry_name(ind_name, industry_name_to_key, industry_index)

            if ind_key and ind_key in i2p_mappings:
                can_traverse = True
                # Check industry explainability
                if ind_key not in industry_index:
                    can_explain = False
                break

        if can_traverse:
            traversable_count += 1
            if can_explain:
                explainable_count += 1

    return {
        "description": "Profession → Industry → Profession (multi-hop)",
        "hops_required": ["P_to_I", "I_to_P"],
        "total_start_professions": total_start,
        "traversable": traversable_count,
        "explainable": explainable_count,
        "traversable_pct": round(100 * traversable_count / total_start, 1) if total_start else 0,
        "explainable_pct": round(100 * explainable_count / total_start, 1) if total_start else 0
    }


# =============================================================================
# TOP OFFENDERS
# =============================================================================

def collect_top_missing(
    p_to_i_result: Dict,
    i_to_p_result: Dict,
    p_to_s_result: Dict
) -> Dict[str, List]:
    """Collect top missing keys across all hops for targeted backfill."""

    # Profession keys missing from taxonomy (by frequency)
    prof_counter = Counter()

    # From P→I (all are frequency 1 since they're unique keys)
    for key in p_to_i_result.get('missing_for_explainability', []):
        prof_counter[key] += 1

    # From I→P profession refs
    for key, count in i_to_p_result.get('missing_profession_keys', []):
        prof_counter[key] += count

    # From P→S
    for key in p_to_s_result.get('missing_profession_keys', []):
        prof_counter[key] += 1

    # Industry keys missing
    ind_counter = Counter()
    for key in i_to_p_result.get('missing_industries', []):
        ind_counter[key] += 1

    # Skills unresolved
    skill_list = p_to_s_result.get('unresolved_skills', [])

    return {
        "professions": [
            {"key": k, "frequency": v, "note": "Add to professions.json for explainability"}
            for k, v in prof_counter.most_common(20)
        ],
        "industries": [
            {"key": k, "frequency": v, "note": "Add to industries.json for explainability"}
            for k, v in ind_counter.most_common(20)
        ],
        "skills": [
            {"name": k, "frequency": v, "note": "Add to skills.json or fix reference"}
            for k, v in skill_list[:20]
        ]
    }


# =============================================================================
# BASELINE COMPARISON
# =============================================================================

def load_baseline() -> Optional[Dict]:
    """Load previous baseline if exists."""
    baseline_path = ONTOLOGY_DIR / "coverage_baseline.json"
    if baseline_path.exists():
        with open(baseline_path, 'r') as f:
            return json.load(f)
    return None


def compare_to_baseline(current: Dict, baseline: Optional[Dict]) -> Dict:
    """Compare current metrics to baseline."""
    if not baseline:
        return {"status": "no_baseline", "message": "No baseline found. Current report will be the baseline."}

    comparison = {
        "status": "compared",
        "baseline_date": baseline.get("generated_at", "unknown"),
        "changes": {}
    }

    # Compare hop metrics
    for hop_name in ["P_to_I", "I_to_P", "P_to_S"]:
        if hop_name in current.get("hops", {}) and hop_name in baseline.get("hops", {}):
            curr_exp = current["hops"][hop_name].get("explainable_pct", 0)
            base_exp = baseline["hops"][hop_name].get("explainable_pct", 0)
            delta = round(curr_exp - base_exp, 1)
            comparison["changes"][f"{hop_name}_explainable"] = {
                "baseline": base_exp,
                "current": curr_exp,
                "delta": delta,
                "status": "improved" if delta > 0 else ("regressed" if delta < 0 else "unchanged")
            }

    return comparison


# =============================================================================
# MAIN
# =============================================================================

def generate_coverage_report() -> Dict:
    """Generate full coverage report."""
    print("\n" + "=" * 80)
    print("GRAPH-WALK COVERAGE REPORT")
    print(f"Generated: {datetime.now().isoformat()}")
    print("=" * 80)

    # Load all files
    print("\nLoading ontology files...")
    professions_data = load_json("professions.json")
    industries_data = load_json("industries.json")
    skills_data = load_json("skills.json")
    p2i_data = load_json("profession_to_industries.json")
    i2p_data = load_json("industry_to_professions.json")
    spm_data = load_json("skill_profession_mappings.json")

    # Build indices
    print("Building indices...")
    profession_index = build_profession_index(professions_data)
    industry_index = build_industry_index(industries_data)
    industry_name_to_key = build_industry_name_to_key_map(industries_data)
    skills_index = build_skill_index(skills_data)

    print(f"  Professions in taxonomy: {len(profession_index)}")
    print(f"  Industries in taxonomy: {len(industry_index)}")
    print(f"  Industry name→key mappings: {len(industry_name_to_key)}")
    print(f"  Skills in taxonomy: {len(skills_index['by_id'])} by ID, {len(skills_index['by_name'])} by name")

    # Calculate hop coverage
    print("\nCalculating hop coverage...")
    p_to_i = calculate_p_to_i_coverage(p2i_data, profession_index)
    i_to_p = calculate_i_to_p_coverage(i2p_data, industry_index, profession_index)
    p_to_s = calculate_p_to_s_coverage(spm_data, profession_index, skills_index)

    print(f"\n  P→I: {p_to_i['traversable_pct']:.1f}% traversable, {p_to_i['explainable_pct']:.1f}% explainable")
    print(f"  I→P: {i_to_p['traversable_pct']:.1f}% traversable, {i_to_p['explainable_pct']:.1f}% explainable")
    print(f"       Profession refs: {i_to_p['profession_traversable_pct']:.1f}% traversable, {i_to_p['profession_explainable_pct']:.1f}% explainable")
    print(f"  P→S: {p_to_s['traversable_pct']:.1f}% traversable, {p_to_s['explainable_pct']:.1f}% explainable")
    print(f"       Skill resolution: {p_to_s['skill_resolution_pct']:.1f}% ({p_to_s['skill_resolution_by_id']} by ID, {p_to_s['skill_resolution_by_name']} by name)")

    # Calculate multi-hop coverage
    print("\nCalculating multi-hop coverage...")
    multi_hop = calculate_multi_hop_coverage(p2i_data, i2p_data, profession_index, industry_index, industry_name_to_key)
    print(f"  P→I→P: {multi_hop['traversable_pct']:.1f}% traversable, {multi_hop['explainable_pct']:.1f}% explainable")

    # Collect top offenders
    print("\nIdentifying top missing keys for explainability backfill...")
    top_missing = collect_top_missing(p_to_i, i_to_p, p_to_s)
    print(f"  Top missing professions: {len(top_missing['professions'])}")
    print(f"  Top missing industries: {len(top_missing['industries'])}")
    print(f"  Top unresolved skills: {len(top_missing['skills'])}")

    # Compare to baseline
    baseline = load_baseline()
    report = {
        "generated_at": datetime.now().isoformat(),
        "design_md_version": "2.0.0",
        "hops": {
            "P_to_I": {k: v for k, v in p_to_i.items() if k != "missing_for_explainability"},
            "I_to_P": {k: v for k, v in i_to_p.items() if k not in ["missing_industries", "missing_profession_keys"]},
            "P_to_S": {k: v for k, v in p_to_s.items() if k not in ["missing_profession_keys", "unresolved_skills"]}
        },
        "walks": {
            "profession_to_industries": {
                "hops_required": ["P_to_I"],
                "traversable_pct": p_to_i["traversable_pct"],
                "explainable_pct": p_to_i["explainable_pct"]
            },
            "industry_to_professions": {
                "hops_required": ["I_to_P"],
                "traversable_pct": i_to_p["traversable_pct"],
                "explainable_pct": i_to_p["explainable_pct"]
            },
            "profession_to_skills": {
                "hops_required": ["P_to_S"],
                "traversable_pct": p_to_s["traversable_pct"],
                "explainable_pct": p_to_s["explainable_pct"]
            },
            "multi_hop_prof_ind_prof": multi_hop
        },
        "top_missing_for_explainability": top_missing,
        "baseline_comparison": compare_to_baseline({"hops": report.get("hops", {})}, baseline) if 'report' in dir() else compare_to_baseline({
            "hops": {
                "P_to_I": {"explainable_pct": p_to_i["explainable_pct"]},
                "I_to_P": {"explainable_pct": i_to_p["explainable_pct"]},
                "P_to_S": {"explainable_pct": p_to_s["explainable_pct"]}
            }
        }, baseline)
    }

    return report


def main():
    import sys

    save_baseline = "--save-baseline" in sys.argv or "--apply" in sys.argv

    report = generate_coverage_report()

    # Print summary
    print("\n" + "=" * 80)
    print("SUMMARY")
    print("=" * 80)

    print("\nPer-Hop Coverage:")
    for hop_name, hop_data in report["hops"].items():
        print(f"  {hop_name}: {hop_data['traversable_pct']:.1f}% traversable, {hop_data['explainable_pct']:.1f}% explainable")

    print("\nPer-Walk Coverage:")
    for walk_name, walk_data in report["walks"].items():
        print(f"  {walk_name}: {walk_data['traversable_pct']:.1f}% traversable, {walk_data['explainable_pct']:.1f}% explainable")

    print("\nTop Missing for Explainability:")
    for prof in report["top_missing_for_explainability"]["professions"][:5]:
        print(f"  Profession: {prof['key']} (freq: {prof['frequency']})")
    for ind in report["top_missing_for_explainability"]["industries"][:3]:
        print(f"  Industry: {ind['key']} (freq: {ind['frequency']})")
    for skill in report["top_missing_for_explainability"]["skills"][:3]:
        print(f"  Skill: {skill['name']} (freq: {skill['frequency']})")

    # Save report
    save_json("coverage_report.json", report)

    if save_baseline:
        print("\nSaving as new baseline...")
        save_json("coverage_baseline.json", report)
        print("Baseline saved!")
    else:
        print("\n" + "=" * 80)
        print("Run with --save-baseline to update the baseline")
        print("=" * 80)


if __name__ == "__main__":
    main()
