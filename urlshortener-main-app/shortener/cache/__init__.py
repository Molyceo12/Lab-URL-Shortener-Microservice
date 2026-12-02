"""Cache package for short URL lookups."""

import pybreaker

from url_shortener.network.circuit_breaker import (
    breaker,
    build_breaker,
    call_cache,
    is_open,
    reset,
    trip,
)

from .forget import forget_url
from .keys import MAX_TTL, MISSING, CachedURL, ttl_for
from .store import get_cached, set_cached, set_missing

__all__ = [
    "CircuitBreaker",
    "MAX_TTL",
    "MISSING",
    "CachedURL",
    "build_breaker",
    "breaker",
    "call_cache",
    "forget_url",
    "get_cached",
    "is_open",
    "reset",
    "set_cached",
    "set_missing",
    "trip",
    "ttl_for",
]

CircuitBreaker = pybreaker.CircuitBreaker
