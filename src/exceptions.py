"""Exceptions for GPS tracking patterns."""


class CircuitBreakerOpenError(Exception):
    """Raised when circuit breaker is open and calls are blocked."""


class ProviderAPIError(Exception):
    """Raised when the GPS provider API returns an error."""

    def __init__(self, message: str, code: int = 0, response: dict | None = None):
        self.code = code
        self.response = response or {}
        super().__init__(message)


class RateLimitExceededError(Exception):
    """Raised when the GPS provider rate-limits the request."""
