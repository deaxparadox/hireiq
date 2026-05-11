"""
Unit tests for _parse_retry_after_seconds + _retry_delay_seconds (audit H8).

The parser is the bulk of H8 — the rest is wiring. We exercise every
input shape the Google API surfaces 429s in, plus the cap behaviour and
the edge cases (negative deltas, malformed dates, infinite values).
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone

import pytest

from core.llm import (
    _LLM_RETRY_AFTER_MAX_SECONDS,
    _parse_retry_after_seconds,
    _retry_delay_seconds,
)


# ── Fakes that mimic the SDK error shapes ───────────────────────────────── #

class _HttpxStyleResponse:
    """Mirrors httpx.Response.headers — case-insensitive dict-like."""

    def __init__(self, headers: dict) -> None:
        # httpx Headers normalises keys; use a plain dict with lower-cased
        # keys for the test to keep the shape simple.
        self.headers = {k.lower(): v for k, v in headers.items()}


class _HttpxStyleError(Exception):
    def __init__(self, message: str, headers: dict) -> None:
        super().__init__(message)
        self.response = _HttpxStyleResponse(headers)


class _GrpcStyleError(Exception):
    """trailing_metadata is a list of (key, value) pairs."""

    def __init__(self, message: str, metadata: list[tuple[str, str]]) -> None:
        super().__init__(message)
        self.trailing_metadata = metadata


# ── Numeric Retry-After (most common Gemini shape) ──────────────────────── #

def test_parses_integer_seconds_from_httpx_response():
    err = _HttpxStyleError("429 quota exceeded", {"Retry-After": "12"})
    assert _parse_retry_after_seconds(err) == 12.0


def test_parses_float_seconds_from_httpx_response():
    err = _HttpxStyleError("429", {"retry-after": "0.5"})
    assert _parse_retry_after_seconds(err) == 0.5


def test_clamps_oversized_retry_after_to_max():
    err = _HttpxStyleError("429", {"Retry-After": "3600"})
    assert _parse_retry_after_seconds(err) == _LLM_RETRY_AFTER_MAX_SECONDS


def test_drops_negative_retry_after():
    err = _HttpxStyleError("429", {"Retry-After": "-5"})
    assert _parse_retry_after_seconds(err) is None


def test_drops_non_numeric_garbage():
    err = _HttpxStyleError("429", {"Retry-After": "nope"})
    assert _parse_retry_after_seconds(err) is None


# ── HTTP-date Retry-After ───────────────────────────────────────────────── #

def test_parses_http_date_into_delta():
    future = datetime.now(timezone.utc) + timedelta(seconds=15)
    # RFC 7231 IMF-fixdate format.
    http_date = future.strftime("%a, %d %b %Y %H:%M:%S GMT")
    err = _HttpxStyleError("429", {"Retry-After": http_date})
    delay = _parse_retry_after_seconds(err)
    assert delay is not None
    # Allow loose tolerance — strftime drops sub-second precision.
    assert 13.0 <= delay <= 16.0


def test_http_date_in_past_returns_none():
    past = datetime.now(timezone.utc) - timedelta(seconds=30)
    http_date = past.strftime("%a, %d %b %Y %H:%M:%S GMT")
    err = _HttpxStyleError("429", {"Retry-After": http_date})
    assert _parse_retry_after_seconds(err) is None


def test_malformed_http_date_returns_none():
    err = _HttpxStyleError("429", {"Retry-After": "Wed, 99 Foo 2026 99:99:99 GMT"})
    assert _parse_retry_after_seconds(err) is None


# ── gRPC trailing_metadata shape ────────────────────────────────────────── #

def test_extracts_from_grpc_trailing_metadata():
    err = _GrpcStyleError("RESOURCE_EXHAUSTED", [("retry-after", "8")])
    assert _parse_retry_after_seconds(err) == 8.0


def test_grpc_metadata_with_no_retry_after_returns_none():
    err = _GrpcStyleError("RESOURCE_EXHAUSTED", [("x-other", "1")])
    assert _parse_retry_after_seconds(err) is None


# ── Last-ditch text scan ────────────────────────────────────────────────── #

def test_falls_back_to_text_scan_with_seconds_suffix():
    err = RuntimeError("429 rate limit hit. Please retry after 20 seconds.")
    assert _parse_retry_after_seconds(err) == 20.0


def test_text_scan_supports_try_again_in_phrasing():
    err = RuntimeError("Quota exceeded — try again in 7 seconds.")
    assert _parse_retry_after_seconds(err) == 7.0


def test_text_scan_supports_bare_number():
    err = RuntimeError("HTTP 429. Server says retry after 4.")
    assert _parse_retry_after_seconds(err) == 4.0


def test_text_scan_returns_none_for_unparseable_messages():
    err = RuntimeError("429 quota")
    assert _parse_retry_after_seconds(err) is None


# ── _retry_delay_seconds: integration with exponential fallback ─────────── #

def test_retry_delay_prefers_server_hint():
    err = _HttpxStyleError("429", {"Retry-After": "5"})
    # Even though attempt=2 would normally give 1*2^2=4s of backoff,
    # the server hint of 5s wins.
    assert _retry_delay_seconds(err, attempt=2) == 5.0


def test_retry_delay_falls_back_to_exponential_when_no_hint():
    err = RuntimeError("400 bad input")  # no retry-after present anywhere
    assert _retry_delay_seconds(err, attempt=0) == 1.0
    assert _retry_delay_seconds(err, attempt=1) == 2.0
    assert _retry_delay_seconds(err, attempt=2) == 4.0


def test_retry_delay_capped_at_max():
    err = _HttpxStyleError("429", {"Retry-After": "9999"})
    assert _retry_delay_seconds(err, attempt=0) == _LLM_RETRY_AFTER_MAX_SECONDS
