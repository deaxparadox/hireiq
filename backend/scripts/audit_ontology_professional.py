#!/usr/bin/env python3
"""
Professional Ontology Audit Tool

Industry-grade validation for multi-hop knowledge graphs.
Runs 10 critical checks that professional ontology systems (LinkedIn, O*NET, ESCO) use.

Usage:
    python scripts/audit_ontology_professional.py
    python scripts/audit_ontology_professional.py --fix  # Show fix suggestions
"""

import argparse
import json
import math
import sys
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Set, Tuple


@dataclass
class AuditResult:
    """Audit result with issues and metrics."""
    checks_passed: int = 0
    checks_failed: int = 0
    checks_warning: int = 0
    issues: List[Dict] = field(default_factory=list)
    metrics: Dict = field(default_factory=dict)

    def add_issue(self, severity: str, category: str, message: str, fix: str = None):
        self.issues.append({
            "severity": severity,
            "category": category,
            "message": message,
            "fix": fix
        })
        if severity == "error":
            self.checks_failed += 1
        elif severity == "warning":
            self.checks_warning += 1


class ProfessionalOntologyAuditor:
    """Professional-grade ontology auditor."""

    def __init__(self, ontologies_dir: Path):
        self.dir = ontologies_dir
        self.result = AuditResult()
        self.data = {}

    def load_all(self):
        """Load all ontology files."""
        files = [
            "professions.json",
            "industries.json",
            "skills.json",
            "profession_to_industries.json",
            "industry_to_professions.json",
            "skill_profession_mappings.json",
            "career_levels.json",
            "education_to_professions.json",
        ]
        for fname in files:
            path = self.dir / fname
            if path.exists():
                self.data[fname] = json.load(open(path, encoding="utf-8"))

    def run_all_checks(self) -> AuditResult:
        """Run all professional audit checks."""
        print("=" * 70)
        print("PROFESSIONAL ONTOLOGY AUDIT")
        print(f"Generated: {datetime.now().isoformat()}")
        print("=" * 70)
        print()

        self.load_all()

        # Run all 10 checks
        self.check_1_bidirectional_consistency()
        self.check_2_orphan_nodes()
        self.check_3_circular_references()
        self.check_4_key_consistency_across_files()
        self.check_5_multi_hop_reachability()
        self.check_6_weight_entropy()
        self.check_7_skill_coverage_by_level()
        self.check_8_external_standard_alignment()
        self.check_9_synonym_richness()
        self.check_10_real_world_scenarios()

        # Summary
        self._print_summary()
        return self.result

    # =========================================================================
    # Check 1: Bidirectional Consistency (P↔I)
    # =========================================================================
    def check_1_bidirectional_consistency(self):
        """Check if P→I and I→P edges are consistent."""
        print("1. BIDIRECTIONAL CONSISTENCY (P↔I)")
        print("-" * 50)

        p2i = self.data.get("profession_to_industries.json", {})
        i2p = self.data.get("industry_to_professions.json", {})

        p2i_edges = set()
        for prof, data in p2i.get("mappings", {}).items():
            dist = data.get("industry_distribution", {})
            for tier in ["primary_industries", "secondary_industries", "tertiary_industries"]:
                for edge in dist.get(tier, []):
                    to_key = edge.get("to_key")
                    if to_key:
                        p2i_edges.add((prof, to_key))

        i2p_edges = set()
        for ind, data in i2p.get("mappings", {}).items():
            for cat, cat_data in data.get("profession_opportunities", {}).items():
                for edge in cat_data.get("professions", []):
                    to_key = edge.get("to_key")
                    if to_key:
                        i2p_edges.add((to_key, ind))

        p2i_only = p2i_edges - i2p_edges
        i2p_only = i2p_edges - p2i_edges

        asymmetry_ratio = len(p2i_only) / len(p2i_edges) if p2i_edges else 0

        print(f"  P→I edges: {len(p2i_edges)}")
        print(f"  I→P edges: {len(i2p_edges)}")
        print(f"  Asymmetric P→I only: {len(p2i_only)} ({asymmetry_ratio:.1%})")
        print(f"  Asymmetric I→P only: {len(i2p_only)}")

        self.result.metrics["bidirectional"] = {
            "p2i_edges": len(p2i_edges),
            "i2p_edges": len(i2p_edges),
            "asymmetric_ratio": asymmetry_ratio
        }

        # This is expected - P2I is more granular than I2P
        if asymmetry_ratio > 0.9:
            self.result.add_issue(
                "warning", "bidirectional",
                f"High asymmetry ratio ({asymmetry_ratio:.1%}) - I2P may need expansion",
                "Add more profession entries to industry_to_professions.json"
            )
        else:
            self.result.checks_passed += 1

        print()

    # =========================================================================
    # Check 2: Orphan Nodes
    # =========================================================================
    def check_2_orphan_nodes(self):
        """Check for nodes with no edges."""
        print("2. ORPHAN NODE DETECTION")
        print("-" * 50)

        profs_data = self.data.get("professions.json", {})
        p2i = self.data.get("profession_to_industries.json", {})
        spm = self.data.get("skill_profession_mappings.json", {})

        # Collect taxonomy keys
        taxonomy_profs = self._collect_keys(profs_data.get("professions", {}))
        p2i_profs = set(p2i.get("mappings", {}).keys())
        spm_profs = set(spm.get("mappings", {}).keys())

        connected = taxonomy_profs & (p2i_profs | spm_profs)
        orphans = taxonomy_profs - p2i_profs - spm_profs

        orphan_ratio = len(orphans) / len(taxonomy_profs) if taxonomy_profs else 0

        print(f"  Taxonomy professions: {len(taxonomy_profs)}")
        print(f"  Connected (P2I or SPM): {len(connected)}")
        print(f"  Orphan professions: {len(orphans)} ({orphan_ratio:.1%})")

        self.result.metrics["orphans"] = {
            "total": len(taxonomy_profs),
            "connected": len(connected),
            "orphan_count": len(orphans),
            "orphan_ratio": orphan_ratio
        }

        if orphan_ratio > 0.4:
            self.result.add_issue(
                "warning", "orphans",
                f"High orphan ratio ({orphan_ratio:.1%}) - many professions have no edges",
                "Add mappings for orphan professions or prune taxonomy"
            )
        else:
            self.result.checks_passed += 1

        print()

    # =========================================================================
    # Check 3: Circular References
    # =========================================================================
    def check_3_circular_references(self):
        """Check for circular alias references."""
        print("3. CIRCULAR REFERENCE CHECK")
        print("-" * 50)

        inds = self.data.get("industries.json", {})
        circular = []

        for key, data in inds.get("industries", {}).items():
            alias = data.get("alias_of")
            if alias:
                if alias == key:
                    circular.append(f"{key} → self")
                elif alias not in inds["industries"]:
                    circular.append(f"{key} → {alias} (missing)")
                else:
                    target = inds["industries"].get(alias, {})
                    if target.get("alias_of"):
                        circular.append(f"{key} → {alias} → {target.get('alias_of')} (chain)")

        if circular:
            print(f"  Circular/broken aliases: {len(circular)}")
            for c in circular[:5]:
                print(f"    {c}")
            self.result.add_issue(
                "error", "circular",
                f"Found {len(circular)} circular or broken alias references",
                "Fix alias chains to point to canonical keys"
            )
        else:
            print("  ✅ No circular references")
            self.result.checks_passed += 1

        print()

    # =========================================================================
    # Check 4: Key Consistency Across Files
    # =========================================================================
    def check_4_key_consistency_across_files(self):
        """Check if profession keys are consistent across P2I and SPM."""
        print("4. KEY CONSISTENCY (P2I ↔ SPM)")
        print("-" * 50)

        p2i = self.data.get("profession_to_industries.json", {})
        spm = self.data.get("skill_profession_mappings.json", {})

        p2i_keys = set(p2i.get("mappings", {}).keys())
        spm_keys = set(spm.get("mappings", {}).keys())

        overlap = p2i_keys & spm_keys
        p2i_only = p2i_keys - spm_keys
        spm_only = spm_keys - p2i_keys

        # Find potential mismatches (singular/plural, underscores)
        mismatches = []
        for k1 in p2i_only:
            for k2 in spm_only:
                if self._are_similar_keys(k1, k2):
                    mismatches.append((k1, k2))

        coverage = len(overlap) / len(p2i_keys) if p2i_keys else 0

        print(f"  P2I professions: {len(p2i_keys)}")
        print(f"  SPM professions: {len(spm_keys)}")
        print(f"  Overlap (can do P→I + P→S): {len(overlap)} ({coverage:.1%})")
        print(f"  Key mismatches found: {len(mismatches)}")

        if mismatches:
            print("  Potential fixes:")
            for p2i_k, spm_k in mismatches[:5]:
                print(f"    {p2i_k} (P2I) ↔ {spm_k} (SPM)")

        self.result.metrics["key_consistency"] = {
            "overlap": len(overlap),
            "p2i_only": len(p2i_only),
            "spm_only": len(spm_only),
            "mismatches": len(mismatches),
            "coverage": coverage
        }

        if mismatches:
            self.result.add_issue(
                "error", "key_consistency",
                f"Found {len(mismatches)} key mismatches between P2I and SPM",
                "Standardize keys or add synonyms/aliases"
            )
        elif coverage < 0.5:
            self.result.add_issue(
                "warning", "key_consistency",
                f"Low coverage ({coverage:.1%}) - many P2I entries lack skill mappings"
            )
        else:
            self.result.checks_passed += 1

        print()

    # =========================================================================
    # Check 5: Multi-hop Reachability
    # =========================================================================
    def check_5_multi_hop_reachability(self):
        """Test actual multi-hop traversal scenarios."""
        print("5. MULTI-HOP REACHABILITY (Career Transitions)")
        print("-" * 50)

        p2i = self.data.get("profession_to_industries.json", {})
        i2p = self.data.get("industry_to_professions.json", {})

        test_profs = ["software_developers", "data_scientists", "accountants", "nurses"]
        reachability = []

        for prof in test_profs:
            industries = self._get_industries_for_prof(p2i, prof)
            reachable = set()
            for ind in industries:
                reachable.update(self._get_profs_for_industry(i2p, ind))
            reachable.discard(prof)
            reachability.append((prof, len(industries), len(reachable)))
            print(f"  {prof}: {len(industries)} industries → {len(reachable)} reachable professions")

        # Check for dead ends
        dead_ends = [r for r in reachability if r[2] == 0]
        if dead_ends:
            self.result.add_issue(
                "warning", "reachability",
                f"{len(dead_ends)} test professions have no reachable transitions",
                "Ensure I2P has entries for all industries in P2I"
            )
        else:
            self.result.checks_passed += 1

        print()

    # =========================================================================
    # Check 6: Weight Entropy
    # =========================================================================
    def check_6_weight_entropy(self):
        """Check weight distribution entropy (diversity)."""
        print("6. WEIGHT DISTRIBUTION ENTROPY")
        print("-" * 50)

        p2i = self.data.get("profession_to_industries.json", {})
        entropies = []

        for prof, data in p2i.get("mappings", {}).items():
            dist = data.get("industry_distribution", {})
            weights = []
            for tier in ["primary_industries", "secondary_industries", "tertiary_industries"]:
                for edge in dist.get(tier, []):
                    w = edge.get("weight") or edge.get("employment_share")
                    if w:
                        weights.append(float(w))
            if weights:
                entropies.append((prof, self._calc_entropy(weights), len(weights)))

        if entropies:
            entropies.sort(key=lambda x: x[1])
            avg_entropy = sum(e[1] for e in entropies) / len(entropies)

            print(f"  Average entropy: {avg_entropy:.2f} (healthy: 1.5-3.0)")
            print(f"  Lowest: {entropies[0][0]} (H={entropies[0][1]:.2f})")
            print(f"  Highest: {entropies[-1][0]} (H={entropies[-1][1]:.2f})")

            self.result.metrics["entropy"] = {"average": avg_entropy}

            if avg_entropy < 1.0:
                self.result.add_issue(
                    "warning", "entropy",
                    f"Low average entropy ({avg_entropy:.2f}) - distributions too concentrated"
                )
            else:
                self.result.checks_passed += 1
        else:
            self.result.checks_passed += 1

        print()

    # =========================================================================
    # Check 7: Skill Coverage by Level
    # =========================================================================
    def check_7_skill_coverage_by_level(self):
        """Check skill coverage across career levels."""
        print("7. SKILL COVERAGE BY CAREER LEVEL")
        print("-" * 50)

        spm = self.data.get("skill_profession_mappings.json", {})
        level_skills = defaultdict(lambda: {"required": 0, "preferred": 0, "nice_to_have": 0})

        for prof, pdata in spm.get("mappings", {}).items():
            for level, ldata in pdata.get("career_levels", {}).items():
                level_skills[level]["required"] += len(ldata.get("required_skills", []))
                level_skills[level]["preferred"] += len(ldata.get("preferred_skills", []))
                level_skills[level]["nice_to_have"] += len(ldata.get("nice_to_have_skills", []))

        for level in sorted(level_skills.keys()):
            data = level_skills[level]
            total = sum(data.values())
            print(f"  {level}: {total} skills ({data['required']} req, {data['preferred']} pref)")

        # Check for imbalance
        totals = [sum(level_skills[l].values()) for l in level_skills]
        if totals and max(totals) > 10 * min(totals):
            self.result.add_issue(
                "warning", "skill_coverage",
                "Large imbalance in skill coverage across career levels"
            )
        else:
            self.result.checks_passed += 1

        print()

    # =========================================================================
    # Check 8: External Standard Alignment
    # =========================================================================
    def check_8_external_standard_alignment(self):
        """Check alignment with ISCO/NAICS standards."""
        print("8. EXTERNAL STANDARD ALIGNMENT")
        print("-" * 50)

        profs = self.data.get("professions.json", {})
        inds = self.data.get("industries.json", {})

        # Count ISCO coverage
        isco_count = self._count_isco(profs.get("professions", {}))
        total_profs = isco_count["has_isco"] + isco_count["no_isco"]
        isco_pct = (isco_count["has_isco"] / total_profs * 100) if total_profs > 0 else 0

        # Count NAICS coverage
        has_naics = sum(1 for v in inds.get("industries", {}).values() if v.get("naics_codes"))
        total_inds = len(inds.get("industries", {}))
        naics_pct = (has_naics / total_inds * 100) if total_inds > 0 else 0

        print(f"  ISCO coverage: {isco_count['has_isco']}/{total_profs} ({isco_pct:.1f}%)")
        print(f"  NAICS coverage: {has_naics}/{total_inds} ({naics_pct:.1f}%)")

        self.result.metrics["standards"] = {"isco_pct": isco_pct, "naics_pct": naics_pct}

        if isco_pct > 80 and naics_pct > 80:
            self.result.checks_passed += 1
        else:
            self.result.add_issue(
                "info", "standards",
                "Consider adding more ISCO/NAICS codes for interoperability"
            )

        print()

    # =========================================================================
    # Check 9: Synonym Richness
    # =========================================================================
    def check_9_synonym_richness(self):
        """Check synonym coverage for search quality."""
        print("9. SYNONYM RICHNESS (Search Quality)")
        print("-" * 50)

        profs = self.data.get("professions.json", {})
        inds = self.data.get("industries.json", {})

        prof_syns = self._count_synonyms(profs.get("professions", {}))
        ind_syns = self._count_synonyms(inds.get("industries", {}))

        prof_avg = sum(prof_syns) / len(prof_syns) if prof_syns else 0
        ind_avg = sum(ind_syns) / len(ind_syns) if ind_syns else 0

        print(f"  Profession synonyms: {sum(prof_syns)} total, {prof_avg:.1f} avg per entry")
        print(f"  Industry synonyms: {sum(ind_syns)} total, {ind_avg:.1f} avg per entry")

        self.result.metrics["synonyms"] = {"prof_avg": prof_avg, "ind_avg": ind_avg}

        if prof_avg >= 3 and ind_avg >= 3:
            self.result.checks_passed += 1
        else:
            self.result.add_issue(
                "info", "synonyms",
                "Consider adding more synonyms to improve search matching"
            )

        print()

    # =========================================================================
    # Check 10: Real-world Scenarios
    # =========================================================================
    def check_10_real_world_scenarios(self):
        """Test real-world user scenarios."""
        print("10. REAL-WORLD SCENARIO TESTS")
        print("-" * 50)

        p2i = self.data.get("profession_to_industries.json", {})
        i2p = self.data.get("industry_to_professions.json", {})
        spm = self.data.get("skill_profession_mappings.json", {})

        scenarios_passed = 0

        # Scenario 1: Career transition
        print("  Scenario 1: Software Dev → PM transition")
        sw_inds = self._get_industries_for_prof(p2i, "software_developers")
        pm_inds = self._get_industries_for_prof(p2i, "product_managers")
        shared = sw_inds & pm_inds
        print(f"    Shared industries: {len(shared)}")
        if shared:
            scenarios_passed += 1

        # Scenario 2: Industry job search
        print("  Scenario 2: Jobs in Finance")
        finance_profs = self._get_profs_for_industry(i2p, "finance_insurance")
        print(f"    Professions found: {len(finance_profs)}")
        if len(finance_profs) >= 10:
            scenarios_passed += 1

        # Scenario 3: Skill-based matching
        print("  Scenario 3: Professions with Python")
        python_profs = self._find_profs_with_skill(spm, "python")
        print(f"    Professions found: {len(python_profs)}")
        if len(python_profs) >= 5:
            scenarios_passed += 1
        else:
            self.result.add_issue(
                "warning", "scenarios",
                f"Only {len(python_profs)} professions have Python skill mapped",
                "Add Python skill to more tech professions in SPM"
            )

        if scenarios_passed >= 2:
            self.result.checks_passed += 1

        print()

    # =========================================================================
    # Helper Methods
    # =========================================================================
    def _collect_keys(self, d: dict, keys: Set[str] = None) -> Set[str]:
        """Recursively collect all keys from nested dict."""
        if keys is None:
            keys = set()
        skip = {"canonical_name", "name", "description", "synonyms", "confidence",
                "isco_major_group", "isco_minor_group", "isco_unit_group", "naics_codes", "nace_codes"}
        if isinstance(d, dict):
            for k, v in d.items():
                if k not in skip:
                    keys.add(k)
                if isinstance(v, dict):
                    self._collect_keys(v, keys)
        return keys

    def _are_similar_keys(self, k1: str, k2: str) -> bool:
        """Check if two keys are similar (singular/plural, underscore variations)."""
        k1_norm = k1.lower().rstrip("s").replace("_", "")
        k2_norm = k2.lower().rstrip("s").replace("_", "")
        return k1_norm == k2_norm and k1 != k2

    def _get_industries_for_prof(self, p2i: dict, prof_key: str) -> Set[str]:
        """Get all industry keys for a profession."""
        inds = set()
        data = p2i.get("mappings", {}).get(prof_key, {})
        dist = data.get("industry_distribution", {})
        for tier in ["primary_industries", "secondary_industries", "tertiary_industries"]:
            for edge in dist.get(tier, []):
                if edge.get("to_key"):
                    inds.add(edge["to_key"])
        return inds

    def _get_profs_for_industry(self, i2p: dict, ind_key: str) -> Set[str]:
        """Get all profession keys for an industry."""
        profs = set()
        data = i2p.get("mappings", {}).get(ind_key, {})
        for cat, cat_data in data.get("profession_opportunities", {}).items():
            for edge in cat_data.get("professions", []):
                if edge.get("to_key"):
                    profs.add(edge["to_key"])
        return profs

    def _calc_entropy(self, weights: List[float]) -> float:
        """Calculate Shannon entropy of weight distribution."""
        if not weights or sum(weights) == 0:
            return 0
        total = sum(weights)
        probs = [w / total for w in weights if w > 0]
        return -sum(p * math.log2(p) for p in probs if p > 0)

    def _count_isco(self, d: dict, counts: dict = None) -> dict:
        """Count entries with ISCO codes."""
        if counts is None:
            counts = {"has_isco": 0, "no_isco": 0}
        if isinstance(d, dict):
            for k, v in d.items():
                if isinstance(v, dict):
                    if any(x in v for x in ["isco_major_group", "isco_minor_group", "isco_unit_group"]):
                        counts["has_isco"] += 1
                    elif "canonical_name" in v or "name" in v:
                        counts["no_isco"] += 1
                    self._count_isco(v, counts)
        return counts

    def _count_synonyms(self, d: dict, counts: List[int] = None) -> List[int]:
        """Count synonyms per entry."""
        if counts is None:
            counts = []
        if isinstance(d, dict):
            syns = d.get("synonyms", [])
            if syns:
                counts.append(len(syns))
            for v in d.values():
                if isinstance(v, dict):
                    self._count_synonyms(v, counts)
        return counts

    def _find_profs_with_skill(self, spm: dict, skill_name: str) -> List[str]:
        """Find professions that have a specific skill."""
        profs = set()
        skill_lower = skill_name.lower()
        for prof, pdata in spm.get("mappings", {}).items():
            for level, ldata in pdata.get("career_levels", {}).items():
                for stype in ["required_skills", "preferred_skills", "nice_to_have_skills"]:
                    for s in ldata.get(stype, []):
                        name = (s.get("skill_name") or "").lower()
                        to_key = (s.get("to_key") or "").lower()
                        if skill_lower in name or skill_lower in to_key:
                            profs.add(prof)
        return list(profs)

    def _print_summary(self):
        """Print audit summary."""
        print("=" * 70)
        print("AUDIT SUMMARY")
        print("=" * 70)

        total = self.result.checks_passed + self.result.checks_failed + self.result.checks_warning
        print(f"\nChecks: {self.result.checks_passed}/{total} passed")
        print(f"Warnings: {self.result.checks_warning}")
        print(f"Errors: {self.result.checks_failed}")

        if self.result.issues:
            print("\nISSUES:")
            for issue in self.result.issues:
                icon = "❌" if issue["severity"] == "error" else "⚠️" if issue["severity"] == "warning" else "ℹ️"
                print(f"  {icon} [{issue['category']}] {issue['message']}")
                if issue.get("fix"):
                    print(f"      Fix: {issue['fix']}")

        grade = "A" if self.result.checks_failed == 0 and self.result.checks_warning <= 2 else \
                "B" if self.result.checks_failed == 0 else \
                "C" if self.result.checks_failed <= 2 else "D"

        print(f"\nOVERALL GRADE: {grade}")
        print()


def main():
    parser = argparse.ArgumentParser(description="Professional ontology audit")
    parser.add_argument(
        "--dir",
        type=Path,
        default=Path(__file__).parent.parent / "ontologies",
        help="Directory containing ontology files"
    )
    parser.add_argument("--fix", action="store_true", help="Show fix suggestions")
    args = parser.parse_args()

    auditor = ProfessionalOntologyAuditor(args.dir)
    result = auditor.run_all_checks()

    # Save report
    report_path = args.dir / "audit_report.json"
    with open(report_path, "w") as f:
        json.dump({
            "generated": datetime.now().isoformat(),
            "checks_passed": result.checks_passed,
            "checks_failed": result.checks_failed,
            "checks_warning": result.checks_warning,
            "issues": result.issues,
            "metrics": result.metrics
        }, f, indent=2)
    print(f"Report saved: {report_path}")

    sys.exit(0 if result.checks_failed == 0 else 1)


if __name__ == "__main__":
    main()
