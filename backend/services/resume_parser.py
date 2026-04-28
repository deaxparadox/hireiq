# backend/services/resume_parser.py
"""Sprint 3 Story 15: PDF/DOCX text extraction + Gemini structural parse on redacted CV text."""

from __future__ import annotations

import io
import json
import logging
import re
from typing import Any, Dict, List, Tuple

from core.llm import llm as _resume_llm

logger = logging.getLogger(__name__)

MAX_FILE_SIZE_BYTES = 5 * 1024 * 1024
ALLOWED_EXTENSIONS = frozenset({".pdf", ".docx"})

_PLACEHOLDER_RE = re.compile(r'^\[.*\]$')
_YEAR_RE = re.compile(r'^(19|20)\d{2}$|^[Pp]resent$|^[Cc]urrent$')


def extract_text_from_pdf(file_bytes: bytes) -> str:
    from PyPDF2 import PdfReader

    reader = PdfReader(io.BytesIO(file_bytes))
    parts: List[str] = []
    for page in reader.pages:
        t = page.extract_text() or ""
        if t.strip():
            parts.append(t)
    return "\n\n".join(parts).strip()


def extract_text_from_docx(file_bytes: bytes) -> str:
    import docx

    document = docx.Document(io.BytesIO(file_bytes))
    return "\n".join(p.text for p in document.paragraphs if p.text).strip()


def _clean_year(value: Any) -> str | None:
    """Return value if it looks like a year or 'Present', else None."""
    v = str(value or "").strip()
    if not v:
        return None
    if _PLACEHOLDER_RE.match(v) or not _YEAR_RE.match(v):
        return None
    return v


def _clean_description(value: Any) -> list[str]:
    """Normalise description to a list of non-empty bullet strings."""
    if isinstance(value, list):
        return [str(item).strip(" -•") for item in value if str(item).strip()]
    if isinstance(value, str) and value.strip():
        lines = [line.strip(" -•") for line in re.split(r"[\n•]+", value) if line.strip()]
        return lines if lines else [value.strip()]
    return []


def _clean_work_experience(entries: Any) -> list[Dict[str, Any]]:
    if not isinstance(entries, list):
        return []
    cleaned = []
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        cleaned.append({
            **entry,
            "startYear": _clean_year(entry.get("startYear")),
            "endYear": _clean_year(entry.get("endYear")),
            "description": _clean_description(entry.get("description")),
        })
    return cleaned


def _clean_education(entries: Any) -> list[Dict[str, Any]]:
    if not isinstance(entries, list):
        return []
    cleaned = []
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        cleaned.append({
            **entry,
            "startYear": _clean_year(entry.get("startYear")),
            "endYear": _clean_year(entry.get("endYear")),
        })
    return cleaned


def _confidence_from_parsed(parsed: Dict[str, Any]) -> Dict[str, float]:
    """Heuristic extraction confidence per field (0..1), not company DB confidence."""
    out: Dict[str, float] = {}
    for key in (
        "current_role",
        "working_language_pref",
        "resume_education",
        "resume_work_experience",
        "resume_skills",
        "quantified_achievements",
    ):
        v = parsed.get(key)
        if v is None:
            out[key] = 0.0
        elif isinstance(v, str):
            out[key] = 0.85 if v.strip() else 0.0
        elif isinstance(v, list):
            out[key] = min(1.0, 0.5 + 0.1 * min(len(v), 5))
        else:
            out[key] = 0.5
    return out


async def parse_resume_with_gemini(redacted_text: str) -> Tuple[Dict[str, Any], Dict[str, float]]:
    """
    Send anonymised CV text to Gemini (structured_llm from core.llm — no extra genai.configure).

    Returns (parsed_fields, confidence_dict).
    """
    clipped = redacted_text[:24_000] if redacted_text else ""
    prompt = f"""You extract structured career data from a resume/CV text.

CRITICAL: This text was anonymised. Placeholders like [CANDIDATE], [EMAIL], [PHONE], [LOCATION], [URL] replaced real PII.
Do NOT invent or reconstruct names, emails, phones, or addresses. Ignore placeholders for identity.
If you see a placeholder like [PHONE] or [EMAIL] where a date or year should be, use null instead.

Return a single JSON object ONLY (no markdown) with these keys:
- current_role: string or null (most recent job title)
- working_language_pref: string or null (e.g. "English" if the CV is in English)
- resume_education: array of objects {{ "school": string, "degree": string, "major": string, "startYear": string or null, "endYear": string or null }}
  startYear and endYear must be a 4-digit year like "2021", or "Present", or null. Never a phone number or placeholder.
- resume_work_experience: array of objects {{ "company": string, "role": string, "startYear": string or null, "endYear": string or null, "city": string, "country": string, "description": array of strings }}
  startYear and endYear must be a 4-digit year like "2021", or "Present", or null. Never a phone number or placeholder.
  description must be an array of 2-5 short bullet strings, each under 150 characters, each starting with an action verb.
  Example description: ["Led migration of legacy system to AWS reducing costs by 30%", "Built real-time NLP pipeline serving 500k daily users"]
- resume_skills: array of short skill strings (be thorough — extract all technical tools, languages, frameworks, and domain skills mentioned)
- quantified_achievements: array of strings with metrics or certifications (e.g. "AWS Solutions Architect", "Increased revenue 23% YoY")

Use empty arrays where unknown. Use null for missing strings.

RESUME TEXT:
---
{clipped}
---
"""

    response = await _resume_llm.ainvoke(prompt)
    raw = response.content if hasattr(response, "content") else str(response)
    m = re.search(r"\{[\s\S]*\}", raw)
    if not m:
        logger.warning("resume_parser: no JSON object in Gemini response")
        return {}, {}

    try:
        data = json.loads(m.group(0))
    except json.JSONDecodeError as e:
        logger.warning("resume_parser: JSON decode failed: %s", e)
        return {}, {}

    parsed: Dict[str, Any] = {
        "current_role": data.get("current_role"),
        "working_language_pref": data.get("working_language_pref"),
        "resume_education": _clean_education(data.get("resume_education")),
        "resume_work_experience": _clean_work_experience(data.get("resume_work_experience")),
        "resume_skills": data.get("resume_skills") or [],
        "quantified_achievements": data.get("quantified_achievements") or [],
    }
    for k in ("resume_education", "resume_work_experience", "resume_skills", "quantified_achievements"):
        if not isinstance(parsed[k], list):
            parsed[k] = []

    conf = _confidence_from_parsed(parsed)
    return parsed, conf
