"""A breaker shared by every worker: its state lives in Redis."""

from collections.abc import Callable
from typing import Any, TypeVar

import pybreaker
from django_redis import get_redis_connection
from redis.exceptions import RedisError

from .core import is_open, trip
from .factory import DEFAULT_COOLDOWN, build_breaker

_T = TypeVar("_T")


class SharedBreaker:
    """Built on first call; skipped (call goes straight through) while Redis is down."""

    def __init__(
        self, name: str, fail_max: int = 1, cooldown: float = DEFAULT_COOLDOWN
    ) -> None:
        """Settings only: Redis isn't touched until the first call."""
        self.name = name
        self.fail_max = fail_max
        self.cooldown = cooldown
        self._breaker: pybreaker.CircuitBreaker | None = None

    def _build(self) -> pybreaker.CircuitBreaker:
        """The pybreaker breaker, its state stored in Redis under ``name``."""
        if self._breaker is None:
            storage = pybreaker.CircuitRedisStorage(
                pybreaker.STATE_CLOSED,
                get_redis_connection("default"),
                namespace=self.name,
            )
            self._breaker = build_breaker(
                self.name, self.cooldown, self.fail_max, storage
            )
        return self._breaker

    def call(self, func: Callable[..., _T], *args: Any, **kwargs: Any) -> _T:
        """Run *func* through the breaker; raises ``CircuitBreakerError`` when open."""
        if is_open():
            return func(*args, **kwargs)
        try:
            circuit = self._build()
        except RedisError:
            trip()
            return func(*args, **kwargs)
        return circuit.call(func, *args, **kwargs)
