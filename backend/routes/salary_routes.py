"""
Salary benchmark route.

GET /api/salary/benchmark?role=<role>&location=<location>

Queries the jobs table for salary data matching the role (fuzzy title match)
and optional location, then returns aggregated statistics in USD.
Useful for showing users how their target salary compares to market.
"""
import logging
import statistics
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from middleware.auth import require_auth

logger = logging.getLogger(__name__)
router = APIRouter(tags=["salary"])


class SalaryStats(BaseModel):
    median_usd: int
    p25_usd: int
    p75_usd: int
    floor_usd: Optional[int] = None
    ceiling_usd: int
    currency: str = "USD"


class SalaryBenchmarkResult(BaseModel):
    role: str
    location: Optional[str] = None
    sample_count: int = Field(..., ge=0)
    message: Optional[str] = None
    stats: Optional[SalaryStats] = None

_MAX_ROWS = 500
_MIN_SAMPLE = 3  # Return 422 if fewer data points than this


@router.get("/salary/benchmark", response_model=SalaryBenchmarkResult)
async def salary_benchmark(
    role: str = Query(..., min_length=2, description="Job title / role to benchmark"),
    location: Optional[str] = Query(None, description="Location filter (optional)"),
    profession_key: Optional[str] = Query(None, description="Ontology profession key for synonym expansion"),
    _current_user=Depends(require_auth),
):
    """
    Return salary statistics for jobs matching role + optional location.

    When profession_key is provided, expands the search to all ontology
    synonyms for that profession (e.g. "sales_managers" → Sales Manager,
    Sales Director, Head of Sales, etc.) so we hit enough job rows even
    when the user's raw role string is niche.

    Stats are in USD (salary_min_usd / salary_max_usd columns).
    Percentiles and median computed server-side from raw job rows.
    """
    from utils.db_auth import db_auth_manager

    if not db_auth_manager.is_available():
        raise HTTPException(status_code=503, detail="Database unavailable")

    from utils.sql import escape_ilike

    safe_location = escape_ilike(location.strip()) if location else ""

    # Build search terms: ontology synonyms when available, else raw role
    search_terms: List[str] = []
    if profession_key:
        try:
            from core.ontology_cache import get_ontology_cache
            cache = get_ontology_cache()
            synonyms = cache.get_synonyms_for_term(profession_key, "profession")
            search_terms = [escape_ilike(s.strip()) for s in synonyms if s.strip()]
        except Exception:
            logger.debug("SALARY_BENCHMARK ontology lookup failed for key=%s, falling back to role", profession_key)

    if not search_terms:
        search_terms = [escape_ilike(role.strip())]

    try:
        query = (
            db_auth_manager.supabase.table("jobs")
            .select("salary_min_usd, salary_max_usd, salary_min, salary_max, salary_currency, location")
            .not_.is_("salary_max_usd", "null")
            .limit(_MAX_ROWS)
        )

        if len(search_terms) == 1:
            query = query.ilike("title", f"%{search_terms[0]}%")
        else:
            or_clauses = ",".join(f"title.ilike.%{t}%" for t in search_terms)
            query = query.or_(or_clauses)

        if safe_location:
            query = query.ilike("location", f"%{safe_location}%")

        result = await query.execute()
    except Exception as e:
        logger.error("SALARY_BENCHMARK_QUERY_ERROR role=%s error=%s", role, e)
        raise HTTPException(status_code=500, detail="Failed to fetch salary data")

    rows: List[Dict[str, Any]] = result.data or []

    # Collect max USD values (representative: employer's stated ceiling)
    max_vals = [r["salary_max_usd"] for r in rows if r.get("salary_max_usd")]
    min_vals = [r["salary_min_usd"] for r in rows if r.get("salary_min_usd")]

    if len(max_vals) < _MIN_SAMPLE:
        return {
            "role": role,
            "location": location,
            "sample_count": len(max_vals),
            "message": "Not enough data for this role/location combination",
            "stats": None,
        }

    def _percentile(data: List[float], pct: float) -> float:
        sorted_d = sorted(data)
        n = len(sorted_d)
        idx = (pct / 100) * (n - 1)
        lo, hi = int(idx), min(int(idx) + 1, n - 1)
        return round(sorted_d[lo] + (idx - lo) * (sorted_d[hi] - sorted_d[lo]))

    return {
        "role": role,
        "location": location,
        "sample_count": len(max_vals),
        "stats": {
            "median_usd": round(statistics.median(max_vals)),
            "p25_usd": _percentile(max_vals, 25),
            "p75_usd": _percentile(max_vals, 75),
            "floor_usd": round(min(min_vals)) if min_vals else None,
            "ceiling_usd": round(max(max_vals)),
            "currency": "USD",
        },
    }
