"""Thread-safe circuit-breaker core."""

from collections.abc import Callable
from typing import TypeVar

import pybreaker

from .factory import build_breaker

_T = TypeVar("_T")

breaker = build_breaker()


def reset() -> None:
    """Close the circuit breaker and clear its failure counter."""
    breaker.close()


def is_open() -> bool:
    """Return True when the circuit is open."""
    return breaker.current_state == pybreaker.STATE_OPEN


def trip() -> None:
    """Open the circuit breaker."""
    breaker.open()


def call_cache(action: Callable[[], _T], default: _T) -> _T:
    """Run *action* through the breaker; return *default* on failure."""
    try:
        return breaker.call(action)
    except pybreaker.CircuitBreakerError:
        return default
