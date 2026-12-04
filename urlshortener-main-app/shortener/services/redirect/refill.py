"""Cache stampede guard: one request reads the database, the rest wait for the cache."""

import time

from django.core.cache import cache
from rest_framework.exceptions import NotFound

from shortener.cache import MISSING, CachedURL, get_cached, set_cached
from shortener.services.redirect.database import from_database
from url_shortener.network.circuit_breaker import call_cache

LOCK_TIMEOUT = 5  # seconds
WAIT = 0.05  # seconds between cache checks while another request refills
TRIES = 20  # about 1 s of waiting


def refill_once(value: str) -> CachedURL:
    """On a cache miss, only the request holding the lock reads the database."""
    lock = f"lock:url:{value}"
    got_lock = call_cache(lambda: cache.add(lock, 1, LOCK_TIMEOUT), True)
    if not got_lock:
        for _ in range(TRIES):
            time.sleep(WAIT)
            cached = get_cached(value)
            if cached == MISSING:
                raise NotFound("Short code not found.")
            if cached is not None:
                return cached
    try:
        short_url = from_database(value)
        set_cached(value, short_url)
        return {"id": short_url.pk, "original_url": str(short_url.original_url)}
    finally:
        if got_lock:
            call_cache(lambda: cache.delete(lock), None)
