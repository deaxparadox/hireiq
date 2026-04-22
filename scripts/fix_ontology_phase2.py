"""
Phase 2: Gemini-powered ontology fixes (BATCHED for speed).
Run ONLY after Phase 1 is verified.

Tasks:
  10. Regenerate skill mappings for professions with garbage/empty skills
  11. Add missing skills to skills.json
  12. Validate professions.json synonym assignments (2+ subcategories)

Usage:
  python scripts/fix_ontology_phase2.py --test     # Run on 5 test professions only
  python scripts/fix_ontology_phase2.py            # Full run
"""

import json
import os
import re
import sys
import time
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Set

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).parent.parent
ONTOLOGY_DIR = PROJECT_ROOT / "backend" / "ontologies"
TEST_MODE = "--test" in sys.argv
DRY_RUN = "--dry-run" in sys.argv

load_dotenv(PROJECT_ROOT / ".env")

import google.generativeai as genai

genai.configure(api_key=os.getenv("GOOGLE_API_KEY"))
model = genai.GenerativeModel("gemini-2.5-flash")

SUMMARY = []
RATE_LIMIT_DELAY = 1.0  # seconds between API calls


def load_json(path: Path) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def save_json(path: Path, data: dict):
    if DRY_RUN:
        return
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    print(f"  Saved: {path.name}")


def report(task: str, detail: str, count: int):
    SUMMARY.append({"task": task, "detail": detail, "count": count})
    print(f"  [{task}] {detail}: {count}")


def clean_skill_name(name: str) -> str:
    name = re.sub(r"\s*\(.*?\)\s*", "", name)
    name = name.rstrip(":")
    name = name.strip()
    return name


def call_gemini(prompt: str, retries: int = 3) -> str:
    for attempt in range(retries):
        try:
            response = model.generate_content(prompt)
            time.sleep(RATE_LIMIT_DELAY)
            return response.text
        except Exception as e:
            if "429" in str(e) or "quota" in str(e).lower():
                wait = (attempt + 1) * 10
                print(f"    Rate limited, waiting {wait}s...")
                time.sleep(wait)
            elif attempt < retries - 1:
                wait = (attempt + 1) * 3
                print(f"    Gemini error (attempt {attempt+1}): {e}, retrying in {wait}s...")
                time.sleep(wait)
            else:
                print(f"    Gemini failed after {retries} attempts: {e}")
                return ""
    return ""


def parse_json_from_response(text: str) -> Any:
    if not text:
        return None
    match = re.search(r"```(?:json)?\s*\n(.*?)\n```", text, re.DOTALL)
    if match:
        text = match.group(1)
    try:
        return json.loads(text.strip())
    except json.JSONDecodeError:
        for start_char, end_char in [("[", "]"), ("{", "}")]:
            start = text.find(start_char)
            end = text.rfind(end_char)
            if start != -1 and end != -1 and end > start:
                try:
                    return json.loads(text[start:end+1])
                except json.JSONDecodeError:
                    continue
    return None


# ─── TASK 10: Regenerate skill mappings (BATCHED) ─────────────────────────────

BATCH_SIZE_TASK10 = 10  # professions per Gemini call


def task10_regenerate_skill_mappings():
    print("\n=== Task 10: Regenerate Skill Mappings (Gemini, Batched) ===")
    spm = load_json(ONTOLOGY_DIR / "skill_profession_mappings.json")
    skills = load_json(ONTOLOGY_DIR / "skills.json")

    # Build skill name -> ID lookup
    skill_name_to_id = {}
    for cat_val in skills.get("categories", {}).values():
        for sub_val in cat_val.get("subcategories", {}).values():
            for skill in sub_val.get("skills", []):
                name = skill.get("name", "").lower()
                sid = skill.get("id", "")
                if name and sid:
                    skill_name_to_id[name] = sid
                    for syn in skill.get("synonyms", []):
                        skill_name_to_id[syn.lower()] = sid

    mappings = spm.get("mappings", {})

    # Find entries needing regeneration (zero top-level required_skills)
    to_fix = []
    for key, val in mappings.items():
        if not isinstance(val, dict):
            continue
        if not val.get("required_skills"):
            to_fix.append(key)

    print(f"  Professions needing skill regeneration: {len(to_fix)}")

    if TEST_MODE:
        test_profs = ["mechanical_engineers", "civil_engineers", "electrical_engineers",
                      "business_analysts", "hr_managers"]
        to_fix = [p for p in test_profs if p in mappings]
        if not to_fix:
            to_fix = [p for p in ["mechanical_engineer", "civil_engineer", "electrical_engineer",
                                   "business_analyst", "hr_manager"] if p in mappings]
        print(f"  TEST MODE: Running on {len(to_fix)} professions: {to_fix}")

    regenerated = 0
    new_skills_needed = set()

    # Process in batches
    batches = [to_fix[i:i+BATCH_SIZE_TASK10] for i in range(0, len(to_fix), BATCH_SIZE_TASK10)]
    print(f"  Processing in {len(batches)} batches of {BATCH_SIZE_TASK10}")

    for batch_idx, batch in enumerate(batches):
        # Build batch prompt
        prof_list = []
        for prof_key in batch:
            val = mappings[prof_key]
            canonical = val.get("canonical_name", prof_key.replace("_", " ").title())
            prof_list.append(f'"{prof_key}": "{canonical}"')

        prof_entries = ",\n  ".join(prof_list)

        prompt = f"""For each profession below, list 12-15 important technical and professional skills.
Categorize each as "required" or "preferred". Rate importance as "high", "medium", or "low".

Professions:
  {prof_entries}

Return ONLY a JSON object where keys are the profession keys and values are arrays of skill objects:
{{
  "profession_key": [
    {{"name": "Skill Name", "category": "required", "importance": "high"}},
    {{"name": "Another Skill", "category": "preferred", "importance": "medium"}}
  ]
}}

Rules:
- Use specific, industry-standard skill names (e.g., "SolidWorks" not "CAD software")
- No parenthetical examples or explanations in the name
- Mix of technical tools, domain knowledge, and methodologies
- Be realistic for a mid-career professional in each field
- Return the complete JSON for ALL {len(batch)} professions"""

        print(f"    Batch {batch_idx+1}/{len(batches)} ({len(batch)} profs)...", end=" ", flush=True)

        response_text = call_gemini(prompt)
        if not response_text:
            print("FAILED")
            continue

        batch_data = parse_json_from_response(response_text)
        if not batch_data or not isinstance(batch_data, dict):
            print("PARSE ERROR")
            continue

        batch_regen = 0
        for prof_key in batch:
            skills_data = batch_data.get(prof_key, [])
            if not skills_data or not isinstance(skills_data, list):
                continue

            required_skills = []
            preferred_skills = []

            for skill_entry in skills_data:
                if not isinstance(skill_entry, dict):
                    continue
                raw_name = skill_entry.get("name", "")
                name = clean_skill_name(raw_name)
                if not name:
                    continue

                category = skill_entry.get("category", "preferred").lower()
                importance = skill_entry.get("importance", "medium").lower()

                # Look up skill ID
                skill_id = skill_name_to_id.get(name.lower(), "")
                if not skill_id:
                    for known_name, known_id in skill_name_to_id.items():
                        if name.lower() == known_name or known_name == name.lower():
                            skill_id = known_id
                            break

                if not skill_id:
                    new_skills_needed.add(name)
                    skill_id = f"PENDING_{name.lower().replace(' ', '_')}"

                entry = {
                    "to_key": skill_id,
                    "to_name": name,
                    "min_proficiency": "intermediate" if importance == "high" else "basic",
                    "importance": importance
                }

                if category == "required":
                    required_skills.append(entry)
                else:
                    preferred_skills.append(entry)

            if required_skills or preferred_skills:
                val = mappings[prof_key]
                val["required_skills"] = required_skills
                val["preferred_skills"] = preferred_skills
                # Also update IC2 career level if it exists
                career_levels = val.get("career_levels", {})
                if "IC2" in career_levels:
                    career_levels["IC2"]["required_skills"] = required_skills[:8]
                    career_levels["IC2"]["preferred_skills"] = preferred_skills[:8]
                regenerated += 1
                batch_regen += 1

        print(f"OK ({batch_regen}/{len(batch)} regenerated)")

        if TEST_MODE:
            for prof_key in batch:
                val = mappings[prof_key]
                if val.get("required_skills"):
                    canonical = val.get("canonical_name", prof_key)
                    print(f"\n    {prof_key} ({canonical}):")
                    print(f"      Required ({len(val['required_skills'])}):")
                    for s in val['required_skills'][:5]:
                        print(f"        - {s['to_name']} ({s['importance']})")
                    print(f"      Preferred ({len(val.get('preferred_skills', []))}):")
                    for s in val.get('preferred_skills', [])[:5]:
                        print(f"        - {s['to_name']} ({s['importance']})")

    if not DRY_RUN and not TEST_MODE:
        save_json(ONTOLOGY_DIR / "skill_profession_mappings.json", spm)
    elif TEST_MODE:
        print(f"\n  [TEST MODE] Would regenerate {regenerated} professions. Not saving.")

    report("Task 10", "Professions regenerated", regenerated)
    report("Task 10", "New skills needed (not in skills.json)", len(new_skills_needed))

    if new_skills_needed:
        with open(PROJECT_ROOT / "scripts" / "_pending_skills.json", "w") as f:
            json.dump(sorted(new_skills_needed), f, indent=2)
        print(f"  Saved {len(new_skills_needed)} pending skills to scripts/_pending_skills.json")

    return new_skills_needed


# ─── TASK 11: Add missing skills to skills.json (BATCHED) ─────────────────────

BATCH_SIZE_TASK11 = 20  # skills per Gemini call


def task11_add_missing_skills(new_skills_from_task10: Set[str] = None):
    print("\n=== Task 11: Add Missing Skills to skills.json (Gemini, Batched) ===")
    spm = load_json(ONTOLOGY_DIR / "skill_profession_mappings.json")
    skills = load_json(ONTOLOGY_DIR / "skills.json")

    # Build set of all known skill names
    known_names = set()
    for cat_val in skills.get("categories", {}).values():
        for sub_val in cat_val.get("subcategories", {}).values():
            for skill in sub_val.get("skills", []):
                known_names.add(skill.get("name", "").lower())
                for syn in skill.get("synonyms", []):
                    known_names.add(syn.lower())

    # Collect all skill names referenced in SPM that don't exist
    missing_skills = set()
    mappings = spm.get("mappings", {})
    for prof_val in mappings.values():
        if not isinstance(prof_val, dict):
            continue
        for list_key in ("required_skills", "preferred_skills"):
            for entry in prof_val.get(list_key, []):
                if isinstance(entry, dict):
                    name = entry.get("to_name", "")
                    if name and name.lower() not in known_names:
                        missing_skills.add(name)
        for level_val in prof_val.get("career_levels", {}).values():
            if isinstance(level_val, dict):
                for list_key in ("required_skills", "preferred_skills"):
                    for entry in level_val.get(list_key, []):
                        if isinstance(entry, dict):
                            name = entry.get("to_name", "")
                            if name and name.lower() not in known_names:
                                missing_skills.add(name)

    if new_skills_from_task10:
        missing_skills.update(new_skills_from_task10)

    print(f"  Missing skills to generate: {len(missing_skills)}")

    if TEST_MODE:
        missing_skills = set(sorted(missing_skills)[:10])
        print(f"  TEST MODE: Running on {len(missing_skills)} skills: {list(missing_skills)}")

    # Find max existing ID
    max_n = 0
    for cat_val in skills.get("categories", {}).values():
        for sub_val in cat_val.get("subcategories", {}).values():
            for skill in sub_val.get("skills", []):
                sid = skill.get("id", "")
                if sid.startswith("SK") and sid[2:].isdigit():
                    max_n = max(max_n, int(sid[2:]))

    next_id = max_n + 1
    added = 0
    new_entries = []

    # Process in batches
    skill_list = sorted(missing_skills)
    batches = [skill_list[i:i+BATCH_SIZE_TASK11] for i in range(0, len(skill_list), BATCH_SIZE_TASK11)]
    print(f"  Processing in {len(batches)} batches of {BATCH_SIZE_TASK11}")

    for batch_idx, batch in enumerate(batches):
        skill_names_str = "\n".join(f'  - "{s}"' for s in batch)

        prompt = f"""Generate skills.json entries for these {len(batch)} skills:
{skill_names_str}

Return ONLY a JSON array of objects, one per skill:
[
  {{
    "name": "Skill Name",
    "type": "technical|soft|domain",
    "synonyms": ["2-4 alternative names"],
    "demand_trend": "high_growth|growing|stable|declining"
  }}
]

Rules:
- type must be one of: technical, soft, domain
- demand_trend must be one of: high_growth, growing, stable, declining
- synonyms should be realistic alternative names people use
- Return entries for ALL {len(batch)} skills in the same order"""

        print(f"    Batch {batch_idx+1}/{len(batches)} ({len(batch)} skills)...", end=" ", flush=True)

        response_text = call_gemini(prompt)
        if not response_text:
            print("FAILED")
            continue

        batch_data = parse_json_from_response(response_text)
        if not batch_data or not isinstance(batch_data, list):
            print("PARSE ERROR")
            continue

        batch_added = 0
        for i, skill_data in enumerate(batch_data):
            if not isinstance(skill_data, dict):
                continue
            name = skill_data.get("name", batch[i] if i < len(batch) else "")
            if not name:
                continue

            new_skill = {
                "id": f"SK{next_id:04d}",
                "name": name,
                "type": skill_data.get("type", "technical"),
                "synonyms": skill_data.get("synonyms", [])[:4],
                "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
            }
            if skill_data.get("demand_trend"):
                new_skill["demand_trend"] = skill_data["demand_trend"]

            new_entries.append(new_skill)
            next_id += 1
            added += 1
            batch_added += 1

        print(f"OK ({batch_added} added)")

        if TEST_MODE:
            for entry in new_entries[-batch_added:]:
                print(f"    {entry['id']}: {entry['name']} ({entry['type']}) syns={entry['synonyms']}")

    # Add to skills.json
    if new_entries and not DRY_RUN and not TEST_MODE:
        categories = skills.get("categories", {})
        if "generated" not in categories:
            categories["generated"] = {
                "canonical_name": "Generated Skills",
                "description": "Skills auto-generated from profession mapping references",
                "subcategories": {
                    "general": {
                        "canonical_name": "General Generated Skills",
                        "skills": []
                    }
                }
            }
        gen_skills = categories["generated"]["subcategories"]["general"].get("skills", [])
        gen_skills.extend(new_entries)
        categories["generated"]["subcategories"]["general"]["skills"] = gen_skills
        save_json(ONTOLOGY_DIR / "skills.json", skills)

    # Update SPM PENDING_ references
    if new_entries and not TEST_MODE and not DRY_RUN:
        name_to_new_id = {}
        for e in new_entries:
            name_to_new_id[e["name"].lower()] = e["id"]
            for syn in e.get("synonyms", []):
                name_to_new_id[syn.lower()] = e["id"]

        spm = load_json(ONTOLOGY_DIR / "skill_profession_mappings.json")
        mappings = spm.get("mappings", {})
        updates = 0
        for prof_val in mappings.values():
            if not isinstance(prof_val, dict):
                continue
            for list_key in ("required_skills", "preferred_skills"):
                for entry in prof_val.get(list_key, []):
                    if isinstance(entry, dict) and entry.get("to_key", "").startswith("PENDING_"):
                        name = entry.get("to_name", "").lower()
                        if name in name_to_new_id:
                            entry["to_key"] = name_to_new_id[name]
                            updates += 1
            for level_val in prof_val.get("career_levels", {}).values():
                if isinstance(level_val, dict):
                    for list_key in ("required_skills", "preferred_skills"):
                        for entry in level_val.get(list_key, []):
                            if isinstance(entry, dict) and entry.get("to_key", "").startswith("PENDING_"):
                                name = entry.get("to_name", "").lower()
                                if name in name_to_new_id:
                                    entry["to_key"] = name_to_new_id[name]
                                    updates += 1

        if updates:
            save_json(ONTOLOGY_DIR / "skill_profession_mappings.json", spm)
            print(f"  Updated {updates} PENDING_ references in SPM")

    if TEST_MODE:
        print(f"\n  [TEST MODE] Would add {added} skills. Not saving.")

    report("Task 11", "New skills added to skills.json", added)


# ─── TASK 12: Validate synonym assignments (BATCHED) ──────────────────────────

BATCH_SIZE_TASK12 = 10  # synonyms per Gemini call


def task12_validate_synonyms():
    print("\n=== Task 12: Validate Synonym Assignments (Gemini, Batched) ===")
    profs = load_json(ONTOLOGY_DIR / "professions.json")

    # Collect all synonyms and where they appear
    synonym_locations = defaultdict(list)

    def collect(data, path="", parent_key=""):
        if isinstance(data, dict):
            if "synonyms" in data and isinstance(data["synonyms"], list):
                canonical = data.get("canonical_name", parent_key)
                for s in data["synonyms"]:
                    synonym_locations[s.lower()].append({
                        "path": path,
                        "key": parent_key,
                        "canonical_name": canonical,
                        "synonym_original": s
                    })
            for key, val in data.items():
                if isinstance(val, dict):
                    collect(val, f"{path}/{key}" if path else key, key)

    collect(profs)

    # Find synonyms in 2+ subcategories
    duplicates = {s: locs for s, locs in synonym_locations.items() if len(locs) >= 2}
    print(f"  Synonyms in 2+ subcategories: {len(duplicates)}")

    if TEST_MODE:
        test_cases = sorted(duplicates.items(), key=lambda x: -len(x[1]))[:10]
        duplicates = dict(test_cases)
        print(f"  TEST MODE: Running on {len(duplicates)} cases")

    fixed = 0
    dup_items = sorted(duplicates.items())
    batches = [dup_items[i:i+BATCH_SIZE_TASK12] for i in range(0, len(dup_items), BATCH_SIZE_TASK12)]
    print(f"  Processing in {len(batches)} batches of {BATCH_SIZE_TASK12}")

    for batch_idx, batch in enumerate(batches):
        # Build batch prompt
        questions = []
        for synonym, locations in batch:
            options = [f"'{loc['key']}' ({loc['canonical_name']})" for loc in locations]
            questions.append(f'  "{synonym}": [{", ".join(options)}]')

        questions_str = "\n".join(questions)

        prompt = f"""Each synonym below is assigned to multiple professions. For each, pick the ONE best match.

{questions_str}

Return ONLY a JSON object mapping each synonym to its correct profession key:
{{
  "synonym": "correct_profession_key"
}}"""

        print(f"    Batch {batch_idx+1}/{len(batches)} ({len(batch)} synonyms)...", end=" ", flush=True)

        response_text = call_gemini(prompt)
        if not response_text:
            print("FAILED")
            continue

        batch_data = parse_json_from_response(response_text)
        if not batch_data or not isinstance(batch_data, dict):
            print("PARSE ERROR")
            continue

        batch_fixed = 0
        for synonym, locations in batch:
            correct_key = batch_data.get(synonym, "")
            if not correct_key:
                continue

            correct_key = correct_key.strip().strip("'\"")
            valid_keys = [loc["key"] for loc in locations]

            if correct_key not in valid_keys:
                for vk in valid_keys:
                    if vk in correct_key or correct_key in vk:
                        correct_key = vk
                        break
                else:
                    continue

            # Remove synonym from all OTHER locations
            removed_from = 0
            for loc in locations:
                if loc["key"] != correct_key:
                    node = profs
                    for part in loc["path"].split("/"):
                        if part and isinstance(node, dict):
                            node = node.get(part, node)
                    if isinstance(node, dict) and "synonyms" in node:
                        original_syns = node["synonyms"]
                        node["synonyms"] = [s for s in original_syns if s.lower() != synonym]
                        if len(node["synonyms"]) < len(original_syns):
                            removed_from += 1

            if removed_from > 0:
                fixed += 1
                batch_fixed += 1
                if TEST_MODE:
                    print(f"      '{synonym}' -> kept in '{correct_key}', removed from {removed_from} others")

        print(f"OK ({batch_fixed} fixed)")

    if not DRY_RUN and not TEST_MODE:
        save_json(ONTOLOGY_DIR / "professions.json", profs)

    if TEST_MODE:
        print(f"\n  [TEST MODE] Would fix {fixed} synonym conflicts. Not saving.")

    report("Task 12", "Synonym conflicts resolved", fixed)


# ─── MAIN ────────────────────────────────────────────────────────────────────

def main():
    print("=" * 60)
    print("  PHASE 2: Gemini-Powered Ontology Fixes (Batched)")
    print("=" * 60)

    if TEST_MODE:
        print("\n  [TEST MODE — limited runs, no files written]\n")
    elif DRY_RUN:
        print("\n  [DRY RUN — no files written]\n")

    new_skills = task10_regenerate_skill_mappings()
    task11_add_missing_skills(new_skills)
    task12_validate_synonyms()

    # Summary
    print("\n" + "=" * 60)
    print("  PHASE 2 SUMMARY")
    print("=" * 60)
    print(f"  {'Task':<12} {'Detail':<50} {'Count':>6}")
    print(f"  {'-'*12} {'-'*50} {'-'*6}")
    for row in SUMMARY:
        print(f"  {row['task']:<12} {row['detail']:<50} {row['count']:>6}")
    print("=" * 60)

    if TEST_MODE:
        print("\n  [TEST MODE] Review above output. Run without --test for full execution.")
    elif DRY_RUN:
        print("\n  [DRY RUN] No files written.")
    else:
        print("\n  All files written successfully.")


if __name__ == "__main__":
    main()
