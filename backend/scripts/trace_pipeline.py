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
    industry_terms = _build_industry_terms(ctx, cap=7)
    location = _resolve_location(ctx)
    cutoff = (datetime.now(timezone.utc) - timedelta(days=settings.max_job_age_days)).isoformat()
    location_key = ctx.normalized_keys.get("target_location") or ctx.normalized_keys.get("location")

    lang_filter = (ctx.working_language.value or "").strip() if ctx.working_language and ctx.working_language.value else ""
    db_raw = ctx.deal_breakers.value if ctx.deal_breakers and ctx.deal_breakers.is_set else []
    excluded_industry_terms = _parse_deal_breaker_exclusions(db_raw)
    company_type_val = ctx.company_type.value if ctx.company_type and ctx.company_type.is_set else None

    user_skills = TEST_PROFILE.get("resume_skills") or []
    lmr_industries = TEST_PROFILE.get("cached_lmr_industries") or []

    print(f"  role_terms    : {role_terms}")
    print(f"  industry_terms: {industry_terms}")
    print(f"  location      : {location!r}")
    print(f"  location_key  : {location_key!r}")
    print(f"  cutoff        : {cutoff[:10]}")

    cap = max(TEST_LIMIT * 3, 300)
    t2 = time.monotonic()

    ch_a, ch_b, ch_c, ch_d, ch_e = await asyncio.gather(
        _channel_a_role(client, role_terms, min(cap, 200), thread_id, cutoff=cutoff, lang=lang_filter or None),
        _channel_b_industry(client, industry_terms, company_type_val, excluded_industry_terms, min(cap, 200), thread_id),
        _channel_c_geography(client, location, location_key, min(cap, 300), thread_id),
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
    print()


if __name__ == "__main__":
    asyncio.run(run_trace())
