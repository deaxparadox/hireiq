"""
Unit tests for utils/distributed_lock.py (audit D3).

Two paths to cover:

  1. Redis available — set NX EX returns True (lock acquired) on first
     call, None (rejected) on the second. Cleanup `delete` is called.
  2. Redis unavailable (get_redis returns None) — yields True (no-op),
     never touches a client. This is the soft-degradation path.

We don't import a real redis client — the test patches get_redis to
return a fake whose set / delete signatures match the asyncio API.
"""

from __future__ import annotations

import pytest
from typing import Any, Dict, List, Optional


class _FakeRedis:
    """Mimics the subset of redis.asyncio we use."""

    def __init__(self) -> None:
        self.store: Dict[str, Any] = {}
        self.set_calls: List[Dict[str, Any]] = []
        self.delete_calls: List[str] = []
        self.set_raises_after: Optional[int] = None
        self.delete_raises: bool = False

    async def set(self, key: str, value: str, *, nx: bool = False, ex: Optional[int] = None):
        self.set_calls.append({"key": key, "value": value, "nx": nx, "ex": ex})
        if self.set_raises_after is not None:
            self.set_raises_after -= 1
            if self.set_raises_after < 0:
                raise RuntimeError("simulated Redis transport error")
        if nx and key in self.store:
            return None
        self.store[key] = value
        return True

    async def delete(self, key: str) -> int:
        self.delete_calls.append(key)
        if self.delete_raises:
            raise RuntimeError("simulated Redis transport error during delete")
        return 1 if self.store.pop(key, None) is not None else 0


@pytest.fixture
def fake_redis(monkeypatch):
    redis = _FakeRedis()

    async def _get_redis():
        return redis

    monkeypatch.setattr("utils.redis_client.get_redis", _get_redis)
    return redis


@pytest.fixture
def no_redis(monkeypatch):
    """get_redis returns None — Redis unavailable."""

    async def _get_redis():
        return None

    monkeypatch.setattr("utils.redis_client.get_redis", _get_redis)


# ---- happy paths ---------------------------------------------------------- #

@pytest.mark.asyncio
async def test_acquire_lock_when_redis_unavailable_yields_true(no_redis):
    from utils.distributed_lock import acquire_lock
    async with acquire_lock("k", ttl_seconds=5) as got:
        assert got is True


@pytest.mark.asyncio
async def test_acquire_lock_first_caller_wins(fake_redis):
    from utils.distributed_lock import acquire_lock
    async with acquire_lock("email:send:u1:x@example.com", ttl_seconds=10) as got:
        assert got is True
    # SET should have been called once with nx + ex.
    assert len(fake_redis.set_calls) == 1
    sc = fake_redis.set_calls[0]
    assert sc["nx"] is True
    assert sc["ex"] == 10
    assert sc["key"] == "lock:email:send:u1:x@example.com"
    # And DELETE called once on exit.
    assert fake_redis.delete_calls == ["lock:email:send:u1:x@example.com"]


@pytest.mark.asyncio
async def test_second_caller_sees_lock_held(fake_redis):
    """Manually seed the Redis store with the lock key, then attempt acquire."""
    fake_redis.store["lock:k"] = "1"
    from utils.distributed_lock import acquire_lock
    async with acquire_lock("k") as got:
        assert got is False
    # No DELETE — we don't own it.
    assert fake_redis.delete_calls == []


# ---- failure modes -------------------------------------------------------- #

@pytest.mark.asyncio
async def test_release_failure_is_swallowed(fake_redis):
    """If delete fails (Redis disconnects mid-flow), the context manager
    must NOT propagate — the TTL handles eventual release."""
    fake_redis.delete_raises = True
    from utils.distributed_lock import acquire_lock
    async with acquire_lock("k") as got:
        assert got is True
    # delete was attempted and failed, but the with-block exited cleanly.
    assert fake_redis.delete_calls == ["lock:k"]


@pytest.mark.asyncio
async def test_redis_init_failure_falls_back_to_noop(monkeypatch):
    """When get_redis itself raises (Redis down hard), we still proceed
    with a no-op lock instead of crashing the caller."""

    async def _boom():
        raise RuntimeError("connection refused")

    monkeypatch.setattr("utils.redis_client.get_redis", _boom)
    from utils.distributed_lock import acquire_lock
    async with acquire_lock("k") as got:
        assert got is True


@pytest.mark.asyncio
async def test_lock_released_when_inner_body_raises(fake_redis):
    """If the caller's body raises, we still release the lock so the
    next caller can proceed (or the TTL would, slowly)."""
    from utils.distributed_lock import acquire_lock
    with pytest.raises(RuntimeError, match="boom"):
        async with acquire_lock("k") as got:
            assert got is True
            raise RuntimeError("boom")
    assert fake_redis.delete_calls == ["lock:k"]
