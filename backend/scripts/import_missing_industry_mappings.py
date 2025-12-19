#!/usr/bin/env python3
"""
Import missing industry→profession mappings into industry_to_professions.json

This script:
1. Reads the 35 missing industry mappings from missing_industry_mappings.json
2. Converts them to the standard I2P structure
3. Merges into industry_to_professions.json (skips existing industries)
4. Updates schema metadata

Run from backend directory:
    python scripts/import_missing_industry_mappings.py
"""

import json
from pathlib import Path
from datetime import datetime

SCRIPTS_DIR = Path(__file__).parent
ONTOLOGIES_DIR = SCRIPTS_DIR.parent / "ontologies"

def load_json(filepath: Path) -> dict:
    """Load JSON file."""
    with open(filepath, 'r', encoding='utf-8') as f:
        return json.load(f)

def save_json(filepath: Path, data: dict) -> None:
    """Save JSON file with consistent formatting."""
    with open(filepath, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

def convert_profession_to_i2p_format(prof: dict) -> dict:
    """Convert simple profession entry to full I2P format."""
    return {
        "profession": prof["to_name"],
        "to_key": prof["to_key"],
        "to_name": prof["to_name"],
        "demand_level": "moderate",  # Conservative default
        "growth_trend": "stable",     # Conservative default
        "salary_range": "medium",     # Conservative default
        "employment_share": round(prof.get("confidence", 0.7) * 0.1, 3),  # Scale confidence
        "entry_paths": [],
        "description": f"Common profession in {prof['to_name']}"
    }

def convert_industry_to_i2p_format(industry: dict) -> dict:
    """Convert industry mapping to full I2P structure."""
    professions = [convert_profession_to_i2p_format(p) for p in industry["professions"]]

    return {
        "canonical_name": industry["canonical_name"],
        "description": f"Industry mapping for {industry['canonical_name']}",
        "profession_opportunities": {
            "core_professions": {
                "category_name": "Core Professions",
                "professions": professions
            }
        }
    }

def main():
    print("=" * 60)
    print("IMPORT MISSING INDUSTRY MAPPINGS")
    print("=" * 60)

    # Load files
    missing_file = SCRIPTS_DIR / "missing_industry_mappings.json"
    i2p_file = ONTOLOGIES_DIR / "industry_to_professions.json"

    missing_data = load_json(missing_file)
    i2p_data = load_json(i2p_file)

    print(f"\nLoaded {len(missing_data['industries'])} missing industry mappings")
    print(f"Existing I2P has {len(i2p_data['mappings'])} industries")

    # Track stats
    added = 0
    skipped = 0
    new_professions = 0

    # Process each missing industry
    for industry in missing_data["industries"]:
        key = industry["industry_key"]

        if key in i2p_data["mappings"]:
            print(f"  SKIP: {key} (already exists)")
            skipped += 1
            continue

        # Convert and add
        i2p_data["mappings"][key] = convert_industry_to_i2p_format(industry)
        prof_count = len(industry["professions"])
        new_professions += prof_count
        print(f"  ADD: {key} ({prof_count} professions)")
        added += 1

    # Update metadata
    i2p_data["schema_metadata"]["last_updated"] = datetime.now().isoformat()
    i2p_data["schema_metadata"]["total_industries"] = len(i2p_data["mappings"])

    # Count total profession opportunities
    total_profs = 0
    for ind_data in i2p_data["mappings"].values():
        for cat_data in ind_data.get("profession_opportunities", {}).values():
            total_profs += len(cat_data.get("professions", []))

    i2p_data["schema_metadata"]["total_profession_opportunities"] = total_profs
    i2p_data["schema_metadata"]["import_note"] = f"Added {added} industries from missing_industry_mappings.json on {datetime.now().strftime('%Y-%m-%d')}"

    # Save
    save_json(i2p_file, i2p_data)

    print("\n" + "=" * 60)
    print(f"IMPORT COMPLETE")
    print(f"  Added: {added} industries ({new_professions} profession entries)")
    print(f"  Skipped: {skipped} (already existed)")
    print(f"  Total industries now: {len(i2p_data['mappings'])}")
    print(f"  Total profession opportunities: {total_profs}")
    print("=" * 60)

    return 0

if __name__ == "__main__":
    exit(main())
