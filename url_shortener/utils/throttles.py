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
    """Per account: many IPs together can't keep guessing one password.

    Only failed logins count (see ``record_failure``); a success clears them.
    """

    scope = "login_email"

    def throttle_success(self) -> bool:
        """Checked here, counted after the password check."""
        return True

    def record_failure(self, request: Request, view: Any) -> None:
        """One more wrong password for this email."""
        key = self.get_cache_key(request, view)
        _, seconds = self.parse_rate(self.rate)
        if key is None or seconds is None:
            return
        now = self.timer()
        recent = [t for t in self.cache.get(key, []) if t > now - seconds]
        self.cache.set(key, [now, *recent], seconds)

    def reset(self, request: Request, view: Any) -> None:
        """Right password: earlier failures no longer count."""
        key = self.get_cache_key(request, view)
        if key is not None:
            self.cache.delete(key)

    def get_cache_key(self, request: Request, view: Any) -> str | None:
        """The lowercased email; no email → not counted (the serializer says 400)."""
        email = str(request.data.get("email", "")).strip().lower()
        if not email:
            return None
        return self.cache_format % {"scope": self.scope, "ident": email}
