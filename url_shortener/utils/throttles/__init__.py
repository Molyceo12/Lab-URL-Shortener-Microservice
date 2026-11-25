"""Rate limits: periods like ``"5/3min"``, counts in their own Redis cache that
fails closed, and a per-email login limit."""

from url_shortener.utils.throttles.base import MinutesThrottleMixin
from url_shortener.utils.throttles.login_email import LoginEmailThrottle
from url_shortener.utils.throttles.scoped import ScopedMinutesThrottle

__all__ = ["LoginEmailThrottle", "MinutesThrottleMixin", "ScopedMinutesThrottle"]
