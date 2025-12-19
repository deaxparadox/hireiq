#!/usr/bin/env python3
"""
Normalize industry_to_professions.json to use profession_keys.

Adds a `profession_key` field to each profession entry, enabling
key-based graph traversal while maintaining backwards compatibility.

Author: System Architect
Date: 2025-12-18
"""

import json
from pathlib import Path
from datetime import datetime
from typing import Dict, Optional

ONTOLOGY_DIR = Path(__file__).parent.parent / "ontologies"


def load_json(filename: str) -> Dict:
    filepath = ONTOLOGY_DIR / filename
    with open(filepath, 'r', encoding='utf-8') as f:
        return json.load(f)


def save_json(filename: str, data: Dict):
    filepath = ONTOLOGY_DIR / filename
    with open(filepath, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    print(f"  Saved: {filepath}")


def build_name_to_key_map(professions_data: Dict) -> Dict[str, str]:
    """Build mapping from canonical names to keys."""
    name_to_key = {}

    for cat_key, cat_data in professions_data.get('professions', {}).items():
        # Add category
        canonical = cat_data.get('canonical_name', '')
        if canonical:
            name_to_key[canonical.lower()] = cat_key
            # Also add without special chars
            simplified = canonical.lower().replace('&', 'and').replace(',', '')
            name_to_key[simplified] = cat_key

        # Add synonyms
        for syn in cat_data.get('synonyms', []):
            name_to_key[syn.lower()] = cat_key

        # Add subcategories
        for subcat_key, subcat_data in cat_data.get('subcategories', {}).items():
            subcat_canonical = subcat_data.get('canonical_name', '')
            if subcat_canonical:
                name_to_key[subcat_canonical.lower()] = subcat_key
                simplified = subcat_canonical.lower().replace('&', 'and').replace(',', '')
                name_to_key[simplified] = subcat_key

            # Add subcategory synonyms
            for syn in subcat_data.get('synonyms', []):
                name_to_key[syn.lower()] = subcat_key

    return name_to_key


def normalize_profession_name(name: str) -> str:
    """Normalize a profession name for lookup."""
    return name.lower().strip().replace('&', 'and').replace(',', '')


def find_profession_key(name: str, name_to_key: Dict[str, str]) -> Optional[str]:
    """Find the profession key for a given name."""
    normalized = normalize_profession_name(name)

    # Direct match
    if normalized in name_to_key:
        return name_to_key[normalized]

    # Try without 's' suffix (plural handling)
    if normalized.endswith('s') and normalized[:-1] in name_to_key:
        return name_to_key[normalized[:-1]]

    # Try with 's' suffix
    if f"{normalized}s" in name_to_key:
        return name_to_key[f"{normalized}s"]

    # Fuzzy match - check if name contains a key
    for lookup_name, key in name_to_key.items():
        if lookup_name in normalized or normalized in lookup_name:
            return key

    return None


def normalize_industry_to_professions(i2p_data: Dict, name_to_key: Dict[str, str]) -> Dict[str, int]:
    """
    Add profession_key field to all profession entries in industry_to_professions.

    Returns stats dict.
    """
    stats = {
        'total_professions': 0,
        'keys_added': 0,
        'keys_not_found': 0,
        'unresolved_names': []
    }

    mappings = i2p_data.get('mappings', {})

    for industry_key, industry_data in mappings.items():
        prof_opps = industry_data.get('profession_opportunities', {})

        for category_key, category_data in prof_opps.items():
            professions = category_data.get('professions', [])

            for prof_entry in professions:
                stats['total_professions'] += 1
                prof_name = prof_entry.get('profession', '')

                # Find the key
                prof_key = find_profession_key(prof_name, name_to_key)

                if prof_key:
                    prof_entry['profession_key'] = prof_key
                    stats['keys_added'] += 1
                else:
                    # Mark as unresolved but keep the entry
                    prof_entry['profession_key'] = None
                    stats['keys_not_found'] += 1
                    if prof_name not in stats['unresolved_names']:
                        stats['unresolved_names'].append(prof_name)

    return stats


def main():
    import sys

    print("\n" + "="*80)
    print("NORMALIZE INDUSTRY_TO_PROFESSIONS.JSON")
    print(f"Started: {datetime.now().isoformat()}")
    print("="*80)

    apply_changes = "--apply" in sys.argv

    if not apply_changes:
        print("\nDRY RUN MODE - Use --apply to save changes")

    # Load files
    print("\nLoading ontology files...")
    professions_data = load_json("professions.json")
    i2p_data = load_json("industry_to_professions.json")

    # Build name→key mapping
    print("Building name→key mapping...")
    name_to_key = build_name_to_key_map(professions_data)
    print(f"  Built {len(name_to_key)} mappings")

    # Normalize
    print("\nNormalizing profession references...")
    stats = normalize_industry_to_professions(i2p_data, name_to_key)

    print(f"\n  Total profession entries: {stats['total_professions']}")
    print(f"  Keys resolved: {stats['keys_added']} ({100*stats['keys_added']/stats['total_professions']:.1f}%)")
    print(f"  Keys not found: {stats['keys_not_found']}")

    if stats['unresolved_names']:
        print(f"\n  Unresolved profession names ({len(stats['unresolved_names'])}):")
        for name in stats['unresolved_names'][:10]:
            print(f"    - {name}")
        if len(stats['unresolved_names']) > 10:
            print(f"    ... and {len(stats['unresolved_names']) - 10} more")

    if apply_changes:
        # Update metadata
        i2p_data['schema_metadata']['last_updated'] = datetime.now().isoformat()
        i2p_data['schema_metadata']['normalization_note'] = "Added profession_key fields for graph traversal"

        print("\nSaving changes...")
        save_json("industry_to_professions.json", i2p_data)
        print("\nDone!")
    else:
        print("\n" + "="*80)
        print("Run with --apply to save changes")
        print("="*80)


if __name__ == "__main__":
    main()
