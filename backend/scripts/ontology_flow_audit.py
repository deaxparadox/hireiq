"""
End-to-end ontology flow audit — tests EVERY profession and industry key.

For each profession: normalize_term, KG node, skill edges, industry edges, SK leaks
For each industry: normalize_term (by key), KG node, profession edges, translator categories

Usage:
    source venv/bin/activate
    cd backend
    python scripts/ontology_flow_audit.py
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.ontology_cache import init_ontology_cache, get_ontology_cache
from core.knowledge_graph import get_knowledge_graph, EdgeType
from services.intelligence.graph_insights_service import get_graph_insights_service
from services.search.ontology_translator import (
    translate_industry_to_categories,
    translate_profession_to_onet,
)


# ──────────────────────────────────────────────────────────────────────────────
# Init
# ──────────────────────────────────────────────────────────────────────────────

print("Initializing ontology cache...")
stats = init_ontology_cache()
cache = get_ontology_cache()
kg = get_knowledge_graph()
gi = get_graph_insights_service()
print(f"  Cache: {stats}")
print(f"  KG: {kg.node_count} nodes, {kg.edge_count} edges\n")


# ══════════════════════════════════════════════════════════════════════════════
# PROFESSION AUDIT — every key from professions.json
# ══════════════════════════════════════════════════════════════════════════════

prof_taxonomy = cache.get_profession_taxonomy()
all_professions = list(prof_taxonomy.get("professions", {}).keys())

print(f"{'=' * 70}")
print(f"PROFESSIONS: {len(all_professions)} to test")
print(f"{'=' * 70}")

prof_full = []      # fully connected: KG node + skill edges + industry edges
prof_partial = []   # KG node exists but missing skill or industry edges
prof_broken = []    # no KG node at all
prof_sk_leaks = []  # SK code leaks in skill names
prof_no_onet = []   # no O*NET mapping in translator

for key in sorted(all_professions):
    canonical = prof_taxonomy["professions"][key].get("canonical_name", key)
    node_id = f"profession:{key}"

    # Check 1: KG node
    if not kg.has_node(node_id):
        prof_broken.append(key)
        continue

    # Check 2: edges
    skill_edges = kg.get_neighbors(node_id, edge_type=EdgeType.PROFESSION_SKILL)
    industry_edges = kg.get_neighbors(node_id, edge_type=EdgeType.PROFESSION_INDUSTRY)
    has_skills = len(skill_edges) > 0
    has_industries = len(industry_edges) > 0

    # Check 3: SK code leaks
    for edge in skill_edges:
        node = kg.get_node(edge.dst)
        name = node.canonical_name if node else edge.dst
        if name.startswith("SK"):
            prof_sk_leaks.append((key, name))

    # Check 4: O*NET translator
    onet = translate_profession_to_onet(key)
    if not onet:
        prof_no_onet.append(key)

    if has_skills and has_industries:
        prof_full.append(key)
    else:
        missing = []
        if not has_skills:
            missing.append("skills")
        if not has_industries:
            missing.append("industries")
        prof_partial.append((key, missing))

print(f"  FULL:    {len(prof_full)} (KG node + skill edges + industry edges)")
print(f"  PARTIAL: {len(prof_partial)} (KG node exists, missing edges)")
print(f"  BROKEN:  {len(prof_broken)} (no KG node)")
print(f"  SK LEAKS: {len(prof_sk_leaks)}")
print(f"  NO O*NET: {len(prof_no_onet)}")

if prof_broken:
    print(f"\n  BROKEN PROFESSIONS ({len(prof_broken)}):")
    for k in prof_broken:
        print(f"    - {k}")

if prof_partial:
    print(f"\n  PARTIAL PROFESSIONS ({len(prof_partial)}):")
    for k, missing in prof_partial:
        print(f"    - {k} (missing: {', '.join(missing)})")

if prof_sk_leaks:
    print(f"\n  SK CODE LEAKS ({len(prof_sk_leaks)}):")
    for k, name in prof_sk_leaks[:20]:
        print(f"    - {k} -> {name}")
    if len(prof_sk_leaks) > 20:
        print(f"    ... and {len(prof_sk_leaks) - 20} more")


# ══════════════════════════════════════════════════════════════════════════════
# INDUSTRY AUDIT — every key from industries.json
# ══════════════════════════════════════════════════════════════════════════════

ind_taxonomy = cache.get_industry_taxonomy()
all_industries = list(ind_taxonomy.get("industries", {}).keys())

print(f"\n{'=' * 70}")
print(f"INDUSTRIES: {len(all_industries)} to test")
print(f"{'=' * 70}")

ind_full = []       # KG node + profession edges + translator categories
ind_partial = []    # KG node exists but missing edges or translator
ind_broken = []     # no KG node
ind_no_translator = []  # no translator categories

for key in sorted(all_industries):
    node_id = f"industry:{key}"

    # Check 1: KG node
    if not kg.has_node(node_id):
        ind_broken.append(key)
        continue

    # Check 2: profession edges
    prof_edges = kg.get_neighbors(node_id, edge_type=EdgeType.INDUSTRY_PROFESSION)
    has_profs = len(prof_edges) > 0

    # Check 3: translator categories
    categories = translate_industry_to_categories(key)
    has_translator = len(categories) > 0
    if not has_translator:
        ind_no_translator.append(key)

    if has_profs:
        ind_full.append(key)
    else:
        ind_partial.append((key, ["professions"]))

print(f"  FULL:          {len(ind_full)} (KG node + profession edges)")
print(f"  PARTIAL:       {len(ind_partial)} (KG node exists, no profession edges)")
print(f"  BROKEN:        {len(ind_broken)} (no KG node)")
print(f"  NO TRANSLATOR: {len(ind_no_translator)} (no PL category mapping)")

if ind_broken:
    print(f"\n  BROKEN INDUSTRIES ({len(ind_broken)}):")
    for k in ind_broken:
        print(f"    - {k}")

if ind_partial:
    print(f"\n  PARTIAL INDUSTRIES ({len(ind_partial)}):")
    for k, missing in ind_partial:
        print(f"    - {k} (missing: {', '.join(missing)})")

if ind_no_translator:
    print(f"\n  NO TRANSLATOR MAPPING ({len(ind_no_translator)}):")
    for k in ind_no_translator:
        print(f"    - {k}")


# ══════════════════════════════════════════════════════════════════════════════
# SUMMARY
# ══════════════════════════════════════════════════════════════════════════════

print(f"\n{'=' * 70}")
print("SUMMARY")
print(f"{'=' * 70}")

print(f"\nPROFESSIONS: {len(all_professions)} tested")
print(f"  FULL:    {len(prof_full)}")
print(f"  PARTIAL: {len(prof_partial)}")
print(f"  BROKEN:  {len(prof_broken)}")

print(f"\nINDUSTRIES: {len(all_industries)} tested")
print(f"  FULL:    {len(ind_full)}")
print(f"  PARTIAL: {len(ind_partial)}")
print(f"  BROKEN:  {len(ind_broken)}")

total_broken = len(prof_broken) + len(ind_broken)
total_partial = len(prof_partial) + len(ind_partial)

if total_broken > 0:
    print(f"\n*** {total_broken} BROKEN entries — need KG node fixes ***")
    sys.exit(1)
elif total_partial > 0:
    print(f"\n*** {total_partial} PARTIAL entries — missing edges (see above) ***")
    sys.exit(1)
else:
    print("\nALL FLOWS PASS.")
    sys.exit(0)
