"""
Candidate anonymization service — Story 7.

Strips PII from candidate profiles before surfacing to employers.
Per-employer hash (sha256 of user_id + org_id) prevents cross-org
correlation — the same candidate appears as a different hash to
different employers.

Fields removed: name, email, phone, company names, school names,
  LinkedIn URL, raw_cv_text, resume_email, resume_full_name.
Fields retained (anonymized): skills, experience level, city-only
  location, languages, assessment summary, industry, work mode.
"""

from __future__ import annotations

import hashlib
import logging
from typing import Any, Dict, List, Optional

from employer.models.employer import AnonymizedCandidate

logger = logging.getLogger(__name__)

_PII_FIELDS = {
    "full_name", "resume_full_name", "email", "resume_email",
    "phone", "raw_cv_text", "linkedin_url",
}


def _make_candidate_hash(user_id: str, org_id: str) -> str:
    """Stable per-employer hash. Same candidate → different hash per org."""
    return hashlib.sha256(f"{user_id}:{org_id}".encode("utf-8")).hexdigest()


def _city_only(location: Any) -> Optional[str]:
    """Extract city from a location string or list, drop country/postcode."""
    if not location:
        return None
    if isinstance(location, list):
        location = location[0] if location else None
    if not location:
        return None
    loc_str = str(location).strip()
    # Return first part before comma (city), strip whitespace
    return loc_str.split(",")[0].strip() or None


def _assessment_summary(profile: Dict[str, Any]) -> Optional[str]:
    """Build a short anonymous assessment description if data exists."""
    assessment = profile.get("assessment_data") or {}
    if not assessment:
        return None
    overall = assessment.get("overall_credibility")
    if overall is None:
        return None
    try:
        score = float(overall)
    except (TypeError, ValueError):
        return None
    if score >= 0.8:
        return "Strong assessment signals across multiple dimensions"
    if score >= 0.6:
        return "Solid assessment signals with some verified strengths"
    if score >= 0.4:
        return "Moderate assessment signals"
    return None


def anonymize_profile(
    user_profile: Dict[str, Any],
    org_id: str,
) -> AnonymizedCandidate:
    """
    Strip PII and return an AnonymizedCandidate safe to surface to the
    employer identified by org_id.

    Args:
        user_profile: Raw user_profiles row (may include assessment_data).
        org_id: Employer org UUID — used to generate per-employer hash.

    Returns:
        AnonymizedCandidate with no identifying information.
    """
    user_id = str(user_profile.get("user_id") or "")
    if not user_id or not org_id:
        raise ValueError("anonymize_profile: user_id and org_id are required")

    candidate_hash = _make_candidate_hash(user_id, org_id)

    skills: List[str] = []
    raw_skills = user_profile.get("resume_skills")
    if isinstance(raw_skills, list):
        skills = [str(s).strip() for s in raw_skills if s and str(s).strip()]

    return AnonymizedCandidate(
        candidate_hash=candidate_hash,
        skills=skills,
        experience_years=user_profile.get("years_experience"),
        seniority=user_profile.get("experience_level"),
        location=_city_only(user_profile.get("target_location")),
        languages=user_profile.get("working_language_pref"),
        assessment_summary=_assessment_summary(user_profile),
        industry=user_profile.get("target_industry"),
        work_mode=user_profile.get("remote_preference"),
    )


def anonymize_profiles_bulk(
    user_profiles: List[Dict[str, Any]],
    org_id: str,
) -> List[AnonymizedCandidate]:
    """Anonymize a list of profiles. Skips profiles that raise errors."""
    results: List[AnonymizedCandidate] = []
    for profile in user_profiles:
        try:
            results.append(anonymize_profile(profile, org_id))
        except Exception as e:
            uid = str(profile.get("user_id", ""))[:8]
            logger.warning("anonymize_profiles_bulk: skipping user=%s error=%s", uid, e)
    return results


def resolve_candidate_id(candidate_hash: str, org_id: str, user_id: str) -> str:
    """Verify a candidate_hash belongs to this user_id + org_id pair."""
    expected = _make_candidate_hash(user_id, org_id)
    if expected != candidate_hash:
        raise ValueError("candidate_hash does not match user_id + org_id")
    return user_id
