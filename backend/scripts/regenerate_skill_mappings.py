"""
Regenerate IC2-only entries in skill_profession_mappings.json using Gemini.

Targets the 324 single-level entries with zero required_skills (Gen B data)
that have garbage/contaminated skill assignments.

Usage:
    # Dry run on 5 test professions:
    python scripts/regenerate_skill_mappings.py --test

    # Full regeneration of all IC2-only entries:
    python scripts/regenerate_skill_mappings.py --all

    # Regenerate + deduplicate singular/plural:
    python scripts/regenerate_skill_mappings.py --all --dedup
"""

import json
import re
import sys
import time
import argparse
import logging
from pathlib import Path
from typing import Dict, Any, List, Tuple

# Add backend to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import google.generativeai as genai
from config.settings import settings

genai.configure(api_key=settings.google_api_key)
_model = genai.GenerativeModel("gemini-2.5-flash")

logging.basicConfig(level=logging.INFO, format="%(message)s")
logger = logging.getLogger(__name__)

ONTOLOGY_PATH = Path(__file__).resolve().parent.parent / "ontologies" / "skill_profession_mappings.json"

PROMPT_TEMPLATE = """For the profession "{canonical_name}", list the 15 most important technical and professional skills that practitioners actually use day-to-day.

Rules:
- Only include skills directly relevant to THIS specific profession
- Do NOT include generic soft skills (communication, teamwork, time management) unless they are THE core differentiator
- Do NOT include cloud certifications (AWS Solutions Architect, Google Data Engineer, etc.) unless this IS a cloud role
- Do NOT include recruiting/HR skills (Sourcing, Lever, Leveling) unless this IS an HR role
- Include tools, technologies, methodologies, and domain knowledge specific to this profession
- Categorize each as "required" (must-have for the role) or "preferred" (nice-to-have, differentiator)
- Rate importance: "critical" (can't do the job without it), "high" (expected), "medium" (helpful)

Return ONLY valid JSON, no markdown fences:
{{
  "required_skills": [
    {{"name": "SkillName", "importance": "critical|high|medium"}}
  ],
  "preferred_skills": [
    {{"name": "SkillName", "importance": "high|medium"}}
  ]
}}"""


def load_mappings() -> Dict[str, Any]:
    with open(ONTOLOGY_PATH) as f:
        return json.load(f)


def save_mappings(data: Dict[str, Any]):
    with open(ONTOLOGY_PATH, "w") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    logger.info(f"Saved to {ONTOLOGY_PATH}")


def identify_ic2_only_entries(mappings: Dict[str, Any]) -> List[str]:
    """Find all IC2-only entries with zero required_skills."""
    targets = []
    for key, entry in mappings.items():
        levels = entry.get("career_levels", {})
        if list(levels.keys()) == ["IC2"]:
            ic2 = levels.get("IC2", {})
            req = ic2.get("required_skills", [])
            if len(req) == 0:
                targets.append(key)
    return sorted(targets)


def call_gemini(canonical_name: str) -> Dict[str, Any]:
    """Call Gemini to generate skills for a profession."""
    prompt = PROMPT_TEMPLATE.format(canonical_name=canonical_name)
    response = _model.generate_content(prompt)
    text = response.text.strip()

    # Strip markdown fences if present
    if text.startswith("```"):
        text = text.split("\n", 1)[1]
        if text.endswith("```"):
            text = text.rsplit("```", 1)[0]
        text = text.strip()

    return json.loads(text)


def clean_skill_name(name: str) -> str:
    """Strip parenthetical examples and trailing colons from skill names."""
    name = re.sub(r"\s*\(e\.g\..*?\)", "", name)
    name = re.sub(r"\s*\(.*?\)", "", name)  # Also strip other parentheticals
    name = name.rstrip(":").strip()
    return name


def _make_slug(name: str) -> str:
    """Convert a skill name to a deterministic slug key."""
    import re as _re
    s = name.strip()
    s = s.replace("C++", "c_plus_plus").replace("c++", "c_plus_plus")
    s = s.replace("C#", "c_sharp").replace("c#", "c_sharp")
    s = s.replace(".NET", "dot_net").replace(".net", "dot_net")
    s = s.lower()
    s = _re.sub(r'\.js\b', '_js', s)
    s = _re.sub(r'\.ts\b', '_ts', s)
    s = _re.sub(r'\.py\b', '_py', s)
    s = s.replace('.', '_')
    s = _re.sub(r'[\s\-/\\&]+', '_', s)
    s = _re.sub(r'[^a-z0-9_]', '', s)
    s = _re.sub(r'_+', '_', s)
    s = s.strip('_')
    return s or "unnamed_skill"


def build_skill_entries(skills_data: Dict[str, Any], start_key: int = 9000) -> Tuple[List[Dict], List[Dict]]:
    """Convert Gemini output to the file's skill entry format."""
    required = []
    for i, s in enumerate(skills_data.get("required_skills", [])):
        name = clean_skill_name(s["name"])
        required.append({
            "min_proficiency": "intermediate" if s.get("importance") == "critical" else "basic",
            "importance": s.get("importance", "high"),
            "to_name": name,
            "to_key": _make_slug(name),
        })

    preferred = []
    for i, s in enumerate(skills_data.get("preferred_skills", [])):
        name = clean_skill_name(s["name"])
        preferred.append({
            "min_proficiency": "basic",
            "importance": s.get("importance", "medium"),
            "to_name": name,
            "to_key": _make_slug(name),
        })

    return required, preferred


def regenerate_entry(key: str, entry: Dict[str, Any]) -> Dict[str, Any]:
    """Regenerate a single profession entry using Gemini."""
    canonical_name = entry.get("canonical_name", key.replace("_", " ").title())
    logger.info(f"  Generating skills for: {canonical_name} ({key})")

    skills_data = call_gemini(canonical_name)
    required, preferred = build_skill_entries(skills_data)

    # Update IC2 level
    entry["career_levels"]["IC2"]["required_skills"] = required
    entry["career_levels"]["IC2"]["preferred_skills"] = preferred
    entry["career_levels"]["IC2"]["nice_to_have_skills"] = []

    return entry


def deduplicate_keys(mappings: Dict[str, Any]) -> Dict[str, Any]:
    """Merge singular/plural duplicates into singular key, delete plural."""
    keys = list(mappings.keys())
    to_delete = set()

    for key in keys:
        if key in to_delete:
            continue
        # Check if plural exists
        plural = key + "s"
        if not key.endswith("s") and plural in mappings:
            # Singular exists, plural exists — merge into singular
            sing_levels = len(mappings[key].get("career_levels", {}))
            plur_levels = len(mappings[plural].get("career_levels", {}))

            if plur_levels > sing_levels:
                # Plural has more data — copy to singular, delete plural
                mappings[key] = mappings[plural]
                mappings[key]["canonical_name"] = key.replace("_", " ").title()

            to_delete.add(plural)

        # Also check: this key IS a plural and singular exists
        if key.endswith("s") and len(key) > 2:
            singular = key.rstrip("s")
            # Handle 'ies' -> 'y' etc is too complex; just handle simple 's'
            if singular in mappings and key != singular:
                # Already handled above
                pass

    for k in to_delete:
        if k in mappings:
            del mappings[k]
            logger.info(f"  Deleted duplicate: {k}")

    return mappings


def main():
    parser = argparse.ArgumentParser(description="Regenerate IC2-only skill mappings using Gemini")
    parser.add_argument("--test", action="store_true", help="Run on 5 test professions only (no save)")
    parser.add_argument("--all", action="store_true", help="Regenerate all IC2-only entries")
    parser.add_argument("--dedup", action="store_true", help="Deduplicate singular/plural keys")
    parser.add_argument("--save", action="store_true", help="Save results to file (required with --all)")
    args = parser.parse_args()

    if not args.test and not args.all:
        parser.print_help()
        return

    data = load_mappings()
    mappings = data["mappings"]

    ic2_targets = identify_ic2_only_entries(mappings)
    logger.info(f"Found {len(ic2_targets)} IC2-only entries with zero required_skills")

    if args.test:
        test_keys = ["mechanical_engineer", "civil_engineer", "electrical_engineer", "business_analyst", "hr_manager"]
        logger.info(f"\n--- TEST MODE: regenerating {len(test_keys)} professions ---\n")

        for key in test_keys:
            if key not in mappings:
                logger.warning(f"  Key '{key}' not found in mappings, skipping")
                continue

            entry = mappings[key]
            old_preferred = entry.get("career_levels", {}).get("IC2", {}).get("preferred_skills", [])

            try:
                regenerate_entry(key, entry)
                new_required = entry["career_levels"]["IC2"]["required_skills"]
                new_preferred = entry["career_levels"]["IC2"]["preferred_skills"]

                print(f"\n  === {key} ===")
                print(f"  OLD preferred (garbage): {[s.get('to_name') for s in old_preferred[:8]]}")
                print(f"  NEW required ({len(new_required)}): {[s['to_name'] for s in new_required]}")
                print(f"  NEW preferred ({len(new_preferred)}): {[s['to_name'] for s in new_preferred]}")
                print()
            except Exception as e:
                logger.error(f"  FAILED for {key}: {e}")

            time.sleep(1)  # Rate limiting

        logger.info("\n--- TEST COMPLETE (not saved) ---")
        return

    if args.all:
        logger.info(f"\n--- FULL REGENERATION: {len(ic2_targets)} professions ---\n")
        success = 0
        failed = []

        for i, key in enumerate(ic2_targets):
            try:
                regenerate_entry(key, mappings[key])
                success += 1
            except Exception as e:
                logger.error(f"  FAILED {key}: {e}")
                failed.append(key)

            # Rate limiting: 1 req/sec
            if (i + 1) % 10 == 0:
                logger.info(f"  Progress: {i + 1}/{len(ic2_targets)} ({success} ok, {len(failed)} failed)")
            time.sleep(0.5)

        logger.info(f"\nRegeneration complete: {success} success, {len(failed)} failed")
        if failed:
            logger.info(f"Failed keys: {failed[:20]}")

        if args.dedup:
            logger.info("\n--- DEDUPLICATION ---")
            before = len(mappings)
            mappings = deduplicate_keys(mappings)
            data["mappings"] = mappings
            after = len(mappings)
            logger.info(f"  Before: {before} entries, After: {after} entries ({before - after} removed)")

        # Skill coverage report: check which generated names exist in skills.json
        skills_json_path = Path(__file__).resolve().parent.parent / "ontologies" / "skills.json"
        known_skills = set()
        if skills_json_path.exists():
            with open(skills_json_path) as f:
                skills_data = json.load(f)
            # Collect all known skill names (lowercased for matching)
            if isinstance(skills_data, dict):
                for sk_key, sk_val in skills_data.get("skills", skills_data).items():
                    if isinstance(sk_val, dict):
                        name = sk_val.get("name", sk_val.get("canonical_name", ""))
                        if name:
                            known_skills.add(name.lower())
                        for syn in sk_val.get("synonyms", []):
                            known_skills.add(syn.lower())
                    elif isinstance(sk_val, str):
                        known_skills.add(sk_val.lower())

        # Collect all generated skill names from regenerated entries
        generated_names = set()
        for key in ic2_targets:
            if key in failed:
                continue
            entry = mappings.get(key, {})
            levels = entry.get("career_levels", {})
            ic2 = levels.get("IC2", {})
            for s in ic2.get("required_skills", []) + ic2.get("preferred_skills", []):
                generated_names.add(s.get("to_name", ""))

        generated_names.discard("")
        matched = {n for n in generated_names if n.lower() in known_skills}
        unmatched = generated_names - matched

        logger.info(f"\n--- SKILL COVERAGE REPORT ---")
        logger.info(f"  Total unique generated skill names: {len(generated_names)}")
        logger.info(f"  Exist in skills.json: {len(matched)} ({100 * len(matched) // max(len(generated_names), 1)}%)")
        logger.info(f"  NOT in skills.json: {len(unmatched)} ({100 * len(unmatched) // max(len(generated_names), 1)}%)")
        if unmatched:
            logger.info(f"  Sample unmatched: {sorted(unmatched)[:25]}")

        logger.info(f"\n--- FINAL SUMMARY ---")
        logger.info(f"  Entries regenerated: {success}")
        logger.info(f"  Entries failed: {len(failed)}")
        if args.dedup:
            logger.info(f"  Duplicates removed: {before - after}")
        logger.info(f"  Skill names in ontology: {len(matched)}/{len(generated_names)}")

        if args.save:
            save_mappings(data)
        else:
            logger.info("\n  Results NOT saved. Add --save to persist changes.")


if __name__ == "__main__":
    main()
