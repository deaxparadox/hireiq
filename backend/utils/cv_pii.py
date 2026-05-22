# backend/utils/cv_pii.py
"""
Sprint 3 Story 15: local CV/resume PII detection and redaction (GDPR).

spaCy NER when `en_core_web_sm` is available; regex fallbacks always run.
Never log raw CV text at INFO.
"""

from __future__ import annotations

import logging
import re
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

Span = Tuple[str, int, int]  # surface text, start, end (exclusive end in Python slice style: end index exclusive? use [start:end) )

# Use half-open [start, end) intervals everywhere.
SpanIE = Tuple[int, int]

_EMAIL_RE = re.compile(
    r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b",
    re.IGNORECASE,
)
# Pragmatic phone patterns (intl + common groupings).
# \b at start: prevents matching mid-number (e.g. "018" inside "2018-2022").
# Negative lookahead: skips YYYY-YYYY date ranges at word boundaries.
# _sweep_emails_phones also applies a digit-count guard as defence-in-depth.
_PHONE_RE = re.compile(
    r"\b(?!(?:19|20)\d{2}\s*[-–]\s*(?:19|20)\d{2}\b)"
    r"(?:\+?\d{1,3}[\s.\-]?)?(?:\(?\d{2,4}\)?[\s.\-]?)?\d{2,4}[\s.\-]?\d{2,4}[\s.\-]?\d{0,6}\b"
)
_LINKEDIN_RE = re.compile(
    r"https?://(?:www\.)?linkedin\.com/in/[\w\-_%/?#&=]+",
    re.IGNORECASE,
)
_URL_RE = re.compile(r"https?://[^\s)\]>]+", re.IGNORECASE)

# Words that identify job titles / education lines — a CV header line containing
# any of these cannot be the candidate's name. Shared with tailored_resume_service.
_TECH_TERM_BLOCKLIST: frozenset = frozenset({
    # JS ecosystem
    "node", "node.js", "nodejs", "react", "react.js", "reactjs",
    "vue", "vue.js", "angular", "next", "next.js", "express", "express.js",
    "nuxt", "nuxt.js", "svelte", "remix",
    # Python ecosystem
    "django", "flask", "fastapi", "celery", "sqlalchemy",
    # AI / ML — abbreviations spaCy misreads as country codes or names
    "ai", "ml", "nlp", "llm", "llms", "rag", "cv",
    "langchain", "langgraph", "pytorch", "tensorflow", "keras",
    "huggingface", "openai", "anthropic", "gemini", "mistral",
    "pinecone", "chromadb", "weaviate", "qdrant",
    # Cloud / infra
    "aws", "gcp", "azure", "heroku", "vercel", "netlify", "railway",
    "docker", "kubernetes", "terraform", "ansible",
    # Platforms / services
    "linkedin", "github", "gitlab", "bitbucket", "jira", "confluence",
    "slack", "notion", "figma", "stripe",
    # Other common false positives in tech CVs
    "api", "apis", "rest", "sql", "nosql", "json", "xml", "css", "html",
    "ci", "cd", "cli", "sdk", "orm", "etl",
})

_NAME_BLOCKLIST: frozenset = frozenset({
    # Job title words
    "engineer", "manager", "analyst", "designer", "developer", "scientist",
    "architect", "consultant", "director", "officer", "lead", "senior",
    "junior", "jr", "sr", "chief", "head", "president", "vice", "associate",
    "principal", "specialist", "coordinator", "intern", "assistant", "executive",
    # Degree / education words
    "bachelor", "master", "doctor", "phd", "mba", "bsc", "msc", "mtech",
    "btech", "technology", "engineering", "science", "arts", "information",
    "computer", "degree", "university", "college", "institute",
    # CV header words
    "resume", "curriculum", "vitae",
})

# Section headers that a name line must not start with.
_NAME_SECTION_WORDS: frozenset = frozenset({
    "summary", "experience", "education", "skills", "objective", "contact",
    "profile", "about", "portfolio", "projects", "certifications", "awards",
    "references", "languages", "work", "employment", "career",
})

_nlp = None  # lazy spacy model or False if unavailable


def _get_nlp():
    """Lazy-load spaCy model once; return None if missing."""
    global _nlp
    if _nlp is False:
        return None
    if _nlp is not None:
        return _nlp
    try:
        import spacy

        _nlp = spacy.load("en_core_web_sm")
        return _nlp
    except (ImportError, OSError, ValueError) as e:
        # TD1-2: Avoid blind exception handling; spaCy load failures are expected on missing model/install.
        logger.warning("cv_pii: spaCy model unavailable (%s); using regex-only PII detection", e)
        _nlp = False
        return None


def _merge_intervals(intervals: List[SpanIE]) -> List[SpanIE]:
    if not intervals:
        return []
    intervals = sorted(intervals, key=lambda x: (x[0], x[1]))
    merged: List[SpanIE] = [intervals[0]]
    for s, e in intervals[1:]:
        ps, pe = merged[-1]
        if s <= pe:
            merged[-1] = (ps, max(pe, e))
        else:
            merged.append((s, e))
    return merged


def _interval_overlaps(a: SpanIE, b: SpanIE) -> bool:
    return not (a[1] <= b[0] or b[1] <= a[0])


def _header_end_index(text: str, max_lines: int = 5) -> int:
    if not text:
        return 0
    start = 0
    lines = 0
    for i, c in enumerate(text):
        if c == "\n":
            lines += 1
            if lines >= max_lines:
                return min(len(text), i + 1)
    return len(text)


def _contact_zones(text: str, email_spans: List[SpanIE], phone_spans: List[SpanIE]) -> List[SpanIE]:
    zones: List[SpanIE] = [(0, _header_end_index(text, 5))]
    n = len(text)
    for s, e in email_spans + phone_spans:
        zones.append((max(0, s - 200), min(n, e + 200)))
    return _merge_intervals(zones)


def _in_any_zone(start: int, end: int, zones: List[SpanIE]) -> bool:
    ent = (start, end)
    for z in zones:
        if _interval_overlaps(ent, z):
            return True
    return False


def detect_pii(text: str) -> Dict[str, List[Span]]:
    """
    Detect PII spans using regex + optional spaCy NER.

    Returns:
      names, emails, phones, addresses (GPE/LOC in contact zones), urls
      Each value is a list of (surface, start, end) with [start:end) slice semantics.
    """
    if not text or not isinstance(text, str):
        return {
            "names": [],
            "emails": [],
            "phones": [],
            "addresses": [],
            "urls": [],
        }

    emails: List[Span] = []
    for m in _EMAIL_RE.finditer(text):
        emails.append((m.group(0), m.start(), m.end()))

    phones: List[Span] = []
    for m in _PHONE_RE.finditer(text):
        if len(re.sub(r"\D", "", m.group(0))) < 8:
            continue
        phones.append((m.group(0), m.start(), m.end()))

    email_ie = [(s, e) for _, s, e in emails]
    phone_ie = [(s, e) for _, s, e in phones]
    zones = _contact_zones(text, email_ie, phone_ie)

    urls: List[Span] = []
    for m in _LINKEDIN_RE.finditer(text):
        urls.append((m.group(0), m.start(), m.end()))
    for m in _URL_RE.finditer(text):
        s, e = m.start(), m.end()
        if any(s == u[1] and e == u[2] for u in urls):
            continue
        urls.append((m.group(0), s, e))

    names: List[Span] = []
    addresses: List[Span] = []

    nlp = _get_nlp()
    if nlp is not None:
        doc = nlp(text[:500_000])  # guard extreme inputs
        for ent in doc.ents:
            # Skip if the full entity OR any single token is a known tech term.
            # Handles multi-word false positives like "RAG pipelines" tagged as PERSON.
            tokens = [t.lower().rstrip(".") for t in ent.text.split()]
            if ent.text.lower().rstrip(".") in _TECH_TERM_BLOCKLIST or any(t in _TECH_TERM_BLOCKLIST for t in tokens):
                continue
            if ent.label_ == "PERSON":
                names.append((ent.text, ent.start_char, ent.end_char))
            elif ent.label_ in ("GPE", "LOC"):
                if _in_any_zone(ent.start_char, ent.end_char, zones):
                    addresses.append((ent.text, ent.start_char, ent.end_char))

    return {
        "names": names,
        "emails": emails,
        "phones": phones,
        "addresses": addresses,
        "urls": urls,
    }


def extract_name_from_header(text: str) -> Optional[str]:
    """Scan the first 8 lines of raw CV text for the candidate's name.

    More reliable than spaCy NER for this specific task:
    - Handles all-caps names ("RITESH SHARMA") that en_core_web_sm misses
    - Avoids false positives on domain jargon ("Hoshin Kanri") spaCy tags as PERSON
    - Title-cases the result so all-caps names are stored cleanly

    Pass 1: lines with 2-4 purely-alpha words, no blocklist words, < 55 chars.
    Pass 2: pipe-separated layouts ("Firstname | Lastname" two-column PDFs).
    Returns None if no candidate name line is found.
    """
    if not text:
        return None

    # Pass 1: clean lines — 2-4 purely-alpha words
    for raw_line in text.split("\n")[:8]:
        line = raw_line.strip()
        if not line:
            continue
        words = line.split()
        if not (2 <= len(words) <= 4):
            continue
        if not all(w.isalpha() for w in words):
            continue
        if any(w.lower() in _NAME_BLOCKLIST for w in words):
            continue
        if len(line) >= 55:
            continue
        if any(line.lower().startswith(w) for w in _NAME_SECTION_WORDS):
            continue
        return line.title()

    # Pass 2: pipe-separated layouts ("Firstname | Lastname")
    for raw_line in text.split("\n")[:8]:
        if not raw_line.lstrip()[:1].isalpha():
            continue
        words = [w for w in raw_line.replace("|", " ").split() if w.isalpha()]
        if not (2 <= len(words) <= 4):
            continue
        candidate = " ".join(words)
        if any(w.lower() in _NAME_BLOCKLIST for w in words):
            continue
        if len(candidate) >= 55:
            continue
        if any(candidate.lower().startswith(w) for w in _NAME_SECTION_WORDS):
            continue
        return candidate.title()

    return None


def extract_contact_pii(text: str) -> Dict[str, Optional[str]]:
    """First candidate name + first email from raw CV text (local only).

    Name extraction priority:
    1. Header heuristic (extract_name_from_header) — scans first 8 lines for a
       2-4 word all-alpha line. Handles all-caps names and avoids spaCy false
       positives on domain jargon (e.g. "Hoshin Kanri" tagged as PERSON).
    2. spaCy PERSON entity fallback — used only when heuristic finds nothing.
    """
    name = extract_name_from_header(text)
    pii = detect_pii(text)  # always needed for email/phone/redaction

    if not name:
        # Fallback: first spaCy PERSON entity, split on newline to strip city
        name = pii["names"][0][0].split("\n")[0].strip() if pii["names"] else None

    email = pii["emails"][0][0].strip() if pii["emails"] else None
    return {"resume_full_name": name, "resume_email": email}


def _sweep_emails_phones(s: str) -> str:
    s = _EMAIL_RE.sub("[EMAIL]", s)

    def _phone_replacer(m: re.Match) -> str:
        # Only replace if the match contains enough digits to be a real phone number.
        # "2018-2022" stripped = "20182022" = 8 digits — preserved as a date range.
        # Real phone "+31 6 12345678" stripped = "31612345678" = 11 digits — redacted.
        # Threshold 8 = minimum international number length AND exact year-range length.
        if len(re.sub(r"\D", "", m.group(0))) < 8:
            return m.group(0)
        return "[PHONE]"

    s = _PHONE_RE.sub(_phone_replacer, s)
    return s


def redact_pii(text: str, pii: Optional[Dict[str, List[Span]]] = None) -> str:
    """
    Replace detected spans with placeholders; sweep residual email/phone patterns.

    PERSON -> [CANDIDATE], EMAIL -> [EMAIL], PHONE -> [PHONE],
    address (contact zone GPE/LOC) -> [LOCATION], URLs -> [URL].
    """
    if not text:
        return text
    data = pii if pii is not None else detect_pii(text)

    replacements: List[Tuple[int, int, str]] = []
    for _, start, end in data.get("names", []):
        replacements.append((start, end, "[CANDIDATE]"))
    for _, start, end in data.get("emails", []):
        replacements.append((start, end, "[EMAIL]"))
    for _, start, end in data.get("phones", []):
        replacements.append((start, end, "[PHONE]"))
    for _, start, end in data.get("addresses", []):
        replacements.append((start, end, "[LOCATION]"))
    for _, start, end in data.get("urls", []):
        replacements.append((start, end, "[URL]"))

    # IMPORTANT: Replace from right-to-left (descending start index).
    # If we replace left-to-right, prior replacements shift string indices and
    # later replacements may hit the wrong locations, leaving PII unredacted.
    replacements.sort(key=lambda x: -x[0])
    out = text
    for s, e, ph in replacements:
        if s < 0 or e > len(out) or s >= e:
            continue
        out = out[:s] + ph + out[e:]

    return _sweep_emails_phones(out)
