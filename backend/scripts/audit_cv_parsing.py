#!/usr/bin/env python3
"""
CV parsing audit — runs the exact same pipeline as POST /user/upload-resume,
including the Gemini LLM parse step.

Use this to visually inspect what the backend produces for any CV file so
you can catch date extraction gaps, empty achievements, or missing fields
before a user reports them.

Usage:
    python scripts/audit_cv_parsing.py /path/to/resume.pdf
    python scripts/audit_cv_parsing.py /path/to/cv.docx
    python scripts/audit_cv_parsing.py cv1.pdf cv2.pdf   # multiple files
"""

from __future__ import annotations

import asyncio
import os
import sys

# ── path setup ─────────────────────────────────────────────────────────────
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Load .env before any settings/llm imports so GOOGLE_API_KEY is available
from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env"))

# ── imports (after env is loaded) ──────────────────────────────────────────
from services.resume_parser import (
    extract_text_from_pdf,
    extract_text_from_docx,
    parse_resume_with_gemini,
)
from utils.cv_pii import detect_pii, extract_contact_pii, redact_pii

SEP = "─" * 68
WIDE = "=" * 68


# ── helpers ────────────────────────────────────────────────────────────────

def _flag(val) -> str:
    """Return a warning flag if val is missing/empty."""
    if val is None:
        return " ⚠ NULL"
    if isinstance(val, list) and not val:
        return " ⚠ EMPTY LIST"
    if isinstance(val, str) and not val.strip():
        return " ⚠ EMPTY STRING"
    return ""


def _conf_bar(score: float) -> str:
    filled = round(score * 10)
    bar = "█" * filled + "░" * (10 - filled)
    return f"[{bar}] {score:.2f}"


def _print_work_experience(entries: list) -> None:
    if not entries:
        print("    ⚠  No work experience extracted")
        return
    for i, e in enumerate(entries, 1):
        company = e.get("company") or "?"
        role = e.get("role") or "?"
        start = e.get("startYear") or "⚠ missing"
        end = e.get("endYear") or "⚠ missing"
        city = e.get("city") or ""
        country = e.get("country") or ""
        location = ", ".join(filter(None, [city, country])) or "—"
        bullets = e.get("description") or []

        date_warn = " ⚠" if "missing" in str(start) or "missing" in str(end) else ""
        print(f"\n    [{i}] {role} @ {company}")
        print(f"        {start} → {end}{date_warn}  |  {location}")
        if bullets:
            for b in bullets:
                print(f"        • {b}")
        else:
            print("        ⚠  No description bullets")


def _print_education(entries: list) -> None:
    if not entries:
        print("    ⚠  No education extracted")
        return
    for i, e in enumerate(entries, 1):
        school = e.get("school") or "?"
        degree = e.get("degree") or "?"
        major = e.get("major") or "—"
        start = e.get("startYear") or "⚠ missing"
        end = e.get("endYear") or "⚠ missing"
        date_warn = " ⚠" if "missing" in str(start) or "missing" in str(end) else ""
        print(f"    [{i}] {degree} in {major} — {school}  ({start} → {end}){date_warn}")


def _print_achievements(achievements: list) -> None:
    if not achievements:
        print("    ⚠  No quantified achievements extracted")
        return
    with_metric = [a for a in achievements if a.get("has_metric")]
    without_metric = [a for a in achievements if not a.get("has_metric")]
    print(f"    Total: {len(achievements)}  |  with metric: {len(with_metric)}  |  soft: {len(without_metric)}\n")
    for i, a in enumerate(achievements, 1):
        text = a.get("text") or "?"
        has_m = "📊" if a.get("has_metric") else "💬"
        role = a.get("role") or "—"
        company = a.get("company") or "—"
        impact = a.get("impact") or "—"
        skills = ", ".join(a.get("skills_used") or []) or "—"
        tags = ", ".join(a.get("relevance_tags") or []) or "—"
        print(f"    [{i}] {has_m}  {text}")
        print(f"         Role: {role}  |  Company: {company}")
        print(f"         Impact: {impact}")
        print(f"         Skills: {skills}  |  Tags: {tags}")


def _print_skills(skills: list) -> None:
    if not skills:
        print("    ⚠  No skills extracted")
        return
    # Print in rows of 5
    for i in range(0, len(skills), 5):
        chunk = skills[i:i+5]
        print("    " + "  |  ".join(chunk))


async def _audit_file(path: str) -> bool:
    print(f"\n{WIDE}")
    print(f"  FILE: {path}")
    print(WIDE)

    # ── Load ──────────────────────────────────────────────────────────────
    if not os.path.exists(path):
        print(f"  ✗  File not found: {path}")
        return False

    ext = os.path.splitext(path)[1].lower()
    if ext not in (".pdf", ".docx"):
        print(f"  ✗  Unsupported file type: {ext} (use .pdf or .docx)")
        return False

    with open(path, "rb") as f:
        file_bytes = f.read()

    print(f"  Size: {len(file_bytes):,} bytes")

    # ── Step 1: Text extraction ──────────────────────────────────────────
    print(f"\n{SEP}")
    print("  STEP 1 — Text extraction")
    print(SEP)

    if ext == ".pdf":
        raw_text = extract_text_from_pdf(file_bytes)
    else:
        raw_text = extract_text_from_docx(file_bytes)

    print(f"  Extracted: {len(raw_text):,} chars")
    if len(raw_text) < 200:
        print("  ⚠  Very short — extraction may have failed")

    print("\n  Preview (first 400 chars):")
    for line in raw_text[:400].splitlines():
        print(f"    {line}")

    # ── Step 2: PII detection ────────────────────────────────────────────
    print(f"\n{SEP}")
    print("  STEP 2 — PII detection")
    print(SEP)

    pii = detect_pii(raw_text)
    contact = extract_contact_pii(raw_text)

    name = contact.get("resume_full_name") or ""
    email = contact.get("resume_email") or ""

    print(f"  Name  : {name!r}{_flag(name or None)}")
    print(f"  Email : {email!r}{_flag(email or None)}")
    print(f"  Phones: {[p[0] for p in pii.get('phones', [])][:3]}")
    print(f"  URLs  : {[u[0] for u in pii.get('urls', [])][:3]}")

    # ── Step 3: Redaction ────────────────────────────────────────────────
    print(f"\n{SEP}")
    print("  STEP 3 — PII redaction")
    print(SEP)

    redacted = redact_pii(raw_text, pii)
    print(f"  Redacted text: {len(redacted):,} chars")

    # Check emails removed
    emails_found = [e[0] for e in pii.get("emails", [])]
    for e in emails_found:
        if e in redacted:
            print(f"  ⚠  Email NOT fully redacted: {e!r}")
        else:
            print(f"  ✓  Email redacted: {e[:40]!r}")

    print("\n  First 300 chars after redaction:")
    for line in redacted[:300].splitlines():
        print(f"    {line}")

    # ── Step 4: Gemini parse ─────────────────────────────────────────────
    print(f"\n{SEP}")
    print("  STEP 4 — Gemini LLM parse (parse_resume_with_gemini)")
    print(SEP)
    print("  Calling Gemini... ", end="", flush=True)

    parsed, conf = await parse_resume_with_gemini(redacted)

    if not parsed:
        print("FAILED — empty response from Gemini")
        return False

    print("done.\n")

    # ── Step 5: Parsed output ────────────────────────────────────────────
    print(f"{SEP}")
    print("  STEP 5 — Parsed output")
    print(SEP)

    # Scalar fields
    current_role = parsed.get("current_role")
    lang = parsed.get("working_language_pref")
    location = parsed.get("candidate_location")

    print(f"\n  current_role         : {current_role!r}{_flag(current_role)}")
    print(f"  working_language_pref: {lang!r}{_flag(lang)}")
    print(f"  candidate_location   : {location!r}{_flag(location)}")

    # Confidence scores
    print(f"\n  Confidence scores:")
    for field, score in sorted(conf.items()):
        bar = _conf_bar(score)
        warn = "  ⚠" if score < 0.5 else ""
        print(f"    {field:<30} {bar}{warn}")

    # Work experience
    print(f"\n  Work Experience ({len(parsed.get('resume_work_experience') or [])} entries):")
    _print_work_experience(parsed.get("resume_work_experience") or [])

    # Education
    print(f"\n  Education ({len(parsed.get('resume_education') or [])} entries):")
    _print_education(parsed.get("resume_education") or [])

    # Skills
    skills = parsed.get("resume_skills") or []
    print(f"\n  Skills ({len(skills)} total):{_flag(skills or None)}")
    _print_skills(skills)

    # Certifications
    certs = parsed.get("certifications") or []
    print(f"\n  Certifications ({len(certs)}):")
    if certs:
        for c in certs:
            print(f"    • {c}")
    else:
        print("    (none)")

    # Achievements
    print(f"\n  Quantified Achievements:")
    _print_achievements(parsed.get("quantified_achievements") or [])

    # ── Quality summary ──────────────────────────────────────────────────
    print(f"\n{SEP}")
    print("  QUALITY SUMMARY")
    print(SEP)

    issues = []
    work_exp = parsed.get("resume_work_experience") or []
    education = parsed.get("resume_education") or []

    if not current_role:
        issues.append("current_role is null")
    if not location:
        # candidate_location is often null because the header address is PII-redacted
        # before Gemini sees it — not a parsing failure, just note it
        print("  ℹ  candidate_location is null (location in header is redacted as PII — expected)")
    if not work_exp:
        issues.append("No work experience entries")
    else:
        missing_dates = [
            f"{e.get('company', '?')}" for e in work_exp
            if not e.get("startYear") or not e.get("endYear")
        ]
        if missing_dates:
            issues.append(f"Missing dates in work experience: {', '.join(missing_dates)}")
        empty_bullets = [
            f"{e.get('company', '?')}" for e in work_exp
            if not e.get("description")
        ]
        if empty_bullets:
            issues.append(f"No description bullets for: {', '.join(empty_bullets)}")
    if not education:
        issues.append("No education entries")
    else:
        missing_edu_dates = [
            f"{e.get('school', '?')}" for e in education
            if not e.get("startYear") or not e.get("endYear")
        ]
        if missing_edu_dates:
            issues.append(f"Missing dates in education: {', '.join(missing_edu_dates)}")
    if not skills:
        issues.append("No skills extracted")
    if not (parsed.get("quantified_achievements") or []):
        issues.append("No quantified achievements")
    if not name:
        issues.append("Name not detected")
    if not email:
        issues.append("Email not detected")

    if issues:
        print(f"\n  ⚠  {len(issues)} issue(s) found:")
        for issue in issues:
            print(f"     • {issue}")
    else:
        print("\n  ✓  No quality issues found")

    return len(issues) == 0


async def main() -> None:
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)

    paths = sys.argv[1:]
    results: dict[str, bool] = {}

    for path in paths:
        ok = await _audit_file(path)
        results[path] = ok

    print(f"\n{WIDE}")
    print("  FINAL RESULTS")
    print(WIDE)
    for path, passed in results.items():
        tag = "✓" if passed else "⚠"
        print(f"  {tag}  {os.path.basename(path)}")

    total = len(results)
    clean = sum(results.values())
    print(f"\n  {clean}/{total} files had no quality issues")
    sys.exit(0 if clean == total else 1)


if __name__ == "__main__":
    asyncio.run(main())
