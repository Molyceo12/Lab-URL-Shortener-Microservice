"""Delete short URL keys from Redis after a change is committed."""

from django.core.cache import cache
from django.db import transaction

from shortener.models import ShortURL
from shortener.services.cache.keys import cache_key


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
