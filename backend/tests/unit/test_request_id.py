"""
Unit tests for backend/middleware/request_id.py (audit D7).

Three concerns:

  1. Middleware behaviour: generates a UUID on missing header, echoes a
     supplied valid header, sanitises hostile input (newlines, oversized
     strings, control chars), and exposes the ID on request.state +
     response.headers.

  2. Contextvar propagation: a log call inside the request's coroutine
     picks up the request_id via the filter.

  3. JsonFormatter: emits valid JSON with the expected stable fields,
     promotes `extra` kwargs to top-level, and survives non-JSON-serialisable
     extras without raising.

We use Starlette's TestClient to drive the middleware without spinning
up the whole FastAPI app — it's the smallest surface that exercises
async dispatch + response headers correctly.

The file lives at tests/unit/ (not tests/unit/middleware/) because a
`__init__.py` under tests/unit/middleware would shadow the real
`backend/middleware/` package at pytest collection time.
"""

from __future__ import annotations

import json
import logging
import uuid

import pytest
from starlette.applications import Starlette
from starlette.responses import JSONResponse
from starlette.routing import Route
from starlette.testclient import TestClient

from middleware.request_id import (
    REQUEST_ID_HEADER,
    REQUEST_ID_VAR,
    JsonFormatter,
    RequestIDLogFilter,
    RequestIDMiddleware,
    current_request_id,
)


# ---- App factory ---------------------------------------------------------- #

def _make_app(handler):
    app = Starlette(routes=[Route("/echo", handler, methods=["GET", "POST"])])
    app.add_middleware(RequestIDMiddleware)
    return app


async def _echo(request):
    return JSONResponse({"request_id": current_request_id()})


# ---- Middleware -------------------------------------------------------- #

def test_generates_uuid_when_header_missing():
    client = TestClient(_make_app(_echo))
    resp = client.get("/echo")
    rid = resp.headers.get(REQUEST_ID_HEADER)
    assert rid, "X-Request-ID header missing on response"
    assert resp.json()["request_id"] == rid
    uuid.UUID(rid)  # raises if not a valid UUID


def test_echoes_supplied_valid_header():
    client = TestClient(_make_app(_echo))
    supplied = "cf-ray-7d8e9f1a2b3c4d5e"
    resp = client.get("/echo", headers={REQUEST_ID_HEADER: supplied})
    assert resp.headers[REQUEST_ID_HEADER] == supplied
    assert resp.json()["request_id"] == supplied


def test_strips_whitespace_in_header():
    client = TestClient(_make_app(_echo))
    resp = client.get("/echo", headers={REQUEST_ID_HEADER: "  abc-123  "})
    assert resp.headers[REQUEST_ID_HEADER] == "abc-123"


def test_rejects_log_injection_attempt():
    client = TestClient(_make_app(_echo))
    resp = client.get("/echo", headers={REQUEST_ID_HEADER: "abc\nINFO faked log line"})
    rid = resp.headers[REQUEST_ID_HEADER]
    assert "\n" not in rid
    assert "\r" not in rid


def test_rejects_disallowed_punctuation():
    """Headers with disallowed chars are discarded; we fall back to UUID."""
    client = TestClient(_make_app(_echo))
    resp = client.get("/echo", headers={REQUEST_ID_HEADER: "<script>"})
    rid = resp.headers[REQUEST_ID_HEADER]
    assert rid != "<script>"
    uuid.UUID(rid)


def test_caps_oversized_header():
    client = TestClient(_make_app(_echo))
    huge = "a" * 1000
    resp = client.get("/echo", headers={REQUEST_ID_HEADER: huge})
    assert len(resp.headers[REQUEST_ID_HEADER]) <= 128


def test_contextvar_reset_after_response():
    client = TestClient(_make_app(_echo))
    client.get("/echo", headers={REQUEST_ID_HEADER: "first"})
    assert current_request_id() == ""


# ---- Log filter --------------------------------------------------------- #

def test_log_filter_injects_request_id():
    token = REQUEST_ID_VAR.set("test-rid-1234")
    try:
        logger = logging.getLogger("test_request_id_filter")
        record = logger.makeRecord(
            logger.name, logging.INFO, __file__, 1, "hello", (), None
        )
        RequestIDLogFilter().filter(record)
        assert record.request_id == "test-rid-1234"
    finally:
        REQUEST_ID_VAR.reset(token)


def test_log_filter_preserves_caller_supplied_id():
    token = REQUEST_ID_VAR.set("http-request-rid")
    try:
        record = logging.getLogger("test_request_id").makeRecord(
            "x", logging.INFO, __file__, 1, "hello", (), None,
            extra={"request_id": "job-queue-rid"},
        )
        RequestIDLogFilter().filter(record)
        assert record.request_id == "job-queue-rid"
    finally:
        REQUEST_ID_VAR.reset(token)


def test_log_filter_when_no_request_in_flight():
    record = logging.getLogger("x").makeRecord(
        "x", logging.INFO, __file__, 1, "outside", (), None,
    )
    RequestIDLogFilter().filter(record)
    assert record.request_id == ""


# ---- JsonFormatter ------------------------------------------------------ #

def test_json_formatter_basic_fields():
    record = logging.getLogger("svc.x").makeRecord(
        "svc.x", logging.INFO, __file__, 42, "hello %s", ("world",), None,
    )
    record.request_id = "rid-123"
    out = JsonFormatter().format(record)
    obj = json.loads(out)
    assert obj["msg"] == "hello world"
    assert obj["level"] == "INFO"
    assert obj["logger"] == "svc.x"
    assert obj["request_id"] == "rid-123"
    assert "ts" in obj


def test_json_formatter_promotes_extras():
    record = logging.getLogger("svc.y").makeRecord(
        "svc.y", logging.INFO, __file__, 1, "user thing", (), None,
        extra={"user_id": "u-1", "duration_ms": 842, "ok": True},
    )
    out = JsonFormatter().format(record)
    obj = json.loads(out)
    assert obj["user_id"] == "u-1"
    assert obj["duration_ms"] == 842
    assert obj["ok"] is True


def test_json_formatter_handles_non_serialisable_extras():
    class Weird:
        def __repr__(self) -> str:
            return "<Weird obj>"

    record = logging.getLogger("svc.z").makeRecord(
        "svc.z", logging.INFO, __file__, 1, "x", (), None,
        extra={"weird": Weird()},
    )
    out = JsonFormatter().format(record)
    obj = json.loads(out)
    assert obj["weird"] == "<Weird obj>"


def test_json_formatter_includes_exception_info():
    """logger.makeRecord expects exc_info as a tuple (type, value, tb) —
    NOT just a bool. We use sys.exc_info() to construct the right shape."""
    import sys
    try:
        raise ValueError("boom")
    except ValueError:
        exc_info = sys.exc_info()
        record = logging.getLogger("svc.exc").makeRecord(
            "svc.exc", logging.ERROR, __file__, 1, "explosion", (), exc_info,
        )
        out = JsonFormatter().format(record)
        obj = json.loads(out)
        assert obj["exc_type"] == "ValueError"
        assert "boom" in obj["exc"]


# ---- Audit CR-10: PII scrubber ------------------------------------------ #

def test_json_formatter_scrubs_email_in_msg():
    """An email-like substring in the rendered message must be redacted
    before the line reaches stdout / log aggregator."""
    record = logging.getLogger("svc.pii").makeRecord(
        "svc.pii", logging.INFO, __file__, 1,
        "user %s did the thing", ("alice@example.com",), None,
    )
    out = JsonFormatter().format(record)
    obj = json.loads(out)
    assert "alice@example.com" not in obj["msg"]
    assert "<email>" in obj["msg"]


def test_json_formatter_scrubs_email_in_exception_traceback():
    """Supabase error messages often carry the user email verbatim. The
    formatted traceback must not contain raw email addresses."""
    import sys
    try:
        raise RuntimeError("user bob.smith@example.com not found")
    except RuntimeError:
        exc_info = sys.exc_info()
        record = logging.getLogger("svc.exc").makeRecord(
            "svc.exc", logging.ERROR, __file__, 1, "lookup failed", (), exc_info,
        )
        out = JsonFormatter().format(record)
        obj = json.loads(out)
        assert "bob.smith@example.com" not in obj["exc"]
        assert "<email>" in obj["exc"]


def test_json_formatter_scrubs_email_in_promoted_extras():
    """A caller that puts free text into extra={'context': ...} should
    still get the email scrubbed, recursing into nested dicts."""
    record = logging.getLogger("svc.extras").makeRecord(
        "svc.extras", logging.INFO, __file__, 1, "context-rich event", (), None,
        extra={
            "raw_text": "ping me at carol@example.com later",
            "nested": {"user_email": "dave@example.com", "count": 3},
            "list_of_strings": ["evan@example.com", "no email here"],
        },
    )
    out = JsonFormatter().format(record)
    obj = json.loads(out)
    assert obj["raw_text"] == "ping me at <email> later"
    assert obj["nested"] == {"user_email": "<email>", "count": 3}
    assert obj["list_of_strings"] == ["<email>", "no email here"]


def test_json_formatter_leaves_non_pii_unchanged():
    """Sanity: the scrubber must not over-redact. Plain UUIDs, durations,
    and 'word @ word' style chat content stays as-is."""
    record = logging.getLogger("svc.safe").makeRecord(
        "svc.safe", logging.INFO, __file__, 1,
        "request_id=12345678-1234-1234-1234-123456789012 took 142ms; saw @mention",
        (), None,
    )
    out = JsonFormatter().format(record)
    obj = json.loads(out)
    assert "12345678-1234-1234-1234-123456789012" in obj["msg"]
    assert "142ms" in obj["msg"]
    assert "@mention" in obj["msg"]


# ---- Emoji stripping ---------------------------------------------------- #

def test_json_formatter_strips_emoji_from_msg():
    """Emoji in log lines makes JSON shippers and Sentry heuristics
    flaky. Strip at the formatter so prod output is clean ASCII while
    dev plain-text keeps the icons."""
    record = logging.getLogger("svc.emoji").makeRecord(
        "svc.emoji", logging.INFO, __file__, 1,
        "✅ SAVE_COMPANY ok user=u-1", (), None,
    )
    out = JsonFormatter().format(record)
    obj = json.loads(out)
    assert "✅" not in obj["msg"]
    assert "SAVE_COMPANY ok user=u-1" == obj["msg"]


def test_json_formatter_strips_emoji_from_extras_and_exc():
    """Same scrub recurses through promoted extras and formatted
    tracebacks."""
    import sys
    try:
        raise RuntimeError("💥 something broke")
    except RuntimeError:
        exc_info = sys.exc_info()
        record = logging.getLogger("svc.boom").makeRecord(
            "svc.boom", logging.ERROR, __file__, 1, "❌ failed", (), exc_info,
            extra={"detail": "⚠️ warning text"},
        )
        out = JsonFormatter().format(record)
        obj = json.loads(out)
        assert "❌" not in obj["msg"]
        assert "💥" not in obj["exc"]
        assert "⚠️" not in obj["detail"]
