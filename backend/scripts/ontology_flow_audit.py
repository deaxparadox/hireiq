"""
End-to-end ontology flow audit.
For each flow, feed real input, trace every step, verify output.
Reports EXACTLY where data drops or corrupts.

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
from services.intelligence.career_intelligence_service import (
    compute_skill_gap,
    compute_industry_fit,
    compute_career_path,
)
from services.search.ontology_translator import (
    translate_industry_to_categories,
    translate_profession_to_onet,
)


TEST_ROLES = [
    "Software Engineer",
    "Sales Operations",
    "Product Manager",
    "Quality Engineer",
    "Data Scientist",
]
TEST_INDUSTRIES = ["fintech", "healthcare", "manufacturing", "staffing", "AI"]
TEST_SKILLS = ["Python", "SQL", "Leadership", "Project Management", "Data Analysis"]

PASS = "PASS"
FAIL = "FAIL"
WARN = "WARN"


def _status(ok, warn=False):
    if warn:
        return WARN
    return PASS if ok else FAIL


def _indent(msg, level=2):
    return " " * level + msg


# ──────────────────────────────────────────────────────────────────────────────
# Init
# ──────────────────────────────────────────────────────────────────────────────

print("Initializing ontology cache...")
stats = init_ontology_cache()
print(f"  Cache loaded: {stats}")

cache = get_ontology_cache()
kg = get_knowledge_graph()
gi = get_graph_insights_service()

print(f"  KG: {kg.node_count} nodes, {kg.edge_count} edges")
print()

role_results = {}  # role -> list of (step, status, detail)
industry_results = {}

# ══════════════════════════════════════════════════════════════════════════════
# ROLE FLOWS
# ══════════════════════════════════════════════════════════════════════════════

for role in TEST_ROLES:
    print(f"\n{'=' * 70}")
    print(f"TESTING ROLE: {role}")
    print(f"{'=' * 70}")
    steps = []

    # FLOW 1: Ontology Cache Resolution
    normalized, meta = cache.normalize_term(role, "profession")
    key = meta.get("key")
    method = meta.get("method", "?")
    confidence = meta.get("confidence", 0)
    ok = key is not None and method != "passthrough"
    status = _status(ok)
    steps.append(("1-normalize", status, f"key={key}, method={method}, conf={confidence}"))
    print(_indent(f"[{status}] 1. normalize_term -> key={key}, method={method}, conf={confidence}"))
    if not key:
        print(_indent(f"BLOCKED: No ontology key. Everything downstream fails."))
        role_results[role] = steps
        continue

    # FLOW 2: KG profession node exists
    prof_node_id = f"profession:{key}"
    node = kg.get_node(prof_node_id)
    ok = node is not None
    status = _status(ok)
    steps.append(("2-kg-node", status, f"node={prof_node_id}, exists={ok}"))
    print(_indent(f"[{status}] 2. KG node exists: {ok} ({prof_node_id})"))

    # FLOW 3: KG edges (skills + industries)
    skill_edges = kg.get_neighbors(prof_node_id, edge_type=EdgeType.PROFESSION_SKILL)
    industry_edges = kg.get_neighbors(prof_node_id, edge_type=EdgeType.PROFESSION_INDUSTRY)
    ok_skills = len(skill_edges) > 0
    ok_industries = len(industry_edges) > 0
    status = _status(ok_skills and ok_industries, warn=(ok_skills != ok_industries))
    steps.append(("3-kg-edges", status, f"skills={len(skill_edges)}, industries={len(industry_edges)}"))
    print(_indent(f"[{status}] 3. KG edges: {len(skill_edges)} skills, {len(industry_edges)} industries"))

    # FLOW 4: Graph Insights — skill_gap
    gap = gi.skill_gap(user_skills=TEST_SKILLS, target_role_key=key)
    missing = gap.get("missing_skills", [])
    matched = gap.get("matched_skills", [])
    match_pct = gap.get("match_pct", 0)
    # Check for SK code leaks in names
    sk_leaks = [s for s in missing if s.get("name", "").startswith("SK")]
    ok = len(missing) + len(matched) > 0  # at least some skill data
    status = _status(ok and len(sk_leaks) == 0)
    steps.append(("4-skill-gap", status, f"matched={len(matched)}, missing={len(missing)}, pct={match_pct}"))
    print(_indent(f"[{status}] 4. Skill gap: {len(matched)} matched, {len(missing)} missing, {match_pct}% match"))

    if sk_leaks:
        steps.append(("4b-sk-leaks", FAIL, f"{len(sk_leaks)} SK code leaks"))
        print(_indent(f"[FAIL] 4b. SK code leaks: {len(sk_leaks)}"))
        for s in sk_leaks[:5]:
            print(_indent(f"  LEAK: {s}", 4))
    else:
        steps.append(("4b-sk-leaks", PASS, "0 leaks"))
        print(_indent(f"[PASS] 4b. SK code leaks: 0"))

    # FLOW 5: Career Intelligence — compute_skill_gap (flat ontology path)
    ci = compute_skill_gap(user_skills=TEST_SKILLS, target_role=role)
    ci_pct = ci.get("skill_match_percentage", 0)
    ci_missing_req = ci.get("missing_required", [])
    ci_missing_pref = ci.get("missing_preferred", [])
    ci_has = ci.get("has_skills", [])
    ok = len(ci_has) + len(ci_missing_req) + len(ci_missing_pref) > 0
    status = _status(ok)
    steps.append(("5-ci-skill-gap", status, f"has={len(ci_has)}, missing_req={len(ci_missing_req)}, pct={ci_pct}"))
    print(_indent(f"[{status}] 5. CI skill gap: has={len(ci_has)}, missing_req={len(ci_missing_req)}, pct={ci_pct}"))

    # FLOW 6: Career Intelligence — career_path
    cp = compute_career_path(current_role=role, years_experience=5)
    level = cp.get("current_level")
    next_level = cp.get("next_level")
    ok = level is not None
    status = _status(ok)
    steps.append(("6-career-path", status, f"level={level}, next={next_level}"))
    print(_indent(f"[{status}] 6. Career path: level={level}, next={next_level}"))

    # FLOW 7: Ontology Translator — categories + O*NET
    categories = translate_industry_to_categories(key)  # profession key as proxy
    onet = translate_profession_to_onet(key)
    ok_cat = len(categories) > 0
    ok_onet = len(onet) > 0
    # Categories mapping is industry-only; may not exist for profession keys — that's a WARN not FAIL
    status = _status(ok_onet, warn=(not ok_cat))
    steps.append(("7-translator", status, f"categories={len(categories)}, onet={len(onet)}"))
    print(_indent(f"[{status}] 7. Translator: {len(categories)} categories, {len(onet)} O*NET codes"))

    role_results[role] = steps


# ══════════════════════════════════════════════════════════════════════════════
# INDUSTRY FLOWS
# ══════════════════════════════════════════════════════════════════════════════

for industry in TEST_INDUSTRIES:
    print(f"\n{'=' * 70}")
    print(f"TESTING INDUSTRY: {industry}")
    print(f"{'=' * 70}")
    steps = []

    # FLOW 1: Ontology Cache Resolution
    normalized, meta = cache.normalize_term(industry, "industry")
    key = meta.get("key")
    method = meta.get("method", "?")
    confidence = meta.get("confidence", 0)
    ok = key is not None and method != "passthrough"
    status = _status(ok)
    steps.append(("1-normalize", status, f"key={key}, method={method}, conf={confidence}"))
    print(_indent(f"[{status}] 1. normalize_term -> key={key}, method={method}, conf={confidence}"))
    if not key:
        print(_indent(f"BLOCKED: No ontology key. Everything downstream fails."))
        industry_results[industry] = steps
        continue

    # FLOW 2: KG industry node exists
    ind_node_id = f"industry:{key}"
    node = kg.get_node(ind_node_id)
    ok = node is not None
    status = _status(ok)
    steps.append(("2-kg-node", status, f"node={ind_node_id}, exists={ok}"))
    print(_indent(f"[{status}] 2. KG node exists: {ok} ({ind_node_id})"))

    # FLOW 3: KG edges (professions + hierarchy)
    prof_edges = kg.get_neighbors(ind_node_id, edge_type=EdgeType.INDUSTRY_PROFESSION)
    hier_edges = kg.get_neighbors(ind_node_id, edge_type=EdgeType.INDUSTRY_HIERARCHY)
    ok = len(prof_edges) > 0
    status = _status(ok)
    steps.append(("3-kg-edges", status, f"professions={len(prof_edges)}, hierarchy={len(hier_edges)}"))
    print(_indent(f"[{status}] 3. KG edges: {len(prof_edges)} professions, {len(hier_edges)} hierarchy"))

    # FLOW 4: Career Intelligence — industry_fit (against test role)
    fit = compute_industry_fit(user_role="Software Engineer", company_industry=industry)
    fit_cat = fit.get("fit_category", "unknown")
    fit_score = fit.get("fit_score", 0)
    ok = fit_cat != "unknown"
    status = _status(ok)
    steps.append(("4-industry-fit", status, f"category={fit_cat}, score={fit_score}"))
    print(_indent(f"[{status}] 4. Industry fit: category={fit_cat}, score={fit_score}"))

    # FLOW 5: Ontology Translator — industry_to_categories
    categories = translate_industry_to_categories(key)
    ok = len(categories) > 0
    status = _status(ok)
    steps.append(("5-translator", status, f"categories={len(categories)}: {categories[:5]}"))
    print(_indent(f"[{status}] 5. Translator: {len(categories)} categories -> {categories[:5]}"))

    # FLOW 6: Graph Insights — industry_fit (KG-based)
    gi_fit = gi.industry_fit(current_role_key="software_developers", target_industry_key=key)
    gi_weight = gi_fit.get("fit_weight", 0)
    gi_rank = gi_fit.get("rank")
    ok = gi_weight > 0
    status = _status(ok)
    steps.append(("6-gi-industry-fit", status, f"weight={gi_weight}, rank={gi_rank}"))
    print(_indent(f"[{status}] 6. GI industry fit: weight={gi_weight}, rank={gi_rank}"))

    industry_results[industry] = steps


# ══════════════════════════════════════════════════════════════════════════════
# SUMMARY
# ══════════════════════════════════════════════════════════════════════════════

print(f"\n\n{'=' * 70}")
print("SUMMARY")
print(f"{'=' * 70}")

total_pass = 0
total_fail = 0
total_warn = 0

print("\nROLES:")
for role, steps in role_results.items():
    passes = sum(1 for _, s, _ in steps if s == PASS)
    fails = sum(1 for _, s, _ in steps if s == FAIL)
    warns = sum(1 for _, s, _ in steps if s == WARN)
    total_pass += passes
    total_fail += fails
    total_warn += warns
    marker = "PASS" if fails == 0 else "FAIL"
    print(f"  [{marker}] {role}: {passes}P / {fails}F / {warns}W")
    for step_name, s, detail in steps:
        if s != PASS:
            print(f"         {s} {step_name}: {detail}")

print("\nINDUSTRIES:")
for industry, steps in industry_results.items():
    passes = sum(1 for _, s, _ in steps if s == PASS)
    fails = sum(1 for _, s, _ in steps if s == FAIL)
    warns = sum(1 for _, s, _ in steps if s == WARN)
    total_pass += passes
    total_fail += fails
    total_warn += warns
    marker = "PASS" if fails == 0 else "FAIL"
    print(f"  [{marker}] {industry}: {passes}P / {fails}F / {warns}W")
    for step_name, s, detail in steps:
        if s != PASS:
            print(f"         {s} {step_name}: {detail}")

print(f"\nTOTAL: {total_pass} PASS / {total_fail} FAIL / {total_warn} WARN")

if total_fail > 0:
    print(f"\n*** {total_fail} FAILURES — see details above ***")
    sys.exit(1)
else:
    print("\nALL FLOWS PASS.")
    sys.exit(0)
