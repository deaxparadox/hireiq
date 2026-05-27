# backend/services/resume_parser.py
"""Sprint 3 Story 15: PDF/DOCX text extraction + Gemini structural parse on redacted CV text."""

from __future__ import annotations

import asyncio
import io
import json
import logging
import re
from typing import Any, Dict, List, Tuple

import httpx

from core.llm import llm_no_think as _resume_llm

logger = logging.getLogger(__name__)

MAX_FILE_SIZE_BYTES = 5 * 1024 * 1024
ALLOWED_EXTENSIONS = frozenset({".pdf", ".docx"})

_PLACEHOLDER_RE = re.compile(r'^\[.*\]$')
_YEAR_RE = re.compile(r'^(19|20)\d{2}$|^[Pp]resent$|^[Cc]urrent$')
_PLACEHOLDER_PAT = re.compile(r'\[(?:CANDIDATE|EMAIL|PHONE|LOCATION|URL)\]', re.IGNORECASE)

# Detect numbers, currencies, K/M/B suffixes, or metric nouns that signal a measurable outcome.
_METRIC_RE = re.compile(
    r'\b\d+\s*%'
    r'|[$€£¥]\s*\d+'
    r'|\b\d{2,}[KkMmBb]?\b'
    r'|\b(users?|clients?|days?|hours?|weeks?|months?|markets?|teams?|people|'
    r'countries|regions|headcount|seats?|accounts?)\b',
    re.IGNORECASE,
)


def _has_metric(text: str) -> bool:
    """True if text contains a quantifiable metric."""
    return bool(_METRIC_RE.search(text or ""))


def _strip_placeholders(value: Any) -> Any:
    """Recursively remove PII placeholder strings from Gemini-parsed output.

    Targets only the 5 named placeholders the pipeline uses, not all [.*] patterns,
    to avoid stripping legitimate CV text like [Freelance] or [Contract].
    """
    if isinstance(value, str):
        cleaned = _PLACEHOLDER_PAT.sub("", value).strip(" ,;:-")
        return cleaned if cleaned else None
    if isinstance(value, list):
        result = [_strip_placeholders(item) for item in value]
        return [item for item in result if item not in (None, "", [], {})]
    if isinstance(value, dict):
        return {k: _strip_placeholders(v) for k, v in value.items()}
    return value


def _normalize_achievement(item: Any) -> Dict[str, Any]:
    """Normalise a string or partial dict achievement into the canonical schema."""
    if isinstance(item, str):
        return {
            "text": item,
            "role": None,
            "company": None,
            "impact": None,
            "skills_used": [],
            "relevance_tags": [],
            "has_metric": _has_metric(item),
            "enriched_text": None,
            "source": "cv",
        }
    if isinstance(item, dict):
        text = item.get("text") or ""
        return {
            "text": text,
            "role": item.get("role"),
            "company": item.get("company"),
            "impact": item.get("impact"),
            "skills_used": item.get("skills_used") or [],
            "relevance_tags": item.get("relevance_tags") or [],
            "has_metric": item.get("has_metric") if item.get("has_metric") is not None else _has_metric(text),
            "enriched_text": item.get("enriched_text"),
            "source": item.get("source") or "cv",
        }
    # Fallback for unexpected types
    return {
        "text": str(item),
        "role": None,
        "company": None,
        "impact": None,
        "skills_used": [],
        "relevance_tags": [],
        "has_metric": _has_metric(str(item)),
        "enriched_text": None,
        "source": "cv",
    }


def extract_text_from_pdf(file_bytes: bytes) -> str:
    import fitz  # PyMuPDF

    doc = fitz.open(stream=file_bytes, filetype="pdf")
    parts: List[str] = []
    for page in doc:
        t = page.get_text() or ""
        if t.strip():
            parts.append(t)
    doc.close()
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
- quantified_achievements: array of objects, one per achievement found in the CV. Max 10, pick strongest.
  Each object: {{"text": "exact quote from CV", "role": "job role it came from or null", "company": "company name or null", "impact": "brief impact phrase or null", "skills_used": ["skill1"], "relevance_tags": ["domain1", "domain2"], "has_metric": true/false}}
  Examples: {{"text": "Grew ARR by 40% YoY", "role": "Sales Director", "company": "Acme", "impact": "+40% ARR", "skills_used": ["CRM", "forecasting"], "relevance_tags": ["sales", "revenue growth"], "has_metric": true}}
  Rules: only include bullets describing a RESULT or OUTCOME (not routine duties). "Managed a team of 5" = skip. "Grew team from 3 to 12, increasing output by 40%" = include.
  Set has_metric=true if the text contains specific numbers, percentages, or monetary values. Set has_metric=false for soft achievements like "Launched new product line in APAC".
  relevance_tags: 1-3 domain/skill tags that describe what this achievement is about (e.g. "forecasting", "team leadership", "cost reduction").
  Use empty array if no achievements found.
- certifications: array of strings for certifications and credentials found in the CV (e.g. "AWS Solutions Architect", "PMP", "CFA"). Do NOT include these in quantified_achievements.
- candidate_location: string or null (city or country where the candidate is based — e.g. "Utrecht, Netherlands", "Amsterdam", "Rotterdam"). Extract from the CV header/contact section. Use null if not found.

Use empty arrays where unknown. Use null for missing strings.

RESUME TEXT:
---
{clipped}
---
"""

    try:
        response = await _resume_llm.ainvoke(prompt, called_from="resume_parser")
        raw = response.content if hasattr(response, "content") else str(response)
    except (asyncio.TimeoutError, httpx.HTTPError, ConnectionError, RuntimeError, ValueError, TypeError) as e:
        logger.warning("resume_parser: Gemini call failed (%s) — returning empty parse", type(e).__name__)
        return {}, {}
    m = re.search(r"\{[\s\S]*\}", raw)
    if not m:
        logger.warning("resume_parser: no JSON object in Gemini response")
        return {}, {}

    try:
        data = json.loads(m.group(0))
    except json.JSONDecodeError as e:
        logger.warning("resume_parser: JSON decode failed: %s", e)
        return {}, {}

    raw_achievements = data.get("quantified_achievements") or []
    if not isinstance(raw_achievements, list):
        raw_achievements = []
    normalized_achievements = [_normalize_achievement(a) for a in raw_achievements if a]

    raw_certs = data.get("certifications") or []
    certifications = [str(c).strip() for c in raw_certs if str(c).strip()] if isinstance(raw_certs, list) else []

    parsed: Dict[str, Any] = {
        "current_role": data.get("current_role"),
        "working_language_pref": data.get("working_language_pref"),
        "resume_education": _clean_education(data.get("resume_education")),
        "resume_work_experience": _clean_work_experience(data.get("resume_work_experience")),
        "resume_skills": data.get("resume_skills") or [],
        "quantified_achievements": normalized_achievements,
        "certifications": certifications,
        "candidate_location": data.get("candidate_location"),
    }
    for k in ("resume_education", "resume_work_experience", "resume_skills", "quantified_achievements", "certifications"):
        if not isinstance(parsed[k], list):
            parsed[k] = []

    # Strip any PII placeholder strings Gemini echoed back into the output.
    # Covers all string/list fields — years are already guarded by _clean_year.
    for field in ("current_role", "working_language_pref", "candidate_location",
                  "resume_skills", "certifications"):
        parsed[field] = _strip_placeholders(parsed[field])

    for entry in parsed.get("resume_work_experience") or []:
        entry["city"] = _strip_placeholders(entry.get("city"))
        entry["country"] = _strip_placeholders(entry.get("country"))
        entry["description"] = _strip_placeholders(entry.get("description")) or []

    for entry in parsed.get("resume_education") or []:
        entry["school"] = _strip_placeholders(entry.get("school"))
        entry["degree"] = _strip_placeholders(entry.get("degree"))
        entry["major"] = _strip_placeholders(entry.get("major"))

    for ach in parsed.get("quantified_achievements") or []:
        ach["text"] = _strip_placeholders(ach.get("text")) or ""
        ach["impact"] = _strip_placeholders(ach.get("impact"))
        ach["skills_used"] = _strip_placeholders(ach.get("skills_used")) or []
        ach["relevance_tags"] = _strip_placeholders(ach.get("relevance_tags")) or []

    conf = _confidence_from_parsed(parsed)
    return parsed, conf
