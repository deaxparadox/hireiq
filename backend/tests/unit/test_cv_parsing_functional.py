# backend/tests/unit/test_cv_parsing_functional.py
"""
Functional tests for all CV parsing fixes (SPEC-026 to SPEC-030).
Tests the actual integration of changes through the real code paths,
not mocks. Verifies the complete flow end-to-end where possible.
"""

import io
import pytest


# ─────────────────────────────────────────────
# SPEC-026: PyMuPDF (fitz) extraction
# ─────────────────────────────────────────────

class TestPyMuPDFExtraction:
    """Verify fitz is importable and extract_text_from_pdf works."""

    def test_fitz_importable(self):
        import fitz
        assert hasattr(fitz, "open"), "fitz.open must exist"

    def test_extract_text_from_pdf_uses_fitz(self):
        """extract_text_from_pdf must not import PyPDF2."""
        import inspect
        from services.resume_parser import extract_text_from_pdf
        source = inspect.getsource(extract_text_from_pdf)
        assert "fitz" in source, "extract_text_from_pdf must use fitz"
        assert "PyPDF2" not in source, "PyPDF2 must be removed"

    def test_extract_text_from_pdf_with_real_pdf(self):
        """Create a minimal valid PDF and verify fitz extracts text from it."""
        import fitz
        # Create a minimal in-memory PDF with one page of text
        doc = fitz.open()
        page = doc.new_page()
        page.insert_text((50, 50), "Ritesh Sharma\nDirector of Operations\nUtrecht, Netherlands")
        pdf_bytes = doc.tobytes()
        doc.close()

        from services.resume_parser import extract_text_from_pdf
        text = extract_text_from_pdf(pdf_bytes)
        assert "Ritesh Sharma" in text
        assert "Director of Operations" in text
        assert "Utrecht" in text

    def test_extract_text_from_pdf_multipage(self):
        """Multi-page PDFs are concatenated with double newline."""
        import fitz
        doc = fitz.open()
        p1 = doc.new_page()
        p1.insert_text((50, 50), "Page One Content")
        p2 = doc.new_page()
        p2.insert_text((50, 50), "Page Two Content")
        pdf_bytes = doc.tobytes()
        doc.close()

        from services.resume_parser import extract_text_from_pdf
        text = extract_text_from_pdf(pdf_bytes)
        assert "Page One Content" in text
        assert "Page Two Content" in text

    def test_extract_text_from_pdf_empty_page_skipped(self):
        """Pages with no text are skipped (no blank entries in output)."""
        import fitz
        doc = fitz.open()
        doc.new_page()  # empty page
        p2 = doc.new_page()
        p2.insert_text((50, 50), "Real Content Here")
        pdf_bytes = doc.tobytes()
        doc.close()

        from services.resume_parser import extract_text_from_pdf
        text = extract_text_from_pdf(pdf_bytes)
        assert "Real Content Here" in text
        # Should not start with just whitespace/newlines from empty page
        assert text.strip() == text


# ─────────────────────────────────────────────
# SPEC-027: Phone regex date preservation
# ─────────────────────────────────────────────

class TestPhoneRegexDatePreservation:
    """Verify phone regex does not eat date ranges."""

    def test_regex_does_not_match_year_range_at_start(self):
        """_PHONE_RE must not match "2018-2022" starting at position 0."""
        from utils.cv_pii import _PHONE_RE
        matches = [m.group(0) for m in _PHONE_RE.finditer("2018-2022")]
        # Any remaining match must have < 8 digits (would be filtered)
        for m in matches:
            import re
            assert len(re.sub(r"\D", "", m)) < 8, f"Regex matched date-like string: {m!r}"

    def test_regex_does_not_match_mid_year(self):
        """_PHONE_RE must not match "018" inside "2018-2022" via mid-position."""
        from utils.cv_pii import _PHONE_RE
        import re
        text = "Experience 2018-2022"
        for m in _PHONE_RE.finditer(text):
            assert len(re.sub(r"\D", "", m.group(0))) < 8, \
                f"Regex matched inside year range: {m.group(0)!r}"

    def test_real_phone_still_matched(self):
        """Real phone numbers must still be matched."""
        from utils.cv_pii import _PHONE_RE
        import re
        phones = ["+31612345678", "0205551234", "06-12345678"]
        for p in phones:
            matches = [m for m in _PHONE_RE.finditer(p)
                       if len(re.sub(r"\D", "", m.group(0))) >= 8]
            assert matches, f"Real phone not matched: {p!r}"

    def test_redact_pii_preserves_experience_dates_in_full_cv_text(self):
        """Full redact_pii() pipeline preserves date ranges in work experience."""
        from utils.cv_pii import detect_pii, redact_pii
        cv = (
            "Senior Operations Manager\n"
            "Energy Corp | 2019-2024\n"
            "Supply Chain Lead | 2015 - 2019\n"
            "Managed cross-functional teams across 3 countries.\n"
        )
        pii = detect_pii(cv)
        out = redact_pii(cv, pii)
        assert "2019-2024" in out, f"Date range eaten. Output: {out!r}"
        assert "2015 - 2019" in out, f"Date range eaten. Output: {out!r}"

    def test_phone_and_dates_coexist(self):
        """Both phone redaction and date preservation must work in the same text."""
        from utils.cv_pii import detect_pii, redact_pii
        cv = (
            "Ritesh Sharma  |  +31 6 12345678  |  ritesh@example.com\n"
            "Director of Operations, 2019-2024\n"
            "Supply Chain Manager, 2015-2019\n"
        )
        pii = detect_pii(cv)
        out = redact_pii(cv, pii)
        assert "2019-2024" in out, f"Date eaten. Output: {out!r}"
        assert "2015-2019" in out, f"Date eaten. Output: {out!r}"
        assert "+31 6 12345678" not in out, "Phone not redacted"
        assert "ritesh@example.com" not in out, "Email not redacted"
        assert "[PHONE]" in out
        assert "[EMAIL]" in out

    def test_detect_pii_digit_threshold_is_8(self):
        """detect_pii phone span filter uses < 8 digit threshold."""
        from utils.cv_pii import detect_pii
        # "2018-2022" = 8 digits stripped → must NOT be in phones list
        result = detect_pii("Experience: 2018-2022")
        phone_surfaces = [p[0] for p in result["phones"]]
        assert not any("2018" in p for p in phone_surfaces), \
            f"Year detected as phone: {phone_surfaces}"


# ─────────────────────────────────────────────
# SPEC-029: Name newline / city stripping
# ─────────────────────────────────────────────

class TestNameNewlineCity:
    """Verify name extraction does not include city from adjacent line."""

    def test_extract_contact_pii_no_newline_in_name(self):
        from utils.cv_pii import extract_contact_pii
        # Simulate garbled PDF where name and city are on adjacent lines
        text = "Ritesh Sharma\nUtrecht, Netherlands\nritesh@example.com\nDirector of Operations"
        result = extract_contact_pii(text)
        name = result.get("resume_full_name") or ""
        assert "\n" not in name, f"Newline in name: {name!r}"
        assert "Utrecht" not in name, f"City in name: {name!r}"

    def test_extract_contact_pii_clean_name_unchanged(self):
        from utils.cv_pii import extract_contact_pii
        text = "Jane Smith\njane@example.com\nSoftware Engineer Amsterdam"
        result = extract_contact_pii(text)
        name = result.get("resume_full_name") or ""
        assert "\n" not in name

    def test_resolve_full_name_strips_newline(self):
        """_resolve_full_name must not return a name containing a newline."""
        from services.engage.tailored_resume_service import TailoredResumeService
        svc = TailoredResumeService()
        profile = {"resume_full_name": "Sharma\nUtrecht"}
        result = svc._resolve_full_name(profile)
        assert "\n" not in result, f"Newline in resolved name: {result!r}"

    def test_resolve_full_name_clean_name_unchanged(self):
        from services.engage.tailored_resume_service import TailoredResumeService
        svc = TailoredResumeService()
        profile = {"resume_full_name": "Ritesh Sharma"}
        result = svc._resolve_full_name(profile)
        assert result == "Ritesh Sharma"

    def test_resolve_full_name_none_returns_candidate(self):
        from services.engage.tailored_resume_service import TailoredResumeService
        svc = TailoredResumeService()
        profile = {"resume_full_name": None}
        result = svc._resolve_full_name(profile)
        # Should fall through to raw_cv_text scan or return "Candidate"
        assert isinstance(result, str)
        assert "\n" not in result


# ─────────────────────────────────────────────
# SPEC-028: Experience chronological sort
# ─────────────────────────────────────────────

class TestExperienceChronologicalSort:
    """Verify experience sorting: relevance primary, recency tiebreaker."""

    def _svc(self):
        from services.engage.tailored_resume_service import TailoredResumeService
        return TailoredResumeService()

    def _profile(self, experiences):
        return {"resume_work_experience": experiences}

    def _job(self, title="Operations Manager", requirements="operations management"):
        return {"title": title, "description": requirements, "requirements": requirements}

    def test_sort_year_present(self):
        svc = self._svc()
        assert svc._sort_year({"endYear": "Present"}) == 9999
        assert svc._sort_year({"endYear": "Current"}) == 9999
        assert svc._sort_year({"endYear": ""}) == 9999
        assert svc._sort_year({"endYear": None}) == 9999

    def test_sort_year_integer(self):
        svc = self._svc()
        assert svc._sort_year({"endYear": "2024"}) == 2024
        assert svc._sort_year({"endYear": "2015"}) == 2015

    def test_sort_year_invalid_returns_zero(self):
        svc = self._svc()
        assert svc._sort_year({"endYear": "invalid"}) == 0
        assert svc._sort_year({"endYear": "[PHONE]"}) == 0

    def test_same_relevance_recent_wins(self):
        """Two roles with identical text → same score → more recent wins."""
        svc = self._svc()
        profile = self._profile([
            {"company": "Old Co", "role": "Operations Manager", "endYear": "2015",
             "description": ["operations management work"]},
            {"company": "New Co", "role": "Operations Manager", "endYear": "2024",
             "description": ["operations management work"]},
        ])
        ranked = svc._rank_experience(profile, self._job())
        assert ranked[0]["company"] == "New Co", \
            f"Expected New Co first, got {ranked[0]['company']}"

    def test_present_role_tiebreaks_above_dated(self):
        svc = self._svc()
        profile = self._profile([
            {"company": "Dated Co", "role": "Operations Manager", "endYear": "2020",
             "description": ["operations management"]},
            {"company": "Current Co", "role": "Operations Manager", "endYear": "Present",
             "description": ["operations management"]},
        ])
        ranked = svc._rank_experience(profile, self._job())
        assert ranked[0]["company"] == "Current Co"

    def test_highly_relevant_old_beats_irrelevant_current(self):
        """High relevance must still win over a current but irrelevant role."""
        svc = self._svc()
        profile = self._profile([
            {"company": "Old Ops Co", "role": "Operations Manager Director",
             "endYear": "2015",
             "description": ["operations management director strategy logistics"]},
            {"company": "Current Design Co", "role": "Graphic Designer",
             "endYear": "Present",
             "description": ["creative visual design artwork branding"]},
        ])
        job = self._job(
            title="Operations Manager Director",
            requirements="operations management director strategy logistics"
        )
        ranked = svc._rank_experience(profile, job)
        assert ranked[0]["company"] == "Old Ops Co", \
            f"Highly relevant old role should beat irrelevant current: got {ranked[0]['company']}"

    def test_missing_endyear_treated_as_current(self):
        """None/empty endYear is treated as 'Present' (9999) — consistent with
        the existing is_current 1.5x boost logic in _rank_experience."""
        svc = self._svc()
        profile = self._profile([
            {"company": "No Date", "role": "Operations Manager", "endYear": None,
             "description": ["operations management work"]},
            {"company": "Dated Co", "role": "Operations Manager", "endYear": "2018",
             "description": ["operations management work"]},
        ])
        ranked = svc._rank_experience(profile, self._job())
        # None endYear = current (9999) → sorts first when relevance is equal
        assert ranked[0]["company"] == "No Date"

    def test_phone_as_endyear_sorts_last(self):
        """If phone regex ate a date and endYear = "[PHONE]", it sorts to bottom."""
        svc = self._svc()
        profile = self._profile([
            {"company": "Garbled Co", "role": "Operations Manager",
             "endYear": "[PHONE]",
             "description": ["operations management work"]},
            {"company": "Clean Co", "role": "Operations Manager",
             "endYear": "2022",
             "description": ["operations management work"]},
        ])
        ranked = svc._rank_experience(profile, self._job())
        assert ranked[0]["company"] == "Clean Co"


# ─────────────────────────────────────────────
# SPEC-030: candidate_location flows through backend
# ─────────────────────────────────────────────

class TestLocationFlowBackend:
    """Verify candidate_location appears in Gemini prompt and parsed dict."""

    def test_gemini_prompt_contains_candidate_location_key(self):
        """The Gemini prompt must ask for candidate_location."""
        import inspect
        from services import resume_parser
        source = inspect.getsource(resume_parser)
        assert "candidate_location" in source, \
            "candidate_location must appear in resume_parser.py (prompt + parsed dict)"

    def test_parsed_dict_includes_candidate_location(self):
        """parse_resume_with_gemini must include candidate_location in parsed dict."""
        import inspect
        from services.resume_parser import parse_resume_with_gemini
        source = inspect.getsource(parse_resume_with_gemini)
        assert "candidate_location" in source, \
            "candidate_location must be in the parsed dict inside parse_resume_with_gemini"

    def test_resume_routes_includes_candidate_location(self):
        """upload_resume endpoint must include candidate_location in parsed_profile."""
        import inspect
        from routes import resume_routes
        source = inspect.getsource(resume_routes)
        assert "candidate_location" in source, \
            "candidate_location must appear in resume_routes.py parsed_profile"

    def test_clean_year_rejects_phone_placeholder(self):
        """_clean_year must return None for [PHONE] placeholders."""
        from services.resume_parser import _clean_year
        assert _clean_year("[PHONE]") is None
        assert _clean_year("2024") == "2024"
        assert _clean_year("Present") == "Present"
        assert _clean_year(None) is None
        assert _clean_year("") is None
