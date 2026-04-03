"""Redis-backed circuit breaker for external API protection.

States:
- CLOSED: normal operation, failures are counted.
- OPEN: failures >= threshold, rejects calls until recovery_timeout.
- HALF_OPEN: after recovery_timeout, allows 1 probe call.

Usage:
    cb = RedisCircuitBreaker(redis_client, failure_threshold=5, recovery_timeout=60)
    cb.before_call()   # raises CircuitBreakerOpenError if OPEN
    try:
        result = call_external_api()
        cb.on_success()
    except Exception:
        cb.on_failure()
        raise
"""

import logging
import time

from .exceptions import CircuitBreakerOpenError

logger = logging.getLogger(__name__)

STATE_CLOSED = "closed"
STATE_OPEN = "open"
STATE_HALF_OPEN = "half_open"


class RedisCircuitBreaker:
    """Circuit breaker with state persisted in Redis."""

    def __init__(
        self,
        redis_client,
        failure_threshold: int = 5,
        recovery_timeout: int = 60,
        key_prefix: str = "cb",
    ):
        self.redis = redis_client
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.KEY_STATE = f"{key_prefix}:state"
        self.KEY_FAILURES = f"{key_prefix}:failures"
        self.KEY_OPENED_AT = f"{key_prefix}:opened_at"

    def get_state(self) -> str:
        raw = self.redis.get(self.KEY_STATE)
        if raw is None:
            return STATE_CLOSED
        return raw.decode() if isinstance(raw, bytes) else raw

    def before_call(self):
        """Check if call is allowed. Raises CircuitBreakerOpenError if OPEN."""
        state = self.get_state()
        if state == STATE_OPEN:
            opened_at = float(self.redis.get(self.KEY_OPENED_AT) or 0)
            elapsed = time.time() - opened_at
            if elapsed < self.recovery_timeout:
                raise CircuitBreakerOpenError(
                    f"Circuit breaker OPEN, {self.recovery_timeout - elapsed:.0f}s until recovery"
                )
            self.redis.set(self.KEY_STATE, STATE_HALF_OPEN)
            logger.info("Circuit breaker -> HALF_OPEN")

    def on_success(self):
        """Record successful call: reset failures, state=CLOSED."""
        self.redis.set(self.KEY_STATE, STATE_CLOSED)
        self.redis.set(self.KEY_FAILURES, 0)

    def on_failure(self):
        """Record failed call: increment failures, open if >= threshold."""
        failures = self.redis.incr(self.KEY_FAILURES)
        if failures >= self.failure_threshold:
            self.redis.set(self.KEY_STATE, STATE_OPEN)
            self.redis.set(self.KEY_OPENED_AT, str(time.time()))
            logger.warning("Circuit breaker -> OPEN (failures=%d)", failures)
