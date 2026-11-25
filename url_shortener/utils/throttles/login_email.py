"""Per-email login limit: counts wrong passwords only."""

from typing import Any

from rest_framework.request import Request

from url_shortener.utils.throttles.base import MinutesThrottleMixin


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
