# backend/tests/unit/test_cv_pii_date_preservation.py
"""Tests for date range preservation during PII redaction (SPEC-027, SPEC-029)."""

from utils.cv_pii import _sweep_emails_phones, detect_pii, extract_contact_pii, redact_pii


class TestDatePreservation:
    """Date ranges must survive PII redaction; real phone numbers must still be redacted."""

    def test_year_range_hyphen_survives_sweep(self):
        assert _sweep_emails_phones("2018-2022") == "2018-2022"

    def test_year_range_space_hyphen_survives_sweep(self):
        assert _sweep_emails_phones("2018 - 2022") == "2018 - 2022"

    def test_year_range_em_dash_survives_sweep(self):
        assert _sweep_emails_phones("2015 – 2019") == "2015 – 2019"

    def test_single_year_survives_sweep(self):
        assert _sweep_emails_phones("2024") == "2024"

    def test_real_intl_phone_still_redacted(self):
        assert "[PHONE]" in _sweep_emails_phones("+31 6 12345678")

    def test_real_nl_phone_still_redacted(self):
        assert "[PHONE]" in _sweep_emails_phones("020-555-1234")

    def test_mobile_phone_still_redacted(self):
        assert "[PHONE]" in _sweep_emails_phones("06-12345678")

    def test_experience_entry_dates_survive_full_redact(self):
        text = "Senior Engineer at Acme, 2018-2022\nLed a team of engineers."
        pii = detect_pii(text)
        out = redact_pii(text, pii)
        assert "2018-2022" in out
        assert out.count("[PHONE]") == 0

    def test_cv_with_phone_and_date_ranges(self):
        text = (
            "Ritesh Sharma\n"
            "Phone: +31 6 12345678\n"
            "Director of Operations, 2019-2024\n"
            "Supply Chain Lead, 2015-2019\n"
        )
        pii = detect_pii(text)
        out = redact_pii(text, pii)
        assert "2019-2024" in out
        assert "2015-2019" in out
        assert "+31 6 12345678" not in out
        assert "[PHONE]" in out


class TestNameExtraction:
    """Name must not include city from an adjacent line (SPEC-029)."""

    def test_name_does_not_include_newline_city(self):
        text = "Ritesh Sharma\nUtrecht, Netherlands\nritesh@example.com"
        result = extract_contact_pii(text)
        name = result.get("resume_full_name") or ""
        assert "\n" not in name
        assert "Utrecht" not in name

    def test_clean_name_is_unchanged(self):
        text = "Jane Smith\njane@example.com\nSoftware Engineer"
        result = extract_contact_pii(text)
        name = result.get("resume_full_name") or ""
        assert "\n" not in name


class TestNameHeuristic:
    """extract_name_from_header must handle all-caps, false positives, edge cases."""

    def test_allcaps_name_extracted_and_titlecased(self):
        from utils.cv_pii import extract_name_from_header
        text = "RITESH SHARMA\nUtrecht, Netherlands\nrrsn@gmail.com"
        assert extract_name_from_header(text) == "Ritesh Sharma"

    def test_mixed_case_name_extracted(self):
        from utils.cv_pii import extract_name_from_header
        text = "Jay Panchal\nNew Delhi, India\njay@example.com"
        assert extract_name_from_header(text) == "Jay Panchal"

    def test_three_word_name(self):
        from utils.cv_pii import extract_name_from_header
        text = "Maria Van Berg\nAmsterdam\nmaria@example.com"
        assert extract_name_from_header(text) == "Maria Van Berg"

    def test_job_title_line_skipped(self):
        from utils.cv_pii import extract_name_from_header
        # "Senior Engineer" must not be returned — "Senior" is in blocklist
        text = "Senior Engineer\nRitesh Sharma\nUtrecht"
        assert extract_name_from_header(text) == "Ritesh Sharma"

    def test_section_word_line_skipped(self):
        from utils.cv_pii import extract_name_from_header
        text = "Summary Profile\nJane Smith\nAmsterdam"
        assert extract_name_from_header(text) == "Jane Smith"

    def test_jargon_after_name_not_returned(self):
        from utils.cv_pii import extract_name_from_header
        # Hoshin Kanri appears AFTER the real name — should return real name
        text = "RITESH SHARMA\nHostin Kanri used here\nSome other text"
        assert extract_name_from_header(text) == "Ritesh Sharma"

    def test_no_name_returns_none(self):
        from utils.cv_pii import extract_name_from_header
        text = "Summary of Qualifications\nExperienced Senior Director\n15+ years"
        assert extract_name_from_header(text) is None

    def test_extract_contact_pii_uses_heuristic_not_spacy(self):
        """extract_contact_pii must return heuristic name, not spaCy false positive."""
        text = "RITESH SHARMA\nUtrecht\nrrsn@gmail.com\nHostin Kanri methodology"
        result = extract_contact_pii(text)
        assert result["resume_full_name"] == "Ritesh Sharma"
        assert "Kanri" not in (result["resume_full_name"] or "")

    def test_extract_contact_pii_email_still_extracted(self):
        """Email extraction must still work alongside heuristic name."""
        text = "RITESH SHARMA\nrrsn@gmail.com\nDirector of Operations"
        result = extract_contact_pii(text)
        assert result["resume_full_name"] == "Ritesh Sharma"
        assert result["resume_email"] == "rrsn@gmail.com"

    def test_single_word_not_returned(self):
        from utils.cv_pii import extract_name_from_header
        # Single word lines (< 2 words) must not match
        text = "RITESH\nSHARMA\nUtrecht"
        # Each line has only 1 word — heuristic should return None
        assert extract_name_from_header(text) is None

    def test_pipe_separated_layout(self):
        from utils.cv_pii import extract_name_from_header
        # Two-column PDF layout: "Firstname | Lastname"
        text = "John | Doe\nAmsterdam | Netherlands"
        result = extract_name_from_header(text)
        assert result == "John Doe"
