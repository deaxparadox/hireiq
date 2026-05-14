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
