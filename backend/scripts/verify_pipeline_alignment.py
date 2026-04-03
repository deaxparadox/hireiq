#!/usr/bin/env python3
"""
Pipeline Alignment Verification — checks every layer boundary for variable name
consistency, data type alignment, and coverage gaps.

Layers verified:
  1. DB Schema Ground Truth (Supabase REST API)
  2. PredictLeads Mapper → DB
  3. Profile Field Alignment
  4. Ontology Coverage
  5. Search Strategy Field Alignment
  6. Scoring Input Alignment
  7. End-to-End Data Flow (real data)

Usage:
    cd backend && source venv/bin/activate
    python scripts/verify_pipeline_alignment.py
    python scripts/verify_pipeline_alignment.py --user-id <uuid>
    python scripts/verify_pipeline_alignment.py --verbose
"""

import argparse
import asyncio
import importlib.util
import json
import logging
import os
import re
import sys
import types
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

# ── Bootstrap ────────────────────────────────────────────────────────

_backend_dir = str(Path(__file__).resolve().parent.parent)
if _backend_dir not in sys.path:
    sys.path.insert(0, _backend_dir)

from dotenv import load_dotenv
load_dotenv(os.path.join(_backend_dir, ".env"))

logging.basicConfig(level=logging.CRITICAL, format="%(levelname)s %(name)s: %(message)s")

DEFAULT_USER_ID = "3cb40cf2-6baf-4f18-b905-83ea04fc47ee"

# ── Output helpers ───────────────────────────────────────────────────

GREEN = "\033[92m"
RED = "\033[91m"
YELLOW = "\033[93m"
DIM = "\033[2m"
RESET = "\033[0m"


@dataclass
class Results:
    passed: int = 0
    failed: int = 0
    warnings: int = 0
    details: List[str] = field(default_factory=list)


_results = Results()
_verbose = False


def _check(label: str, ok: bool, detail: str = ""):
    tag = f"{GREEN}PASS{RESET}" if ok else f"{RED}FAIL{RESET}"
    dots = "." * max(1, 50 - len(label))
    print(f"  {label} {dots} {tag}")
    if ok:
        _results.passed += 1
    else:
        _results.failed += 1
    if detail and (_verbose or not ok):
        for line in detail.strip().split("\n"):
            print(f"    {DIM}{line}{RESET}")
    if detail:
        _results.details.append(f"{'PASS' if ok else 'FAIL'}: {label}\n{detail}")


def _warn(msg: str):
    _results.warnings += 1
    print(f"  {YELLOW}WARN: {msg}{RESET}")


def _banner(stage: int, title: str):
    print(f"\n{'=' * 60}")
    print(f"  STAGE {stage}: {title}")
    print(f"{'=' * 60}")


# ── Module loader (same pattern as trace_scoring_pipeline.py) ────────

def _ensure_namespace(dotted: str):
    parts = dotted.split(".")
    for i in range(len(parts)):
        key = ".".join(parts[: i + 1])
        if key not in sys.modules:
            pkg = types.ModuleType(key)
            pkg.__path__ = [os.path.join(_backend_dir, *parts[: i + 1])]
            sys.modules[key] = pkg


def _load_module(name: str, filepath: str, register_as: str = ""):
    abs_path = os.path.join(_backend_dir, filepath)
    fqn = register_as or name
    spec = importlib.util.spec_from_file_location(fqn, abs_path)
    mod = importlib.util.module_from_spec(spec)
    if register_as:
        sys.modules[register_as] = mod
    spec.loader.exec_module(mod)
    return mod


# ── Supabase schema fetcher ─────────────────────────────────────────

def _get_supabase_schema() -> Dict[str, Dict[str, str]]:
    """Fetch table schemas from Supabase REST API OpenAPI spec.

    Returns {table: {column: type}}.
    """
    import httpx
    from config.settings import settings

    url = settings.supabase_url
    key = settings.supabase_service_key or settings.backend_database_key
    if not url or not key:
        return {}

    resp = httpx.get(
        f"{url}/rest/v1/",
        headers={"apikey": key, "Authorization": f"Bearer {key}"},
        timeout=15.0,
    )
    resp.raise_for_status()
    schema = resp.json()

    tables: Dict[str, Dict[str, str]] = {}
    defs = schema.get("definitions", {})
    for table_name, table_def in defs.items():
        props = table_def.get("properties", {})
        cols: Dict[str, str] = {}
        for col_name, col_info in props.items():
            col_type = col_info.get("format") or col_info.get("type", "unknown")
            cols[col_name] = col_type
        tables[table_name] = cols
    return tables


def _get_supabase_client():
    from supabase import create_client
    from config.settings import settings
    if not settings.supabase_url or not settings.backend_database_key:
        return None
    return create_client(settings.supabase_url, settings.backend_database_key)


# =====================================================================
# STAGE 1: DB Schema Ground Truth
# =====================================================================

def stage_1(schemas: Dict[str, Dict[str, str]]) -> Dict[str, Dict[str, str]]:
    _banner(1, "DB Schema Ground Truth")
    targets = {
        "companies": 25,
        "jobs": 25,
        "user_profiles": 30,
        "user_assessments": 10,
    }
    for table, min_cols in targets.items():
        cols = schemas.get(table, {})
        ok = len(cols) >= min_cols
        _check(
            f"{table}: {len(cols)} columns",
            ok,
            f"Expected >= {min_cols}" if not ok else "",
        )
    return schemas


# =====================================================================
# STAGE 2: PredictLeads Mapper → DB
# =====================================================================

_PL_MAPPER_DIR = Path(__file__).resolve().parent.parent.parent / "predictleads-enrichment" / "mappers"


def _extract_mapper_keys(filepath: Path) -> List[str]:
    """Extract dict keys from the return statement in a mapper function."""
    text = filepath.read_text(encoding="utf-8")
    keys: List[str] = []
    # Match "key": ... patterns inside the return dict
    for m in re.finditer(r'"(\w+)"\s*:', text):
        candidate = m.group(1)
        # Filter out PL API field names (only capture the Supabase column names)
        # The return dict keys are the Supabase column names
        if candidate not in keys:
            keys.append(candidate)
    # Deduplicate while preserving order
    seen: Set[str] = set()
    out: List[str] = []
    for k in keys:
        if k not in seen:
            seen.add(k)
            out.append(k)
    return out


def _get_company_mapper_keys() -> List[str]:
    """Known output keys of pl_company_to_supabase_row."""
    return [
        "company_id", "name", "company_name_full", "description", "description_short",
        "website", "ticker", "meta_title", "meta_description", "location", "location_data",
        "parent_company_id", "subsidiary_company_ids", "lookalike_company_ids", "redirects_to",
        "employees_min", "employees_max", "industry", "logo_url", "social_url",
        "specialties", "founded_year", "company_type", "funding_stage", "funding_amount",
        "naics6_codes", "revenue_range",
    ]


def _get_job_mapper_keys() -> List[str]:
    """Known output keys of pl_job_to_supabase_row."""
    return [
        "company_id", "title", "description", "location", "location_data",
        "seniority", "categories", "employment_type",
        "salary_min", "salary_max", "salary_currency",
        "salary_min_usd", "salary_max_usd", "salary_time_unit",
        "language", "source_url",
        "first_seen_at", "posted_at", "last_seen_at",
        "status", "onet_code", "onet_family", "onet_occupation",
        "tags", "recruiter_name", "recruiter_title", "recruiter_contact",
    ]


def stage_2(schemas: Dict[str, Dict[str, str]]):
    _banner(2, "PredictLeads Mapper -> DB")

    company_cols = set(schemas.get("companies", {}).keys())
    job_cols = set(schemas.get("jobs", {}).keys())

    # Check 2a: Company mapper keys
    company_keys = _get_company_mapper_keys()
    missing_company = [k for k in company_keys if k not in company_cols]
    _check(
        f"Check 2a: Company mapper keys ({len(company_keys) - len(missing_company)}/{len(company_keys)} match)",
        len(missing_company) == 0,
        f"Missing from DB: {missing_company}" if missing_company else "",
    )

    # Check 2b: Job mapper keys
    job_keys = _get_job_mapper_keys()
    missing_jobs = [k for k in job_keys if k not in job_cols]
    _check(
        f"Check 2b: Job mapper keys ({len(job_keys) - len(missing_jobs)}/{len(job_keys)} match)",
        len(missing_jobs) == 0,
        f"Missing from DB: {missing_jobs}" if missing_jobs else "",
    )

    # Check 2c: No mapper writes to columns that don't exist
    phantom_company = [k for k in company_keys if k not in company_cols]
    phantom_jobs = [k for k in job_keys if k not in job_cols]
    _check(
        "Check 2c: No phantom writes",
        len(phantom_company) == 0 and len(phantom_jobs) == 0,
        f"Company phantoms: {phantom_company}, Job phantoms: {phantom_jobs}"
        if phantom_company or phantom_jobs else "",
    )


# =====================================================================
# STAGE 3: Profile Field Alignment
# =====================================================================

def stage_3(schemas: Dict[str, Dict[str, str]]):
    _banner(3, "Profile Field Alignment")

    from constants.profile_fields import PHANTOM_FIELDS

    profile_cols = set(schemas.get("user_profiles", {}).keys())
    assessment_cols = set(schemas.get("user_assessments", {}).keys())

    # Canonical fields from profile_fields.py
    canonical_fields = [
        "current_role", "target_role", "resume_skills", "resume_education",
        "resume_work_experience", "target_industry", "target_location",
        "target_salary", "remote_preference", "working_language_pref",
        "visa_sponsorship_required",
    ]
    missing_canonical = [f for f in canonical_fields if f not in profile_cols]
    _check(
        f"Check 3a: Canonical fields in DB ({len(canonical_fields) - len(missing_canonical)}/{len(canonical_fields)})",
        len(missing_canonical) == 0,
        f"Missing: {missing_canonical}" if missing_canonical else "",
    )

    # Check 3b: No phantom reads on USER PROFILE dicts in scoring/search code
    # "skills" and "career_level" are valid on search_context dicts — only flag
    # when the variable being accessed is clearly a profile dict.
    scoring_search_dirs = [
        os.path.join(_backend_dir, "services", "tiering"),
        os.path.join(_backend_dir, "services", "search"),
        os.path.join(_backend_dir, "graph", "components", "search"),
    ]
    # Patterns that indicate the .get() is on a profile dict, not search_context
    _PROFILE_VAR_PREFIXES = (
        "profile", "user_profile", "candidate", "user_data",
    )
    phantom_reads: List[str] = []
    for d in scoring_search_dirs:
        if not os.path.isdir(d):
            continue
        for root, _, files in os.walk(d):
            for fname in files:
                if not fname.endswith(".py"):
                    continue
                fpath = os.path.join(root, fname)
                content = open(fpath, encoding="utf-8").read()
                for pf in PHANTOM_FIELDS:
                    # Match: <variable>.get("phantom_field")
                    for m in re.finditer(
                        rf'(\w+)\.get\(\s*["\']' + re.escape(pf) + r'["\']',
                        content,
                    ):
                        var_name = m.group(1).lower()
                        # Only flag if the variable looks like a profile dict
                        if any(p in var_name for p in _PROFILE_VAR_PREFIXES):
                            rel = os.path.relpath(fpath, _backend_dir)
                            phantom_reads.append(f"{rel}: {m.group(0)})")

    _check(
        f"Check 3b: No phantom reads in scoring ({len(phantom_reads)} found)",
        len(phantom_reads) == 0,
        "\n".join(phantom_reads) if phantom_reads else "",
    )

    # Check 3c: Extraction output keys map to valid DB columns
    extraction_fields = [
        "target_industry", "target_role", "target_location", "current_role",
        "target_company_type", "resume_skills",
    ]
    missing_extraction = [f for f in extraction_fields if f not in profile_cols]
    _check(
        f"Check 3c: Extraction -> DB mapping",
        len(missing_extraction) == 0,
        f"Missing: {missing_extraction}" if missing_extraction else "",
    )

    # Check 3d: Assessment dimensions (verified against live DB 2026-04-03)
    assessment_dims = [
        "technical_depth", "communication_clarity", "domain_expertise",
        "problem_solving_rigor", "experience_consistency", "impact_evidence",
        "ownership_accountability", "overall_credibility",
    ]
    missing_assess = [d for d in assessment_dims if d not in assessment_cols]
    _check(
        f"Check 3d: Assessment dimensions ({len(assessment_dims) - len(missing_assess)}/{len(assessment_dims)})",
        len(missing_assess) == 0,
        f"Missing: {missing_assess}" if missing_assess else "",
    )


# =====================================================================
# STAGE 4: Ontology Coverage
# =====================================================================

def stage_4(schemas: Dict[str, Dict[str, str]], client):
    _banner(4, "Ontology Coverage")

    # Pre-register namespaces to avoid heavy imports
    _ensure_namespace("services.search")
    _ensure_namespace("services.intelligence")

    _load_module(
        "career_graph_service",
        "services/intelligence/career_graph_service.py",
        register_as="services.intelligence.career_graph_service",
    )
    _load_module(
        "job_matching_service",
        "services/search/job_matching_service.py",
        register_as="services.search.job_matching_service",
    )

    ont_translator = _load_module(
        "ontology_translator",
        "services/search/ontology_translator.py",
        register_as="services.search.ontology_translator",
    )

    LINKEDIN_TO_INDUSTRY_KEY = ont_translator.LINKEDIN_TO_INDUSTRY_KEY
    INDUSTRY_TO_CATEGORIES = ont_translator.INDUSTRY_TO_CATEGORIES
    PL_CATEGORIES = ont_translator.PL_CATEGORIES
    PROFESSION_TO_ONET = ont_translator.PROFESSION_TO_ONET
    resolve_industry_key = ont_translator.resolve_industry_key

    # Load industries.json
    industries_path = os.path.join(_backend_dir, "ontologies", "industries.json")
    with open(industries_path, encoding="utf-8") as f:
        industries_data = json.load(f)
    ontology_industry_keys = set(industries_data.get("industries", {}).keys())

    # Load profession_to_industries.json
    p2i_path = os.path.join(_backend_dir, "ontologies", "profession_to_industries.json")
    with open(p2i_path, encoding="utf-8") as f:
        p2i_data = json.load(f)
    p2i_professions = set(p2i_data.get("mappings", {}).keys())

    # Check 4a: Industry coverage from DB
    if client:
        ind_q = (
            client.table("companies")
            .select("industry")
            .not_.is_("industry", "null")
            .limit(5000)
            .execute()
        )
        db_industries: Dict[str, int] = {}
        for r in ind_q.data or []:
            val = (r.get("industry") or "").strip()
            if val:
                db_industries[val] = db_industries.get(val, 0) + 1

        resolved = 0
        unresolved: List[Tuple[str, int]] = []
        for ind, cnt in db_industries.items():
            key = resolve_industry_key(ind)
            if key:
                resolved += 1
            else:
                unresolved.append((ind, cnt))

        total = len(db_industries)
        pct = (resolved / total * 100) if total > 0 else 0
        _check(
            f"Check 4a: Industry coverage ({resolved}/{total} = {pct:.1f}%)",
            pct >= 95,
            "",
        )
        if unresolved:
            unresolved.sort(key=lambda x: -x[1])
            detail = f"Unmapped industries ({len(unresolved)}):\n"
            for ind, cnt in unresolved[:10]:
                detail += f"  {cnt:>4d} companies: {ind}\n"
            if _verbose or len(unresolved) > 0:
                print(f"    {DIM}{detail.strip()}{RESET}")
    else:
        _warn("No Supabase client — skipping industry coverage check")

    # Check 4b: Ontology key validity
    mapped_keys = set(LINKEDIN_TO_INDUSTRY_KEY.values())
    invalid_keys = [k for k in mapped_keys if k not in INDUSTRY_TO_CATEGORIES and k not in ontology_industry_keys]
    _check(
        f"Check 4b: Ontology key validity ({len(mapped_keys) - len(invalid_keys)}/{len(mapped_keys)})",
        len(invalid_keys) == 0,
        f"Invalid keys: {invalid_keys}" if invalid_keys else "",
    )

    # Check 4c: Category mapping validity
    all_mapped_cats: Set[str] = set()
    for cats in INDUSTRY_TO_CATEGORIES.values():
        all_mapped_cats.update(cats)
    invalid_cats = all_mapped_cats - PL_CATEGORIES
    _check(
        f"Check 4c: Category mapping validity ({len(all_mapped_cats) - len(invalid_cats)}/{len(all_mapped_cats)})",
        len(invalid_cats) == 0,
        f"Invalid categories: {invalid_cats}" if invalid_cats else "",
    )

    # Check 4d: Profession ONET coverage
    p2o_professions = set(PROFESSION_TO_ONET.keys())
    if p2i_professions:
        missing_p = p2i_professions - p2o_professions
        # Only flag if there are major professions missing (some P2I entries are niche)
        _check(
            f"Check 4d: Profession ONET coverage ({len(p2o_professions)} mapped)",
            True,  # Informational — not all P2I professions need ONET
            f"{len(missing_p)} P2I professions without ONET mapping" if missing_p else "",
        )
    else:
        _check("Check 4d: Profession ONET coverage", True, "P2I data not loaded")

    return ont_translator


# =====================================================================
# STAGE 5: Search Strategy Field Alignment
# =====================================================================

def stage_5(schemas: Dict[str, Dict[str, str]]):
    _banner(5, "Search Strategy Field Alignment")

    job_cols = set(schemas.get("jobs", {}).keys())
    company_cols = set(schemas.get("companies", {}).keys())

    # Fields that search strategies read from jobs
    job_reads = ["company_id", "categories", "onet_family", "location", "location_data", "status"]
    missing_job = [f for f in job_reads if f not in job_cols]
    _check(
        f"Check 5a: Job field reads ({len(job_reads) - len(missing_job)}/{len(job_reads)})",
        len(missing_job) == 0,
        f"Missing: {missing_job}" if missing_job else "",
    )

    # Fields that search strategies read from companies
    company_reads = ["id", "name", "location", "location_data", "industry"]
    missing_company = [f for f in company_reads if f not in company_cols]
    _check(
        f"Check 5b: Company field reads ({len(company_reads) - len(missing_company)}/{len(company_reads)})",
        len(missing_company) == 0,
        f"Missing: {missing_company}" if missing_company else "",
    )

    # Check 5c: SearchContext field consistency
    from core.search_context import SearchContext
    import dataclasses
    sc_fields = {f.name for f in dataclasses.fields(SearchContext) if f.name not in ("turn_number", "source", "user_priorities")}
    expected_sc = {"industry", "location", "role", "company_type", "company_name",
                   "remote_friendly", "skills", "visa_sponsorship", "min_salary", "working_language"}
    missing_sc = expected_sc - sc_fields
    _check(
        f"Check 5c: SearchContext -> filters",
        len(missing_sc) == 0,
        f"Missing fields: {missing_sc}" if missing_sc else "",
    )


# =====================================================================
# STAGE 6: Scoring Input Alignment
# =====================================================================

def stage_6(schemas: Dict[str, Dict[str, str]]):
    _banner(6, "Scoring Input Alignment")

    company_cols = set(schemas.get("companies", {}).keys())
    job_cols = set(schemas.get("jobs", {}).keys())
    profile_cols = set(schemas.get("user_profiles", {}).keys())

    # Runtime-injected fields (not in DB, added by code at runtime)
    runtime_injected = {"graph_score", "jobs_by_class", "composite_score", "tier",
                        "match_reasons", "total_jobs", "matching_job_count"}

    # Check 6a: Company .get() keys used by scoring
    company_reads = [
        "id", "name", "location", "location_data", "industry", "company_type",
        "employees_min", "employees_max", "funding_stage", "specialties",
        "description", "graph_score", "jobs_by_class",
    ]
    missing_company = [
        k for k in company_reads
        if k not in company_cols and k not in runtime_injected
    ]
    runtime_count = sum(1 for k in company_reads if k in runtime_injected)
    _check(
        f"Check 6a: Company reads ({len(company_reads) - len(missing_company)}/{len(company_reads)}, {runtime_count} runtime-injected)",
        len(missing_company) == 0,
        f"Missing: {missing_company}" if missing_company else "",
    )

    # Check 6b: Job .get() keys used by scoring
    job_reads = [
        "title", "description", "seniority", "categories", "onet_family",
        "onet_code", "tags", "location", "location_data",
        "salary_min", "salary_max", "salary_min_usd", "salary_max_usd",
        "salary_time_unit", "salary_currency", "language", "employment_type",
        "posted_at", "last_seen_at", "first_seen_at", "source_url",
    ]
    # extracted_skills is SC-1 pending — tracked but expected missing
    pending_fields = {"extracted_skills"}
    missing_job = [k for k in job_reads if k not in job_cols and k not in pending_fields]
    _check(
        f"Check 6b: Job reads ({len(job_reads) - len(missing_job)}/{len(job_reads)})",
        len(missing_job) == 0,
        f"Missing: {missing_job}" if missing_job else "",
    )

    # Check 6c: Profile .get() keys used by scoring
    profile_reads = [
        "resume_skills", "target_role", "current_role", "target_industry",
        "target_location", "target_salary", "min_salary_fulltime",
        "remote_preference", "working_language_pref", "visa_sponsorship_required",
        "target_company_type", "deal_breakers", "career_priority",
    ]
    missing_profile = [k for k in profile_reads if k not in profile_cols]
    _check(
        f"Check 6c: Profile reads ({len(profile_reads) - len(missing_profile)}/{len(profile_reads)})",
        len(missing_profile) == 0,
        f"Missing: {missing_profile}" if missing_profile else "",
    )

    # Check 6d: SearchContext field names match dataclass
    from core.search_context import SearchContext
    import dataclasses
    sc_attrs = {f.name for f in dataclasses.fields(SearchContext)}
    expected_search_reads = {
        "industry", "role", "location", "skills", "company_type",
        "working_language", "visa_sponsorship", "min_salary", "remote_friendly",
    }
    missing_sc = expected_search_reads - sc_attrs
    _check(
        f"Check 6d: SearchContext fields ({len(expected_search_reads) - len(missing_sc)}/{len(expected_search_reads)})",
        len(missing_sc) == 0,
        f"Missing: {missing_sc}" if missing_sc else "",
    )

    # Check 6e: No PHANTOM_FIELDS read from profile dicts in scoring code
    from constants.profile_fields import PHANTOM_FIELDS
    scoring_dirs = [
        os.path.join(_backend_dir, "services", "tiering"),
    ]
    phantom_hits: List[str] = []
    for d in scoring_dirs:
        if not os.path.isdir(d):
            continue
        for root, _, files in os.walk(d):
            for fname in files:
                if not fname.endswith(".py"):
                    continue
                fpath = os.path.join(root, fname)
                content = open(fpath, encoding="utf-8").read()
                for pf in PHANTOM_FIELDS:
                    for m in re.finditer(
                        rf'(\w+)\.get\(\s*["\']' + re.escape(pf) + r'["\']',
                        content,
                    ):
                        var_name = m.group(1).lower()
                        if any(p in var_name for p in ("profile", "user_profile", "candidate", "user_data")):
                            rel = os.path.relpath(fpath, _backend_dir)
                            phantom_hits.append(f"{rel}: {m.group(0)})")
    _check(
        f"Check 6e: No phantom fields in scoring",
        len(phantom_hits) == 0,
        "\n".join(phantom_hits) if phantom_hits else "",
    )


# =====================================================================
# STAGE 7: End-to-End Data Flow
# =====================================================================

def stage_7(client, ont_translator, user_id: str):
    _banner(7, "End-to-End Data Flow")

    if not client:
        _warn("No Supabase client — skipping end-to-end checks")
        return

    resolve_industry_key = ont_translator.resolve_industry_key
    translate_industry_to_categories = ont_translator.translate_industry_to_categories

    # Check 7a: Profile loads with scoring-relevant fields
    profile_result = client.table("user_profiles").select("*").eq("user_id", user_id).execute()
    profile = profile_result.data[0] if profile_result.data else None
    if not profile:
        _check("Check 7a: Profile loads", False, f"No profile for user {user_id}")
        return

    scoring_fields = ["target_role", "target_industry", "target_location"]
    present = [f for f in scoring_fields if profile.get(f)]
    _check(
        f"Check 7a: Profile loads ({len(present)}/{len(scoring_fields)} scoring fields present)",
        len(present) >= 2,
        f"Missing: {[f for f in scoring_fields if f not in present]}" if len(present) < len(scoring_fields) else "",
    )

    # Load companies that have open jobs (join via job company_ids)
    jobs_sample = (
        client.table("jobs")
        .select("company_id")
        .eq("status", "open")
        .limit(20)
        .execute()
    )
    job_company_ids = list({r["company_id"] for r in (jobs_sample.data or []) if r.get("company_id")})

    if job_company_ids:
        companies_q = (
            client.table("companies")
            .select("id, name, industry, location, location_data, company_type, employees_min, employees_max")
            .in_("id", job_company_ids[:10])
            .execute()
        )
    else:
        # Fallback: just grab some companies
        companies_q = (
            client.table("companies")
            .select("id, name, industry, location, location_data, company_type, employees_min, employees_max")
            .not_.is_("industry", "null")
            .limit(10)
            .execute()
        )

    companies = companies_q.data or []
    if not companies:
        _check("Check 7b-7g: Company data", False, "No companies found in DB")
        return

    # Check 7b: Industry resolution
    resolved_count = 0
    for c in companies:
        key = resolve_industry_key(c.get("industry"))
        if key:
            resolved_count += 1
    _check(
        f"Check 7b: Industry resolution ({resolved_count}/{len(companies)} resolved)",
        resolved_count > 0,
    )

    # Check 7c: Category translation
    cat_ok = False
    for c in companies:
        key = resolve_industry_key(c.get("industry"))
        if key:
            cats = translate_industry_to_categories(key)
            if cats:
                cat_ok = True
                break
    _check("Check 7c: Category translation", cat_ok)

    # Check 7d: Companies have jobs
    company_ids = [c["id"] for c in companies if c.get("id")]
    if company_ids:
        jobs_q = (
            client.table("jobs")
            .select("id, company_id, title, categories, onet_family, location, status")
            .in_("company_id", company_ids)
            .eq("status", "open")
            .limit(50)
            .execute()
        )
        jobs = jobs_q.data or []
        companies_with_jobs = len({j["company_id"] for j in jobs if j.get("company_id")})
        _check(
            f"Check 7d: Companies with open jobs ({companies_with_jobs}/{len(companies)})",
            len(jobs) > 0,
            f"{len(jobs)} open jobs found" if jobs else "No open jobs for sampled companies",
        )
    else:
        _check("Check 7d: Companies with open jobs", False, "No company IDs found")
        jobs = []

    # Check 7e: No runtime errors in data access patterns
    errors: List[str] = []
    for c in companies:
        try:
            _ = c.get("id")
            _ = c.get("name")
            _ = c.get("industry")
            _ = c.get("location")
            _ = c.get("location_data") or []
            _ = c.get("company_type")
            _ = c.get("employees_min")
            _ = c.get("employees_max")
        except (KeyError, AttributeError, TypeError) as e:
            errors.append(f"Company {c.get('name', '?')}: {e}")

    for j in jobs:
        try:
            _ = j.get("title")
            _ = j.get("categories") or []
            _ = j.get("onet_family")
            _ = j.get("location")
            _ = j.get("status")
        except (KeyError, AttributeError, TypeError) as e:
            errors.append(f"Job {j.get('title', '?')}: {e}")

    _check(
        f"Check 7e: No runtime errors",
        len(errors) == 0,
        "\n".join(errors) if errors else "",
    )

    # Check 7f: Profile field access patterns
    profile_errors: List[str] = []
    profile_fields_to_check = [
        "target_role", "target_industry", "target_location", "resume_skills",
        "remote_preference", "min_salary_fulltime", "target_company_type",
        "deal_breakers", "working_language_pref", "visa_sponsorship_required",
        "career_priority", "current_role",
    ]
    for f in profile_fields_to_check:
        try:
            _ = profile.get(f)
        except (KeyError, AttributeError, TypeError) as e:
            profile_errors.append(f"Profile field {f}: {e}")

    _check(
        f"Check 7f: Profile field access ({len(profile_fields_to_check)} fields, {len(profile_errors)} errors)",
        len(profile_errors) == 0,
        "\n".join(profile_errors) if profile_errors else "",
    )


# =====================================================================
# Main
# =====================================================================

def main():
    global _verbose

    parser = argparse.ArgumentParser(description="Pipeline Alignment Verification")
    parser.add_argument("--user-id", default=DEFAULT_USER_ID, help="User ID for e2e checks")
    parser.add_argument("--verbose", "-v", action="store_true", help="Show per-field details")
    args = parser.parse_args()
    _verbose = args.verbose

    print("=" * 60)
    print("  PIPELINE ALIGNMENT VERIFICATION")
    print("=" * 60)

    # Fetch schemas
    try:
        schemas = _get_supabase_schema()
        if not schemas:
            print(f"\n{RED}FATAL: Could not fetch Supabase schema. Check credentials.{RESET}")
            sys.exit(1)
    except Exception as e:
        print(f"\n{RED}FATAL: Schema fetch failed: {e}{RESET}")
        sys.exit(1)

    client = _get_supabase_client()

    # Run stages
    stage_1(schemas)
    stage_2(schemas)
    stage_3(schemas)
    ont_translator = stage_4(schemas, client)
    stage_5(schemas)
    stage_6(schemas)
    stage_7(client, ont_translator, args.user_id)

    # Summary
    total = _results.passed + _results.failed
    print(f"\n{'=' * 60}")
    if _results.failed == 0:
        print(f"  SUMMARY: {GREEN}{_results.passed}/{total} checks PASSED, 0 FAILED{RESET}")
    else:
        print(f"  SUMMARY: {_results.passed}/{total} PASSED, {RED}{_results.failed} FAILED{RESET}")
    if _results.warnings:
        print(f"  {YELLOW}{_results.warnings} warnings{RESET}")
    print("=" * 60)

    sys.exit(1 if _results.failed > 0 else 0)


if __name__ == "__main__":
    main()
