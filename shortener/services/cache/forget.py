"""Delete short URL keys from Redis after a change is committed."""

from django.core.cache import cache
from django.db import transaction
from django.db.models import QuerySet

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
