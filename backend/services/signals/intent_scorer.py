"""
HS-2: Intent scoring — pure computation module.

Follows the match_reasons.py pattern: pure functions, no DB queries,
called from ranker with pre-fetched data.
"""

import logging
from typing import Any, Dict, List, Optional, Tuple

from config.search_config import (
    INTENT_GRADE_A_THRESHOLD,
    INTENT_GRADE_B_THRESHOLD,
    INTENT_GRADE_C_THRESHOLD,
    INTENT_GRADE_D_THRESHOLD,
    INTENT_SCORE_PHASE1_CAP,
)

logger = logging.getLogger(__name__)


def compute_intent_grade(hiring_activity_score: float) -> Tuple[str, int]:
    """
    Map a hiring_activity_score (0-100) to an intent grade (A-F) and capped score.

    Phase 1 caps at INTENT_SCORE_PHASE1_CAP (90) — momentum signals (HS-3)
    will unlock the full 100 range.
    """
    capped = min(hiring_activity_score, INTENT_SCORE_PHASE1_CAP)
    score = int(round(capped))

    if score >= INTENT_GRADE_A_THRESHOLD:
        return "A", score
    elif score >= INTENT_GRADE_B_THRESHOLD:
        return "B", score
    elif score >= INTENT_GRADE_C_THRESHOLD:
        return "C", score
    elif score >= INTENT_GRADE_D_THRESHOLD:
        return "D", score
    else:
        return "F", score


def _build_intent_signals(signals: Dict[str, Any]) -> List[str]:
    """Build human-readable intent signal descriptions from raw hiring signals."""
    reasons: List[str] = []

    activity = signals.get("hiring_activity_score", 0)
    velocity = signals.get("hiring_velocity", 0)
    intensity = signals.get("hiring_intensity", 0)
    freshness = signals.get("freshness_ratio", 0)
    active_jobs = signals.get("active_job_count", 0)
    posted_30d = signals.get("jobs_posted_30d", 0)

    if activity >= INTENT_GRADE_A_THRESHOLD:
        reasons.append(f"Very high hiring activity ({int(activity)}/100)")
    elif activity >= INTENT_GRADE_B_THRESHOLD:
        reasons.append(f"Active hiring ({int(activity)}/100)")
    elif activity >= INTENT_GRADE_C_THRESHOLD:
        reasons.append(f"Moderate hiring activity ({int(activity)}/100)")

    if velocity >= 5:
        reasons.append(f"High hiring velocity ({velocity:.1f} jobs/week)")
    elif velocity >= 2:
        reasons.append(f"Steady hiring pace ({velocity:.1f} jobs/week)")

    if freshness >= 0.7:
        reasons.append("Most postings are recent")

    if posted_30d >= 10:
        reasons.append(f"{posted_30d} jobs posted in last 30 days")
    elif posted_30d >= 3:
        reasons.append(f"{posted_30d} recent job postings")

    if intensity >= 0.05:
        reasons.append("High hiring-to-headcount ratio")

    return reasons[:4]


def score_company_intent(
    company: Dict[str, Any],
    hiring_signals: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Score a single company's hiring intent.

    Returns dict with intent_grade, intent_score, intent_signals.
    Falls back to grade F if no signals available.
    """
    if not hiring_signals:
        return {
            "intent_grade": "F",
            "intent_score": 0,
            "intent_signals": [],
        }

    activity_score = hiring_signals.get("hiring_activity_score", 0)
    grade, score = compute_intent_grade(activity_score)

    return {
        "intent_grade": grade,
        "intent_score": score,
        "intent_signals": _build_intent_signals(hiring_signals),
    }


def score_batch_intent(
    companies: List[Dict[str, Any]],
    signals_map: Optional[Dict[str, Dict[str, Any]]] = None,
) -> None:
    """
    Mutate company dicts in-place, adding intent_grade, intent_score, intent_signals.

    Same pattern as match_reasons loop in ranker — iterates and mutates.
    """
    if not signals_map:
        signals_map = {}

    for company in companies:
        cid = str(company.get("company_id") or company.get("id") or "")
        signals = signals_map.get(cid)
        result = score_company_intent(company, signals)
        company["intent_grade"] = result["intent_grade"]
        company["intent_score"] = result["intent_score"]
        company["intent_signals"] = result["intent_signals"]
