"""
AI Candidate Brief Service — Story 9.

Generates an employer-facing brief for each anonymized candidate
matched against an enriched JD. Uses Gemini via core/llm.py.

The brief is designed for a recruiter to spend 30 seconds on a
candidate card and make a high-confidence shortlist decision.

Cached per (candidate_hash, role_id) — regenerated only when
enriched_jd changes (signalled by a new role update_at timestamp).

EU AI Act Article 13 traceability: each JD requirement has an
explicit verdict (full_match | partial_match | no_match) with
evidence. Shown to employer in expandable "See requirement breakdown".
"""

from __future__ import annotations

import json
import logging
from typing import Any, Dict, List, Optional

from employer.models.employer import CandidateBrief, RequirementVerdict
from employer.services.reverse_matching_service import CandidateMatchResult
from core.llm import llm_no_think

logger = logging.getLogger(f"{__name__}.CandidateBriefService")

# Brief generation prompt template
_BRIEF_PROMPT = """\
You are generating a concise, honest employer-facing brief for a job candidate.
The employer is a hiring manager evaluating whether to reach out to this candidate.

ROLE REQUIREMENTS (from enriched JD):
Title: {role_title}
Seniority: {seniority_level}
Must-have skills: {must_haves}
Nice-to-have skills: {nice_to_haves}
Location: {location} ({work_mode})
Salary range: {salary_range}
Culture signals: {culture_signals}
Dealbreakers: {dealbreakers}

CANDIDATE PROFILE (anonymized — no PII):
Skills: {skills}
Experience: {experience_years} years, level: {seniority}
Location: {location_candidate}
Industry: {industry}
Work mode preference: {work_mode_candidate}
Languages: {languages}
Assessment: {assessment_summary}
Matched skills: {matched_skills}
Missing must-haves: {missing_must_haves}
Match score: {match_score}/100

Write the brief as a JSON object with these exact keys:
{{
  "why_relevant": "1-2 sentences explaining why this candidate is a strong fit for this specific role. Be specific — reference actual skills and experience.",
  "strengths": ["strength 1", "strength 2", "strength 3"],
  "risks": ["risk 1"],
  "trajectory_summary": "1 sentence describing their career arc",
  "motivation_signals": "What is likely driving their job search based on profile signals",
  "compensation_alignment": "Whether their profile suggests salary expectations align with the range",
  "suggested_conversation_angle": "The most productive opening question for the hiring manager",
  "suggested_roles": ["Alternative role title if candidate also fits, e.g. 'Data Lead'. Empty list if no close alternative."],
  "communication_quality": "Profile clarity assessment as proxy for communication: e.g. 'Strong — detailed profile with quantified achievements' or 'Limited — sparse profile, hard to assess'",
  "timeline_fit": "Whether candidate's work mode preference and location align with role requirements. E.g. 'Good fit — remote preferred, role is fully remote' or 'Potential friction — onsite required, candidate listed hybrid preference'",
  "requirement_match": [
    {{"requirement": "Python", "verdict": "full_match", "evidence": "Listed in top skills"}},
    {{"requirement": "Team leadership", "verdict": "partial_match", "evidence": "Inferred from seniority level"}},
    {{"requirement": "Fintech experience", "verdict": "no_match", "evidence": "No fintech industry listed"}}
  ]
}}

Rules:
- strengths: 3-5 items, specific and evidence-based
- risks: 1-3 items, honest but not harsh. Omit if no real risks.
- requirement_match: include ALL must-have skills from the JD
- verdicts: full_match (clear evidence), partial_match (inferred), no_match (no evidence)
- Never mention the candidate's name, company, school, or any PII
- Be concise — hiring managers read this in 30 seconds
- Return ONLY the JSON object, no other text
"""


def _build_prompt(
    enriched_jd: Dict[str, Any],
    match_result: CandidateMatchResult,
    candidate: Dict[str, Any],
) -> str:
    salary = enriched_jd.get("salary_range")
    salary_str = (
        f"{salary.get('min', '?')}–{salary.get('max', '?')} {salary.get('currency', 'USD')}"
        if salary else "not specified"
    )
    return _BRIEF_PROMPT.format(
        role_title=enriched_jd.get("title", ""),
        seniority_level=enriched_jd.get("seniority_level", ""),
        must_haves=", ".join(enriched_jd.get("required_skills") or []) or "none",
        nice_to_haves=", ".join(enriched_jd.get("preferred_skills") or []) or "none",
        location=enriched_jd.get("location", ""),
        work_mode=enriched_jd.get("remote_policy", ""),
        salary_range=salary_str,
        culture_signals=", ".join(enriched_jd.get("culture_signals") or []) or "none",
        dealbreakers=", ".join(enriched_jd.get("dealbreakers") or []) or "none",
        skills=", ".join(candidate.get("skills") or []) or "none",
        experience_years=candidate.get("experience_years") or "unknown",
        seniority=candidate.get("seniority") or "unknown",
        location_candidate=candidate.get("location") or "not specified",
        industry=candidate.get("industry") or "not specified",
        work_mode_candidate=candidate.get("work_mode") or "not specified",
        languages=candidate.get("languages") or "not specified",
        assessment_summary=candidate.get("assessment_summary") or "no assessment available",
        matched_skills=", ".join(match_result.matched_skills) or "none",
        missing_must_haves=", ".join(match_result.missing_must_haves) or "none",
        match_score=match_result.score,
    )


def _parse_brief_response(
    raw: str,
    candidate_hash: str,
    role_id: str,
    match_score: float,
) -> CandidateBrief:
    """Parse Gemini JSON response into CandidateBrief. Gracefully handles partial output."""
    # Strip markdown code fences if present
    text = raw.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        text = "\n".join(
            l for l in lines
            if not l.startswith("```")
        ).strip()

    try:
        data = json.loads(text)
    except json.JSONDecodeError as e:
        logger.warning("CandidateBriefService: JSON parse failed (%s), using fallback", e)
        return CandidateBrief(
            candidate_hash=candidate_hash,
            role_id=role_id,
            why_relevant="Unable to generate brief — please review the candidate profile directly.",
            strengths=[],
            risks=[],
            match_score=match_score,
        )

    requirement_match: List[RequirementVerdict] = []
    for item in (data.get("requirement_match") or []):
        try:
            requirement_match.append(RequirementVerdict(
                requirement=str(item.get("requirement", "")),
                verdict=item.get("verdict", "no_match"),
                evidence=str(item.get("evidence", "")),
            ))
        except Exception:
            pass

    return CandidateBrief(
        candidate_hash=candidate_hash,
        role_id=role_id,
        why_relevant=str(data.get("why_relevant", "")),
        strengths=[str(s) for s in (data.get("strengths") or [])[:5]],
        risks=[str(r) for r in (data.get("risks") or [])[:3]],
        trajectory_summary=str(data.get("trajectory_summary", "")),
        motivation_signals=str(data.get("motivation_signals", "")),
        compensation_alignment=str(data.get("compensation_alignment", "")),
        availability=data.get("availability"),
        suggested_conversation_angle=str(data.get("suggested_conversation_angle", "")),
        suggested_roles=[str(r) for r in (data.get("suggested_roles") or [])[:3]],
        communication_quality=str(data.get("communication_quality", "")) or None,
        timeline_fit=str(data.get("timeline_fit", "")) or None,
        requirement_match=requirement_match,
        match_score=match_score,
    )


class CandidateBriefService:
    """
    Generate AI briefs for employer-facing candidate cards.
    Thin wrapper around Gemini — all context assembly is here,
    LLM call goes through core/llm.py.
    """

    async def generate_brief(
        self,
        enriched_jd: Dict[str, Any],
        match_result: CandidateMatchResult,
        anonymized_candidate: Dict[str, Any],
    ) -> CandidateBrief:
        """
        Generate a CandidateBrief for one candidate.

        Args:
            enriched_jd: EnrichedJD as dict from employer_roles.
            match_result: scoring result from ReverseMatchingService.
            anonymized_candidate: AnonymizedCandidate as dict (no PII).

        Returns:
            CandidateBrief — safe to surface directly to employer UI.
        """
        prompt = _build_prompt(enriched_jd, match_result, anonymized_candidate)

        try:
            response = await llm_no_think.ainvoke(prompt, called_from="candidate_brief")
            raw = response.content if hasattr(response, "content") else str(response)
        except Exception as e:
            logger.error(
                "CandidateBriefService: LLM call failed for hash=%s: %s",
                match_result.candidate_hash[:12], e,
            )
            return CandidateBrief(
                candidate_hash=match_result.candidate_hash,
                role_id="",
                why_relevant="Brief generation failed — review profile directly.",
                strengths=[],
                risks=[],
                match_score=match_result.score,
            )

        return _parse_brief_response(
            raw,
            candidate_hash=match_result.candidate_hash,
            role_id="",
            match_score=match_result.score,
        )

    async def generate_briefs_bulk(
        self,
        enriched_jd: Dict[str, Any],
        match_results: List[CandidateMatchResult],
        anonymized_candidates: Dict[str, Dict[str, Any]],
        role_id: str = "",
    ) -> List[CandidateBrief]:
        """
        Generate briefs for a list of candidates.
        Processes sequentially to respect Gemini rate limits.
        Returns briefs in same order as match_results.
        """
        import asyncio
        briefs: List[CandidateBrief] = []
        for result in match_results:
            candidate = anonymized_candidates.get(result.candidate_hash, {})
            brief = await self.generate_brief(enriched_jd, result, candidate)
            brief.role_id = role_id
            briefs.append(brief)
            # Brief rate-limit pause
            await asyncio.sleep(0.3)
        return briefs


_service_instance: Optional[CandidateBriefService] = None


def get_candidate_brief_service() -> CandidateBriefService:
    global _service_instance
    if _service_instance is None:
        _service_instance = CandidateBriefService()
    return _service_instance
