"""Tests for Redis circuit breaker (using fakeredis)."""

import pytest

from src.circuit_breaker import RedisCircuitBreaker, STATE_CLOSED, STATE_OPEN, STATE_HALF_OPEN
from src.exceptions import CircuitBreakerOpenError


class FakeRedis:
    """Minimal Redis mock for circuit breaker tests."""

    def __init__(self):
        self._data = {}

    def get(self, key):
        return self._data.get(key)

    def set(self, key, value, **kwargs):
        self._data[key] = value

    def incr(self, key):
        val = int(self._data.get(key, 0)) + 1
        self._data[key] = val
        return val


class TestRedisCircuitBreaker:
    def setup_method(self):
        self.redis = FakeRedis()
        self.cb = RedisCircuitBreaker(
            self.redis, failure_threshold=3, recovery_timeout=60, key_prefix="test:cb"
        )

    def test_starts_closed(self):
        assert self.cb.get_state() == STATE_CLOSED

    def test_stays_closed_under_threshold(self):
        self.cb.on_failure()
        self.cb.on_failure()
        assert self.cb.get_state() == STATE_CLOSED

    def test_opens_at_threshold(self):
        for _ in range(3):
            self.cb.on_failure()
        assert self.cb.get_state() == STATE_OPEN

    def test_blocks_when_open(self):
        for _ in range(3):
            self.cb.on_failure()
        with pytest.raises(CircuitBreakerOpenError):
            self.cb.before_call()

    def test_resets_on_success(self):
        self.cb.on_failure()
        self.cb.on_failure()
        self.cb.on_success()
        assert self.cb.get_state() == STATE_CLOSED

    def test_allows_after_recovery(self):
        for _ in range(3):
            self.cb.on_failure()
        # Simulate time passing by setting opened_at far in the past
        self.redis.set("test:cb:opened_at", "0")
        self.cb.before_call()  # should not raise
        assert self.cb.get_state() == STATE_HALF_OPEN

    def test_custom_key_prefix(self):
        cb2 = RedisCircuitBreaker(
            self.redis, key_prefix="other:cb"
        )
        cb2.on_failure()
        # Different prefix, different state
        assert self.cb.get_state() == STATE_CLOSED
