from __future__ import annotations

import hashlib
import html
import json
import logging
import re
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Dict, Optional

import httpx
from postgrest.exceptions import APIError as PostgrestAPIError

from core.llm import llm
from utils.db_auth import db_auth_manager

logger = logging.getLogger(__name__)

_CACHE_TTL = timedelta(hours=1)
_resume_cache: dict[str, dict[str, Any]] = {}

_STOPWORDS = {
    "and", "the", "with", "for", "from", "that", "this", "into", "your", "their",
    "role", "team", "work", "will", "you", "our", "are", "have", "has", "job",
    "experience", "years", "using", "build", "building", "about", "across", "within",
    "plus", "who", "what", "when", "where", "which", "also", "able", "into", "per",
}

# Skills that should always display in uppercase regardless of how they are stored.
_UPPERCASE_SKILL_WORDS = {
    "sql", "html", "css", "api", "aws", "gcp", "ml", "ai", "nlp", "cv", "etl",
    "sdk", "rest", "git", "php", "c++", "c#", "r", "bi",
}


def _build_ontology_skill_map() -> dict[str, str]:
    """
    Build a mapping: lowercase synonym/name → canonical skill name.
    Structure: categories → subcategories → skills list → {name, synonyms}.

    This lets us:
    - Filter out non-skills (e.g. 'engineering', 'WhatsApp contact us')
    - Map raw synonyms to canonical names (e.g. 'WhatsApp' → 'Social Media Marketing')
      so the missing-skill label is meaningful, not the noisy raw tag.
    """
    try:
        from core.ontology_cache import get_ontology_cache
        cache = get_ontology_cache()
        skills_data = cache.get_skills()
        mapping: dict[str, str] = {}
        for cat_data in (skills_data.get("categories") or {}).values():
            if not isinstance(cat_data, dict):
                continue
            for subcat_data in (cat_data.get("subcategories") or {}).values():
                if not isinstance(subcat_data, dict):
                    continue
                for skill in subcat_data.get("skills") or []:
                    if not isinstance(skill, dict):
                        continue
                    canonical = skill.get("name") or ""
                    if not canonical:
                        continue
                    mapping[canonical.lower()] = canonical
                    for syn in skill.get("synonyms") or []:
                        if syn:
                            mapping[str(syn).lower()] = canonical
        return mapping
    except Exception:
        return {}


# Built lazily on first use.
_ONTOLOGY_SKILL_MAP: dict[str, str] = {}


def _get_ontology_skill_map() -> dict[str, str]:
    global _ONTOLOGY_SKILL_MAP
    if not _ONTOLOGY_SKILL_MAP:
        _ONTOLOGY_SKILL_MAP = _build_ontology_skill_map()
    return _ONTOLOGY_SKILL_MAP


@dataclass
class ResumeContext:
    profile: Dict[str, Any]
    company: Dict[str, Any]
    job: Dict[str, Any]
    content_fingerprint: str


class TailoredResumeService:
    """Generate per-application tailored resumes from canonical DB records."""

    async def _load_context(self, *, user_id: str, company_id: str, job_id: str) -> ResumeContext:
        client = db_auth_manager.supabase
        if not client:
            raise RuntimeError("Database unavailable")

        profile_result = (
            client.table("user_profiles")
            .select(
                "resume_full_name, current_role, target_role, working_language_pref, "
                "resume_education, resume_work_experience, resume_skills, quantified_achievements, "
                "raw_cv_text, persona_summary_json"
            )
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

        fingerprint_payload = {
            "raw_cv_text": profile.get("raw_cv_text") or "",
            "resume_work_experience": profile.get("resume_work_experience") or [],
            "resume_education": profile.get("resume_education") or [],
            "resume_skills": profile.get("resume_skills") or [],
            "quantified_achievements": profile.get("quantified_achievements") or [],
            "company": {
                "id": company.get("id"),
                "name": company.get("name"),
                "industry": company.get("industry"),
                "description": company.get("description"),
            },
            "job": {
                "id": job.get("id"),
                "company_id": job.get("company_id"),
                "title": job.get("title"),
                "description": job.get("description"),
                "requirements": job.get("requirements"),
                "tags": job.get("tags"),
                "categories": job.get("categories"),
                "required_skills": job.get("required_skills"),
                "extracted_skills": job.get("extracted_skills"),
            },
        }
        content_fingerprint = hashlib.sha256(
            json.dumps(fingerprint_payload, sort_keys=True, default=str).encode("utf-8")
        ).hexdigest()

        return ResumeContext(
            profile=profile,
            company=company,
            job=job,
            content_fingerprint=content_fingerprint,
        )

    def _cache_key(self, *, user_id: str, company_id: str, job_id: str, content_fingerprint: str) -> str:
        return f"{user_id}:{company_id}:{job_id}:{content_fingerprint}"

    def _cache_get(self, key: str) -> Optional[Dict[str, Any]]:
        entry = _resume_cache.get(key)
        if not entry:
            return None
        if datetime.utcnow() - entry["cached_at"] > _CACHE_TTL:
            _resume_cache.pop(key, None)
            return None
        return entry["payload"]

    def _cache_put(self, key: str, payload: Dict[str, Any]) -> None:
        _resume_cache[key] = {
            "cached_at": datetime.utcnow(),
            "payload": payload,
        }

    def _persona_pitch(self, profile: Dict[str, Any]) -> str:
        persona = profile.get("persona_summary_json") or {}
        if not isinstance(persona, dict):
            return ""
        persona_block = persona.get("persona") or {}
        if isinstance(persona_block, dict):
            return str(persona_block.get("pitch") or persona_block.get("elevator_pitch") or persona_block.get("summary") or "").strip()
        return ""

    def _display_skill(self, skill: str) -> str:
        s = skill.strip()
        if s.lower() in _UPPERCASE_SKILL_WORDS:
            return s.upper()
        if s == s.lower():
            return s.title()
        return s

    def _title_case_company(self, name: str) -> str:
        return name.title() if name.isupper() else name

    def _normalize_skill_list(self, skills: Any) -> list[str]:
        if isinstance(skills, str):
            skills = [part.strip() for part in skills.split(",")]
        if not isinstance(skills, list):
            return []
        return [str(skill).strip() for skill in skills if str(skill).strip()]

    def _job_skill_targets(self, job: Dict[str, Any]) -> list[str]:
        skill_map = _get_ontology_skill_map()
        raw = []

        # Curated sources: include as-is (assumed already filtered by upstream systems)
        for key in ("required_skills", "extracted_skills"):
            value = job.get(key)
            if isinstance(value, list):
                raw.extend(str(item).strip() for item in value if str(item).strip())

        # tags from PredictLeads are raw keyword extractions from job text — they include
        # app names, contact methods, generic nouns, etc. Map each tag through the ontology:
        # - unknown terms (e.g. 'engineering', 'contact us') → skipped
        # - synonyms (e.g. 'WhatsApp') → canonical name (e.g. 'Social Media Marketing')
        tags = job.get("tags")
        if isinstance(tags, list):
            for tag in tags:
                tag_str = str(tag).strip()
                canonical = skill_map.get(tag_str.lower())
                if canonical:
                    raw.append(canonical)

        # categories are PL ontology buckets (e.g. "software_development") — too broad,
        # skip to avoid generic terms like 'engineering' showing as missing skills.

        requirements = str(job.get("requirements") or "")
        raw.extend(part.strip() for part in re.split(r"[,/\n]", requirements) if part.strip())

        deduped: list[str] = []
        seen: set[str] = set()
        for item in raw:
            normalized = item.lower()
            if normalized in seen or len(item) < 2:
                continue
            seen.add(normalized)
            deduped.append(item)
        return deduped[:12]

    def _tokenize(self, text: str) -> set[str]:
        return {
            token
            for token in re.findall(r"[a-z0-9\+\#\.]{3,}", text.lower())
            if token not in _STOPWORDS
        }

    def _skill_overlap(self, profile: Dict[str, Any], job: Dict[str, Any]) -> tuple[list[str], list[str]]:
        resume_skills = self._normalize_skill_list(profile.get("resume_skills") or [])
        job_targets = self._job_skill_targets(job)
        haystack = " ".join(
            [
                str(job.get("title") or ""),
                str(job.get("description") or ""),
                str(job.get("requirements") or ""),
                " ".join(job_targets),
            ]
        ).lower()

        highlighted = [
            skill for skill in resume_skills
            if re.search(r'\b' + re.escape(str(skill).strip().lower()) + r'\b', haystack)
        ]
        highlighted = highlighted[:12]
        missing = [
            target for target in job_targets
            if target.lower() not in {skill.lower() for skill in resume_skills}
        ]
        return highlighted, missing[:8]

    def _rank_experience(self, profile: Dict[str, Any], job: Dict[str, Any]) -> list[Dict[str, Any]]:
        experiences = profile.get("resume_work_experience") or []
        if not isinstance(experiences, list):
            return []

        job_tokens = self._tokenize(
            " ".join(
                [
                    str(job.get("title") or ""),
                    str(job.get("description") or ""),
                    str(job.get("requirements") or ""),
                    " ".join(self._job_skill_targets(job)),
                ]
            )
        )

        ranked: list[Dict[str, Any]] = []
        for index, experience in enumerate(experiences):
            if not isinstance(experience, dict):
                continue
            text = " ".join(
                str(experience.get(key) or "")
                for key in ("role", "title", "company", "description", "city", "country")
            )
            overlap = len(self._tokenize(text) & job_tokens)
            is_current = str(experience.get("endYear") or "").strip().lower() in (
                "", "present", "current"
            )
            weighted_overlap = overlap * 1.5 if is_current else float(overlap)
            ranked.append(
                {
                    **experience,
                    "_source_index": index,
                    "_overlap_score": overlap,
                    "_weighted_score": weighted_overlap,
                }
            )

        ranked.sort(
            key=lambda item: (
                item.get("_weighted_score", 0),
                -(item.get("_source_index", 0)),
            ),
            reverse=True,
        )
        return ranked

    async def _generate_summary(
        self,
        *,
        profile: Dict[str, Any],
        company: Dict[str, Any],
        job: Dict[str, Any],
        highlighted_skills: list[str],
        ranked_experience: list[Dict[str, Any]],
    ) -> str:
        top_roles = [
            f"{entry.get('role') or entry.get('title') or 'Role'} at "
            f"{self._title_case_company(str(entry.get('company') or 'Company'))}"
            for entry in ranked_experience[:2]
        ]

        quantified = profile.get("quantified_achievements") or []
        achievement_list = [str(a).strip() for a in (quantified if isinstance(quantified, list) else []) if str(a).strip()]
        achievements_text = (
            "\n".join(f"- {a}" for a in achievement_list[:3])
            if achievement_list
            else "None extracted — use role titles and skills only."
        )

        prompt = f"""Write a 2-3 sentence professional resume summary for the candidate below.

Good example:
"Senior ML Engineer with 6 years building production NLP systems at XSPACES, including a recommendation engine serving 2M daily users. Reduced model inference latency by 40% through quantization. Known for strong analytical thinking and delivering at scale."

CRITICAL RULES:
- Write who the candidate IS — their actual role, domain, and achievements.
- Do NOT mention the target job title or company name in the summary.
- Do NOT say the candidate is "applying to", "eager to join", or "transitioning to" anything.
- Do NOT say their background "might seem unconventional" or that they are "pivoting".
- Do NOT invent skills, employers, metrics, or degrees not present in the CV.
- Use at least one real metric or achievement if available.
- Plain text only. No bullets, no markdown. Max 3 sentences, max 80 words.

Candidate:
- Current role: {profile.get('current_role') or ''}
- Experience: {', '.join(top_roles)}
- Top skills: {', '.join(highlighted_skills[:6])}
- Achievements:
{achievements_text}
"""
        try:
            response = await llm.ainvoke(prompt)
            content = getattr(response, "content", response)
            if isinstance(content, list):
                content = "".join(
                    part.get("text", "") if isinstance(part, dict) else str(part)
                    for part in content
                )
            summary = str(content).strip()
            return summary[:600]
        except (httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as exc:
            logger.warning(
                "RESUME_SUMMARY_FALLBACK user=%s job_id=%s company=%s error=%s",
                profile.get("user_id", "unknown"), job.get("id", "unknown"),
                company.get("name", "unknown"), exc,
            )
            headline_role = job.get("title") or profile.get("target_role") or profile.get("current_role") or "this role"
            quantified = profile.get("quantified_achievements") or []
            achievement_list = [str(a).strip() for a in (quantified if isinstance(quantified, list) else []) if str(a).strip()]
            if achievement_list:
                best = achievement_list[0].lower().rstrip(".")
                return (
                    f"{profile.get('current_role') or 'Experienced professional'} with a track record of {best}. "
                    f"Bringing this background to {headline_role} work at {company.get('name') or 'this company'}."
                )
            skill_text = ", ".join(highlighted_skills[:4])
            return (
                f"{profile.get('current_role') or 'Experienced professional'} with {len(highlighted_skills)} matching skills "
                f"for this {headline_role} role, including {skill_text or 'core domain skills'}. "
                f"Relevant experience from {', '.join(top_roles[:1]) or 'recent professional work'}."
            )

    def _match_score(
        self,
        *,
        job_targets: list[str],
        highlighted_skills: list[str],
        ranked_experience: list[Dict[str, Any]],
        job: Dict[str, Any],
        profile: Dict[str, Any],
    ) -> int:
        skill_ratio = len(highlighted_skills) / max(len(job_targets), 1)
        top_experience_overlap = ranked_experience[0].get("_overlap_score", 0) if ranked_experience else 0
        experience_ratio = min(top_experience_overlap / 8, 1.0)

        title_match = 0.0
        title_text = " ".join(
            [str(job.get("title") or ""), str(profile.get("current_role") or ""), str(profile.get("target_role") or "")]
        ).lower()
        if any(term in title_text for term in ("engineer", "manager", "analyst", "designer", "developer", "specialist")):
            title_match = 0.6

        score = int(round((skill_ratio * 55 + experience_ratio * 30 + title_match * 15) * 100 / 100))
        return max(28, min(score, 96))

    def _changes(
        self,
        *,
        ranked_experience: list[Dict[str, Any]],
        highlighted_skills: list[str],
        missing_skills: list[str],
    ) -> list[str]:
        changes: list[str] = []
        if ranked_experience:
            top = ranked_experience[0]
            source_index = int(top.get("_source_index", 0))
            if source_index > 0:
                changes.append(
                    f"Moved {top.get('role') or top.get('title') or 'the most relevant role'} to the top based on job alignment."
                )
        if highlighted_skills:
            changes.append(
                f"Reordered skills to lead with {' ,'.join(highlighted_skills[:4]).replace(' ,', ', ')}."
            )
        if missing_skills:
            changes.append(
                f"Flagged likely gaps for review: {', '.join(missing_skills[:4])}."
            )
        if not changes:
            changes.append("Kept the original ordering because the current resume already aligns closely with this role.")
        return changes[:4]

    async def _rewrite_bullets(
        self,
        experiences: list[Dict[str, Any]],
        job: Dict[str, Any],
    ) -> list[Dict[str, Any]]:
        """Reformat experience descriptions into clean bullets. Preserves all domain-specific content."""
        if not experiences:
            return experiences

        exp_input_parts: list[str] = []
        for i, exp in enumerate(experiences[:5]):
            desc = exp.get("description") or ""
            if isinstance(desc, list):
                desc_text = " ".join(str(x) for x in desc)
            else:
                desc_text = str(desc)
            exp_input_parts.append(
                f"Role {i}: {exp.get('role') or ''} at {exp.get('company') or ''}\n{desc_text[:800]}"
            )

        prompt = f"""You are reformatting resume experience descriptions into clean bullet points.
Your job is to improve STRUCTURE and CLARITY only — do NOT change the substance.

CRITICAL RULES:
- PRESERVE every specific technology name, tool, framework, library, and metric EXACTLY as written. Never replace them with generic terms.
- Do NOT genericize: "Apache Kafka" must stay "Apache Kafka", not "streaming technologies". "AWS SageMaker" stays "AWS SageMaker", not "cloud AI services".
- Do NOT add, invent, or imply skills, metrics, employers, or dates that are not in the original text.
- Convert long prose into 3–5 concise action bullets per role.
- Start each bullet with a strong verb: Built, Led, Reduced, Delivered, Designed, Deployed, Trained, Developed, Implemented.
- Keep each bullet under 140 characters.
- If a real metric exists (%, $, users, ms, etc.) keep it exactly.

Good example:
Input: "Developed real-time analytics for streaming data using Apache Kafka and Flink. Used AWS SageMaker for model training and deployment."
Output: ["Built real-time analytics pipeline using Apache Kafka and Apache Flink", "Deployed ML models via AWS SageMaker for scalable training and inference"]

Bad example (do NOT do this):
Input: "Developed real-time analytics using Apache Kafka"
Output: "Built end-to-end engineering solutions using advanced computational methods" ← WRONG: loses all specificity

Return JSON only — no markdown fences:
[{{"role_index": 0, "bullets": ["...", "..."]}}]

Experiences:
{chr(10).join(exp_input_parts)}
"""
        try:
            response = await llm.ainvoke(prompt)
            content = getattr(response, "content", response)
            if isinstance(content, list):
                content = "".join(
                    p.get("text", "") if isinstance(p, dict) else str(p) for p in content
                )
            m = re.search(r"\[[\s\S]*\]", str(content))
            if not m:
                return experiences
            rewrites = json.loads(m.group(0))
            result = list(experiences)
            for item in rewrites:
                idx = int(item.get("role_index", -1))
                bullets = item.get("bullets") or []
                if 0 <= idx < len(result) and bullets:
                    result[idx] = {**result[idx], "description": [str(b).strip() for b in bullets if str(b).strip()]}
            return result
        except Exception as exc:
            logger.warning("BULLET_REWRITE_FAILED: %s — using originals", exc)
            return experiences

    def _format_date_range(self, item: Dict[str, Any]) -> str:
        _placeholder = re.compile(r'^\[.*\]$')
        _year = re.compile(r'^(19|20)\d{2}$|^[Pp]resent$|^[Cc]urrent$')

        def _safe_year(val: Any) -> str:
            v = str(val or "").strip()
            if not v or _placeholder.match(v) or not _year.match(v):
                return ""
            return v

        start = _safe_year(item.get("startYear") or item.get("start"))
        end = _safe_year(item.get("endYear") or item.get("end"))
        if start and end:
            return f"{start} – {end}"
        if start:
            return start
        # End-only: a real year alone is meaningful; "Present" alone is not
        if end and end.lower() not in ("present", "current"):
            return end
        return ""

    def _experience_html(self, ranked_experience: list[Dict[str, Any]]) -> str:
        blocks: list[str] = []
        for item in ranked_experience:
            title = html.escape(str(item.get("role") or item.get("title") or "Experience"))
            raw_company = str(item.get("company") or "")
            # title-case ALL-CAPS company names (e.g. "XSPACES" → "Xspaces")
            company = html.escape(raw_company.title() if raw_company.isupper() else raw_company)
            location = ", ".join(
                part for part in [str(item.get("city") or "").strip(), str(item.get("country") or "").strip()] if part
            )
            date_range = html.escape(self._format_date_range(item))
            description_raw = item.get("description") or ""
            if isinstance(description_raw, list):
                description_lines = [str(line).strip(" -•") for line in description_raw if str(line).strip()]
            else:
                description_lines = [line.strip(" -•") for line in re.split(r"[\n•]+", str(description_raw)) if line.strip()]
            bullets = "".join(
                f"<li>{html.escape(line)}</li>" for line in description_lines[:5]
            )
            meta_line = " · ".join(part for part in [company, html.escape(location)] if part)
            blocks.append(
                f"""
                <section class="resume-item">
                  <div class="row">
                    <h3>{title}</h3>
                    {f'<span class="meta">{date_range}</span>' if date_range else ''}
                  </div>
                  {f'<p class="meta">{meta_line}</p>' if meta_line else ''}
                  {f'<ul>{bullets}</ul>' if bullets else ''}
                </section>
                """
            )
        return "".join(blocks) or "<p class=\"muted\">No work experience available.</p>"

    def _education_html(self, education: Any) -> str:
        if not isinstance(education, list) or not education:
            return "<p class=\"muted\">No education details available.</p>"
        rows: list[str] = []
        for item in education[:4]:
            if not isinstance(item, dict):
                continue
            degree = html.escape(str(item.get("degree") or "Education"))
            major = html.escape(str(item.get("major") or ""))
            school = html.escape(str(item.get("school") or ""))
            date_range = html.escape(self._format_date_range(item))
            subtitle = " · ".join(part for part in [major, school] if part)
            rows.append(
                f"""
                <section class="resume-item">
                  <div class="row">
                    <div>
                      <h3>{degree}</h3>
                      {f'<p class="meta">{subtitle}</p>' if subtitle else ''}
                    </div>
                    {f'<div class="meta right">{date_range}</div>' if date_range else ''}
                  </div>
                </section>
                """
            )
        return "".join(rows) or "<p class=\"muted\">No education details available.</p>"

    def _skills_html(self, highlighted_skills: list[str], all_skills: list[str]) -> str:
        if not highlighted_skills and not all_skills:
            return "<p class=\"muted\">No skills available.</p>"
        highlighted_set = {s.lower() for s in highlighted_skills}
        supporting = [s for s in all_skills if s.lower() not in highlighted_set][:12]
        core_chips = "".join(
            f'<span class="chip chip-highlighted">{html.escape(self._display_skill(s))}</span>'
            for s in highlighted_skills[:12]
        )
        supporting_chips = "".join(
            f'<span class="chip">{html.escape(self._display_skill(s))}</span>'
            for s in supporting
        )
        sections: list[str] = []
        if core_chips:
            sections.append(f'<p class="skills-label">Core Skills</p><div class="chips">{core_chips}</div>')
        if supporting_chips:
            sections.append(f'<p class="skills-label">Additional Skills</p><div class="chips">{supporting_chips}</div>')
        return "".join(sections) or "<p class=\"muted\">No skills available.</p>"

    _PLACEHOLDER_RE = re.compile(r'\[(?:PHONE|EMAIL|LOCATION|CANDIDATE|URL|NAME)[^\]]*\]', re.IGNORECASE)

    def _validate_before_render(
        self,
        *,
        profile: Dict[str, Any],
        ranked_experience: list[Dict[str, Any]],
        summary: str,
    ) -> None:
        """Log warnings for data quality issues. Never raises — rendering always proceeds."""
        user_hint = str(profile.get("user_id") or "unknown")

        # Check summary for placeholders
        if self._PLACEHOLDER_RE.search(summary):
            logger.warning("RENDER_VALIDATION user=%s: placeholder in summary", user_hint)

        for i, exp in enumerate(ranked_experience):
            company = str(exp.get("company") or "")
            role = str(exp.get("role") or "")

            # Check for placeholders in any field
            for field, value in exp.items():
                if isinstance(value, str) and self._PLACEHOLDER_RE.search(value):
                    logger.warning(
                        "RENDER_VALIDATION user=%s: placeholder in experience[%d].%s",
                        user_hint, i, field,
                    )

            # Check for blob descriptions (single string over 300 chars)
            desc = exp.get("description") or ""
            if isinstance(desc, str) and len(desc) > 300:
                logger.warning(
                    "RENDER_VALIDATION user=%s: experience[%d] '%s @ %s' has blob description (%d chars) — should be bullets",
                    user_hint, i, role, company, len(desc),
                )

            # Check for missing dates
            start = str(exp.get("startYear") or "").strip()
            end = str(exp.get("endYear") or "").strip()
            if not start and not end:
                logger.warning(
                    "RENDER_VALIDATION user=%s: experience[%d] '%s @ %s' has no dates",
                    user_hint, i, role, company,
                )

    def _render_html(
        self,
        *,
        profile: Dict[str, Any],
        company: Dict[str, Any],
        job: Dict[str, Any],
        summary: str,
        highlighted_skills: list[str],
        ranked_experience: list[Dict[str, Any]],
    ) -> str:
        full_name = html.escape(str(profile.get("resume_full_name") or "Candidate"))
        current_role = html.escape(str(profile.get("current_role") or job.get("title") or ""))
        all_skills = self._normalize_skill_list(profile.get("resume_skills") or [])
        return f"""<!DOCTYPE html>
<html>
  <head>
    <meta charset="utf-8" />
    <title>Tailored Resume</title>
    <style>
      body {{
        font-family: Inter, Arial, sans-serif;
        color: #0f172a;
        background: #ffffff;
        margin: 0;
        padding: 32px;
        line-height: 1.5;
      }}
      .page {{
        max-width: 860px;
        margin: 0 auto;
      }}
      h1 {{
        font-size: 28px;
        margin: 0 0 4px;
      }}
      h2 {{
        font-size: 13px;
        letter-spacing: 0.12em;
        text-transform: uppercase;
        margin: 24px 0 12px;
        color: #475569;
      }}
      h3 {{
        margin: 0;
        font-size: 16px;
      }}
      .muted, .meta {{
        color: #64748b;
        font-size: 13px;
      }}
      .header {{
        border-bottom: 1px solid #e2e8f0;
        padding-bottom: 18px;
      }}
      .row {{
        display: flex;
        justify-content: space-between;
        gap: 16px;
      }}
      .right {{
        text-align: right;
      }}
      .summary {{
        font-size: 14px;
        line-height: 1.7;
        color: #1e293b;
      }}
      .chips {{
        display: flex;
        flex-wrap: wrap;
        gap: 8px;
      }}
      .chip {{
        display: inline-flex;
        align-items: center;
        border-radius: 999px;
        padding: 6px 10px;
        font-size: 12px;
        border: 1px solid #cbd5e1;
        background: #f8fafc;
      }}
      .chip-highlighted {{
        background: #eef2ff;
        border-color: #c7d2fe;
        color: #4338ca;
      }}
      .resume-item {{
        border-bottom: 1px solid #f1f5f9;
        padding: 12px 0;
      }}
      ul {{
        margin: 10px 0 0 18px;
        padding: 0;
      }}
      li {{
        margin-bottom: 6px;
      }}
      .role {{
        font-size: 15px;
        color: #475569;
        margin: 4px 0 0;
      }}
      .skills-label {{
        font-size: 11px;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 0.08em;
        color: #94a3b8;
        margin: 12px 0 6px;
      }}
      @media print {{
        @page {{ margin: 15mm; }}
        body {{ padding: 0; }}
      }}
    </style>
  </head>
  <body>
    <div class="page">
      <header class="header">
        <h1>{full_name}</h1>
        {f'<p class="role">{current_role}</p>' if current_role else ''}
      </header>

      <section>
        <h2>Summary</h2>
        <div class="summary">{html.escape(summary)}</div>
      </section>

      <section>
        <h2>Experience</h2>
        {self._experience_html(ranked_experience)}
      </section>

      <section>
        <h2>Skills</h2>
        {self._skills_html(highlighted_skills, all_skills)}
      </section>

      <section>
        <h2>Education</h2>
        {self._education_html(profile.get("resume_education"))}
      </section>
    </div>
  </body>
</html>"""

    async def generate_tailored_resume(
        self,
        *,
        user_id: str,
        company_id: str,
        job_id: str,
    ) -> Dict[str, Any]:
        ctx = await self._load_context(user_id=user_id, company_id=company_id, job_id=job_id)
        cache_key = self._cache_key(
            user_id=user_id,
            company_id=company_id,
            job_id=job_id,
            content_fingerprint=ctx.content_fingerprint,
        )
        cached = self._cache_get(cache_key)
        if cached:
            return {**cached, "from_cache": True}

        highlighted_skills, missing_skills = self._skill_overlap(ctx.profile, ctx.job)
        ranked_experience = self._rank_experience(ctx.profile, ctx.job)
        ranked_experience = await self._rewrite_bullets(ranked_experience, ctx.job)
        job_targets = self._job_skill_targets(ctx.job)
        summary = await self._generate_summary(
            profile=ctx.profile,
            company=ctx.company,
            job=ctx.job,
            highlighted_skills=highlighted_skills,
            ranked_experience=ranked_experience,
        )
        self._validate_before_render(
            profile=ctx.profile,
            ranked_experience=ranked_experience,
            summary=summary,
        )
        html_resume = self._render_html(
            profile=ctx.profile,
            company=ctx.company,
            job=ctx.job,
            summary=summary,
            highlighted_skills=highlighted_skills,
            ranked_experience=ranked_experience,
        )
        payload = {
            "company_id": company_id,
            "job_id": job_id,
            "company_name": ctx.company.get("name"),
            "job_title": ctx.job.get("title"),
            "match_score": self._match_score(
                job_targets=job_targets,
                highlighted_skills=highlighted_skills,
                ranked_experience=ranked_experience,
                job=ctx.job,
                profile=ctx.profile,
            ),
            "changes": self._changes(
                ranked_experience=ranked_experience,
                highlighted_skills=highlighted_skills,
                missing_skills=missing_skills,
            ),
            "highlighted_skills": highlighted_skills,
            "missing_skills": missing_skills,
            "rendered_html": html_resume,
            "from_cache": False,
        }
        self._cache_put(cache_key, payload)
        return payload


tailored_resume_service = TailoredResumeService()
