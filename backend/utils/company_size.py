# backend/utils/company_size.py
"""
Company size category utilities.

Converts numeric employee counts to human-readable size categories
aligned with ProfileModal expectations.
"""

from typing import Optional


def employee_count_to_size_category(employee_count: Optional[int]) -> Optional[str]:
    """
    Convert employee count to human-readable size category.

    Categories align with ProfileModal expectations:
    - Startup: 1-10 employees
    - Scaleup: 11-50 employees
    - Mid-sized: 51-200 employees
    - Large: 201-1000 employees
    - Enterprise: 1000+ employees

    Args:
        employee_count: Integer count or None

    Returns:
        Size category string or None if input is None
    """
    if employee_count is None:
        return None

    if not isinstance(employee_count, int):
        return None

    if employee_count <= 10:
        return "Startup"
    elif employee_count <= 50:
        return "Scaleup"
    elif employee_count <= 200:
        return "Mid-sized"
    elif employee_count <= 1000:
        return "Large"
    else:
        return "Enterprise"
