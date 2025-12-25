# backend/tests/invariants/test_company_size_contract.py
"""
Invariant tests for company size field contract.

The `size` field in CompanyInfo MUST be a string category, never an integer.
This prevents Pydantic validation errors in ChatResponse.
"""

import pytest
from utils.company_size import employee_count_to_size_category


class TestCompanySizeContract:
    """Invariant: company.size must be Optional[str], never int."""

    def test_size_converter_returns_string_for_int_input(self):
        """employee_count_to_size_category must return string, not int."""
        result = employee_count_to_size_category(100)
        assert result is None or isinstance(result, str), (
            f"size must be str or None, got {type(result).__name__}"
        )

    def test_size_converter_returns_none_for_none_input(self):
        """None input should return None output."""
        result = employee_count_to_size_category(None)
        assert result is None

    def test_size_converter_rejects_non_int(self):
        """Non-int input should return None (not crash or return int)."""
        result = employee_count_to_size_category("not an int")  # type: ignore
        assert result is None

    @pytest.mark.parametrize("employee_count,expected_category", [
        (1, "Startup"),
        (10, "Startup"),
        (11, "Scaleup"),
        (50, "Scaleup"),
        (51, "Mid-sized"),
        (200, "Mid-sized"),
        (201, "Large"),
        (1000, "Large"),
        (1001, "Enterprise"),
        (10000, "Enterprise"),
    ])
    def test_size_category_boundaries(self, employee_count: int, expected_category: str):
        """Verify size category boundaries are correct."""
        result = employee_count_to_size_category(employee_count)
        assert result == expected_category, (
            f"employee_count={employee_count} should be '{expected_category}', got '{result}'"
        )

    def test_size_never_equals_employee_count(self):
        """size must never be the raw employee_count number."""
        # This is the exact bug we're preventing
        employee_count = 317
        result = employee_count_to_size_category(employee_count)

        # Must be a category string, not the number
        assert result != employee_count
        assert result != str(employee_count)
        assert result in ("Startup", "Scaleup", "Mid-sized", "Large", "Enterprise")
