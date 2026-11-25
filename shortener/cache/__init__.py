"""Short URL lookups kept in Redis (keys ``url:<code or alias>``), so a redirect
can skip the database; every Redis call for short URLs goes through here."""

from shortener.cache.forget import forget_url
from shortener.cache.keys import MAX_TTL, MISSING, CachedURL, ttl_for
from shortener.cache.store import get_cached, set_cached, set_missing

__all__ = [
    "MAX_TTL",
    "MISSING",
    "CachedURL",
    "forget_url",
    "get_cached",
    "set_cached",
    "set_missing",
    "ttl_for",
]
