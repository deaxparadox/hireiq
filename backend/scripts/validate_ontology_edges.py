#!/usr/bin/env python3
"""
CI Validation Script for Ontology Edges

This script validates that all mapping files follow the unified edge format:
- Every edge must have `to_key` (for traversal)
- Root key should be `mappings` (not legacy names)

Exit codes:
- 0: Pass - all edges have to_key
- 1: Fail - missing to_key fields found

Run from backend directory:
    python scripts/validate_ontology_edges.py
"""

import json
import sys
from pathlib import Path
from typing import Dict, List, Tuple

ONTOLOGIES_DIR = Path(__file__).parent.parent / "ontologies"

# Files to validate and their edge extraction paths
MAPPING_FILES = {
    "profession_to_industries.json": {
        "root_key": "mappings",
        "edge_path": "mappings.*.industry_distribution.{primary_industries,secondary_industries}[]"
    },
    "industry_to_professions.json": {
        "root_key": "mappings",
        "edge_path": "mappings.*.profession_opportunities.*.professions[]"
    },
    "skill_profession_mappings.json": {
        "root_key": "mappings",
        "edge_path": "mappings.*.career_levels.*.{required_skills,preferred_skills,nice_to_have_skills,emerging_skills}[]"
    },
    "education_to_professions.json": {
        "root_key": "mappings",
        "edge_path": "mappings.*.pathways.*.professions[]"
    },
    "education_to_industries.json": {
        "root_key": "mappings",
        "edge_path": "mappings.*.industry_pathways.*.industries[]"
    }
}


def load_json(filename: str) -> dict:
    """Load JSON file from ontologies directory."""
    filepath = ONTOLOGIES_DIR / filename
    if not filepath.exists():
        return {}
    with open(filepath, 'r', encoding='utf-8') as f:
        return json.load(f)


def extract_edges_p2i(data: dict) -> List[Tuple[str, dict]]:
    """Extract edges from profession_to_industries.json"""
    edges = []
    for prof_key, prof_data in data.get('mappings', {}).items():
        industry_dist = prof_data.get('industry_distribution', {})
        for tier in ['primary_industries', 'secondary_industries']:
            for edge in industry_dist.get(tier, []):
                edges.append((f"{prof_key}.{tier}", edge))
    return edges


def extract_edges_i2p(data: dict) -> List[Tuple[str, dict]]:
    """Extract edges from industry_to_professions.json"""
    edges = []
    for ind_key, ind_data in data.get('mappings', {}).items():
        for cat_key, cat_data in ind_data.get('profession_opportunities', {}).items():
            for edge in cat_data.get('professions', []):
                edges.append((f"{ind_key}.{cat_key}", edge))
    return edges


def extract_edges_spm(data: dict) -> List[Tuple[str, dict]]:
    """Extract edges from skill_profession_mappings.json"""
    edges = []
    mappings = data.get('mappings', data.get('profession_skill_requirements', {}))
    for prof_key, prof_data in mappings.items():
        for level, level_data in prof_data.get('career_levels', {}).items():
            for skill_type in ['required_skills', 'preferred_skills', 'nice_to_have_skills', 'emerging_skills']:
                for edge in level_data.get(skill_type, []):
                    if isinstance(edge, dict):
                        edges.append((f"{prof_key}.{level}.{skill_type}", edge))
    return edges


def extract_edges_e2p(data: dict) -> List[Tuple[str, dict]]:
    """Extract edges from education_to_professions.json"""
    edges = []
    for edu_key, edu_data in data.get('mappings', {}).items():
        for pathway_key, pathway_data in edu_data.get('pathways', {}).items():
            for edge in pathway_data.get('professions', []):
                edges.append((f"{edu_key}.{pathway_key}", edge))
    return edges


def extract_edges_e2i(data: dict) -> List[Tuple[str, dict]]:
    """Extract edges from education_to_industries.json"""
    edges = []
    for edu_key, edu_data in data.get('mappings', {}).items():
        for pathway_key, pathway_data in edu_data.get('industry_pathways', {}).items():
            for edge in pathway_data.get('industries', []):
                edges.append((f"{edu_key}.{pathway_key}", edge))
    return edges


def validate_file(filename: str, extract_fn) -> Dict:
    """Validate a single mapping file."""
    data = load_json(filename)
    if not data:
        return {"status": "skip", "reason": "file not found", "errors": []}

    # Check root key
    config = MAPPING_FILES[filename]
    expected_root = config["root_key"]
    has_correct_root = expected_root in data

    # Extract and validate edges
    edges = extract_fn(data)
    total_edges = len(edges)
    missing_to_key = []

    for path, edge in edges:
        if 'to_key' not in edge:
            missing_to_key.append({
                "path": path,
                "edge": str(edge)[:100]
            })

    return {
        "status": "pass" if len(missing_to_key) == 0 else "fail",
        "total_edges": total_edges,
        "missing_to_key": len(missing_to_key),
        "has_correct_root_key": has_correct_root,
        "errors": missing_to_key[:10]  # Limit to first 10
    }


def main():
    print("=" * 60)
    print("ONTOLOGY EDGE VALIDATION")
    print("=" * 60)

    extractors = {
        "profession_to_industries.json": extract_edges_p2i,
        "industry_to_professions.json": extract_edges_i2p,
        "skill_profession_mappings.json": extract_edges_spm,
        "education_to_professions.json": extract_edges_e2p,
        "education_to_industries.json": extract_edges_e2i
    }

    all_passed = True
    results = {}

    for filename in MAPPING_FILES:
        print(f"\nValidating {filename}...")
        result = validate_file(filename, extractors[filename])
        results[filename] = result

        if result["status"] == "pass":
            print(f"  PASS: {result['total_edges']} edges, all have to_key")
            if not result.get("has_correct_root_key", True):
                print(f"  WARN: Root key should be 'mappings'")
        elif result["status"] == "skip":
            print(f"  SKIP: {result['reason']}")
        else:
            all_passed = False
            print(f"  FAIL: {result['missing_to_key']}/{result['total_edges']} edges missing to_key")
            for err in result["errors"][:3]:
                print(f"    - {err['path']}: {err['edge'][:60]}...")

    print("\n" + "=" * 60)
    if all_passed:
        print("VALIDATION PASSED: All edges have to_key")
        print("=" * 60)
        return 0
    else:
        print("VALIDATION FAILED: Some edges missing to_key")
        print("=" * 60)
        return 1


if __name__ == "__main__":
    sys.exit(main())
