"""GPS Tracking Patterns - Production patterns for fleet tracking integration."""

from .adaptive_polling import get_imeis_to_poll
from .circuit_breaker import RedisCircuitBreaker
from .exceptions import CircuitBreakerOpenError, ProviderAPIError, RateLimitExceededError
from .gps_provider import GPSPosition, GPSProvider
from .track_utils import compute_trip_summary, haversine
from .tracksolid_adapter import TracksolidAdapter
from .tracksolid_auth import TracksolidAuth

__all__ = [
    "CircuitBreakerOpenError",
    "GPSPosition",
    "GPSProvider",
    "ProviderAPIError",
    "RateLimitExceededError",
    "RedisCircuitBreaker",
    "TracksolidAdapter",
    "TracksolidAuth",
    "compute_trip_summary",
    "get_imeis_to_poll",
    "haversine",
]
