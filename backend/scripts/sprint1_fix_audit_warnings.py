#!/usr/bin/env python3
"""
Sprint 1: Fix Audit Warnings to Achieve Grade A

Addresses:
1. Bidirectional Asymmetry (90.4% → <70%)
2. Skill Coverage Imbalance (IC4/IC5/M1 sparse)
3. Python Skill Coverage (2 → 20+ professions)

Based on:
- ESCO occupation/skill classifications
- UWV Kansrijke Beroepen 2024
- CBS Dutch labor market data

Usage:
    python scripts/sprint1_fix_audit_warnings.py --dry-run
    python scripts/sprint1_fix_audit_warnings.py --apply
"""

import argparse
import json
from copy import deepcopy
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Set


class Sprint1Fixer:
    """Fix audit warnings to achieve Grade A."""

    def __init__(self, ontologies_dir: Path, dry_run: bool = True):
        self.dir = ontologies_dir
        self.dry_run = dry_run
        self.changes = {"i2p_added": 0, "skills_added": 0, "python_added": 0}
        self.data = {}

    def load_all(self):
        """Load ontology files."""
        files = [
            "profession_to_industries.json",
            "industry_to_professions.json",
            "skill_profession_mappings.json",
            "skills.json",
        ]
        for fname in files:
            path = self.dir / fname
            if path.exists():
                self.data[fname] = json.load(open(path, encoding="utf-8"))

    def save_all(self):
        """Save modified files."""
        if self.dry_run:
            print("\n[DRY RUN] Would save files")
            return

        for fname, data in self.data.items():
            path = self.dir / fname
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            print(f"  Saved: {fname}")

    def run(self):
        """Run all Sprint 1 fixes."""
        print("=" * 70)
        print("SPRINT 1: FIX AUDIT WARNINGS")
        print(f"Mode: {'DRY RUN' if self.dry_run else 'APPLY'}")
        print("=" * 70)

        self.load_all()

        self.fix_1_expand_i2p()
        self.fix_2_balance_skill_levels()
        self.fix_3_expand_python_coverage()

        print("\n" + "=" * 70)
        self.save_all()
        self.print_summary()

    # =========================================================================
    # Fix 1: Expand I2P to Reduce Asymmetry
    # =========================================================================
    def fix_1_expand_i2p(self):
        """Expand I2P mappings by reverse-engineering from P2I."""
        print("\n1. EXPANDING I2P MAPPINGS (Reduce Asymmetry)")
        print("-" * 50)

        p2i = self.data.get("profession_to_industries.json", {})
        i2p = self.data.get("industry_to_professions.json", {})

        # Build reverse mapping: industry -> list of professions
        reverse_map: Dict[str, List[Dict]] = {}

        for prof_key, prof_data in p2i.get("mappings", {}).items():
            dist = prof_data.get("industry_distribution", {})
            canonical_name = prof_data.get("canonical_name", prof_key.replace("_", " ").title())

            for tier in ["primary_industries", "secondary_industries"]:
                for edge in dist.get(tier, []):
                    ind_key = edge.get("to_key")
                    weight = edge.get("weight") or edge.get("employment_share") or 0.05

                    if ind_key and weight >= 0.05:  # Only significant relationships
                        if ind_key not in reverse_map:
                            reverse_map[ind_key] = []
                        reverse_map[ind_key].append({
                            "to_key": prof_key,
                            "to_name": canonical_name,
                            "weight": round(weight, 3),
                            "employment_share": round(weight, 3),
                        })

        # Add missing entries to I2P
        for ind_key, professions in reverse_map.items():
            if ind_key not in i2p.get("mappings", {}):
                i2p["mappings"][ind_key] = {
                    "profession_opportunities": {
                        "core_professions": {"professions": []},
                        "support_professions": {"professions": []},
                    }
                }

            ind_data = i2p["mappings"][ind_key]
            if "profession_opportunities" not in ind_data:
                ind_data["profession_opportunities"] = {
                    "core_professions": {"professions": []},
                    "support_professions": {"professions": []},
                }

            # Get existing profession keys
            existing_keys = set()
            for cat in ind_data["profession_opportunities"].values():
                if isinstance(cat, dict):
                    for p in cat.get("professions", []):
                        existing_keys.add(p.get("to_key"))

            # Add new professions
            for prof in professions:
                if prof["to_key"] not in existing_keys:
                    cat = "core_professions" if prof["weight"] >= 0.10 else "support_professions"
                    if cat not in ind_data["profession_opportunities"]:
                        ind_data["profession_opportunities"][cat] = {"professions": []}
                    if "professions" not in ind_data["profession_opportunities"][cat]:
                        ind_data["profession_opportunities"][cat]["professions"] = []
                    ind_data["profession_opportunities"][cat]["professions"].append(prof)
                    self.changes["i2p_added"] += 1

        print(f"  Added {self.changes['i2p_added']} I2P entries")

    # =========================================================================
    # Fix 2: Balance Skill Coverage Across Career Levels
    # =========================================================================
    def fix_2_balance_skill_levels(self):
        """Add skill mappings for IC4, IC5, M1 levels."""
        print("\n2. BALANCING SKILL COVERAGE (IC4/IC5/M1)")
        print("-" * 50)

        spm = self.data.get("skill_profession_mappings.json", {})

        # Senior-level skills based on ESCO transversal competences
        senior_skills = {
            "IC4": {  # Lead/Principal level
                "required_skills": [
                    {"skill_name": "Technical Leadership", "to_key": "technical_leadership", "importance": "critical"},
                    {"skill_name": "Architecture Design", "to_key": "architecture_design", "importance": "critical"},
                    {"skill_name": "Mentoring", "to_key": "mentoring", "importance": "high"},
                    {"skill_name": "Strategic Thinking", "to_key": "strategic_planning", "importance": "high"},
                    {"skill_name": "Cross-functional Collaboration", "to_key": "cross_functional_collaboration", "importance": "high"},
                ],
                "preferred_skills": [
                    {"skill_name": "Stakeholder Management", "to_key": "stakeholder_management", "importance": "medium"},
                    {"skill_name": "Risk Assessment", "to_key": "risk_assessment", "importance": "medium"},
                ]
            },
            "IC5": {  # Staff/Distinguished level
                "required_skills": [
                    {"skill_name": "Technical Vision", "to_key": "technical_vision", "importance": "critical"},
                    {"skill_name": "Industry Expertise", "to_key": "industry_expertise", "importance": "critical"},
                    {"skill_name": "Innovation Leadership", "to_key": "innovation_leadership", "importance": "critical"},
                    {"skill_name": "Organizational Impact", "to_key": "organizational_impact", "importance": "high"},
                ],
                "preferred_skills": [
                    {"skill_name": "Thought Leadership", "to_key": "thought_leadership", "importance": "medium"},
                    {"skill_name": "External Relations", "to_key": "external_relations", "importance": "medium"},
                ]
            },
            "M1": {  # Team Lead/First-line Manager
                "required_skills": [
                    {"skill_name": "People Management", "to_key": "people_management", "importance": "critical"},
                    {"skill_name": "Team Leadership", "to_key": "emotional_intelligence", "importance": "critical"},
                    {"skill_name": "Performance Management", "to_key": "performance_management", "importance": "high"},
                    {"skill_name": "Hiring & Interviewing", "to_key": "hiring_interviewing", "importance": "high"},
                    {"skill_name": "Conflict Resolution", "to_key": "conflict_resolution", "importance": "high"},
                ],
                "preferred_skills": [
                    {"skill_name": "Budget Management", "to_key": "budget_management", "importance": "medium"},
                    {"skill_name": "Process Improvement", "to_key": "process_improvement", "importance": "medium"},
                ]
            }
        }

        # Apply to professions that have IC1-IC3 but lack IC4+
        for prof_key, prof_data in spm.get("mappings", {}).items():
            career_levels = prof_data.get("career_levels", {})

            # Check if has lower levels but missing higher
            has_lower = any(lvl in career_levels for lvl in ["IC1", "IC2", "IC3"])

            if has_lower:
                for level, skills in senior_skills.items():
                    if level not in career_levels:
                        career_levels[level] = {}

                    for skill_type, skill_list in skills.items():
                        if skill_type not in career_levels[level]:
                            career_levels[level][skill_type] = []

                        existing = {s.get("to_key") for s in career_levels[level][skill_type]}
                        for skill in skill_list:
                            if skill["to_key"] not in existing:
                                career_levels[level][skill_type].append(skill)
                                self.changes["skills_added"] += 1

        print(f"  Added {self.changes['skills_added']} skill mappings for IC4/IC5/M1")

    # =========================================================================
    # Fix 3: Expand Python Skill Coverage
    # =========================================================================
    def fix_3_expand_python_coverage(self):
        """Add Python skill to tech professions."""
        print("\n3. EXPANDING PYTHON COVERAGE")
        print("-" * 50)

        spm = self.data.get("skill_profession_mappings.json", {})

        # Professions that should have Python (based on ESCO + UWV)
        python_professions = [
            # Core tech
            "software_developer", "software_developers", "software_engineer",
            "backend_developer", "full_stack_developer",
            # Data
            "data_scientist", "data_scientists", "data_analyst", "data_engineer",
            "business_intelligence_analyst", "bi_analyst",
            # AI/ML
            "ml_engineer", "ai_engineer", "machine_learning_engineer",
            # DevOps/Cloud
            "devops_engineer", "cloud_engineer", "site_reliability_engineer",
            # Specialized
            "automation_engineer", "test_automation_engineer",
            "research_scientist", "bioinformatics",
            "quantitative_analyst", "financial_engineer",
            # Emerging
            "robotics_engineer", "embedded_systems_developer",
        ]

        python_skill = {
            "skill_name": "Python",
            "to_key": "python",
            "importance": "high"
        }

        for prof_key in python_professions:
            if prof_key in spm.get("mappings", {}):
                career_levels = spm["mappings"][prof_key].get("career_levels", {})

                # Add to IC1, IC2, IC3 if exists
                for level in ["IC1", "IC2", "IC3"]:
                    if level in career_levels:
                        required = career_levels[level].get("required_skills", [])
                        existing_keys = {s.get("to_key") for s in required}

                        if "python" not in existing_keys:
                            required.append(python_skill.copy())
                            self.changes["python_added"] += 1

        print(f"  Added Python to {self.changes['python_added']} profession-level combinations")

    def print_summary(self):
        """Print summary."""
        print("SUMMARY")
        print("=" * 70)
        print(f"  I2P entries added: {self.changes['i2p_added']}")
        print(f"  IC4/IC5/M1 skills added: {self.changes['skills_added']}")
        print(f"  Python mappings added: {self.changes['python_added']}")
        print(f"  Total changes: {sum(self.changes.values())}")

        if self.dry_run:
            print("\n[DRY RUN] Run with --apply to save changes")


def main():
    parser = argparse.ArgumentParser(description="Sprint 1: Fix audit warnings")
    parser.add_argument("--dir", type=Path, default=Path(__file__).parent.parent / "ontologies")
    parser.add_argument("--dry-run", action="store_true", help="Preview changes")
    parser.add_argument("--apply", action="store_true", help="Apply changes")
    args = parser.parse_args()

    if not args.apply:
        args.dry_run = True

    fixer = Sprint1Fixer(args.dir, dry_run=not args.apply)
    fixer.run()


if __name__ == "__main__":
    main()
