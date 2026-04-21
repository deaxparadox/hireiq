"""
Phase 1: Mechanical fixes for ontology data quality issues.
No Gemini/LLM calls — pure data manipulation.

Tasks:
  1. Deduplicate skill IDs in skills.json
  2. Deduplicate singular/plural profession keys
  3. Fix professions.json synonym collisions
  4. Fix phantom industry keys in p2i and i2p
  5. Normalize employment_share sums in p2i
  6. Normalize employment_share sums in i2p
  7. Fix skills.json synonym errors (NoSQL, C, pandas)
  8. Add missing Dutch database_locations to locations.json
  9. Fix metadata counts
"""

import json
import os
import sys
import requests
from collections import defaultdict
from difflib import SequenceMatcher
from pathlib import Path
from typing import Dict, Any, Set, List, Tuple
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).parent.parent
ONTOLOGY_DIR = PROJECT_ROOT / "backend" / "ontologies"
DRY_RUN = "--dry-run" in sys.argv

load_dotenv(PROJECT_ROOT / ".env")

SUMMARY = []


def load_json(path: Path) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def save_json(path: Path, data: dict):
    if DRY_RUN:
        return
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def report(task: str, detail: str, count: int):
    SUMMARY.append({"task": task, "detail": detail, "count": count})
    print(f"  [{task}] {detail}: {count}")


# ─── TASK 1: Deduplicate skill IDs ───────────────────────────────────────────

def task1_dedup_skill_ids():
    print("\n=== Task 1: Deduplicate Skill IDs ===")
    skills = load_json(ONTOLOGY_DIR / "skills.json")
    spm = load_json(ONTOLOGY_DIR / "skill_profession_mappings.json")

    def extract_all_skills(data):
        categories = data.get("categories", {})
        for cat_key, cat_val in categories.items():
            subcategories = cat_val.get("subcategories", {})
            for sub_key, sub_val in subcategories.items():
                skills_list = sub_val.get("skills", [])
                for i, skill in enumerate(skills_list):
                    yield (cat_key, sub_key, i), skill

    # Find duplicates
    id_map = defaultdict(list)
    for path, skill in extract_all_skills(skills):
        sid = skill.get("id", "")
        if sid:
            id_map[sid].append((path, skill))

    duplicates = {sid: entries for sid, entries in id_map.items() if len(entries) > 1}
    dup_count = sum(len(e) - 1 for e in duplicates.values())

    if not duplicates:
        print("  No duplicate skill IDs found (already fixed).")
        report("Task 1", "Duplicate skill IDs fixed", 0)
        return

    # Find max ID
    max_n = 0
    for _, skill in extract_all_skills(skills):
        sid = skill.get("id", "")
        if sid.startswith("SK") and sid[2:].isdigit():
            max_n = max(max_n, int(sid[2:]))

    # Reassign
    remap = {}
    next_id = max_n + 1
    for sid, entries in sorted(duplicates.items()):
        for path, skill in entries[1:]:
            new_id = f"SK{next_id:04d}"
            next_id += 1
            old_name = skill.get("name", "?")
            remap[f"{sid}|{old_name}"] = new_id
            cat_key, sub_key, idx = path
            skills["categories"][cat_key]["subcategories"][sub_key]["skills"][idx]["id"] = new_id

    # Update SPM references
    id_to_remaps = defaultdict(list)
    for key, new_id in remap.items():
        old_id, name = key.split("|", 1)
        id_to_remaps[old_id].append((name.lower(), new_id))

    spm_updates = 0
    mappings = spm.get("mappings", {})

    def update_skill_list(skill_list):
        nonlocal spm_updates
        if not isinstance(skill_list, list):
            return
        for item in skill_list:
            if isinstance(item, dict):
                to_key = item.get("to_key", "")
                to_name = item.get("to_name", "").lower()
                if to_key in id_to_remaps:
                    for name_match, new_id in id_to_remaps[to_key]:
                        if name_match in to_name or to_name in name_match:
                            item["to_key"] = new_id
                            spm_updates += 1
                            break

    def walk_mapping(obj):
        if isinstance(obj, dict):
            for key, val in obj.items():
                if key in ("required_skills", "preferred_skills", "skills_to_acquire",
                           "transferable_skills", "core_skills"):
                    update_skill_list(val)
                elif key == "career_levels" and isinstance(val, dict):
                    for level_val in val.values():
                        if isinstance(level_val, dict):
                            for sk in ("required_skills", "preferred_skills"):
                                if sk in level_val:
                                    update_skill_list(level_val[sk])
                elif key == "career_transition_paths" and isinstance(val, list):
                    for path_item in val:
                        if isinstance(path_item, dict):
                            update_skill_list(path_item.get("skills_to_acquire", []))
                            update_skill_list(path_item.get("transferable_skills", []))
                else:
                    walk_mapping(val)
        elif isinstance(obj, list):
            for item in obj:
                walk_mapping(item)

    for prof_data in mappings.values():
        walk_mapping(prof_data)

    save_json(ONTOLOGY_DIR / "skills.json", skills)
    save_json(ONTOLOGY_DIR / "skill_profession_mappings.json", spm)
    report("Task 1", "Skills reassigned new IDs", len(remap))
    report("Task 1", "SPM references updated", spm_updates)


# ─── TASK 2: Deduplicate singular/plural profession keys ─────────────────────

def task2_dedup_profession_keys():
    print("\n=== Task 2: Deduplicate Singular/Plural Profession Keys ===")
    spm = load_json(ONTOLOGY_DIR / "skill_profession_mappings.json")
    p2i = load_json(ONTOLOGY_DIR / "profession_to_industries.json")
    i2p = load_json(ONTOLOGY_DIR / "industry_to_professions.json")
    profs = load_json(ONTOLOGY_DIR / "professions.json")

    def pluralize(word):
        if word.endswith("y") and not word.endswith("ey"):
            return word[:-1] + "ies"
        if word.endswith(("s", "x", "ch", "sh")):
            return word + "es"
        return word + "s"

    # Collect all profession keys
    all_keys = set()
    spm_keys = set(spm.get("mappings", {}).keys())
    p2i_keys = set(p2i.get("mappings", {}).keys())
    all_keys.update(spm_keys)
    all_keys.update(p2i_keys)

    # Find pairs
    pairs = []
    seen = set()
    for key in sorted(all_keys):
        if key in seen:
            continue
        p = pluralize(key)
        if p in all_keys and p != key:
            pairs.append((key, p))
            seen.add(key)
            seen.add(p)

    if not pairs:
        print("  No singular/plural pairs found (already fixed).")
        report("Task 2", "Profession pairs deduplicated", 0)
        return

    # Pick global canonical (richer entry wins)
    def richness(data, key, mappings_key):
        m = data.get(mappings_key, {})
        entry = m.get(key)
        if not entry:
            return 0
        return len(json.dumps(entry))

    global_remap = {}
    for singular, plural in pairs:
        sing_total = richness(spm, singular, "mappings") + richness(p2i, singular, "mappings")
        plur_total = richness(spm, plural, "mappings") + richness(p2i, plural, "mappings")
        if sing_total >= plur_total:
            global_remap[plural] = singular
        else:
            global_remap[singular] = plural

    # Apply to SPM
    spm_actions = 0
    spm_mappings = spm.get("mappings", {})
    for dup_key, canonical_key in global_remap.items():
        if dup_key in spm_mappings and canonical_key in spm_mappings:
            del spm_mappings[dup_key]
            spm_actions += 1
        elif dup_key in spm_mappings:
            spm_mappings[canonical_key] = spm_mappings.pop(dup_key)
            spm_actions += 1

    # Apply to P2I
    p2i_actions = 0
    p2i_mappings = p2i.get("mappings", {})
    for dup_key, canonical_key in global_remap.items():
        if dup_key in p2i_mappings and canonical_key in p2i_mappings:
            del p2i_mappings[dup_key]
            p2i_actions += 1
        elif dup_key in p2i_mappings:
            p2i_mappings[canonical_key] = p2i_mappings.pop(dup_key)
            p2i_actions += 1

    # Update I2P to_key references
    i2p_updates = 0
    for ind_val in i2p.values():
        if not isinstance(ind_val, dict):
            continue
        prof_opps = ind_val.get("profession_opportunities", {})
        if isinstance(prof_opps, dict):
            for subcat_val in prof_opps.values():
                if isinstance(subcat_val, dict):
                    for prof in subcat_val.get("professions", []):
                        if isinstance(prof, dict):
                            tk = prof.get("to_key", "")
                            if tk in global_remap:
                                prof["to_key"] = global_remap[tk]
                                i2p_updates += 1

    save_json(ONTOLOGY_DIR / "skill_profession_mappings.json", spm)
    save_json(ONTOLOGY_DIR / "profession_to_industries.json", p2i)
    save_json(ONTOLOGY_DIR / "industry_to_professions.json", i2p)
    save_json(ONTOLOGY_DIR / "professions.json", profs)
    report("Task 2", "Pairs deduplicated", len(pairs))
    report("Task 2", "SPM keys fixed", spm_actions)
    report("Task 2", "P2I keys fixed", p2i_actions)
    report("Task 2", "I2P to_key refs updated", i2p_updates)


# ─── TASK 3: Fix synonym collisions ──────────────────────────────────────────

def task3_fix_synonym_collisions():
    print("\n=== Task 3: Fix Synonym Collisions ===")
    profs = load_json(ONTOLOGY_DIR / "professions.json")

    removals = [
        # (search_path_substring, synonyms_to_remove)
        ("security_guards", ["cybersecurity engineer", "infosec engineer"]),
        ("managers", ["devops engineer"]),  # top-level managers synonyms
        # Building architects - remove IT terms
    ]

    # Track all synonym removals
    total_removed = 0

    def walk_and_fix(data, path=""):
        nonlocal total_removed
        if isinstance(data, dict):
            # Check if this is a subcategory with synonyms
            if "synonyms" in data and isinstance(data["synonyms"], list):
                syns = data["synonyms"]
                original_len = len(syns)

                # Remove specific collisions based on context
                lower_syns = [s.lower() for s in syns]

                # Security guards should not have cybersecurity/infosec
                if "security_guards" in path or ("security" in path and "guard" in str(data.get("canonical_name", "")).lower()):
                    data["synonyms"] = [s for s in syns if s.lower() not in ("cybersecurity engineer", "infosec engineer")]

                # Top-level managers should not have devops engineer
                elif path.endswith("/managers") or (path.count("/") == 1 and "managers" in path):
                    if "devops engineer" in lower_syns:
                        data["synonyms"] = [s for s in syns if s.lower() != "devops engineer"]

                # Building architects should not have IT terms
                elif "architect" in path and any(x in str(data.get("description", "")).lower() for x in ("building", "structure")):
                    data["synonyms"] = [s for s in syns if s.lower() not in ("implementation engineer", "solutions architect")]

                # Cloud architects — remove solutions architect + implementation engineer (dedicated entries exist)
                elif "cloud_architects" in path:
                    data["synonyms"] = [s for s in syns if s.lower() not in ("solutions architect", "implementation engineer")]

                # Software developers/web developers/software analysts — remove developer advocate/devrel
                # Only keep in developer_advocates entry
                elif "developer_advocates" not in path and any(x in path for x in ("software_developers", "web_developers", "software_analysts")):
                    data["synonyms"] = [s for s in syns if s.lower() not in ("developer advocate", "developer relations", "devrel")]

                # technical_architect stub — remove solutions architect, enterprise architect
                elif "technical_architect" in path and data.get("status") == "stub":
                    data["synonyms"] = [s for s in syns if s.lower() not in ("solutions architect", "enterprise architect")]

                removed = original_len - len(data["synonyms"])
                total_removed += removed

            for key, val in data.items():
                if isinstance(val, dict):
                    walk_and_fix(val, f"{path}/{key}")

    walk_and_fix(profs)

    # Also check for synonyms appearing in 3+ subcategories
    synonym_locations = defaultdict(list)

    def collect_synonyms(data, path=""):
        if isinstance(data, dict):
            if "synonyms" in data and isinstance(data["synonyms"], list):
                for s in data["synonyms"]:
                    synonym_locations[s.lower()].append(path)
            for key, val in data.items():
                if isinstance(val, dict):
                    collect_synonyms(val, f"{path}/{key}")

    collect_synonyms(profs)
    flagged = {s: locs for s, locs in synonym_locations.items() if len(locs) >= 3}

    save_json(ONTOLOGY_DIR / "professions.json", profs)
    report("Task 3", "Wrong synonyms removed", total_removed)
    report("Task 3", "Synonyms in 3+ subcategories (flagged)", len(flagged))

    if flagged:
        print("  Flagged for review (3+ occurrences):")
        for s, locs in sorted(flagged.items(), key=lambda x: -len(x[1]))[:10]:
            print(f"    \"{s}\" in {len(locs)} locations")


# ─── TASK 4: Fix phantom industry keys ───────────────────────────────────────

def task4_fix_phantom_industry_keys():
    print("\n=== Task 4: Fix Phantom Industry Keys ===")
    industries = load_json(ONTOLOGY_DIR / "industries.json")
    p2i = load_json(ONTOLOGY_DIR / "profession_to_industries.json")
    i2p = load_json(ONTOLOGY_DIR / "industry_to_professions.json")

    # Build set of ALL valid industry keys (top-level + subcategories)
    valid_keys = set()
    ind_data = industries.get("industries", {})
    for key, val in ind_data.items():
        valid_keys.add(key)
        if isinstance(val, dict):
            subcats = val.get("subcategories", {})
            if isinstance(subcats, dict):
                valid_keys.update(subcats.keys())

    # Manual mapping for known phantom keys that have obvious correct targets
    MANUAL_REMAP = {
        "defense_technology": "aerospace",
        "defense_software": "aerospace",
        "defense": "aerospace",
        "cybersec": "cybersecurity",
        "cybersecurity_gov": "cybersecurity",
        "cybersecurity_transformation": "cybersecurity",
        "infosec": "cybersecurity",
        "information_security": "cybersecurity",
        "biomanufacturing": "biotechnology",
        "biopharma": "biotechnology",
        "pharmaceutical": "biotechnology",
        "pharma": "biotechnology",
        "government_digital": "government",
        "government_tech": "government",
        "govtech": "government",
        "gov_tech": "government",
        "creator_economy": "creator_economy_digital",
        "fintech_banking": "fintech",
        "financial_technology": "fintech",
        "agritech": "agtech",
        "agricultural_tech": "agtech",
        "edtech": "edtech",
        "ed_tech": "edtech",
        "healthtech": "digital_health",
        "health_tech": "digital_health",
        "ecommerce": "ecommerce",
        "e_commerce": "ecommerce",
        "renewable_energy": "clean_energy",
        "clean_tech": "clean_energy",
        "cleantech": "clean_energy",
        "electric_vehicles": "electric_vehicle_manufacturing",
        "ev_technology": "ev_battery_technology",
        "real_estate_tech": "proptech",
        "food_technology": "food_tech",
        "music_tech": "music_technology",
    }

    # Find best match for a phantom key (strict threshold)
    def best_match(phantom: str, valid: Set[str]) -> Tuple[str, float]:
        # Check manual mapping first
        if phantom in MANUAL_REMAP:
            target = MANUAL_REMAP[phantom]
            if target in valid:
                return target, 1.0

        best_key = ""
        best_score = 0.0
        for vk in valid:
            score = SequenceMatcher(None, phantom, vk).ratio()
            if score > best_score:
                best_score = score
                best_key = vk
        return best_key, best_score

    # Fix P2I phantom keys
    p2i_mappings = p2i.get("mappings", {})
    p2i_remapped = 0
    p2i_removed = 0
    remap_log = []

    for prof_key, prof_val in p2i_mappings.items():
        if not isinstance(prof_val, dict):
            continue
        dist = prof_val.get("industry_distribution", {})
        for list_key in ("primary_industries", "secondary_industries"):
            entries = dist.get(list_key, [])
            if not isinstance(entries, list):
                continue
            to_remove = []
            for i, entry in enumerate(entries):
                if not isinstance(entry, dict):
                    continue
                tk = entry.get("to_key", "")
                if tk and tk not in valid_keys:
                    match, score = best_match(tk, valid_keys)
                    if score >= 0.85:
                        entry["to_key"] = match
                        p2i_remapped += 1
                        remap_log.append(f"  {tk} -> {match} (score={score:.2f})")
                    else:
                        to_remove.append(i)
                        p2i_removed += 1
            # Remove in reverse order
            for i in reversed(to_remove):
                entries.pop(i)

    # Fix I2P — top-level keys that are phantom
    i2p_remapped = 0
    i2p_removed = 0
    keys_to_fix = [(k, v) for k, v in i2p.items() if k != "schema_metadata" and k not in valid_keys]

    for phantom_key, val in keys_to_fix:
        match, score = best_match(phantom_key, valid_keys)
        if score >= 0.85:
            if match in i2p:
                existing = i2p[match]
                if isinstance(existing, dict) and isinstance(val, dict):
                    existing_opps = existing.get("profession_opportunities", {})
                    new_opps = val.get("profession_opportunities", {})
                    for ok, ov in new_opps.items():
                        if ok not in existing_opps:
                            existing_opps[ok] = ov
                    existing["profession_opportunities"] = existing_opps
            else:
                i2p[match] = val
            del i2p[phantom_key]
            i2p_remapped += 1
            remap_log.append(f"  i2p key: {phantom_key} -> {match} (score={score:.2f})")
        else:
            del i2p[phantom_key]
            i2p_removed += 1

    save_json(ONTOLOGY_DIR / "profession_to_industries.json", p2i)
    save_json(ONTOLOGY_DIR / "industry_to_professions.json", i2p)
    report("Task 4", "P2I phantom keys remapped", p2i_remapped)
    report("Task 4", "P2I phantom keys removed", p2i_removed)
    report("Task 4", "I2P phantom keys remapped", i2p_remapped)
    report("Task 4", "I2P phantom keys removed", i2p_removed)

    if remap_log:
        print("  Remappings applied:")
        for line in remap_log[:30]:
            print(f"    {line}")
        if len(remap_log) > 30:
            print(f"    ... and {len(remap_log) - 30} more")


# ─── TASK 5: Normalize employment_share in P2I ───────────────────────────────

def task5_normalize_p2i_shares():
    print("\n=== Task 5: Normalize Employment Shares in P2I ===")
    p2i = load_json(ONTOLOGY_DIR / "profession_to_industries.json")
    mappings = p2i.get("mappings", {})

    normalized_count = 0
    for prof_key, prof_val in mappings.items():
        if not isinstance(prof_val, dict):
            continue
        dist = prof_val.get("industry_distribution", {})
        if not isinstance(dist, dict):
            continue

        # Collect all shares
        all_entries = []
        for list_key in ("primary_industries", "secondary_industries"):
            entries = dist.get(list_key, [])
            if isinstance(entries, list):
                all_entries.extend(entries)

        if not all_entries:
            continue

        total_share = sum(
            e.get("employment_share", 0) for e in all_entries if isinstance(e, dict)
        )

        # Normalize if not close to 1.0
        if total_share > 0 and abs(total_share - 1.0) > 0.05:
            for entry in all_entries:
                if isinstance(entry, dict) and "employment_share" in entry:
                    entry["employment_share"] = round(entry["employment_share"] / total_share, 4)
            normalized_count += 1

    save_json(ONTOLOGY_DIR / "profession_to_industries.json", p2i)
    report("Task 5", "P2I professions normalized", normalized_count)


# ─── TASK 6: Normalize employment_share in I2P ───────────────────────────────

def task6_normalize_i2p_shares():
    print("\n=== Task 6: Normalize Employment Shares in I2P ===")
    i2p = load_json(ONTOLOGY_DIR / "industry_to_professions.json")

    normalized_count = 0
    for ind_key, ind_val in i2p.items():
        if ind_key == "schema_metadata" or not isinstance(ind_val, dict):
            continue
        prof_opps = ind_val.get("profession_opportunities", {})
        if not isinstance(prof_opps, dict):
            continue

        # Collect all profession entries with employment_share
        all_entries = []
        for subcat_val in prof_opps.values():
            if isinstance(subcat_val, dict):
                profs_list = subcat_val.get("professions", [])
                if isinstance(profs_list, list):
                    all_entries.extend(
                        e for e in profs_list if isinstance(e, dict) and "employment_share" in e
                    )

        if not all_entries:
            continue

        total_share = sum(e.get("employment_share", 0) for e in all_entries)

        if total_share > 0 and abs(total_share - 1.0) > 0.05:
            for entry in all_entries:
                entry["employment_share"] = round(entry["employment_share"] / total_share, 4)
            normalized_count += 1

    save_json(ONTOLOGY_DIR / "industry_to_professions.json", i2p)
    report("Task 6", "I2P industries normalized", normalized_count)


# ─── TASK 7: Fix skills.json synonym errors ──────────────────────────────────

def task7_fix_skill_synonyms():
    print("\n=== Task 7: Fix Skill Synonym Errors ===")
    skills = load_json(ONTOLOGY_DIR / "skills.json")

    fixes = 0

    def find_skill(data, target_id):
        categories = data.get("categories", {})
        for cat_key, cat_val in categories.items():
            for sub_key, sub_val in cat_val.get("subcategories", {}).items():
                for i, skill in enumerate(sub_val.get("skills", [])):
                    if skill.get("id") == target_id:
                        return skill, (cat_key, sub_key, i)
        return None, None

    def find_skill_by_name(data, name):
        categories = data.get("categories", {})
        for cat_key, cat_val in categories.items():
            for sub_key, sub_val in cat_val.get("subcategories", {}).items():
                for skill in sub_val.get("skills", []):
                    if skill.get("name", "").lower() == name.lower():
                        return skill
        return None

    # Fix 1: Remove "NoSQL" from SQL (SK015) synonyms
    sql_skill, sql_path = find_skill(skills, "SK015")
    if sql_skill:
        syns = sql_skill.get("synonyms", [])
        new_syns = [s for s in syns if s.lower() != "nosql"]
        if len(new_syns) < len(syns):
            sql_skill["synonyms"] = new_syns
            fixes += 1
            print("  Removed 'NoSQL' from SQL (SK015) synonyms")

    # Fix 2: Remove "C" and "C language" from C++ (SK007) synonyms
    cpp_skill, cpp_path = find_skill(skills, "SK007")
    if cpp_skill:
        syns = cpp_skill.get("synonyms", [])
        new_syns = [s for s in syns if s.lower() not in ("c", "c language")]
        if len(new_syns) < len(syns):
            cpp_skill["synonyms"] = new_syns
            fixes += 1
            print("  Removed 'C'/'C language' from C++ (SK007) synonyms")

    # Create separate "C" skill if it doesn't exist
    c_skill = find_skill_by_name(skills, "C")
    if not c_skill:
        # Find max numeric ID
        max_n = 0
        for cat_val in skills.get("categories", {}).values():
            for sub_val in cat_val.get("subcategories", {}).values():
                for skill in sub_val.get("skills", []):
                    sid = skill.get("id", "")
                    if sid.startswith("SK") and sid[2:].isdigit():
                        max_n = max(max_n, int(sid[2:]))

        new_c_skill = {
            "id": f"SK{max_n + 1:04d}",
            "name": "C",
            "type": "technical",
            "synonyms": ["C language", "C programming", "ANSI C"],
            "description": "Low-level systems programming language",
            "proficiency_levels": ["basic", "intermediate", "advanced", "expert"]
        }

        # Add to the same subcategory as C++
        if cpp_path:
            cat_key, sub_key, _ = cpp_path
            skills["categories"][cat_key]["subcategories"][sub_key]["skills"].append(new_c_skill)
            fixes += 1
            print(f"  Created 'C' skill entry ({new_c_skill['id']})")

    # Fix 3: Remove "pandas" from Python (SK001) synonyms
    py_skill, py_path = find_skill(skills, "SK001")
    if py_skill:
        syns = py_skill.get("synonyms", [])
        new_syns = [s for s in syns if s.lower() != "pandas"]
        if len(new_syns) < len(syns):
            py_skill["synonyms"] = new_syns
            fixes += 1
            print("  Removed 'pandas' from Python (SK001) synonyms")

    # Ensure pandas exists as its own skill
    pandas_skill = find_skill_by_name(skills, "pandas")
    if not pandas_skill:
        max_n = 0
        for cat_val in skills.get("categories", {}).values():
            for sub_val in cat_val.get("subcategories", {}).values():
                for skill in sub_val.get("skills", []):
                    sid = skill.get("id", "")
                    if sid.startswith("SK") and sid[2:].isdigit():
                        max_n = max(max_n, int(sid[2:]))

        new_pandas = {
            "id": f"SK{max_n + 1:04d}",
            "name": "pandas",
            "type": "technical",
            "synonyms": ["pandas library", "pd", "Python pandas"],
            "description": "Python data manipulation and analysis library",
            "proficiency_levels": ["basic", "intermediate", "advanced", "expert"]
        }

        # Add to data science / analytics subcategory if it exists, else same as Python
        added = False
        for cat_key, cat_val in skills.get("categories", {}).items():
            for sub_key, sub_val in cat_val.get("subcategories", {}).items():
                if "data" in sub_key.lower() and ("science" in sub_key.lower() or "analytics" in sub_key.lower()):
                    sub_val.get("skills", []).append(new_pandas)
                    added = True
                    break
            if added:
                break

        if not added and py_path:
            cat_key, sub_key, _ = py_path
            skills["categories"][cat_key]["subcategories"][sub_key]["skills"].append(new_pandas)
            added = True

        if added:
            fixes += 1
            print(f"  Created 'pandas' skill entry ({new_pandas['id']})")

    save_json(ONTOLOGY_DIR / "skills.json", skills)
    report("Task 7", "Skill synonym fixes applied", fixes)


# ─── TASK 8: Add missing Dutch database_locations ─────────────────────────────

def task8_add_dutch_locations():
    print("\n=== Task 8: Add Missing Dutch Database Locations ===")
    locations = load_json(ONTOLOGY_DIR / "locations.json")

    # Query Supabase for Dutch locations
    supabase_url = os.getenv("SUPABASE_URL")
    supabase_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY") or os.getenv("SUPABASE_ANON_KEY")

    if not supabase_url or not supabase_key:
        print("  WARNING: No Supabase credentials — skipping DB query")
        report("Task 8", "Dutch locations added", 0)
        return

    headers = {"apikey": supabase_key, "Authorization": f"Bearer {supabase_key}"}

    db_locations = set()
    for table in ("companies", "jobs"):
        for pattern in ("*Netherlands*", "*Holland*"):
            try:
                r = requests.get(
                    f"{supabase_url}/rest/v1/{table}?select=location&location=ilike.{pattern}&limit=1000",
                    headers=headers, timeout=15
                )
                if r.status_code == 200:
                    for row in r.json():
                        loc = row.get("location", "")
                        if loc and "netherlands" in loc.lower():
                            db_locations.add(loc)
            except Exception:
                pass

    # Filter out non-Netherlands entries
    db_locations = {loc for loc in db_locations if "netherlands" in loc.lower() and "michigan" not in loc.lower()}

    # Get existing locations
    nl = locations.get("locations", {}).get("netherlands", {})
    if not nl:
        print("  WARNING: Netherlands entry not found in locations.json")
        report("Task 8", "Dutch locations added", 0)
        return

    existing = set()
    regions = nl.get("regions", {})
    for rv in regions.values():
        existing.update(rv.get("database_locations", []))
    existing.update(nl.get("country_mapping", {}).get("database_locations", []))

    missing = db_locations - existing

    if not missing:
        print(f"  All {len(db_locations)} DB locations already covered.")
        report("Task 8", "Dutch locations added", 0)
        return

    # Region mapping based on province
    province_to_region = {
        "north holland": "amsterdam_region",
        "noord-holland": "amsterdam_region",
        "south holland": "rotterdam_region",
        "zuid-holland": "rotterdam_region",
        "utrecht": "utrecht_region",
        "north brabant": "eindhoven_region",
        "noord-brabant": "eindhoven_region",
        "gelderland": "east_netherlands",
        "overijssel": "east_netherlands",
        "flevoland": "east_netherlands",
        "groningen": "north_netherlands",
        "friesland": "north_netherlands",
        "drenthe": "north_netherlands",
        "limburg": "south_netherlands",
        "zeeland": "south_netherlands",
    }

    added = 0
    for loc in sorted(missing):
        loc_lower = loc.lower()
        assigned = False

        # Try to match by province name in the location string
        for province, region_key in province_to_region.items():
            if province in loc_lower:
                if region_key not in regions:
                    regions[region_key] = {"canonical_name": region_key.replace("_", " ").title(), "database_locations": [], "synonyms": []}
                regions[region_key].setdefault("database_locations", []).append(loc)
                assigned = True
                added += 1
                break

        if not assigned:
            # Try city-based matching
            if any(x in loc_lower for x in ("amsterdam", "haarlem", "almere", "hilversum")):
                regions.setdefault("amsterdam_region", {"database_locations": []}).setdefault("database_locations", []).append(loc)
            elif any(x in loc_lower for x in ("rotterdam", "the hague", "den haag", "delft", "leiden")):
                regions.setdefault("rotterdam_region", {"database_locations": []}).setdefault("database_locations", []).append(loc)
            elif any(x in loc_lower for x in ("utrecht", "amersfoort")):
                regions.setdefault("utrecht_region", {"database_locations": []}).setdefault("database_locations", []).append(loc)
            elif any(x in loc_lower for x in ("eindhoven", "tilburg", "breda", "'s-hertogenbosch", "den bosch")):
                regions.setdefault("eindhoven_region", {"database_locations": []}).setdefault("database_locations", []).append(loc)
            else:
                # Generic Netherlands catch-all in country_mapping
                nl.setdefault("country_mapping", {}).setdefault("database_locations", []).append(loc)
            added += 1

    save_json(ONTOLOGY_DIR / "locations.json", locations)
    report("Task 8", "Dutch locations added", added)
    print(f"  {len(db_locations)} total DB locations, {len(existing)} already existed, {added} new added")


# ─── TASK 9: Fix metadata counts ─────────────────────────────────────────────

def task9_fix_metadata():
    print("\n=== Task 9: Fix Metadata Counts ===")
    fixes = 0

    # Education: total_fields
    edu = load_json(ONTOLOGY_DIR / "education.json")
    fields = edu.get("fields", {})
    broad_count = len(fields)
    narrow_count = 0
    for bv in fields.values():
        if isinstance(bv, dict):
            subcats = bv.get("subcategories", {})
            if isinstance(subcats, dict):
                narrow_count += len(subcats)
    actual_total = broad_count + narrow_count
    meta = edu.get("schema_metadata", {})
    if meta.get("total_fields") != actual_total:
        old = meta.get("total_fields")
        meta["total_fields"] = actual_total
        meta["total_broad_fields"] = broad_count
        meta["total_narrow_fields"] = narrow_count
        meta["total_detailed_fields"] = 0
        save_json(ONTOLOGY_DIR / "education.json", edu)
        fixes += 1
        print(f"  education.json: total_fields {old} -> {actual_total}")

    # Career levels: total_levels
    cl = load_json(ONTOLOGY_DIR / "career_levels.json")
    tracks = cl.get("career_tracks", {})
    ic_count = len(tracks.get("individual_contributor", {}).get("levels", {}))
    mgmt_count = len(tracks.get("management", {}).get("levels", {}))
    actual_levels = ic_count + mgmt_count
    cl_meta = cl.get("schema_metadata", {})
    if cl_meta.get("total_levels") != actual_levels:
        old = cl_meta.get("total_levels")
        cl_meta["total_levels"] = actual_levels
        save_json(ONTOLOGY_DIR / "career_levels.json", cl)
        fixes += 1
        print(f"  career_levels.json: total_levels {old} -> {actual_levels}")

    # P2I: total_mappings
    p2i = load_json(ONTOLOGY_DIR / "profession_to_industries.json")
    actual_mappings = len(p2i.get("mappings", {}))
    p2i_meta = p2i.get("schema_metadata", {})
    if p2i_meta.get("total_mappings") != actual_mappings:
        old = p2i_meta.get("total_mappings")
        p2i_meta["total_mappings"] = actual_mappings
        save_json(ONTOLOGY_DIR / "profession_to_industries.json", p2i)
        fixes += 1
        print(f"  profession_to_industries.json: total_mappings {old} -> {actual_mappings}")

    report("Task 9", "Metadata fields corrected", fixes)


# ─── MAIN ────────────────────────────────────────────────────────────────────

def main():
    print("=" * 60)
    print("  PHASE 1: Mechanical Ontology Fixes")
    print("=" * 60)

    if DRY_RUN:
        print("\n  [DRY RUN MODE — no files will be written]\n")

    task1_dedup_skill_ids()
    task2_dedup_profession_keys()
    task3_fix_synonym_collisions()
    task4_fix_phantom_industry_keys()
    task5_normalize_p2i_shares()
    task6_normalize_i2p_shares()
    task7_fix_skill_synonyms()
    task8_add_dutch_locations()
    task9_fix_metadata()

    # Summary table
    print("\n" + "=" * 60)
    print("  SUMMARY")
    print("=" * 60)
    print(f"  {'Task':<12} {'Detail':<45} {'Count':>6}")
    print(f"  {'-'*12} {'-'*45} {'-'*6}")
    for row in SUMMARY:
        print(f"  {row['task']:<12} {row['detail']:<45} {row['count']:>6}")
    print("=" * 60)

    if DRY_RUN:
        print("\n  [DRY RUN] No files written.")
    else:
        print("\n  All files written successfully.")


if __name__ == "__main__":
    main()
