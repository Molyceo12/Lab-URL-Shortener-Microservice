"""Read and write one short URL in Redis."""

from typing import Literal

from django.core.cache import cache

from shortener.cache.keys import MISSING, MISSING_TTL, CachedURL, cache_key, ttl_for
from shortener.models import ShortURL


def get_cached(value: str) -> CachedURL | Literal["missing"] | None:
    """The cached URL, ``MISSING`` for an unknown code, or ``None`` on a miss."""
    found: CachedURL | Literal["missing"] | None = cache.get(cache_key(value))
    return found


def set_cached(value: str, url: ShortURL) -> None:
    """Cache ``url`` under the code or alias asked for; skip it if already expired."""
    ttl = ttl_for(url)
    if ttl > 0:
        entry: CachedURL = {"id": url.pk, "original_url": str(url.original_url)}
        cache.set(cache_key(value), entry, ttl)


def set_missing(value: str) -> None:
    """Remember for ``MISSING_TTL`` seconds that no URL has this code or alias."""
    cache.set(cache_key(value), MISSING, MISSING_TTL)
