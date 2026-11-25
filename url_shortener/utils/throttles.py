"""Rate limits: periods like ``"5/3min"``, counts in their own Redis cache that
fails closed, and a per-email login limit."""

import string
from typing import Any, cast

from django.core.cache import BaseCache, caches
from django.utils.connection import ConnectionProxy
from django_redis.exceptions import ConnectionInterrupted
from redis.exceptions import RedisError
from rest_framework.request import Request
from rest_framework.throttling import ScopedRateThrottle, SimpleRateThrottle

from url_shortener.exceptions import ServiceUnavailable

SECONDS = {"s": 1, "m": 60, "h": 3600, "d": 86400}


class MinutesThrottleMixin(SimpleRateThrottle):  # pylint: disable=abstract-method
    """``5/3min`` periods; Redis down → ``503``, never an open door."""

    # Unlike ``default``, the ``throttle`` cache doesn't hide Redis errors.
    cache = cast(BaseCache, ConnectionProxy(caches, "throttle"))

    def parse_rate(self, rate: str | None) -> tuple[int | None, int | None]:
        """``"5/3min"`` → ``(5, 180)``; ``"5/min"`` → ``(5, 60)``."""
        if rate is None:
            return (None, None)
        num, period = rate.split("/")
        unit = period.lstrip(string.digits)
        count = int(period.removesuffix(unit) or 1)
        return int(num), count * SECONDS[unit[0]]

    def allow_request(self, request: Request, view: Any) -> bool:
        """Count the call; can't reach Redis → ``503``."""
        try:
            return super().allow_request(request, view)
        except (ConnectionInterrupted, RedisError):
            raise ServiceUnavailable() from None


class ScopedMinutesThrottle(MinutesThrottleMixin, ScopedRateThrottle):
    """Per IP, for views with a ``throttle_scope``."""


class LoginEmailThrottle(MinutesThrottleMixin):
    """Per account: many IPs together can't keep guessing one password."""

    scope = "login_email"

    def get_cache_key(self, request: Request, view: Any) -> str | None:
        """The lowercased email; no email → not counted (the serializer says 400)."""
        email = str(request.data.get("email", "")).strip().lower()
        if not email:
            return None
        return self.cache_format % {"scope": self.scope, "ident": email}
