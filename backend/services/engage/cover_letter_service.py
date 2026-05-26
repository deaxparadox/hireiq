from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass
from typing import Any, Dict, Optional

import httpx
from postgrest.exceptions import APIError as PostgrestAPIError

from core.llm import llm
from services.intelligence.positioning_advice_service import generate_positioning_advice_for_company
from utils.db_auth import db_auth_manager

logger = logging.getLogger(__name__)

SECTION_KEYS = ("opening", "value_proposition", "achievements", "closing")
TONE_VALUES = {"professional", "conversational", "formal"}


def _title_case_company(name: str) -> str:
    return name.title() if name.isupper() else name


@dataclass
class CoverLetterContext:
    profile: Dict[str, Any]
    company: Dict[str, Any]
    job: Dict[str, Any]


class CoverLetterService:
    """Generate per-job cover letters from fresh DB data."""

    def _strip_json_fences(self, content: str) -> str:
        text = content.strip()
        if text.startswith("```"):
            text = text.removeprefix("```json").removeprefix("```JSON").removeprefix("```")
            if text.endswith("```"):
                text = text[:-3]
        return text.strip()

    async def _load_context(self, *, user_id: str, company_id: str, job_id: str) -> CoverLetterContext:
        client = db_auth_manager.supabase
        if not client:
            raise RuntimeError("Database unavailable")

        profile_result = await (
            client.table("user_profiles")
            .select("resume_skills, resume_work_experience, raw_cv_text, target_role, current_role, availability_to_start, persona_summary_json, quantified_achievements")
            .eq("user_id", user_id)
            .limit(1)
            .execute()
        )
        job_result = await (
            client.table("jobs")
            .select("*")
            .eq("id", job_id)
            .limit(1)
            .execute()
        )

        profile = profile_result.data[0] if profile_result.data else None
        job = job_result.data[0] if job_result.data else None

        if not profile:
            raise ValueError("User profile not found")
        if not job:
            raise ValueError("Job not found")

        # Resolve company via job's own FK — avoids UUID drift between saved_companies and jobs table
        resolved_company_id = job.get("company_id") or company_id
        company_result = await (
            client.table("companies")
            .select("*")
            .eq("id", resolved_company_id)
            .limit(1)
            .execute()
        )
        company = company_result.data[0] if company_result.data else None

        if not company:
            raise ValueError("Company not found")

        return CoverLetterContext(profile=profile, company=company, job=job)

    def _persona_pitch(self, profile: Dict[str, Any]) -> str:
        persona = profile.get("persona_summary_json") or {}
        if not isinstance(persona, dict):
            return ""
        persona_block = persona.get("persona") or {}
        if isinstance(persona_block, dict):
            return str(persona_block.get("pitch") or persona_block.get("elevator_pitch") or persona_block.get("summary") or "").strip()
        return ""

    def _skills_overlap(self, profile: Dict[str, Any], job: Dict[str, Any]) -> list[str]:
        user_skills = profile.get("resume_skills") or []
        if isinstance(user_skills, str):
            user_skills = [s.strip() for s in user_skills.split(",") if s.strip()]

        job_title = str(job.get("title") or "").lower()
        job_text_parts = [
            job_title,
            str(job.get("description") or ""),
            str(job.get("requirements") or ""),
            " ".join(str(item) for item in (job.get("required_skills") or [])),
        ]
        haystack = " ".join(job_text_parts).lower()

        scored = []
        for skill in user_skills:
            skill_str = str(skill).strip()
            skill_lower = skill_str.lower()
            if not skill_str:
                continue
            if re.search(r'\b' + re.escape(skill_lower) + r'\b', haystack):
                in_title = bool(re.search(r'\b' + re.escape(skill_lower) + r'\b', job_title))
                scored.append((2 if in_title else 1, skill_str))

        scored.sort(key=lambda x: x[0], reverse=True)
        matches = [skill for _, skill in scored]

        if matches:
            return matches[:8]
        return list(user_skills)[:6]

    def _work_achievements_hint(self, profile: Dict[str, Any]) -> str:
        quantified = profile.get("quantified_achievements") or []
        achievement_lines = []
        for a in (quantified if isinstance(quantified, list) else []):
            text = (a.get("enriched_text") or a.get("text") or "").strip() if isinstance(a, dict) else str(a).strip()
            if text:
                achievement_lines.append(text)

        work_experience = profile.get("resume_work_experience")
        raw_cv_text = str(profile.get("raw_cv_text") or "")[:4000]
        work_summary = ""
        if isinstance(work_experience, list):
            pieces = []
            for item in work_experience[:3]:
                if not isinstance(item, dict):
                    continue
                role = item.get("role") or item.get("title") or ""
                company = _title_case_company(str(item.get("company") or ""))
                highlights = item.get("highlights") or item.get("achievements") or []
                if isinstance(highlights, list):
                    highlight_text = "; ".join(str(h) for h in highlights[:2])
                else:
                    highlight_text = str(highlights)
                pieces.append(f"{role} at {company}: {highlight_text}".strip(": "))
            work_summary = " | ".join(piece for piece in pieces if piece)
        elif isinstance(work_experience, str):
            work_summary = work_experience[:1200]

        achievements_section = (
            "Specific measurable achievements (USE THESE for the achievements section):\n" +
            "\n".join(f"- {a}" for a in achievement_lines)
            if achievement_lines
            else "No quantified achievements extracted — infer from work experience descriptions."
        )

        return f"{achievements_section}\n\nStructured work experience: {work_summary}\nRaw CV excerpt: {raw_cv_text}"

    def _build_requirement_matches(
        self,
        profile: Dict[str, Any],
        job: Dict[str, Any],
        company: Dict[str, Any],
        matched_skills: list[str],
    ) -> str:
        job_title = str(job.get("title") or "")
        requirements_text = str(job.get("requirements") or job.get("description") or "")

        quantified = profile.get("quantified_achievements") or []
        achievement_list = []
        for a in (quantified if isinstance(quantified, list) else []):
            text = (a.get("enriched_text") or a.get("text") or "").strip() if isinstance(a, dict) else str(a).strip()
            if text:
                achievement_list.append(text)

        work_experience = profile.get("resume_work_experience") or []
        role_list = []
        if isinstance(work_experience, list):
            for item in work_experience[:4]:
                if isinstance(item, dict):
                    role = item.get("role") or item.get("title") or ""
                    co = _title_case_company(str(item.get("company") or ""))
                    if role:
                        role_list.append(f"{role} at {co}")

        lines = [
            f"Target job: {job_title}",
            f"Key requirements (from job posting): {requirements_text[:800]}",
            "",
            f"Candidate's top matching skills: {', '.join(matched_skills[:6])}",
            f"Candidate's roles: {' | '.join(role_list[:3])}",
        ]

        if achievement_list:
            lines += ["", "Candidate's specific achievements (prefer these in the letter):"]
            lines += [f"  - {a}" for a in achievement_list[:4]]

        lines += [
            "",
            "INSTRUCTION: For value_proposition, pick ONE job requirement and show how the candidate directly addresses it.",
            "For achievements, use ONE specific achievement with its metric if available. Never fabricate.",
        ]

        return "\n".join(lines)

    async def generate_cover_letter(
        self,
        *,
        user_id: str,
        company_id: str,
        job_id: str,
        tone: str,
        section_key: Optional[str] = None,
        feedback: str = "",
    ) -> Dict[str, Any]:
        tone_value = tone.strip().lower()
        if tone_value not in TONE_VALUES:
            raise ValueError("Tone must be one of: professional, conversational, formal")
        if section_key and section_key not in SECTION_KEYS:
            raise ValueError("Invalid section key")

        ctx = await self._load_context(user_id=user_id, company_id=company_id, job_id=job_id)
        profile = ctx.profile
        company = ctx.company
        job = ctx.job

        persona_pitch = self._persona_pitch(profile)
        matched_skills = self._skills_overlap(profile, job)
        requirement_matches = self._build_requirement_matches(profile, job, company, matched_skills)

        # ── Positioning advice (company-specific framing) ─────────────────
        positioning_block = ""
        try:
            advice_list = await generate_positioning_advice_for_company(
                company=company,
                user_profile=profile,
                target_role=job.get("title") or profile.get("target_role"),
            )
            if advice_list:
                tips = "\n".join(f"- {a}" for a in advice_list[:3])
                positioning_block = (
                    f"\nPositioning advice (how this candidate fits this company — "
                    f"use to sharpen emphasis, do not copy verbatim):\n{tips}\n"
                )
        except Exception:
            pass  # Positioning advice is best-effort; never break letter generation

        # ── Step 1: Generate thesis (cheap call, shapes emphasis) ─────────
        thesis = ""
        try:
            thesis_prompt = (
                f"In ONE sentence, state the single most compelling argument for why "
                f"{profile.get('current_role') or 'this candidate'} is a strong fit for "
                f"{job.get('title') or 'this role'} at {company.get('name') or 'this company'}.\n\n"
                f"Focus on the intersection of their strongest relevant experience and the "
                f"role's primary need. Do not mention the company or role name in the output. "
                f"Output: one sentence only."
            )
            thesis_resp = await llm.ainvoke(thesis_prompt, called_from="cover_letter", user_id=user_id)
            thesis_raw = getattr(thesis_resp, "content", thesis_resp)
            if isinstance(thesis_raw, list):
                thesis_raw = "".join(
                    p.get("text", "") if isinstance(p, dict) else str(p)
                    for p in thesis_raw
                )
            thesis = str(thesis_raw).strip()[:200]
        except Exception:
            thesis = ""

        thesis_block = (
            f"\nCore argument to build the letter around "
            f"(do not copy verbatim — let it guide emphasis):\n{thesis}\n"
            if thesis else ""
        )

        section_instruction = (
            f"Regenerate only the '{section_key}' section."
            if section_key
            else "Generate all four sections."
        )
        feedback_instruction = f"User feedback for rewrite: {feedback}" if feedback.strip() else "No extra user feedback."

        prompt = f"""You are writing a tailored job application cover letter.
{thesis_block}{positioning_block}

{section_instruction}
Write in a {tone_value} tone.
Return valid JSON only.

JSON shape:
{{
  "opening": "2 sentences max",
  "value_proposition": "2 sentences max",
  "achievements": "2 sentences max",
  "closing": "1 sentence"
}}

Example of good output (professional tone):
{{
  "opening": "The Senior ML Engineer role at Acme caught my attention because of your focus on real-time inference at scale — an area where I've spent the last four years. My background in production NLP systems makes this a natural fit.",
  "value_proposition": "Your requirement for distributed model serving aligns directly with my work at XSPACES, where I redesigned the inference stack to handle 2M daily requests with sub-100ms p99 latency.",
  "achievements": "I reduced model size by 60% through quantization without accuracy loss, cutting cloud compute costs by $180k annually.",
  "closing": "I'd welcome a conversation about how I can bring this experience to Acme's ML platform team."
}}

RULES:
- Total length across all sections: 220-300 words. Strictly enforce this — each section is SHORT.
- Opening: 2 sentences only. Mention company and role. Do NOT open with "I am writing to apply".
- Value proposition: 2 sentences only. Connect ONE job requirement to ONE thing from the candidate's background.
- Achievements: 2 sentences only. Use the STAR framework implicitly — state the
  Situation/Task briefly, the Action the candidate took, and the quantifiable
  Result. Lead with the Result (the metric) so it lands first. If no metric is
  available, describe the scope and outcome concretely. Never fabricate.
- Closing: 1 sentence only. Express interest in next step.
- Do NOT say the candidate's background is "unconventional", that they are "pivoting", or that their experience "might seem" wrong for the role.
- Do NOT fabricate metrics, skills, employers, or dates.
- Do NOT include salutations, subject lines, signatures, markdown, bullets, or code fences.

{requirement_matches}

Company context:
- Name: {company.get("name") or ""}
- Industry: {company.get("industry") or company.get("industries") or ""}
- About: {company.get("description") or company.get("description_short") or ""}
- Signals / enrichment: {company.get("enrichment_data") or company.get("match_reasons") or ""}

Candidate additional context:
- Current role: {profile.get("current_role") or ""}
- Applying for: {profile.get("target_role") or ""}
- Availability: {profile.get("availability_to_start") or "available"}
- Persona: {persona_pitch}
- Raw CV excerpt (fallback context): {str(profile.get("raw_cv_text") or "")[:2000]}

{feedback_instruction}
"""

        try:
            response = await llm.ainvoke(prompt, called_from="cover_letter", user_id=user_id)
            content = getattr(response, "content", response)
            if isinstance(content, list):
                content = "".join(
                    part.get("text", "") if isinstance(part, dict) else str(part)
                    for part in content
                )
            parsed = json.loads(self._strip_json_fences(str(content)))
        except (json.JSONDecodeError, TypeError, ValueError) as exc:
            logger.warning(
                "COVER_LETTER_PARSE_FAILED user=%s company_id=%s job_id=%s tone=%s error=%s — returning fallback sections",
                user_id, company_id, job_id, tone_value, exc,
            )
            job_title = job.get("title") or "this role"
            company_name = company.get("name") or "your company"
            top_skills = ", ".join(matched_skills[:3]) if matched_skills else "my background"
            first_skill = matched_skills[0] if matched_skills else "delivering results"
            parsed = {
                "opening": (
                    f"I'm writing to express my interest in the {job_title} position at {company_name}. "
                    f"After reviewing the role, I'm confident my background is a strong fit for what you're looking for."
                ),
                "value_proposition": (
                    f"My experience in {top_skills} aligns with the core requirements of this role. "
                    f"I've applied these skills in practical, high-stakes settings and I'm ready to bring that approach to {company_name}."
                ),
                "achievements": (
                    f"In my recent work, I've focused on {first_skill} in ways that created measurable impact for the teams I've supported. "
                    f"I'd be happy to walk through specific examples during a conversation."
                ),
                "closing": (
                    f"I'd welcome the opportunity to discuss how I can contribute to {company_name}. "
                    f"Happy to connect at your convenience."
                ),
            }
        except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, KeyError) as exc:
            logger.error("COVER_LETTER_GENERATION_FAILED: %s", exc)
            raise RuntimeError("Cover letter generation failed") from exc

        sections = {key: str(parsed.get(key) or "").strip() for key in SECTION_KEYS}
        if section_key:
            for key in SECTION_KEYS:
                if key != section_key and not sections[key]:
                    sections[key] = ""

        return {
            "tone": tone_value,
            "company_id": company_id,
            "job_id": job_id,
            "company_name": company.get("name"),
            "job_title": job.get("title"),
            "matched_skills": matched_skills,
            "sections": sections,
        }


cover_letter_service = CoverLetterService()
