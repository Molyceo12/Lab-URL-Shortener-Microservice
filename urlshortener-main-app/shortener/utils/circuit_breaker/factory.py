"""Circuit-breaker factory."""

import pybreaker

from .listner import LogListener

DEFAULT_COOLDOWN: float = 30.0


def build_breaker(
    name: str = "default",
    cooldown: float = DEFAULT_COOLDOWN,
) -> pybreaker.CircuitBreaker:
    """Create a circuit breaker for any service."""
    return pybreaker.CircuitBreaker(
        fail_max=1,
        reset_timeout=cooldown,
        listeners=[LogListener()],
        name=name,
    )
