"""Example: Redis circuit breaker protecting an external API."""

import sys
import os

import redis

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.circuit_breaker import RedisCircuitBreaker
from src.exceptions import CircuitBreakerOpenError


def main():
    r = redis.Redis(host="localhost", port=6379, db=0)

    cb = RedisCircuitBreaker(
        r,
        failure_threshold=3,
        recovery_timeout=30,
        key_prefix="example:cb",
    )

    print(f"State: {cb.get_state()}")

    # Simulate failures
    for i in range(3):
        cb.on_failure()
        print(f"Failure {i + 1}: state={cb.get_state()}")

    # Next call should be blocked
    try:
        cb.before_call()
    except CircuitBreakerOpenError as e:
        print(f"Blocked: {e}")

    # Reset
    cb.on_success()
    print(f"After success: state={cb.get_state()}")


if __name__ == "__main__":
    main()
