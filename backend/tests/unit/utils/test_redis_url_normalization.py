"""
Unit tests for the Redis URL normalisation + slowapi storage URI helper.

Audit D6 + the Redis-config diagnostics that preceded it.

We don't exercise a real Redis here; the connection-success / error paths
in _init_redis are covered by existing distributed_lock tests. These
tests verify the URL transformation logic that the user is most likely
to misconfigure.
"""

from __future__ import annotations

import pytest


# ---- _normalize_redis_url ------------------------------------------------- #

def test_normalize_passthrough_for_redis_scheme(monkeypatch):
    monkeypatch.delenv("REDIS_PASSWORD", raising=False)
    from utils.redis_client import _normalize_redis_url
    assert _normalize_redis_url("redis://localhost:6379") == "redis://localhost:6379"
    assert _normalize_redis_url("redis://default:pw@host:1234/0") == "redis://default:pw@host:1234/0"


def test_normalize_passthrough_for_rediss_scheme(monkeypatch):
    monkeypatch.delenv("REDIS_PASSWORD", raising=False)
    from utils.redis_client import _normalize_redis_url
    assert _normalize_redis_url("rediss://default:pw@host:6380") == "rediss://default:pw@host:6380"


def test_normalize_passthrough_for_unix_scheme(monkeypatch):
    monkeypatch.delenv("REDIS_PASSWORD", raising=False)
    from utils.redis_client import _normalize_redis_url
    assert _normalize_redis_url("unix:///var/run/redis.sock") == "unix:///var/run/redis.sock"


def test_normalize_prepends_scheme_when_missing(monkeypatch):
    monkeypatch.delenv("REDIS_PASSWORD", raising=False)
    from utils.redis_client import _normalize_redis_url
    # Most common bug: pasting "host:port" without a scheme.
    assert _normalize_redis_url("redis-12.cloud.redislabs.com:12900") == \
        "redis://redis-12.cloud.redislabs.com:12900"


def test_normalize_uses_redis_password_when_scheme_missing(monkeypatch):
    monkeypatch.setenv("REDIS_PASSWORD", "s3cret")
    from utils.redis_client import _normalize_redis_url
    assert _normalize_redis_url("host:6379") == "redis://default:s3cret@host:6379"


def test_normalize_does_not_inject_password_when_scheme_present(monkeypatch):
    """If the user already provided a scheme (presumably with their own
    auth), we MUST NOT mangle the URL with REDIS_PASSWORD."""
    monkeypatch.setenv("REDIS_PASSWORD", "should-not-be-used")
    from utils.redis_client import _normalize_redis_url
    assert _normalize_redis_url("redis://existing:auth@host:6379") == \
        "redis://existing:auth@host:6379"


def test_normalize_empty_returns_empty(monkeypatch):
    monkeypatch.delenv("REDIS_PASSWORD", raising=False)
    from utils.redis_client import _normalize_redis_url
    assert _normalize_redis_url("") == ""
    assert _normalize_redis_url(None) == ""  # type: ignore[arg-type]
    assert _normalize_redis_url("   ") == ""


def test_normalize_trims_whitespace(monkeypatch):
    monkeypatch.delenv("REDIS_PASSWORD", raising=False)
    from utils.redis_client import _normalize_redis_url
    assert _normalize_redis_url("  redis://host:6379  ") == "redis://host:6379"


# ---- _slowapi_storage_uri (D6) ------------------------------------------- #

def test_slowapi_storage_returns_none_when_redis_url_unset(monkeypatch):
    monkeypatch.delenv("REDIS_URL", raising=False)
    monkeypatch.delenv("REDIS_PASSWORD", raising=False)
    # Re-import to re-evaluate the module-level constant.
    import importlib, middleware.rate_limit as rl
    importlib.reload(rl)
    assert rl._slowapi_storage_uri() is None


def test_slowapi_storage_normalises_scheme_less_host_port(monkeypatch):
    monkeypatch.setenv("REDIS_URL", "host.example.com:6379")
    monkeypatch.delenv("REDIS_PASSWORD", raising=False)
    import importlib, middleware.rate_limit as rl
    importlib.reload(rl)
    result = rl._slowapi_storage_uri()
    assert result is not None
    assert result.startswith("redis://host.example.com:6379")


def test_slowapi_storage_passes_through_complete_url(monkeypatch):
    monkeypatch.setenv("REDIS_URL", "redis://default:pw@host:6379/0")
    monkeypatch.delenv("REDIS_PASSWORD", raising=False)
    import importlib, middleware.rate_limit as rl
    importlib.reload(rl)
    result = rl._slowapi_storage_uri()
    assert result is not None
    assert result.startswith("redis://default:pw@host:6379/0")
