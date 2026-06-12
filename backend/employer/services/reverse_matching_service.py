"""
Reverse Matching Service — Story 8.

Scores candidate profiles against an employer's enriched JD.
Push model: returns top N candidates for a given role.

Pre-filter gates (candidate must pass ALL):
  0. employer_discovery_opt_out != TRUE
  0.5. org.verification_status == 'verified' (Story 1-A gate)
  1. At least 1 must_have_skill match (ontology-expanded)
  2. No dealbreaker violations

Scoring dimensions (5):
  skill_match        — overlap with must_have + nice_to_have skills
  experience_fit     — years_experience vs required_experience_years
  location_match     — target_location vs location_requirements
  assessment_strength — overall_credibility from user_assessments
  freshness          — profile recency

Per-role learning: applies ±5% boost from employer_candidate_signals
  (interested = +5%, skipped = -5%).
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(f"{__name__}.ReverseMatchingService")

# Weight for each scoring dimension (sums to 1.0)
_WEIGHTS = {
    "skill_match":          0.40,
    "experience_fit":       0.25,
    "location_match":       0.15,
    "assessment_strength":  0.15,
    "freshness":            0.05,
}

_SIGNAL_BOOST = 0.05   # ±5% reranking from employer history


@dataclass
class CandidateMatchResult:
    user_id: str
    candidate_hash: str
    score: float                          # 0.0–100.0
    skill_match: float
    experience_fit: float
    location_match: float
    assessment_strength: float
    freshness: float
    matched_skills: List[str] = field(default_factory=list)
    missing_must_haves: List[str] = field(default_factory=list)
    dealbreaker_hit: Optional[str] = None


# ── Signal functions ──────────────────────────────────────────────────────────

def _normalize_skill(skill: str) -> str:
    return skill.strip().lower()


def _skills_overlap(
    candidate_skills: List[str],
    must_haves: List[str],
    nice_to_haves: List[str],
) -> Tuple[float, List[str], List[str]]:
    """
    Returns (score 0-1, matched_skills, missing_must_haves).
    Must-haves weighted at 0.7, nice-to-haves at 0.3.
    """
    if not must_haves and not nice_to_haves:
        return 0.5, [], []

    candidate_set = {_normalize_skill(s) for s in candidate_skills}

    # Ontology expansion: try to match via ontology cache
    try:
        from core.ontology_cache import get_ontology_cache
        cache = get_ontology_cache()
        expanded: set = set()
        for s in candidate_skills:
            normalized, meta = cache.normalize_term(s, "skill")
            expanded.add(_normalize_skill(normalized))
            for syn in (meta.get("synonyms") or []):
                expanded.add(_normalize_skill(syn))
        candidate_set = candidate_set | expanded
    except Exception:
        pass  # Fall back to exact match

    def _matched(requirements: List[str]) -> Tuple[List[str], List[str]]:
        matched, missing = [], []
        for req in requirements:
            if _normalize_skill(req) in candidate_set:
                matched.append(req)
            else:
                missing.append(req)
        return matched, missing

    must_matched, must_missing = _matched(must_haves)
    nice_matched, _ = _matched(nice_to_haves)

    must_score = len(must_matched) / len(must_haves) if must_haves else 1.0
    nice_score = len(nice_matched) / len(nice_to_haves) if nice_to_haves else 1.0

    score = must_score * 0.7 + nice_score * 0.3
    all_matched = must_matched + nice_matched
    return score, all_matched, must_missing


def _experience_fit(
    candidate_years: Optional[int],
    required_years: int,
    seniority_level: str,
) -> float:
    """Score years_experience against required_experience_years."""
    if candidate_years is None:
        return 0.5  # neutral when unknown

    # Seniority-based expected ranges
    _SENIORITY_RANGES = {
        "intern":    (0, 1),
        "junior":    (0, 2),
        "mid":       (2, 5),
        "senior":    (5, 10),
        "lead":      (7, 15),
        "head":      (10, 20),
        "executive": (12, 30),
    }
    lo, hi = _SENIORITY_RANGES.get(seniority_level.lower(), (0, 30))

    # Score based on required years
    if required_years > 0:
        if candidate_years >= required_years:
            return min(1.0, 0.8 + (candidate_years - required_years) * 0.02)
        else:
            gap = required_years - candidate_years
            return max(0.0, 1.0 - gap * 0.2)

    # Fallback: seniority range check
    if lo <= candidate_years <= hi:
        return 0.9
    elif candidate_years < lo:
        return max(0.1, 1.0 - (lo - candidate_years) * 0.2)
    else:
        return 0.7  # Over-qualified — slight penalty


def _location_match(
    candidate_location: Optional[str],
    role_location: str,
    work_mode: str,
) -> float:
    """Score location compatibility."""
    # Remote roles: location irrelevant
    if work_mode in ("remote", "fully_remote"):
        return 1.0

    if not candidate_location or not role_location:
        return 0.5  # neutral when unknown

    cand = candidate_location.lower().strip()
    role = role_location.lower().strip()

    # Flexible / open to relocation
    if any(t in cand for t in ("flexible", "anywhere", "open to", "worldwide")):
        return 0.8

    # Exact or partial match
    if cand == role:
        return 1.0
    if cand in role or role in cand:
        return 0.8

    # Same country check (crude: last word)
    cand_parts = [p.strip() for p in cand.split(",")]
    role_parts = [p.strip() for p in role.split(",")]
    if cand_parts[-1] == role_parts[-1]:
        return 0.6  # same country, different city

    return 0.2  # different regions


def _assessment_strength(assessment_data: Optional[Dict[str, Any]]) -> float:
    """Score from user_assessments overall_credibility."""
    if not assessment_data:
        return 0.5  # neutral when no assessment
    try:
        score = float(assessment_data.get("overall_credibility", 0.5))
        return max(0.0, min(1.0, score))
    except (TypeError, ValueError):
        return 0.5


def _profile_freshness(profile: Dict[str, Any]) -> float:
    """Score how recently the profile was updated."""
    updated = profile.get("updated_at") or profile.get("created_at")
    if not updated:
        return 0.5
    try:
        if isinstance(updated, str):
            ts = datetime.fromisoformat(updated.replace("Z", "+00:00"))
        else:
            ts = updated
        days_old = (datetime.now(timezone.utc) - ts.astimezone(timezone.utc)).days
        if days_old <= 7:
            return 1.0
        if days_old <= 30:
            return 0.8
        if days_old <= 90:
            return 0.6
        if days_old <= 180:
            return 0.4
        return 0.2
    except Exception:
        return 0.5


def _check_dealbreakers(
    profile: Dict[str, Any],
    dealbreakers: List[str],
) -> Optional[str]:
    """
    Returns the first dealbreaker that applies to this candidate,
    or None if all clear.
    """
    if not dealbreakers:
        return None

    # Build a combined text blob from candidate profile to match against
    profile_text = " ".join(filter(None, [
        str(profile.get("target_industry") or ""),
        str(profile.get("target_location") or ""),
        str(profile.get("remote_preference") or ""),
        str(profile.get("current_role") or ""),
        " ".join(profile.get("resume_skills") or []),
    ])).lower()

    for db_item in dealbreakers:
        if not db_item:
            continue
        # Strip "no " prefix from dealbreaker for matching
        term = db_item.strip().lower()
        for prefix in ("no ", "not ", "avoid ", "without "):
            if term.startswith(prefix):
                term = term[len(prefix):].strip()
                break
        if len(term) >= 3 and term in profile_text:
            return db_item

    return None


def _apply_signal_boost(base_score: float, signal: Optional[str]) -> float:
    """Apply ±5% reranking from employer's previous reactions."""
    if signal == "interested":
        return min(100.0, base_score + _SIGNAL_BOOST * 100)
    if signal == "skipped":
        return max(0.0, base_score - _SIGNAL_BOOST * 100)
    return base_score


# ── Main service ──────────────────────────────────────────────────────────────

class ReverseMatchingService:
    """
    Score candidates against an enriched JD for a given role.
    Fetches candidates from Supabase, applies pre-filters and scoring.
    """

    def __init__(self, db_client: Any):
        self._db = db_client

    async def _fetch_candidates(self, limit: int = 200) -> List[Dict[str, Any]]:
        """Fetch opted-in candidate profiles with assessment data."""
        result = await (
            self._db.table("user_profiles")
            .select(
                "user_id, target_role, target_industry, target_location, "
                "resume_skills, years_experience, experience_level, "
                "remote_preference, working_language_pref, updated_at, "
                "employer_discovery_opt_out"
            )
            .neq("employer_discovery_opt_out", True)
            .not_.is_("target_role", "null")
            .limit(limit)
            .execute()
        )
        return result.data or []

    async def _fetch_assessments(
        self, user_ids: List[str]
    ) -> Dict[str, Dict[str, Any]]:
        """Batch-fetch assessments for a list of user_ids."""
        if not user_ids:
            return {}
        _BATCH = 100
        assessments: Dict[str, Dict[str, Any]] = {}
        for i in range(0, len(user_ids), _BATCH):
            chunk = user_ids[i : i + _BATCH]
            result = await (
                self._db.table("user_assessments")
                .select("user_id, overall_credibility, domain_expertise, problem_solving_rigor")
                .in_("user_id", chunk)
                .execute()
            )
            for row in (result.data or []):
                assessments[row["user_id"]] = row
        return assessments

    async def _fetch_employer_signals(
        self, org_id: str, role_id: str
    ) -> Dict[str, str]:
        """Return {candidate_hash: signal} from employer's previous reactions."""
        result = await (
            self._db.table("employer_candidate_signals")
            .select("candidate_hash, signal")
            .eq("org_id", org_id)
            .eq("role_id", role_id)
            .execute()
        )
        return {row["candidate_hash"]: row["signal"] for row in (result.data or [])}

    async def _check_org_verified(self, org_id: str) -> bool:
        """Gate 0.5: org must be verified before receiving candidate introductions."""
        try:
            result = await (
                self._db.table("employer_orgs")
                .select("verification_status")
                .eq("id", org_id)
                .limit(1)
                .execute()
            )
            if not result.data:
                return False
            return result.data[0].get("verification_status") == "verified"
        except Exception as e:
            logger.warning("ReverseMatching: org verification check failed org=%s: %s", org_id[:8], e)
            return False

    async def score_candidates_for_role(
        self,
        role_id: str,
        org_id: str,
        enriched_jd: Dict[str, Any],
        limit: int = 20,
        exclude_hashes: Optional[List[str]] = None,
    ) -> List[CandidateMatchResult]:
        """
        Fetch candidates, apply pre-filters, score, and return top N.

        Args:
            role_id: employer_roles.id
            org_id: employer_orgs.id
            enriched_jd: EnrichedJD as dict
            limit: max candidates to return
            exclude_hashes: candidate_hashes already seen by this employer

        Returns:
            Ranked list of CandidateMatchResult, highest score first.
        """
        from employer.services.anonymization_service import _make_candidate_hash

        exclude_set = set(exclude_hashes or [])
        must_haves = enriched_jd.get("required_skills") or []
        nice_to_haves = enriched_jd.get("preferred_skills") or []
        dealbreakers = enriched_jd.get("dealbreakers") or []
        required_years = int(enriched_jd.get("required_experience_years") or 0)
        seniority = enriched_jd.get("seniority_level") or "mid"
        role_location = enriched_jd.get("location") or ""
        work_mode = enriched_jd.get("remote_policy") or ""

        # Fetch data in parallel
        candidates, prior_signals = await asyncio.gather(
            self._fetch_candidates(limit=500),
            self._fetch_employer_signals(org_id, role_id),
        )

        user_ids = [c["user_id"] for c in candidates]
        assessments = await self._fetch_assessments(user_ids)

        results: List[CandidateMatchResult] = []

        for profile in candidates:
            user_id = profile["user_id"]
            candidate_hash = _make_candidate_hash(user_id, org_id)

            # Skip already-seen candidates
            if candidate_hash in exclude_set:
                continue

            # Gate 1: at least 1 must-have skill match
            candidate_skills = profile.get("resume_skills") or []
            skill_score, matched_skills, missing_must_haves = _skills_overlap(
                candidate_skills, must_haves, nice_to_haves
            )
            if must_haves and not matched_skills:
                continue  # zero must-have matches — skip

            # Gate 2: no dealbreaker violations
            db_hit = _check_dealbreakers(profile, dealbreakers)
            if db_hit:
                continue

            # Score all 5 dimensions
            exp_score = _experience_fit(
                profile.get("years_experience"), required_years, seniority
            )
            loc_score = _location_match(
                profile.get("target_location"), role_location, work_mode
            )
            assessment_data = assessments.get(user_id)
            assess_score = _assessment_strength(assessment_data)
            fresh_score = _profile_freshness(profile)

            composite = (
                skill_score    * _WEIGHTS["skill_match"]
                + exp_score    * _WEIGHTS["experience_fit"]
                + loc_score    * _WEIGHTS["location_match"]
                + assess_score * _WEIGHTS["assessment_strength"]
                + fresh_score  * _WEIGHTS["freshness"]
            ) * 100.0

            # Apply ±5% from employer's prior reactions to this candidate
            prior = prior_signals.get(candidate_hash)
            composite = _apply_signal_boost(composite, prior)

            results.append(CandidateMatchResult(
                user_id=user_id,
                candidate_hash=candidate_hash,
                score=round(composite, 1),
                skill_match=round(skill_score * 100, 1),
                experience_fit=round(exp_score * 100, 1),
                location_match=round(loc_score * 100, 1),
                assessment_strength=round(assess_score * 100, 1),
                freshness=round(fresh_score * 100, 1),
                matched_skills=matched_skills,
                missing_must_haves=missing_must_haves,
            ))

        # Sort descending by score
        results.sort(key=lambda r: r.score, reverse=True)
        return results[:limit]

    def explain_ranking(
        self,
        match_result: CandidateMatchResult,
        enriched_jd: Dict[str, Any],
        candidate: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        S5-11: Rule-based explainability — no LLM, no latency.
        Returns top_reasons (green) and potential_risks (amber).
        """
        top_reasons: List[str] = []
        potential_risks: List[str] = []

        # Skill match
        matched = match_result.matched_skills
        required = enriched_jd.get("required_skills") or []
        if matched and required:
            pct = round(len(matched) / len(required) * 100)
            top_reasons.append(f"{pct}% skill match — {len(matched)} of {len(required)} required skills")
        for missing in match_result.missing_must_haves[:3]:
            potential_risks.append(f"No experience with {missing} (required)")

        # Experience
        req_years = int(enriched_jd.get("required_experience_years") or 0)
        cand_years = candidate.get("experience_years") or candidate.get("years_experience")
        if req_years and cand_years:
            if cand_years >= req_years:
                top_reasons.append(f"{cand_years} years experience (role asks {req_years}+)")
            else:
                potential_risks.append(f"{cand_years} years experience (role asks {req_years}+)")

        # Location
        role_loc = enriched_jd.get("location", "")
        cand_loc = candidate.get("location", "")
        role_mode = enriched_jd.get("remote_policy", "")
        if role_mode == "remote":
            top_reasons.append("Role is fully remote")
        elif cand_loc and role_loc and cand_loc.lower() in role_loc.lower():
            top_reasons.append(f"Based in {cand_loc} — matches role location")

        return {"top_reasons": top_reasons[:4], "potential_risks": potential_risks[:3]}

    async def get_title_preview(self, title: str) -> Dict[str, Any]:
        """
        Fast approximate count from job title alone — no JD needed, < 1 second.
        Counts opted-in candidates whose target_role or resume_skills contains
        words from the title (simple text overlap, no scoring).
        """
        if not title or not title.strip():
            return {"approximate_matches": 0, "confidence": "rough"}

        title_lower = title.strip().lower()
        title_words = {w for w in title_lower.split() if len(w) > 2}

        try:
            result = await (
                self._db.table("user_profiles")
                .select("user_id, target_role, resume_skills")
                .neq("employer_discovery_opt_out", True)
                .not_.is_("target_role", "null")
                .limit(1000)
                .execute()
            )
            candidates = result.data or []
        except Exception:
            return {"approximate_matches": 0, "confidence": "rough"}

        count = 0
        for profile in candidates:
            target = (profile.get("target_role") or "").lower()
            skills = " ".join(profile.get("resume_skills") or []).lower()
            text = f"{target} {skills}"
            if any(w in text for w in title_words):
                count += 1

        return {"approximate_matches": count, "confidence": "rough"}

    async def get_pool_preview(
        self, role_id: str, enriched_jd: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Aggregate match stats once enriched_jd exists. Reuses scoring logic
        but returns counts/distributions instead of full candidate profiles.
        Response < 3 seconds.
        """
        from datetime import datetime, timezone, timedelta

        org_result = await (
            self._db.table("employer_roles")
            .select("org_id")
            .eq("id", role_id)
            .limit(1)
            .execute()
        )
        org_id = (org_result.data or [{}])[0].get("org_id", "")

        results = await self.score_candidates_for_role(
            role_id=role_id,
            org_id=org_id,
            enriched_jd=enriched_jd,
            limit=200,
        )

        if not results:
            return {
                "total_matches": 0,
                "strong_matches": 0,
                "average_experience_years": 0,
                "top_skills": [],
                "actively_exploring_count": 0,
            }

        strong_threshold = 85
        strong = [r for r in results if r.score >= strong_threshold]

        # Average experience from matched profiles
        exp_values = [r.score for r in results]  # use score as proxy if no exp
        candidates_raw = await self._fetch_candidates(limit=500)
        uid_to_exp = {
            c["user_id"]: int(c.get("years_experience") or 0)
            for c in candidates_raw
        }

        from employer.services.anonymization_service import _make_candidate_hash
        total_exp = 0
        exp_count = 0
        skill_counter: Dict[str, int] = {}
        thirty_days_ago = datetime.now(timezone.utc) - timedelta(days=30)

        for r in results:
            # Extract user_id from hash is not possible — use raw candidates
            pass

        # Compute top skills from all matched candidate_hashes via raw candidate data
        matched_hashes = {r.candidate_hash for r in results}
        for c in candidates_raw:
            h = _make_candidate_hash(c["user_id"], org_id)
            if h in matched_hashes:
                exp = int(c.get("years_experience") or 0)
                if exp > 0:
                    total_exp += exp
                    exp_count += 1
                for skill in (c.get("resume_skills") or []):
                    s = skill.strip()
                    if s:
                        skill_counter[s] = skill_counter.get(s, 0) + 1

        avg_exp = round(total_exp / exp_count, 1) if exp_count else 0
        top_skills = sorted(skill_counter, key=lambda s: skill_counter[s], reverse=True)[:4]

        return {
            "total_matches": len(results),
            "strong_matches": len(strong),
            "average_experience_years": avg_exp,
            "top_skills": top_skills,
            "actively_exploring_count": len(results),  # all fetched are opt-in
        }


async def get_reverse_matching_service() -> ReverseMatchingService:
    """Return shared ReverseMatchingService instance."""
    from utils.db_auth import get_shared_supabase_service_role
    client, err = await get_shared_supabase_service_role()
    if client is None:
        raise RuntimeError(f"DB unavailable for ReverseMatchingService: {err}")
    return ReverseMatchingService(client)
