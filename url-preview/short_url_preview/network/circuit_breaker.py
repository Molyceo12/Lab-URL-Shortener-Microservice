"""A circuit breaker any code can use; state in Redis, shared by every worker."""

from collections.abc import Callable
from typing import Any, TypeVar

import pybreaker
from django.conf import settings
from redis import Redis
from redis.exceptions import RedisError

_T = TypeVar("_T")

redis_client = Redis.from_url(
    settings.REDIS_URL,
    socket_timeout=settings.REDIS_TIMEOUT,
    socket_connect_timeout=settings.REDIS_TIMEOUT,
)


class SharedBreaker:
    """Built on first call; open while Redis is down."""

    def __init__(
        self,
        name: str,
        fail_max: int = 1,
        cooldown: float = 30.0,
        ignore: Callable[[BaseException], bool] | None = None,
    ) -> None:
        """``ignore(exc)`` → ``True``: that error isn't counted as a failure."""
        self.name = name
        self.fail_max = fail_max
        self.cooldown = cooldown
        self.ignore = ignore
        self._breaker: pybreaker.CircuitBreaker | None = None

    def call(self, func: Callable[..., _T], *args: Any, **kwargs: Any) -> _T:
        """Run *func* through the breaker; raises ``CircuitBreakerError`` when open."""
        try:
            redis_client.ping()
        except RedisError:
            raise pybreaker.CircuitBreakerError("Redis is down") from None
        if self._breaker is None:
            self._breaker = pybreaker.CircuitBreaker(
                fail_max=self.fail_max,
                reset_timeout=self.cooldown,
                exclude=[self.ignore] if self.ignore else [],
                state_storage=pybreaker.CircuitRedisStorage(
                    pybreaker.STATE_CLOSED, redis_client, namespace=self.name
                ),
                name=self.name,
            )
        return self._breaker.call(func, *args, **kwargs)
