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

Return a single JSON object ONLY (no markdown) with these keys:
- current_role: string or null (most recent job title)
- working_language_pref: string or null (e.g. "English" if the CV is in English)
- resume_education: array of objects {{ "school": string, "degree": string, "major": string, "startYear": string, "endYear": string }}
- resume_work_experience: array of objects {{ "company": string, "role": string, "startYear": string, "endYear": string, "city": string, "country": string, "description": string }}
- resume_skills: array of short skill strings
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

    # Normalise to plain dicts/lists
    parsed: Dict[str, Any] = {
        "current_role": data.get("current_role"),
        "working_language_pref": data.get("working_language_pref"),
        "resume_education": data.get("resume_education") or [],
        "resume_work_experience": data.get("resume_work_experience") or [],
        "resume_skills": data.get("resume_skills") or [],
        "quantified_achievements": data.get("quantified_achievements") or [],
    }
    for k in ("resume_education", "resume_work_experience", "resume_skills", "quantified_achievements"):
        if not isinstance(parsed[k], list):
            parsed[k] = []

    conf = _confidence_from_parsed(parsed)
    return parsed, conf
