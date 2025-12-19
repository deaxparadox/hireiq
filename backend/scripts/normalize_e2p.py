#!/usr/bin/env python3
"""
Normalize education_to_professions.json

ADDITIVE ONLY:
- Adds "weight": null where missing
- Does NOT rename keys
- Does NOT delete anything
- Does NOT infer or estimate values

Input:  ontologies/education_to_professions.json
Output: ontologies/education_to_professions.normalized.json
"""

import json
from pathlib import Path

ONTOLOGIES_DIR = Path(__file__).parent.parent / "ontologies"
INPUT_FILE = ONTOLOGIES_DIR / "education_to_professions.json"
OUTPUT_FILE = ONTOLOGIES_DIR / "education_to_professions.normalized.json"


def normalize():
    """Add weight: null to edges missing weight field."""

    # Load original
    with open(INPUT_FILE, encoding="utf-8") as f:
        data = json.load(f)

    # Counters
    edges_total = 0
    edges_modified = 0

    mappings = data.get("mappings", {})

    for edu_key, edu_data in mappings.items():
        pathways = edu_data.get("pathways", {})

        for pathway_key, pathway_data in pathways.items():
            # Pathway can be dict with "professions" list or direct list
            profs = []
            if isinstance(pathway_data, dict):
                profs = pathway_data.get("professions", [])
            elif isinstance(pathway_data, list):
                profs = pathway_data

            for edge in profs:
                edges_total += 1

                if isinstance(edge, dict):
                    # ADDITIVE: Add weight: null if missing
                    if "weight" not in edge:
                        edge["weight"] = None
                        edges_modified += 1

    # Write normalized file
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

    print(f"education_to_professions.json")
    print(f"  Edges total: {edges_total}")
    print(f"  Edges modified (added weight: null): {edges_modified}")
    print(f"  Output: {OUTPUT_FILE.name}")

    return edges_total, edges_modified


if __name__ == "__main__":
    normalize()
