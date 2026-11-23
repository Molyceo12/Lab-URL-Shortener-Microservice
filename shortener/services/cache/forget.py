"""Delete short URL keys from Redis after a change is committed."""

from django.core.cache import cache
from django.db import transaction

from shortener.services.cache.keys import cache_key


def forget(*values: str | None) -> None:
    """Delete the keys of these codes and aliases (``None`` is skipped)."""
    keys = [cache_key(value) for value in values if value]
    if keys:
        cache.delete_many(keys)


def forget_url(short_code: str | None, alias: str | None) -> None:
    """Forget a URL's code and saved alias once the transaction commits.

    Earlier, a redirect could re-cache the old row before the change is saved.
    """
    transaction.on_commit(lambda: forget(short_code, alias))
