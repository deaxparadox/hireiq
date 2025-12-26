#!/usr/bin/env python3
"""
Backfill ontology keys for existing companies.

This script populates the new key columns (industry_key, location_key, skill_ids)
by looking up existing label values in the ontology cache.

Usage:
    python scripts/backfill_ontology_keys.py [--dry-run] [--batch-size 100]
"""

import asyncio
import argparse
import json
import os
import sys
from datetime import datetime
from collections import defaultdict
from pathlib import Path

# Add backend to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from dotenv import load_dotenv
load_dotenv()

from supabase import create_client, Client


def get_supabase_client() -> Client:
    """Get Supabase client."""
    url = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_SERVICE_ROLE_KEY") or os.getenv("SUPABASE_ANON_KEY")
    if not url or not key:
        raise ValueError("SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY required")
    return create_client(url, key)


def init_ontology_cache():
    """Initialize ontology cache."""
    from core.ontology_cache import init_ontology_cache as _init
    return _init()


class BackfillStats:
    """Track backfill statistics."""

    def __init__(self):
        self.total = 0
        self.industry = {"resolved": 0, "ambiguous": 0, "unresolved": 0}
        self.location = {"resolved": 0, "ambiguous": 0, "unresolved": 0}
        self.skills = {"fully_resolved": 0, "partial": 0, "unresolved": 0}
        self.unresolved_labels = defaultdict(int)
        self.ambiguous_labels = defaultdict(list)
        self.errors = []

    def to_dict(self):
        return {
            "summary": {
                "total_companies": self.total,
                "backfill_timestamp": datetime.now().isoformat(),
            },
            "industry": {
                "resolved": self.industry["resolved"],
                "resolved_pct": round(100 * self.industry["resolved"] / max(1, self.total), 1),
                "ambiguous": self.industry["ambiguous"],
                "unresolved": self.industry["unresolved"],
            },
            "location": {
                "resolved": self.location["resolved"],
                "resolved_pct": round(100 * self.location["resolved"] / max(1, self.total), 1),
                "ambiguous": self.location["ambiguous"],
                "unresolved": self.location["unresolved"],
            },
            "skills": {
                "fully_resolved": self.skills["fully_resolved"],
                "partial": self.skills["partial"],
                "unresolved": self.skills["unresolved"],
            },
            "top_50_unresolved_labels": sorted(
                [{"label": k, "count": v} for k, v in self.unresolved_labels.items()],
                key=lambda x: -x["count"]
            )[:50],
            "errors": self.errors[:20],
        }


def lookup_industry_key(cache, label: str) -> tuple:
    """
    Lookup industry key from label.
    Returns (key, is_ambiguous, candidates).

    The cache stores industries in a flattened structure where subcategories
    are top-level entries with a 'parent_industry' field.
    """
    if not label:
        return None, False, []

    label_lower = label.lower().strip()

    # Get flattened industries from cache
    industry_taxonomy = cache.get_industry_taxonomy()
    industries = industry_taxonomy.get("industries", {})

    # Check direct key match (snake_case form)
    key_form = label_lower.replace(" ", "_").replace("&", "and").replace("-", "_")
    if key_form in industries:
        return key_form, False, []

    # Search all entries (flattened - includes both parents and subcategories)
    for key, data in industries.items():
        if isinstance(data, dict):
            # Check canonical name match
            canonical = data.get("canonical_name", "").lower()
            if canonical == label_lower:
                return key, False, []

            # Check synonyms
            synonyms = data.get("synonyms", [])
            if label_lower in [s.lower() for s in synonyms]:
                return key, False, []

    return None, False, []


def lookup_location_key(cache, label: str) -> tuple:
    """
    Lookup location key from label.
    Returns (key, is_ambiguous, candidates).
    """
    if not label:
        return None, False, []

    label_lower = label.lower().strip()

    # Use cache's location lookup
    locations = cache.get_locations()

    for country_key, country_data in locations.get("locations", {}).items():
        if isinstance(country_data, dict):
            # Check country synonyms
            country_synonyms = country_data.get("synonyms", [])
            if label_lower in [s.lower() for s in country_synonyms]:
                return country_key, False, []

            # Check regions
            for region_key, region_data in country_data.get("regions", {}).items():
                if isinstance(region_data, dict):
                    region_canonical = region_data.get("canonical_name", "").lower()
                    if region_canonical == label_lower or region_canonical in label_lower:
                        return region_key, False, []

                    region_synonyms = region_data.get("synonyms", [])
                    if label_lower in [s.lower() for s in region_synonyms]:
                        return region_key, False, []

                    # Check database_locations
                    db_locs = region_data.get("database_locations", [])
                    for db_loc in db_locs:
                        if db_loc.lower() == label_lower or label_lower in db_loc.lower():
                            return region_key, False, []

    return None, False, []


def lookup_skill_ids(cache, labels: list) -> tuple:
    """
    Lookup skill IDs from labels.
    Returns (resolved_ids, unresolved_labels).
    """
    if not labels:
        return [], []

    resolved = []
    unresolved = []

    skills_taxonomy = cache.get_skills()

    # Build skill lookup index
    skill_by_name = {}
    skill_by_synonym = {}

    for category_key, category_data in skills_taxonomy.get("categories", {}).items():
        if isinstance(category_data, dict):
            for subcat_key, subcat_data in category_data.get("subcategories", {}).items():
                if isinstance(subcat_data, dict):
                    for skill in subcat_data.get("skills", []):
                        if isinstance(skill, dict):
                            skill_id = skill.get("id")
                            skill_name = skill.get("name", "").lower()
                            if skill_id and skill_name:
                                skill_by_name[skill_name] = skill_id
                                for syn in skill.get("synonyms", []):
                                    skill_by_synonym[syn.lower()] = skill_id

    for label in labels:
        label_lower = label.lower().strip()

        # Try direct name match
        if label_lower in skill_by_name:
            resolved.append(skill_by_name[label_lower])
        # Try synonym match
        elif label_lower in skill_by_synonym:
            resolved.append(skill_by_synonym[label_lower])
        else:
            unresolved.append(label)

    return list(set(resolved)), unresolved


async def backfill_companies(dry_run: bool = False, batch_size: int = 100):
    """Main backfill function."""

    print("=" * 60)
    print("ONTOLOGY KEY BACKFILL")
    print("=" * 60)
    print(f"Mode: {'DRY RUN' if dry_run else 'LIVE'}")
    print(f"Batch size: {batch_size}")
    print()

    # Initialize
    print("Initializing ontology cache...")
    cache_stats = init_ontology_cache()
    print(f"  Loaded {cache_stats.industry_entries} industries, {cache_stats.profession_entries} professions")

    from core.ontology_cache import get_ontology_cache
    cache = get_ontology_cache()

    print("Connecting to Supabase...")
    supabase = get_supabase_client()

    stats = BackfillStats()

    # Count total
    count_result = supabase.table("companies").select("id", count="exact").execute()
    total_count = count_result.count or 0
    print(f"Total companies: {total_count}")
    print()

    # Process in batches
    offset = 0
    while offset < total_count:
        print(f"Processing batch {offset // batch_size + 1} ({offset}-{offset + batch_size})...")

        result = supabase.table("companies").select(
            "id, industries, location, required_skills"
        ).range(offset, offset + batch_size - 1).execute()

        companies = result.data or []
        if not companies:
            break

        for company in companies:
            stats.total += 1
            company_id = company.get("id")

            updates = {}

            # Industry backfill (industries is an array, take primary/first)
            industries_list = company.get("industries") or []
            industry_label = industries_list[0] if industries_list else None
            if industry_label:
                key, is_ambiguous, candidates = lookup_industry_key(cache, industry_label)
                if key:
                    updates["industry_key"] = key
                    if is_ambiguous:
                        stats.industry["ambiguous"] += 1
                        stats.ambiguous_labels[industry_label] = candidates
                    else:
                        stats.industry["resolved"] += 1
                else:
                    stats.industry["unresolved"] += 1
                    stats.unresolved_labels[f"industry:{industry_label}"] += 1

            # Location backfill
            location_label = company.get("location")
            if location_label:
                key, is_ambiguous, candidates = lookup_location_key(cache, location_label)
                if key:
                    updates["location_key"] = key
                    if is_ambiguous:
                        stats.location["ambiguous"] += 1
                    else:
                        stats.location["resolved"] += 1
                else:
                    stats.location["unresolved"] += 1
                    stats.unresolved_labels[f"location:{location_label}"] += 1

            # Skills backfill
            skill_labels = company.get("required_skills") or []
            if skill_labels:
                resolved_ids, unresolved = lookup_skill_ids(cache, skill_labels)
                if resolved_ids:
                    updates["skill_ids"] = resolved_ids

                if not unresolved:
                    stats.skills["fully_resolved"] += 1
                elif resolved_ids:
                    stats.skills["partial"] += 1
                else:
                    stats.skills["unresolved"] += 1

                for label in unresolved:
                    stats.unresolved_labels[f"skill:{label}"] += 1

            # Apply updates
            if updates and not dry_run:
                try:
                    supabase.table("companies").update(updates).eq("id", company_id).execute()
                except Exception as e:
                    stats.errors.append({"id": company_id, "error": str(e)})

        offset += batch_size

    # Generate report
    print()
    print("=" * 60)
    print("BACKFILL REPORT")
    print("=" * 60)

    report = stats.to_dict()

    print(f"Total companies: {report['summary']['total_companies']}")
    print()
    print("Industry:")
    print(f"  Resolved: {report['industry']['resolved']} ({report['industry']['resolved_pct']}%)")
    print(f"  Ambiguous: {report['industry']['ambiguous']}")
    print(f"  Unresolved: {report['industry']['unresolved']}")
    print()
    print("Location:")
    print(f"  Resolved: {report['location']['resolved']} ({report['location']['resolved_pct']}%)")
    print(f"  Ambiguous: {report['location']['ambiguous']}")
    print(f"  Unresolved: {report['location']['unresolved']}")
    print()
    print("Skills:")
    print(f"  Fully resolved: {report['skills']['fully_resolved']}")
    print(f"  Partial: {report['skills']['partial']}")
    print(f"  Unresolved: {report['skills']['unresolved']}")
    print()

    if report['top_50_unresolved_labels']:
        print("Top unresolved labels:")
        for item in report['top_50_unresolved_labels'][:10]:
            print(f"  {item['label']}: {item['count']}")

    # Save report
    report_path = Path("ontologies/backfill_report.json")
    with open(report_path, "w") as f:
        json.dump(report, f, indent=2)
    print(f"\nReport saved to: {report_path}")

    if dry_run:
        print("\n[DRY RUN - No changes made]")

    return report


def main():
    parser = argparse.ArgumentParser(description="Backfill ontology keys")
    parser.add_argument("--dry-run", action="store_true", help="Don't write changes")
    parser.add_argument("--batch-size", type=int, default=100, help="Batch size")
    args = parser.parse_args()

    asyncio.run(backfill_companies(dry_run=args.dry_run, batch_size=args.batch_size))


if __name__ == "__main__":
    main()
