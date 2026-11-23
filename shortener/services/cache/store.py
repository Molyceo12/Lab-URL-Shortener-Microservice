"""Read and write one short URL in Redis."""

from django.core.cache import cache

from shortener.models import ShortURL
from shortener.services.cache.keys import CachedURL, cache_key, ttl_for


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
