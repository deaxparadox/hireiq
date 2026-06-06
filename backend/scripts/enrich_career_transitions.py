#!/usr/bin/env python3
"""
Career Transition Path Enrichment
===================================

Loads the existing career_transition_paths from skill_profession_mappings.json,
audits current coverage, proposes new transitions for uncovered professions
based on skill overlap (Jaccard similarity), and writes back IN-PLACE.

This script is APPEND-ONLY:
  - Existing transitions are NEVER deleted or modified.
  - Only new transitions are added for professions that had zero transitions.

Target: raise from_profession coverage from ~44% toward 80%+.

Usage:
  cd backend && source venv/bin/activate
  python scripts/enrich_career_transitions.py               # full run
  python scripts/enrich_career_transitions.py --dry-run      # audit only, no write
  python scripts/enrich_career_transitions.py --threshold 0.3 --max-per-prof 5
"""

import argparse
import json
import logging
import sys
import time
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Set, Tuple

# ---------------------------------------------------------------------------
BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("enrich_transitions")

ONTOLOGY_DIR = BACKEND_DIR / "ontologies"
SPM_PATH = ONTOLOGY_DIR / "skill_profession_mappings.json"
PROFESSIONS_PATH = ONTOLOGY_DIR / "professions.json"

# Valid difficulty levels (from existing data)
VALID_DIFFICULTIES = {"easy", "moderate", "hard"}
# Valid transition times (from existing data)
VALID_TIMES = {"3-6 months", "6-12 months", "12-18 months"}


# ===================================================================
# PART 1: Load & Audit
# ===================================================================

def load_professions_keys() -> Set[str]:
    """Extract all leaf profession keys from professions.json."""
    with open(PROFESSIONS_PATH) as f:
        data = json.load(f)

    profs_data = data.get("professions", {})
    keys = set()

    for _cat_key, cat_val in profs_data.items():
        if not isinstance(cat_val, dict):
            continue
        subcats = cat_val.get("subcategories", {})
        if subcats:
            for sub_key in subcats:
                keys.add(sub_key)
        elif "canonical_name" in cat_val:
            keys.add(_cat_key)

    return keys


def load_profession_canonical_names() -> Dict[str, str]:
    """Map profession key -> canonical_name for readable output."""
    with open(PROFESSIONS_PATH) as f:
        data = json.load(f)

    profs_data = data.get("professions", {})
    names = {}

    for _cat_key, cat_val in profs_data.items():
        if not isinstance(cat_val, dict):
            continue
        subcats = cat_val.get("subcategories", {})
        if subcats:
            for sub_key, sub_val in subcats.items():
                if isinstance(sub_val, dict):
                    names[sub_key] = sub_val.get("canonical_name", sub_key)
        elif "canonical_name" in cat_val:
            names[_cat_key] = cat_val["canonical_name"]

    return names


def load_skill_profession_mappings() -> Dict[str, Set[str]]:
    """
    Load skill sets per profession from skill_profession_mappings.json.

    Returns dict: profession_key -> set of skill slugs (e.g. python, sql, ...).
    Skills are aggregated across all career levels and skill types
    (required, preferred, nice_to_have, emerging).
    """
    with open(SPM_PATH) as f:
        data = json.load(f)

    mappings = data.get("mappings", {})
    prof_skills: Dict[str, Set[str]] = {}

    for prof_key, prof_data in mappings.items():
        skills: Set[str] = set()
        career_levels = prof_data.get("career_levels", {})
        for _level_key, level_data in career_levels.items():
            if not isinstance(level_data, dict):
                continue
            for skill_type in [
                "required_skills", "preferred_skills",
                "nice_to_have_skills", "emerging_skills",
            ]:
                skill_list = level_data.get(skill_type, [])
                if isinstance(skill_list, list):
                    for s in skill_list:
                        if isinstance(s, dict):
                            sk = s.get("to_key") or s.get("skill_id")
                            if sk:
                                skills.add(sk)
        prof_skills[prof_key] = skills

    return prof_skills


def load_existing_transitions(data: dict) -> Tuple[List[dict], Set[str]]:
    """
    Load existing transitions and return (transition_list, covered_from_set).
    """
    ctp = data.get("career_transition_paths", {})
    transitions = ctp.get("transitions", [])
    covered = set(t["from_profession"] for t in transitions)
    return transitions, covered


def audit_coverage(
    all_profs: Set[str],
    covered: Set[str],
    prof_skills: Dict[str, Set[str]],
) -> Set[str]:
    """
    Print audit stats and return the set of uncovered professions
    that also have skill mappings (candidates for enrichment).
    """
    uncovered = all_profs - covered
    # Only enrich professions that have skill data (needed for Jaccard)
    enrichable = {p for p in uncovered if len(prof_skills.get(p, set())) >= 2}
    unenrichable = uncovered - enrichable

    log.info("=" * 60)
    log.info("CAREER TRANSITION COVERAGE AUDIT")
    log.info("=" * 60)
    log.info(f"  Total professions in ontology:     {len(all_profs)}")
    log.info(f"  Professions with transitions:      {len(covered)} ({len(covered)/len(all_profs)*100:.1f}%)")
    log.info(f"  Professions WITHOUT transitions:   {len(uncovered)} ({len(uncovered)/len(all_profs)*100:.1f}%)")
    log.info(f"  Enrichable (have ≥2 skills):       {len(enrichable)}")
    log.info(f"  Unenrichable (0-1 skills):         {len(unenrichable)}")
    if unenrichable:
        log.info(f"    Examples: {sorted(list(unenrichable))[:10]}")
    log.info("=" * 60)

    return enrichable


# ===================================================================
# PART 2: Propose Transitions via Skill Overlap (Jaccard)
# ===================================================================

def jaccard_similarity(set_a: Set[str], set_b: Set[str]) -> float:
    """Compute Jaccard similarity: |A ∩ B| / |A ∪ B|."""
    if not set_a or not set_b:
        return 0.0
    intersection = len(set_a & set_b)
    union = len(set_a | set_b)
    return intersection / union if union > 0 else 0.0


def compute_overlap_percentage(source_skills: Set[str], target_skills: Set[str]) -> int:
    """
    Compute skill overlap percentage as done in existing transitions:
    what % of source skills transfer to the target role.
    """
    if not source_skills:
        return 0
    overlap = len(source_skills & target_skills)
    return round((overlap / len(source_skills)) * 100)


def determine_difficulty(jaccard: float) -> str:
    """Map Jaccard similarity to difficulty label."""
    if jaccard >= 0.5:
        return "easy"
    elif jaccard >= 0.3:
        return "moderate"
    else:
        return "hard"


def determine_transition_time(jaccard: float) -> str:
    """Map Jaccard similarity to typical transition time."""
    if jaccard >= 0.5:
        return "3-6 months"
    elif jaccard >= 0.3:
        return "6-12 months"
    else:
        return "12-18 months"


def compute_skills_to_acquire(
    source_skills: Set[str], target_skills: Set[str]
) -> List[str]:
    """Skills the source profession needs to learn for the target."""
    gap = sorted(target_skills - source_skills)
    # Cap at 10 skills to acquire (keeps the list practical)
    return gap[:10]


def propose_transitions(
    uncovered: Set[str],
    all_profs: Set[str],
    prof_skills: Dict[str, Set[str]],
    existing_transitions: List[dict],
    threshold: float = 0.15,
    max_per_prof: int = 3,
) -> List[dict]:
    """
    For each uncovered profession, find top candidates by Jaccard similarity
    and propose transition entries.

    Args:
        uncovered: profession keys that need transitions
        all_profs: all valid profession keys
        prof_skills: profession -> skill set mapping
        existing_transitions: current transition list (to avoid dupes)
        threshold: minimum Jaccard similarity to propose a transition
        max_per_prof: maximum transitions per uncovered profession

    Returns:
        List of new transition dicts matching the existing schema.
    """
    # Build set of existing (from, to) pairs for dedup
    existing_pairs = set(
        (t["from_profession"], t["to_profession"]) for t in existing_transitions
    )

    # All professions with skills as potential targets
    target_profs = {
        k: v for k, v in prof_skills.items()
        if len(v) >= 2 and k in all_profs
    }

    new_transitions: List[dict] = []
    stats = {"proposed": 0, "skipped_low_jaccard": 0, "skipped_self": 0, "skipped_dupe": 0}

    total = len(uncovered)
    for idx, source_key in enumerate(sorted(uncovered)):
        if (idx + 1) % 50 == 0:
            log.info(f"  Processing {idx+1}/{total}...")

        source_skills = prof_skills.get(source_key, set())
        if len(source_skills) < 2:
            continue

        # Compute Jaccard against all targets
        candidates: List[Tuple[str, float]] = []
        for target_key, target_skills in target_profs.items():
            if target_key == source_key:
                stats["skipped_self"] += 1
                continue
            if (source_key, target_key) in existing_pairs:
                stats["skipped_dupe"] += 1
                continue

            jacc = jaccard_similarity(source_skills, target_skills)
            if jacc >= threshold:
                candidates.append((target_key, jacc))
            else:
                stats["skipped_low_jaccard"] += 1

        # Sort by Jaccard descending, take top N
        candidates.sort(key=lambda x: x[1], reverse=True)
        top = candidates[:max_per_prof]

        for target_key, jacc in top:
            target_skills_set = prof_skills.get(target_key, set())
            overlap_pct = compute_overlap_percentage(source_skills, target_skills_set)
            skills_to_acquire = compute_skills_to_acquire(source_skills, target_skills_set)
            difficulty = determine_difficulty(jacc)
            transition_time = determine_transition_time(jacc)

            new_transitions.append({
                "from_profession": source_key,
                "to_profession": target_key,
                "skill_overlap_percentage": overlap_pct,
                "skills_to_acquire": skills_to_acquire,
                "typical_transition_time": transition_time,
                "difficulty": difficulty,
            })
            stats["proposed"] += 1

    log.info(f"Proposal stats: {stats}")
    return new_transitions


# ===================================================================
# PART 3: Validate & Write Back
# ===================================================================

def validate_transitions(
    new_transitions: List[dict],
    existing_transitions: List[dict],
    all_profs: Set[str],
    prof_skills: Dict[str, Set[str]],
) -> Tuple[List[dict], List[str]]:
    """
    Validate proposed transitions. Returns (valid, warnings).

    Checks:
    - No duplicate (from, to) pairs (within new + existing combined)
    - from_profession and to_profession are valid profession keys
    - difficulty is one of the valid values
    - typical_transition_time is one of the valid values
    - skill_overlap_percentage is 0-100
    - skills_to_acquire contains valid skill IDs
    """
    existing_pairs = set(
        (t["from_profession"], t["to_profession"]) for t in existing_transitions
    )

    # Collect all known skill IDs
    all_skill_ids = set()
    for skills in prof_skills.values():
        all_skill_ids.update(skills)

    valid: List[dict] = []
    warnings: List[str] = []
    seen_new_pairs: Set[Tuple[str, str]] = set()

    for t in new_transitions:
        pair = (t["from_profession"], t["to_profession"])

        # Dedup check
        if pair in existing_pairs:
            warnings.append(f"SKIP duplicate with existing: {pair}")
            continue
        if pair in seen_new_pairs:
            warnings.append(f"SKIP duplicate within new: {pair}")
            continue

        # Valid profession keys
        if t["from_profession"] not in all_profs:
            warnings.append(f"SKIP invalid from_profession: {t['from_profession']}")
            continue
        if t["to_profession"] not in all_profs:
            warnings.append(f"SKIP invalid to_profession: {t['to_profession']}")
            continue

        # Valid difficulty
        if t.get("difficulty") not in VALID_DIFFICULTIES:
            warnings.append(f"SKIP invalid difficulty '{t.get('difficulty')}' for {pair}")
            continue

        # Valid transition time
        if t.get("typical_transition_time") not in VALID_TIMES:
            warnings.append(f"SKIP invalid time '{t.get('typical_transition_time')}' for {pair}")
            continue

        # Valid overlap percentage
        pct = t.get("skill_overlap_percentage", -1)
        if not (0 <= pct <= 100):
            warnings.append(f"SKIP invalid overlap {pct} for {pair}")
            continue

        # Validate skills_to_acquire (warn but don't skip if some are unknown)
        unknown_skills = [
            sk for sk in t.get("skills_to_acquire", [])
            if sk not in all_skill_ids
        ]
        if unknown_skills:
            warnings.append(f"WARN unknown skills in {pair}: {unknown_skills[:3]}")

        valid.append(t)
        seen_new_pairs.add(pair)

    return valid, warnings


def write_back(
    spm_data: dict,
    existing_transitions: List[dict],
    new_transitions: List[dict],
) -> None:
    """
    Write enriched transitions back to skill_profession_mappings.json in-place.
    Append-only: existing transitions preserved, new ones appended.
    """
    combined = existing_transitions + new_transitions
    spm_data["career_transition_paths"]["transitions"] = combined

    # Update schema_metadata timestamp
    from datetime import datetime
    spm_data["schema_metadata"]["last_updated"] = datetime.now().isoformat()

    with open(SPM_PATH, "w") as f:
        json.dump(spm_data, f, indent=2, ensure_ascii=False)

    log.info(f"Wrote {len(combined)} transitions to {SPM_PATH.name}")
    log.info(f"  (existing: {len(existing_transitions)}, new: {len(new_transitions)})")


# ===================================================================
# PART 4: Main
# ===================================================================

def main():
    parser = argparse.ArgumentParser(
        description="Enrich career transition paths via skill overlap (Jaccard)"
    )
    parser.add_argument(
        "--dry-run", action="store_true",
        help="Audit only, don't write changes"
    )
    parser.add_argument(
        "--threshold", type=float, default=0.15,
        help="Minimum Jaccard similarity (default: 0.15)"
    )
    parser.add_argument(
        "--max-per-prof", type=int, default=3,
        help="Max transitions per uncovered profession (default: 3)"
    )
    args = parser.parse_args()

    t0 = time.time()
    log.info("Career Transition Enrichment starting...")

    # Step 1: Load data
    log.info("Loading professions...")
    all_profs = load_professions_keys()

    log.info("Loading skill-profession mappings...")
    prof_skills = load_skill_profession_mappings()

    log.info("Loading existing transitions...")
    with open(SPM_PATH) as f:
        spm_data = json.load(f)
    existing_transitions, covered = load_existing_transitions(spm_data)

    # Step 2: Audit
    enrichable = audit_coverage(all_profs, covered, prof_skills)

    if not enrichable:
        log.info("No professions to enrich. Exiting.")
        return

    # Step 3: Propose new transitions
    log.info(f"\nProposing transitions (threshold={args.threshold}, max={args.max_per_prof})...")
    new_transitions = propose_transitions(
        uncovered=enrichable,
        all_profs=all_profs,
        prof_skills=prof_skills,
        existing_transitions=existing_transitions,
        threshold=args.threshold,
        max_per_prof=args.max_per_prof,
    )

    # Step 4: Validate
    log.info(f"\nValidating {len(new_transitions)} proposed transitions...")
    valid, warnings = validate_transitions(
        new_transitions, existing_transitions, all_profs, prof_skills,
    )

    if warnings:
        for w in warnings[:20]:
            log.warning(w)
        if len(warnings) > 20:
            log.warning(f"... and {len(warnings) - 20} more warnings")

    # Step 5: Report
    new_from_keys = set(t["from_profession"] for t in valid)
    final_covered = covered | new_from_keys
    final_coverage = len(final_covered) / len(all_profs) * 100

    log.info("")
    log.info("=" * 60)
    log.info("ENRICHMENT SUMMARY")
    log.info("=" * 60)
    log.info(f"  Existing transitions:    {len(existing_transitions)}")
    log.info(f"  New valid transitions:   {len(valid)}")
    log.info(f"  Total after enrichment:  {len(existing_transitions) + len(valid)}")
    log.info(f"  Coverage before:         {len(covered)}/{len(all_profs)} ({len(covered)/len(all_profs)*100:.1f}%)")
    log.info(f"  Coverage after:          {len(final_covered)}/{len(all_profs)} ({final_coverage:.1f}%)")
    log.info(f"  New professions covered: {len(new_from_keys)}")
    still_uncovered = all_profs - final_covered
    log.info(f"  Still uncovered:         {len(still_uncovered)}")
    if still_uncovered:
        log.info(f"    Examples: {sorted(list(still_uncovered))[:10]}")
    log.info("=" * 60)

    # Step 6: Write (unless dry-run)
    if args.dry_run:
        log.info("\n--dry-run mode: no changes written.")
        log.info(f"Would add {len(valid)} transitions.")
    else:
        if not valid:
            log.info("No valid transitions to add.")
            return
        write_back(spm_data, existing_transitions, valid)
        log.info(f"\nDone in {time.time() - t0:.1f}s")


if __name__ == "__main__":
    main()
