#!/usr/bin/env python3
"""
Skill ↔ Profession Coverage Enrichment
========================================

Focused enrichment that wires professions with 0 skill edges to their
most semantically similar skills, and orphan skills (0 profession edges)
to their most relevant professions.

Uses rich text signatures (name + description + synonyms + category)
with sentence-transformers (MiniLM) for matching.

Output:
  ontologies/skill_profession_mappings.enriched2.json

Usage:
  cd backend && source venv/bin/activate
  python scripts/enrich_skill_profession_coverage.py
  python scripts/enrich_skill_profession_coverage.py --dry-run
  python scripts/enrich_skill_profession_coverage.py --threshold 0.42
  python scripts/enrich_skill_profession_coverage.py --max-per-prof 8
"""

import argparse
import copy
import json
import logging
import sys
import time
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Set, Tuple

import numpy as np

# ---------------------------------------------------------------------------
BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from core.ontology_cache import get_ontology_cache          # noqa: E402
from core.knowledge_graph import (                          # noqa: E402
    get_knowledge_graph,
    build_knowledge_graph,
    compute_coverage_stats,
    KnowledgeGraph,
    EdgeType,
)
from core.embeddings import get_embedding_generator          # noqa: E402

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("enrich_sp")

ONTOLOGY_DIR = BACKEND_DIR / "ontologies"


# ===================================================================
# 1. TEXT SIGNATURE BUILDERS
# ===================================================================

def build_profession_signatures(cache) -> Dict[str, str]:
    """Build rich text signatures for professions.

    Includes canonical_name, description, synonyms, and parent category
    for stronger semantic matching.
    """
    sigs: Dict[str, str] = {}
    for key, data in cache.profession_taxonomy.get("professions", {}).items():
        if not isinstance(data, dict):
            continue
        parts = [data.get("canonical_name", key)]
        desc = data.get("description", "")
        if desc:
            parts.append(desc)
        syns = data.get("synonyms", [])
        if syns:
            parts.append(", ".join(syns[:10]))
        parent = data.get("parent_profession", "")
        if parent:
            parts.append(f"category: {parent}")
        sigs[key] = " | ".join(parts)
    return sigs


def build_skill_signatures(cache) -> Tuple[Dict[str, str], Dict[str, Dict]]:
    """Build rich text signatures for skills.

    Returns:
        (sigs, skill_meta) where skill_meta maps skill_id -> {name, category, ...}
    """
    sigs: Dict[str, str] = {}
    meta: Dict[str, Dict] = {}

    for cat_key, cat_data in cache.skills.get("categories", {}).items():
        if not isinstance(cat_data, dict):
            continue
        cat_name = cat_data.get("name", cat_key)
        for subcat_key, subcat_data in cat_data.get("subcategories", {}).items():
            if not isinstance(subcat_data, dict):
                continue
            subcat_name = subcat_data.get("name", subcat_key)
            for skill in subcat_data.get("skills", []):
                if not isinstance(skill, dict):
                    continue
                sid = skill.get("id", "")
                if not sid or sid in sigs:
                    continue

                parts = [skill.get("name", sid)]
                desc = skill.get("description", "")
                if desc:
                    parts.append(desc)
                syns = skill.get("synonyms", [])
                if syns:
                    parts.append(", ".join(syns[:8]))
                related = skill.get("related_skills", [])
                if related:
                    parts.append("related: " + ", ".join(related[:5]))
                # Include category context for better matching
                parts.append(f"field: {cat_name}, {subcat_name}")

                sigs[sid] = " | ".join(parts)
                meta[sid] = {
                    "name": skill.get("name", sid),
                    "category": cat_key,
                    "subcategory": subcat_key,
                    "type": skill.get("type", ""),
                }

    return sigs, meta


# ===================================================================
# 2. REVERSE INDEX BUILDER
# ===================================================================

def build_existing_links(cache) -> Tuple[Dict[str, Set[str]], Dict[str, Set[str]]]:
    """Build prof->skills and skill->profs from existing mappings.

    Returns:
        (prof_to_skills, skill_to_profs)
    """
    prof_to_skills: Dict[str, Set[str]] = defaultdict(set)
    skill_to_profs: Dict[str, Set[str]] = defaultdict(set)

    for prof_key, prof_data in cache.skill_profession_mappings.get(
        "mappings", {}
    ).items():
        if not isinstance(prof_data, dict):
            continue
        for _lvl, lvl_data in prof_data.get("career_levels", {}).items():
            if not isinstance(lvl_data, dict):
                continue
            for list_key in ("required_skills", "preferred_skills",
                             "nice_to_have_skills"):
                for entry in lvl_data.get(list_key, []):
                    if not isinstance(entry, dict):
                        continue
                    sk = entry.get("to_key", "")
                    if sk:
                        prof_to_skills[prof_key].add(sk)
                        skill_to_profs[sk].add(prof_key)

    return dict(prof_to_skills), dict(skill_to_profs)


# ===================================================================
# 3. EMBEDDING + MATCHING
# ===================================================================

def batch_embed(sigs: Dict[str, str], label: str) -> Dict[str, np.ndarray]:
    """Embed all signatures, return key->embedding dict."""
    emb_gen = get_embedding_generator()
    keys = list(sigs.keys())
    texts = [sigs[k] for k in keys]
    log.info("Embedding %d %s signatures ...", len(texts), label)
    embeddings = emb_gen.generate_embeddings_batch(texts)
    result: Dict[str, np.ndarray] = {}
    for k, e in zip(keys, embeddings):
        if e is not None:
            result[k] = e
    return result


def find_top_matches(
    query_key: str,
    query_emb: np.ndarray,
    candidate_embs: Dict[str, np.ndarray],
    exclude_keys: Set[str],
    top_k: int,
    threshold: float,
) -> List[Tuple[str, float]]:
    """Find top-K candidates above threshold, excluding already-linked."""
    scores: List[Tuple[str, float]] = []
    for cand_key, cand_emb in candidate_embs.items():
        if cand_key in exclude_keys:
            continue
        sim = float(
            np.dot(query_emb, cand_emb)
            / (np.linalg.norm(query_emb) * np.linalg.norm(cand_emb) + 1e-9)
        )
        if sim >= threshold:
            scores.append((cand_key, sim))
    scores.sort(key=lambda x: x[1], reverse=True)
    return scores[:top_k]


# ===================================================================
# 4. ENRICHMENT LOGIC
# ===================================================================

def enrich_professions_without_skills(
    prof_sigs: Dict[str, str],
    skill_embs: Dict[str, np.ndarray],
    skill_meta: Dict[str, Dict],
    prof_to_skills: Dict[str, Set[str]],
    prof_embs: Dict[str, np.ndarray],
    threshold: float,
    max_per_prof: int,
) -> Dict[str, List[Dict]]:
    """Find skills for professions that currently have zero skill edges.

    Returns: { prof_key: [ {to_key, to_name, similarity, ...}, ... ] }
    """
    # Professions with no skills in the mapping
    profs_without = [
        pk for pk in prof_sigs
        if pk not in prof_to_skills or len(prof_to_skills[pk]) == 0
    ]
    log.info("Professions with 0 skill edges: %d / %d",
             len(profs_without), len(prof_sigs))

    new_links: Dict[str, List[Dict]] = {}
    total = 0

    for pk in profs_without:
        p_emb = prof_embs.get(pk)
        if p_emb is None:
            continue
        matches = find_top_matches(
            pk, p_emb, skill_embs,
            exclude_keys=set(),
            top_k=max_per_prof,
            threshold=threshold,
        )
        if not matches:
            continue

        entries = []
        for sk, sim in matches:
            sm = skill_meta.get(sk, {})
            entries.append({
                "to_key": sk,
                "to_name": sm.get("name", sk),
                "min_proficiency": "basic",
                "importance": "medium",
                "weight": None,
                "_similarity": round(sim, 4),
            })
        new_links[pk] = entries
        total += len(entries)

    log.info("Proposed %d new skill links for %d previously-empty professions",
             total, len(new_links))
    return new_links


def enrich_orphan_skills(
    skill_sigs: Dict[str, str],
    prof_embs: Dict[str, np.ndarray],
    prof_sigs: Dict[str, str],
    skill_to_profs: Dict[str, Set[str]],
    skill_embs: Dict[str, np.ndarray],
    skill_meta: Dict[str, Dict],
    threshold: float,
    max_per_skill: int,
) -> Dict[str, List[Dict]]:
    """Find professions for skills that currently have zero profession edges.

    Returns: { prof_key: [ {to_key, to_name, similarity, ...}, ... ] }
    grouped by profession for merging.
    """
    orphan_skills = [
        sk for sk in skill_sigs
        if sk not in skill_to_profs or len(skill_to_profs[sk]) == 0
    ]
    log.info("Skills with 0 profession edges: %d / %d",
             len(orphan_skills), len(skill_sigs))

    # Group by profession for easier merging
    new_links: Dict[str, List[Dict]] = defaultdict(list)
    total = 0

    for sk in orphan_skills:
        s_emb = skill_embs.get(sk)
        if s_emb is None:
            continue
        matches = find_top_matches(
            sk, s_emb, prof_embs,
            exclude_keys=set(),
            top_k=max_per_skill,
            threshold=threshold,
        )
        sm = skill_meta.get(sk, {})
        for prof_key, sim in matches:
            new_links[prof_key].append({
                "to_key": sk,
                "to_name": sm.get("name", sk),
                "min_proficiency": "basic",
                "importance": "medium",
                "weight": None,
                "_similarity": round(sim, 4),
            })
            total += 1

    log.info("Proposed %d new profession links for %d orphan skills "
             "(across %d professions)",
             total, len(orphan_skills), len(new_links))
    return dict(new_links)


# ===================================================================
# 5. JSON MERGER
# ===================================================================

def merge_into_spm(
    original: Dict,
    prof_links: Dict[str, List[Dict]],
    orphan_links: Dict[str, List[Dict]],
    prof_sigs: Dict[str, str],
) -> Tuple[Dict, int, int]:
    """Merge new skill entries into skill_profession_mappings.

    Adds as preferred_skills at IC2 level. Deduplicates against existing.
    Returns (enriched_dict, prof_enriched_count, orphan_enriched_count).
    """
    enriched = copy.deepcopy(original)
    mappings = enriched.setdefault("mappings", {})

    prof_count = 0
    orphan_count = 0

    # Merge both sources — prof_links first, then orphan_links
    all_sources = [
        (prof_links, "prof"),
        (orphan_links, "orphan"),
    ]

    for source_links, source_label in all_sources:
        for prof_key, skill_entries in source_links.items():
            # Create profession entry if missing
            if prof_key not in mappings:
                prof_name = prof_sigs.get(prof_key, prof_key).split(" | ")[0]
                mappings[prof_key] = {
                    "canonical_name": prof_name,
                    "profession_id": "",
                    "isco_code": "",
                    "career_levels": {},
                }

            levels = mappings[prof_key].setdefault("career_levels", {})
            ic2 = levels.setdefault("IC2", {
                "level_name": mappings[prof_key].get(
                    "canonical_name", prof_key
                ),
                "required_skills": [],
                "preferred_skills": [],
                "nice_to_have_skills": [],
            })
            preferred = ic2.setdefault("preferred_skills", [])

            # Collect all existing skill IDs at this profession (all levels)
            existing_sks: Set[str] = set()
            for _lvl, lvl_data in mappings[prof_key].get(
                "career_levels", {}
            ).items():
                if not isinstance(lvl_data, dict):
                    continue
                for list_key in ("required_skills", "preferred_skills",
                                 "nice_to_have_skills"):
                    for entry in lvl_data.get(list_key, []):
                        if isinstance(entry, dict):
                            existing_sks.add(entry.get("to_key", ""))

            for se in skill_entries:
                if se["to_key"] in existing_sks:
                    continue
                # Strip internal fields before writing
                clean = {k: v for k, v in se.items() if not k.startswith("_")}
                preferred.append(clean)
                existing_sks.add(se["to_key"])
                if source_label == "prof":
                    prof_count += 1
                else:
                    orphan_count += 1

    return enriched, prof_count, orphan_count


# ===================================================================
# 6. COVERAGE REPORT
# ===================================================================

def rebuild_kg_with_spm(spm_path: Path) -> KnowledgeGraph:
    """Build a KG using the enriched SPM file."""
    cache = get_ontology_cache()
    orig = cache.skill_profession_mappings
    try:
        with open(spm_path) as f:
            cache.skill_profession_mappings = json.load(f)
        return build_knowledge_graph(cache)
    finally:
        cache.skill_profession_mappings = orig


def print_comparison(before: Dict, after: Dict) -> None:
    """Print focused before/after for skill↔profession metrics."""
    print("\n" + "=" * 68)
    print("  SKILL ↔ PROFESSION COVERAGE — BEFORE vs AFTER")
    print("=" * 68)

    pb = before["profession_coverage"]
    pa = after["profession_coverage"]
    sb = before["skill_coverage"]
    sa = after["skill_coverage"]

    rows = [
        ("Professions with skills",
         pb["with_skills_pct"], pa["with_skills_pct"],
         pb["with_skills_count"], pa["with_skills_count"]),
        ("Skills with professions",
         sb["with_professions_pct"], sa["with_professions_pct"],
         sb["with_professions_count"], sa["with_professions_count"]),
    ]

    for label, bpct, apct, bcnt, acnt in rows:
        delta = apct - bpct
        arrow = "▲" if delta > 0 else ("▼" if delta < 0 else "=")
        print(f"  {label:30s}  {bpct:5.1f}% ({bcnt:4d})  →  "
              f"{apct:5.1f}% ({acnt:4d})  {arrow} {abs(delta):.1f}%")

    # Also show other metrics for completeness
    print()
    print("  Other coverage (unchanged):")
    for key, label in [
        ("with_industries_pct", "Professions with industries"),
        ("with_education_pct", "Professions with education"),
        ("with_transitions_pct", "Professions with transitions"),
    ]:
        bv = before["profession_coverage"][key]
        av = after["profession_coverage"][key]
        print(f"    {label:30s}  {bv:5.1f}%  →  {av:5.1f}%")

    print()


# ===================================================================
# 7. MAIN
# ===================================================================

def main():
    parser = argparse.ArgumentParser(
        description="Enrich skill ↔ profession coverage via semantic similarity",
    )
    parser.add_argument(
        "--dry-run", action="store_true",
        help="Report proposals only — do not write files",
    )
    parser.add_argument(
        "--threshold", type=float, default=0.40,
        help="Cosine similarity threshold (default: 0.40)",
    )
    parser.add_argument(
        "--max-per-prof", type=int, default=10,
        help="Max skills to add per profession (default: 10)",
    )
    parser.add_argument(
        "--max-per-skill", type=int, default=5,
        help="Max professions to link per orphan skill (default: 5)",
    )
    args = parser.parse_args()

    t0 = time.perf_counter()

    # --- Load ---
    log.info("Loading ontology cache ...")
    cache = get_ontology_cache()

    log.info("Building baseline KG ...")
    kg_before = get_knowledge_graph()
    stats_before = compute_coverage_stats(kg_before)

    # --- Build signatures ---
    log.info("Building text signatures ...")
    prof_sigs = build_profession_signatures(cache)
    skill_sigs, skill_meta = build_skill_signatures(cache)
    log.info("  Professions: %d, Skills: %d", len(prof_sigs), len(skill_sigs))

    # --- Build reverse index ---
    prof_to_skills, skill_to_profs = build_existing_links(cache)
    log.info("  Existing links: %d professions with skills, %d skills with professions",
             len(prof_to_skills), len(skill_to_profs))

    # --- Embed ---
    log.info("Generating embeddings ...")
    prof_embs = batch_embed(prof_sigs, "profession")
    skill_embs = batch_embed(skill_sigs, "skill")

    # --- Enrich ---
    log.info("=" * 60)
    log.info("PASS 1: Professions with 0 skills → find matching skills")
    prof_links = enrich_professions_without_skills(
        prof_sigs, skill_embs, skill_meta, prof_to_skills, prof_embs,
        threshold=args.threshold,
        max_per_prof=args.max_per_prof,
    )

    log.info("PASS 2: Orphan skills → find matching professions")
    orphan_links = enrich_orphan_skills(
        skill_sigs, prof_embs, prof_sigs, skill_to_profs, skill_embs,
        skill_meta,
        threshold=args.threshold,
        max_per_skill=args.max_per_skill,
    )

    # --- Summary ---
    prof_total = sum(len(v) for v in prof_links.values())
    orphan_total = sum(len(v) for v in orphan_links.values())

    print("\n" + "=" * 68)
    print("  PROPOSAL SUMMARY")
    print("=" * 68)
    print(f"  Pass 1 — professions with 0 skills:  {len(prof_links):>4d} professions, "
          f"{prof_total:>5d} new skill links")
    print(f"  Pass 2 — orphan skills:               "
          f"{orphan_total:>5d} new profession links "
          f"(across {len(orphan_links)} professions)")
    print(f"  Similarity threshold:                 {args.threshold:.2f}")
    print(f"  Max skills per profession:            {args.max_per_prof}")
    print(f"  Max professions per orphan skill:     {args.max_per_skill}")

    if args.dry_run:
        # Show a few sample proposals
        print("\n  Sample proposals (Pass 1 — professions getting skills):")
        for pk, entries in list(prof_links.items())[:5]:
            p_name = prof_sigs[pk].split(" | ")[0]
            skills_str = ", ".join(
                f"{e['to_name']}({e['_similarity']:.2f})" for e in entries[:4]
            )
            print(f"    {p_name}: {skills_str}")

        log.info("--dry-run: no files written.")
        elapsed = time.perf_counter() - t0
        log.info("Done in %.1f seconds.", elapsed)
        return

    # --- Merge and write ---
    log.info("Merging into enriched JSON ...")
    with open(ONTOLOGY_DIR / "skill_profession_mappings.json") as f:
        original = json.load(f)

    enriched, p_count, o_count = merge_into_spm(
        original, prof_links, orphan_links, prof_sigs,
    )

    out_path = ONTOLOGY_DIR / "skill_profession_mappings.enriched2.json"
    with open(out_path, "w") as f:
        json.dump(enriched, f, indent=2, ensure_ascii=False)

    print(f"\n  Written: skill_profession_mappings.enriched2.json")
    print(f"    +{p_count} skill links (from empty professions)")
    print(f"    +{o_count} profession links (from orphan skills)")

    # --- After stats ---
    log.info("Rebuilding KG with enriched data ...")
    kg_after = rebuild_kg_with_spm(out_path)
    stats_after = compute_coverage_stats(kg_after)

    print_comparison(stats_before, stats_after)

    elapsed = time.perf_counter() - t0
    log.info("Done in %.1f seconds.", elapsed)


if __name__ == "__main__":
    main()
