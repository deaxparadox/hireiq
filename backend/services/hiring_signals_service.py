# backend/services/hiring_signals_service.py
"""
HS-LITE: Real hiring signals computed from PredictLeads jobs + companies tables.

Replaces static KG edge weights in persona Market View with real demand data.
Zero DB writes, zero schema changes, zero PL API calls — pure computation.
"""

import logging
import statistics
import time as _time
from datetime import datetime, timezone, timedelta
from typing import Any, Dict, List, Optional, Tuple

from postgrest.exceptions import APIError as PostgrestAPIError

logger = logging.getLogger(__name__)

# Per-industry market signals cache (TTL: 60 min)
# Market signals derive from PredictLeads jobs/companies which sync at most daily.
_market_signals_cache: dict = {}
_MARKET_SIGNALS_TTL: float = 3600.0


# ──────────────────────────────────────────────────────────────────────────────
# Data structures
# ──────────────────────────────────────────────────────────────────────────────

class HiringSignals:
    """Per-company hiring intelligence computed from PredictLeads data."""

    __slots__ = (
        "company_id",
        "active_job_count",
        "jobs_posted_30d",
        "hiring_velocity",       # jobs_posted_30d / max(employees_mid, 1) × 100, capped 0-100
        "hiring_intensity",      # active_job_count / max(employees_mid, 1) × 100, capped 0-100
        "freshness_ratio",       # fraction of active jobs seen within last 30 days
        "fill_rate",             # fraction of jobs that appear closed (last_seen_at > 30d ago)
        "role_diversity",        # distinct title keywords (rough proxy for team breath)
        "seniority_distribution", # dict: seniority → count
        "category_spread",       # number of distinct job categories
        "hiring_activity_score", # composite 0-100
    )

    def __init__(
        self,
        company_id: str,
        active_job_count: int = 0,
        jobs_posted_30d: int = 0,
        hiring_velocity: float = 0.0,
        hiring_intensity: float = 0.0,
        freshness_ratio: float = 0.0,
        fill_rate: float = 0.0,
        role_diversity: int = 0,
        seniority_distribution: Optional[Dict[str, int]] = None,
        category_spread: int = 0,
        hiring_activity_score: float = 0.0,
    ):
        self.company_id = company_id
        self.active_job_count = active_job_count
        self.jobs_posted_30d = jobs_posted_30d
        self.hiring_velocity = hiring_velocity
        self.hiring_intensity = hiring_intensity
        self.freshness_ratio = freshness_ratio
        self.fill_rate = fill_rate
        self.role_diversity = role_diversity
        self.seniority_distribution = seniority_distribution or {}
        self.category_spread = category_spread
        self.hiring_activity_score = hiring_activity_score

    def to_dict(self) -> Dict[str, Any]:
        return {
            "company_id": self.company_id,
            "active_job_count": self.active_job_count,
            "jobs_posted_30d": self.jobs_posted_30d,
            "hiring_velocity": round(self.hiring_velocity, 2),
            "hiring_intensity": round(self.hiring_intensity, 2),
            "freshness_ratio": round(self.freshness_ratio, 3),
            "fill_rate": round(self.fill_rate, 3),
            "role_diversity": self.role_diversity,
            "seniority_distribution": self.seniority_distribution,
            "category_spread": self.category_spread,
            "hiring_activity_score": round(self.hiring_activity_score, 1),
        }


class IndustryDemand:
    """Aggregated hiring demand across companies in a given industry."""

    __slots__ = (
        "target_role",
        "target_industry",
        "total_open_jobs",
        "avg_velocity",
        "avg_intensity",
        "avg_activity_score",
        "jobs_by_seniority",
        "company_count",
        "demand_level",     # "high" | "moderate" | "low"
        "competition_hint", # human-readable string for persona
    )

    def __init__(
        self,
        target_role: str,
        target_industry: str,
        total_open_jobs: int = 0,
        avg_velocity: float = 0.0,
        avg_intensity: float = 0.0,
        avg_activity_score: float = 0.0,
        jobs_by_seniority: Optional[Dict[str, int]] = None,
        company_count: int = 0,
        demand_level: str = "low",
        competition_hint: str = "",
    ):
        self.target_role = target_role
        self.target_industry = target_industry
        self.total_open_jobs = total_open_jobs
        self.avg_velocity = avg_velocity
        self.avg_intensity = avg_intensity
        self.avg_activity_score = avg_activity_score
        self.jobs_by_seniority = jobs_by_seniority or {}
        self.company_count = company_count
        self.demand_level = demand_level
        self.competition_hint = competition_hint

    def to_dict(self) -> Dict[str, Any]:
        return {
            "target_role": self.target_role,
            "target_industry": self.target_industry,
            "total_open_jobs": self.total_open_jobs,
            "avg_velocity": round(self.avg_velocity, 2),
            "avg_intensity": round(self.avg_intensity, 2),
            "avg_activity_score": round(self.avg_activity_score, 1),
            "jobs_by_seniority": self.jobs_by_seniority,
            "company_count": self.company_count,
            "demand_level": self.demand_level,
            "competition_hint": self.competition_hint,
        }


# ──────────────────────────────────────────────────────────────────────────────
# Service
# ──────────────────────────────────────────────────────────────────────────────

_THIRTY_DAYS = timedelta(days=30)
_SIXTY_DAYS = timedelta(days=60)
_NINETY_DAYS = timedelta(days=90)
_TWELVE_MONTHS = timedelta(days=365)

# Demand classification thresholds (based on activity score)
_DEMAND_HIGH_SCORE = 50.0
_DEMAND_MODERATE_SCORE = 20.0


def _parse_ts(value: Any) -> Optional[datetime]:
    """Parse ISO-8601 timestamp string to timezone-aware datetime, or None."""
    if not value or not isinstance(value, str):
        return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except (ValueError, TypeError):
        return None


def _midpoint_employees(company: Dict[str, Any]) -> int:
    """Return employee midpoint or 100 as fallback."""
    lo = company.get("employees_min") or 0
    hi = company.get("employees_max") or 0
    if lo and hi:
        return (lo + hi) // 2
    if hi:
        return hi
    if lo:
        return lo
    return 100  # fallback to avoid division-by-zero


class HiringSignalsService:
    """
    Computes hiring intelligence from PredictLeads jobs + companies tables.

    Design principles:
    - Pure computation: zero DB writes, zero schema changes, zero PL API calls
    - Read-only: fetches from `jobs` and `companies` tables via Supabase REST
    - Fast: <500ms for single company, <2s for batch of 50
    """

    def __init__(self, supabase_client: Any):
        self._db = supabase_client

    # ──────────────────────────────────────────────────────────────────────
    # Public API
    # ──────────────────────────────────────────────────────────────────────

    def compute_signals(
        self,
        company_id: str,
        jobs: List[Dict[str, Any]],
        company: Dict[str, Any],
    ) -> HiringSignals:
        """
        Compute hiring signals for a single company from its job list.

        Args:
            company_id: Supabase company UUID
            jobs: list of job rows for this company (from `jobs` table)
            company: company row (from `companies` table) — used for employee count
        """
        if not jobs:
            return HiringSignals(company_id=company_id)

        now = datetime.now(timezone.utc)
        cutoff_30d = now - _THIRTY_DAYS
        cutoff_60d = now - _SIXTY_DAYS

        active_job_count = len(jobs)
        jobs_posted_30d = 0
        fresh_count = 0
        stale_count = 0
        seniority_dist: Dict[str, int] = {}
        categories_seen: set = set()
        title_words: set = set()

        for job in jobs:
            # Freshness: posted/first_seen within 30 days
            ts_posted = _parse_ts(job.get("first_seen_at")) or _parse_ts(job.get("posted_at"))
            ts_last = _parse_ts(job.get("last_seen_at"))

            if ts_posted and ts_posted >= cutoff_30d:
                jobs_posted_30d += 1

            # Freshness ratio: last seen within 30 days
            if ts_last and ts_last >= cutoff_30d:
                fresh_count += 1
            elif ts_last and ts_last < cutoff_60d:
                stale_count += 1

            # Seniority distribution
            level = (job.get("seniority") or "unknown").lower().strip()
            seniority_dist[level] = seniority_dist.get(level, 0) + 1

            # Category spread
            for cat in (job.get("categories") or []):
                if cat:
                    categories_seen.add(str(cat).lower().strip())

            # Role diversity: distinct title words (naive but cheap)
            title = (job.get("title") or "").lower()
            for word in title.split():
                if len(word) > 3:
                    title_words.add(word)

        freshness_ratio = fresh_count / active_job_count if active_job_count else 0.0
        fill_rate = stale_count / active_job_count if active_job_count else 0.0

        employees = _midpoint_employees(company)
        # Velocity: new jobs per 100 employees per 30 days
        hiring_velocity = min((jobs_posted_30d / employees) * 100, 100.0)
        # Intensity: total open jobs per 100 employees
        hiring_intensity = min((active_job_count / employees) * 100, 100.0)

        # Composite activity score (0-100):
        # - 40% weight on freshness (recent posting = active hiring)
        # - 30% weight on velocity (how fast they're adding roles)
        # - 20% weight on job count (absolute volume)
        # - 10% weight on category spread (how many teams are hiring)
        volume_score = min(active_job_count / 10, 1.0) * 100  # saturates at 10 jobs
        spread_score = min(len(categories_seen) / 5, 1.0) * 100  # saturates at 5 categories

        activity_score = (
            freshness_ratio * 40
            + min(hiring_velocity, 100) * 0.30
            + volume_score * 0.20
            + spread_score * 0.10
        )

        return HiringSignals(
            company_id=company_id,
            active_job_count=active_job_count,
            jobs_posted_30d=jobs_posted_30d,
            hiring_velocity=hiring_velocity,
            hiring_intensity=hiring_intensity,
            freshness_ratio=freshness_ratio,
            fill_rate=fill_rate,
            role_diversity=len(title_words),
            seniority_distribution=seniority_dist,
            category_spread=len(categories_seen),
            hiring_activity_score=round(activity_score, 1),
        )

    async def compute_industry_demand(
        self,
        target_role: str,
        target_industry: str,
        industry_keys: Optional[List[str]] = None,
    ) -> IndustryDemand:
        """
        Aggregate hiring demand across all companies in a given industry.

        Used by portfolio_service._build_market_view() to replace static KG weights.

        Args:
            target_role: e.g. "Machine Learning Engineer"
            target_industry: e.g. "Fintech", "Healthcare"
            industry_keys: Optional ontology keys to expand via
                get_db_label_terms before querying companies.industry.
                Pass when the caller has resolved the display name to
                its underlying ontology key(s); fixes the display-name
                ILIKE miss documented on _fetch_companies_by_industry.
        """
        try:
            companies = await self._fetch_companies_by_industry(
                target_industry, industry_keys=industry_keys
            )
        except (PostgrestAPIError, Exception) as e:  # noqa: BLE001 — best-effort: any failure (typed Postgrest or otherwise) returns empty/no-data so the persona/market view still renders
            logger.warning("HS-LITE: failed to fetch companies for industry=%s: %s", target_industry, e)
            return IndustryDemand(target_role=target_role, target_industry=target_industry)

        if not companies:
            return IndustryDemand(target_role=target_role, target_industry=target_industry)

        company_ids = [c["id"] for c in companies if c.get("id")]
        if not company_ids:
            return IndustryDemand(target_role=target_role, target_industry=target_industry)

        try:
            jobs_by_company = await self._fetch_jobs_for_companies(company_ids)
        except (PostgrestAPIError, Exception) as e:  # noqa: BLE001 — best-effort: any failure (typed Postgrest or otherwise) returns empty/no-data so the persona/market view still renders
            logger.warning("HS-LITE: failed to fetch jobs for industry=%s: %s", target_industry, e)
            return IndustryDemand(target_role=target_role, target_industry=target_industry)

        company_map = {c["id"]: c for c in companies}
        signals_list: List[HiringSignals] = []

        for cid, jobs in jobs_by_company.items():
            company = company_map.get(cid, {})
            sig = self.compute_signals(cid, jobs, company)
            signals_list.append(sig)

        # Companies with no jobs still count toward company_count
        company_count = len(companies)

        if not signals_list:
            return IndustryDemand(
                target_role=target_role,
                target_industry=target_industry,
                company_count=company_count,
            )

        total_open = sum(s.active_job_count for s in signals_list)
        avg_velocity = sum(s.hiring_velocity for s in signals_list) / len(signals_list)
        avg_intensity = sum(s.hiring_intensity for s in signals_list) / len(signals_list)
        avg_score = sum(s.hiring_activity_score for s in signals_list) / len(signals_list)

        # Aggregate seniority counts
        jobs_by_seniority: Dict[str, int] = {}
        for sig in signals_list:
            for level, count in sig.seniority_distribution.items():
                jobs_by_seniority[level] = jobs_by_seniority.get(level, 0) + count

        demand_level = _classify_demand_by_score(avg_score)
        competition_hint = _build_competition_hint(
            total_open_jobs=total_open,
            avg_score=avg_score,
            target_role=target_role,
            target_industry=target_industry,
        )

        logger.info(
            "HS-LITE: industry_demand industry=%s | companies=%d | open_jobs=%d | avg_score=%.1f | demand=%s",
            target_industry, company_count, total_open, avg_score, demand_level,
        )

        return IndustryDemand(
            target_role=target_role,
            target_industry=target_industry,
            total_open_jobs=total_open,
            avg_velocity=avg_velocity,
            avg_intensity=avg_intensity,
            avg_activity_score=avg_score,
            jobs_by_seniority=jobs_by_seniority,
            company_count=company_count,
            demand_level=demand_level,
            competition_hint=competition_hint,
        )

    async def compute_batch(
        self,
        company_ids: List[str],
    ) -> Dict[str, HiringSignals]:
        """
        Compute signals for multiple companies in one DB round-trip.

        Returns dict: company_id → HiringSignals
        """
        if not company_ids:
            return {}

        try:
            result = await (
                self._db.table("companies")
                .select("id, employees_min, employees_max")
                .in_("id", company_ids)
                .execute()
            )
            company_map = {c["id"]: c for c in (result.data or [])}
        except (PostgrestAPIError, Exception) as e:  # noqa: BLE001 — best-effort: any failure (typed Postgrest or otherwise) returns empty/no-data so the persona/market view still renders
            logger.warning("HS-LITE: batch company fetch failed: %s", e)
            company_map = {}

        try:
            jobs_by_company = await self._fetch_jobs_for_companies(company_ids)
        except (PostgrestAPIError, Exception) as e:  # noqa: BLE001 — best-effort: any failure (typed Postgrest or otherwise) returns empty/no-data so the persona/market view still renders
            logger.warning("HS-LITE: batch jobs fetch failed: %s", e)
            jobs_by_company = {}

        out: Dict[str, HiringSignals] = {}
        for cid in company_ids:
            jobs = jobs_by_company.get(cid, [])
            company = company_map.get(cid, {})
            out[cid] = self.compute_signals(cid, jobs, company)

        return out

    async def compute_market_signals(
        self,
        target_role: str,
        target_industry: str,
        industry_keys: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """Compute three-axis market signals for a single industry.

        Returns dict with keys: activity, job_count_90d, employer_count, fill_speed.
        Cached per industry for 60 minutes — market data changes at most daily.

        When industry_keys is provided, the company-fetch step uses
        ontology expansion instead of display-name ILIKE — see
        _fetch_companies_by_industry. The cache key also switches to
        the sorted set of ontology keys so two callers with the same
        display name but different upstream keys don't collide.

        NOTE — bumping this code invalidates existing market_signals
        cache entries because the cache key shape changes when a caller
        starts passing industry_keys. That's intentional: the legacy
        display-name path was returning empty results for almost every
        industry, so cached "no_data" values should not survive.
        """
        if industry_keys:
            cache_key = "|".join(sorted(k.lower() for k in industry_keys if k))
        else:
            cache_key = target_industry.lower().strip()

        cached = _market_signals_cache.get(cache_key)
        if cached and (_time.time() - cached["ts"]) < _MARKET_SIGNALS_TTL:
            logger.debug("market_signals cache hit for key=%s", cache_key)
            return cached["value"]

        result = await self._compute_market_signals_live(
            target_role, target_industry, industry_keys=industry_keys
        )
        _market_signals_cache[cache_key] = {"value": result, "ts": _time.time()}
        return result

    async def _compute_market_signals_live(
        self,
        target_role: str,
        target_industry: str,
        industry_keys: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """Live DB computation — called only on cache miss."""
        try:
            companies = await self._fetch_companies_by_industry(
                target_industry, industry_keys=industry_keys
            )
        except (PostgrestAPIError, Exception) as e:  # noqa: BLE001 — best-effort: any failure (typed Postgrest or otherwise) returns empty/no-data so the persona/market view still renders
            logger.warning("HS market_signals: fetch companies failed for %s: %s", target_industry, e)
            return {"activity": "no_data", "job_count_90d": 0, "employer_count": None, "fill_speed": None}

        if not companies:
            return {"activity": "no_data", "job_count_90d": 0, "employer_count": None, "fill_speed": None}

        company_ids = [c["id"] for c in companies if c.get("id")]
        if not company_ids:
            return {"activity": "no_data", "job_count_90d": 0, "employer_count": None, "fill_speed": None}

        try:
            all_jobs = await self._fetch_jobs_for_market_signals(company_ids)
        except (PostgrestAPIError, Exception) as e:  # noqa: BLE001 — best-effort: any failure (typed Postgrest or otherwise) returns empty/no-data so the persona/market view still renders
            logger.warning("HS market_signals: fetch jobs failed for %s: %s", target_industry, e)
            return {"activity": "no_data", "job_count_90d": 0, "employer_count": None, "fill_speed": None}

        now = datetime.now(timezone.utc)
        cutoff_90d = now - _NINETY_DAYS

        # Activity: jobs first seen in last 90 days
        job_count_90d = 0
        for job in all_jobs:
            ts = _parse_ts(job.get("first_seen_at"))
            if ts and ts >= cutoff_90d:
                job_count_90d += 1

        if job_count_90d >= 10:
            activity = "active_hiring"
        elif job_count_90d >= 3:
            activity = "some_hiring"
        elif job_count_90d >= 1:
            activity = "limited"
        else:
            activity = "no_data"

        # Employer breadth: distinct companies with open jobs
        open_company_ids = set()
        for job in all_jobs:
            if job.get("status") == "open" and job.get("company_id"):
                open_company_ids.add(job["company_id"])
        employer_count = len(open_company_ids) if open_company_ids else None

        # Fill speed: median days to close for closed/filled jobs
        fill_days: List[float] = []
        for job in all_jobs:
            if job.get("status") in ("closed", "filled"):
                ts_first = _parse_ts(job.get("first_seen_at"))
                ts_last = _parse_ts(job.get("last_seen_at"))
                if ts_first and ts_last and ts_last > ts_first:
                    fill_days.append((ts_last - ts_first).total_seconds() / 86400)

        fill_speed = None
        if len(fill_days) >= 3:
            fill_days.sort()
            median = fill_days[len(fill_days) // 2]
            if median < 30:
                fill_speed = "fast"
            elif median <= 60:
                fill_speed = "normal"
            else:
                fill_speed = "slow"

        # Audit fix #3 — salary benchmark from the same job pull. We use
        # midpoint of (salary_min_usd, salary_max_usd) per job when both
        # are present; min OR max alone when only one side is available;
        # skip jobs where neither is set. Reports p25 / p50 / p75 plus
        # sample size so the frontend can show "23 jobs sampled" when
        # rendering. Returns None values when fewer than 5 priced jobs
        # exist (insufficient signal).
        salary_p25, salary_p50, salary_p75, salary_n = _aggregate_salary_percentiles(all_jobs)

        logger.info(
            "HS market_signals: industry=%s | jobs_90d=%d | employers=%s | fill_speed=%s | "
            "salary_p50=%s (n=%d)",
            target_industry, job_count_90d, employer_count, fill_speed,
            salary_p50, salary_n,
        )

        return {
            "activity": activity,
            "job_count_90d": job_count_90d,
            "employer_count": employer_count,
            "fill_speed": fill_speed,
            "salary_p25_usd": salary_p25,
            "salary_p50_usd": salary_p50,
            "salary_p75_usd": salary_p75,
            "salary_sample_size": salary_n,
        }

    # ──────────────────────────────────────────────────────────────────────
    # Private helpers
    # ──────────────────────────────────────────────────────────────────────

    async def _fetch_companies_by_industry(
        self,
        industry: str,
        industry_keys: Optional[List[str]] = None,
    ) -> List[Dict[str, Any]]:
        """Fetch companies whose industry matches (case-insensitive contains).

        Two modes:

        - When industry_keys is provided, expand each ontology key via
          OntologyCache.get_db_label_terms() to get the actual LinkedIn
          labels stored in companies.industry, then build an OR query.
          This is the path used by the persona market view and any other
          caller that has resolved ontology keys upstream.
        - Otherwise, fall back to a raw ILIKE on the display-name string
          (the legacy behavior). Backward compatible — no caller is
          required to pass keys.

        The display-name path was the original Market Outlook bug:
        passing "Retail & E-Commerce" never matched the LinkedIn label
        "Retail" stored in the DB. Ontology expansion fixes it because
        get_db_label_terms returns the actual stored labels.
        """
        # SEC: escape ILIKE wildcards in user-provided strings so e.g.
        # "%" doesn't return every company. PostgREST parameterizes the
        # value so this isn't SQLi — purely a result-set-blowup guard.
        from utils.sql import escape_ilike

        search_terms: List[str] = []

        if industry_keys:
            try:
                from core.ontology_cache import get_ontology_cache

                cache = get_ontology_cache()
                seen: set = set()
                for key in industry_keys:
                    for term in cache.get_db_label_terms(key, "industry", limit=15):
                        safe = escape_ilike((term or "").strip())
                        if safe and safe.lower() not in seen:
                            seen.add(safe.lower())
                            search_terms.append(safe)
            except (ImportError, KeyError, AttributeError, RuntimeError) as e:
                # TD1-2: typed except — fall back to the raw ILIKE path
                # if the ontology cache is missing or returns the wrong
                # shape. Same observable behavior as the legacy code path.
                logger.debug(
                    "ontology expansion failed for keys=%s (%s); falling back to raw ILIKE",
                    industry_keys, e,
                )

        # Fallback: raw industry string (backward-compat with callers
        # that never went through ontology resolution).
        if not search_terms:
            safe_industry = escape_ilike(industry)
            if not safe_industry:
                return []
            search_terms = [safe_industry]

        # Hard ceiling: PostgREST URL length blows up around a few hundred
        # OR clauses. Each ontology key contributes up to 15 labels and
        # the caller may pass a handful of keys; 30 is plenty in practice
        # and safely under any URL-length cliff.
        if len(search_terms) > 30:
            search_terms = search_terms[:30]

        query = self._db.table("companies").select(
            "id, employees_min, employees_max, industry"
        )
        if len(search_terms) == 1:
            query = query.ilike("industry", f"%{search_terms[0]}%")
        else:
            or_clauses = ",".join(f'industry.ilike."%{t}%"' for t in search_terms)
            query = query.or_(or_clauses)

        result = await query.limit(200).execute()
        return result.data or []

    async def _fetch_jobs_for_companies(
        self,
        company_ids: List[str],
    ) -> Dict[str, List[Dict[str, Any]]]:
        """
        Fetch active jobs for a list of company IDs.
        Returns dict: company_id → list of job rows.

        PostgREST caps results at 1000 rows per request, so batch
        the company_ids to avoid silent truncation.
        """
        if not company_ids:
            return {}

        grouped: Dict[str, List[Dict[str, Any]]] = {}
        _BATCH = 100
        for i in range(0, len(company_ids), _BATCH):
            chunk = company_ids[i : i + _BATCH]
            result = await (
                self._db.table("jobs")
                .select(
                    "id, company_id, title, seniority, categories, status, "
                    "first_seen_at, posted_at, last_seen_at"
                )
                .in_("company_id", chunk)
                .eq("status", "open")
                .limit(1000)
                .execute()
            )
            for job in (result.data or []):
                cid = job.get("company_id")
                if cid:
                    grouped.setdefault(cid, []).append(job)
        return grouped

    async def _fetch_jobs_for_market_signals(
        self,
        company_ids: List[str],
    ) -> List[Dict[str, Any]]:
        """Fetch ALL jobs (not just open) with first_seen_at in last 12 months.

        Returns flat list of job rows for market signal computation.
        SELECT includes salary_min_usd / salary_max_usd so the same
        per-industry pull powers both the hiring-signals computation
        and the salary benchmark (audit fix #3) without a second DB
        round-trip.

        PostgREST caps results at 1000 rows per request, so batch
        the company_ids to avoid silent truncation.
        """
        if not company_ids:
            return []

        cutoff = (datetime.now(timezone.utc) - _TWELVE_MONTHS).isoformat()
        all_jobs: List[Dict[str, Any]] = []
        _BATCH = 50
        for i in range(0, len(company_ids), _BATCH):
            chunk = company_ids[i : i + _BATCH]
            result = await (
                self._db.table("jobs")
                .select(
                    "id, company_id, status, first_seen_at, last_seen_at, "
                    "salary_min_usd, salary_max_usd"
                )
                .in_("company_id", chunk)
                .gte("first_seen_at", cutoff)
                .limit(1000)
                .execute()
            )
            all_jobs.extend(result.data or [])
        return all_jobs


# ──────────────────────────────────────────────────────────────────────────────
# Pure helper functions
# ──────────────────────────────────────────────────────────────────────────────

# Audit fix #3 — minimum priced-job sample before we'll publish a salary
# benchmark. Below this we return None to avoid quoting a "median" off
# 1-2 outlier postings.
_SALARY_MIN_SAMPLE = 5


def _aggregate_salary_percentiles(
    jobs: List[Dict[str, Any]],
) -> Tuple[Optional[int], Optional[int], Optional[int], int]:
    """Compute p25 / p50 / p75 of USD salaries from a job list.

    Per-job salary is the midpoint of (salary_min_usd, salary_max_usd)
    when both are present; min or max alone when only one side is set;
    skipped when neither is set. Returns (None, None, None, 0) when the
    priced sample is below _SALARY_MIN_SAMPLE so we don't publish a
    misleading median from 1-2 jobs.

    Returns (p25, p50, p75, sample_size). Percentiles are integer USD;
    using statistics.quantiles(method="inclusive") for n=4 gives the
    standard quartile cuts.
    """
    samples: List[float] = []
    for job in jobs:
        smin = job.get("salary_min_usd")
        smax = job.get("salary_max_usd")
        if smin is not None and smax is not None:
            try:
                lo = float(smin)
                hi = float(smax)
                if lo > 0 and hi > 0:
                    samples.append((lo + hi) / 2.0)
                    continue
            except (TypeError, ValueError):
                pass
        # Fall through: only one side present, or both invalid
        for v in (smin, smax):
            if v is None:
                continue
            try:
                f = float(v)
            except (TypeError, ValueError):
                continue
            if f > 0:
                samples.append(f)
                break

    n = len(samples)
    if n < _SALARY_MIN_SAMPLE:
        return None, None, None, n

    samples.sort()
    # statistics.quantiles n=4 returns the 3 cut points between the 4
    # quartiles → indexes 0, 1, 2 are p25, p50, p75.
    quartiles = statistics.quantiles(samples, n=4, method="inclusive")
    return int(quartiles[0]), int(quartiles[1]), int(quartiles[2]), n


def _classify_demand_by_score(avg_score: float) -> str:
    if avg_score >= _DEMAND_HIGH_SCORE:
        return "high"
    if avg_score >= _DEMAND_MODERATE_SCORE:
        return "moderate"
    return "low"


def _build_competition_hint(
    total_open_jobs: int,
    avg_score: float,
    target_role: str,
    target_industry: str,
) -> str:
    """Human-readable market hint for the persona Market View."""
    if total_open_jobs == 0:
        return f"No open {target_role} roles found in {target_industry} right now."

    role_short = target_role.split(" ")[0] if " " in target_role else target_role

    if avg_score >= _DEMAND_HIGH_SCORE:
        return (
            f"{total_open_jobs} open {role_short} roles in {target_industry} — "
            f"active hiring market."
        )
    if avg_score >= _DEMAND_MODERATE_SCORE:
        return (
            f"{total_open_jobs} open {role_short} roles in {target_industry} — "
            f"moderate activity."
        )
    return (
        f"{total_open_jobs} open {role_short} roles in {target_industry} — "
        f"limited hiring activity."
    )


# ──────────────────────────────────────────────────────────────────────────────
# Singleton getter
# ──────────────────────────────────────────────────────────────────────────────

_instance: Optional[HiringSignalsService] = None


async def get_hiring_signals_service() -> Optional[HiringSignalsService]:
    """Return the shared HiringSignalsService instance, or None if DB unavailable."""
    global _instance
    if _instance is not None:
        return _instance
    try:
        from utils.db_auth import get_shared_supabase
        client, err = await get_shared_supabase()
        if client is None:
            logger.warning("HS-LITE: Supabase client unavailable (%s), service disabled", err)
            return None
        _instance = HiringSignalsService(client)
        return _instance
    except Exception as e:  # noqa: BLE001 — singleton init: any failure disables the feature gracefully (None) rather than crashing import-time
        logger.warning("HS-LITE: failed to init HiringSignalsService: %s", e)
        return None
