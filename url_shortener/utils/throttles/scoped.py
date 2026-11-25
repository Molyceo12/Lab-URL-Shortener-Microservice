"""Per-IP limit for views with a ``throttle_scope``."""

from rest_framework.throttling import ScopedRateThrottle

from url_shortener.utils.throttles.base import MinutesThrottleMixin


class ScopedMinutesThrottle(MinutesThrottleMixin, ScopedRateThrottle):
    """Per IP, for views with a ``throttle_scope``."""
