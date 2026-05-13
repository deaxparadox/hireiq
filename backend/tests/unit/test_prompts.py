"""Tests for voicebot prompt content improvements (P-132)."""
import re


def test_first_session_objective_contains_probing_questions():
    """FIRST_SESSION_OBJECTIVE must contain at least 2 probing question hints."""
    from agents.prompts import FIRST_SESSION_OBJECTIVE
    probing_keywords = ["refuse", "drains", "rule out", r"not.*take", "avoid"]
    matches = sum(1 for kw in probing_keywords if re.search(kw, FIRST_SESSION_OBJECTIVE, re.IGNORECASE))
    assert matches >= 2, f"Expected ≥2 probing question hints, found {matches}"


def test_cv_prefill_objective_contains_probing_questions():
    """CV_PREFILL_OBJECTIVE must contain at least 2 probing question hints."""
    from agents.prompts import CV_PREFILL_OBJECTIVE
    probing_keywords = ["refuse", "drains", "rule out", r"not.*take", "avoid"]
    matches = sum(1 for kw in probing_keywords if re.search(kw, CV_PREFILL_OBJECTIVE, re.IGNORECASE))
    assert matches >= 2, f"Expected ≥2 probing question hints, found {matches}"
