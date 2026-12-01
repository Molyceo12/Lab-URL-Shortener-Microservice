"""Per-email login limit: counts wrong passwords only."""

from django_redis.exceptions import ConnectionInterrupted
from redis.exceptions import RedisError
from rest_framework.request import Request

from url_shortener.exceptions import ServiceUnavailable
from url_shortener.utils.throttles.base import MinutesThrottleMixin


class LoginEmailThrottle(MinutesThrottleMixin):
    """Per account with two counters:

    - per (IP, email):   5 wrong passwords per 10 min  (one IP can't lock an account)
    - per email globally: 20 wrong passwords per 10 min  (IP rotation can't evade)
    A success clears both.
    """

    scope = "login_email"

    def throttle_success(self) -> bool:
        """Checked here, counted after the password check."""
        return True

    def allow_request(self, request: Request, _view: object) -> bool:
        """Check both counters without incrementing on success."""
        if self.get_rate() is None:
            return True
        email = str(request.data.get("email", "")).strip().lower()
        if not email:
            return True
        ip = request.META.get("REMOTE_ADDR") or "unknown"
        ip_email_key = self.cache_format % {
            "scope": self.scope,
            "ident": f"{ip}:{email}",
        }
        email_key = self.cache_format % {
            "scope": self.scope + "_global",
            "ident": email,
        }
        try:
            per_ip = self.cache.get(ip_email_key)
            per_email = self.cache.get(email_key)
            if (per_ip is not None and int(per_ip) >= 5) or (
                per_email is not None and int(per_email) >= 20
            ):
                return self.throttle_failure()
        except (ConnectionInterrupted, RedisError):
            raise ServiceUnavailable() from None
        return True

    def record_failure(self, request: Request, _view: object) -> None:
        """Count one wrong password under both counters."""
        email = str(request.data.get("email", "")).strip().lower()
        if not email:
            return
        ip = request.META.get("REMOTE_ADDR") or "unknown"

        # Per (IP, email): 5 wrong passwords per 10 min.
        ip_email_key = self.cache_format % {
            "scope": self.scope,
            "ident": f"{ip}:{email}",
        }
        self._atomic_incr(ip_email_key, 600)

        # Per email globally: 20 wrong passwords per 10 min.
        email_key = self.cache_format % {
            "scope": self.scope + "_global",
            "ident": email,
        }
        self._atomic_incr(email_key, 600)

    def reset(self, request: Request, _view: object) -> None:
        """Right password: earlier failures no longer count."""
        email = str(request.data.get("email", "")).strip().lower()
        if not email:
            return
        ip = request.META.get("REMOTE_ADDR") or "unknown"

        self.cache.delete(
            self.cache_format % {"scope": self.scope, "ident": f"{ip}:{email}"}
        )
        self.cache.delete(
            self.cache_format % {"scope": self.scope + "_global", "ident": email}
        )

    def get_cache_key(self, request: Request, _view: object) -> str | None:
        """The lowercased email; no email → not counted (the serializer says 400)."""
        email = str(request.data.get("email", "")).strip().lower()
        if not email:
            return None
        return self.cache_format % {"scope": self.scope, "ident": email}
