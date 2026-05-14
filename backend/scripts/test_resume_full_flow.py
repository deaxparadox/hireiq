#!/usr/bin/env python3
"""
Full-flow resume parsing test — mirrors exactly what the backend does on POST /user/upload-resume.

Tests every step:
  1. PDF extraction (fitz)
  2. PII detection (spaCy + regex)
  3. PII redaction
  4. Name extraction (heuristic → spaCy fallback)
  5. Output validation (what the API response would contain)

Does NOT call Gemini or Supabase. Pure local pipeline only.

Usage:
  python scripts/test_resume_full_flow.py
  python scripts/test_resume_full_flow.py /path/to/resume.pdf
"""

import sys
import os
import re

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

RESUMES = {
    "Ritesh Sharma (Energy / Operations)": "/home/lap-68/Downloads/Ritesh Sharma resume.pdf",
    "Jay Panchal (Python Developer)":       "/home/lap-68/Downloads/JAY_RESUME_2025.pdf",
}

PASS = "✅"
FAIL = "❌"
INFO = "ℹ️ "
WARN = "⚠️ "
SEP  = "─" * 64


def ok(label, cond, detail=""):
    tag = PASS if cond else FAIL
    print(f"  {tag}  {label}")
    if detail:
        prefix = "     " if cond else "     "
        print(f"       {detail}")
    return cond


def header(title):
    print(f"\n{'=' * 64}")
    print(f"  {title}")
    print(f"{'=' * 64}")


def section(title):
    print(f"\n  {SEP}")
    print(f"  {title}")
    print(f"  {SEP}")


def run(name, path):
    header(f"RESUME: {name}")

    # ── Load file ──────────────────────────────────────────────────────
    if not os.path.exists(path):
        print(f"  {WARN}  File not found: {path}")
        return False

    with open(path, "rb") as f:
        pdf_bytes = f.read()

    print(f"\n  File : {path}")
    print(f"  Size : {len(pdf_bytes):,} bytes\n")

    all_pass = True

    # ── STEP 1: PDF extraction ─────────────────────────────────────────
    section("STEP 1 — PDF text extraction (fitz / PyMuPDF)")
    from services.resume_parser import extract_text_from_pdf
    import inspect
    src = inspect.getsource(extract_text_from_pdf)
    all_pass &= ok("Uses fitz, not PyPDF2", "fitz" in src and "PyPDF2" not in src)

    raw_text = extract_text_from_pdf(pdf_bytes)
    all_pass &= ok("Text extracted (non-empty)", len(raw_text) > 200,
                   f"Length: {len(raw_text):,} chars")

    # Check for garbled text (single chars separated by spaces)
    garbled = bool(re.search(r"(?<![A-Z])[a-z] [a-z] [a-z] [a-z]", raw_text[:1000]))
    all_pass &= ok("No garbled char-spacing in first 1000 chars", not garbled)

    print(f"\n  Preview (first 300 chars):")
    for line in raw_text[:300].splitlines():
        print(f"    {line}")

    # ── STEP 2: PII detection ──────────────────────────────────────────
    section("STEP 2 — PII detection")
    from utils.cv_pii import detect_pii, extract_contact_pii, extract_name_from_header

    pii = detect_pii(raw_text)
    contact = extract_contact_pii(raw_text)

    spacy_names   = [n[0] for n in pii.get("names", [])]
    emails        = [e[0] for e in pii.get("emails", [])]
    phones        = [p[0] for p in pii.get("phones", [])]
    urls          = [u[0] for u in pii.get("urls", [])]

    heuristic_name = extract_name_from_header(raw_text)
    final_name     = contact.get("resume_full_name") or ""
    final_email    = contact.get("resume_email") or ""

    print(f"\n  spaCy PERSON entities : {spacy_names[:5]}")
    print(f"  Heuristic name        : {heuristic_name!r}")
    print(f"  Final name (used)     : {final_name!r}")
    print(f"  Email                 : {final_email!r}")
    print(f"  Phones detected       : {phones[:3]}")
    print(f"  URLs detected         : {urls[:3]}")

    all_pass &= ok("Name extracted", bool(final_name), f"Got: {final_name!r}")
    all_pass &= ok("Heuristic used (not spaCy false positive)",
                   heuristic_name == final_name,
                   f"Heuristic={heuristic_name!r}, Final={final_name!r}")
    all_pass &= ok("No newline in name", "\n" not in final_name)
    all_pass &= ok("City not merged into name",
                   not any(c in final_name for c in ["Utrecht", "Amsterdam", "Netherlands", "Delhi", "India"]),
                   f"Name: {final_name!r}")
    all_pass &= ok("Email extracted", bool(final_email), f"Got: {final_email!r}")

    # ── STEP 3: PII redaction ──────────────────────────────────────────
    section("STEP 3 — PII redaction")
    from utils.cv_pii import redact_pii

    redacted = redact_pii(raw_text, pii)
    all_pass &= ok("Redacted text non-empty", len(redacted) > 100)

    # Email gone
    for e in emails:
        all_pass &= ok(f"Email redacted: {e[:30]}", e not in redacted)

    # Phone gone
    for p in phones:
        clean_phone = p.strip()
        if len(re.sub(r"\D", "", clean_phone)) >= 8:
            all_pass &= ok(f"Phone redacted: {clean_phone[:20]}", clean_phone not in redacted)

    # Date ranges preserved
    raw_dates = re.findall(r"\b(?:19|20)\d{2}\s*[-–]\s*(?:19|20)\d{2}\b", raw_text)
    red_dates = re.findall(r"\b(?:19|20)\d{2}\s*[-–]\s*(?:19|20)\d{2}\b", redacted)
    if raw_dates:
        lost = set(raw_dates) - set(red_dates)
        all_pass &= ok(f"Date ranges preserved ({len(red_dates)}/{len(raw_dates)})",
                       not lost, f"Lost: {lost}" if lost else "")
        print(f"\n  Raw dates   : {raw_dates}")
        print(f"  After redact: {red_dates}")
    else:
        print(f"  {INFO} No YYYY-YYYY date ranges in this CV")

    # [PHONE] not substituting a year
    phone_near_year = re.search(
        r"(?:19|20)\d{2}[^\n]{0,30}\[PHONE\]|\[PHONE\][^\n]{0,30}(?:19|20)\d{2}",
        redacted[:3000]
    )
    all_pass &= ok("[PHONE] not substituting a year in first 3000 chars",
                   not phone_near_year,
                   f"Context: {phone_near_year.group(0)!r}" if phone_near_year else "")

    # ── STEP 4: Parsed dict preview (what Gemini would receive) ────────
    section("STEP 4 — What Gemini receives (redacted text preview)")
    print(f"\n  First 500 chars of redacted text:")
    for line in redacted[:500].splitlines():
        print(f"    {line}")

    # ── STEP 5: API response shape ─────────────────────────────────────
    section("STEP 5 — API response (parsed_profile shape)")
    parsed_profile_preview = {
        "resume_full_name": final_name or None,
        "resume_email": final_email or None,
        "current_role":         "(from Gemini — skipped in local test)",
        "resume_education":     "(from Gemini — skipped in local test)",
        "resume_work_experience": "(from Gemini — skipped in local test)",
        "resume_skills":        "(from Gemini — skipped in local test)",
        "candidate_location":   "(from Gemini — skipped in local test)",
        "working_language_pref":"(from Gemini — skipped in local test)",
    }

    print()
    for k, v in parsed_profile_preview.items():
        print(f"  {k:<28} {v!r}")

    all_pass &= ok("resume_full_name populated", bool(parsed_profile_preview["resume_full_name"]))
    all_pass &= ok("resume_email populated", bool(parsed_profile_preview["resume_email"]))

    # ── Summary ────────────────────────────────────────────────────────
    print(f"\n  {'─' * 62}")
    status = f"{PASS} ALL PASS" if all_pass else f"{FAIL} SOME FAILED"
    print(f"  {status} — {name}")
    return all_pass


def main():
    targets = {}
    if len(sys.argv) > 1:
        path = sys.argv[1]
        targets[os.path.basename(path)] = path
    else:
        targets = RESUMES

    print(f"\n{'#' * 64}")
    print(f"  RESUME FULL-FLOW TEST (local pipeline, no Gemini/Supabase)")
    print(f"  Testing {len(targets)} resume(s)")
    print(f"{'#' * 64}")

    results = {}
    for name, path in targets.items():
        results[name] = run(name, path)

    print(f"\n{'=' * 64}")
    print("  FINAL RESULTS")
    print(f"{'=' * 64}")
    for name, passed in results.items():
        tag = PASS if passed else FAIL
        print(f"  {tag}  {name}")

    total = len(results)
    passed = sum(results.values())
    print(f"\n  {passed}/{total} resumes passed all checks")
    sys.exit(0 if passed == total else 1)


if __name__ == "__main__":
    main()
