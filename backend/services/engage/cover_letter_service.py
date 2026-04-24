from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass
from typing import Any, Dict, Optional

import httpx
from postgrest.exceptions import APIError as PostgrestAPIError

from core.llm import llm
from utils.db_auth import get_shared_supabase

logger = logging.getLogger(__name__)

SECTION_KEYS = ("opening", "value_proposition", "achievements", "closing")
TONE_VALUES = {"professional", "conversational", "formal"}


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
        client, err = get_shared_supabase()
        if not client:
            raise RuntimeError(err or "Database unavailable")

        profile_result = (
            client.table("user_profiles")
            .select("resume_skills, resume_work_experience, raw_cv_text, target_role, availability_to_start, persona_summary_json")
            .eq("user_id", user_id)
            .limit(1)
            .execute()
        )
        job_result = (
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
        company_result = (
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
            return str(persona_block.get("elevator_pitch") or persona_block.get("summary") or "").strip()
        return ""

    def _skills_overlap(self, profile: Dict[str, Any], job: Dict[str, Any]) -> list[str]:
        user_skills = profile.get("resume_skills") or []
        if isinstance(user_skills, str):
            user_skills = [s.strip() for s in user_skills.split(",") if s.strip()]
        user_skill_set = {str(skill).strip().lower() for skill in user_skills if str(skill).strip()}

        job_text_parts = [
            str(job.get("title") or ""),
            str(job.get("description") or ""),
            str(job.get("requirements") or ""),
            " ".join(str(item) for item in (job.get("required_skills") or [])),
        ]
        haystack = " ".join(job_text_parts).lower()
        matches = [
            skill for skill in user_skills
            if re.search(r'\b' + re.escape(str(skill).strip().lower()) + r'\b', haystack)
        ]
        if matches:
            return matches[:8]
        return list(user_skills)[:6]

    def _work_achievements_hint(self, profile: Dict[str, Any]) -> str:
        work_experience = profile.get("resume_work_experience")
        raw_cv_text = str(profile.get("raw_cv_text") or "")[:4000]
        work_summary = ""
        if isinstance(work_experience, list):
            pieces = []
            for item in work_experience[:3]:
                if not isinstance(item, dict):
                    continue
                role = item.get("role") or item.get("title") or ""
                company = item.get("company") or ""
                highlights = item.get("highlights") or item.get("achievements") or []
                if isinstance(highlights, list):
                    highlight_text = "; ".join(str(h) for h in highlights[:2])
                else:
                    highlight_text = str(highlights)
                pieces.append(f"{role} at {company}: {highlight_text}".strip(": "))
            work_summary = " | ".join(piece for piece in pieces if piece)
        elif isinstance(work_experience, str):
            work_summary = work_experience[:1200]

        return f"Structured work experience: {work_summary}\nRaw CV excerpt: {raw_cv_text}"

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
        achievements_hint = self._work_achievements_hint(profile)

        section_instruction = (
            f"Regenerate only the '{section_key}' section."
            if section_key
            else "Generate all four sections."
        )
        feedback_instruction = f"User feedback for rewrite: {feedback}" if feedback.strip() else "No extra user feedback."

        prompt = f"""You are writing a tailored job application cover letter.

{section_instruction}
Write in a {tone_value} tone.
Return valid JSON only.

JSON shape:
{{
  "opening": "2-3 sentences",
  "value_proposition": "2-3 sentences",
  "achievements": "2-3 sentences",
  "closing": "2-3 sentences"
}}

Requirements:
- Total length across all sections should be around 200-300 words.
- Mention the company specifically in opening.
- Match the candidate's real skills to the job requirements in value_proposition.
- Use only real achievements from the candidate context. Never fabricate metrics or skills.
- Closing should mention interest and next-step readiness.
- Do not include salutations, subject lines, signatures, markdown, bullets, or code fences.

Candidate context:
- Target role: {profile.get("target_role") or ""}
- Availability: {profile.get("availability_to_start") or ""}
- Persona elevator pitch: {persona_pitch}
- Matched skills: {", ".join(matched_skills)}
- {achievements_hint}

Company context:
- Company name: {company.get("name") or ""}
- Industry: {company.get("industry") or company.get("industries") or ""}
- Description: {company.get("description") or company.get("description_short") or ""}
- Recent signals / enrichment: {company.get("enrichment_data") or company.get("match_reasons") or ""}

Job context:
- Job title: {job.get("title") or ""}
- Job description: {job.get("description") or ""}
- Job requirements: {job.get("requirements") or ""}
- Categories: {job.get("categories") or []}

{feedback_instruction}
"""

        try:
            response = await llm.ainvoke(prompt)
            content = getattr(response, "content", response)
            if isinstance(content, list):
                content = "".join(
                    part.get("text", "") if isinstance(part, dict) else str(part)
                    for part in content
                )
            parsed = json.loads(self._strip_json_fences(str(content)))
        except (json.JSONDecodeError, TypeError, ValueError) as exc:
            logger.error("COVER_LETTER_PARSE_FAILED: %s", exc)
            raise ValueError("Cover letter generation returned invalid JSON")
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
