"""Circuit-breaker factory."""

import pybreaker

from .listner import LogListener

DEFAULT_COOLDOWN: float = 30.0


def build_breaker(
    name: str = "default",
    cooldown: float = DEFAULT_COOLDOWN,
    fail_max: int = 1,
    storage: pybreaker.CircuitBreakerStorage | None = None,
) -> pybreaker.CircuitBreaker:
    """A breaker that opens after ``fail_max`` failures; state in memory by default."""
    return pybreaker.CircuitBreaker(
        fail_max=fail_max,
        reset_timeout=cooldown,
        listeners=[LogListener()],
        name=name,
        state_storage=storage,
    )
