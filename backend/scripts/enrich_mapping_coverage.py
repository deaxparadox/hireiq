#!/usr/bin/env python3
"""
Mapping Coverage Enrichment Script
===================================

Semi-automatic enrichment that raises coverage stats across all taxonomy
mappings using semantic similarity (sentence-transformers / MiniLM).

What it enriches (additive only — never deletes or modifies existing entries):
  1. skill_profession_mappings.json  — skills with 0 profession links
  2. education_to_professions.json   — under-linked education ↔ profession pairs
  3. education_to_industries.json    — under-linked education ↔ industry pairs
  4. industry_to_professions.json    — sparse industries with few professions
  5. profession_to_industries.json   — corresponding reverse links
  6. career_transition_paths         — professions with 0 transitions (via skill overlap)

Output files (written alongside originals for manual review):
  ontologies/skill_profession_mappings.enriched.json
  ontologies/education_to_professions.enriched.json
  ontologies/education_to_industries.enriched.json
  ontologies/industry_to_professions.enriched.json
  ontologies/profession_to_industries.enriched.json

Usage:
  cd backend && source venv/bin/activate
  python scripts/enrich_mapping_coverage.py
  python scripts/enrich_mapping_coverage.py --dry-run        # report only, no file writes
  python scripts/enrich_mapping_coverage.py --threshold 0.75  # adjust similarity cutoff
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
# Path setup — ensure backend/ is importable
# ---------------------------------------------------------------------------
BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from core.ontology_cache import get_ontology_cache          # noqa: E402
from core.knowledge_graph import (                          # noqa: E402
    get_knowledge_graph,
    compute_coverage_stats,
    build_knowledge_graph,
    KnowledgeGraph,
)
from core.embeddings import get_embedding_generator          # noqa: E402

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("enrich")

ONTOLOGY_DIR = BACKEND_DIR / "ontologies"


# ===================================================================
# 1. INDEX BUILDERS — read-only over OntologyCache
# ===================================================================

def _text_sig(canonical_name: str, description: str = "",
              synonyms: list = None) -> str:
    """Build a text signature for embedding from available fields."""
    parts = [canonical_name]
    if description:
        parts.append(description)
    if synonyms:
        parts.append(", ".join(synonyms[:8]))
    return " | ".join(parts)


def build_text_signatures(cache) -> Dict[str, Dict[str, str]]:
    """Build text signatures for every taxonomy node.

    Returns:
        {
            "profession": { "software_engineer": "Software Engineer | ...", ... },
            "industry":   { "information": "Information | ...", ... },
            "education":  { "computer_science": "Computer Science | ...", ... },
            "skill":      { "python": "Python | ...", ... },
        }
    """
    sigs: Dict[str, Dict[str, str]] = {
        "profession": {},
        "industry": {},
        "education": {},
        "skill": {},
    }

    # Professions
    for key, data in cache.profession_taxonomy.get("professions", {}).items():
        if not isinstance(data, dict):
            continue
        sigs["profession"][key] = _text_sig(
            data.get("canonical_name", key),
            data.get("description", ""),
            data.get("synonyms", []),
        )

    # Industries
    for key, data in cache.industry_taxonomy.get("industries", {}).items():
        if not isinstance(data, dict):
            continue
        sigs["industry"][key] = _text_sig(
            data.get("canonical_name", key),
            data.get("description", ""),
            data.get("synonyms", []),
        )

    # Education fields
    for key, data in cache.education_taxonomy.get("fields", {}).items():
        if not isinstance(data, dict):
            continue
        sigs["education"][key] = _text_sig(
            data.get("canonical_name", key),
            data.get("description", ""),
            data.get("synonyms", []),
        )

    # Skills
    for cat_data in cache.skills.get("categories", {}).values():
        if not isinstance(cat_data, dict):
            continue
        for subcat_data in cat_data.get("subcategories", {}).values():
            if not isinstance(subcat_data, dict):
                continue
            for skill in subcat_data.get("skills", []):
                if not isinstance(skill, dict):
                    continue
                sid = skill.get("id", "")
                if not sid:
                    continue
                sigs["skill"][sid] = _text_sig(
                    skill.get("name", sid),
                    skill.get("description", ""),
                    skill.get("synonyms", []),
                )

    return sigs


def build_reverse_indexes(cache) -> Dict[str, Any]:
    """Build reverse indexes of existing mappings.

    Returns dict with sets:
        prof_to_skills, skill_to_profs,
        prof_to_industries, industry_to_profs,
        edu_to_profs, prof_to_edus,
        edu_to_industries, industry_to_edus,
        prof_with_transitions (set of prof keys that have any transition)
    """
    idx: Dict[str, Any] = {
        "prof_to_skills": defaultdict(set),
        "skill_to_profs": defaultdict(set),
        "prof_to_industries": defaultdict(set),
        "industry_to_profs": defaultdict(set),
        "edu_to_profs": defaultdict(set),
        "prof_to_edus": defaultdict(set),
        "edu_to_industries": defaultdict(set),
        "industry_to_edus": defaultdict(set),
        "prof_with_transitions": set(),
    }

    # skill_profession_mappings → prof_to_skills / skill_to_profs
    for prof_key, prof_data in cache.skill_profession_mappings.get(
        "mappings", {}
    ).items():
        if not isinstance(prof_data, dict):
            continue
        for _lvl_key, lvl_data in prof_data.get("career_levels", {}).items():
            if not isinstance(lvl_data, dict):
                continue
            for list_key in ("required_skills", "preferred_skills",
                             "nice_to_have_skills"):
                for skill_entry in lvl_data.get(list_key, []):
                    if not isinstance(skill_entry, dict):
                        continue
                    sk = skill_entry.get("to_key", "")
                    if sk:
                        idx["prof_to_skills"][prof_key].add(sk)
                        idx["skill_to_profs"][sk].add(prof_key)

    # profession_to_industries
    for prof_key, prof_data in cache.profession_to_industry.get(
        "mappings", {}
    ).items():
        if not isinstance(prof_data, dict):
            continue
        dist = prof_data.get("industry_distribution", {})
        for tier in ("primary_industries", "secondary_industries"):
            for ind in dist.get(tier, []):
                if isinstance(ind, dict) and ind.get("to_key"):
                    idx["prof_to_industries"][prof_key].add(ind["to_key"])

    # industry_to_professions
    for ind_key, ind_data in cache.industry_to_profession.get(
        "mappings", {}
    ).items():
        if not isinstance(ind_data, dict):
            continue
        for _cat_key, cat_data in ind_data.get(
            "profession_opportunities", {}
        ).items():
            if not isinstance(cat_data, dict):
                continue
            for prof in cat_data.get("professions", []):
                if isinstance(prof, dict) and prof.get("to_key"):
                    idx["industry_to_profs"][ind_key].add(prof["to_key"])

    # education_to_professions
    for edu_key, edu_data in cache.education_to_profession.get(
        "mappings", {}
    ).items():
        if not isinstance(edu_data, dict):
            continue
        for _pw_key, pw_data in edu_data.get("pathways", {}).items():
            if not isinstance(pw_data, dict):
                continue
            for prof in pw_data.get("professions", []):
                if isinstance(prof, dict) and prof.get("to_key"):
                    idx["edu_to_profs"][edu_key].add(prof["to_key"])
                    idx["prof_to_edus"][prof["to_key"]].add(edu_key)

    # education_to_industries
    for edu_key, edu_data in cache.education_to_industry.get(
        "mappings", {}
    ).items():
        if not isinstance(edu_data, dict):
            continue
        for _pw_key, pw_data in edu_data.get("industry_pathways", {}).items():
            if not isinstance(pw_data, dict):
                continue
            for ind in pw_data.get("industries", []):
                if isinstance(ind, dict) and ind.get("to_key"):
                    idx["edu_to_industries"][edu_key].add(ind["to_key"])
                    idx["industry_to_edus"][ind["to_key"]].add(edu_key)

    # career transitions
    ctp = cache.skill_profession_mappings.get("career_transition_paths", {})
    for t in ctp.get("transitions", []):
        if isinstance(t, dict):
            if t.get("from_profession"):
                idx["prof_with_transitions"].add(t["from_profession"])
            if t.get("to_profession"):
                idx["prof_with_transitions"].add(t["to_profession"])

    return idx


# ===================================================================
# 2. EMBEDDING HELPERS
# ===================================================================

def embed_all(sigs: Dict[str, Dict[str, str]]) -> Dict[str, Dict[str, Any]]:
    """Batch-embed all text signatures.

    Returns:
        { "profession": { key: np.ndarray, ... }, ... }
    """
    emb_gen = get_embedding_generator()
    result: Dict[str, Dict[str, Any]] = {}

    for node_type, key_to_sig in sigs.items():
        keys = list(key_to_sig.keys())
        texts = [key_to_sig[k] for k in keys]
        log.info("Embedding %d %s signatures ...", len(texts), node_type)
        embeddings = emb_gen.generate_embeddings_batch(texts)
        result[node_type] = {}
        for k, emb in zip(keys, embeddings):
            if emb is not None:
                result[node_type][k] = emb

    return result


def top_k_similar(
    query_emb: np.ndarray,
    candidate_embs: Dict[str, np.ndarray],
    exclude: Set[str],
    k: int = 10,
    threshold: float = 0.65,
) -> List[Tuple[str, float]]:
    """Return top-k candidates above threshold, excluding already-linked keys."""
    if query_emb is None:
        return []
    scores: List[Tuple[str, float]] = []
    for cand_key, cand_emb in candidate_embs.items():
        if cand_key in exclude:
            continue
        sim = float(
            np.dot(query_emb, cand_emb)
            / (np.linalg.norm(query_emb) * np.linalg.norm(cand_emb) + 1e-9)
        )
        if sim >= threshold:
            scores.append((cand_key, sim))
    scores.sort(key=lambda x: x[1], reverse=True)
    return scores[:k]


# ===================================================================
# 3. ENRICHMENT GENERATORS — one per mapping type
# ===================================================================

def enrich_skill_profession(
    cache, sigs, embs, rev_idx, threshold: float, max_per_skill: int = 8,
) -> Dict[str, List[Dict]]:
    """Propose new skill→profession links for skills with 0 profession links.

    Returns:
        { prof_key: [ { to_key, to_name, importance, min_proficiency, weight }, ... ] }
        grouped by profession, ready to merge into skill_profession_mappings.
    """
    orphan_skills = [
        sk for sk in sigs["skill"]
        if sk not in rev_idx["skill_to_profs"] or len(rev_idx["skill_to_profs"][sk]) == 0
    ]
    log.info("Skills with 0 profession links: %d / %d",
             len(orphan_skills), len(sigs["skill"]))

    new_links: Dict[str, List[Dict]] = defaultdict(list)
    linked = 0

    for sk in orphan_skills:
        sk_emb = embs["skill"].get(sk)
        if sk_emb is None:
            continue
        # Only consider professions that already have SOME skills
        candidates = {
            k: v for k, v in embs["profession"].items()
            if k in rev_idx["prof_to_skills"]
        }
        matches = top_k_similar(
            sk_emb, candidates, exclude=set(), k=max_per_skill,
            threshold=threshold,
        )
        for prof_key, sim in matches:
            new_links[prof_key].append({
                "to_key": sk,
                "to_name": sigs["skill"][sk].split(" | ")[0],
                "min_proficiency": "basic",
                "importance": "medium",
                "weight": None,
                "_similarity": round(sim, 4),
            })
            linked += 1

    log.info("Proposed %d new skill→profession links across %d professions",
             linked, len(new_links))
    return dict(new_links)


def enrich_education_profession(
    cache, sigs, embs, rev_idx, threshold: float, max_per_edu: int = 5,
) -> List[Dict]:
    """Propose new education→profession links.

    Returns list of { edu_key, prof_key, prof_name, confidence, similarity }.
    """
    # Education fields with 0 profession links
    sparse_edu = [
        ek for ek in sigs["education"]
        if ek not in rev_idx["edu_to_profs"] or len(rev_idx["edu_to_profs"][ek]) == 0
    ]
    # Also include lightly linked ones (< 2 profs)
    light_edu = [
        ek for ek in sigs["education"]
        if ek in rev_idx["edu_to_profs"] and 0 < len(rev_idx["edu_to_profs"][ek]) < 2
    ]
    target_edu = set(sparse_edu + light_edu)

    log.info("Education fields with ≤1 profession links: %d / %d",
             len(target_edu), len(sigs["education"]))

    proposals: List[Dict] = []
    for ek in target_edu:
        edu_emb = embs["education"].get(ek)
        if edu_emb is None:
            continue
        already = rev_idx["edu_to_profs"].get(ek, set())
        matches = top_k_similar(
            edu_emb, embs["profession"], exclude=already,
            k=max_per_edu, threshold=threshold,
        )
        edu_name = sigs["education"][ek].split(" | ")[0]
        for prof_key, sim in matches:
            prof_name = sigs["profession"].get(prof_key, prof_key).split(" | ")[0]
            proposals.append({
                "edu_key": ek,
                "edu_name": edu_name,
                "prof_key": prof_key,
                "prof_name": prof_name,
                "confidence": round(min(sim, 0.95), 2),
                "_similarity": round(sim, 4),
            })

    log.info("Proposed %d new education→profession links", len(proposals))
    return proposals


def enrich_education_industry(
    cache, sigs, embs, rev_idx, threshold: float, max_per_edu: int = 5,
) -> List[Dict]:
    """Propose new education→industry links."""
    sparse_edu = [
        ek for ek in sigs["education"]
        if ek not in rev_idx["edu_to_industries"]
        or len(rev_idx["edu_to_industries"][ek]) == 0
    ]
    light_edu = [
        ek for ek in sigs["education"]
        if ek in rev_idx["edu_to_industries"]
        and 0 < len(rev_idx["edu_to_industries"][ek]) < 2
    ]
    target_edu = set(sparse_edu + light_edu)

    log.info("Education fields with ≤1 industry links: %d / %d",
             len(target_edu), len(sigs["education"]))

    proposals: List[Dict] = []
    for ek in target_edu:
        edu_emb = embs["education"].get(ek)
        if edu_emb is None:
            continue
        already = rev_idx["edu_to_industries"].get(ek, set())
        matches = top_k_similar(
            edu_emb, embs["industry"], exclude=already,
            k=max_per_edu, threshold=threshold,
        )
        edu_name = sigs["education"][ek].split(" | ")[0]
        for ind_key, sim in matches:
            ind_name = sigs["industry"].get(ind_key, ind_key).split(" | ")[0]
            proposals.append({
                "edu_key": ek,
                "edu_name": edu_name,
                "ind_key": ind_key,
                "ind_name": ind_name,
                "relevance": round(min(sim, 0.95), 2),
                "_similarity": round(sim, 4),
            })

    log.info("Proposed %d new education→industry links", len(proposals))
    return proposals


def enrich_industry_profession(
    cache, sigs, embs, rev_idx, threshold: float,
    max_per_industry: int = 8,
) -> List[Dict]:
    """Propose new industry→profession links for sparse industries."""
    sparse_ind = [
        ik for ik in sigs["industry"]
        if ik not in rev_idx["industry_to_profs"]
        or len(rev_idx["industry_to_profs"][ik]) < 3
    ]

    log.info("Industries with <3 profession links: %d / %d",
             len(sparse_ind), len(sigs["industry"]))

    proposals: List[Dict] = []
    for ik in sparse_ind:
        ind_emb = embs["industry"].get(ik)
        if ind_emb is None:
            continue
        already = rev_idx["industry_to_profs"].get(ik, set())
        matches = top_k_similar(
            ind_emb, embs["profession"], exclude=already,
            k=max_per_industry, threshold=threshold,
        )
        ind_name = sigs["industry"].get(ik, ik).split(" | ")[0]
        for prof_key, sim in matches:
            prof_name = sigs["profession"].get(prof_key, prof_key).split(" | ")[0]
            proposals.append({
                "ind_key": ik,
                "ind_name": ind_name,
                "prof_key": prof_key,
                "prof_name": prof_name,
                "confidence": round(min(sim, 0.95), 2),
                "_similarity": round(sim, 4),
            })

    log.info("Proposed %d new industry→profession links", len(proposals))
    return proposals


def enrich_career_transitions(
    cache, sigs, rev_idx, threshold_overlap: float = 0.40,
    max_per_prof: int = 3,
) -> List[Dict]:
    """Propose career transitions for professions with 0 transitions.

    Uses Jaccard overlap of skill sets between professions.
    """
    all_profs_with_skills = {
        k: v for k, v in rev_idx["prof_to_skills"].items() if len(v) >= 3
    }
    uncovered = [
        pk for pk in all_profs_with_skills
        if pk not in rev_idx["prof_with_transitions"]
    ]
    log.info("Professions with skills but no transitions: %d / %d",
             len(uncovered), len(all_profs_with_skills))

    # Pre-compute existing transitions to avoid duplicates
    existing_pairs: Set[Tuple[str, str]] = set()
    ctp = cache.skill_profession_mappings.get("career_transition_paths", {})
    for t in ctp.get("transitions", []):
        if isinstance(t, dict):
            existing_pairs.add(
                (t.get("from_profession", ""), t.get("to_profession", ""))
            )

    proposals: List[Dict] = []
    for src_prof in uncovered:
        src_skills = all_profs_with_skills[src_prof]
        candidates: List[Tuple[str, float, Set[str]]] = []

        for dst_prof, dst_skills in all_profs_with_skills.items():
            if dst_prof == src_prof:
                continue
            if (src_prof, dst_prof) in existing_pairs:
                continue
            intersection = src_skills & dst_skills
            union = src_skills | dst_skills
            jaccard = len(intersection) / len(union) if union else 0
            if jaccard >= threshold_overlap:
                overlap_pct = round(
                    100 * len(intersection) / len(src_skills), 0
                )
                skills_to_acquire = sorted(dst_skills - src_skills)
                candidates.append((dst_prof, overlap_pct, skills_to_acquire))

        # Sort by overlap descending, take top K
        candidates.sort(key=lambda x: x[1], reverse=True)
        for dst_prof, overlap_pct, skills_acq in candidates[:max_per_prof]:
            difficulty = (
                "easy" if overlap_pct >= 70
                else "moderate" if overlap_pct >= 50
                else "hard"
            )
            transition_time = (
                "3-6 months" if overlap_pct >= 70
                else "6-12 months" if overlap_pct >= 50
                else "12-18 months"
            )
            proposals.append({
                "from_profession": src_prof,
                "to_profession": dst_prof,
                "skill_overlap_percentage": int(overlap_pct),
                "skills_to_acquire": skills_acq[:10],
                "typical_transition_time": transition_time,
                "difficulty": difficulty,
            })

    log.info("Proposed %d new career transitions", len(proposals))
    return proposals


# ===================================================================
# 4. JSON WRITERS — merge proposals into deep-copied originals
# ===================================================================

def merge_skill_profession(
    original: Dict, new_links: Dict[str, List[Dict]], sigs: Dict,
) -> Tuple[Dict, int]:
    """Merge new skill entries into skill_profession_mappings.

    Adds new skills as preferred_skills at the IC2 career level.
    Returns (enriched_dict, count_added).
    """
    enriched = copy.deepcopy(original)
    mappings = enriched.setdefault("mappings", {})
    count = 0

    for prof_key, skill_entries in new_links.items():
        if prof_key not in mappings:
            # Create a minimal profession entry
            prof_name = sigs["profession"].get(prof_key, prof_key).split(" | ")[0]
            mappings[prof_key] = {
                "canonical_name": prof_name,
                "profession_id": "",
                "isco_code": "",
                "career_levels": {},
            }

        levels = mappings[prof_key].setdefault("career_levels", {})
        ic2 = levels.setdefault("IC2", {
            "level_name": mappings[prof_key].get("canonical_name", prof_key),
            "required_skills": [],
            "preferred_skills": [],
            "nice_to_have_skills": [],
        })
        preferred = ic2.setdefault("preferred_skills", [])

        # Collect already-present skill IDs at this level to avoid duplicates
        existing_sks: Set[str] = set()
        for list_key in ("required_skills", "preferred_skills",
                         "nice_to_have_skills"):
            for entry in ic2.get(list_key, []):
                if isinstance(entry, dict):
                    existing_sks.add(entry.get("to_key", ""))

        for se in skill_entries:
            if se["to_key"] in existing_sks:
                continue
            # Strip internal-only fields before writing
            clean = {k: v for k, v in se.items() if not k.startswith("_")}
            preferred.append(clean)
            existing_sks.add(se["to_key"])
            count += 1

    return enriched, count


def merge_education_profession(
    original: Dict, proposals: List[Dict],
) -> Tuple[Dict, int]:
    """Merge new education→profession entries."""
    enriched = copy.deepcopy(original)
    mappings = enriched.setdefault("mappings", {})
    count = 0

    for p in proposals:
        ek = p["edu_key"]
        if ek not in mappings:
            mappings[ek] = {
                "canonical_name": p["edu_name"],
                "description": "",
                "confidence": None,
                "pathways": {},
            }

        pathways = mappings[ek].setdefault("pathways", {})
        pw = pathways.setdefault("inferred_links", {
            "canonical_name": "Inferred Links",
            "professions": [],
        })
        profs_list = pw.setdefault("professions", [])

        # Check for duplicates
        existing_keys = {
            pr.get("to_key") for pr in profs_list if isinstance(pr, dict)
        }
        if p["prof_key"] in existing_keys:
            continue

        profs_list.append({
            "profession": p["prof_name"],
            "confidence": p["confidence"],
            "pathway_type": "inferred",
            "entry_level": "bachelors",
            "experience_required": "0-2 years",
            "description": f"Inferred via semantic similarity ({p['_similarity']:.2f})",
            "to_name": p["prof_name"],
            "to_key": p["prof_key"],
            "weight": None,
        })
        count += 1

    return enriched, count


def merge_education_industry(
    original: Dict, proposals: List[Dict],
) -> Tuple[Dict, int]:
    """Merge new education→industry entries."""
    enriched = copy.deepcopy(original)
    mappings = enriched.setdefault("mappings", {})
    count = 0

    for p in proposals:
        ek = p["edu_key"]
        if ek not in mappings:
            mappings[ek] = {
                "canonical_name": p["edu_name"],
                "description": "",
                "confidence": 0.7,
                "industry_pathways": {},
            }

        pathways = mappings[ek].setdefault("industry_pathways", {})
        pw = pathways.setdefault("inferred_links", {
            "category_name": "Inferred Links",
            "industries": [],
        })
        ind_list = pw.setdefault("industries", [])

        existing_keys = {
            i.get("to_key") for i in ind_list if isinstance(i, dict)
        }
        if p["ind_key"] in existing_keys:
            continue

        ind_list.append({
            "industry": p["ind_name"],
            "relevance": p["relevance"],
            "entry_level": "bachelors",
            "typical_roles": [],
            "description": f"Inferred via semantic similarity ({p['_similarity']:.2f})",
            "to_name": p["ind_name"],
            "to_key": p["ind_key"],
        })
        count += 1

    return enriched, count


def merge_industry_profession(
    original_i2p: Dict, original_p2i: Dict, proposals: List[Dict],
    sigs: Dict,
) -> Tuple[Dict, Dict, int, int]:
    """Merge new industry→profession AND profession→industry entries."""
    enriched_i2p = copy.deepcopy(original_i2p)
    enriched_p2i = copy.deepcopy(original_p2i)
    i2p_mappings = enriched_i2p.setdefault("mappings", {})
    p2i_mappings = enriched_p2i.setdefault("mappings", {})
    i2p_count = 0
    p2i_count = 0

    for p in proposals:
        ik = p["ind_key"]
        pk = p["prof_key"]

        # --- industry_to_professions side ---
        if ik not in i2p_mappings:
            i2p_mappings[ik] = {
                "canonical_name": p["ind_name"],
                "description": "",
                "profession_opportunities": {},
            }
        opps = i2p_mappings[ik].setdefault("profession_opportunities", {})
        cat = opps.setdefault("inferred_roles", {
            "category_name": "Inferred Roles",
            "professions": [],
        })
        profs_list = cat.setdefault("professions", [])

        existing_i2p_keys = {
            pr.get("to_key") for pr in profs_list if isinstance(pr, dict)
        }
        if pk not in existing_i2p_keys:
            profs_list.append({
                "profession": p["prof_name"],
                "demand_level": "medium",
                "growth_trend": "moderate_growth",
                "salary_range": "medium",
                "employment_share": 0.02,
                "entry_paths": [],
                "description": f"Inferred via semantic similarity ({p['_similarity']:.2f})",
                "to_name": p["prof_name"],
                "to_key": pk,
            })
            i2p_count += 1

        # --- profession_to_industries side ---
        if pk not in p2i_mappings:
            prof_name = sigs["profession"].get(pk, pk).split(" | ")[0]
            p2i_mappings[pk] = {
                "canonical_name": prof_name,
                "description": "",
                "industry_distribution": {
                    "primary_industries": [],
                    "secondary_industries": [],
                },
            }
        dist = p2i_mappings[pk].setdefault("industry_distribution", {
            "primary_industries": [],
            "secondary_industries": [],
        })
        secondary = dist.setdefault("secondary_industries", [])

        existing_p2i_keys: Set[str] = set()
        for tier in ("primary_industries", "secondary_industries"):
            for ind in dist.get(tier, []):
                if isinstance(ind, dict):
                    existing_p2i_keys.add(ind.get("to_key", ""))

        if ik not in existing_p2i_keys:
            secondary.append({
                "industry": p["ind_name"],
                "employment_share": 0.02,
                "confidence": p["confidence"],
                "role_type": "specialist",
                "description": f"Inferred via semantic similarity ({p['_similarity']:.2f})",
                "to_name": p["ind_name"],
                "to_key": ik,
            })
            p2i_count += 1

    return enriched_i2p, enriched_p2i, i2p_count, p2i_count


def merge_career_transitions(
    original: Dict, proposals: List[Dict],
) -> Tuple[Dict, int]:
    """Merge new career transitions into skill_profession_mappings."""
    enriched = copy.deepcopy(original)
    ctp = enriched.setdefault("career_transition_paths", {
        "description": "Career transition paths between professions",
        "transitions": [],
    })
    transitions = ctp.setdefault("transitions", [])

    existing_pairs = {
        (t.get("from_profession"), t.get("to_profession"))
        for t in transitions if isinstance(t, dict)
    }

    count = 0
    for p in proposals:
        pair = (p["from_profession"], p["to_profession"])
        if pair in existing_pairs:
            continue
        transitions.append(p)
        existing_pairs.add(pair)
        count += 1

    return enriched, count


# ===================================================================
# 5. COVERAGE REPORT — before / after comparison
# ===================================================================

def rebuild_kg_from_files(
    spm_path: Path, e2p_path: Path, e2i_path: Path,
    i2p_path: Path, p2i_path: Path,
) -> KnowledgeGraph:
    """Build a KG from enriched files by temporarily swapping cache data."""
    cache = get_ontology_cache()

    # Save originals
    orig_spm = cache.skill_profession_mappings
    orig_e2p = cache.education_to_profession
    orig_e2i = cache.education_to_industry
    orig_i2p = cache.industry_to_profession
    orig_p2i = cache.profession_to_industry

    try:
        with open(spm_path) as f:
            cache.skill_profession_mappings = json.load(f)
        with open(e2p_path) as f:
            cache.education_to_profession = json.load(f)
        with open(e2i_path) as f:
            cache.education_to_industry = json.load(f)
        with open(i2p_path) as f:
            cache.industry_to_profession = json.load(f)
        with open(p2i_path) as f:
            cache.profession_to_industry = json.load(f)

        kg = build_knowledge_graph(cache)
        return kg
    finally:
        # Restore originals so singleton stays clean
        cache.skill_profession_mappings = orig_spm
        cache.education_to_profession = orig_e2p
        cache.education_to_industry = orig_e2i
        cache.industry_to_profession = orig_i2p
        cache.profession_to_industry = orig_p2i


def print_coverage_comparison(before: Dict, after: Dict) -> None:
    """Print a side-by-side before/after coverage report."""
    print("\n" + "=" * 72)
    print("  COVERAGE COMPARISON — BEFORE vs AFTER ENRICHMENT")
    print("=" * 72)

    c_b = before["counts"]
    c_a = after["counts"]
    print(f"\n  Totals:  {c_b['total_professions']} profs, "
          f"{c_b['total_industries']} industries, "
          f"{c_b['total_education_fields']} edu, "
          f"{c_b['total_skills']} skills")
    print()

    sections = [
        ("Profession Coverage", "profession_coverage"),
        ("Industry Coverage", "industry_coverage"),
        ("Education Coverage", "education_coverage"),
        ("Skill Coverage", "skill_coverage"),
    ]

    for title, key in sections:
        print(f"  {title}:")
        b = before[key]
        a = after[key]
        for metric in b:
            if metric.endswith("_pct"):
                label = metric.replace("_pct", "").replace("with_", "  with ")
                bv = b[metric]
                av = a[metric]
                delta = av - bv
                arrow = "▲" if delta > 0 else ("▼" if delta < 0 else "=")
                print(f"    {label:30s}  {bv:6.1f}%  →  {av:6.1f}%  "
                      f"({arrow} {abs(delta):.1f}%)")
        print()


# ===================================================================
# 6. MAIN
# ===================================================================

def main():
    parser = argparse.ArgumentParser(
        description="Enrich mapping coverage via semantic similarity",
    )
    parser.add_argument(
        "--dry-run", action="store_true",
        help="Report only — do not write enriched JSON files",
    )
    parser.add_argument(
        "--threshold", type=float, default=0.65,
        help="Cosine similarity threshold (default: 0.65)",
    )
    parser.add_argument(
        "--transition-overlap", type=float, default=0.40,
        help="Jaccard overlap threshold for career transitions (default: 0.40)",
    )
    args = parser.parse_args()

    t0 = time.perf_counter()

    # --- Load data ---
    log.info("Loading ontology cache ...")
    cache = get_ontology_cache()

    log.info("Building before-enrichment KG for baseline stats ...")
    kg_before = get_knowledge_graph()
    stats_before = compute_coverage_stats(kg_before)

    # --- Build indexes ---
    log.info("Building text signatures ...")
    sigs = build_text_signatures(cache)
    log.info("  Professions: %d, Industries: %d, Education: %d, Skills: %d",
             len(sigs["profession"]), len(sigs["industry"]),
             len(sigs["education"]), len(sigs["skill"]))

    log.info("Building reverse indexes ...")
    rev_idx = build_reverse_indexes(cache)

    # --- Embed ---
    log.info("Generating embeddings (this may take a minute on first run) ...")
    embs = embed_all(sigs)

    # --- Compute candidate links ---
    log.info("=" * 60)
    log.info("STEP 1: Skills → Professions")
    new_skill_prof = enrich_skill_profession(
        cache, sigs, embs, rev_idx, threshold=args.threshold,
    )

    log.info("STEP 2: Education → Professions")
    new_edu_prof = enrich_education_profession(
        cache, sigs, embs, rev_idx, threshold=args.threshold,
    )

    log.info("STEP 3: Education → Industries")
    new_edu_ind = enrich_education_industry(
        cache, sigs, embs, rev_idx, threshold=args.threshold,
    )

    log.info("STEP 4: Industries ↔ Professions")
    new_ind_prof = enrich_industry_profession(
        cache, sigs, embs, rev_idx, threshold=args.threshold,
    )

    log.info("STEP 5: Career Transitions")
    new_transitions = enrich_career_transitions(
        cache, sigs, rev_idx,
        threshold_overlap=args.transition_overlap,
    )

    # --- Print proposal summary ---
    print("\n" + "=" * 72)
    print("  ENRICHMENT PROPOSAL SUMMARY")
    print("=" * 72)
    print(f"  New skill→profession links:      "
          f"{sum(len(v) for v in new_skill_prof.values()):>6d}")
    print(f"  New education→profession links:   {len(new_edu_prof):>6d}")
    print(f"  New education→industry links:     {len(new_edu_ind):>6d}")
    print(f"  New industry→profession links:    {len(new_ind_prof):>6d}")
    print(f"  New career transitions:           {len(new_transitions):>6d}")
    print(f"  Similarity threshold:             {args.threshold:.2f}")
    print(f"  Transition overlap threshold:     {args.transition_overlap:.2f}")
    print()

    if args.dry_run:
        log.info("--dry-run: Skipping file writes and after-enrichment stats.")
        elapsed = time.perf_counter() - t0
        log.info("Done in %.1f seconds.", elapsed)
        return

    # --- Merge into deep copies and write enriched files ---
    log.info("Merging proposals into enriched JSON files ...")

    # Load originals from disk (not from cache — to preserve full JSON)
    def _load(name: str) -> Dict:
        with open(ONTOLOGY_DIR / name) as f:
            return json.load(f)

    orig_spm = _load("skill_profession_mappings.json")
    orig_e2p = _load("education_to_professions.json")
    orig_e2i = _load("education_to_industries.json")
    orig_i2p = _load("industry_to_professions.json")
    orig_p2i = _load("profession_to_industries.json")

    # Merge skill→profession + career transitions into SPM
    enriched_spm, sp_count = merge_skill_profession(
        orig_spm, new_skill_prof, sigs,
    )
    enriched_spm, ct_count = merge_career_transitions(
        enriched_spm, new_transitions,
    )

    enriched_e2p, e2p_count = merge_education_profession(
        orig_e2p, new_edu_prof,
    )
    enriched_e2i, e2i_count = merge_education_industry(
        orig_e2i, new_edu_ind,
    )
    enriched_i2p, enriched_p2i, i2p_count, p2i_count = merge_industry_profession(
        orig_i2p, orig_p2i, new_ind_prof, sigs,
    )

    # --- Write enriched files ---
    def _write(name: str, data: Dict) -> Path:
        path = ONTOLOGY_DIR / name
        with open(path, "w") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        return path

    spm_path = _write("skill_profession_mappings.enriched.json", enriched_spm)
    e2p_path = _write("education_to_professions.enriched.json", enriched_e2p)
    e2i_path = _write("education_to_industries.enriched.json", enriched_e2i)
    i2p_path = _write("industry_to_professions.enriched.json", enriched_i2p)
    p2i_path = _write("profession_to_industries.enriched.json", enriched_p2i)

    print(f"\n  Written enriched files:")
    print(f"    skill_profession_mappings.enriched.json  (+{sp_count} skills, "
          f"+{ct_count} transitions)")
    print(f"    education_to_professions.enriched.json   (+{e2p_count} links)")
    print(f"    education_to_industries.enriched.json    (+{e2i_count} links)")
    print(f"    industry_to_professions.enriched.json    (+{i2p_count} links)")
    print(f"    profession_to_industries.enriched.json   (+{p2i_count} links)")

    # --- Compute after-enrichment stats ---
    log.info("Building after-enrichment KG for comparison ...")
    kg_after = rebuild_kg_from_files(
        spm_path, e2p_path, e2i_path, i2p_path, p2i_path,
    )
    stats_after = compute_coverage_stats(kg_after)

    print_coverage_comparison(stats_before, stats_after)

    elapsed = time.perf_counter() - t0
    log.info("Done in %.1f seconds.", elapsed)


if __name__ == "__main__":
    main()
