"""
Pipeline vs DB: Compare execute_core_search results against direct Supabase queries.

Usage:
    source venv/bin/activate
    python tests/pipeline_vs_db.py
"""

import asyncio
import logging
import os
import sys
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Set

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from graph.components.search.utils import get_supabase_client
from services.search.core_search_service import (
    CoreSearchInput,
    execute_core_search,
)

logging.basicConfig(level=logging.WARNING)
logger = logging.getLogger(__name__)


@dataclass
class TestCase:
    label: str
    industry: Optional[str] = None
    role: Optional[str] = None
    location: Optional[str] = None


CASES = [
    TestCase(label="fintech amsterdam", industry="Financial Services", location="Amsterdam"),
    TestCase(label="manufacturing NL", industry="Manufacturing", location="Netherlands"),
    TestCase(label="SWE NL", role="Software Engineer", location="Netherlands"),
    TestCase(label="healthcare NL", industry="Healthcare", location="Netherlands"),
    TestCase(label="QE medical", role="Quality Engineer", industry="Medical Device"),
]


def _company_ids_with_open_jobs(client: Any, restrict_to: Optional[Set[str]] = None) -> Set[str]:
    """Get company_ids that have at least one open job.

    If restrict_to is provided, only check those company_ids (avoids 87k row scan).
    Otherwise paginates through all open jobs (PostgREST caps at 1000 per request).
    """
    if restrict_to:
        # Batch check: only these company_ids
        batch = list(restrict_to)
        ids: Set[str] = set()
        for i in range(0, len(batch), 200):
            chunk = batch[i : i + 200]
            r = (
                client.table("jobs")
                .select("company_id")
                .eq("status", "open")
                .in_("company_id", chunk)
                .limit(1000)
                .execute()
            )
            ids.update(row["company_id"] for row in (r.data or []))
        return ids

    # Full scan with pagination (1000 rows per page)
    all_ids: Set[str] = set()
    offset = 0
    page_size = 1000
    while True:
        r = (
            client.table("jobs")
            .select("company_id")
            .eq("status", "open")
            .limit(page_size)
            .offset(offset)
            .execute()
        )
        rows = r.data or []
        all_ids.update(row["company_id"] for row in rows)
        if len(rows) < page_size:
            break
        offset += page_size
    return all_ids


def _query_db_direct(
    client: Any,
    industry: Optional[str],
    role: Optional[str],
    location: Optional[str],
) -> List[Dict]:
    """Direct Supabase query: companies matching criteria with open jobs."""
    # Step 1: query companies with industry/location filters
    # Location: search both `location` (text) and `location_data` (JSONB) columns
    # to match what the pipeline does via _build_location_or_clause.
    query = client.table("companies").select("id, name, industry, location")

    if industry:
        query = query.ilike("industry", f"%{industry}%")
    if location:
        loc_clauses = [f"location.ilike.%{location}%"]
        loc_clauses.append(f'location_data.cs.[{{"city":"{location}"}}]')
        loc_clauses.append(f'location_data.cs.[{{"country":"{location}"}}]')
        query = query.or_(",".join(loc_clauses))

    result = query.limit(1000).execute()
    candidate_companies = result.data or []

    # Step 2: filter to companies that have open jobs (batch lookup)
    candidate_ids = {c["id"] for c in candidate_companies}
    open_job_ids = _company_ids_with_open_jobs(client, restrict_to=candidate_ids) if candidate_ids else set()
    companies = [c for c in candidate_companies if c["id"] in open_job_ids]

    # Step 3: if role specified, further filter to companies with matching job titles
    if role:
        company_ids = {c["id"] for c in companies} if companies else set()
        target_ids = company_ids if company_ids else open_job_ids

        job_q = (
            client.table("jobs")
            .select("company_id")
            .eq("status", "open")
            .ilike("title", f"%{role}%")
        )
        if company_ids:
            job_q = job_q.in_("company_id", list(company_ids))
        job_result = job_q.limit(2000).execute()
        role_company_ids = {r["company_id"] for r in (job_result.data or [])}

        if company_ids:
            companies = [c for c in companies if c["id"] in role_company_ids]
        else:
            # role-only (no industry/location filter applied yet)
            if role_company_ids:
                cq = client.table("companies").select("id, name, industry, location")
                cq = cq.in_("id", list(role_company_ids))
                companies = (cq.limit(500).execute()).data or []
            else:
                companies = []

    return companies


async def _run_pipeline(
    case: TestCase,
    limit: int = 50,
) -> List[Dict]:
    """Run the same criteria through execute_core_search."""
    raw_fields: Dict[str, Any] = {}
    explicit: Set[str] = set()

    if case.industry:
        raw_fields["target_industry"] = case.industry
        explicit.add("target_industry")
    if case.role:
        raw_fields["target_role"] = case.role
        explicit.add("target_role")
    if case.location:
        raw_fields["location"] = case.location
        explicit.add("location")

    search_input = CoreSearchInput(
        raw_fields=raw_fields,
        explicit_fields=explicit,
    )

    result = await execute_core_search(
        search_input=search_input,
        mode="browse",
        limit=limit,
        thread_id=f"pvdb-{case.label}",
        use_profile_fallback=False,
    )

    return result.companies if result.success else []


def _print_report(
    label: str,
    db_companies: List[Dict],
    pipeline_companies: List[Dict],
) -> None:
    actionable = [c for c in pipeline_companies if c.get("agent_action") != "ignore"]
    ignored = [c for c in pipeline_companies if c.get("agent_action") == "ignore"]

    # Retrieval coverage (all pipeline results vs DB)
    all_pipe_ids = {c.get("id") or c.get("company_id") for c in pipeline_companies}
    # Actionable coverage (non-ignore pipeline results vs DB)
    act_pipe_ids = {c.get("id") or c.get("company_id") for c in actionable}
    db_ids = {c["id"] for c in db_companies}

    retrieval_overlap = db_ids & all_pipe_ids
    actionable_overlap = db_ids & act_pipe_ids
    missing_ids = db_ids - all_pipe_ids

    missing_names = sorted(
        c["name"] for c in db_companies if c["id"] in missing_ids
    )
    extra_ids = act_pipe_ids - db_ids
    extra_names = sorted(
        (c.get("name") or c.get("company_name", "?"))
        for c in actionable
        if (c.get("id") or c.get("company_id")) in extra_ids
    )

    db_count = len(db_companies)
    ret_cov = f"{len(retrieval_overlap)}/{db_count} ({100 * len(retrieval_overlap) // db_count}%)" if db_count else "n/a"
    act_cov = f"{len(actionable_overlap)}/{db_count} ({100 * len(actionable_overlap) // db_count}%)" if db_count else "n/a"

    print(f"\n{'=' * 60}")
    print(f"  {label}")
    print(f"{'=' * 60}")
    print(f"  DB direct:        {db_count} companies")
    print(f"  Pipeline:         {len(actionable)} actionable + {len(ignored)} ignored = {len(pipeline_companies)} total")
    print(f"  Retrieval cov:    {ret_cov}")
    print(f"  Actionable cov:   {act_cov}")

    if missing_names:
        preview = missing_names[:15]
        print(f"  Missing ({len(missing_names)}): {', '.join(preview)}")
        if len(missing_names) > 15:
            print(f"               ... and {len(missing_names) - 15} more")

    if extra_names:
        preview = extra_names[:10]
        print(f"  Extra ({len(extra_names)}):   {', '.join(preview)}")
        if len(extra_names) > 10:
            print(f"               ... and {len(extra_names) - 10} more")

    scores = [c.get("composite_score", 0) for c in actionable if c.get("composite_score")]
    if scores:
        print(f"  Scores:       min={min(scores):.0f}  avg={sum(scores)/len(scores):.0f}  max={max(scores):.0f}")


async def main() -> None:
    client, err = get_supabase_client()
    if not client:
        print(f"FATAL: Cannot connect to Supabase: {err}")
        sys.exit(1)

    print("Pipeline vs DB — comparing search coverage")
    print(f"Running {len(CASES)} test cases...\n")

    for case in CASES:
        db_companies = _query_db_direct(client, case.industry, case.role, case.location)
        pipeline_companies = await _run_pipeline(case, limit=50)
        _print_report(case.label, db_companies, pipeline_companies)

    print()


if __name__ == "__main__":
    asyncio.run(main())
