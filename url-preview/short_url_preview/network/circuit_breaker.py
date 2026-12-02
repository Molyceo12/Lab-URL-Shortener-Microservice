"""One circuit breaker per target domain; state in Redis, shared by every worker."""

from collections.abc import Callable
from functools import lru_cache
from typing import Any, TypeVar
from urllib.parse import urlparse

import pybreaker
from django.conf import settings
from redis import Redis
from redis.exceptions import RedisError

from preview_app.exceptions import DomainUnavailable, is_transient

_T = TypeVar("_T")

redis_client = Redis.from_url(
    settings.REDIS_URL,
    socket_timeout=settings.REDIS_TIMEOUT,
    socket_connect_timeout=settings.REDIS_TIMEOUT,
)

# In memory: it guards Redis itself, so it can't be stored there.
redis_breaker = pybreaker.CircuitBreaker(
    fail_max=1, reset_timeout=settings.REDIS_COOLDOWN, name="redis"
)


@lru_cache(maxsize=1024)
def domain_breaker(host: str) -> pybreaker.CircuitBreaker:
    """The breaker for ``host``; only transient failures count."""
    storage = pybreaker.CircuitRedisStorage(
        pybreaker.STATE_CLOSED, redis_client, namespace=f"preview:{host}"
    )
    return pybreaker.CircuitBreaker(
        fail_max=settings.BREAKER_FAIL_MAX,
        reset_timeout=settings.BREAKER_COOLDOWN,
        state_storage=storage,
        exclude=[lambda exc: not is_transient(exc)],
        name=host,
    )


def _redis_up() -> bool:
    """Ping Redis through its breaker; ``False`` while it's down."""
    try:
        redis_breaker.call(redis_client.ping)
    except (pybreaker.CircuitBreakerError, RedisError):
        return False
    return True


def call_for_domain(url: str, func: Callable[..., _T], *args: Any, **kwargs: Any) -> _T:
    """Run *func* through *url*'s domain breaker; open → ``DomainUnavailable``."""
    if not _redis_up():
        return func(*args, **kwargs)
    circuit = domain_breaker(urlparse(url).hostname or "")
    try:
        return circuit.call(func, *args, **kwargs)
    except pybreaker.CircuitBreakerError:
        raise DomainUnavailable() from None
