#!/usr/bin/env python3
"""Flatten education_to_professions.json & education_to_industries.json.

Eliminates the intermediate pathways/industry_pathways container layer,
promoting pathway metadata onto each edge. Deduplicates by to_key
within each education entry (keeps highest confidence/relevance).

Phase 2 of ontology flattening (Phase 1 flattened skills.json).
"""

import json
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

ONTOLOGY_DIR = Path(__file__).resolve().parent.parent / "ontologies"

E2P_FILE = ONTOLOGY_DIR / "education_to_professions.json"
E2I_FILE = ONTOLOGY_DIR / "education_to_industries.json"


def flatten_e2p(data: dict) -> dict:
    """Flatten education_to_professions.json pathways into flat professions array."""
    mappings = data.get("mappings", {})
    stats = {"edu_keys": 0, "edges_before": 0, "edges_after": 0, "dupes_removed": 0}

    for edu_key, edu_data in mappings.items():
        if not isinstance(edu_data, dict):
            continue
        stats["edu_keys"] += 1

        pathways = edu_data.get("pathways", {})
        if not isinstance(pathways, dict):
            continue

        # Collect all edges with pathway metadata promoted
        all_edges = []
        for pw_key, pw_data in pathways.items():
            if not isinstance(pw_data, dict):
                continue
            pw_name = pw_data.get("canonical_name", pw_key.replace("_", " ").title())
            for prof in pw_data.get("professions", []):
                if not isinstance(prof, dict):
                    continue
                stats["edges_before"] += 1
                edge = dict(prof)
                edge["pathway_category"] = pw_key
                edge["pathway_name"] = pw_name
                all_edges.append(edge)

        # Deduplicate by to_key — keep highest confidence
        best: dict[str, dict] = {}
        for edge in all_edges:
            tk = edge.get("to_key", "")
            if not tk:
                best[id(edge)] = edge
                continue
            existing = best.get(tk)
            if existing is None or edge.get("confidence", 0) > existing.get("confidence", 0):
                best[tk] = edge

        deduped = list(best.values())
        stats["dupes_removed"] += len(all_edges) - len(deduped)
        stats["edges_after"] += len(deduped)

        # Replace pathways with flat professions array
        edu_data.pop("pathways", None)
        edu_data["professions"] = deduped

    # Update schema metadata
    meta = data.get("schema_metadata", {})
    meta["version"] = "5.0.0"
    meta["last_updated"] = datetime.now(timezone.utc).isoformat()
    meta["total_mappings"] = stats["edges_after"]
    meta["total_education_fields"] = stats["edu_keys"]
    meta.pop("total_profession_paths", None)

    return stats


def flatten_e2i(data: dict) -> dict:
    """Flatten education_to_industries.json industry_pathways into flat industries array."""
    mappings = data.get("mappings", {})
    stats = {"edu_keys": 0, "edges_before": 0, "edges_after": 0, "dupes_removed": 0}

    for edu_key, edu_data in mappings.items():
        if not isinstance(edu_data, dict):
            continue
        stats["edu_keys"] += 1

        industry_pathways = edu_data.get("industry_pathways", {})
        if not isinstance(industry_pathways, dict):
            continue

        # Collect all edges with category metadata promoted
        all_edges = []
        for cat_key, cat_data in industry_pathways.items():
            if not isinstance(cat_data, dict):
                continue
            cat_name = cat_data.get("category_name", cat_key.replace("_", " ").title())
            for ind in cat_data.get("industries", []):
                if not isinstance(ind, dict):
                    continue
                stats["edges_before"] += 1
                edge = dict(ind)
                edge["industry_category"] = cat_key
                edge["category_name"] = cat_name
                all_edges.append(edge)

        # Deduplicate by to_key — keep highest relevance
        best: dict[str, dict] = {}
        for edge in all_edges:
            tk = edge.get("to_key", "")
            if not tk:
                best[id(edge)] = edge
                continue
            existing = best.get(tk)
            if existing is None or edge.get("relevance", 0) > existing.get("relevance", 0):
                best[tk] = edge

        deduped = list(best.values())
        stats["dupes_removed"] += len(all_edges) - len(deduped)
        stats["edges_after"] += len(deduped)

        # Replace industry_pathways with flat industries array
        edu_data.pop("industry_pathways", None)
        edu_data["industries"] = deduped

    # Update schema metadata
    meta = data.get("schema_metadata", {})
    meta["version"] = "5.0.0"
    meta["last_updated"] = datetime.now(timezone.utc).isoformat()
    meta["total_mappings"] = stats["edges_after"]
    meta["total_education_fields"] = stats["edu_keys"]
    meta.pop("total_industry_connections", None)

    return stats


def main():
    print("=" * 60)
    print("Phase 2: Flatten education mapping files")
    print("=" * 60)

    # --- education_to_professions.json ---
    print(f"\n[1/2] {E2P_FILE.name}")
    with open(E2P_FILE) as f:
        e2p_data = json.load(f)

    e2p_stats = flatten_e2p(e2p_data)
    print(f"  Education entries: {e2p_stats['edu_keys']}")
    print(f"  Edges before:     {e2p_stats['edges_before']}")
    print(f"  Edges after:      {e2p_stats['edges_after']}")
    print(f"  Dupes removed:    {e2p_stats['dupes_removed']}")

    with open(E2P_FILE, "w") as f:
        json.dump(e2p_data, f, indent=2, ensure_ascii=False)
        f.write("\n")
    print(f"  Written: {E2P_FILE}")

    # --- education_to_industries.json ---
    print(f"\n[2/2] {E2I_FILE.name}")
    with open(E2I_FILE) as f:
        e2i_data = json.load(f)

    e2i_stats = flatten_e2i(e2i_data)
    print(f"  Education entries: {e2i_stats['edu_keys']}")
    print(f"  Edges before:     {e2i_stats['edges_before']}")
    print(f"  Edges after:      {e2i_stats['edges_after']}")
    print(f"  Dupes removed:    {e2i_stats['dupes_removed']}")

    with open(E2I_FILE, "w") as f:
        json.dump(e2i_data, f, indent=2, ensure_ascii=False)
        f.write("\n")
    print(f"  Written: {E2I_FILE}")

    # --- Summary ---
    print(f"\n{'=' * 60}")
    print("Summary")
    print(f"{'=' * 60}")
    total_before = e2p_stats["edges_before"] + e2i_stats["edges_before"]
    total_after = e2p_stats["edges_after"] + e2i_stats["edges_after"]
    total_dupes = e2p_stats["dupes_removed"] + e2i_stats["dupes_removed"]
    print(f"  Total edges before: {total_before}")
    print(f"  Total edges after:  {total_after}")
    print(f"  Total dupes removed: {total_dupes}")
    print(f"  Schema version:     5.0.0")

    # Verify no pathways/industry_pathways remain
    with open(E2P_FILE) as f:
        e2p_check = json.load(f)
    with open(E2I_FILE) as f:
        e2i_check = json.load(f)

    for ek, ed in e2p_check.get("mappings", {}).items():
        if "pathways" in ed:
            print(f"\n  ERROR: 'pathways' still present in E2P mapping '{ek}'")
            sys.exit(1)
    for ek, ed in e2i_check.get("mappings", {}).items():
        if "industry_pathways" in ed:
            print(f"\n  ERROR: 'industry_pathways' still present in E2I mapping '{ek}'")
            sys.exit(1)

    print("\n  Verification: OK — no nested pathway keys remain")


if __name__ == "__main__":
    main()
