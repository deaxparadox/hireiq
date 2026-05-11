"""Unit-test isolation for email_service.

Unit tests for send_email() should not depend on a live Redis instance.
When REDIS_URL is set in the developer's .env (which it now is after the
D6 hardening + Redis Cloud rollout), the distributed lock in
acquire_lock() uses real Redis — and two tests sharing the same
(user_id, to_email) tuple then collide because Redis sees the lock as
still held from the previous test's TTL window.

This fixture clears REDIS_URL before any test in this directory runs so
acquire_lock() falls back to its no-op path, which is the behavior the
existing tests assume. Integration tests that actually want Redis
should set REDIS_URL explicitly via monkeypatch."""

import os

import pytest


@pytest.fixture(autouse=True)
def _disable_redis_for_unit_tests(monkeypatch):
    """Force the no-op distributed-lock path for every test in this dir."""
    monkeypatch.delenv("REDIS_URL", raising=False)
    # Also clear any module-level singleton cached during import.
    import utils.redis_client as rc
    monkeypatch.setattr(rc, "_redis", None, raising=False)
    monkeypatch.setattr(rc, "_redis_available", False, raising=False)
    yield
