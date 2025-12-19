#!/usr/bin/env python3
"""
Hardened CLI Test Harness for Ontology Graph Walks

Strict fail-fast checks:
1. Company scores must come ONLY from P→I weights
2. Every to_key must resolve to canonical taxonomy OR be flagged mapping_only
3. Every via_industry in P→I→P must be one of the P→I industries

Exit codes:
- 0: All checks pass
- 1: Validation failures found

Usage:
    python scripts/graph_walk_harness.py [--fix-report]
"""

import json
import sys
from pathlib import Path
from typing import Dict, List, Set, Tuple
from dataclasses import dataclass, field

ONTOLOGIES = Path(__file__).parent.parent / "ontologies"


@dataclass
class ValidationError:
    """A single validation failure."""
    check: str
    severity: str  # "error" or "warning"
    message: str
    location: str
    fix_hint: str = ""


@dataclass
class HarnessResult:
    """Result of running the test harness."""
    passed: bool = True
    errors: List[ValidationError] = field(default_factory=list)
    warnings: List[ValidationError] = field(default_factory=list)
    walks: Dict = field(default_factory=dict)
    company_ranking: List = field(default_factory=list)


class OntologyHarness:
    """Hardened graph-walk test harness with strict validation."""

    def __init__(self):
        self.p2i = {}
        self.i2p = {}
        self.professions_taxonomy = set()
        self.industries_taxonomy = set()
        self.skills_taxonomy = set()
        self.errors: List[ValidationError] = []
        self.warnings: List[ValidationError] = []

    def load_ontologies(self):
        """Load all ontology files and build canonical key sets."""
        # Load mapping files
        with open(ONTOLOGIES / "profession_to_industries.json") as f:
            self.p2i = json.load(f)

        with open(ONTOLOGIES / "industry_to_professions.json") as f:
            self.i2p = json.load(f)

        # Build canonical profession keys from taxonomy
        with open(ONTOLOGIES / "professions.json") as f:
            prof_data = json.load(f)
            # Extract from main professions tree
            self._extract_profession_keys(prof_data.get("professions", {}))
            # Also extract from root-level containers
            for root_key in ["emerging_roles", "regional_specializations"]:
                if root_key in prof_data:
                    self._extract_profession_keys(prof_data[root_key])

        # Build canonical industry keys from taxonomy
        with open(ONTOLOGIES / "industries.json") as f:
            ind_data = json.load(f)
            self._extract_industry_keys(ind_data.get("industries", {}))

        # Build canonical skill keys from taxonomy
        with open(ONTOLOGIES / "skills.json") as f:
            skills_data = json.load(f)
            self._extract_skill_keys(skills_data.get("categories", {}))

        print(f"Loaded taxonomies:")
        print(f"  Professions: {len(self.professions_taxonomy)} canonical keys")
        print(f"  Industries: {len(self.industries_taxonomy)} canonical keys")
        print(f"  Skills: {len(self.skills_taxonomy)} canonical keys")

    def _extract_profession_keys(self, data: dict, prefix: str = ""):
        """Recursively extract profession keys from taxonomy."""
        for key, value in data.items():
            if isinstance(value, dict):
                # If it has canonical_name, it's a profession entry
                if "canonical_name" in value or "description" in value:
                    self.professions_taxonomy.add(key)
                # Recurse into known container keys
                for container in ["subcategories", "specializations", "emerging_roles",
                                  "regional_specializations", "netherlands"]:
                    if container in value and isinstance(value[container], dict):
                        self._extract_profession_keys(value[container], f"{prefix}.{key}")
                # Also recurse into unknown dicts that might contain professions
                if not any(k in value for k in ["canonical_name", "synonyms", "description"]):
                    self._extract_profession_keys(value, f"{prefix}.{key}")

    def _extract_industry_keys(self, data: dict):
        """Recursively extract industry keys from taxonomy."""
        for key, value in data.items():
            if isinstance(value, dict):
                # Skip alias entries
                if value.get("alias_of"):
                    continue
                # If it has canonical_name, it's an industry entry
                if "canonical_name" in value:
                    self.industries_taxonomy.add(key)
                # Recurse into subcategories
                if "subcategories" in value and isinstance(value["subcategories"], dict):
                    self._extract_industry_keys(value["subcategories"])

    def _extract_skill_keys(self, data: dict):
        """Extract skill IDs from taxonomy."""
        for cat_key, cat_data in data.items():
            if isinstance(cat_data, dict):
                for sub_key, sub_data in cat_data.get("subcategories", {}).items():
                    if isinstance(sub_data, dict):
                        for skill in sub_data.get("skills", []):
                            if isinstance(skill, dict):
                                self.skills_taxonomy.add(skill.get("id", ""))

    def validate_to_key(self, to_key: str, entity_type: str, location: str) -> bool:
        """
        CHECK 2: Every to_key must resolve to canonical taxonomy OR be flagged.
        Returns True if valid, False if error.
        """
        if not to_key:
            self.errors.append(ValidationError(
                check="to_key_exists",
                severity="error",
                message=f"Missing to_key",
                location=location,
                fix_hint="Add to_key field to edge"
            ))
            return False

        # Check against appropriate taxonomy
        if entity_type == "profession":
            if to_key in self.professions_taxonomy:
                return True
            # Check if it's a known mapping-only key (explicitly allowed)
            if self._is_mapping_only_profession(to_key):
                return True
            self.errors.append(ValidationError(
                check="canonical_profession_key",
                severity="error",
                message=f"Profession key '{to_key}' not in taxonomy",
                location=location,
                fix_hint=f"Add '{to_key}' to professions.json OR use canonical key"
            ))
            return False

        elif entity_type == "industry":
            if to_key in self.industries_taxonomy:
                return True
            self.errors.append(ValidationError(
                check="canonical_industry_key",
                severity="error",
                message=f"Industry key '{to_key}' not in taxonomy",
                location=location,
                fix_hint=f"Add '{to_key}' to industries.json OR use canonical key"
            ))
            return False

        return True

    def _is_mapping_only_profession(self, key: str) -> bool:
        """
        Check if a profession key is explicitly allowed as mapping-only.
        These are keys that exist in mappings but intentionally not in taxonomy.
        """
        # Known generic/placeholder keys that should be fixed, not allowed
        DISALLOWED_GENERIC = {"professionals", "workers", "specialists", "managers"}
        if key in DISALLOWED_GENERIC:
            return False

        # For now, no mapping-only keys are allowed - all must be in taxonomy
        return False

    def run_p_to_i_walk(self, profession_key: str) -> Tuple[List[dict], Set[str]]:
        """
        TASK 1: P → I Walk with validation.
        Returns (edges, industry_keys_seen).
        """
        # Resolve to canonical key
        canonical_key = self._resolve_profession_key(profession_key)
        if not canonical_key:
            self.errors.append(ValidationError(
                check="profession_exists",
                severity="error",
                message=f"Profession key '{profession_key}' not found in P→I mappings",
                location="P_to_I.input",
                fix_hint="Use a valid profession key from profession_to_industries.json"
            ))
            return [], set()

        prof_data = self.p2i.get("mappings", {}).get(canonical_key, {})
        industry_dist = prof_data.get("industry_distribution", {})

        edges = []
        industry_keys = set()

        for tier in ["primary_industries", "secondary_industries"]:
            for i, edge in enumerate(industry_dist.get(tier, [])):
                to_key = edge.get("to_key")
                location = f"P_to_I.{canonical_key}.{tier}[{i}]"

                # Validate to_key
                self.validate_to_key(to_key, "industry", location)

                if to_key:
                    industry_keys.add(to_key)
                    edges.append({
                        "to_key": to_key,
                        "to_name": edge.get("to_name", edge.get("industry", "")),
                        "weight": edge.get("employment_share", 0)
                    })

        # Sort by weight
        edges.sort(key=lambda x: x["weight"], reverse=True)
        return edges[:5], industry_keys

    def run_p_to_i_to_p_walk(
        self,
        p_to_i_edges: List[dict],
        p_to_i_industry_keys: Set[str],
        exclude_profession: str
    ) -> List[dict]:
        """
        TASK 2: P → I → P Walk with validation.
        CHECK 3: Every via_industry must be one of the P→I industries.
        """
        adjacent_professions = {}

        for ind_edge in p_to_i_edges:
            ind_key = ind_edge["to_key"]
            if not ind_key:
                continue

            ind_data = self.i2p.get("mappings", {}).get(ind_key, {})

            for cat_name, cat_data in ind_data.get("profession_opportunities", {}).items():
                for j, prof in enumerate(cat_data.get("professions", [])):
                    prof_key = prof.get("to_key")
                    location = f"P_to_I_to_P.{ind_key}.{cat_name}[{j}]"

                    # Validate profession to_key
                    is_valid = self.validate_to_key(prof_key, "profession", location)

                    if not is_valid or not prof_key:
                        continue

                    # Skip original profession
                    if prof_key == exclude_profession:
                        continue

                    # CHECK 3: via_industry must be in P→I result
                    if ind_key not in p_to_i_industry_keys:
                        self.errors.append(ValidationError(
                            check="via_industry_in_p2i",
                            severity="error",
                            message=f"via_industry '{ind_key}' not in P→I industries",
                            location=location,
                            fix_hint="This should not happen - internal consistency error"
                        ))
                        continue

                    score = ind_edge["weight"] * prof.get("employment_share", 0.05)

                    if prof_key not in adjacent_professions:
                        adjacent_professions[prof_key] = {
                            "to_key": prof_key,
                            "to_name": prof.get("to_name", ""),
                            "score": score,
                            "via_industry": ind_key
                        }
                    else:
                        adjacent_professions[prof_key]["score"] += score

        sorted_profs = sorted(
            adjacent_professions.values(),
            key=lambda x: x["score"],
            reverse=True
        )
        return sorted_profs[:5]

    def run_company_ranking(
        self,
        companies: List[dict],
        p_to_i_edges: List[dict]
    ) -> List[dict]:
        """
        TASK 3: Company ranking with validation.
        CHECK 1: Company scores must come ONLY from P→I weights.
        """
        # Build weight lookup ONLY from P→I edges
        p2i_weights = {e["to_key"]: e["weight"] for e in p_to_i_edges if e["to_key"]}

        ranked = []
        for company in companies:
            ind_key = company.get("industry_key")

            # CHECK 1: Score MUST come from P→I weights only
            weight = p2i_weights.get(ind_key)

            if weight is not None and weight > 0:
                ranked.append({
                    "company_id": company["company_id"],
                    "company_name": company["company_name"],
                    "industry_key": ind_key,
                    "score": round(weight, 4),
                    "why": f"P→I weight for {ind_key}: {weight}"
                })

        ranked.sort(key=lambda x: x["score"], reverse=True)
        return ranked[:5]

    def _resolve_profession_key(self, key: str) -> str:
        """Resolve input to canonical profession key in P2I."""
        mappings = self.p2i.get("mappings", {})

        # Direct match
        if key in mappings:
            return key

        # Common aliases
        aliases = {
            "software_engineer": "software_developers",
            "software_developer": "software_developers",
            "data_scientist": "data_scientists",
            "data_analyst": "data_scientists",
        }
        return aliases.get(key, "")

    def run(self, profession_key: str, companies: List[dict]) -> HarnessResult:
        """Run full test harness with all validations."""
        result = HarnessResult()

        print(f"\n{'='*60}")
        print(f"GRAPH WALK HARNESS - Input: {profession_key}")
        print(f"{'='*60}")

        # Load ontologies
        self.load_ontologies()

        # Resolve key
        canonical = self._resolve_profession_key(profession_key)
        print(f"\nResolved '{profession_key}' → '{canonical}'")

        # Task 1: P → I
        print("\n[Task 1] P → I Walk...")
        p_to_i, industry_keys = self.run_p_to_i_walk(profession_key)
        result.walks["P_to_I"] = p_to_i
        print(f"  Found {len(p_to_i)} industries")

        # Task 2: P → I → P
        print("\n[Task 2] P → I → P Walk...")
        p_to_i_to_p = self.run_p_to_i_to_p_walk(p_to_i, industry_keys, canonical)
        result.walks["P_to_I_to_P"] = p_to_i_to_p
        print(f"  Found {len(p_to_i_to_p)} adjacent professions")

        # Task 3: Company Ranking
        print("\n[Task 3] Company Ranking...")
        result.company_ranking = self.run_company_ranking(companies, p_to_i)
        print(f"  Ranked {len(result.company_ranking)} companies")

        # Report results
        result.errors = self.errors
        result.warnings = self.warnings
        result.passed = len(self.errors) == 0

        return result


def main():
    harness = OntologyHarness()

    # Test input
    profession_key = "software_engineer"

    # Simulated companies
    companies = [
        {"company_id": "C001", "company_name": "TechCorp Inc", "industry_key": "information"},
        {"company_id": "C002", "company_name": "FinServ Global", "industry_key": "finance_insurance"},
        {"company_id": "C003", "company_name": "ManuTech Ltd", "industry_key": "manufacturing"},
        {"company_id": "C004", "company_name": "EduTech Solutions", "industry_key": "education"},
        {"company_id": "C005", "company_name": "HealthIT Systems", "industry_key": "healthcare_social"},
        {"company_id": "C006", "company_name": "RetailMax", "industry_key": "retail_trade"},
        {"company_id": "C007", "company_name": "ConsultPro", "industry_key": "professional_services"},
        {"company_id": "C008", "company_name": "GovTech Agency", "industry_key": "public_administration"},
    ]

    result = harness.run(profession_key, companies)

    # Print validation results
    print(f"\n{'='*60}")
    print("VALIDATION RESULTS")
    print(f"{'='*60}")

    if result.errors:
        print(f"\n❌ ERRORS ({len(result.errors)}):")
        # Deduplicate by message
        seen = set()
        unique_errors = []
        for err in result.errors:
            key = (err.check, err.message)
            if key not in seen:
                seen.add(key)
                unique_errors.append(err)

        for err in unique_errors[:20]:  # Limit output
            print(f"  [{err.check}] {err.message}")
            print(f"    Location: {err.location}")
            print(f"    Fix: {err.fix_hint}")
    else:
        print("\n✅ All checks passed!")

    if result.warnings:
        print(f"\n⚠️  WARNINGS ({len(result.warnings)}):")
        for warn in result.warnings[:10]:
            print(f"  {warn.message}")

    # Print JSON output
    print(f"\n{'='*60}")
    print("OUTPUT JSON")
    print(f"{'='*60}")

    output = {
        "input": {"profession_key": profession_key},
        "validation": {
            "passed": result.passed,
            "error_count": len(result.errors),
            "warning_count": len(result.warnings)
        },
        "walks": result.walks,
        "company_ranking": result.company_ranking
    }
    print(json.dumps(output, indent=2))

    # Generate fix report if errors
    if result.errors and "--fix-report" in sys.argv:
        print(f"\n{'='*60}")
        print("FIX REPORT")
        print(f"{'='*60}")

        # Group errors by type
        profession_keys_to_fix = set()
        industry_keys_to_fix = set()

        for err in result.errors:
            if err.check == "canonical_profession_key":
                # Extract key from message
                key = err.message.split("'")[1]
                profession_keys_to_fix.add(key)
            elif err.check == "canonical_industry_key":
                key = err.message.split("'")[1]
                industry_keys_to_fix.add(key)

        if profession_keys_to_fix:
            print(f"\nProfession keys to add to taxonomy or fix in mappings:")
            for k in sorted(profession_keys_to_fix):
                print(f"  - {k}")

        if industry_keys_to_fix:
            print(f"\nIndustry keys to add to taxonomy or fix in mappings:")
            for k in sorted(industry_keys_to_fix):
                print(f"  - {k}")

    return 0 if result.passed else 1


if __name__ == "__main__":
    sys.exit(main())
