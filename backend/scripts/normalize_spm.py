#!/usr/bin/env python3
"""
Normalize skill_profession_mappings.json

ADDITIVE ONLY:
- Adds "weight": null where missing
- Does NOT rename keys
- Does NOT delete anything
- Does NOT infer or estimate values

Input:  ontologies/skill_profession_mappings.json
Output: ontologies/skill_profession_mappings.normalized.json
"""

import json
from pathlib import Path

ONTOLOGIES_DIR = Path(__file__).parent.parent / "ontologies"
INPUT_FILE = ONTOLOGIES_DIR / "skill_profession_mappings.json"
OUTPUT_FILE = ONTOLOGIES_DIR / "skill_profession_mappings.normalized.json"


def normalize():
    """Add weight: null to edges missing weight field."""

    # Load original
    with open(INPUT_FILE, encoding="utf-8") as f:
        data = json.load(f)

    # Counters
    edges_total = 0
    edges_modified = 0

    mappings = data.get("mappings", {})

    for prof_key, prof_data in mappings.items():
        career_levels = prof_data.get("career_levels", {})

        for level_key, level_data in career_levels.items():
            for skill_type in ["required_skills", "preferred_skills", "nice_to_have_skills"]:
                skills = level_data.get(skill_type, [])

                for edge in skills:
                    edges_total += 1

                    # ADDITIVE: Add weight: null if missing
                    if "weight" not in edge:
                        edge["weight"] = None
                        edges_modified += 1

    # Write normalized file
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

    print(f"skill_profession_mappings.json")
    print(f"  Edges total: {edges_total}")
    print(f"  Edges modified (added weight: null): {edges_modified}")
    print(f"  Output: {OUTPUT_FILE.name}")

    return edges_total, edges_modified


if __name__ == "__main__":
    normalize()
