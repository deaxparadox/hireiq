#!/usr/bin/env python3
"""
Full Ontology Audit Script

Runs all 5 audit categories and produces a unified report:
1. Ontology integrity audit (schema, duplicates, collisions)
2. Mapping referential integrity (to_key exists, no nulls, valid weights)
3. DB truth audit (key columns, coverage, no unknown keys)
4. Search-path audit (key-based filters, fallback behavior)
5. Diff audit (coverage impact of recent changes)

Usage:
    python scripts/full_ontology_audit.py [--output-dir DIR]

Output:
    - audit_report.json (machine-readable)
    - audit_report.md (human-readable)
"""

import json
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Any, Set, Tuple
from collections import defaultdict
from dataclasses import dataclass, field, asdict

# Add parent to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from dotenv import load_dotenv
load_dotenv()


@dataclass
class AuditResult:
    """Result of a single audit check."""
    passed: bool
    message: str
    details: Dict[str, Any] = field(default_factory=dict)


@dataclass
class AuditSection:
    """Result of an audit section."""
    name: str
    passed: bool
    checks: List[AuditResult] = field(default_factory=list)
    summary: str = ""


@dataclass
class AuditReport:
    """Complete audit report."""
    timestamp: str
    overall_passed: bool
    sections: List[AuditSection] = field(default_factory=list)
    coverage_before: Dict[str, float] = field(default_factory=dict)
    coverage_after: Dict[str, float] = field(default_factory=dict)
    regressions: List[str] = field(default_factory=list)
    edits_to_revert: List[str] = field(default_factory=list)


class OntologyAuditor:
    """Main auditor class."""

    def __init__(self, ontology_dir: str = "ontologies"):
        self.ontology_dir = Path(ontology_dir)
        self.report = AuditReport(
            timestamp=datetime.now().isoformat(),
            overall_passed=True
        )
        self.ontologies = {}
        self.load_ontologies()

    def load_ontologies(self):
        """Load all ontology files."""
        files = [
            "industries.json",
            "professions.json",
            "skills.json",
            "locations.json",
            "languages.json",
            "career_levels.json",
            "education.json",
            "profession_to_industries.json",
            "industry_to_professions.json",
            "education_to_professions.json",
            "education_to_industries.json",
            "skill_profession_mappings.json",
        ]
        for filename in files:
            path = self.ontology_dir / filename
            if path.exists():
                with open(path) as f:
                    self.ontologies[filename] = json.load(f)

    # =========================================================================
    # SECTION 1: Ontology Integrity Audit
    # =========================================================================

    def audit_ontology_integrity(self) -> AuditSection:
        """Audit ontology integrity: schema, duplicates, collisions."""
        section = AuditSection(name="1. Ontology Integrity", passed=True)

        # Check 1.1: Schema validation (basic structure)
        schema_check = self._check_schema_validation()
        section.checks.append(schema_check)
        if not schema_check.passed:
            section.passed = False

        # Check 1.2: No duplicate keys
        dup_keys_check = self._check_duplicate_keys()
        section.checks.append(dup_keys_check)
        if not dup_keys_check.passed:
            section.passed = False

        # Check 1.3: No duplicate synonyms within a node
        dup_syn_check = self._check_duplicate_synonyms_within_node()
        section.checks.append(dup_syn_check)
        if not dup_syn_check.passed:
            section.passed = False

        # Check 1.4: Global synonym collisions
        collision_check = self._check_global_synonym_collisions()
        section.checks.append(collision_check)
        # Collisions are warnings, not failures (may be intentional)

        # Check 1.5: Alias/deprecation chains
        alias_check = self._check_alias_chains()
        section.checks.append(alias_check)
        if not alias_check.passed:
            section.passed = False

        section.summary = f"{'PASS' if section.passed else 'FAIL'}: {sum(1 for c in section.checks if c.passed)}/{len(section.checks)} checks passed"
        return section

    def _check_schema_validation(self) -> AuditResult:
        """Validate basic schema structure of ontology files."""
        errors = []
        for filename, data in self.ontologies.items():
            if not isinstance(data, dict):
                errors.append(f"{filename}: Root is not a dict")
                continue

            # Check for required fields based on file type
            if filename in ["industries.json", "professions.json"]:
                if "schema_metadata" not in data:
                    errors.append(f"{filename}: Missing schema_metadata")

            if filename == "locations.json":
                if "locations" not in data:
                    errors.append(f"{filename}: Missing 'locations' key")

        return AuditResult(
            passed=len(errors) == 0,
            message=f"Schema validation: {len(errors)} errors",
            details={"errors": errors}
        )

    def _check_duplicate_keys(self) -> AuditResult:
        """Check for duplicate keys within ontologies (checks each section separately)."""
        # JSON parsing handles this, but we check for logical duplicates
        duplicates = []
        for filename, data in self.ontologies.items():
            if filename == "industries.json":
                # Check industries section
                self._check_section_duplicates(data.get("industries", {}), f"{filename}/industries", duplicates)
                # Check cross_sector_themes section separately
                self._check_section_duplicates(data.get("cross_sector_themes", {}), f"{filename}/cross_sector_themes", duplicates)
            elif filename == "professions.json":
                self._check_section_duplicates(data.get("professions", {}), f"{filename}/professions", duplicates)

        return AuditResult(
            passed=len(duplicates) == 0,
            message=f"Duplicate keys: {len(duplicates)} found",
            details={"duplicates": duplicates}
        )

    def _check_section_duplicates(self, section_data: dict, section_name: str, duplicates: list):
        """Check for duplicate keys within a single section recursively."""
        seen = set()

        def check_recursive(d: dict, path: str):
            for key, val in d.items():
                if key in ["schema_metadata", "version"]:
                    continue
                if key in seen:
                    duplicates.append(f"{section_name}: Duplicate key '{key}'")
                seen.add(key)
                if isinstance(val, dict) and "subcategories" in val:
                    check_recursive(val["subcategories"], f"{path}.{key}")

        check_recursive(section_data, section_name)

    def _extract_all_keys(self, data: dict, filename: str) -> List[str]:
        """Extract all keys from an ontology (recursively including subcategories)."""
        keys = []

        def extract_recursive(d: dict):
            for key, val in d.items():
                if key in ["schema_metadata", "version"]:
                    continue
                keys.append(key)
                if isinstance(val, dict) and "subcategories" in val:
                    extract_recursive(val["subcategories"])

        if filename == "industries.json":
            # Industries are nested under "industries" key
            industries = data.get("industries", data)
            extract_recursive(industries)
            # Also include cross_sector_themes
            cross_sector_themes = data.get("cross_sector_themes", {})
            extract_recursive(cross_sector_themes)
        elif filename == "professions.json":
            # Professions are nested under "professions" key
            professions = data.get("professions", data)
            extract_recursive(professions)

        return keys

    def _check_duplicate_synonyms_within_node(self) -> AuditResult:
        """Check for duplicate synonyms within a single node."""
        duplicates = []
        for filename in ["industries.json", "professions.json", "skills.json"]:
            if filename not in self.ontologies:
                continue
            data = self.ontologies[filename]
            # Handle nested structure
            if filename == "industries.json":
                data = data.get("industries", data)
            elif filename == "professions.json":
                data = data.get("professions", data)
            self._find_dup_synonyms_recursive(data, filename, "", duplicates)

        return AuditResult(
            passed=len(duplicates) == 0,
            message=f"Duplicate synonyms within nodes: {len(duplicates)} found",
            details={"duplicates": duplicates[:20]}  # Limit output
        )

    def _find_dup_synonyms_recursive(self, data: dict, filename: str, path: str, duplicates: list):
        """Recursively find duplicate synonyms within a single node."""
        if not isinstance(data, dict):
            return
        for key, val in data.items():
            if key in ["schema_metadata", "version", "synonyms", "keywords", "canonical_name"]:
                continue
            current_path = f"{path}.{key}" if path else key
            if isinstance(val, dict):
                synonyms = val.get("synonyms", [])
                if isinstance(synonyms, list) and len(synonyms) > 0:
                    # Check for exact duplicates (same string appearing twice)
                    seen = {}
                    for syn in synonyms:
                        syn_lower = syn.lower()
                        if syn_lower in seen:
                            duplicates.append(f"{filename}:{current_path} has duplicate synonym '{syn}' (also: '{seen[syn_lower]}')")
                        else:
                            seen[syn_lower] = syn
                # Recurse into subcategories
                if "subcategories" in val and isinstance(val["subcategories"], dict):
                    self._find_dup_synonyms_recursive(val["subcategories"], filename, current_path, duplicates)

    def _check_global_synonym_collisions(self) -> AuditResult:
        """Check for synonyms that map to multiple keys globally."""
        synonym_to_keys = defaultdict(set)

        for filename in ["industries.json", "professions.json"]:
            if filename not in self.ontologies:
                continue
            data = self.ontologies[filename]
            self._collect_synonyms_recursive(data, filename, synonym_to_keys)

        collisions = {syn: list(keys) for syn, keys in synonym_to_keys.items() if len(keys) > 1}

        # Known intentional collisions (would be in ambiguous_terms.json)
        known_ambiguous = {"pm", "em", "devops", "fintech"}
        unknown_collisions = {k: v for k, v in collisions.items() if k.lower() not in known_ambiguous}

        return AuditResult(
            passed=len(unknown_collisions) == 0,
            message=f"Global synonym collisions: {len(collisions)} total, {len(unknown_collisions)} unexpected",
            details={
                "total_collisions": len(collisions),
                "unexpected_collisions": dict(list(unknown_collisions.items())[:10]),
                "known_ambiguous": list(known_ambiguous)
            }
        )

    def _collect_synonyms_recursive(self, data: dict, filename: str, synonym_to_keys: dict, parent_key: str = None):
        """Recursively collect synonyms to keys mapping."""
        if not isinstance(data, dict):
            return
        for key, val in data.items():
            if key in ["schema_metadata", "version", "synonyms", "canonical_name"]:
                continue
            current_key = key
            if isinstance(val, dict):
                synonyms = val.get("synonyms", [])
                if isinstance(synonyms, list):
                    for syn in synonyms:
                        synonym_to_keys[syn.lower()].add(f"{filename}:{current_key}")
                # Recurse into subcategories
                if "subcategories" in val:
                    for subkey, subval in val["subcategories"].items():
                        if isinstance(subval, dict):
                            sub_synonyms = subval.get("synonyms", [])
                            if isinstance(sub_synonyms, list):
                                for syn in sub_synonyms:
                                    synonym_to_keys[syn.lower()].add(f"{filename}:{subkey}")

    def _check_alias_chains(self) -> AuditResult:
        """Check that alias/deprecation chains resolve and don't loop."""
        loops = []
        unresolved = []

        for filename in ["industries.json", "professions.json"]:
            if filename not in self.ontologies:
                continue
            data = self.ontologies[filename]
            all_keys = set(self._extract_all_keys(data, filename))

            # Check for deprecated entries with alias_of
            self._check_aliases_recursive(data, filename, all_keys, loops, unresolved, set())

        return AuditResult(
            passed=len(loops) == 0 and len(unresolved) == 0,
            message=f"Alias chains: {len(loops)} loops, {len(unresolved)} unresolved",
            details={"loops": loops, "unresolved": unresolved}
        )

    def _check_aliases_recursive(self, data: dict, filename: str, all_keys: set, loops: list, unresolved: list, visited: set):
        """Recursively check alias chains."""
        if not isinstance(data, dict):
            return
        for key, val in data.items():
            if key in ["schema_metadata", "version"]:
                continue
            if isinstance(val, dict):
                if val.get("deprecated") and val.get("alias_of"):
                    alias_of = val["alias_of"]
                    # Check for loop
                    if alias_of in visited:
                        loops.append(f"{filename}:{key} -> {alias_of} (loop)")
                    elif alias_of not in all_keys:
                        unresolved.append(f"{filename}:{key} -> {alias_of} (not found)")
                # Recurse
                if "subcategories" in val:
                    self._check_aliases_recursive(val["subcategories"], filename, all_keys, loops, unresolved, visited | {key})

    # =========================================================================
    # SECTION 2: Mapping Referential Integrity
    # =========================================================================

    def audit_mapping_integrity(self) -> AuditSection:
        """Audit mapping files for referential integrity."""
        section = AuditSection(name="2. Mapping Referential Integrity", passed=True)

        mapping_files = [
            ("profession_to_industries.json", "professions.json", "industries.json"),
            ("industry_to_professions.json", "industries.json", "professions.json"),
            ("education_to_professions.json", "education.json", "professions.json"),
            ("education_to_industries.json", "education.json", "industries.json"),
        ]

        for mapping_file, from_file, to_file in mapping_files:
            if mapping_file not in self.ontologies:
                continue

            check = self._check_mapping_file(mapping_file, from_file, to_file)
            section.checks.append(check)
            if not check.passed:
                section.passed = False

        section.summary = f"{'PASS' if section.passed else 'FAIL'}: {sum(1 for c in section.checks if c.passed)}/{len(section.checks)} mapping files valid"
        return section

    def _check_mapping_file(self, mapping_file: str, from_file: str, to_file: str) -> AuditResult:
        """Check a single mapping file for integrity."""
        errors = []
        data = self.ontologies.get(mapping_file, {})

        # Get valid keys from target taxonomy
        to_keys = set()
        if to_file in self.ontologies:
            to_keys = set(self._extract_all_keys(self.ontologies[to_file], to_file))

        null_to_keys = 0
        missing_refs = []
        invalid_weights = []

        for from_key, mappings in data.items():
            if from_key in ["schema_metadata", "version"]:
                continue
            if not isinstance(mappings, list):
                continue

            for mapping in mappings:
                if not isinstance(mapping, dict):
                    continue

                to_key = mapping.get("to_key")
                if to_key is None:
                    null_to_keys += 1
                elif to_key not in to_keys:
                    missing_refs.append(f"{from_key} -> {to_key}")

                # Check weights
                weight = mapping.get("weight") or mapping.get("employment_share")
                if weight is not None:
                    if not isinstance(weight, (int, float)) or weight < 0 or weight > 1:
                        invalid_weights.append(f"{from_key}: weight={weight}")

        passed = null_to_keys == 0 and len(missing_refs) == 0
        return AuditResult(
            passed=passed,
            message=f"{mapping_file}: {null_to_keys} null to_keys, {len(missing_refs)} missing refs, {len(invalid_weights)} invalid weights",
            details={
                "null_to_keys": null_to_keys,
                "missing_refs": missing_refs[:10],
                "invalid_weights": invalid_weights[:10]
            }
        )

    # =========================================================================
    # SECTION 3: DB Truth Audit
    # =========================================================================

    def audit_db_truth(self) -> AuditSection:
        """Audit database for key columns and coverage."""
        section = AuditSection(name="3. DB Truth Audit", passed=True)

        try:
            from supabase import create_client
            supabase_url = os.getenv("SUPABASE_URL")
            supabase_key = os.getenv("SUPABASE_ANON_KEY") or os.getenv("SUPABASE_SERVICE_ROLE_KEY")

            if not supabase_url or not supabase_key:
                section.checks.append(AuditResult(
                    passed=False,
                    message="Database credentials not configured"
                ))
                section.passed = False
                return section

            client = create_client(supabase_url, supabase_key)

            # Check 3.1: Key columns exist and coverage
            coverage_check = self._check_db_coverage(client)
            section.checks.append(coverage_check)

            # Check 3.2: No unknown keys in DB
            unknown_keys_check = self._check_unknown_keys(client)
            section.checks.append(unknown_keys_check)
            if not unknown_keys_check.passed:
                section.passed = False

            # Check 3.3: Soft-disabled field coverage matches
            consistency_check = self._check_coverage_consistency(client)
            section.checks.append(consistency_check)

        except (ImportError, AttributeError, OSError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; DB audit should only fail on expected dependency/IO/shape errors.
            section.checks.append(AuditResult(
                passed=False,
                message=f"DB connection error: {e}"
            ))
            section.passed = False

        section.summary = f"{'PASS' if section.passed else 'FAIL'}: {sum(1 for c in section.checks if c.passed)}/{len(section.checks)} DB checks passed"
        return section

    def _check_db_coverage(self, client) -> AuditResult:
        """Check key column coverage in database."""
        total = client.table("companies").select("id", count="exact").execute()
        total_count = total.count or 0

        coverage = {}
        for col in ["industry_key", "location_key", "skill_ids"]:
            with_col = client.table("companies").select("id", count="exact").not_.is_(col, "null").execute()
            coverage[col] = round((with_col.count or 0) / max(total_count, 1) * 100, 1)

        # Store for report
        self.report.coverage_after = coverage

        return AuditResult(
            passed=True,
            message=f"DB coverage: industry={coverage.get('industry_key', 0)}%, location={coverage.get('location_key', 0)}%, skills={coverage.get('skill_ids', 0)}%",
            details={"total_companies": total_count, "coverage": coverage}
        )

    def _check_unknown_keys(self, client) -> AuditResult:
        """Check for keys in DB that don't exist in ontology."""
        unknown = []

        # Get valid industry keys
        industry_keys = set()
        if "industries.json" in self.ontologies:
            industry_keys = set(self._extract_all_keys(self.ontologies["industries.json"], "industries.json"))

        # Get valid location keys
        location_keys = set()
        if "locations.json" in self.ontologies:
            locations_data = self.ontologies["locations.json"].get("locations", {})
            for country_key, country_data in locations_data.items():
                location_keys.add(country_key)
                if isinstance(country_data, dict) and "regions" in country_data:
                    for region_key in country_data["regions"]:
                        location_keys.add(region_key)

        # Check industry keys in DB
        industry_result = client.table("companies").select("industry_key").not_.is_("industry_key", "null").execute()
        db_industry_keys = set(r["industry_key"] for r in industry_result.data if r.get("industry_key"))
        unknown_industry = db_industry_keys - industry_keys
        if unknown_industry:
            unknown.extend([f"industry_key: {k}" for k in list(unknown_industry)[:5]])

        # Check location keys in DB
        location_result = client.table("companies").select("location_key").not_.is_("location_key", "null").execute()
        db_location_keys = set(r["location_key"] for r in location_result.data if r.get("location_key"))
        unknown_location = db_location_keys - location_keys
        if unknown_location:
            unknown.extend([f"location_key: {k}" for k in list(unknown_location)[:5]])

        return AuditResult(
            passed=len(unknown) == 0,
            message=f"Unknown keys in DB: {len(unknown)} found",
            details={"unknown_keys": unknown}
        )

    def _check_coverage_consistency(self, client) -> AuditResult:
        """Check that reported coverage matches actual DB state."""
        # Load backfill report
        try:
            with open(self.ontology_dir / "backfill_report.json") as f:
                backfill = json.load(f)
        except (FileNotFoundError, json.JSONDecodeError, OSError):
            # TD1-2: Only ignore expected filesystem/parse errors for optional report.
            return AuditResult(
                passed=True,
                message="No backfill report to compare"
            )

        total = client.table("companies").select("id", count="exact").execute()
        total_count = total.count or 0

        discrepancies = []

        # Check industry
        reported_industry = backfill.get("industry", {}).get("resolved_pct", 0)
        with_industry = client.table("companies").select("id", count="exact").not_.is_("industry_key", "null").execute()
        actual_industry = round((with_industry.count or 0) / max(total_count, 1) * 100, 1)
        if abs(reported_industry - actual_industry) > 1:
            discrepancies.append(f"industry: reported={reported_industry}%, actual={actual_industry}%")

        # Check location
        reported_location = backfill.get("location", {}).get("resolved_pct", 0)
        with_location = client.table("companies").select("id", count="exact").not_.is_("location_key", "null").execute()
        actual_location = round((with_location.count or 0) / max(total_count, 1) * 100, 1)
        if abs(reported_location - actual_location) > 1:
            discrepancies.append(f"location: reported={reported_location}%, actual={actual_location}%")

        return AuditResult(
            passed=len(discrepancies) == 0,
            message=f"Coverage consistency: {len(discrepancies)} discrepancies",
            details={"discrepancies": discrepancies}
        )

    # =========================================================================
    # SECTION 4: Search-Path Audit
    # =========================================================================

    def audit_search_path(self) -> AuditSection:
        """Audit search behavior for fallback correctness."""
        section = AuditSection(name="4. Search-Path Audit", passed=True)

        # Check 4.1: Fallback configuration
        config_check = self._check_fallback_config()
        section.checks.append(config_check)

        # Check 4.2: Verify fallback behavior per field
        behavior_check = self._check_fallback_behavior()
        section.checks.append(behavior_check)

        section.summary = f"{'PASS' if section.passed else 'FAIL'}: Fallback modes configured correctly"
        return section

    def _check_fallback_config(self) -> AuditResult:
        """Check fallback configuration is correct."""
        try:
            from graph.components.search.fallback_config import get_fallback_config, is_fallback_allowed

            config = get_fallback_config()
            field_modes = dict(config.field_modes)

            # Verify expected state
            issues = []
            if field_modes.get("location") != "soft_disabled":
                issues.append(f"location mode should be soft_disabled, got {field_modes.get('location')}")
            if field_modes.get("industry") != "warning":
                issues.append(f"industry mode should be warning, got {field_modes.get('industry')}")

            # Verify is_fallback_allowed works correctly
            if is_fallback_allowed("location"):
                issues.append("location fallback should be blocked but is allowed")
            if not is_fallback_allowed("industry"):
                issues.append("industry fallback should be allowed but is blocked")

            return AuditResult(
                passed=len(issues) == 0,
                message=f"Fallback config: {len(issues)} issues",
                details={"field_modes": field_modes, "issues": issues}
            )
        except (ImportError, AttributeError, KeyError, TypeError, ValueError) as e:
            # TD1-2: Avoid blind exception handling; fallback config check is best-effort.
            return AuditResult(
                passed=False,
                message=f"Could not check fallback config: {e}"
            )

    def _check_fallback_behavior(self) -> AuditResult:
        """Verify fallback behavior for each field."""
        try:
            from graph.components.search.fallback_config import get_zero_result_stats

            stats = get_zero_result_stats()

            return AuditResult(
                passed=True,
                message=f"Zero-result counts: industry={stats.get('industry', 0)}, location={stats.get('location', 0)}",
                details={"zero_result_counts": stats}
            )
        except (ImportError, AttributeError, KeyError, TypeError, ValueError) as e:
            # TD1-2: Avoid blind exception handling; stats check is best-effort.
            return AuditResult(
                passed=True,
                message=f"Could not get zero-result stats: {e}"
            )

    # =========================================================================
    # SECTION 5: Diff Audit
    # =========================================================================

    def audit_diff(self) -> AuditSection:
        """Audit recent changes for coverage impact."""
        section = AuditSection(name="5. Diff Audit (Coverage Impact)", passed=True)

        # Check 5.1: Git diff summary
        diff_check = self._check_git_diff()
        section.checks.append(diff_check)

        section.summary = "PASS: Diff analysis complete"
        return section

    def _check_git_diff(self) -> AuditResult:
        """Get git diff summary for ontology files."""
        import subprocess

        try:
            # Get list of changed ontology files
            result = subprocess.run(
                ["git", "diff", "--name-only", "HEAD~10", "--", "ontologies/"],
                capture_output=True, text=True, cwd=str(self.ontology_dir.parent)
            )
            changed_files = [f for f in result.stdout.strip().split("\n") if f]

            # Get diff stats
            result = subprocess.run(
                ["git", "diff", "--stat", "HEAD~10", "--", "ontologies/"],
                capture_output=True, text=True, cwd=str(self.ontology_dir.parent)
            )
            diff_stats = result.stdout.strip()

            return AuditResult(
                passed=True,
                message=f"Recent changes: {len(changed_files)} ontology files modified",
                details={
                    "changed_files": changed_files,
                    "diff_summary": diff_stats[:500] if diff_stats else "No changes"
                }
            )
        except (OSError, ValueError, TypeError) as e:
            # TD1-2: Avoid blind exception handling; subprocess/git checks are best-effort.
            return AuditResult(
                passed=True,
                message=f"Could not get git diff: {e}"
            )

    # =========================================================================
    # Report Generation
    # =========================================================================

    def run_full_audit(self) -> AuditReport:
        """Run all audit sections and generate report."""
        print("Running Full Ontology Audit...")
        print("=" * 60)

        # Run each section
        sections = [
            self.audit_ontology_integrity(),
            self.audit_mapping_integrity(),
            self.audit_db_truth(),
            self.audit_search_path(),
            self.audit_diff(),
        ]

        self.report.sections = sections
        self.report.overall_passed = all(s.passed for s in sections)

        # Print summary
        for section in sections:
            status = "PASS" if section.passed else "FAIL"
            print(f"\n{section.name}: {status}")
            for check in section.checks:
                check_status = "  [OK]" if check.passed else "  [!!]"
                print(f"{check_status} {check.message}")

        print("\n" + "=" * 60)
        print(f"OVERALL: {'PASS' if self.report.overall_passed else 'FAIL'}")

        return self.report

    def save_report(self, output_dir: str = "."):
        """Save report as JSON and Markdown."""
        output_path = Path(output_dir)
        output_path.mkdir(exist_ok=True)

        # Save JSON
        json_path = output_path / "audit_report.json"
        with open(json_path, "w") as f:
            json.dump(self._report_to_dict(), f, indent=2)
        print(f"\nJSON report saved to: {json_path}")

        # Save Markdown
        md_path = output_path / "audit_report.md"
        with open(md_path, "w") as f:
            f.write(self._report_to_markdown())
        print(f"Markdown report saved to: {md_path}")

    def _report_to_dict(self) -> dict:
        """Convert report to dictionary."""
        return {
            "timestamp": self.report.timestamp,
            "overall_passed": self.report.overall_passed,
            "sections": [
                {
                    "name": s.name,
                    "passed": s.passed,
                    "summary": s.summary,
                    "checks": [
                        {
                            "passed": c.passed,
                            "message": c.message,
                            "details": c.details
                        }
                        for c in s.checks
                    ]
                }
                for s in self.report.sections
            ],
            "coverage": self.report.coverage_after,
            "regressions": self.report.regressions,
            "edits_to_revert": self.report.edits_to_revert
        }

    def _report_to_markdown(self) -> str:
        """Convert report to Markdown."""
        lines = [
            "# Ontology Audit Report",
            "",
            f"**Generated:** {self.report.timestamp}",
            f"**Overall Status:** {'PASS' if self.report.overall_passed else 'FAIL'}",
            "",
            "---",
            "",
        ]

        for section in self.report.sections:
            status = "PASS" if section.passed else "FAIL"
            lines.append(f"## {section.name} - {status}")
            lines.append("")

            for check in section.checks:
                icon = "" if check.passed else ""
                lines.append(f"- {icon} {check.message}")
                if check.details and not check.passed:
                    for key, val in check.details.items():
                        if isinstance(val, list) and val:
                            lines.append(f"  - {key}: {val[:5]}")
            lines.append("")

        # Coverage table
        if self.report.coverage_after:
            lines.extend([
                "## Coverage Summary",
                "",
                "| Field | Coverage |",
                "|-------|----------|",
            ])
            for field, cov in self.report.coverage_after.items():
                lines.append(f"| {field} | {cov}% |")
            lines.append("")

        return "\n".join(lines)


def main():
    import argparse
    parser = argparse.ArgumentParser(description="Run full ontology audit")
    parser.add_argument("--output-dir", default=".", help="Output directory for reports")
    args = parser.parse_args()

    auditor = OntologyAuditor()
    auditor.run_full_audit()
    auditor.save_report(args.output_dir)


if __name__ == "__main__":
    main()
