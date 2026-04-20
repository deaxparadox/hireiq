#!/usr/bin/env python3
"""
Golden Queries Test — Full Pipeline Diagnostic

Runs 30 single-turn queries and 3 multi-turn sessions through the complete
extraction → normalization → L1 normalize() → L2 retrieve() → L3 rank_and_filter()
pipeline using REAL services (Gemini, Supabase). Reports what happens at each stage.

Usage:
    cd backend
    source ../venv/bin/activate
    python tests/golden_queries.py
"""

import asyncio
import sys
import os
import time
import logging
from typing import Any, Dict, List, Optional, Set, Tuple
from dataclasses import dataclass, field as dc_field

# ── Path setup ────────────────────────────────────────────────────
BACKEND_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, BACKEND_DIR)
os.chdir(BACKEND_DIR)

from dotenv import load_dotenv
load_dotenv()

# Suppress noisy logs — only show WARNING+ from libraries
logging.basicConfig(
    level=logging.WARNING,
    format="%(levelname)s %(name)s: %(message)s",
)
# Our logger at INFO
logger = logging.getLogger("golden_queries")
logger.setLevel(logging.INFO)

# ── Imports from the pipeline ─────────────────────────────────────
from services.extraction.extraction_service import get_extraction_service
from services.extraction.normalization_service import get_normalization_service
from services.search.normalizer import normalize as l1_normalize
from services.search.retriever import retrieve as l2_retrieve
from services.search.ranker import rank_and_filter as l3_rank_and_filter
from services.search.normalized_context import NormalizedContext
from core.ontology_cache import get_ontology_cache
from graph.components.extraction.extraction_predetect import (
    detect_terms_with_ontology,
    detect_known_acronyms,
)

# ── Monkey-patch merge to capture pre/llm values ─────────────────
# We patch at the module level where merge_extraction_results lives AND
# inside the extraction module that imports it (in case of from-import caching).

_merge_captures: List[Dict] = []


def _install_merge_hook():
    """Wrap merge_extraction_results to capture pre-detection vs LLM values."""
    import graph.components.extraction.extraction_postprocess as mod_a

    original = mod_a.merge_extraction_results

    def capturing_merge(pre_detected, llm_extracted, llm_confidence, message, thread_id="unknown"):
        result, log = original(pre_detected, llm_extracted, llm_confidence, message, thread_id)
        _merge_captures.append({
            "pre_detected": dict(pre_detected),
            "llm_extracted": dict(llm_extracted),
            "llm_confidence": llm_confidence,
            "merged": dict(result),
            "merge_log": list(log),
        })
        return result, log

    mod_a.merge_extraction_results = capturing_merge

    # CRITICAL: Also patch inside the extraction module that did
    # `from ... import merge_extraction_results` at import time.
    # Python caches the name binding in the importing module's namespace,
    # so we must overwrite it there too.
    try:
        import graph.components.extraction.extraction as ext_mod
        if hasattr(ext_mod, "merge_extraction_results"):
            ext_mod.merge_extraction_results = capturing_merge
    except (ImportError, AttributeError):
        pass


_install_merge_hook()

# ── Expected-zero queries ─────────────────────────────────────────
EXPECTED_ZERO_QUERIES = {
    "me",
    "show me more",
    "what about that?",
}

# ── Result dataclass ──────────────────────────────────────────────

@dataclass
class QueryResult:
    query: str
    extracted_industry: Optional[str] = None
    extracted_role: Optional[str] = None
    pre_detection_value: Optional[str] = None
    llm_value: Optional[str] = None
    merge_winner: str = "N/A"
    ontology_key_resolved: str = "N/A"
    raw_industry_preserved: str = "N/A"
    l2_company_count: int = 0
    l3_company_count: int = 0
    final_result: str = "FAIL"
    error: Optional[str] = None
    time_s: float = 0.0
    # Multi-turn extras
    context_switched: str = "N/A"
    stale_role_leaked: str = "N/A"
    industry_in_search_filters: Optional[str] = None
    force_fresh_search: str = "N/A"


# ── Pipeline runner ───────────────────────────────────────────────

async def run_single_turn(
    query: str,
    thread_id: str,
    *,
    # Multi-turn state carry-over
    prev_context: Optional[Dict] = None,
    prev_active_context: Optional[Dict] = None,
    prev_normalized_keys: Optional[Dict] = None,
    prev_search_context: Optional[Dict] = None,
    prev_extracted_industry: Optional[str] = None,
    prev_extracted_role: Optional[str] = None,
    turn_number: int = 1,
) -> Tuple[QueryResult, Dict, Dict, Dict, Dict]:
    """
    Run one query through the full pipeline.
    Returns (result, conversation_context, active_context, normalized_keys, search_context)
    for multi-turn chaining.
    """
    t0 = time.time()
    r = QueryResult(query=query)

    conversation_context = dict(prev_context or {})
    active_context = dict(prev_active_context or {})
    normalized_keys = dict(prev_normalized_keys or {})
    search_context = dict(prev_search_context or {})

    try:
        # ── Step 0: Pre-detection (separate call for diagnostics) ───
        pre_detected_ontology = detect_terms_with_ontology(query)
        pre_detected_acronyms = detect_known_acronyms(query)
        pre_industry = (
            pre_detected_ontology.get("target_industry")
            or pre_detected_acronyms.get("target_industry")
        )
        r.pre_detection_value = pre_industry

        # ── Step 1: Full Extraction (Gemini call) ───────────────────
        _merge_captures.clear()

        extraction_svc = get_extraction_service()
        extraction = await extraction_svc.extract(
            message=query,
            context=conversation_context,
            profile={},
            messages=[],
            thread_id=thread_id,
            query_rewrite_metadata=None,
        )

        r.extracted_industry = extraction.extracted_fields.get("target_industry")
        r.extracted_role = extraction.extracted_fields.get("target_role")

        # ── Merge analysis ──────────────────────────────────────────
        if _merge_captures:
            cap = _merge_captures[-1]
            r.llm_value = cap["llm_extracted"].get("target_industry")
            pre_val = cap["pre_detected"].get("target_industry")
            if not r.pre_detection_value and pre_val:
                r.pre_detection_value = pre_val

            merged_ind = cap["merged"].get("target_industry")
            if pre_val and r.llm_value:
                if _vals_match(merged_ind, pre_val):
                    r.merge_winner = "pre-detection"
                elif _vals_match(merged_ind, r.llm_value):
                    r.merge_winner = "LLM"
                else:
                    r.merge_winner = "other"
            elif pre_val and not r.llm_value:
                r.merge_winner = "pre-detection (LLM empty)"
            elif r.llm_value and not pre_val:
                r.merge_winner = "LLM (pre empty)"
            elif not pre_val and not r.llm_value:
                r.merge_winner = "none"
            else:
                r.merge_winner = "agree"
        else:
            r.llm_value = r.extracted_industry
            if r.pre_detection_value and r.extracted_industry:
                if _vals_match(r.pre_detection_value, r.extracted_industry):
                    r.merge_winner = "agree"
                else:
                    r.merge_winner = "LLM (no capture)"
            elif r.extracted_industry:
                r.merge_winner = "LLM (no capture)"
            else:
                r.merge_winner = "none"

        # ── Step 2: Normalization ───────────────────────────────────
        norm_svc = get_normalization_service()
        norm_result = await norm_svc.normalize(
            extracted_fields=extraction.extracted_fields,
            raw_extractions=extraction.raw_extractions,
            conversation_context=conversation_context,
            active_context=active_context,
            extraction_metadata={
                "intent": extraction.intent,
                "confidence": extraction.confidence,
                "explicit_fields": extraction.explicit_fields,
                "turn_classification": {
                    "turn_type": extraction.turn_type,
                    "preserve_context": extraction.preserve_context,
                    "signals": extraction.turn_signals,
                },
                "constraint_modifiers": extraction.constraint_modifiers,
            },
            profile={},
            normalized_keys=normalized_keys,
            turn_count=turn_number,
            thread_id=thread_id,
        )

        # Build normalization_metadata the same way the node does
        normalization_metadata = {
            "success": norm_result.success,
            "fields_processed": norm_result.fields_processed,
            "strategies_used": norm_result.strategies_used,
            "processing_time": norm_result.processing_time,
            "field_results": norm_result.field_results,
            "field_sources": norm_result.field_sources,
            "anchor_decisions": norm_result.anchor_decisions,
            "anchor_locks": norm_result.anchor_locks,
            "phase2_filled_fields": norm_result.phase2_filled_fields,
            "phase3_inherited_fields": norm_result.phase3_inherited_fields,
            "phase4_inherited_keys": norm_result.phase4_inherited_keys,
            "constraint_modifiers": norm_result.constraint_modifiers,
            "enhancements_applied": norm_result.enhancements_applied,
            "cross_industry_enrichments": norm_result.cross_industry_enrichments,
            "validation_errors": norm_result.validation_errors,
            "fallback_used": norm_result.fallback_used,
            "fields_using_fallback": norm_result.fields_using_fallback,
        }

        # Update carry-over state
        active_context = norm_result.updated_active_context
        normalized_keys = dict(norm_result.normalized_keys)

        # ── Step 3: Ontology key check ──────────────────────────────
        ontology = get_ontology_cache()
        if r.extracted_industry:
            lookup = ontology.lookup_term(r.extracted_industry, "industry")
            r.ontology_key_resolved = "yes" if lookup else "no"
        else:
            r.ontology_key_resolved = "N/A"

        # ── Step 4: L1 Normalize ────────────────────────────────────
        explicit_fields: Set[str] = set(extraction.explicit_fields) if extraction.explicit_fields else set()

        normalized_ctx = await l1_normalize(
            mode="chat",
            normalized_fields=norm_result.normalized_fields,
            normalized_keys=norm_result.normalized_keys,
            extracted_fields=extraction.extracted_fields,
            extraction_metadata={
                "intent": extraction.intent,
                "confidence": extraction.confidence,
                "explicit_fields": extraction.explicit_fields,
            },
            normalization_metadata=normalization_metadata,
            raw_extractions=extraction.raw_extractions,
            user_profile={},
            explicit_fields=explicit_fields,
            thread_id=thread_id,
        )

        r.raw_industry_preserved = "yes" if normalized_ctx.raw_industry else "no"
        r.industry_in_search_filters = (
            normalized_ctx.industry.value if normalized_ctx.industry.is_set else None
        )

        # ── Step 5: L2 Retrieve ─────────────────────────────────────
        companies = await l2_retrieve(normalized_ctx)
        r.l2_company_count = len(companies)

        # ── Step 6: L3 Rank and Filter ──────────────────────────────
        ranked = await l3_rank_and_filter(normalized_ctx, companies)
        r.l3_company_count = len(ranked.companies)

        # ── Multi-turn diagnostics ──────────────────────────────────
        if prev_extracted_industry is not None:
            curr_ind = r.industry_in_search_filters or r.extracted_industry
            if curr_ind and prev_extracted_industry:
                r.context_switched = (
                    "no" if _vals_match(curr_ind, prev_extracted_industry) else "yes"
                )
            elif curr_ind and not prev_extracted_industry:
                r.context_switched = "yes"
            else:
                r.context_switched = "no"

        if prev_extracted_role is not None:
            if r.extracted_role and not _role_mentioned_in_query(r.extracted_role, query):
                r.stale_role_leaked = "yes"
            else:
                r.stale_role_leaked = "no"

        r.force_fresh_search = (
            "yes" if extraction.turn_type == "new_search" else "no"
        )

        # ── Final verdict ───────────────────────────────────────────
        is_expected_zero = query.lower().strip() in EXPECTED_ZERO_QUERIES
        if is_expected_zero:
            r.final_result = "EXPECTED_ZERO"
        elif r.l3_company_count > 0:
            r.final_result = "PASS"
        else:
            r.final_result = "FAIL"

    except Exception as e:
        r.error = f"{type(e).__name__}: {e}"
        r.final_result = "ERROR"
        logger.error("Query %r failed: %s", query, r.error)

    r.time_s = time.time() - t0
    return r, conversation_context, active_context, normalized_keys, search_context


def _vals_match(a: Optional[str], b: Optional[str]) -> bool:
    if a is None or b is None:
        return a == b
    a_l = str(a).lower().strip()
    b_l = str(b).lower().strip()
    return a_l == b_l or a_l in b_l or b_l in a_l


def _role_mentioned_in_query(role: str, query: str) -> bool:
    """Check if the role (or its keywords) appear in the query."""
    q = query.lower()
    r = role.lower()
    if r in q:
        return True
    for word in r.split():
        if len(word) > 3 and word in q:
            return True
    return False


# ── Query definitions ─────────────────────────────────────────────

SINGLE_TURN_QUERIES = [
    "staffing companies in Netherlands",
    "IT staffing in Amsterdam",
    "healthcare companies",
    "AI companies in NL",
    "fintech companies hiring",
    "software engineer roles in Amsterdam",
    "data scientist jobs",
    "product manager in fintech",
    "construction companies",
    "show me more",
    "companies in Amsterdam",
    "recruiting agencies in Utrecht",
    "tech startups in Netherlands",
    "cybersecurity companies",
    "HR consulting firms",
    "logistics companies in Rotterdam",
    "marketing agencies in Amsterdam",
    "legal firms in Netherlands",
    "me",
    "remote AI jobs",
    "startup culture companies",
    "companies with visa sponsorship",
    "Dutch language companies",
    "engineering firms in Eindhoven",
    "pharmaceutical companies",
    "insurance companies in Netherlands",
    "energy companies",
    "what about that?",
    "accounting firms in Amsterdam",
    "food and beverage companies in Netherlands",
]

MULTI_TURN_SESSIONS = {
    "A": [
        "staffing companies in NL",
        "what about healthcare?",
        "show me more",
    ],
    "B": [
        "AI companies in Netherlands",
        "now fintech in Amsterdam",
    ],
    "C": [
        "software engineer in Amsterdam",
        "what about data science?",
    ],
}


# ── Formatters ────────────────────────────────────────────────────

def _trunc(val: Optional[str], maxlen: int = 22) -> str:
    if val is None:
        return "-"
    s = str(val)
    return s[:maxlen] + ".." if len(s) > maxlen else s


def print_single_turn_table(results: List[QueryResult]):
    header = (
        f"{'#':>2} | {'Query':<40} | {'ext_industry':<22} | {'ext_role':<18} | "
        f"{'pre_detect':<22} | {'llm_value':<22} | {'merge_winner':<22} | "
        f"{'ont_key':<7} | {'raw_ind':<7} | {'L2':>4} | {'L3':>4} | {'result':<13} | {'time':>5}"
    )
    sep = "-" * len(header)
    print("\n" + "=" * len(header))
    print("SINGLE-TURN RESULTS (30 queries)")
    print("=" * len(header))
    print(header)
    print(sep)
    for i, r in enumerate(results, 1):
        print(
            f"{i:>2} | {r.query:<40} | {_trunc(r.extracted_industry):<22} | "
            f"{_trunc(r.extracted_role, 18):<18} | {_trunc(r.pre_detection_value):<22} | "
            f"{_trunc(r.llm_value):<22} | {_trunc(r.merge_winner):<22} | "
            f"{r.ontology_key_resolved:<7} | {r.raw_industry_preserved:<7} | "
            f"{r.l2_company_count:>4} | {r.l3_company_count:>4} | {r.final_result:<13} | "
            f"{r.time_s:>5.1f}s"
        )
    print(sep)


def print_multi_turn_table(session_name: str, results: List[QueryResult]):
    header = (
        f"{'T':>1} | {'Query':<35} | {'ext_industry':<22} | {'ext_role':<18} | "
        f"{'pre_detect':<22} | {'llm_value':<22} | {'merge_winner':<22} | "
        f"{'ont_key':<7} | {'raw_ind':<7} | {'L2':>4} | {'L3':>4} | {'result':<10} | "
        f"{'ctx_sw':<6} | {'stale_role':<10} | {'ind_in_filters':<22} | {'fresh':<5}"
    )
    sep = "-" * len(header)
    print(f"\nMULTI-TURN SESSION {session_name}")
    print(sep)
    print(header)
    print(sep)
    for i, r in enumerate(results, 1):
        print(
            f"{i:>1} | {r.query:<35} | {_trunc(r.extracted_industry):<22} | "
            f"{_trunc(r.extracted_role, 18):<18} | {_trunc(r.pre_detection_value):<22} | "
            f"{_trunc(r.llm_value):<22} | {_trunc(r.merge_winner):<22} | "
            f"{r.ontology_key_resolved:<7} | {r.raw_industry_preserved:<7} | "
            f"{r.l2_company_count:>4} | {r.l3_company_count:>4} | {r.final_result:<10} | "
            f"{r.context_switched:<6} | {r.stale_role_leaked:<10} | "
            f"{_trunc(r.industry_in_search_filters):<22} | {r.force_fresh_search:<5}"
        )
    print(sep)


def print_failures(results: List[QueryResult], label: str):
    fails = [r for r in results if r.final_result in ("FAIL", "ERROR")]
    if not fails:
        return
    print(f"\n{label} FAILURES:")
    for r in fails:
        cause = _diagnose_failure(r)
        print(f"  - Query {r.query!r}: {cause}")


def _diagnose_failure(r: QueryResult) -> str:
    if r.error:
        return f"ERROR: {r.error}"
    parts = []
    if not r.extracted_industry and not r.extracted_role:
        parts.append("extraction produced no industry/role")
    if r.extracted_industry and r.ontology_key_resolved == "no":
        parts.append(f"industry '{r.extracted_industry}' failed ontology resolution")
    if r.l2_company_count == 0:
        parts.append("L2 returned 0 companies (no DB matches)")
    elif r.l3_company_count == 0:
        parts.append(f"L3 filtered all {r.l2_company_count} L2 companies (scoring/tiering)")
    if not r.raw_industry_preserved or r.raw_industry_preserved == "no":
        parts.append("raw_industry not preserved (Path B disabled)")
    return "; ".join(parts) if parts else "unknown cause"


def print_summary(single: List[QueryResult], multi_results: Dict[str, List[QueryResult]]):
    s_pass = sum(1 for r in single if r.final_result == "PASS")
    s_fail = sum(1 for r in single if r.final_result in ("FAIL", "ERROR"))
    s_expected = sum(1 for r in single if r.final_result == "EXPECTED_ZERO")

    all_multi = []
    for results in multi_results.values():
        all_multi.extend(results)
    m_pass = sum(1 for r in all_multi if r.final_result == "PASS")
    m_fail = sum(1 for r in all_multi if r.final_result in ("FAIL", "ERROR"))
    m_total = len(all_multi)

    print("\n" + "=" * 60)
    print("SUMMARY")
    print("=" * 60)
    print(f"Single-turn: {s_pass}/30 PASS, {s_fail} FAIL, {s_expected} EXPECTED_ZERO")
    print(f"Multi-turn:  {m_pass}/{m_total} PASS, {m_fail} FAIL")

    # Failure pattern analysis
    all_fails = [r for r in single + all_multi if r.final_result in ("FAIL", "ERROR")]
    if not all_fails:
        print("\nNo failures detected.")
        return

    patterns: Dict[str, List[str]] = {}
    for r in all_fails:
        cause = _diagnose_failure(r)
        for part in cause.split("; "):
            # Generalize the pattern
            if "ontology resolution" in part:
                key = "Industry failed ontology resolution"
            elif "L2 returned 0" in part:
                key = "L2 returned 0 companies"
            elif "L3 filtered all" in part:
                key = "L3 filtered all companies"
            elif "extraction produced no" in part:
                key = "Extraction produced no industry/role"
            elif "raw_industry not preserved" in part:
                key = "raw_industry not preserved"
            elif "ERROR" in part:
                key = "Runtime error"
            else:
                key = part
            patterns.setdefault(key, []).append(r.query)

    print("\nTop failure patterns:")
    for i, (pattern, queries) in enumerate(
        sorted(patterns.items(), key=lambda x: -len(x[1])), 1
    ):
        q_list = ", ".join(f'"{q}"' for q in queries[:5])
        extra = f" (+{len(queries) - 5} more)" if len(queries) > 5 else ""
        print(f"  {i}. {pattern} — affects queries: {q_list}{extra}")


# ── Main runner ───────────────────────────────────────────────────

async def main():
    total_start = time.time()
    print("Golden Queries Pipeline Diagnostic")
    print(f"Started at {time.strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"Running {len(SINGLE_TURN_QUERIES)} single-turn + "
          f"{sum(len(v) for v in MULTI_TURN_SESSIONS.values())} multi-turn queries")
    print()

    # ── Single-turn queries ─────────────────────────────────────
    single_results: List[QueryResult] = []
    for i, query in enumerate(SINGLE_TURN_QUERIES, 1):
        tid = f"golden_single_{i:02d}"
        logger.info("[%d/%d] %s", i, len(SINGLE_TURN_QUERIES), query)
        print(f"  [{i:>2}/30] {query:<45} ", end="", flush=True)
        result, *_ = await run_single_turn(query, tid)
        single_results.append(result)
        status = result.final_result
        count_str = f"L2={result.l2_company_count} L3={result.l3_company_count}"
        print(f"{status:<14} {count_str:<20} ({result.time_s:.1f}s)")

    print_single_turn_table(single_results)
    print_failures(single_results, "SINGLE-TURN")

    # ── Multi-turn sessions ─────────────────────────────────────
    multi_results: Dict[str, List[QueryResult]] = {}

    for session_name, queries in MULTI_TURN_SESSIONS.items():
        print(f"\n  Session {session_name}:")
        session_results: List[QueryResult] = []
        ctx = {}
        actx = {}
        nkeys = {}
        sctx = {}
        prev_ind = None
        prev_role = None

        for turn_num, query in enumerate(queries, 1):
            tid = f"golden_multi_{session_name}_{turn_num}"
            logger.info("  [Session %s Turn %d] %s", session_name, turn_num, query)
            print(f"    Turn {turn_num}: {query:<40} ", end="", flush=True)

            result, ctx, actx, nkeys, sctx = await run_single_turn(
                query, tid,
                prev_context=ctx,
                prev_active_context=actx,
                prev_normalized_keys=nkeys,
                prev_search_context=sctx,
                prev_extracted_industry=prev_ind,
                prev_extracted_role=prev_role,
                turn_number=turn_num,
            )

            # For "show me more" in multi-turn, it's only EXPECTED_ZERO if it's the FIRST message
            # In session A turn 3 it has prior context, so it should return results
            if query.lower().strip() in EXPECTED_ZERO_QUERIES and turn_num > 1:
                if result.final_result == "EXPECTED_ZERO":
                    # Re-classify: in multi-turn with context, 0 results is a FAIL
                    result.final_result = "FAIL" if result.l3_company_count == 0 else "PASS"

            session_results.append(result)
            status = result.final_result
            count_str = f"L2={result.l2_company_count} L3={result.l3_company_count}"
            print(f"{status:<14} {count_str:<20} ({result.time_s:.1f}s)")

            prev_ind = result.industry_in_search_filters or result.extracted_industry
            prev_role = result.extracted_role

        multi_results[session_name] = session_results
        print_multi_turn_table(session_name, session_results)
        print_failures(session_results, f"SESSION {session_name}")

    # ── Summary ─────────────────────────────────────────────────
    print_summary(single_results, multi_results)

    elapsed = time.time() - total_start
    print(f"\nTotal time: {elapsed:.1f}s")


if __name__ == "__main__":
    asyncio.run(main())
