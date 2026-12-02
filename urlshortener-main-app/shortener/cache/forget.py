"""Delete short URL keys from Redis after a change is committed."""

from django.core.cache import cache
from django.db import transaction

from shortener.cache.keys import cache_key
from url_shortener.network.circuit_breaker import call_cache


def forget(*values: str | None) -> None:
    """Delete the keys of these codes and aliases (``None`` is skipped)."""
    keys = [cache_key(value) for value in values if value]
    if keys:
        call_cache(lambda: cache.delete_many(keys), None)


def forget_url(*values: str | None) -> None:
    """Forget a URL's code and aliases once the transaction commits.

    Earlier, a redirect could re-cache the old row before the change is saved.
    """
    transaction.on_commit(lambda: forget(*values))
