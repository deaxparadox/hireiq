"""Unit tests for the cost/latency observability helpers in core.llm."""

import logging
from types import SimpleNamespace

import pytest

from core import llm as llm_module


def test_extract_usage_handles_dict_metadata():
    response = SimpleNamespace(usage_metadata={
        "input_tokens": 100,
        "output_tokens": 50,
        "total_tokens": 150,
    })
    assert llm_module._extract_usage(response) == {
        "input_tokens": 100,
        "output_tokens": 50,
        "total_tokens": 150,
    }


def test_extract_usage_handles_object_metadata():
    meta = SimpleNamespace(input_tokens=10, output_tokens=20, total_tokens=30)
    response = SimpleNamespace(usage_metadata=meta)
    assert llm_module._extract_usage(response) == {
        "input_tokens": 10,
        "output_tokens": 20,
        "total_tokens": 30,
    }


def test_extract_usage_returns_none_when_metadata_absent():
    assert llm_module._extract_usage(SimpleNamespace()) is None
    assert llm_module._extract_usage(SimpleNamespace(usage_metadata=None)) is None


def test_estimate_cost_uses_flash_pricing_by_default():
    # Unknown model → falls back to Flash pricing rather than $0.
    cost_unknown = llm_module._estimate_cost_usd("gemini-mystery-99", 1000, 1000)
    cost_flash = llm_module._estimate_cost_usd("gemini-2.5-flash", 1000, 1000)
    assert cost_unknown == pytest.approx(cost_flash)


def test_estimate_cost_pro_higher_than_flash():
    pro = llm_module._estimate_cost_usd("gemini-2.5-pro", 1000, 1000)
    flash = llm_module._estimate_cost_usd("gemini-2.5-flash", 1000, 1000)
    assert pro > flash


def test_log_llm_call_logs_token_counts(caplog):
    response = SimpleNamespace(usage_metadata={
        "input_tokens": 200, "output_tokens": 80, "total_tokens": 280,
    })
    caplog.set_level(logging.INFO, logger="core.llm")
    llm_module._log_llm_call(
        model="gemini-2.5-flash",
        duration_ms=123.0,
        status="ok",
        response=response,
    )
    rendered = [r.getMessage() for r in caplog.records]
    assert any(
        "tokens_in=200" in m and "tokens_out=80" in m and "est_cost_usd=" in m
        for m in rendered
    ), f"expected token counts in log; got {rendered!r}"


def test_log_llm_call_warns_on_expensive_call(caplog):
    # 200k output tokens on Pro → well above the warn threshold.
    response = SimpleNamespace(usage_metadata={
        "input_tokens": 0, "output_tokens": 200_000, "total_tokens": 200_000,
    })
    caplog.set_level(logging.INFO, logger="core.llm")
    llm_module._log_llm_call(
        model="gemini-2.5-pro",
        duration_ms=5000.0,
        status="ok",
        response=response,
    )
    warn_records = [r for r in caplog.records if r.levelno >= logging.WARNING]
    assert warn_records, "expensive call should produce a WARNING-level log"


def test_log_llm_call_handles_missing_usage(caplog):
    caplog.set_level(logging.INFO, logger="core.llm")
    llm_module._log_llm_call(
        model="gemini-2.5-flash",
        duration_ms=10.0,
        status="ok",
        response=SimpleNamespace(),  # no usage_metadata
    )
    assert any("tokens=unknown" in r.getMessage() for r in caplog.records)


def test_log_llm_call_logs_error_status(caplog):
    caplog.set_level(logging.INFO, logger="core.llm")
    llm_module._log_llm_call(
        model="gemini-2.5-flash",
        duration_ms=42.0,
        status="error",
        error=TimeoutError("simulated"),
    )
    assert any(
        "status=error" in r.getMessage() and "TimeoutError" in r.getMessage()
        for r in caplog.records
    )
