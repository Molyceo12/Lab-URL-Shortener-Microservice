"""Short URL lookups kept in Redis, so a redirect can skip the database.

Keys are ``url:<code or alias>``; every Redis call for short URLs goes through here.
"""

from typing import TypedDict

from django.core.cache import cache
from django.db import transaction
from django.db.models import QuerySet
from django.utils import timezone

from shortener.models import ShortURL

MAX_TTL = 24 * 60 * 60


class CachedURL(TypedDict):
    """What a redirect needs: where to go, and the id the click is saved under."""

    id: int
    original_url: str


def cache_key(value: str) -> str:
    """The Redis key for a short code or alias."""
    return f"url:{value}"


def ttl_for(url: ShortURL) -> int:
    """Seconds to keep ``url``: one day, or less so the key dies when the URL expires.

    Rounded down, so a cached URL is never past ``expires_at``.
    """
    if url.expires_at is None:
        return MAX_TTL
    return min(MAX_TTL, int((url.expires_at - timezone.now()).total_seconds()))


def get_cached(value: str) -> CachedURL | None:
    """The cached URL for a code or alias, or ``None`` on a miss."""
    found: CachedURL | None = cache.get(cache_key(value))
    return found


def set_cached(value: str, url: ShortURL) -> None:
    """Cache ``url`` under the code or alias asked for; skip it if already expired."""
    ttl = ttl_for(url)
    if ttl > 0:
        entry: CachedURL = {"id": url.pk, "original_url": str(url.original_url)}
        cache.set(cache_key(value), entry, ttl)


def forget(*values: str | None) -> None:
    """Delete the keys of these codes and aliases (``None`` is skipped)."""
    keys = [cache_key(value) for value in values if value]
    if keys:
        cache.delete_many(keys)


def forget_url(url: ShortURL, old_alias: str | None = None) -> None:
    """Forget ``url`` (and its previous alias) once the transaction commits.

    Earlier, a redirect could re-cache the old row before the change is saved.
    """
    values = (url.short_code, url.custom_alias, old_alias)
    transaction.on_commit(lambda: forget(*values))


def forget_urls(urls: QuerySet[ShortURL]) -> None:
    """Forget every URL in ``urls`` once the transaction commits.

    For bulk ``.update()`` / ``.delete()``, which skip the signals. Call it before
    the bulk change: the codes are read now, while the filter still matches.
    """
    values = [
        value
        for pair in urls.values_list("short_code", "custom_alias")
        for value in pair
    ]
    transaction.on_commit(lambda: forget(*values))
