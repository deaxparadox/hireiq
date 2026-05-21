#!/usr/bin/env python3
"""
Pipeline trace: run one query through L1→L2→L3 and log company IDs at every phase.

Prints exact company IDs and job counts so you can verify against direct Supabase SQL.

Usage:
    source venv/bin/activate
    python scripts/trace_pipeline.py

Edit TEST_QUERY below to change the test input.
"""
import asyncio
import json
import logging
import os
import sys
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Set

# ── Configure ──────────────────────────────────────────────────
# Edit this to change the test query
TEST_QUERY = {
    "target_industry": "Technology",
    "location": "Netherlands",
    "target_role": "product manager",
}
TEST_MODE = "browse"
TEST_LIMIT = 10

# Optional: user_profile overrides (or leave empty for no-profile search)
TEST_PROFILE: Dict[str, Any] = {}

# ── Setup ──────────────────────────────────────────────────────
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.chdir(os.path.join(os.path.dirname(__file__), ".."))

logging.basicConfig(
    level=logging.WARNING,
    format="%(name)s %(message)s",
)
# Silence noisy modules but keep retriever at INFO for channel-level logs
logging.getLogger("services.search.retriever").setLevel(logging.INFO)
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)

logger = logging.getLogger("trace_pipeline")
logger.setLevel(logging.DEBUG)


def _ids(companies: List[Dict]) -> List[str]:
    return [str(c.get("id") or c.get("company_id") or "") for c in companies]


def _print_companies(label: str, companies: List[Dict], show_jobs: bool = False):
    print(f"\n{'='*80}")
    print(f"  {label}  ({len(companies)} companies)")
    print(f"{'='*80}")
    for i, c in enumerate(companies):
        cid = str(c.get("id") or c.get("company_id") or "")
        name = c.get("name") or "?"
        industry = c.get("industry") or ""
        loc = c.get("location") or ""
        tier = c.get("tier", "")
        score = c.get("composite_score", "")
        jobs = c.get("_jobs", [])
        job_count = c.get("_open_job_count", len(jobs))

        tier_str = f" tier={tier}" if tier else ""
        score_str = f" score={score}" if score else ""
        print(f"  {i+1:3d}. {cid}  {name:<40s}  jobs={job_count}{tier_str}{score_str}")
        if show_jobs and jobs:
            for j, job in enumerate(jobs[:5]):
                jid = job.get("id", "?")
                title = job.get("title", "?")
                match_cls = job.get("_match_class", "")
                print(f"        job {j+1}: {jid}  {title}  {match_cls}")
            if len(jobs) > 5:
                print(f"        ... +{len(jobs)-5} more")

    # Print just the IDs for easy SQL comparison
    ids = _ids(companies)
    if ids:
        print(f"\n  -- Company IDs (for SQL IN clause) --")
        # Print in chunks of 5 for readability
        for chunk_start in range(0, len(ids), 5):
            chunk = ids[chunk_start:chunk_start+5]
            print(f"  {', '.join(repr(i) for i in chunk)}")


async def run_trace():
    from dotenv import load_dotenv
    load_dotenv()

    # Load ontology cache
    from core.ontology_cache import get_ontology_cache
    cache = get_ontology_cache()
    logger.info("Ontology cache loaded: %d professions, %d industries",
                len(cache.profession_taxonomy.get("professions", {})),
                len(cache.industry_taxonomy.get("industries", {})))

    from config.settings import settings
    from graph.components.search.utils import get_supabase_client
    from services.search.normalizer import normalize as l1_normalize
    from services.search.retriever import (
        _apply_job_query_filters,
        _batch_fetch_jobs,
        _build_industry_terms,
        _build_role_terms,
        _channel_a_role,
        _channel_b_industry,
        _channel_c_geography,
        _channel_d_lmr,
        _channel_e_skills,
        _dedupe_by_id,
        _apply_common_filters,
        _fetch_blacklist,
        _parse_deal_breaker_exclusions,
        _resolve_location,
    )
    from config.search_config import TIERING_MAX_JOBS_PER_COMPANY
    from services.search.ranker import rank_and_filter

    thread_id = "TRACE"

    # ────────────────────────────────────────────────────────────
    # PHASE 0: L1 Normalize
    # ────────────────────────────────────────────────────────────
    print("\n" + "="*80)
    print("  PHASE 0: L1 NORMALIZE")
    print("="*80)
    print(f"  Input: {json.dumps(TEST_QUERY, indent=2)}")

    t0 = time.monotonic()
    ctx = await l1_normalize(
        mode=TEST_MODE,
        raw_fields=TEST_QUERY,
        user_profile=TEST_PROFILE,
        explicit_fields=set(TEST_QUERY.keys()),
        thread_id=thread_id,
    )
    t1 = time.monotonic()

    print(f"\n  NormalizedContext ({t1-t0:.3f}s):")
    print(f"    industry : {ctx.industry.value!r}  (source={ctx.industry.source})")
    print(f"    role     : {ctx.role.value!r}  (source={ctx.role.source})")
    print(f"    location : {ctx.location.value!r}  (source={ctx.location.source})")
    print(f"    keys     : {dict(ctx.normalized_keys)}")
    print(f"    expanded : {ctx.expanded_industry_terms[:5]}{'...' if len(ctx.expanded_industry_terms) > 5 else ''}")

    # ────────────────────────────────────────────────────────────
    # PHASE 1: L2 Retrieve — per-channel breakdown
    # ────────────────────────────────────────────────────────────
    print("\n" + "="*80)
    print("  PHASE 1: L2 RETRIEVE — PER-CHANNEL")
    print("="*80)

    client, client_error = await get_supabase_client()
    if not client:
        print(f"  ERROR: Supabase unavailable: {client_error}")
        return

    role_terms = _build_role_terms(ctx)
    _n_ind_keys = len(ctx.normalized_keys.get("target_industry_keys") or []) or 1
    industry_terms = _build_industry_terms(ctx, cap=7 * _n_ind_keys)
    location = _resolve_location(ctx)
    cutoff = (datetime.now(timezone.utc) - timedelta(days=settings.max_job_age_days)).isoformat()
    location_keys = ctx.normalized_keys.get("target_location_keys") or []
    if not location_keys:
        single_loc = ctx.normalized_keys.get("target_location") or ctx.normalized_keys.get("location")
        if single_loc:
            location_keys = [single_loc]

    # Language filter — match retriever: read from profile, not ctx
    _raw_lang = TEST_PROFILE.get("working_language_pref") or ""
    lang_filter = _raw_lang.strip() if isinstance(_raw_lang, str) else ",".join(str(v) for v in _raw_lang if v)
    db_raw = ctx.deal_breakers.value if ctx.deal_breakers and ctx.deal_breakers.is_set else []
    excluded_industry_terms = _parse_deal_breaker_exclusions(db_raw)
    company_type_val = ctx.company_type.value if ctx.company_type and ctx.company_type.is_set else None

    user_skills = TEST_PROFILE.get("resume_skills") or []
    lmr_industries = TEST_PROFILE.get("cached_lmr_industries") or []

    print(f"  role_terms    : {role_terms}")
    print(f"  industry_terms: {industry_terms}")
    print(f"  location      : {location!r}")
    print(f"  location_keys : {location_keys!r}")
    print(f"  cutoff        : {cutoff[:10]}")
    print(f"  lang_filter   : {lang_filter!r}")

    cap = max(TEST_LIMIT * 3, 300)
    t2 = time.monotonic()

    ch_a, ch_b, ch_c, ch_d, ch_e = await asyncio.gather(
        _channel_a_role(client, role_terms, min(cap, 200), thread_id, cutoff=cutoff, lang=lang_filter or None),
        _channel_b_industry(client, industry_terms, company_type_val, excluded_industry_terms, min(cap, 200), thread_id),
        _channel_c_geography(client, location, location_keys, min(cap, 300), thread_id),
        _channel_d_lmr(client, lmr_industries, 200, thread_id),
        _channel_e_skills(client, user_skills, 200, thread_id, cutoff=cutoff),
        return_exceptions=True,
    )

    t3 = time.monotonic()
    channels_raw = {"A_role": ch_a, "B_industry": ch_b, "C_geography": ch_c, "D_lmr": ch_d, "E_skills": ch_e}

    for label, result in channels_raw.items():
        if isinstance(result, BaseException):
            print(f"\n  Channel {label}: EXCEPTION — {result}")
        else:
            ids = _ids(result)
            print(f"\n  Channel {label}: {len(result)} companies")
            if ids:
                for chunk_start in range(0, min(len(ids), 20), 5):
                    chunk = ids[chunk_start:chunk_start+5]
                    print(f"    {', '.join(chunk)}")
                if len(ids) > 20:
                    print(f"    ... +{len(ids)-20} more")

    print(f"\n  Channel fetch: {t3-t2:.3f}s")

    # ────────────────────────────────────────────────────────────
    # PHASE 2: Merge + dedup + blacklist
    # ────────────────────────────────────────────────────────────
    print("\n" + "="*80)
    print("  PHASE 2: MERGE + DEDUP")
    print("="*80)

    channels = []
    for result in [ch_a, ch_b, ch_c, ch_d, ch_e]:
        channels.append(result if not isinstance(result, BaseException) else [])

    ef = ctx.explicit_fields or set()
    if "target_role" in ef:
        merged = channels[0] + channels[4] + channels[1] + channels[2] + channels[3]
        print(f"  Merge order: A(role) + E(skills) + B(industry) + C(geo) + D(lmr)")
    else:
        merged = channels[1] + channels[0] + channels[4] + channels[2] + channels[3]
        print(f"  Merge order: B(industry) + A(role) + E(skills) + C(geo) + D(lmr)")

    merged = _apply_common_filters(merged, excluded_industry_terms=excluded_industry_terms, thread_id=thread_id, path_label="merge")
    deduped = _dedupe_by_id(merged)

    blacklist_ids = await _fetch_blacklist(client, thread_id)
    if blacklist_ids:
        pre = len(deduped)
        deduped = [c for c in deduped if str(c.get("id") or c.get("company_id") or "") not in blacklist_ids]
        print(f"  Blacklist excluded: {pre - len(deduped)}")

    capped = deduped[:200]
    print(f"  Merged: {len(merged)} -> Deduped: {len(deduped)} -> Capped: {len(capped)}")

    _print_companies("PHASE 2 — After merge+dedup (before jobs)", capped)

    # ────────────────────────────────────────────────────────────
    # PHASE 3: Batch job fetch + attach
    # ────────────────────────────────────────────────────────────
    print("\n" + "="*80)
    print("  PHASE 3: JOB ATTACHMENT")
    print("="*80)

    t4 = time.monotonic()
    jobs_by_company = await _batch_fetch_jobs(client, capped, cutoff, thread_id, lang=lang_filter or None)
    t5 = time.monotonic()

    for company in capped:
        cid = str(company.get("id") or company.get("company_id") or "")
        jobs = jobs_by_company.get(cid, [])
        company["_jobs"] = jobs
        company["_open_job_count"] = len(jobs)
        company["_most_recent_job_seen_at"] = (
            max((j["last_seen_at"] for j in jobs if j.get("last_seen_at")), default=None)
        )

    total_jobs = sum(len(jobs_by_company.get(str(c.get("id") or ""), [])) for c in capped)
    companies_with_jobs = sum(1 for c in capped if c.get("_open_job_count", 0) > 0)
    print(f"  Job fetch: {t5-t4:.3f}s")
    print(f"  Total jobs: {total_jobs} across {companies_with_jobs}/{len(capped)} companies")

    _print_companies("PHASE 3 — After job attachment", capped[:50], show_jobs=True)

    # ────────────────────────────────────────────────────────────
    # PHASE 4: L3 Rank & filter
    # ────────────────────────────────────────────────────────────
    print("\n" + "="*80)
    print("  PHASE 4: L3 RANK & FILTER")
    print("="*80)

    t6 = time.monotonic()
    ranked = await rank_and_filter(ctx, capped[:TEST_LIMIT * 5], limit=TEST_LIMIT)
    t7 = time.monotonic()

    print(f"  Rank: {t7-t6:.3f}s")
    print(f"  Input: {min(len(capped), TEST_LIMIT*5)} companies -> Output: {len(ranked.companies)} companies")

    tier_counts = {}
    for c in ranked.companies:
        t = c.get("tier", "?")
        tier_counts[t] = tier_counts.get(t, 0) + 1
    print(f"  Tiers: {dict(sorted(tier_counts.items()))}")

    _print_companies("PHASE 4 — Final ranked output", ranked.companies, show_jobs=True)

    # ────────────────────────────────────────────────────────────
    # SQL helper
    # ────────────────────────────────────────────────────────────
    all_phase2_ids = _ids(capped)
    all_phase4_ids = _ids(ranked.companies)

    print("\n" + "="*80)
    print("  SQL VERIFICATION QUERIES")
    print("="*80)

    if all_phase2_ids:
        id_list = ", ".join(f"'{i}'" for i in all_phase2_ids[:50])
        print(f"\n  -- Phase 2 companies (verify against Supabase) --")
        print(f"  SELECT id, name, industry, location FROM companies")
        print(f"  WHERE id IN ({id_list});")

    if all_phase4_ids:
        id_list = ", ".join(f"'{i}'" for i in all_phase4_ids)
        print(f"\n  -- Phase 4 final companies --")
        print(f"  SELECT id, name, industry, location FROM companies")
        print(f"  WHERE id IN ({id_list});")

        print(f"\n  -- Jobs for final companies --")
        print(f"  SELECT j.company_id, j.id, j.title, j.last_seen_at")
        print(f"  FROM jobs j")
        print(f"  WHERE j.company_id IN ({id_list})")
        print(f"  AND j.last_seen_at >= '{cutoff[:10]}'")
        print(f"  ORDER BY j.company_id, j.last_seen_at DESC;")

    print(f"\n  Total pipeline time: {t7-t0:.3f}s")

    # ────────────────────────────────────────────────────────────
    # REVERSE VERIFICATION: Raw DB vs Pipeline
    # ────────────────────────────────────────────────────────────
    print("\n" + "="*80)
    print("  REVERSE VERIFICATION: Raw DB vs Pipeline")
    print("="*80)
    print("  Independent queries with limit=1000 to find companies")
    print("  the pipeline may have missed due to caps or filters.\n")

    # Pipeline per-channel IDs
    pipe_a = set(_ids(ch_a)) if not isinstance(ch_a, BaseException) else set()
    pipe_b = set(_ids(ch_b)) if not isinstance(ch_b, BaseException) else set()
    pipe_c = set(_ids(ch_c)) if not isinstance(ch_c, BaseException) else set()
    pipe_d = set(_ids(ch_d)) if not isinstance(ch_d, BaseException) else set()
    pipe_e = set(_ids(ch_e)) if not isinstance(ch_e, BaseException) else set()
    pipe_p2 = set(_ids(capped))
    pipe_p4 = set(_ids(ranked.companies))

    def _san(t: str) -> str:
        return t.replace("%", "").replace("(", "").replace(")", "").replace(",", "")

    t_rv = time.monotonic()

    # ── Raw Channel A: role terms → jobs → company_ids ──
    raw_a: Set[str] = set()
    if role_terms:
        _cl = []
        for t in role_terms:
            s = _san(t)
            if s:
                _cl.append(f"title.ilike.%{s}%")
                _cl.append(f"onet_occupation.ilike.%{s}%")
        if _cl:
            _jq = client.table("jobs").select("company_id").eq("status", "open").gte("last_seen_at", cutoff)
            _jq = _jq.or_(",".join(_cl))
            _jr = await _jq.limit(1000).execute()
            raw_a = {str(r["company_id"]) for r in (_jr.data or []) if r.get("company_id")}

    # ── Raw Channel B: industry terms → companies (no job-existence filter) ──
    raw_b: Set[str] = set()
    if industry_terms:
        _il = ",".join(f"industry.ilike.%{_san(t)}%" for t in industry_terms if _san(t))
        if _il:
            _cr = await client.table("companies").select("id").or_(_il).limit(1000).execute()
            raw_b = {str(r["id"]) for r in (_cr.data or []) if r.get("id")}

    # ── Raw Channel C: location → companies (no job-existence filter) ──
    raw_c: Set[str] = set()
    if location:
        from graph.components.search.strategies.text_search import _build_location_or_clause
        _lc = _build_location_or_clause(location)
        _all_loc_clauses = [_lc] if _lc else []
        if location_keys:
            try:
                _seen_loc = set()
                for _lk in location_keys:
                    _loc_labels = cache.get_db_label_terms(str(_lk), "location", limit=20)
                    for lb in (_loc_labels or []):
                        s = _san(lb)
                        if s and s.lower() not in _seen_loc:
                            _seen_loc.add(s.lower())
                            _all_loc_clauses.append(f"location.ilike.%{s}%")
            except Exception:
                pass
        if _all_loc_clauses:
            _combined = ",".join(_all_loc_clauses)
            _cr = await client.table("companies").select("id").or_(_combined).limit(1000).execute()
            raw_c = {str(r["id"]) for r in (_cr.data or []) if r.get("id")}

    # ── Raw Channel E: skills → jobs → company_ids ──
    raw_e: Set[str] = set()
    if user_skills:
        _exp: List[str] = []
        _seen_sk: Set[str] = set()
        try:
            for sk in user_skills[:10]:
                for syn in cache.get_synonyms_for_term(sk.strip(), "skill"):
                    sl = str(syn).strip().lower()
                    if sl and sl not in _seen_sk:
                        _seen_sk.add(sl)
                        _exp.append(str(syn).strip())
        except Exception:
            pass
        if not _exp:
            _exp = [s.strip() for s in user_skills if s.strip()]
        if _exp:
            _jq = client.table("jobs").select("company_id").eq("status", "open").gte("last_seen_at", cutoff)
            _jq = _jq.overlaps("extracted_skills", _exp[:20])
            _jr = await _jq.limit(1000).execute()
            raw_e = {str(r["company_id"]) for r in (_jr.data or []) if r.get("company_id")}

    # ── Per-channel comparison ──
    async def _ch_diff(label: str, raw: Set[str], pipe: Set[str], note: str = ""):
        db_only = raw - pipe
        pipe_only = pipe - raw
        print(f"  {label}:")
        print(f"    Raw: {len(raw):4d}  Pipeline: {len(pipe):4d}  "
              f"DB-only: {len(db_only):4d}  Pipe-only: {len(pipe_only):4d}")
        if note:
            print(f"    ({note})")
        if db_only:
            sample = sorted(list(db_only))[:10]
            _mr = await client.table("companies").select("id, name, industry, location").in_("id", sample).execute()
            print(f"    DB-only companies (in DB but not in pipeline):")
            for _rc in (_mr.data or []):
                print(f"      {_rc['id']}  {_rc.get('name','?'):<35s}  "
                      f"{_rc.get('industry','')[:25]:<25s}  {_rc.get('location','')[:20]}")
            if len(db_only) > 10:
                print(f"      ... +{len(db_only) - 10} more")
        if pipe_only:
            sample = sorted(list(pipe_only))[:10]
            _mr = await client.table("companies").select("id, name, industry, location").in_("id", sample).execute()
            print(f"    Pipeline-only companies (in pipeline but not in raw DB):")
            for _rc in (_mr.data or []):
                print(f"      {_rc['id']}  {_rc.get('name','?'):<35s}  "
                      f"{_rc.get('industry','')[:25]:<25s}  {_rc.get('location','')[:20]}")

    print("  ── Per-channel: exact company match ──\n")
    await _ch_diff("Ch-A role", raw_a, pipe_a)
    await _ch_diff("Ch-B industry", raw_b, pipe_b, note="raw skips job-existence post-filter")
    await _ch_diff("Ch-C geography", raw_c, pipe_c, note="raw skips job-existence post-filter")
    if user_skills:
        await _ch_diff("Ch-E skills", raw_e, pipe_e)
    if lmr_industries:
        print(f"  Ch-D LMR: pipeline={len(pipe_d)} (raw skipped — per-industry expansion)")

    # ── Ground truth: intersection of all active channels ──
    print("\n  ── Ground truth (companies matching ALL criteria in DB) ──\n")

    active_sets: List[Set[str]] = []
    active_labels: List[str] = []
    if raw_a:
        active_sets.append(raw_a); active_labels.append("A")
    if raw_b:
        active_sets.append(raw_b); active_labels.append("B")
    if raw_c:
        active_sets.append(raw_c); active_labels.append("C")

    if len(active_sets) >= 2:
        ground_truth = active_sets[0]
        for s in active_sets[1:]:
            ground_truth = ground_truth & s

        print(f"  {' ∩ '.join(active_labels)} = {len(ground_truth)} companies match ALL criteria in DB")

        missing_from_p2 = ground_truth - pipe_p2
        missing_from_p4 = ground_truth - pipe_p4
        extra_in_p2 = pipe_p2 - ground_truth

        print(f"  In ground truth but NOT in Phase 2: {len(missing_from_p2)}")
        print(f"  In ground truth but NOT in L3 output: {len(missing_from_p4)}")
        print(f"  In Phase 2 but NOT in ground truth: {len(extra_in_p2)}")
        print(f"    (single-channel matches: right location but wrong industry, etc.)")

        if missing_from_p2:
            _sample = list(missing_from_p2)[:10]
            _mr = await client.table("companies").select("id, name, industry, location").in_("id", _sample).execute()
            print(f"\n  Companies matching ALL criteria but MISSING from pipeline:")
            for _c in (_mr.data or []):
                print(f"    {_c['id']}  {_c.get('name','?'):<40s}  "
                      f"ind={_c.get('industry','')[:30]}  loc={_c.get('location','')[:25]}")
            if len(missing_from_p2) > 10:
                print(f"    ... +{len(missing_from_p2) - 10} more")
            print(f"\n  Likely causes: channel cap ({min(cap,200)}), job-existence filter, blacklist, 200-cap")
    elif len(active_sets) == 1:
        print(f"  Only one active channel ({active_labels[0]}), skipping intersection")
    else:
        print(f"  No active channels to intersect")

    # ── Exact job-by-job verification ──
    print(f"\n  ── Exact job match (all {len(ranked.companies)} L3 companies) ──")
    print(f"  TIERING_MAX_JOBS_PER_COMPANY = {TIERING_MAX_JOBS_PER_COMPANY}")
    print(f"  lang_filter = {lang_filter!r}\n")

    # Build lookup from capped list (L3 output strips _jobs, capped retains them)
    _jobs_lookup: Dict[str, List[Dict]] = {}
    for _cc in capped:
        _jl_cid = str(_cc.get("id") or _cc.get("company_id") or "")
        _jobs_lookup[_jl_cid] = _cc.get("_jobs", [])

    _exact = 0
    _mismatch_details: List[Dict] = []

    for _c in ranked.companies:
        _cid = str(_c.get("id") or "")
        _name = _c.get("name", "?")
        _pipe_jobs = _jobs_lookup.get(_cid, [])
        _pipe_jids = set(str(j["id"]) for j in _pipe_jobs if j.get("id"))

        # Raw query with SAME filters as pipeline
        _jq = client.table("jobs").select("id, title").eq("company_id", _cid).eq("status", "open").gte("last_seen_at", cutoff)
        _jq = _apply_job_query_filters(_jq, lang=lang_filter or None)
        _jr = await _jq.limit(500).execute()
        _raw_jobs = _jr.data or []
        _raw_jids = set(str(j["id"]) for j in _raw_jobs if j.get("id"))
        _raw_titles = {str(j["id"]): j.get("title", "?") for j in _raw_jobs}

        _in_pipe_only = _pipe_jids - _raw_jids
        _in_db_only = _raw_jids - _pipe_jids

        if not _in_pipe_only and not _in_db_only:
            _exact += 1
        else:
            _pipe_titles = {str(j["id"]): j.get("title", "?") for j in _pipe_jobs}
            _mismatch_details.append({
                "id": _cid, "name": _name,
                "pipe_count": len(_pipe_jids), "db_count": len(_raw_jids),
                "pipe_only": _in_pipe_only, "db_only": _in_db_only,
                "pipe_titles": _pipe_titles, "raw_titles": _raw_titles,
            })

    print(f"  Exact match: {_exact}/{len(ranked.companies)} companies — every job ID identical")

    if _mismatch_details:
        print(f"  Mismatches:  {len(_mismatch_details)}/{len(ranked.companies)} companies\n")
        for d in _mismatch_details:
            print(f"  {d['id']}  {d['name']}")
            print(f"    Pipeline: {d['pipe_count']} jobs | DB: {d['db_count']} jobs")
            if d['pipe_only']:
                print(f"    Jobs in PIPELINE but not in raw DB query:")
                for jid in sorted(d['pipe_only'])[:5]:
                    title = d['pipe_titles'].get(jid, "?")
                    print(f"      {jid}  {title}")
                if len(d['pipe_only']) > 5:
                    print(f"      ... +{len(d['pipe_only']) - 5} more")
            if d['db_only']:
                print(f"    Jobs in DB but not in PIPELINE:")
                for jid in sorted(d['db_only'])[:5]:
                    title = d['raw_titles'].get(jid, "?")
                    print(f"      {jid}  {title}")
                if len(d['db_only']) > 5:
                    print(f"      ... +{len(d['db_only']) - 5} more")
                if len(d['db_only']) > 0 and d['pipe_count'] >= TIERING_MAX_JOBS_PER_COMPANY:
                    print(f"    (likely cause: pipeline caps at {TIERING_MAX_JOBS_PER_COMPANY} jobs/company)")
    else:
        print(f"  Every job in every company matches exactly between pipeline and DB")

    t_rv_end = time.monotonic()
    print(f"\n  Verification time: {t_rv_end - t_rv:.3f}s")
    print(f"  Total (pipeline + verification): {t_rv_end - t0:.3f}s")
    print()


if __name__ == "__main__":
    asyncio.run(run_trace())
