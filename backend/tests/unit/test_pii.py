"""Tests for PII field safety — P-120."""


def test_raw_cv_text_in_llm_safe_fields():
    """raw_cv_text must be in LLM_SAFE_FIELDS so persona generator can use actual CV."""
    from utils.pii import LLM_SAFE_FIELDS
    assert "raw_cv_text" in LLM_SAFE_FIELDS, (
        "raw_cv_text must be in LLM_SAFE_FIELDS. "
        "PII is already stripped at upload time — it is safe to pass to LLMs."
    )
