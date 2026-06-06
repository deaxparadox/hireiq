#!/usr/bin/env python3
"""Flatten skills.json from nested categories→subcategories→skills[] to flat skills dict.

Before:
  categories.software_development.subcategories.programming_languages.skills[{id:"python",...}]

After:
  skills.python = {id:"python", category:"software_development", subcategory:"programming_languages", ...}
  categories.software_development = {canonical_name:..., subcategories:{programming_languages:{canonical_name:...}}}
"""

import json
import sys
from pathlib import Path

ONTOLOGY_DIR = Path(__file__).resolve().parent.parent / "ontologies"
SKILLS_FILE = ONTOLOGY_DIR / "skills.json"

EXPECTED_FIELDS = {
    "id", "name", "type", "synonyms", "description",
    "proficiency_levels", "related_skills", "demand_trend",
    "industry_relevance", "learning_resources",
}


def flatten():
    with open(SKILLS_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)

    old_categories = data.get("categories", {})

    # --- Count skills in old structure ---
    old_count = 0
    for cat_data in old_categories.values():
        for subcat_data in cat_data.get("subcategories", {}).values():
            old_count += len(subcat_data.get("skills", []))

    print(f"Old structure: {len(old_categories)} categories, {old_count} skills")

    # --- Build flat skills dict ---
    flat_skills: dict = {}
    missing_fields: list = []

    for cat_key, cat_data in old_categories.items():
        for subcat_key, subcat_data in cat_data.get("subcategories", {}).items():
            for skill in subcat_data.get("skills", []):
                if not isinstance(skill, dict):
                    continue
                skill_id = skill.get("id", "")
                if not skill_id:
                    continue

                entry = dict(skill)  # shallow copy
                entry["category"] = cat_key
                entry["subcategory"] = subcat_key

                # Track any skills missing expected fields
                actual = set(entry.keys()) - {"category", "subcategory"}
                diff = EXPECTED_FIELDS - actual
                if diff:
                    missing_fields.append((skill_id, diff))

                if skill_id in flat_skills:
                    print(f"  WARNING: duplicate skill ID '{skill_id}' "
                          f"(first in {flat_skills[skill_id]['category']}/{flat_skills[skill_id]['subcategory']}, "
                          f"dupe in {cat_key}/{subcat_key})")
                flat_skills[skill_id] = entry

    # --- Build categories dict (strip skills arrays, keep metadata) ---
    new_categories: dict = {}
    for cat_key, cat_data in old_categories.items():
        cat_entry: dict = {}
        for k, v in cat_data.items():
            if k == "subcategories":
                continue
            cat_entry[k] = v

        subcats: dict = {}
        for subcat_key, subcat_data in cat_data.get("subcategories", {}).items():
            subcat_entry = {k: v for k, v in subcat_data.items() if k != "skills"}
            subcats[subcat_key] = subcat_entry

        cat_entry["subcategories"] = subcats
        new_categories[cat_key] = cat_entry

    # --- Validate ---
    new_count = len(flat_skills)
    print(f"New structure: {new_count} skills in flat dict, {len(new_categories)} categories")

    if new_count != old_count:
        print(f"ERROR: count mismatch! old={old_count}, new={new_count}")
        sys.exit(1)

    if missing_fields:
        print(f"WARNING: {len(missing_fields)} skills missing expected fields:")
        for sid, diff in missing_fields[:5]:
            print(f"  {sid}: missing {diff}")

    # --- Reassemble ---
    new_data = {}
    # Preserve schema_metadata and skill_types at the top
    for key in data:
        if key == "categories":
            continue
        new_data[key] = data[key]

    new_data["skills"] = flat_skills
    new_data["categories"] = new_categories

    # Update schema_metadata
    if "schema_metadata" in new_data:
        new_data["schema_metadata"]["total_skills"] = new_count
        new_data["schema_metadata"]["total_categories"] = len(new_categories)
        total_subcats = sum(
            len(c.get("subcategories", {})) for c in new_categories.values()
        )
        new_data["schema_metadata"]["total_subcategories"] = total_subcats
        new_data["schema_metadata"]["description"] = (
            "Comprehensive skills taxonomy for career matching and skill gap analysis. "
            "Flat structure: skills keyed by ID, categories preserved as metadata."
        )

    # --- Write ---
    with open(SKILLS_FILE, "w", encoding="utf-8") as f:
        json.dump(new_data, f, indent=2, ensure_ascii=False)
        f.write("\n")

    print(f"\nWrote {SKILLS_FILE}")
    print(f"  skills: {new_count}")
    print(f"  categories: {len(new_categories)}")
    print(f"  subcategories: {total_subcats}")
    print("  All fields preserved. Zero data loss.")


if __name__ == "__main__":
    flatten()
