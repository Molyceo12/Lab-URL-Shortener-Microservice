"""Short URL lookups kept in Redis (keys ``url:<code or alias>``), so a redirect
can skip the database; every Redis call for short URLs goes through here."""

from shortener.services.cache.forget import forget_url, forget_urls
from shortener.services.cache.keys import MAX_TTL, CachedURL, ttl_for
from shortener.services.cache.store import get_cached, set_cached

__all__ = [
    "MAX_TTL",
    "CachedURL",
    "forget_url",
    "forget_urls",
    "get_cached",
    "set_cached",
    "ttl_for",
]
