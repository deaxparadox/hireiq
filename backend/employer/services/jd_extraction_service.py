"""
JD extraction service — SPEC-148.

Extracts structured EnrichedJD directly from raw job description text via LLM,
without requiring an Arika voice session. Used by the 'Extract & activate' flow.
"""

import json
import logging
import re
from typing import Optional

logger = logging.getLogger(f"{__name__}.JDExtractionService")

_PROMPT = """\
You are extracting a structured job description from raw job description text provided by an employer.

Job Description:
{raw_jd}

Return ONLY a valid JSON object — no markdown, no code fences, no comments, no trailing commas.
Use JSON null (not None), JSON true/false (not True/False).

{{
  "title": "string",
  "seniority_level": "junior|mid|senior|lead|head",
  "employment_type": "full_time|part_time|contract",
  "location": "string",
  "remote_policy": "onsite|hybrid|remote",
  "required_skills": [],
  "preferred_skills": [],
  "required_experience_years": 0,
  "required_industries": [],
  "salary_range": null,
  "key_responsibilities": [],
  "dealbreakers": [],
  "culture_signals": [],
  "team_context": null,
  "first_90_days": null,
  "what_great_looks_like": null,
  "intake_branch": "has_jd",
  "confidence": 0.0
}}

Rules:
- Extract only what is explicitly stated. Do not infer or embellish.
- confidence: 1.0 = all required fields present and clear; 0.0 = almost nothing usable
- required_experience_years must be an integer, 0 if not mentioned
- salary_range must be {{"min": number, "max": number, "currency": "EUR"}} or null
- All list fields must be arrays even if empty
- Return the JSON object only, starting with {{ and ending with }}
"""


def _parse_json(content: str) -> dict:
    m = re.search(r'```(?:json)?\s*\n?(.*?)\n?```', content, re.DOTALL)
    if m:
        content = m.group(1).strip()
    m = re.search(r'\{.*\}', content, re.DOTALL)
    if m:
        content = m.group(0)
    return json.loads(content)


def _placeholder(title: str = "Extracted role") -> "EnrichedJD":
    from employer.models.employer import EnrichedJD
    return EnrichedJD(
        title=title,
        seniority_level="mid",
        employment_type="full_time",
        location="Unknown",
        remote_policy="onsite",
        required_skills=[],
        preferred_skills=[],
        required_experience_years=0,
        required_industries=[],
        key_responsibilities=[],
        intake_branch="has_jd",
        confidence=0.0,
    )


async def extract_enriched_jd_from_text(raw_jd: str, title: Optional[str] = None) -> "EnrichedJD":
    """
    Extract structured EnrichedJD from raw JD text using the same LLM as the voice agent.

    Returns an EnrichedJD with confidence 0.0–1.0.
    On failure returns a placeholder with confidence=0.0 — never raises.
    """
    from employer.models.employer import EnrichedJD
    from core.llm import llm_no_think  # no thinking budget, no output token cap — best for JSON extraction

    if not raw_jd or len(raw_jd.strip()) < 50:
        logger.warning("jd_extraction: raw_jd too short, returning placeholder")
        return _placeholder(title or "New role")

    prompt = _PROMPT.format(raw_jd=raw_jd[:12000])

    try:
        response = await llm_no_think.ainvoke(prompt, called_from="jd_extraction")
        if not response or not response.content or not response.content.strip():
            logger.warning("jd_extraction: LLM returned empty response")
            return _placeholder(title or "New role")
        content = response.content.strip()
        data = _parse_json(content)

        # required_experience_years must be int
        try:
            data["required_experience_years"] = int(data.get("required_experience_years") or 0)
        except (TypeError, ValueError):
            data["required_experience_years"] = 0

        # EnrichedJD requires non-null strings for these fields — fill defaults if LLM returned null
        _required_defaults = {
            "title": title or "New role",
            "seniority_level": "mid",
            "employment_type": "full_time",
            "location": "Not specified",
            "remote_policy": "onsite",
        }
        for field, default in _required_defaults.items():
            if not data.get(field):
                data[field] = default

        # Always mark as has_jd branch
        data["intake_branch"] = "has_jd"

        # Override title if explicitly provided by user
        if title and title.strip():
            data["title"] = title.strip()

        result = EnrichedJD(**data)
        logger.info(
            "jd_extraction: success title=%s confidence=%.2f skills=%d",
            result.title, result.confidence, len(result.required_skills),
        )
        return result

    except Exception as e:
        logger.error("jd_extraction: failed: %s", e)
        return _placeholder(title or "New role")
