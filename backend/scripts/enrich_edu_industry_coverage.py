#!/usr/bin/env python3
"""
Education ↔ Profession / Education ↔ Industry / Industry ↔ Profession
Coverage Enrichment (Pass 3)
================================================================

Targeted enrichment to raise coverage for the three weakest mapping
types using rich text signatures + MiniLM semantic similarity.

Targets:
  - Professions with education links:  26.1% → ≥40-50%
  - Education with professions:        40.2% → ≥50%
  - Education with industries:         34.4% → ≥50%
  - Industries with professions:       39.4% → ≥50%

Additive only — never deletes or modifies existing entries.
Max 3 new links per uncovered node, conservative thresholds.

Output:
  ontologies/education_to_professions.enriched3.json
  ontologies/education_to_industries.enriched3.json
  ontologies/industry_to_professions.enriched3.json
  ontologies/profession_to_industries.enriched3.json

Usage:
  cd backend && source venv/bin/activate
  python scripts/enrich_edu_industry_coverage.py
  python scripts/enrich_edu_industry_coverage.py --dry-run
  python scripts/enrich_edu_industry_coverage.py --threshold 0.42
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
)
from core.embeddings import get_embedding_generator          # noqa: E402

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("enrich_eip")

ONTOLOGY_DIR = BACKEND_DIR / "ontologies"


# ===================================================================
# 1. RICH TEXT SIGNATURE BUILDERS
# ===================================================================

def build_profession_signatures(cache) -> Dict[str, str]:
    """Build rich text signatures for professions.

    Includes canonical_name, description, synonyms, and parent category
    for stronger cross-entity-type matching.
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


def build_education_signatures(cache) -> Dict[str, str]:
    """Build rich text signatures for education fields.

    Includes canonical_name, description, synonyms, and subcategory names
    for richer semantic context.
    """
    sigs: Dict[str, str] = {}
    for key, data in cache.education_taxonomy.get("fields", {}).items():
        if not isinstance(data, dict):
            continue
        parts = [data.get("canonical_name", key)]
        desc = data.get("description", "")
        if desc:
            parts.append(desc)
        syns = data.get("synonyms", [])
        if syns:
            parts.append(", ".join(syns[:10]))
        # Include subcategory names for richer context
        subcats = data.get("subcategories", {})
        if subcats:
            subcat_names = []
            for sk, sv in subcats.items():
                if isinstance(sv, dict):
                    subcat_names.append(sv.get("canonical_name", sk))
            if subcat_names:
                parts.append("areas: " + ", ".join(subcat_names[:8]))
        sigs[key] = " | ".join(parts)
    return sigs


def build_industry_signatures(cache) -> Dict[str, str]:
    """Build rich text signatures for industries.

    Includes canonical_name, description, synonyms, and subcategory names.
    """
    sigs: Dict[str, str] = {}
    for key, data in cache.industry_taxonomy.get("industries", {}).items():
        if not isinstance(data, dict):
            continue
        parts = [data.get("canonical_name", key)]
        desc = data.get("description", "")
        if desc:
            parts.append(desc)
        syns = data.get("synonyms", [])
        if syns:
            parts.append(", ".join(syns[:10]))
        # Include subcategory names for richer context
        subcats = data.get("subcategories", {})
        if subcats:
            subcat_names = []
            for sk, sv in subcats.items():
                if isinstance(sv, dict):
                    subcat_names.append(sv.get("canonical_name", sk))
            if subcat_names:
                parts.append("sectors: " + ", ".join(subcat_names[:8]))
        sigs[key] = " | ".join(parts)
    return sigs


# ===================================================================
# 2. REVERSE INDEX BUILDER
# ===================================================================

def build_existing_links(cache) -> Dict[str, Any]:
    """Build reverse indexes of existing education/industry/profession mappings.

    Returns dict with sets:
        edu_to_profs, prof_to_edus,
        edu_to_industries, industry_to_edus,
        industry_to_profs, prof_to_industries
    """
    idx: Dict[str, Any] = {
        "edu_to_profs": defaultdict(set),
        "prof_to_edus": defaultdict(set),
        "edu_to_industries": defaultdict(set),
        "industry_to_edus": defaultdict(set),
        "industry_to_profs": defaultdict(set),
        "prof_to_industries": defaultdict(set),
    }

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

    return idx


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

def enrich_edu_to_prof(
    edu_sigs: Dict[str, str],
    prof_sigs: Dict[str, str],
    edu_embs: Dict[str, np.ndarray],
    prof_embs: Dict[str, np.ndarray],
    existing: Dict[str, Set[str]],
    threshold: float,
    max_per_node: int,
) -> List[Dict]:
    """Find profession links for education fields with 0 profession links.

    Returns list of { edu_key, edu_name, prof_key, prof_name, confidence, _similarity }.
    """
    uncovered = [
        ek for ek in edu_sigs
        if ek not in existing or len(existing[ek]) == 0
    ]
    log.info("Education fields with 0 profession links: %d / %d",
             len(uncovered), len(edu_sigs))

    proposals: List[Dict] = []
    for ek in uncovered:
        e_emb = edu_embs.get(ek)
        if e_emb is None:
            continue
        matches = find_top_matches(
            e_emb, prof_embs,
            exclude_keys=set(),
            top_k=max_per_node,
            threshold=threshold,
        )
        edu_name = edu_sigs[ek].split(" | ")[0]
        for pk, sim in matches:
            prof_name = prof_sigs.get(pk, pk).split(" | ")[0]
            proposals.append({
                "edu_key": ek,
                "edu_name": edu_name,
                "prof_key": pk,
                "prof_name": prof_name,
                "confidence": round(min(sim, 0.95), 2),
                "_similarity": round(sim, 4),
            })

    log.info("Proposed %d new education→profession links", len(proposals))
    return proposals


def enrich_prof_to_edu(
    prof_sigs: Dict[str, str],
    edu_sigs: Dict[str, str],
    prof_embs: Dict[str, np.ndarray],
    edu_embs: Dict[str, np.ndarray],
    prof_to_edus: Dict[str, Set[str]],
    threshold: float,
    max_per_node: int,
) -> List[Dict]:
    """Find education links for professions with 0 education links.

    Returns list of { edu_key, edu_name, prof_key, prof_name, confidence, _similarity }.
    Grouped as edu→prof entries for merging into education_to_professions.json.
    """
    uncovered = [
        pk for pk in prof_sigs
        if pk not in prof_to_edus or len(prof_to_edus[pk]) == 0
    ]
    log.info("Professions with 0 education links: %d / %d",
             len(uncovered), len(prof_sigs))

    proposals: List[Dict] = []
    for pk in uncovered:
        p_emb = prof_embs.get(pk)
        if p_emb is None:
            continue
        matches = find_top_matches(
            p_emb, edu_embs,
            exclude_keys=set(),
            top_k=max_per_node,
            threshold=threshold,
        )
        prof_name = prof_sigs.get(pk, pk).split(" | ")[0]
        for ek, sim in matches:
            edu_name = edu_sigs.get(ek, ek).split(" | ")[0]
            proposals.append({
                "edu_key": ek,
                "edu_name": edu_name,
                "prof_key": pk,
                "prof_name": prof_name,
                "confidence": round(min(sim, 0.95), 2),
                "_similarity": round(sim, 4),
            })

    log.info("Proposed %d new profession→education links (as edu→prof entries)",
             len(proposals))
    return proposals


def enrich_edu_to_ind(
    edu_sigs: Dict[str, str],
    ind_sigs: Dict[str, str],
    edu_embs: Dict[str, np.ndarray],
    ind_embs: Dict[str, np.ndarray],
    existing: Dict[str, Set[str]],
    threshold: float,
    max_per_node: int,
) -> List[Dict]:
    """Find industry links for education fields with 0 industry links.

    Returns list of { edu_key, edu_name, ind_key, ind_name, relevance, _similarity }.
    """
    uncovered = [
        ek for ek in edu_sigs
        if ek not in existing or len(existing[ek]) == 0
    ]
    log.info("Education fields with 0 industry links: %d / %d",
             len(uncovered), len(edu_sigs))

    proposals: List[Dict] = []
    for ek in uncovered:
        e_emb = edu_embs.get(ek)
        if e_emb is None:
            continue
        matches = find_top_matches(
            e_emb, ind_embs,
            exclude_keys=set(),
            top_k=max_per_node,
            threshold=threshold,
        )
        edu_name = edu_sigs[ek].split(" | ")[0]
        for ik, sim in matches:
            ind_name = ind_sigs.get(ik, ik).split(" | ")[0]
            proposals.append({
                "edu_key": ek,
                "edu_name": edu_name,
                "ind_key": ik,
                "ind_name": ind_name,
                "relevance": round(min(sim, 0.95), 2),
                "_similarity": round(sim, 4),
            })

    log.info("Proposed %d new education→industry links", len(proposals))
    return proposals


def enrich_ind_to_prof(
    ind_sigs: Dict[str, str],
    prof_sigs: Dict[str, str],
    ind_embs: Dict[str, np.ndarray],
    prof_embs: Dict[str, np.ndarray],
    existing: Dict[str, Set[str]],
    threshold: float,
    max_per_node: int,
) -> List[Dict]:
    """Find profession links for industries with 0 profession links.

    Returns list of { ind_key, ind_name, prof_key, prof_name, confidence, _similarity }.
    """
    uncovered = [
        ik for ik in ind_sigs
        if ik not in existing or len(existing[ik]) == 0
    ]
    log.info("Industries with 0 profession links: %d / %d",
             len(uncovered), len(ind_sigs))

    proposals: List[Dict] = []
    for ik in uncovered:
        i_emb = ind_embs.get(ik)
        if i_emb is None:
            continue
        matches = find_top_matches(
            i_emb, prof_embs,
            exclude_keys=set(),
            top_k=max_per_node,
            threshold=threshold,
        )
        ind_name = ind_sigs.get(ik, ik).split(" | ")[0]
        for pk, sim in matches:
            prof_name = prof_sigs.get(pk, pk).split(" | ")[0]
            proposals.append({
                "ind_key": ik,
                "ind_name": ind_name,
                "prof_key": pk,
                "prof_name": prof_name,
                "confidence": round(min(sim, 0.95), 2),
                "_similarity": round(sim, 4),
            })

    log.info("Proposed %d new industry→profession links", len(proposals))
    return proposals


def enrich_prof_to_ind(
    prof_sigs: Dict[str, str],
    ind_sigs: Dict[str, str],
    prof_embs: Dict[str, np.ndarray],
    ind_embs: Dict[str, np.ndarray],
    existing: Dict[str, Set[str]],
    threshold: float,
    max_per_node: int,
) -> List[Dict]:
    """Find industry links for professions with 0 industry links.

    Returns list of { ind_key, ind_name, prof_key, prof_name, confidence, _similarity }.
    Formatted for merging into both industry_to_professions and profession_to_industries.
    """
    uncovered = [
        pk for pk in prof_sigs
        if pk not in existing or len(existing[pk]) == 0
    ]
    log.info("Professions with 0 industry links: %d / %d",
             len(uncovered), len(prof_sigs))

    proposals: List[Dict] = []
    for pk in uncovered:
        p_emb = prof_embs.get(pk)
        if p_emb is None:
            continue
        matches = find_top_matches(
            p_emb, ind_embs,
            exclude_keys=set(),
            top_k=max_per_node,
            threshold=threshold,
        )
        prof_name = prof_sigs.get(pk, pk).split(" | ")[0]
        for ik, sim in matches:
            ind_name = ind_sigs.get(ik, ik).split(" | ")[0]
            proposals.append({
                "ind_key": ik,
                "ind_name": ind_name,
                "prof_key": pk,
                "prof_name": prof_name,
                "confidence": round(min(sim, 0.95), 2),
                "_similarity": round(sim, 4),
            })

    log.info("Proposed %d new profession→industry links", len(proposals))
    return proposals


# ===================================================================
# 5. JSON MERGERS
# ===================================================================

def merge_edu_profession(
    original: Dict, proposals: List[Dict],
) -> Tuple[Dict, int]:
    """Merge new education→profession entries into education_to_professions.json.

    Adds entries under an 'inferred_links_v3' pathway to avoid colliding
    with previous enrichment passes. Deduplicates against all existing pathways.
    """
    enriched = copy.deepcopy(original)
    mappings = enriched.setdefault("mappings", {})
    count = 0

    for p in proposals:
        ek = p["edu_key"]
        pk = p["prof_key"]

        if ek not in mappings:
            mappings[ek] = {
                "canonical_name": p["edu_name"],
                "description": "",
                "confidence": None,
                "pathways": {},
            }

        pathways = mappings[ek].setdefault("pathways", {})
        pw = pathways.setdefault("inferred_links_v3", {
            "canonical_name": "Inferred Links (Pass 3)",
            "professions": [],
        })
        profs_list = pw.setdefault("professions", [])

        # Check for duplicates across ALL pathways
        existing_keys: Set[str] = set()
        for _pw_key, pw_data in pathways.items():
            if not isinstance(pw_data, dict):
                continue
            for prof in pw_data.get("professions", []):
                if isinstance(prof, dict):
                    existing_keys.add(prof.get("to_key", ""))

        if pk in existing_keys:
            continue

        profs_list.append({
            "profession": p["prof_name"],
            "confidence": p["confidence"],
            "pathway_type": "inferred",
            "entry_level": "bachelors",
            "experience_required": "0-2 years",
            "description": f"Inferred via semantic similarity ({p['_similarity']:.2f})",
            "to_name": p["prof_name"],
            "to_key": pk,
            "weight": None,
        })
        count += 1

    return enriched, count


def merge_edu_industry(
    original: Dict, proposals: List[Dict],
) -> Tuple[Dict, int]:
    """Merge new education→industry entries into education_to_industries.json.

    Adds entries under an 'inferred_links_v3' industry_pathway.
    """
    enriched = copy.deepcopy(original)
    mappings = enriched.setdefault("mappings", {})
    count = 0

    for p in proposals:
        ek = p["edu_key"]
        ik = p["ind_key"]

        if ek not in mappings:
            mappings[ek] = {
                "canonical_name": p["edu_name"],
                "description": "",
                "confidence": 0.7,
                "industry_pathways": {},
            }

        pathways = mappings[ek].setdefault("industry_pathways", {})
        pw = pathways.setdefault("inferred_links_v3", {
            "category_name": "Inferred Links (Pass 3)",
            "industries": [],
        })
        ind_list = pw.setdefault("industries", [])

        # Check for duplicates across ALL pathways
        existing_keys: Set[str] = set()
        for _pw_key, pw_data in pathways.items():
            if not isinstance(pw_data, dict):
                continue
            for ind in pw_data.get("industries", []):
                if isinstance(ind, dict):
                    existing_keys.add(ind.get("to_key", ""))

        if ik in existing_keys:
            continue

        ind_list.append({
            "industry": p["ind_name"],
            "relevance": p["relevance"],
            "entry_level": "bachelors",
            "typical_roles": [],
            "description": f"Inferred via semantic similarity ({p['_similarity']:.2f})",
            "to_name": p["ind_name"],
            "to_key": ik,
        })
        count += 1

    return enriched, count


def merge_ind_profession(
    original_i2p: Dict,
    original_p2i: Dict,
    ind_to_prof_proposals: List[Dict],
    prof_to_ind_proposals: List[Dict],
    prof_sigs: Dict[str, str],
    ind_sigs: Dict[str, str],
) -> Tuple[Dict, Dict, int, int]:
    """Merge new industry↔profession entries into both mapping files.

    Handles both directions:
    - ind_to_prof_proposals → industry_to_professions.json (industries finding professions)
    - prof_to_ind_proposals → profession_to_industries.json (professions finding industries)

    Both also update the reverse file for bidirectional consistency.
    """
    enriched_i2p = copy.deepcopy(original_i2p)
    enriched_p2i = copy.deepcopy(original_p2i)
    i2p_mappings = enriched_i2p.setdefault("mappings", {})
    p2i_mappings = enriched_p2i.setdefault("mappings", {})
    i2p_count = 0
    p2i_count = 0

    # Combine both proposal sources for unified processing
    all_proposals = []
    for p in ind_to_prof_proposals:
        all_proposals.append(p)
    for p in prof_to_ind_proposals:
        all_proposals.append(p)

    for p in all_proposals:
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
        cat = opps.setdefault("inferred_roles_v3", {
            "category_name": "Inferred Roles (Pass 3)",
            "professions": [],
        })
        profs_list = cat.setdefault("professions", [])

        # Check duplicates across ALL categories
        existing_i2p_keys: Set[str] = set()
        for _cat_key, cat_data in opps.items():
            if not isinstance(cat_data, dict):
                continue
            for prof in cat_data.get("professions", []):
                if isinstance(prof, dict):
                    existing_i2p_keys.add(prof.get("to_key", ""))

        if pk not in existing_i2p_keys:
            profs_list.append({
                "profession": p.get("prof_name", pk),
                "demand_level": "medium",
                "growth_trend": "moderate_growth",
                "salary_range": "medium",
                "employment_share": 0.02,
                "entry_paths": [],
                "description": f"Inferred via semantic similarity ({p['_similarity']:.2f})",
                "to_name": p.get("prof_name", pk),
                "to_key": pk,
            })
            i2p_count += 1

        # --- profession_to_industries side ---
        if pk not in p2i_mappings:
            prof_name = prof_sigs.get(pk, pk).split(" | ")[0]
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
                "industry": p.get("ind_name", ik),
                "employment_share": 0.02,
                "confidence": p["confidence"],
                "role_type": "specialist",
                "description": f"Inferred via semantic similarity ({p['_similarity']:.2f})",
                "to_name": p.get("ind_name", ik),
                "to_key": ik,
            })
            p2i_count += 1

    return enriched_i2p, enriched_p2i, i2p_count, p2i_count


# ===================================================================
# 6. COVERAGE REPORT
# ===================================================================

def rebuild_kg_from_files(
    e2p_path: Path, e2i_path: Path,
    i2p_path: Path, p2i_path: Path,
) -> KnowledgeGraph:
    """Build a KG from enriched files by temporarily swapping cache data."""
    cache = get_ontology_cache()

    orig_e2p = cache.education_to_profession
    orig_e2i = cache.education_to_industry
    orig_i2p = cache.industry_to_profession
    orig_p2i = cache.profession_to_industry

    try:
        with open(e2p_path) as f:
            cache.education_to_profession = json.load(f)
        with open(e2i_path) as f:
            cache.education_to_industry = json.load(f)
        with open(i2p_path) as f:
            cache.industry_to_profession = json.load(f)
        with open(p2i_path) as f:
            cache.profession_to_industry = json.load(f)

        return build_knowledge_graph(cache)
    finally:
        cache.education_to_profession = orig_e2p
        cache.education_to_industry = orig_e2i
        cache.industry_to_profession = orig_i2p
        cache.profession_to_industry = orig_p2i


def print_comparison(before: Dict, after: Dict) -> None:
    """Print focused before/after for the 4 target metrics."""
    print("\n" + "=" * 72)
    print("  EDU ↔ PROFESSION / EDU ↔ INDUSTRY / IND ↔ PROFESSION")
    print("  COVERAGE — BEFORE vs AFTER (Pass 3)")
    print("=" * 72)

    rows = [
        ("Professions with education",
         before["profession_coverage"]["with_education_pct"],
         after["profession_coverage"]["with_education_pct"],
         before["profession_coverage"]["with_education_count"],
         after["profession_coverage"]["with_education_count"]),
        ("Education with professions",
         before["education_coverage"]["with_professions_pct"],
         after["education_coverage"]["with_professions_pct"],
         before["education_coverage"]["with_professions_count"],
         after["education_coverage"]["with_professions_count"]),
        ("Education with industries",
         before["education_coverage"]["with_industries_pct"],
         after["education_coverage"]["with_industries_pct"],
         before["education_coverage"]["with_industries_count"],
         after["education_coverage"]["with_industries_count"]),
        ("Industries with professions",
         before["industry_coverage"]["with_professions_pct"],
         after["industry_coverage"]["with_professions_pct"],
         before["industry_coverage"]["with_professions_count"],
         after["industry_coverage"]["with_professions_count"]),
    ]

    for label, bpct, apct, bcnt, acnt in rows:
        delta = apct - bpct
        arrow = "▲" if delta > 0 else ("▼" if delta < 0 else "=")
        print(f"  {label:30s}  {bpct:5.1f}% ({bcnt:4d})  →  "
              f"{apct:5.1f}% ({acnt:4d})  {arrow} {abs(delta):.1f}%")

    # Also show metrics that should NOT change
    print()
    print("  Unchanged metrics (sanity check):")
    for key, label in [
        ("with_skills_pct", "Professions with skills"),
        ("with_industries_pct", "Professions with industries"),
        ("with_transitions_pct", "Professions with transitions"),
    ]:
        bv = before["profession_coverage"][key]
        av = after["profession_coverage"][key]
        print(f"    {label:30s}  {bv:5.1f}%  →  {av:5.1f}%")

    bv = before["skill_coverage"]["with_professions_pct"]
    av = after["skill_coverage"]["with_professions_pct"]
    print(f"    {'Skills with professions':30s}  {bv:5.1f}%  →  {av:5.1f}%")

    print()


# ===================================================================
# 7. MAIN
# ===================================================================

def main():
    parser = argparse.ArgumentParser(
        description="Enrich education/industry/profession coverage (pass 3)",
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
        "--max-per-node", type=int, default=3,
        help="Max new links per uncovered node (default: 3)",
    )
    args = parser.parse_args()

    t0 = time.perf_counter()

    # --- Load ---
    log.info("Loading ontology cache ...")
    cache = get_ontology_cache()

    log.info("Building baseline KG ...")
    kg_before = get_knowledge_graph()
    stats_before = compute_coverage_stats(kg_before)

    # --- Build rich text signatures ---
    log.info("Building rich text signatures ...")
    prof_sigs = build_profession_signatures(cache)
    edu_sigs = build_education_signatures(cache)
    ind_sigs = build_industry_signatures(cache)
    log.info("  Professions: %d, Education: %d, Industries: %d",
             len(prof_sigs), len(edu_sigs), len(ind_sigs))

    # --- Build reverse index ---
    log.info("Building reverse indexes ...")
    idx = build_existing_links(cache)
    log.info("  Existing: edu→prof %d, prof→edu %d, edu→ind %d, "
             "ind→prof %d, prof→ind %d",
             len(idx["edu_to_profs"]), len(idx["prof_to_edus"]),
             len(idx["edu_to_industries"]),
             len(idx["industry_to_profs"]), len(idx["prof_to_industries"]))

    # --- Embed ---
    log.info("Generating embeddings ...")
    prof_embs = batch_embed(prof_sigs, "profession")
    edu_embs = batch_embed(edu_sigs, "education")
    ind_embs = batch_embed(ind_sigs, "industry")

    # --- Enrich ---
    log.info("=" * 60)

    log.info("PASS 1: Education fields with 0 profession links → find professions")
    edu_prof_proposals = enrich_edu_to_prof(
        edu_sigs, prof_sigs, edu_embs, prof_embs,
        idx["edu_to_profs"],
        threshold=args.threshold,
        max_per_node=args.max_per_node,
    )

    log.info("PASS 2: Professions with 0 education links → find education fields")
    prof_edu_proposals = enrich_prof_to_edu(
        prof_sigs, edu_sigs, prof_embs, edu_embs,
        idx["prof_to_edus"],
        threshold=args.threshold,
        max_per_node=args.max_per_node,
    )

    log.info("PASS 3: Education fields with 0 industry links → find industries")
    edu_ind_proposals = enrich_edu_to_ind(
        edu_sigs, ind_sigs, edu_embs, ind_embs,
        idx["edu_to_industries"],
        threshold=args.threshold,
        max_per_node=args.max_per_node,
    )

    log.info("PASS 4: Industries with 0 profession links → find professions")
    ind_prof_proposals = enrich_ind_to_prof(
        ind_sigs, prof_sigs, ind_embs, prof_embs,
        idx["industry_to_profs"],
        threshold=args.threshold,
        max_per_node=args.max_per_node,
    )

    log.info("PASS 5: Professions with 0 industry links → find industries")
    prof_ind_proposals = enrich_prof_to_ind(
        prof_sigs, ind_sigs, prof_embs, ind_embs,
        idx["prof_to_industries"],
        threshold=args.threshold,
        max_per_node=args.max_per_node,
    )

    # Combine edu→prof proposals from both directions
    all_edu_prof = edu_prof_proposals + prof_edu_proposals
    # Combine industry↔profession proposals from both directions
    # (ind_prof_proposals finds professions for industries,
    #  prof_ind_proposals finds industries for professions)

    # --- Summary ---
    print("\n" + "=" * 72)
    print("  ENRICHMENT PROPOSAL SUMMARY (Pass 3)")
    print("=" * 72)
    print(f"  Education → Profession (uncovered edu):    {len(edu_prof_proposals):>5d}")
    print(f"  Profession → Education (uncovered profs):  {len(prof_edu_proposals):>5d}")
    print(f"  Education → Industry:                      {len(edu_ind_proposals):>5d}")
    print(f"  Industry → Profession (uncovered ind):     {len(ind_prof_proposals):>5d}")
    print(f"  Profession → Industry (uncovered profs):   {len(prof_ind_proposals):>5d}")
    print(f"  Total edu↔prof:                            {len(all_edu_prof):>5d}")
    print(f"  Total ind↔prof:  {len(ind_prof_proposals) + len(prof_ind_proposals):>5d}")
    print(f"  Similarity threshold:                      {args.threshold:.2f}")
    print(f"  Max links per node:                        {args.max_per_node}")

    if args.dry_run:
        # Show a few sample proposals
        print("\n  Sample edu→prof proposals:")
        for p in all_edu_prof[:5]:
            print(f"    {p['edu_name']} → {p['prof_name']} "
                  f"(sim: {p['_similarity']:.3f})")
        print("\n  Sample edu→ind proposals:")
        for p in edu_ind_proposals[:5]:
            print(f"    {p['edu_name']} → {p['ind_name']} "
                  f"(sim: {p['_similarity']:.3f})")
        print("\n  Sample ind→prof proposals:")
        for p in ind_prof_proposals[:5]:
            print(f"    {p['ind_name']} → {p['prof_name']} "
                  f"(sim: {p['_similarity']:.3f})")

        log.info("--dry-run: no files written.")
        elapsed = time.perf_counter() - t0
        log.info("Done in %.1f seconds.", elapsed)
        return

    # --- Load originals and merge ---
    log.info("Merging proposals into enriched JSON files ...")

    def _load(name: str) -> Dict:
        with open(ONTOLOGY_DIR / name) as f:
            return json.load(f)

    orig_e2p = _load("education_to_professions.json")
    orig_e2i = _load("education_to_industries.json")
    orig_i2p = _load("industry_to_professions.json")
    orig_p2i = _load("profession_to_industries.json")

    # Merge education→profession (from both directions)
    enriched_e2p, e2p_count = merge_edu_profession(orig_e2p, all_edu_prof)

    # Merge education→industry
    enriched_e2i, e2i_count = merge_edu_industry(orig_e2i, edu_ind_proposals)

    # Merge industry↔profession (both directions into both files)
    enriched_i2p, enriched_p2i, i2p_count, p2i_count = merge_ind_profession(
        orig_i2p, orig_p2i,
        ind_prof_proposals, prof_ind_proposals,
        prof_sigs, ind_sigs,
    )

    # --- Write enriched3 files ---
    def _write(name: str, data: Dict) -> Path:
        path = ONTOLOGY_DIR / name
        with open(path, "w") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        return path

    e2p_path = _write("education_to_professions.enriched3.json", enriched_e2p)
    e2i_path = _write("education_to_industries.enriched3.json", enriched_e2i)
    i2p_path = _write("industry_to_professions.enriched3.json", enriched_i2p)
    p2i_path = _write("profession_to_industries.enriched3.json", enriched_p2i)

    print(f"\n  Written enriched files:")
    print(f"    education_to_professions.enriched3.json  (+{e2p_count} links)")
    print(f"    education_to_industries.enriched3.json   (+{e2i_count} links)")
    print(f"    industry_to_professions.enriched3.json   (+{i2p_count} links)")
    print(f"    profession_to_industries.enriched3.json  (+{p2i_count} links)")

    # --- After stats ---
    log.info("Rebuilding KG with enriched data ...")
    kg_after = rebuild_kg_from_files(e2p_path, e2i_path, i2p_path, p2i_path)
    stats_after = compute_coverage_stats(kg_after)

    print_comparison(stats_before, stats_after)

    elapsed = time.perf_counter() - t0
    log.info("Done in %.1f seconds.", elapsed)


if __name__ == "__main__":
    main()
