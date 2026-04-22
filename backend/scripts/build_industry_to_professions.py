#!/usr/bin/env python3
"""
Build industry_to_professions.json by inverting profession_to_industries.json.

For each industry, lists all professions that map to it with their employment_share.

Usage:
    python backend/scripts/build_industry_to_professions.py
"""
import json
import os
from collections import defaultdict
from datetime import datetime, timezone

ONTOLOGY_DIR = os.path.join(os.path.dirname(__file__), "..", "ontologies")
P2I_PATH = os.path.join(ONTOLOGY_DIR, "profession_to_industries.json")
I2P_PATH = os.path.join(ONTOLOGY_DIR, "industry_to_professions.json")


def build():
    with open(P2I_PATH) as f:
        p2i = json.load(f)

    mappings = p2i["mappings"]
    industry_map: dict[str, dict] = defaultdict(lambda: {
        "canonical_name": "",
        "professions": [],
    })

    for prof_key, prof_data in mappings.items():
        dist = prof_data.get("industry_distribution", {})
        all_industries = (
            dist.get("primary_industries", []) +
            dist.get("secondary_industries", [])
        )
        for edge in all_industries:
            ind_key = edge.get("to_key", "")
            if not ind_key:
                continue
            ind_name = edge.get("to_name") or edge.get("industry", "")
            bucket = industry_map[ind_key]
            if not bucket["canonical_name"]:
                bucket["canonical_name"] = ind_name
            bucket["professions"].append({
                "profession_key": prof_key,
                "canonical_name": prof_data.get("canonical_name", prof_key),
                "employment_share": edge.get("employment_share", 0),
                "role_type": edge.get("role_type", ""),
            })

    # Sort professions within each industry by employment_share descending
    for ind in industry_map.values():
        ind["professions"].sort(key=lambda p: p["employment_share"], reverse=True)

    # Sort industries alphabetically by key
    sorted_map = dict(sorted(industry_map.items()))

    result = {
        "schema_metadata": {
            "version": "1.0.0",
            "last_updated": datetime.now(timezone.utc).isoformat(),
            "total_industries": len(sorted_map),
            "total_edges": sum(len(v["professions"]) for v in sorted_map.values()),
            "description": "Inverse mapping from industries to professions (auto-generated from profession_to_industries.json)",
            "source": "profession_to_industries.json",
        },
        "mappings": sorted_map,
    }

    with open(I2P_PATH, "w") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)

    print(f"Wrote {len(sorted_map)} industries, "
          f"{sum(len(v['professions']) for v in sorted_map.values())} edges "
          f"to {I2P_PATH}")


if __name__ == "__main__":
    build()
