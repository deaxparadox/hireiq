"""
Central configuration for search pipeline, scoring, and tiering.

All tunable thresholds in one place. Change values here — no code changes needed elsewhere.
"""

# ── Composite Scoring Weights (8-component, Apply-Now scorer) ──────
#
# These weights drive the per-job Apply-Now composite score (0-100) used
# in services/tiering/apply_now_composite_scoring.py. That scorer is
# invoked by company_tiering_service.py:978 for Tier A/B companies with
# matching jobs and produces tiered_company["composite_score"].
#
# NOTE — there is a second, separate weight set in
# services/search/ranker.py: _UNIFIED_WEIGHTS (6-component). The ranker's
# unified scorer runs first and produces the company-level relevance
# score; the Apply-Now scorer then runs per Tier A/B job using the
# weights below for the ApplyNow CTA threshold actions.
#
# The two weight sets exist deliberately: ranker scores companies for
# match relevance; the Apply-Now scorer scores individual jobs for
# action-readiness. Don't unify without changing both UX surfaces.
WEIGHT_ROLE = 0.30          # O*NET / category / title match
WEIGHT_SKILLS = 0.20        # User skills ∩ job extracted_skills
WEIGHT_SENIORITY = 0.15     # Experience level vs job seniority
WEIGHT_SALARY = 0.10        # Target salary vs job salary range
WEIGHT_LOCATION = 0.10      # City / country / remote match
WEIGHT_LANGUAGE = 0.05      # Working language vs job language
WEIGHT_FRESHNESS = 0.07     # Job posting age
WEIGHT_COMPANY_TYPE = 0.03  # Target company type vs company type

_TOTAL_WEIGHT = (
    WEIGHT_ROLE + WEIGHT_SKILLS + WEIGHT_SENIORITY + WEIGHT_SALARY
    + WEIGHT_LOCATION + WEIGHT_LANGUAGE + WEIGHT_FRESHNESS + WEIGHT_COMPANY_TYPE
)
assert abs(_TOTAL_WEIGHT - 1.0) < 1e-9, (
    f"Search config weights must sum to 1.0, got {_TOTAL_WEIGHT:.4f}"
)

# ── Salary Match Scoring ────────────────────────────────────────────
SALARY_FULL_MATCH_SCORE = 1.0    # job.salary_max >= target_salary
SALARY_PARTIAL_MATCH_SCORE = 0.6 # target_salary is within salary range
SALARY_BELOW_SCORE = 0.1         # job.salary_max < target_salary
SALARY_MISSING_SCORE = 0.5       # null salary = neutral (not penalised)

# ── Company Type Match Scoring ──────────────────────────────────────
COMPANY_TYPE_EXACT_SCORE = 1.0
COMPANY_TYPE_RELATED_SCORE = 0.6  # e.g. user wants "startup", company is "private"
COMPANY_TYPE_MISMATCH_SCORE = 0.1

# ── Quality Floor ────────────────────────────────────────────────────
# Minimum composite score (0-100) for a company to appear in results.
# Default 40 — with neutral null signals (0.5), a score of 40+ means
# at least some real signal matches above neutral baseline.
import os
from pathlib import Path

# search_config is imported early (before settings.py fires load_dotenv) via
# the graph.workflow import chain. Load .env here so os.getenv() below picks
# up SEARCH_PIPELINE_TIMEOUT / SEARCH_RETRIEVAL_TIMEOUT. override=False means
# existing env vars (already loaded by settings.py) are never overwritten.
try:
    from dotenv import load_dotenv as _load_dotenv
    _backend = Path(__file__).parent.parent
    _load_dotenv(_backend.parent / ".env", override=False)  # project root first
    _load_dotenv(_backend / ".env", override=False)          # backend/ fallback
except ImportError:
    pass

MIN_SCORE_THRESHOLD = int(os.getenv("MIN_SCORE_THRESHOLD", "40"))

# ── Skills Scoring Bands ──────────────────────────────────────────
# Number of overlapping skills → score
SKILLS_BAND_FULL = 5     # 5+ matches → 1.0
SKILLS_BAND_HIGH = 3     # 3+ matches → 0.8
SKILLS_BAND_MID = 1      # 1+ matches → 0.5
SKILLS_SCORE_FULL = 1.0
SKILLS_SCORE_HIGH = 0.8
SKILLS_SCORE_MID = 0.5
SKILLS_SCORE_ZERO = 0.2  # 0 matches

# ── Freshness Decay ───────────────────────────────────────────────
FRESHNESS_RECENT_DAYS = 2     # ≤ 2 days old
FRESHNESS_MODERATE_DAYS = 7   # ≤ 7 days old
FRESHNESS_SCORE_RECENT = 1.0
FRESHNESS_SCORE_MODERATE = 0.7
FRESHNESS_SCORE_OLD = 0.4

# ── Job Age Cutoff ───────────────────────────────────────────────
# MAX_JOB_AGE_DAYS moved to settings.max_job_age_days (env-driven via
# MAX_JOB_AGE_DAYS) so the cutoff can be tightened at runtime without
# a redeploy. A module-level constant here would be captured at import
# time and frozen, defeating the env-override.

# ── Role Match Scoring ───────────────────────────────────────────
# Scores for different role-match signal strengths in _role_match_component_for_job
ROLE_MATCH_ONET_EXACT = 1.0    # exact O*NET code match
ROLE_MATCH_ONET_FAMILY = 0.8   # O*NET family match
ROLE_MATCH_CATEGORY = 0.5      # PredictLeads category overlap
ROLE_MATCH_TITLE = 0.3         # ontology title match
ROLE_MATCH_SKILLS_BOOST = 0.1  # additive boost for skill overlap

# ── Tier Default Scores ──────────────────────────────────────────
# Fallback composite scores when scoring hasn't run for a company
TIER_DEFAULT_SCORES = {"A": 80, "B": 60, "C": 40}

# ── Seniority ─────────────────────────────────────────────────────
SENIORITY_MISALIGNMENT_PENALTY = 0.6  # multiplier when >50% jobs misaligned

# ── Location Scoring ──────────────────────────────────────────────
LOCATION_CONTINENT_MATCH_SCORE = 0.4

# ── Company Size Detection ────────────────────────────────────────
STARTUP_MAX_EMPLOYEES = 50
ENTERPRISE_MIN_EMPLOYEES = 5000

# ── Mode Filter Config ────────────────────────────────────────────
# Per-mode thresholds for composite floor and action assignment.
# composite_floor: minimum score to include in results
# threshold_auto: score ≥ this → auto_draft action
# threshold_show: score ≥ this → recommend action
# threshold_watch: score ≥ this → watchlist action
MODE_FILTER_CONFIG = {
    "browse": {
        "composite_floor": 0,        # show everything with a matching job
        "skip_ignore_filter": True,   # discovery UI — recall over precision
        "threshold_auto": 90,
        "threshold_show": 75,
        "threshold_watch": 60,
    },
    "chat": {
        "composite_floor": 0,         # same as browse — let results through
        "skip_ignore_filter": True,   # same as browse — recall over precision
        "threshold_auto": 90,
        "threshold_show": 75,
        "threshold_watch": 40,
    },
    "auto_draft": {
        "composite_floor": 60,        # high precision — only strong matches
        "skip_ignore_filter": False,
        "threshold_auto": 85,
        "threshold_show": 70,
        "threshold_watch": 55,
    },
}
MODE_FILTER_DEFAULT = MODE_FILTER_CONFIG["chat"]

# ── Search Pipeline ───────────────────────────────────────────────
SEARCH_CACHE_TTL_SECONDS = 300     # 5 min cache
SEARCH_CACHE_MAX_ENTRIES = 1000
SEARCH_PIPELINE_TIMEOUT = float(os.getenv("SEARCH_PIPELINE_TIMEOUT", "15"))  # override in local dev: SEARCH_PIPELINE_TIMEOUT=30
RETRIEVAL_TIMEOUT = float(os.getenv("SEARCH_RETRIEVAL_TIMEOUT", "10"))  # single DB retrieval timeout (seconds)

# ── Search Limits ─────────────────────────────────────────────────
MAX_COMPANIES_PER_SEARCH = 10
MIN_DB_RESULTS_BEFORE_LLM_FALLBACK = 2

# ── Tiering Job Limits ────────────────────────────────────────────
TIERING_MAX_TOTAL_JOBS = 1000      # company_tiering_service
TIERING_MAX_JOBS_PER_COMPANY = 100
JOB_MATCHING_MAX_TOTAL_JOBS = 500  # job_matching_service
JOB_MATCHING_MAX_JOBS_PER_COMPANY = 100

# ── Intent Scoring Thresholds (HS-2) ────────────────────────────
INTENT_GRADE_A_THRESHOLD = 70
INTENT_GRADE_B_THRESHOLD = 50
INTENT_GRADE_C_THRESHOLD = 25
INTENT_GRADE_D_THRESHOLD = 10
INTENT_SCORE_PHASE1_CAP = 90
