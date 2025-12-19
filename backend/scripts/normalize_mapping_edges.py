#!/usr/bin/env python3
"""
Normalize all mapping files to use unified to_key/to_name edge format.

This script adds:
- to_key: stable key for graph traversal
- to_name: human-readable name for UI

Run from backend directory:
    python scripts/normalize_mapping_edges.py
"""

import json
from pathlib import Path
from datetime import datetime
from typing import Dict, Optional, Tuple

ONTOLOGIES_DIR = Path(__file__).parent.parent / "ontologies"


def load_json(filename: str) -> dict:
    """Load JSON file from ontologies directory."""
    with open(ONTOLOGIES_DIR / filename, 'r', encoding='utf-8') as f:
        return json.load(f)


def save_json(filename: str, data: dict) -> None:
    """Save JSON file to ontologies directory."""
    with open(ONTOLOGIES_DIR / filename, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    print(f"  Saved: {filename}")


def build_industry_name_to_key(industries_data: dict) -> Dict[str, str]:
    """Build lookup from industry names/synonyms to keys."""
    name_to_key = {}

    for ind_key, ind_data in industries_data.get('industries', {}).items():
        # Canonical name
        canonical = ind_data.get('canonical_name', '')
        if canonical:
            name_to_key[canonical.lower()] = ind_key
            # Also add simplified versions
            simplified = canonical.lower().replace('&', 'and').replace(',', '').replace('/', ' ').strip()
            name_to_key[simplified] = ind_key

        # Synonyms
        for syn in ind_data.get('synonyms', []):
            name_to_key[syn.lower()] = ind_key

        # Subcategories
        for sub_key, sub_data in ind_data.get('subcategories', {}).items():
            sub_canonical = sub_data.get('canonical_name', '')
            if sub_canonical:
                name_to_key[sub_canonical.lower()] = sub_key
            for syn in sub_data.get('synonyms', []):
                name_to_key[syn.lower()] = sub_key

    return name_to_key


def build_profession_name_to_key(professions_data: dict) -> Dict[str, str]:
    """Build lookup from profession names/synonyms to keys."""
    name_to_key = {}

    for cat_key, cat_data in professions_data.get('professions', {}).items():
        # Category level
        canonical = cat_data.get('canonical_name', '')
        if canonical:
            name_to_key[canonical.lower()] = cat_key
        for syn in cat_data.get('synonyms', []):
            name_to_key[syn.lower()] = cat_key

        # Subcategories
        for sub_key, sub_data in cat_data.get('subcategories', {}).items():
            sub_canonical = sub_data.get('canonical_name', '')
            if sub_canonical:
                name_to_key[sub_canonical.lower()] = sub_key
            for syn in sub_data.get('synonyms', []):
                name_to_key[syn.lower()] = sub_key

    return name_to_key


def resolve_industry_key(industry_name: str, lookup: Dict[str, str]) -> Optional[str]:
    """Resolve industry name to key."""
    normalized = industry_name.lower().strip()

    # Direct match
    if normalized in lookup:
        return lookup[normalized]

    # Try simplified
    simplified = normalized.replace('&', 'and').replace(',', '').replace('/', ' ').strip()
    if simplified in lookup:
        return lookup[simplified]

    # Try partial match (first word)
    first_word = normalized.split()[0] if normalized else ''
    if first_word in lookup:
        return lookup[first_word]

    return None


def resolve_profession_key(profession_name: str, lookup: Dict[str, str]) -> Optional[str]:
    """Resolve profession name to key."""
    normalized = profession_name.lower().strip()

    if normalized in lookup:
        return lookup[normalized]

    # Try simplified
    simplified = normalized.replace('&', 'and').replace(',', '').replace('/', ' ').strip()
    if simplified in lookup:
        return lookup[simplified]

    return None


def normalize_profession_to_industries(data: dict, ind_lookup: Dict[str, str]) -> Tuple[dict, dict]:
    """Add to_key/to_name to profession_to_industries.json edges."""
    stats = {"total": 0, "resolved": 0, "unresolved": []}

    for prof_key, prof_data in data.get('mappings', {}).items():
        industry_dist = prof_data.get('industry_distribution', {})

        for tier in ['primary_industries', 'secondary_industries']:
            for edge in industry_dist.get(tier, []):
                stats["total"] += 1
                industry_name = edge.get('industry', '')

                # Add to_name (keep original name)
                edge['to_name'] = industry_name

                # Resolve to_key
                to_key = resolve_industry_key(industry_name, ind_lookup)
                if to_key:
                    edge['to_key'] = to_key
                    stats["resolved"] += 1
                else:
                    # Fallback: snake_case the name
                    fallback_key = industry_name.lower().replace(' ', '_').replace('&', 'and').replace('/', '_').replace(',', '')
                    edge['to_key'] = fallback_key
                    stats["unresolved"].append(industry_name)

    return data, stats


def normalize_industry_to_professions(data: dict, prof_lookup: Dict[str, str]) -> Tuple[dict, dict]:
    """Rename profession_key to to_key, add to_name in industry_to_professions.json."""
    stats = {"total": 0, "converted": 0}

    for ind_key, ind_data in data.get('mappings', {}).items():
        prof_opps = ind_data.get('profession_opportunities', {})

        for category, cat_data in prof_opps.items():
            for edge in cat_data.get('professions', []):
                stats["total"] += 1

                # to_name from existing 'profession' field
                profession_name = edge.get('profession', '')
                edge['to_name'] = profession_name

                # to_key from existing profession_key or resolve
                if 'profession_key' in edge:
                    edge['to_key'] = edge['profession_key']
                    del edge['profession_key']  # Remove old field
                    stats["converted"] += 1
                else:
                    # Try to resolve
                    to_key = resolve_profession_key(profession_name, prof_lookup)
                    if to_key:
                        edge['to_key'] = to_key
                    else:
                        edge['to_key'] = profession_name.lower().replace(' ', '_').replace('&', 'and')

    return data, stats


def normalize_skill_profession_mappings(data: dict) -> Tuple[dict, dict]:
    """Rename skill_id to to_key, skill_name to to_name in skill_profession_mappings.json."""
    stats = {"total": 0, "converted": 0}

    # Handle both possible root keys
    mappings = data.get('profession_skill_requirements', data.get('mappings', {}))

    for prof_key, prof_data in mappings.items():
        career_levels = prof_data.get('career_levels', {})

        for level, level_data in career_levels.items():
            for skill_type in ['required_skills', 'preferred_skills', 'nice_to_have_skills', 'emerging_skills']:
                for edge in level_data.get(skill_type, []):
                    stats["total"] += 1

                    # to_name from skill_name
                    if 'skill_name' in edge:
                        edge['to_name'] = edge['skill_name']
                        del edge['skill_name']

                    # to_key from skill_id
                    if 'skill_id' in edge:
                        edge['to_key'] = edge['skill_id']
                        del edge['skill_id']
                        stats["converted"] += 1

    # Rename root key if needed
    if 'profession_skill_requirements' in data:
        data['mappings'] = data['profession_skill_requirements']
        del data['profession_skill_requirements']
        print("  Renamed root key: profession_skill_requirements -> mappings")

    return data, stats


def normalize_education_to_professions(data: dict, prof_lookup: Dict[str, str]) -> Tuple[dict, dict]:
    """Add to_key/to_name to education_to_professions.json edges."""
    stats = {"total": 0, "resolved": 0, "unresolved": []}

    for edu_key, edu_data in data.get('mappings', {}).items():
        pathways = edu_data.get('pathways', {})

        for pathway_key, pathway_data in pathways.items():
            for edge in pathway_data.get('professions', []):
                stats["total"] += 1
                profession_name = edge.get('profession', '')

                edge['to_name'] = profession_name

                to_key = resolve_profession_key(profession_name, prof_lookup)
                if to_key:
                    edge['to_key'] = to_key
                    stats["resolved"] += 1
                else:
                    edge['to_key'] = profession_name.lower().replace(' ', '_').replace('&', 'and')
                    stats["unresolved"].append(profession_name)

    return data, stats


def normalize_education_to_industries(data: dict, ind_lookup: Dict[str, str]) -> Tuple[dict, dict]:
    """Add to_key/to_name to education_to_industries.json edges."""
    stats = {"total": 0, "resolved": 0, "unresolved": []}

    for edu_key, edu_data in data.get('mappings', {}).items():
        pathways = edu_data.get('industry_pathways', {})

        for pathway_key, pathway_data in pathways.items():
            for edge in pathway_data.get('industries', []):
                stats["total"] += 1
                industry_name = edge.get('industry', '')

                edge['to_name'] = industry_name

                to_key = resolve_industry_key(industry_name, ind_lookup)
                if to_key:
                    edge['to_key'] = to_key
                    stats["resolved"] += 1
                else:
                    edge['to_key'] = industry_name.lower().replace(' ', '_').replace('&', 'and')
                    stats["unresolved"].append(industry_name)

    return data, stats


def main():
    print("=" * 60)
    print("NORMALIZING MAPPING EDGES TO to_key/to_name FORMAT")
    print("=" * 60)

    # Load taxonomies for lookups
    print("\nLoading taxonomies...")
    industries = load_json("industries.json")
    professions = load_json("professions.json")

    ind_lookup = build_industry_name_to_key(industries)
    prof_lookup = build_profession_name_to_key(professions)
    print(f"  Industry lookups: {len(ind_lookup)}")
    print(f"  Profession lookups: {len(prof_lookup)}")

    # 1. profession_to_industries.json
    print("\n1. Normalizing profession_to_industries.json...")
    p2i = load_json("profession_to_industries.json")
    p2i, stats = normalize_profession_to_industries(p2i, ind_lookup)
    p2i['schema_metadata']['last_updated'] = datetime.now().isoformat()
    p2i['schema_metadata']['edge_format'] = "to_key/to_name"
    save_json("profession_to_industries.json", p2i)
    print(f"  Edges: {stats['total']}, Resolved: {stats['resolved']}, Unresolved: {len(stats['unresolved'])}")
    if stats['unresolved'][:5]:
        print(f"  Sample unresolved: {stats['unresolved'][:5]}")

    # 2. industry_to_professions.json
    print("\n2. Normalizing industry_to_professions.json...")
    i2p = load_json("industry_to_professions.json")
    i2p, stats = normalize_industry_to_professions(i2p, prof_lookup)
    i2p['schema_metadata']['last_updated'] = datetime.now().isoformat()
    i2p['schema_metadata']['edge_format'] = "to_key/to_name"
    save_json("industry_to_professions.json", i2p)
    print(f"  Edges: {stats['total']}, Converted: {stats['converted']}")

    # 3. skill_profession_mappings.json
    print("\n3. Normalizing skill_profession_mappings.json...")
    spm = load_json("skill_profession_mappings.json")
    spm, stats = normalize_skill_profession_mappings(spm)
    spm['schema_metadata']['last_updated'] = datetime.now().isoformat()
    spm['schema_metadata']['edge_format'] = "to_key/to_name"
    save_json("skill_profession_mappings.json", spm)
    print(f"  Edges: {stats['total']}, Converted: {stats['converted']}")

    # 4. education_to_professions.json
    print("\n4. Normalizing education_to_professions.json...")
    e2p = load_json("education_to_professions.json")
    e2p, stats = normalize_education_to_professions(e2p, prof_lookup)
    e2p['schema_metadata']['last_updated'] = datetime.now().isoformat()
    e2p['schema_metadata']['edge_format'] = "to_key/to_name"
    save_json("education_to_professions.json", e2p)
    print(f"  Edges: {stats['total']}, Resolved: {stats['resolved']}, Unresolved: {len(stats['unresolved'])}")

    # 5. education_to_industries.json
    print("\n5. Normalizing education_to_industries.json...")
    e2i = load_json("education_to_industries.json")
    e2i, stats = normalize_education_to_industries(e2i, ind_lookup)
    e2i['schema_metadata']['last_updated'] = datetime.now().isoformat()
    e2i['schema_metadata']['edge_format'] = "to_key/to_name"
    save_json("education_to_industries.json", e2i)
    print(f"  Edges: {stats['total']}, Resolved: {stats['resolved']}, Unresolved: {len(stats['unresolved'])}")

    print("\n" + "=" * 60)
    print("NORMALIZATION COMPLETE")
    print("=" * 60)
    print("\nAll mapping edges now have:")
    print("  - to_key: stable key for graph traversal")
    print("  - to_name: human-readable name for UI")


if __name__ == "__main__":
    main()
