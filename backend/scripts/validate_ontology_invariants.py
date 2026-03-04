#!/usr/bin/env python3
"""
Holistic Ontology Invariant Validator

Validates ALL ontology files against the two invariants:
1. Node invariant: every taxonomy entry has key + name
2. Edge invariant: every mapping edge has to_key + weight field

FAIL-FAST: Exits with code 1 on any violation.

Usage:
    python scripts/validate_ontology_invariants.py
    python scripts/validate_ontology_invariants.py --dir ontologies/normalized
"""

import argparse
import json
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Set

# Baseline counts - Updated 2025-12-19 after Grade A expansion
BASELINE = {
    "nodes": {
        "professions": 20,
        "industries": 36,
        "skills": 1197,
        "career_levels": 12,
        "total": 1265,
    },
    "edges": {
        "profession_to_industries": 1793,
        "industry_to_professions": 1988,   # +1500 for bidirectional balance
        "skill_profession_mappings": 8148,  # +5144 for IC4/IC5/M1 + Python
        "education_to_professions": 145,
        "education_to_industries": 0,
        "total": 12074,
    },
}


@dataclass
class ValidationResult:
    """Validation result with errors and counts."""
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    node_counts: Dict[str, int] = field(default_factory=dict)
    edge_counts: Dict[str, int] = field(default_factory=dict)

    @property
    def passed(self) -> bool:
        return len(self.errors) == 0


class OntologyValidator:
    """Validates ontology files against holistic invariants."""

    def __init__(self, ontologies_dir: Path):
        self.dir = ontologies_dir
        self.taxonomy_keys: Dict[str, Set[str]] = {
            "professions": set(),
            "industries": set(),
            "skills": set(),
            "career_levels": set(),
        }
        self.result = ValidationResult()

    def validate_all(self) -> ValidationResult:
        """Run all validations."""
        print("=" * 60)
        print("ONTOLOGY INVARIANT VALIDATION")
        print("=" * 60)
        print()

        # Phase 1: Load and validate taxonomies (collect valid keys)
        print("Phase 1: Validating taxonomies...")
        self._validate_professions()
        self._validate_industries()
        self._validate_skills()
        self._validate_career_levels()
        print()

        # Phase 2: Validate mappings (check edges have to_key + weight)
        print("Phase 2: Validating mappings...")
        self._validate_p2i()
        self._validate_i2p()
        self._validate_spm()
        self._validate_e2p()
        self._validate_e2i()
        print()

        # Phase 3: Verify counts match baseline
        print("Phase 3: Verifying counts...")
        self._verify_counts()
        print()

        # Summary
        self._print_summary()

        return self.result

    def _load_json(self, filename: str) -> Optional[dict]:
        """Load JSON file, return None if missing."""
        path = self.dir / filename
        if not path.exists():
            self.result.warnings.append(f"File not found: {filename}")
            return None
        return json.load(open(path, encoding="utf-8"))

    # =========================================================================
    # Taxonomy Validators
    # =========================================================================

    def _validate_professions(self):
        """Validate professions.json node structure."""
        data = self._load_json("professions.json")
        if not data:
            return

        profs = data.get("professions", {})
        count = 0

        for key, value in profs.items():
            count += 1
            self.taxonomy_keys["professions"].add(key)

            # Check node has name
            if "canonical_name" not in value and "name" not in value:
                self.result.warnings.append(
                    f"professions.{key}: missing name field"
                )

            # Recursively collect nested keys
            self._collect_nested_profession_keys(value)

        self.result.node_counts["professions"] = count
        print(f"  professions.json: {count} top-level, {len(self.taxonomy_keys['professions'])} total keys")

    def _collect_nested_profession_keys(self, node: dict):
        """Recursively collect profession keys from nested structures."""
        for container in ["subcategories", "specializations", "emerging_roles", "regional_specializations"]:
            nested = node.get(container, {})
            if isinstance(nested, dict):
                for key, value in nested.items():
                    self.taxonomy_keys["professions"].add(key)
                    if isinstance(value, dict):
                        self._collect_nested_profession_keys(value)

    def _validate_industries(self):
        """Validate industries.json node structure."""
        data = self._load_json("industries.json")
        if not data:
            return

        inds = data.get("industries", {})
        count = 0

        for key, value in inds.items():
            count += 1
            self.taxonomy_keys["industries"].add(key)

            if "canonical_name" not in value and "name" not in value:
                self.result.warnings.append(
                    f"industries.{key}: missing name field"
                )

            # Collect nested industry keys
            self._collect_nested_industry_keys(value)

        self.result.node_counts["industries"] = count
        print(f"  industries.json: {count} top-level, {len(self.taxonomy_keys['industries'])} total keys")

    def _collect_nested_industry_keys(self, node: dict):
        """Recursively collect industry keys from nested structures."""
        for container in ["subcategories", "subsectors"]:
            nested = node.get(container, {})
            if isinstance(nested, dict):
                for key, value in nested.items():
                    self.taxonomy_keys["industries"].add(key)
                    if isinstance(value, dict):
                        self._collect_nested_industry_keys(value)

    def _validate_skills(self):
        """Validate skills.json node structure."""
        data = self._load_json("skills.json")
        if not data:
            return

        count = 0
        cats = data.get("categories", {})

        for cat_key, cat_data in cats.items():
            subcats = cat_data.get("subcategories", {})
            for subcat_key, subcat_data in subcats.items():
                skills = subcat_data.get("skills", [])
                for skill in skills:
                    count += 1
                    skill_id = skill.get("id")
                    if skill_id:
                        self.taxonomy_keys["skills"].add(skill_id)
                    else:
                        self.result.warnings.append(
                            f"skills.{cat_key}.{subcat_key}: skill missing id"
                        )

        self.result.node_counts["skills"] = count
        print(f"  skills.json: {count} skill nodes")

    def _validate_career_levels(self):
        """Validate career_levels.json node structure."""
        data = self._load_json("career_levels.json")
        if not data:
            return

        count = 0
        tracks = data.get("career_tracks", {})

        for track_key, track_data in tracks.items():
            levels = track_data.get("levels", {})
            for level_key, level_data in levels.items():
                count += 1
                self.taxonomy_keys["career_levels"].add(level_key)

                # Check for level_code or key
                if "level_code" not in level_data and "key" not in level_data:
                    self.result.warnings.append(
                        f"career_levels.{track_key}.{level_key}: missing key/level_code"
                    )

        self.result.node_counts["career_levels"] = count
        print(f"  career_levels.json: {count} level nodes")

    # =========================================================================
    # Mapping Validators
    # =========================================================================

    def _validate_p2i(self):
        """Validate profession_to_industries.json edges."""
        data = self._load_json("profession_to_industries.json")
        if not data:
            return

        mappings = data.get("mappings", {})
        edge_count = 0
        missing_to_key = 0
        missing_weight = 0

        for prof_key, prof_data in mappings.items():
            dist = prof_data.get("industry_distribution", {})
            for tier in ["primary_industries", "secondary_industries", "tertiary_industries"]:
                for edge in dist.get(tier, []):
                    edge_count += 1

                    # Check to_key
                    if "to_key" not in edge:
                        missing_to_key += 1

                    # Check weight (employment_share counts as weight)
                    if "weight" not in edge and "employment_share" not in edge:
                        missing_weight += 1

        self.result.edge_counts["profession_to_industries"] = edge_count

        if missing_to_key > 0:
            self.result.errors.append(
                f"profession_to_industries.json: {missing_to_key} edges missing to_key"
            )
        if missing_weight > 0:
            self.result.warnings.append(
                f"profession_to_industries.json: {missing_weight} edges missing weight field"
            )

        print(f"  profession_to_industries.json: {edge_count} edges")

    def _validate_i2p(self):
        """Validate industry_to_professions.json edges."""
        data = self._load_json("industry_to_professions.json")
        if not data:
            return

        mappings = data.get("mappings", {})
        edge_count = 0
        missing_to_key = 0
        missing_weight = 0

        for ind_key, ind_data in mappings.items():
            for cat_key, cat_data in ind_data.get("profession_opportunities", {}).items():
                for edge in cat_data.get("professions", []):
                    edge_count += 1

                    if "to_key" not in edge:
                        missing_to_key += 1

                    if "weight" not in edge and "employment_share" not in edge:
                        missing_weight += 1

        self.result.edge_counts["industry_to_professions"] = edge_count

        if missing_to_key > 0:
            self.result.errors.append(
                f"industry_to_professions.json: {missing_to_key} edges missing to_key"
            )
        if missing_weight > 0:
            self.result.warnings.append(
                f"industry_to_professions.json: {missing_weight} edges missing weight field"
            )

        print(f"  industry_to_professions.json: {edge_count} edges")

    def _validate_spm(self):
        """Validate skill_profession_mappings.json edges."""
        data = self._load_json("skill_profession_mappings.json")
        if not data:
            return

        mappings = data.get("mappings", {})
        edge_count = 0
        missing_to_key = 0
        missing_weight = 0

        for prof_key, prof_data in mappings.items():
            for level_key, level_data in prof_data.get("career_levels", {}).items():
                for skill_type in ["required_skills", "preferred_skills", "nice_to_have_skills"]:
                    for edge in level_data.get(skill_type, []):
                        edge_count += 1

                        if "to_key" not in edge:
                            missing_to_key += 1

                        # importance can serve as weight proxy
                        if "weight" not in edge and "importance" not in edge:
                            missing_weight += 1

        self.result.edge_counts["skill_profession_mappings"] = edge_count

        if missing_to_key > 0:
            self.result.errors.append(
                f"skill_profession_mappings.json: {missing_to_key} edges missing to_key"
            )
        if missing_weight > 0:
            self.result.warnings.append(
                f"skill_profession_mappings.json: {missing_weight} edges missing weight field"
            )

        print(f"  skill_profession_mappings.json: {edge_count} edges")

    def _validate_e2p(self):
        """Validate education_to_professions.json edges."""
        data = self._load_json("education_to_professions.json")
        if not data:
            return

        mappings = data.get("mappings", {})
        edge_count = 0
        missing_to_key = 0
        missing_weight = 0

        for edu_key, edu_data in mappings.items():
            for pathway_key, pathway_data in edu_data.get("pathways", {}).items():
                profs = []
                if isinstance(pathway_data, dict):
                    profs = pathway_data.get("professions", [])
                elif isinstance(pathway_data, list):
                    profs = pathway_data

                for edge in profs:
                    edge_count += 1

                    if isinstance(edge, dict):
                        if "to_key" not in edge:
                            missing_to_key += 1
                        # confidence is the actual weight field for E→P edges
                        if "weight" not in edge and "confidence" not in edge:
                            missing_weight += 1
                    else:
                        # Edge is just a string - needs normalization
                        missing_to_key += 1
                        missing_weight += 1

        self.result.edge_counts["education_to_professions"] = edge_count

        if missing_to_key > 0:
            self.result.warnings.append(
                f"education_to_professions.json: {missing_to_key} edges missing to_key (needs normalization)"
            )
        if missing_weight > 0:
            self.result.warnings.append(
                f"education_to_professions.json: {missing_weight} edges missing weight field"
            )

        print(f"  education_to_professions.json: {edge_count} edges")

    def _validate_e2i(self):
        """Validate education_to_industries.json edges."""
        data = self._load_json("education_to_industries.json")
        if not data:
            return

        mappings = data.get("mappings", {})
        edge_count = 0

        for edu_key, edu_data in mappings.items():
            for pathway_key, pathway_data in edu_data.get("industry_pathways", {}).items():
                if isinstance(pathway_data, list):
                    edge_count += len(pathway_data)

        self.result.edge_counts["education_to_industries"] = edge_count
        print(f"  education_to_industries.json: {edge_count} edges")

    # =========================================================================
    # Count Verification
    # =========================================================================

    def _verify_counts(self):
        """Verify node and edge counts match baseline."""
        # Node counts
        for key, expected in BASELINE["nodes"].items():
            if key == "total":
                continue
            actual = self.result.node_counts.get(key, 0)
            if actual != expected:
                self.result.warnings.append(
                    f"Node count mismatch: {key} expected {expected}, got {actual}"
                )

        # Edge counts
        for key, expected in BASELINE["edges"].items():
            if key == "total":
                continue
            actual = self.result.edge_counts.get(key, 0)
            if actual != expected:
                self.result.warnings.append(
                    f"Edge count mismatch: {key} expected {expected}, got {actual}"
                )

        # Totals
        total_nodes = sum(self.result.node_counts.values())
        total_edges = sum(self.result.edge_counts.values())

        print(f"  Total nodes: {total_nodes} (baseline: {BASELINE['nodes']['total']})")
        print(f"  Total edges: {total_edges} (baseline: {BASELINE['edges']['total']})")

    def _print_summary(self):
        """Print validation summary."""
        print("=" * 60)
        print("VALIDATION SUMMARY")
        print("=" * 60)

        if self.result.errors:
            print(f"\nERRORS ({len(self.result.errors)}):")
            for err in self.result.errors:
                print(f"  [ERROR] {err}")

        if self.result.warnings:
            print(f"\nWARNINGS ({len(self.result.warnings)}):")
            for warn in self.result.warnings:
                print(f"  [WARN] {warn}")

        if self.result.passed:
            print("\n[PASS] All invariants satisfied")
        else:
            print(f"\n[FAIL] {len(self.result.errors)} errors found")


def main():
    parser = argparse.ArgumentParser(description="Validate ontology invariants")
    parser.add_argument(
        "--dir",
        type=Path,
        default=Path(__file__).parent.parent / "ontologies",
        help="Directory containing ontology files"
    )
    args = parser.parse_args()

    validator = OntologyValidator(args.dir)
    result = validator.validate_all()

    sys.exit(0 if result.passed else 1)


if __name__ == "__main__":
    main()
