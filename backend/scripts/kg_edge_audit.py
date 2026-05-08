#!/usr/bin/env python3
"""
KG Edge Audit: counts per-profession skill + industry edges and flags thin ones.

Usage:
    source venv/bin/activate
    python backend/scripts/kg_edge_audit.py [--threshold 10]
"""

import argparse
import json
import sys
from pathlib import Path

ONTOLOGIES_DIR = Path(__file__).resolve().parent.parent / "ontologies"


def load_json(filename: str) -> dict:
    path = ONTOLOGIES_DIR / filename
    if not path.exists():
        print(f"ERROR: {path} not found")
        sys.exit(1)
    with open(path) as f:
        return json.load(f)


def count_skill_edges(profession_key: str, skill_mappings: dict) -> int:
    entry = skill_mappings.get(profession_key, {})
    career_levels = entry.get("career_levels", {})
    skill_keys = set()
    for level_data in career_levels.values():
        for skill_type in ("required_skills", "preferred_skills", "nice_to_have_skills"):
            for skill in level_data.get(skill_type, []):
                sk = skill.get("to_key")
                if sk:
                    skill_keys.add(sk)
    return len(skill_keys)


def count_industry_edges(profession_key: str, prof_to_ind: dict) -> int:
    entry = prof_to_ind.get(profession_key, {})
    dist = entry.get("industry_distribution", {})
    industry_keys = set()
    for tier in ("primary_industries", "secondary_industries"):
        for ind in dist.get(tier, []):
            ik = ind.get("to_key")
            if ik:
                industry_keys.add(ik)
    return len(industry_keys)


def main():
    parser = argparse.ArgumentParser(description="Audit KG edges per profession")
    parser.add_argument("--threshold", type=int, default=10,
                        help="Flag professions with fewer total edges (default: 10)")
    args = parser.parse_args()

    professions = load_json("professions.json").get("professions", {})
    skill_mappings = load_json("skill_profession_mappings.json").get("mappings", {})
    prof_to_ind = load_json("profession_to_industries.json").get("mappings", {})

    rows = []
    for prof_key in professions:
        skills = count_skill_edges(prof_key, skill_mappings)
        industries = count_industry_edges(prof_key, prof_to_ind)
        total = skills + industries
        rows.append((prof_key, skills, industries, total))

    rows.sort(key=lambda r: r[3])

    thin = [r for r in rows if r[3] < args.threshold]
    ok = [r for r in rows if r[3] >= args.threshold]

    print(f"Total professions: {len(rows)}")
    print(f"Thin (< {args.threshold} edges): {len(thin)}")
    print(f"OK (>= {args.threshold} edges): {len(ok)}")
    print()

    if thin:
        print(f"{'PROFESSION KEY':<45} {'SKILLS':>6} {'IND':>6} {'TOTAL':>6}")
        print("-" * 65)
        for key, sk, ind, tot in thin:
            print(f"{key:<45} {sk:>6} {ind:>6} {tot:>6}")
        print()

    # Summary stats
    if rows:
        totals = [r[3] for r in rows]
        print(f"Min edges: {min(totals)}, Max: {max(totals)}, "
              f"Avg: {sum(totals)/len(totals):.1f}, Median: {sorted(totals)[len(totals)//2]}")

    # Professions missing from skill mappings entirely
    missing_skills = [k for k in professions if k not in skill_mappings]
    if missing_skills:
        print(f"\nProfessions with NO skill mappings ({len(missing_skills)}):")
        for k in sorted(missing_skills):
            print(f"  {k}")

    # Professions missing from industry mappings entirely
    missing_ind = [k for k in professions if k not in prof_to_ind]
    if missing_ind:
        print(f"\nProfessions with NO industry mappings ({len(missing_ind)}):")
        for k in sorted(missing_ind):
            print(f"  {k}")


if __name__ == "__main__":
    main()
