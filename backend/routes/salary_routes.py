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

from middleware.auth import require_auth

logger = logging.getLogger(__name__)
router = APIRouter(tags=["salary"])

_MAX_ROWS = 500
_MIN_SAMPLE = 3  # Return 422 if fewer data points than this


@router.get("/api/salary/benchmark")
async def salary_benchmark(
    role: str = Query(..., min_length=2, description="Job title / role to benchmark"),
    location: Optional[str] = Query(None, description="Location filter (optional)"),
    _current_user=Depends(require_auth),
):
    """
    Return salary statistics for jobs matching role + optional location.

    Stats are in USD (salary_min_usd / salary_max_usd columns).
    Percentiles and median computed server-side from raw job rows.
    """
    from utils.db_auth import db_auth_manager

    if not db_auth_manager.is_available():
        raise HTTPException(status_code=503, detail="Database unavailable")

    # SEC: escape ILIKE wildcards in user-provided role/location so e.g.
    # role="%" doesn't pull every row. PostgREST parameterizes the value
    # so this isn't SQLi — purely a result-set-blowup / timing guard.
    from utils.sql import escape_ilike
    safe_role = escape_ilike(role.strip())
    safe_location = escape_ilike(location.strip()) if location else ""

    try:
        query = (
            db_auth_manager.supabase.table("jobs")
            .select("salary_min_usd, salary_max_usd, salary_min, salary_max, salary_currency, location")
            .ilike("title", f"%{safe_role}%")
            .not_.is_("salary_max_usd", "null")
            .limit(_MAX_ROWS)
        )
        if safe_location:
            query = query.ilike("location", f"%{safe_location}%")

        result = query.execute()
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
