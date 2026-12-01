"""Shared base: ``"5/3min"`` periods and a Redis cache that fails closed."""

import string
from typing import Any, cast

from django.core.cache import caches
from django.utils.connection import ConnectionProxy
from django_redis.cache import RedisCache
from django_redis.exceptions import ConnectionInterrupted
from redis.exceptions import RedisError
from rest_framework.request import Request
from rest_framework.settings import api_settings
from rest_framework.throttling import SimpleRateThrottle

from url_shortener.exceptions import ServiceUnavailable

SECONDS = {"s": 1, "m": 60, "h": 3600, "d": 86400}

_INCR_EXPIRE_LUA = """
local count = redis.call('INCR', KEYS[1])
if count == 1 then
    redis.call('EXPIRE', KEYS[1], ARGV[1])
end
return count
"""


class MinutesThrottleMixin(SimpleRateThrottle):  # pylint: disable=abstract-method
    """``5/3min`` periods; Redis down → ``503``, never an open door."""

    throttle_scope: str | None = None

    # Unlike ``default``, the ``throttle`` cache doesn't hide Redis errors.
    cache = cast(RedisCache, ConnectionProxy(caches, "throttle"))

    def get_rate(self) -> str | None:
        """Resolve the rate from ``self.rate`` or ``DEFAULT_THROTTLE_RATES[scope]``."""
        rate = getattr(self, "rate", None)
        scope = getattr(self, "throttle_scope", None)
        if rate is None and scope:
            try:
                rate_val = api_settings.DEFAULT_THROTTLE_RATES[scope]
                return str(rate_val) if rate_val is not None else None
            except KeyError:
                return None
        return rate

    def parse_rate(self, rate: str | None) -> tuple[int, int] | tuple[None, None]:
        """``"5/3min"`` → ``(5, 180)``; ``"5/min"`` → ``(5, 60)``."""
        if rate is None:
            return (None, None)
        num, period = rate.split("/")
        unit = period.lstrip(string.digits)
        count = int(period.removesuffix(unit) or 1)
        return int(num), count * SECONDS[unit[0]]

    def _atomic_incr(self, key: str, seconds: int) -> int:
        """Atomically increment ``key`` and set its expiry on first hit."""
        client = self.cache.client.get_client(write=True)
        return cast(int, client.eval(_INCR_EXPIRE_LUA, 1, key, seconds))

    def allow_request(self, request: Request, view: Any) -> bool:
        """Increment the counter atomically; can't reach Redis → ``503``."""
        rate = self.get_rate()
        if rate is None:
            return True
        parsed = self.parse_rate(rate)
        if parsed[0] is None or parsed[1] is None:
            return True
        self.num_requests, self.duration = parsed
        self.key = self.get_cache_key(request, view)
        if self.key is None:
            return True
        try:
            count = self._atomic_incr(self.key, self.duration)
        except (ConnectionInterrupted, RedisError):
            raise ServiceUnavailable() from None
        if count > self.num_requests:
            return self.throttle_failure()
        return True
