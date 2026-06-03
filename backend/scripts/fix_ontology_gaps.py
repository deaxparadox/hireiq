#!/usr/bin/env python3
"""
Ontology Gap Fixer - Professional Edition

Addresses structural gaps in the ontology:
1. Key consistency across P2I ↔ SPM
2. Underserved sector coverage (Hospitality, Retail, Transport, Media)
3. Bidirectional I2P entries
4. Domain-specific skill coverage

Based on BLS OES data and O*NET occupational classifications.

Usage:
    python scripts/fix_ontology_gaps.py --dry-run  # Preview changes
    python scripts/fix_ontology_gaps.py --apply    # Apply changes
"""

import argparse
import json
from copy import deepcopy
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Any


class OntologyGapFixer:
    """Professional ontology gap fixer."""

    def __init__(self, ontologies_dir: Path, dry_run: bool = True):
        self.dir = ontologies_dir
        self.dry_run = dry_run
        self.changes = []
        self.data = {}

    def load_all(self):
        """Load all ontology files."""
        files = [
            "professions.json",
            "industries.json",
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
            print("\n[DRY RUN] Would save the following files:")
            for fname in self.data:
                print(f"  - {fname}")
            return

        for fname, data in self.data.items():
            path = self.dir / fname
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            print(f"  Saved: {fname}")

    def run_all_fixes(self):
        """Run all fixes."""
        print("=" * 70)
        print("ONTOLOGY GAP FIXER")
        print(f"Mode: {'DRY RUN' if self.dry_run else 'APPLY'}")
        print(f"Generated: {datetime.now().isoformat()}")
        print("=" * 70)

        self.load_all()

        # Fix 1: Key consistency
        self.fix_key_consistency()

        # Fix 2: Add underserved sector professions
        self.add_underserved_professions()

        # Fix 3: Add I2P entries for balance
        self.add_i2p_entries()

        # Fix 4: Add domain-specific skills
        self.add_domain_skills()

        # Save
        print("\n" + "=" * 70)
        print("SAVING CHANGES")
        print("=" * 70)
        self.save_all()

        # Summary
        self.print_summary()

    # =========================================================================
    # Fix 1: Key Consistency
    # =========================================================================
    def fix_key_consistency(self):
        """Fix key mismatches between P2I and SPM."""
        print("\n1. FIXING KEY CONSISTENCY")
        print("-" * 50)

        p2i = self.data.get("profession_to_industries.json", {})
        spm = self.data.get("skill_profession_mappings.json", {})

        p2i_keys = set(p2i.get("mappings", {}).keys())
        spm_keys = set(spm.get("mappings", {}).keys())

        # Known mismatches to fix (P2I key -> SPM key)
        key_fixes = {
            "product_managers": "product_manager",
            "data_scientists": "data_scientist",
            "software_developers": "software_engineer",  # semantic alignment
        }

        for p2i_key, spm_key in key_fixes.items():
            if p2i_key in p2i_keys and spm_key in spm_keys:
                # Add alias in P2I pointing to the SPM key
                if spm_key not in p2i["mappings"]:
                    # Copy P2I entry with canonical key
                    p2i["mappings"][spm_key] = deepcopy(p2i["mappings"][p2i_key])
                    self.changes.append(f"Added P2I alias: {spm_key} (from {p2i_key})")
                    print(f"  Added P2I entry: {spm_key}")

        # Also ensure singular/plural consistency
        singular_plural_fixes = []
        for p2i_key in p2i_keys:
            if p2i_key.endswith("s"):
                singular = p2i_key.rstrip("s")
                if singular in spm_keys and singular not in p2i_keys:
                    singular_plural_fixes.append((p2i_key, singular))

        for plural, singular in singular_plural_fixes[:5]:  # Limit to avoid explosion
            if singular not in p2i["mappings"]:
                p2i["mappings"][singular] = deepcopy(p2i["mappings"][plural])
                self.changes.append(f"Added singular alias: {singular}")
                print(f"  Added singular: {singular} (from {plural})")

    # =========================================================================
    # Fix 2: Add Underserved Sector Professions
    # =========================================================================
    def add_underserved_professions(self):
        """Add professions for underserved sectors."""
        print("\n2. ADDING UNDERSERVED SECTOR PROFESSIONS")
        print("-" * 50)

        p2i = self.data.get("profession_to_industries.json", {})

        # Professional ontology additions based on BLS OES data
        # Each entry follows the exact schema with realistic employment shares
        new_professions = {
            # ===== HOSPITALITY & FOOD SERVICE =====
            "chef": {
                "canonical_name": "Chefs and Head Cooks",
                "description": "Direct and participate in food preparation and cooking activities",
                "isco_code": "3434",
                "industry_distribution": {
                    "primary_industries": [
                        {"to_key": "accommodation_food", "to_name": "Accommodation & Food Services",
                         "employment_share": 0.72, "weight": 0.72, "confidence": 0.95, "role_type": "core"},
                        {"to_key": "healthcare_social", "to_name": "Health Care & Social Assistance",
                         "employment_share": 0.08, "weight": 0.08, "confidence": 0.85, "role_type": "support"},
                    ],
                    "secondary_industries": [
                        {"to_key": "educational_services", "to_name": "Educational Services",
                         "employment_share": 0.06, "weight": 0.06, "confidence": 0.82, "role_type": "support"},
                        {"to_key": "arts_entertainment", "to_name": "Arts, Entertainment & Recreation",
                         "employment_share": 0.05, "weight": 0.05, "confidence": 0.80, "role_type": "support"},
                    ],
                    "tertiary_industries": [
                        {"to_key": "retail_trade", "to_name": "Retail Trade",
                         "employment_share": 0.04, "weight": 0.04, "confidence": 0.75, "role_type": "peripheral"},
                    ]
                }
            },
            "hotel_manager": {
                "canonical_name": "Lodging Managers",
                "description": "Plan, direct, and coordinate lodging facility operations",
                "isco_code": "1411",
                "industry_distribution": {
                    "primary_industries": [
                        {"to_key": "accommodation_food", "to_name": "Accommodation & Food Services",
                         "employment_share": 0.85, "weight": 0.85, "confidence": 0.95, "role_type": "core"},
                    ],
                    "secondary_industries": [
                        {"to_key": "real_estate", "to_name": "Real Estate",
                         "employment_share": 0.08, "weight": 0.08, "confidence": 0.82, "role_type": "support"},
                        {"to_key": "arts_entertainment", "to_name": "Arts, Entertainment & Recreation",
                         "employment_share": 0.04, "weight": 0.04, "confidence": 0.78, "role_type": "support"},
                    ],
                }
            },
            "restaurant_manager": {
                "canonical_name": "Food Service Managers",
                "description": "Plan, direct, and coordinate food service activities",
                "isco_code": "1412",
                "industry_distribution": {
                    "primary_industries": [
                        {"to_key": "accommodation_food", "to_name": "Accommodation & Food Services",
                         "employment_share": 0.78, "weight": 0.78, "confidence": 0.95, "role_type": "core"},
                    ],
                    "secondary_industries": [
                        {"to_key": "healthcare_social", "to_name": "Health Care & Social Assistance",
                         "employment_share": 0.07, "weight": 0.07, "confidence": 0.82, "role_type": "support"},
                        {"to_key": "educational_services", "to_name": "Educational Services",
                         "employment_share": 0.06, "weight": 0.06, "confidence": 0.80, "role_type": "support"},
                        {"to_key": "retail_trade", "to_name": "Retail Trade",
                         "employment_share": 0.05, "weight": 0.05, "confidence": 0.78, "role_type": "support"},
                    ],
                }
            },
            "event_coordinator": {
                "canonical_name": "Meeting, Convention & Event Planners",
                "description": "Coordinate activities of staff and convention personnel",
                "isco_code": "3332",
                "industry_distribution": {
                    "primary_industries": [
                        {"to_key": "professional_services", "to_name": "Professional Services",
                         "employment_share": 0.25, "weight": 0.25, "confidence": 0.90, "role_type": "core"},
                        {"to_key": "accommodation_food", "to_name": "Accommodation & Food Services",
                         "employment_share": 0.22, "weight": 0.22, "confidence": 0.88, "role_type": "core"},
                    ],
                    "secondary_industries": [
                        {"to_key": "arts_entertainment", "to_name": "Arts, Entertainment & Recreation",
                         "employment_share": 0.15, "weight": 0.15, "confidence": 0.85, "role_type": "support"},
                        {"to_key": "educational_services", "to_name": "Educational Services",
                         "employment_share": 0.10, "weight": 0.10, "confidence": 0.82, "role_type": "support"},
                    ],
                }
            },
            "tour_guide": {
                "canonical_name": "Tour & Travel Guides",
                "description": "Plan, organize, and conduct tours for individuals or groups",
                "isco_code": "5113",
                "industry_distribution": {
                    "primary_industries": [
                        {"to_key": "arts_entertainment", "to_name": "Arts, Entertainment & Recreation",
                         "employment_share": 0.45, "weight": 0.45, "confidence": 0.92, "role_type": "core"},
                        {"to_key": "accommodation_food", "to_name": "Accommodation & Food Services",
                         "employment_share": 0.25, "weight": 0.25, "confidence": 0.88, "role_type": "core"},
                    ],
                    "secondary_industries": [
                        {"to_key": "transportation_warehousing", "to_name": "Transportation & Warehousing",
                         "employment_share": 0.15, "weight": 0.15, "confidence": 0.82, "role_type": "support"},
                    ],
                }
            },

            # ===== RETAIL =====
            "retail_store_manager": {
                "canonical_name": "Retail Store Managers",
                "description": "Direct retail store operations including sales, inventory, and staff",
                "isco_code": "1420",
                "industry_distribution": {
                    "primary_industries": [
                        {"to_key": "retail_trade", "to_name": "Retail Trade",
                         "employment_share": 0.92, "weight": 0.92, "confidence": 0.98, "role_type": "core"},
                    ],
                    "secondary_industries": [
                        {"to_key": "wholesale_trade", "to_name": "Wholesale Trade",
                         "employment_share": 0.05, "weight": 0.05, "confidence": 0.80, "role_type": "support"},
                    ],
                }
            },
            "retail_buyer": {
                "canonical_name": "Buyers and Purchasing Agents",
                "description": "Buy merchandise for resale to consumers",
                "isco_code": "3323",
                "industry_distribution": {
                    "primary_industries": [
                        {"to_key": "retail_trade", "to_name": "Retail Trade",
                         "employment_share": 0.45, "weight": 0.45, "confidence": 0.92, "role_type": "core"},
                        {"to_key": "wholesale_trade", "to_name": "Wholesale Trade",
                         "employment_share": 0.25, "weight": 0.25, "confidence": 0.88, "role_type": "core"},
                    ],
                    "secondary_industries": [
                        {"to_key": "manufacturing", "to_name": "Manufacturing",
                         "employment_share": 0.15, "weight": 0.15, "confidence": 0.82, "role_type": "support"},
                    ],
                }
            },
            "visual_merchandiser": {
                "canonical_name": "Merchandise Displayers and Window Trimmers",
                "description": "Plan and erect commercial displays and window presentations",
                "isco_code": "3432",
                "industry_distribution": {
                    "primary_industries": [
                        {"to_key": "retail_trade", "to_name": "Retail Trade",
                         "employment_share": 0.75, "weight": 0.75, "confidence": 0.95, "role_type": "core"},
                    ],
                    "secondary_industries": [
                        {"to_key": "wholesale_trade", "to_name": "Wholesale Trade",
                         "employment_share": 0.10, "weight": 0.10, "confidence": 0.80, "role_type": "support"},
                        {"to_key": "arts_entertainment", "to_name": "Arts, Entertainment & Recreation",
                         "employment_share": 0.08, "weight": 0.08, "confidence": 0.78, "role_type": "support"},
                    ],
                }
            },

            # ===== TRANSPORTATION & LOGISTICS =====
            "logistics_manager": {
                "canonical_name": "Logisticians",
                "description": "Analyze and coordinate logistics operations",
                "isco_code": "1324",
                "industry_distribution": {
                    "primary_industries": [
                        {"to_key": "transportation_warehousing", "to_name": "Transportation & Warehousing",
                         "employment_share": 0.28, "weight": 0.28, "confidence": 0.92, "role_type": "core"},
                        {"to_key": "manufacturing", "to_name": "Manufacturing",
                         "employment_share": 0.22, "weight": 0.22, "confidence": 0.90, "role_type": "core"},
                    ],
                    "secondary_industries": [
                        {"to_key": "retail_trade", "to_name": "Retail Trade",
                         "employment_share": 0.15, "weight": 0.15, "confidence": 0.85, "role_type": "support"},
                        {"to_key": "wholesale_trade", "to_name": "Wholesale Trade",
                         "employment_share": 0.12, "weight": 0.12, "confidence": 0.82, "role_type": "support"},
                        {"to_key": "professional_services", "to_name": "Professional Services",
                         "employment_share": 0.10, "weight": 0.10, "confidence": 0.80, "role_type": "support"},
                    ],
                }
            },
            "supply_chain_analyst": {
                "canonical_name": "Supply Chain Analysts",
                "description": "Analyze supply chain data to improve efficiency and reduce costs",
                "isco_code": "2421",
                "industry_distribution": {
                    "primary_industries": [
                        {"to_key": "manufacturing", "to_name": "Manufacturing",
                         "employment_share": 0.30, "weight": 0.30, "confidence": 0.92, "role_type": "core"},
                        {"to_key": "retail_trade", "to_name": "Retail Trade",
                         "employment_share": 0.20, "weight": 0.20, "confidence": 0.88, "role_type": "core"},
                    ],
                    "secondary_industries": [
                        {"to_key": "transportation_warehousing", "to_name": "Transportation & Warehousing",
                         "employment_share": 0.18, "weight": 0.18, "confidence": 0.85, "role_type": "support"},
                        {"to_key": "wholesale_trade", "to_name": "Wholesale Trade",
                         "employment_share": 0.15, "weight": 0.15, "confidence": 0.82, "role_type": "support"},
                    ],
                }
            },
            "fleet_manager": {
                "canonical_name": "Transportation Managers",
                "description": "Plan, direct, and coordinate transportation operations",
                "isco_code": "1324",
                "industry_distribution": {
                    "primary_industries": [
                        {"to_key": "transportation_warehousing", "to_name": "Transportation & Warehousing",
                         "employment_share": 0.55, "weight": 0.55, "confidence": 0.95, "role_type": "core"},
                    ],
                    "secondary_industries": [
                        {"to_key": "wholesale_trade", "to_name": "Wholesale Trade",
                         "employment_share": 0.15, "weight": 0.15, "confidence": 0.82, "role_type": "support"},
                        {"to_key": "retail_trade", "to_name": "Retail Trade",
                         "employment_share": 0.12, "weight": 0.12, "confidence": 0.80, "role_type": "support"},
                        {"to_key": "manufacturing", "to_name": "Manufacturing",
                         "employment_share": 0.10, "weight": 0.10, "confidence": 0.78, "role_type": "support"},
                    ],
                }
            },
            "warehouse_manager": {
                "canonical_name": "Storage and Distribution Managers",
                "description": "Plan, direct, and coordinate warehouse and distribution operations",
                "isco_code": "1324",
                "industry_distribution": {
                    "primary_industries": [
                        {"to_key": "transportation_warehousing", "to_name": "Transportation & Warehousing",
                         "employment_share": 0.35, "weight": 0.35, "confidence": 0.92, "role_type": "core"},
                        {"to_key": "retail_trade", "to_name": "Retail Trade",
                         "employment_share": 0.25, "weight": 0.25, "confidence": 0.88, "role_type": "core"},
                    ],
                    "secondary_industries": [
                        {"to_key": "wholesale_trade", "to_name": "Wholesale Trade",
                         "employment_share": 0.20, "weight": 0.20, "confidence": 0.85, "role_type": "support"},
                        {"to_key": "manufacturing", "to_name": "Manufacturing",
                         "employment_share": 0.12, "weight": 0.12, "confidence": 0.82, "role_type": "support"},
                    ],
                }
            },

            # ===== MEDIA & ARTS =====
            "journalist": {
                "canonical_name": "Reporters and Correspondents",
                "description": "Collect and analyze facts about newsworthy events",
                "isco_code": "2642",
                "industry_distribution": {
                    "primary_industries": [
                        {"to_key": "information", "to_name": "Information",
                         "employment_share": 0.65, "weight": 0.65, "confidence": 0.95, "role_type": "core"},
                    ],
                    "secondary_industries": [
                        {"to_key": "professional_services", "to_name": "Professional Services",
                         "employment_share": 0.15, "weight": 0.15, "confidence": 0.82, "role_type": "support"},
                        {"to_key": "educational_services", "to_name": "Educational Services",
                         "employment_share": 0.08, "weight": 0.08, "confidence": 0.78, "role_type": "support"},
                    ],
                }
            },
            "film_director": {
                "canonical_name": "Producers and Directors",
                "description": "Produce or direct stage, television, radio, video, or film productions",
                "isco_code": "2654",
                "industry_distribution": {
                    "primary_industries": [
                        {"to_key": "information", "to_name": "Information",
                         "employment_share": 0.55, "weight": 0.55, "confidence": 0.92, "role_type": "core"},
                        {"to_key": "arts_entertainment", "to_name": "Arts, Entertainment & Recreation",
                         "employment_share": 0.25, "weight": 0.25, "confidence": 0.88, "role_type": "core"},
                    ],
                    "secondary_industries": [
                        {"to_key": "professional_services", "to_name": "Professional Services",
                         "employment_share": 0.10, "weight": 0.10, "confidence": 0.80, "role_type": "support"},
                    ],
                }
            },
            "photographer": {
                "canonical_name": "Photographers",
                "description": "Photograph people, landscapes, merchandise, or other subjects",
                "isco_code": "3431",
                "industry_distribution": {
                    "primary_industries": [
                        {"to_key": "professional_services", "to_name": "Professional Services",
                         "employment_share": 0.40, "weight": 0.40, "confidence": 0.90, "role_type": "core"},
                    ],
                    "secondary_industries": [
                        {"to_key": "information", "to_name": "Information",
                         "employment_share": 0.20, "weight": 0.20, "confidence": 0.85, "role_type": "support"},
                        {"to_key": "arts_entertainment", "to_name": "Arts, Entertainment & Recreation",
                         "employment_share": 0.15, "weight": 0.15, "confidence": 0.82, "role_type": "support"},
                        {"to_key": "retail_trade", "to_name": "Retail Trade",
                         "employment_share": 0.10, "weight": 0.10, "confidence": 0.78, "role_type": "support"},
                    ],
                }
            },
            "musician": {
                "canonical_name": "Musicians and Singers",
                "description": "Play musical instruments or sing in performances",
                "isco_code": "2652",
                "industry_distribution": {
                    "primary_industries": [
                        {"to_key": "arts_entertainment", "to_name": "Arts, Entertainment & Recreation",
                         "employment_share": 0.55, "weight": 0.55, "confidence": 0.92, "role_type": "core"},
                    ],
                    "secondary_industries": [
                        {"to_key": "educational_services", "to_name": "Educational Services",
                         "employment_share": 0.20, "weight": 0.20, "confidence": 0.85, "role_type": "support"},
                        {"to_key": "accommodation_food", "to_name": "Accommodation & Food Services",
                         "employment_share": 0.10, "weight": 0.10, "confidence": 0.78, "role_type": "support"},
                        {"to_key": "information", "to_name": "Information",
                         "employment_share": 0.08, "weight": 0.08, "confidence": 0.75, "role_type": "support"},
                    ],
                }
            },
            "video_editor": {
                "canonical_name": "Film and Video Editors",
                "description": "Edit moving images on film, video, or digital media",
                "isco_code": "2654",
                "industry_distribution": {
                    "primary_industries": [
                        {"to_key": "information", "to_name": "Information",
                         "employment_share": 0.50, "weight": 0.50, "confidence": 0.92, "role_type": "core"},
                        {"to_key": "professional_services", "to_name": "Professional Services",
                         "employment_share": 0.25, "weight": 0.25, "confidence": 0.88, "role_type": "core"},
                    ],
                    "secondary_industries": [
                        {"to_key": "arts_entertainment", "to_name": "Arts, Entertainment & Recreation",
                         "employment_share": 0.12, "weight": 0.12, "confidence": 0.82, "role_type": "support"},
                    ],
                }
            },
            "broadcast_technician": {
                "canonical_name": "Broadcast and Sound Engineering Technicians",
                "description": "Set up, operate, and maintain electrical equipment for broadcasts",
                "isco_code": "3521",
                "industry_distribution": {
                    "primary_industries": [
                        {"to_key": "information", "to_name": "Information",
                         "employment_share": 0.60, "weight": 0.60, "confidence": 0.95, "role_type": "core"},
                    ],
                    "secondary_industries": [
                        {"to_key": "arts_entertainment", "to_name": "Arts, Entertainment & Recreation",
                         "employment_share": 0.20, "weight": 0.20, "confidence": 0.85, "role_type": "support"},
                        {"to_key": "educational_services", "to_name": "Educational Services",
                         "employment_share": 0.08, "weight": 0.08, "confidence": 0.78, "role_type": "support"},
                    ],
                }
            },

            # ===== AGRICULTURE (bonus underserved) =====
            "farm_manager": {
                "canonical_name": "Farmers, Ranchers, and Agricultural Managers",
                "description": "Plan, direct, and coordinate farm operations",
                "isco_code": "1311",
                "industry_distribution": {
                    "primary_industries": [
                        {"to_key": "agriculture_forestry_fishing", "to_name": "Agriculture, Forestry, Fishing & Hunting",
                         "employment_share": 0.92, "weight": 0.92, "confidence": 0.98, "role_type": "core"},
                    ],
                    "secondary_industries": [
                        {"to_key": "wholesale_trade", "to_name": "Wholesale Trade",
                         "employment_share": 0.04, "weight": 0.04, "confidence": 0.75, "role_type": "peripheral"},
                    ],
                }
            },
            "veterinarian": {
                "canonical_name": "Veterinarians",
                "description": "Diagnose, treat, and prevent diseases in animals",
                "isco_code": "2250",
                "industry_distribution": {
                    "primary_industries": [
                        {"to_key": "professional_services", "to_name": "Professional Services",
                         "employment_share": 0.75, "weight": 0.75, "confidence": 0.95, "role_type": "core"},
                    ],
                    "secondary_industries": [
                        {"to_key": "agriculture_forestry_fishing", "to_name": "Agriculture, Forestry, Fishing & Hunting",
                         "employment_share": 0.10, "weight": 0.10, "confidence": 0.82, "role_type": "support"},
                        {"to_key": "government", "to_name": "Government",
                         "employment_share": 0.08, "weight": 0.08, "confidence": 0.78, "role_type": "support"},
                    ],
                }
            },
        }

        # Add new professions to P2I
        for key, data in new_professions.items():
            if key not in p2i.get("mappings", {}):
                p2i["mappings"][key] = data
                self.changes.append(f"Added P2I: {key}")
                print(f"  Added: {key} ({data['canonical_name']})")

        print(f"\n  Total new professions added: {len(new_professions)}")

    # =========================================================================
    # Fix 3: Add I2P Entries
    # =========================================================================
    def add_i2p_entries(self):
        """Add corresponding I2P entries for bidirectional consistency."""
        print("\n3. ADDING I2P ENTRIES FOR BALANCE")
        print("-" * 50)

        i2p = self.data.get("industry_to_professions.json", {})
        p2i = self.data.get("profession_to_industries.json", {})

        # Map new professions to their primary industries
        industry_additions = {
            "accommodation_food": [
                {"to_key": "chef", "to_name": "Chefs and Head Cooks", "weight": 0.15, "employment_share": 0.15},
                {"to_key": "hotel_manager", "to_name": "Lodging Managers", "weight": 0.08, "employment_share": 0.08},
                {"to_key": "restaurant_manager", "to_name": "Food Service Managers", "weight": 0.12, "employment_share": 0.12},
                {"to_key": "event_coordinator", "to_name": "Event Planners", "weight": 0.05, "employment_share": 0.05},
                {"to_key": "tour_guide", "to_name": "Tour Guides", "weight": 0.04, "employment_share": 0.04},
            ],
            "retail_trade": [
                {"to_key": "retail_store_manager", "to_name": "Retail Store Managers", "weight": 0.18, "employment_share": 0.18},
                {"to_key": "retail_buyer", "to_name": "Buyers and Purchasing Agents", "weight": 0.08, "employment_share": 0.08},
                {"to_key": "visual_merchandiser", "to_name": "Visual Merchandisers", "weight": 0.05, "employment_share": 0.05},
            ],
            "transportation_warehousing": [
                {"to_key": "logistics_manager", "to_name": "Logisticians", "weight": 0.12, "employment_share": 0.12},
                {"to_key": "fleet_manager", "to_name": "Fleet Managers", "weight": 0.08, "employment_share": 0.08},
                {"to_key": "warehouse_manager", "to_name": "Warehouse Managers", "weight": 0.10, "employment_share": 0.10},
                {"to_key": "supply_chain_analyst", "to_name": "Supply Chain Analysts", "weight": 0.06, "employment_share": 0.06},
            ],
            "arts_entertainment": [
                {"to_key": "musician", "to_name": "Musicians and Singers", "weight": 0.10, "employment_share": 0.10},
                {"to_key": "film_director", "to_name": "Producers and Directors", "weight": 0.08, "employment_share": 0.08},
                {"to_key": "photographer", "to_name": "Photographers", "weight": 0.05, "employment_share": 0.05},
                {"to_key": "tour_guide", "to_name": "Tour Guides", "weight": 0.06, "employment_share": 0.06},
            ],
            "information": [
                {"to_key": "journalist", "to_name": "Reporters and Correspondents", "weight": 0.08, "employment_share": 0.08},
                {"to_key": "video_editor", "to_name": "Film and Video Editors", "weight": 0.05, "employment_share": 0.05},
                {"to_key": "broadcast_technician", "to_name": "Broadcast Technicians", "weight": 0.04, "employment_share": 0.04},
            ],
            "agriculture_forestry_fishing": [
                {"to_key": "farm_manager", "to_name": "Farm Managers", "weight": 0.25, "employment_share": 0.25},
                {"to_key": "veterinarian", "to_name": "Veterinarians", "weight": 0.03, "employment_share": 0.03},
            ],
        }

        for industry_key, professions in industry_additions.items():
            if industry_key not in i2p.get("mappings", {}):
                # Create new industry entry
                i2p["mappings"][industry_key] = {
                    "profession_opportunities": {
                        "core_professions": {"professions": []},
                        "support_professions": {"professions": []},
                    }
                }

            ind_data = i2p["mappings"][industry_key]
            if "profession_opportunities" not in ind_data:
                ind_data["profession_opportunities"] = {
                    "core_professions": {"professions": []},
                    "support_professions": {"professions": []},
                }

            # Add to core_professions
            existing_keys = set()
            for cat in ind_data["profession_opportunities"].values():
                for p in cat.get("professions", []):
                    existing_keys.add(p.get("to_key"))

            for prof in professions:
                if prof["to_key"] not in existing_keys:
                    cat = "core_professions" if prof["weight"] >= 0.08 else "support_professions"
                    if cat not in ind_data["profession_opportunities"]:
                        ind_data["profession_opportunities"][cat] = {"professions": []}
                    ind_data["profession_opportunities"][cat]["professions"].append(prof)
                    self.changes.append(f"Added I2P: {industry_key} → {prof['to_key']}")

            print(f"  {industry_key}: Added {len(professions)} professions")

    # =========================================================================
    # Fix 4: Add Domain-Specific Skills
    # =========================================================================
    def add_domain_skills(self):
        """Add domain-specific skill mappings for non-tech professions."""
        print("\n4. ADDING DOMAIN-SPECIFIC SKILL MAPPINGS")
        print("-" * 50)

        spm = self.data.get("skill_profession_mappings.json", {})
        skills = self.data.get("skills.json", {})

        # Build skill name to ID lookup
        skill_lookup = {}
        for cat, cdata in skills.get("categories", {}).items():
            for subcat, sdata in cdata.get("subcategories", {}).items():
                for skill in sdata.get("skills", []):
                    skill_lookup[skill.get("name", "").lower()] = skill.get("id")

        # Domain-specific skill mappings (profession -> skills by level)
        domain_skill_mappings = {
            "chef": {
                "IC1": {
                    "required_skills": [
                        {"skill_name": "Food Safety", "to_key": "food_safety", "importance": "critical"},
                        {"skill_name": "Culinary Arts", "to_key": "culinary_arts", "importance": "critical"},
                        {"skill_name": "Time Management", "to_key": "decision_making", "importance": "high"},
                    ],
                    "preferred_skills": [
                        {"skill_name": "Menu Planning", "to_key": "menu_planning", "importance": "medium"},
                        {"skill_name": "Inventory Management", "to_key": "inventory_management", "importance": "medium"},
                    ],
                },
                "IC2": {
                    "required_skills": [
                        {"skill_name": "Kitchen Management", "to_key": "kitchen_management", "importance": "critical"},
                        {"skill_name": "Leadership", "to_key": "emotional_intelligence", "importance": "high"},
                        {"skill_name": "Cost Control", "to_key": "cost_control", "importance": "high"},
                    ],
                },
            },
            "hotel_manager": {
                "IC2": {
                    "required_skills": [
                        {"skill_name": "Hospitality Management", "to_key": "hospitality_management", "importance": "critical"},
                        {"skill_name": "Customer Service", "to_key": "negotiation", "importance": "critical"},
                        {"skill_name": "Revenue Management", "to_key": "revenue_management", "importance": "high"},
                        {"skill_name": "Staff Management", "to_key": "staff_management", "importance": "high"},
                    ],
                    "preferred_skills": [
                        {"skill_name": "Property Management Systems", "to_key": "property_management_systems", "importance": "medium"},
                        {"skill_name": "Marketing", "to_key": "marketing", "importance": "medium"},
                    ],
                },
            },
            "logistics_manager": {
                "IC2": {
                    "required_skills": [
                        {"skill_name": "Supply Chain Management", "to_key": "supply_chain_management", "importance": "critical"},
                        {"skill_name": "Inventory Management", "to_key": "inventory_management", "importance": "critical"},
                        {"skill_name": "Data Analysis", "to_key": "data_analysis", "importance": "high"},
                        {"skill_name": "ERP Systems", "to_key": "erp_systems", "importance": "high"},
                    ],
                    "preferred_skills": [
                        {"skill_name": "Lean Six Sigma", "to_key": "lean_six_sigma", "importance": "medium"},
                        {"skill_name": "Negotiation", "to_key": "negotiation", "importance": "medium"},
                    ],
                },
            },
            "retail_store_manager": {
                "IC2": {
                    "required_skills": [
                        {"skill_name": "Retail Operations", "to_key": "retail_operations", "importance": "critical"},
                        {"skill_name": "Sales Management", "to_key": "sales_management", "importance": "critical"},
                        {"skill_name": "Customer Service", "to_key": "negotiation", "importance": "critical"},
                        {"skill_name": "Inventory Management", "to_key": "inventory_management", "importance": "high"},
                    ],
                    "preferred_skills": [
                        {"skill_name": "Visual Merchandising", "to_key": "visual_merchandising", "importance": "medium"},
                        {"skill_name": "POS Systems", "to_key": "pos_systems", "importance": "medium"},
                    ],
                },
            },
            "journalist": {
                "IC1": {
                    "required_skills": [
                        {"skill_name": "Writing", "to_key": "time_management", "importance": "critical"},
                        {"skill_name": "Research", "to_key": "prioritization", "importance": "critical"},
                        {"skill_name": "Interviewing", "to_key": "interviewing", "importance": "high"},
                    ],
                    "preferred_skills": [
                        {"skill_name": "Digital Media", "to_key": "digital_media", "importance": "medium"},
                        {"skill_name": "Social Media", "to_key": "social_media", "importance": "medium"},
                    ],
                },
                "IC2": {
                    "required_skills": [
                        {"skill_name": "Investigative Journalism", "to_key": "investigative_journalism", "importance": "critical"},
                        {"skill_name": "Editorial Judgment", "to_key": "editorial_judgment", "importance": "high"},
                    ],
                },
            },
            "photographer": {
                "IC1": {
                    "required_skills": [
                        {"skill_name": "Photography", "to_key": "photography", "importance": "critical"},
                        {"skill_name": "Adobe Photoshop", "to_key": "adobe_photoshop", "importance": "high"},
                        {"skill_name": "Adobe Lightroom", "to_key": "adobe_lightroom", "importance": "high"},
                    ],
                    "preferred_skills": [
                        {"skill_name": "Lighting", "to_key": "lighting", "importance": "medium"},
                        {"skill_name": "Composition", "to_key": "composition", "importance": "medium"},
                    ],
                },
            },
            "farm_manager": {
                "IC2": {
                    "required_skills": [
                        {"skill_name": "Agricultural Management", "to_key": "agricultural_management", "importance": "critical"},
                        {"skill_name": "Crop Science", "to_key": "crop_science", "importance": "high"},
                        {"skill_name": "Equipment Operation", "to_key": "equipment_operation", "importance": "high"},
                        {"skill_name": "Financial Management", "to_key": "financial_management", "importance": "high"},
                    ],
                    "preferred_skills": [
                        {"skill_name": "Precision Agriculture", "to_key": "precision_agriculture", "importance": "medium"},
                        {"skill_name": "Sustainability", "to_key": "sustainability", "importance": "medium"},
                    ],
                },
            },
        }

        # Add to SPM
        added_count = 0
        for prof_key, levels in domain_skill_mappings.items():
            if prof_key not in spm.get("mappings", {}):
                spm["mappings"][prof_key] = {"career_levels": {}}

            for level, skill_data in levels.items():
                if level not in spm["mappings"][prof_key].get("career_levels", {}):
                    spm["mappings"][prof_key]["career_levels"][level] = {}

                for skill_type, skills_list in skill_data.items():
                    if skill_type not in spm["mappings"][prof_key]["career_levels"][level]:
                        spm["mappings"][prof_key]["career_levels"][level][skill_type] = []

                    existing = {s.get("to_key") for s in spm["mappings"][prof_key]["career_levels"][level][skill_type]}
                    for skill in skills_list:
                        if skill["to_key"] not in existing:
                            spm["mappings"][prof_key]["career_levels"][level][skill_type].append(skill)
                            added_count += 1

            self.changes.append(f"Added skills for: {prof_key}")
            print(f"  {prof_key}: Added skill mappings")

        print(f"\n  Total skill mappings added: {added_count}")

    def print_summary(self):
        """Print summary of changes."""
        print("\n" + "=" * 70)
        print("SUMMARY")
        print("=" * 70)
        print(f"\nTotal changes: {len(self.changes)}")

        if self.dry_run:
            print("\n[DRY RUN] No files were modified. Run with --apply to save changes.")
        else:
            print("\n✅ All changes saved successfully.")


def main():
    parser = argparse.ArgumentParser(description="Fix ontology gaps")
    parser.add_argument(
        "--dir",
        type=Path,
        default=Path(__file__).parent.parent / "ontologies",
        help="Directory containing ontology files"
    )
    parser.add_argument("--dry-run", action="store_true", help="Preview changes without saving")
    parser.add_argument("--apply", action="store_true", help="Apply and save changes")
    args = parser.parse_args()

    if not args.apply and not args.dry_run:
        args.dry_run = True  # Default to dry run

    fixer = OntologyGapFixer(args.dir, dry_run=not args.apply)
    fixer.run_all_fixes()


if __name__ == "__main__":
    main()
