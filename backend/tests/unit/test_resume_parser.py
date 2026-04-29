"""Tests for resume_parser: PII placeholder rejection and description normalisation."""
import pytest

from services.resume_parser import _clean_year, _clean_description, _clean_work_experience, _clean_education


class TestCleanYear:
    """_clean_year must accept only 4-digit years and 'Present'/'Current'."""

    def test_valid_year_returned(self):
        assert _clean_year("2021") == "2021"

    def test_present_returned(self):
        assert _clean_year("Present") == "Present"

    def test_current_returned(self):
        assert _clean_year("Current") == "Current"

    def test_phone_placeholder_rejected(self):
        assert _clean_year("[PHONE]") is None

    def test_email_placeholder_rejected(self):
        assert _clean_year("[EMAIL]") is None

    def test_location_placeholder_rejected(self):
        assert _clean_year("[LOCATION]") is None

    def test_any_bracket_placeholder_rejected(self):
        assert _clean_year("[WHATEVER]") is None

    def test_empty_string_returns_none(self):
        assert _clean_year("") is None

    def test_none_returns_none(self):
        assert _clean_year(None) is None

    def test_random_text_rejected(self):
        assert _clean_year("September 2021") is None

    def test_year_before_1900_rejected(self):
        assert _clean_year("1899") is None

    def test_year_2000_accepted(self):
        assert _clean_year("2000") == "2000"


class TestCleanDescription:
    """_clean_description must normalise to a list of non-empty bullet strings."""

    def test_list_input_returned_as_list(self):
        result = _clean_description(["Built APIs", "Reduced latency by 40%"])
        assert result == ["Built APIs", "Reduced latency by 40%"]

    def test_list_strips_bullet_characters(self):
        result = _clean_description(["• Built APIs", "- Reduced costs", "• Led team"])
        assert all(not s.startswith(("•", "-")) for s in result)

    def test_empty_list_items_removed(self):
        result = _clean_description(["Built APIs", "", "  ", "Reduced latency"])
        assert "" not in result
        assert len(result) == 2

    def test_string_split_on_newlines(self):
        result = _clean_description("Built APIs\nReduced latency\nLed team")
        assert len(result) == 3

    def test_string_split_on_bullets(self):
        result = _clean_description("• Built APIs• Reduced latency")
        assert len(result) == 2

    def test_plain_string_returned_as_single_item_list(self):
        result = _clean_description("Single line description")
        assert result == ["Single line description"]

    def test_none_returns_empty_list(self):
        assert _clean_description(None) == []

    def test_empty_string_returns_empty_list(self):
        assert _clean_description("") == []


class TestCleanWorkExperience:
    """_clean_work_experience must strip PII placeholders and normalise descriptions."""

    def test_phone_in_start_year_becomes_none(self):
        result = _clean_work_experience([
            {"company": "Acme", "role": "Engineer", "startYear": "[PHONE]", "endYear": "Present", "description": []}
        ])
        assert result[0]["startYear"] is None

    def test_phone_in_end_year_becomes_none(self):
        result = _clean_work_experience([
            {"company": "Acme", "role": "Engineer", "startYear": "2019", "endYear": "[PHONE]", "description": []}
        ])
        assert result[0]["endYear"] is None

    def test_valid_years_preserved(self):
        result = _clean_work_experience([
            {"company": "Acme", "role": "Engineer", "startYear": "2018", "endYear": "2022", "description": []}
        ])
        assert result[0]["startYear"] == "2018"
        assert result[0]["endYear"] == "2022"

    def test_description_as_string_converted_to_list(self):
        result = _clean_work_experience([
            {"company": "Acme", "role": "Engineer", "startYear": "2020", "endYear": "Present",
             "description": "Built APIs and reduced latency"}
        ])
        assert isinstance(result[0]["description"], list)

    def test_description_list_preserved(self):
        bullets = ["Built APIs", "Reduced latency by 40%"]
        result = _clean_work_experience([
            {"company": "Acme", "role": "Engineer", "startYear": "2020", "endYear": "Present",
             "description": bullets}
        ])
        assert result[0]["description"] == bullets

    def test_non_dict_entries_skipped(self):
        result = _clean_work_experience(["not a dict", None, {"company": "Acme", "role": "Eng", "description": []}])
        assert len(result) == 1

    def test_non_list_input_returns_empty(self):
        assert _clean_work_experience(None) == []
        assert _clean_work_experience("bad") == []

    def test_extra_fields_preserved(self):
        result = _clean_work_experience([
            {"company": "Acme", "role": "Engineer", "city": "Amsterdam",
             "startYear": "2020", "endYear": "Present", "description": []}
        ])
        assert result[0]["city"] == "Amsterdam"


class TestCleanEducation:
    """_clean_education must strip PII placeholders from year fields."""

    def test_phone_in_start_year_becomes_none(self):
        result = _clean_education([
            {"school": "MIT", "degree": "BSc", "major": "CS", "startYear": "[PHONE]", "endYear": "2020"}
        ])
        assert result[0]["startYear"] is None

    def test_valid_education_years_preserved(self):
        result = _clean_education([
            {"school": "MIT", "degree": "BSc", "major": "CS", "startYear": "2016", "endYear": "2020"}
        ])
        assert result[0]["startYear"] == "2016"
        assert result[0]["endYear"] == "2020"

    def test_non_list_returns_empty(self):
        assert _clean_education(None) == []

    def test_extra_fields_preserved(self):
        result = _clean_education([
            {"school": "MIT", "degree": "BSc", "major": "CS", "startYear": "2016", "endYear": "2020",
             "gpa": "3.8"}
        ])
        assert result[0]["gpa"] == "3.8"
