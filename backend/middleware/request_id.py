"""
backend/middleware/request_id.py
=================================

Audit D7. Two pieces, one purpose: make every log line / Sentry event /
error response correlatable back to the exact HTTP request that caused it.

Piece 1 — `RequestIDMiddleware`
  * On every inbound request, picks up the `X-Request-ID` header if a
    client/CDN supplied one (so request IDs span the full edge → backend
    → log pipeline), otherwise generates a fresh UUID4.
  * Stores it in a `contextvars.ContextVar` — async-safe and scoped per
    request even across `await` boundaries.
  * Echoes the same ID on the response so the client can quote it in bug
    reports and the CDN can record it in access logs.

Piece 2 — `RequestIDLogFilter` + `JsonFormatter`
  * The filter injects the contextvar's value as a `request_id` attribute
    on every `LogRecord`. Existing `logger.info(...)` calls automatically
    pick it up — no code change at call sites.
  * The formatter emits one JSON object per record, with stable keys for
    log aggregators (timestamp, level, logger, message, request_id,
    plus any structured `extra={}` keys the caller passed).

Wiring (see main.py): the middleware is added near the OUTER edge so
its contextvar is populated before any inner middleware logs. The JSON
formatter is enabled only when env `LOG_FORMAT=json` (set in prod) so
local dev keeps human-readable output.
"""

from __future__ import annotations

import json
import logging
import logging.handlers
import os
import re
import sys
import uuid
from contextvars import ContextVar
from pathlib import Path
from typing import Any, Optional

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

# Public symbols
__all__ = [
    "REQUEST_ID_HEADER",
    "REQUEST_ID_VAR",
    "RequestIDMiddleware",
    "RequestIDLogFilter",
    "JsonFormatter",
    "current_request_id",
    "configure_logging",
]

REQUEST_ID_HEADER = "X-Request-ID"

# Default is the empty string so log lines outside any request context
# (e.g. startup / shutdown logs) still get a stable, sortable field.
REQUEST_ID_VAR: ContextVar[str] = ContextVar("request_id", default="")


def current_request_id() -> str:
    """Return the request_id bound to the current async context, or '' if
    no request is in flight (startup tasks, cron handlers, tests)."""
    return REQUEST_ID_VAR.get()


class RequestIDMiddleware(BaseHTTPMiddleware):
    """Bind a request_id to each request's contextvar + echo on the response.

    Trust model on inbound `X-Request-ID`:
      The header is purely a correlation aid; it doesn't authenticate or
      authorise anything, so we accept whatever the client sends after
      light sanitisation. We trim, drop anything > 128 chars, and fall
      back to UUID4 if absent / clearly malformed (e.g. newlines). That
      prevents a malicious client from injecting newlines into our log
      output (CRLF injection in the JSON value is still safe because we
      JSON-encode, but plain-text dev formatter would break).
    """

    _MAX_REQUEST_ID_LEN = 128

    async def dispatch(self, request: Request, call_next):
        incoming = request.headers.get(REQUEST_ID_HEADER, "")
        request_id = self._sanitise(incoming) or str(uuid.uuid4())

        token = REQUEST_ID_VAR.set(request_id)
        # Also stash on request.state for non-logging consumers
        # (error responses, middleware that reads it explicitly).
        request.state.request_id = request_id
        try:
            response: Response = await call_next(request)
            response.headers[REQUEST_ID_HEADER] = request_id
            return response
        finally:
            REQUEST_ID_VAR.reset(token)

    @classmethod
    def _sanitise(cls, raw: str) -> str:
        if not raw:
            return ""
        # Strip ANY whitespace including newlines — prevents log-line
        # injection through the request ID.
        cleaned = "".join(raw.split())
        if not cleaned:
            return ""
        if len(cleaned) > cls._MAX_REQUEST_ID_LEN:
            cleaned = cleaned[: cls._MAX_REQUEST_ID_LEN]
        # Allow only the alnum + dash + underscore set — covers UUIDs,
        # ksuids, Cloudflare ray IDs. Anything fancier and we reject.
        if not all(c.isalnum() or c in "-_" for c in cleaned):
            return ""
        return cleaned


class RequestIDLogFilter(logging.Filter):
    """Attach the current request_id from contextvars to every LogRecord.

    Idempotent: if a caller already set `request_id` via `extra={...}`,
    we don't overwrite it. That lets background workers (job queue,
    voice agent) tag log lines with a synthetic ID (e.g. job UUID) that
    survives outside an HTTP request context.
    """

    def filter(self, record: logging.LogRecord) -> bool:
        if not hasattr(record, "request_id"):
            record.request_id = REQUEST_ID_VAR.get()
        return True


# Stable, well-known JSON field names — these are what log aggregation
# tools key off, so don't rename without coordinating with the destination.
_RESERVED_LOGRECORD_ATTRS = frozenset({
    "name", "msg", "args", "levelname", "levelno", "pathname", "filename",
    "module", "exc_info", "exc_text", "stack_info", "lineno", "funcName",
    "created", "msecs", "relativeCreated", "thread", "threadName",
    "processName", "process", "message", "asctime", "request_id",
    # 'taskName' is added by asyncio handlers in 3.12+.
    "taskName",
})


# Audit CR-10: scrub PII (email-like substrings) from log payloads before
# they hit stdout/Sentry/Loki. logger.exception() in particular tends to
# include Supabase's response text which can carry the user's email.
# Centralising at the formatter means every code path benefits without
# touching individual log sites.
_PII_EMAIL_RE = re.compile(
    r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"
)


def _scrub_pii(value: Any) -> Any:
    """Replace email-like substrings with '<email>' in any string.

    Recurses into dicts and lists so a promoted extra={"context": {...}}
    is cleaned too. Non-string scalars are passed through unchanged."""
    if isinstance(value, str):
        return _PII_EMAIL_RE.sub("<email>", value)
    if isinstance(value, dict):
        return {k: _scrub_pii(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_scrub_pii(v) for v in value]
    return value


# Strip emoji + other supplementary-plane symbols from JSON log lines.
# Multi-byte runes survive UTF-8 fine, but several log shippers (older
# Fluent Bit, Logstash with default codecs) and Sentry's PII heuristics
# choke on them — easier to strip at the formatter than ban them in
# every logger.info() across the codebase. Dev plain-text output is
# unaffected because this only runs inside JsonFormatter.format.
_EMOJI_RE = re.compile(
    "["
    "\U0001F300-\U0001FAFF"  # symbols + pictographs, transport, supplemental
    "\U00002600-\U000027BF"  # misc symbols + dingbats (✅ ⚠️ etc.)
    "\U00002300-\U000023FF"  # technical (⏰ ⏳)
    "\U0001F000-\U0001F02F"  # mahjong + dominos (rare but cheap)
    "\U0001F0A0-\U0001F0FF"  # playing cards
    "\U0001F100-\U0001F1FF"  # enclosed alphanumerics
    "\U0001F200-\U0001F2FF"  # enclosed CJK
    "]+",
    flags=re.UNICODE,
)


def _strip_emoji(value: Any) -> Any:
    """Remove emoji and supplementary-plane symbols from strings."""
    if isinstance(value, str):
        return _EMOJI_RE.sub("", value).strip()
    if isinstance(value, dict):
        return {k: _strip_emoji(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_strip_emoji(v) for v in value]
    return value


class JsonFormatter(logging.Formatter):
    """Minimal structured JSON formatter.

    One JSON object per log line. Stable keys are emitted first
    (timestamp, level, logger, message, request_id); anything else that
    the caller passed via `extra={...}` gets promoted to a top-level
    field so log aggregators can index it.

    Why not python-json-logger? It's a fine library, but we want zero
    new dependencies for this commit and the formatter is ~30 lines.
    Plain stdlib JSON also gives us tight control over the field order
    and the exception encoding.
    """

    def format(self, record: logging.LogRecord) -> str:  # noqa: D401
        # Pipeline order: emoji-strip → PII-scrub. Strip first so the
        # PII regex doesn't trip over zero-width joiner sequences inside
        # an emoji rune cluster.
        def _clean(v: Any) -> Any:
            return _scrub_pii(_strip_emoji(v))

        payload: dict[str, Any] = {
            "ts": self.formatTime(record, "%Y-%m-%dT%H:%M:%S.%fZ"),
            "level": record.levelname,
            "logger": record.name,
            "msg": _clean(record.getMessage()),
            "request_id": getattr(record, "request_id", "") or "",
        }
        # Promote any custom `extra={...}` keys to top-level. We skip the
        # stdlib reserved attrs and anything starting with `_` (treated
        # as private by convention). Each promoted value is emoji-stripped
        # then PII-scrubbed (audit CR-10 + CR-11).
        for key, value in record.__dict__.items():
            if key in _RESERVED_LOGRECORD_ATTRS:
                continue
            if key.startswith("_"):
                continue
            try:
                json.dumps(value)
                payload[key] = _clean(value)
            except (TypeError, ValueError):
                payload[key] = _clean(repr(value))

        if record.exc_info:
            payload["exc_type"] = record.exc_info[0].__name__ if record.exc_info[0] else None
            # Tracebacks tend to carry Supabase response text and bare
            # user emails. Clean before they reach Sentry / Loki.
            payload["exc"] = _clean(self.formatException(record.exc_info))
        if record.stack_info:
            payload["stack"] = _clean(self.formatStack(record.stack_info))

        return json.dumps(payload, ensure_ascii=False, default=str)


def configure_logging(*, json_format: Optional[bool] = None, level: int = logging.INFO) -> None:  # noqa: ARG001 — level kept for call-site compatibility
    """Idempotent root-logger setup. Audit D7.

    Two handlers:
      1. Console (stdout) — WARNING+ only. Terminal stays clean.
      2. Rotating file — INFO+ by default (configurable via LOG_FILE_LEVEL).
         Set LOG_FILE_LEVEL=DEBUG in env for deep traces when needed.
         Set LOG_FILE=disabled to skip entirely (e.g. Railway).

    Format:
      - LOG_FORMAT=json (prod/Railway) → JSON on both handlers.
      - Otherwise → human-readable plain text.

    Rotation: 10 MB per file, 10 backups = 100 MB ceiling.

    Safe to call multiple times — clears existing handlers each call to
    avoid log-line duplication when uvicorn re-imports the module.
    """
    if json_format is None:
        json_format = os.getenv("LOG_FORMAT", "").lower() == "json"

    root = logging.getLogger()
    for h in list(root.handlers):
        root.removeHandler(h)

    log_filter = RequestIDLogFilter()

    # ── Handler 1: console — WARNING+ only ────────────────────────────────
    console = logging.StreamHandler(stream=sys.stdout)
    console.setLevel(logging.WARNING)
    if json_format:
        console.setFormatter(JsonFormatter())
    else:
        console.setFormatter(
            logging.Formatter(
                fmt="%(asctime)s [%(request_id).8s] %(levelname)s %(name)s: %(message)s",
                datefmt="%H:%M:%S",
            )
        )
    console.addFilter(log_filter)
    root.addHandler(console)

    # ── Handler 2: rotating file — INFO+ by default ───────────────────────
    file_level_name = os.getenv("LOG_FILE_LEVEL", "INFO").upper()
    file_level = getattr(logging, file_level_name, logging.INFO)

    log_file = os.getenv("LOG_FILE", "logs/app.log").strip()
    if log_file and log_file.lower() != "disabled":
        log_path = Path(log_file)
        if not log_path.is_absolute():
            # Resolve relative to the backend/ directory (where main.py lives).
            log_path = Path(__file__).resolve().parent.parent / log_path
        log_path.parent.mkdir(parents=True, exist_ok=True)

        file_handler = logging.handlers.RotatingFileHandler(
            filename=log_path,
            maxBytes=10 * 1024 * 1024,  # 10 MB per file
            backupCount=10,              # keep 10 backups → 100 MB ceiling
            encoding="utf-8",
        )
        file_handler.setLevel(file_level)
        if json_format:
            file_handler.setFormatter(JsonFormatter())
        else:
            file_handler.setFormatter(
                logging.Formatter(
                    fmt="%(asctime)s [%(request_id).8s] %(levelname)s %(name)s: %(message)s",
                    datefmt="%H:%M:%S",
                )
            )
        file_handler.addFilter(log_filter)
        root.addHandler(file_handler)

    # Root at the file handler's level so it sees everything the file needs.
    # Console handler's own setLevel(WARNING) does the terminal filtering.
    root.setLevel(min(file_level, logging.INFO))

    # Suppress noisy third-party loggers.
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    # slowapi logs the full Redis timeout stacktrace at ERROR on every rate-limit
    # failure. We know it's a transient Redis issue handled by swallow_errors=True.
    # Cap at WARNING so only the one-line summary appears, not 50-line tracebacks.
    logging.getLogger("slowapi").setLevel(logging.WARNING)
