"""Redis key names and how long a short URL stays cached."""

from typing import Literal, TypedDict

from django.utils import timezone

from shortener.models import ShortURL

# Short: a redirect racing an update can cache the old address until then.
MAX_TTL = 60 * 60
# Unknown codes are cached briefly, so repeats of one fake code skip the database.
MISSING: Literal["missing"] = "missing"
MISSING_TTL = 60


class CachedURL(TypedDict):
    """What a redirect needs: where to go, and the id the click is saved under."""

    id: int
    original_url: str


def cache_key(value: str) -> str:
    """The Redis key for a short code or alias."""
    return f"url:{value}"


def ttl_for(url: ShortURL) -> int:
    """Seconds to keep ``url``: one hour, or less so the key dies when the URL expires.

    Rounded down, so a cached URL is never past ``expires_at``.
    """
    if url.expires_at is None:
        return MAX_TTL
    return min(MAX_TTL, int((url.expires_at - timezone.now()).total_seconds()))
