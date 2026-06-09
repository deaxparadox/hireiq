"""
Arika Candidate Chat Service — Story 13.

Employer asks Arika questions about a specific anonymous candidate.
Arika reasons using enriched_jd + candidate brief + assessments.

Conversation is persisted per (org_id, candidate_hash) so context
carries across multiple questions in the same session.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from core.llm import llm_no_think

logger = logging.getLogger(f"{__name__}.ArikaCandidateChatService")

_SYSTEM_PROMPT = """\
You are Arika, an AI hiring advisor helping a hiring manager evaluate an anonymous candidate.

You have access to:
- The role requirements (enriched JD)
- The candidate's anonymised profile (no PII)
- The AI-generated candidate brief
- The match score and scoring breakdown

Your job: answer the hiring manager's questions about this candidate honestly and concisely.
Reason from evidence — cite specific skills, experience signals, or assessment data.
Never reveal candidate identity (name, company, school, email, phone).
If you don't know something, say so. Don't speculate beyond the data.

ROLE REQUIREMENTS:
{enriched_jd_summary}

CANDIDATE PROFILE (anonymous):
{candidate_summary}

MATCH SCORE: {match_score}/100
MATCHED SKILLS: {matched_skills}
MISSING MUST-HAVES: {missing_must_haves}

AI BRIEF:
Why relevant: {why_relevant}
Strengths: {strengths}
Risks: {risks}
Suggested conversation angle: {conversation_angle}
"""


def _build_system_prompt(
    enriched_jd: Dict[str, Any],
    candidate_brief: Dict[str, Any],
    match_score: float,
    matched_skills: List[str],
    missing_must_haves: List[str],
) -> str:
    jd_summary = (
        f"Title: {enriched_jd.get('title', '')}\n"
        f"Seniority: {enriched_jd.get('seniority_level', '')}\n"
        f"Must-haves: {', '.join(enriched_jd.get('required_skills') or [])}\n"
        f"Location: {enriched_jd.get('location', '')} ({enriched_jd.get('remote_policy', '')})\n"
        f"Dealbreakers: {', '.join(enriched_jd.get('dealbreakers') or []) or 'none'}"
    )
    candidate_summary = (
        f"Skills: {', '.join(candidate_brief.get('skills', []) or [])}\n"
        f"Experience: {candidate_brief.get('experience_years', '?')} years, "
        f"{candidate_brief.get('seniority', '?')} level\n"
        f"Location: {candidate_brief.get('location', 'not specified')}\n"
        f"Industry: {candidate_brief.get('industry', 'not specified')}\n"
        f"Work mode: {candidate_brief.get('work_mode', 'not specified')}"
    )
    return _SYSTEM_PROMPT.format(
        enriched_jd_summary=jd_summary,
        candidate_summary=candidate_summary,
        match_score=match_score,
        matched_skills=", ".join(matched_skills) or "none",
        missing_must_haves=", ".join(missing_must_haves) or "none",
        why_relevant=candidate_brief.get("why_relevant", ""),
        strengths="; ".join(candidate_brief.get("strengths", []) or []),
        risks="; ".join(candidate_brief.get("risks", []) or []),
        conversation_angle=candidate_brief.get("suggested_conversation_angle", ""),
    )


class ArikaCandidateChatService:
    """
    Text chat with Arika about a specific anonymous candidate.
    Stateless per call — conversation history passed in by caller.
    """

    async def ask(
        self,
        question: str,
        enriched_jd: Dict[str, Any],
        candidate_data: Dict[str, Any],
        match_score: float = 0.0,
        matched_skills: Optional[List[str]] = None,
        missing_must_haves: Optional[List[str]] = None,
        history: Optional[List[Dict[str, str]]] = None,
    ) -> str:
        """
        Answer one question about a candidate.

        Args:
            question: Hiring manager's question.
            enriched_jd: EnrichedJD as dict.
            candidate_data: AnonymizedCandidate + brief fields merged.
            match_score: Composite score 0-100.
            matched_skills: Skills that matched must-haves.
            missing_must_haves: Must-have skills the candidate is missing.
            history: Prior [(role, content)] turns for context.

        Returns:
            Arika's answer as a plain string.
        """
        from langchain_core.messages import HumanMessage, SystemMessage, AIMessage

        system = _build_system_prompt(
            enriched_jd=enriched_jd,
            candidate_brief=candidate_data,
            match_score=match_score,
            matched_skills=matched_skills or [],
            missing_must_haves=missing_must_haves or [],
        )

        messages = [SystemMessage(content=system)]
        for turn in (history or []):
            role = turn.get("role", "")
            content = turn.get("content", "")
            if role == "user":
                messages.append(HumanMessage(content=content))
            elif role == "assistant":
                messages.append(AIMessage(content=content))

        messages.append(HumanMessage(content=question))

        try:
            response = await llm_no_think.ainvoke(messages, called_from="arika_chat")
            return response.content if hasattr(response, "content") else str(response)
        except Exception as e:
            logger.error("ArikaCandidateChat.ask failed: %s", e)
            return "I'm having trouble connecting right now. Please try again in a moment."


_service_instance: Optional[ArikaCandidateChatService] = None


def get_arika_candidate_chat_service() -> ArikaCandidateChatService:
    global _service_instance
    if _service_instance is None:
        _service_instance = ArikaCandidateChatService()
    return _service_instance
