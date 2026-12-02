"""Clear a short URL's cache keys when a change affects its redirect.

Signals catch every ``save()`` / ``delete()``: the API, admin, cascades, the shell.
Bulk ``.update()`` / ``.delete()`` skip them and must clear the keys themselves.
"""

import logging
from typing import Any

from django.db import transaction
from django.db.models.signals import post_delete, post_save, pre_save
from django.dispatch import receiver
from kombu.exceptions import OperationalError

from shortener.cache import forget_url
from shortener.models import ShortURL
from shortener.tasks import forget_again_task
from url_shortener.network.circuit_breaker import is_open, trip

logger = logging.getLogger(__name__)

# Only these change where or whether a redirect goes; title, tags... don't.
# short_code too: a new URL gets its code in a second save, which must clear "missing".
REDIRECT_FIELDS = (
    "short_code",
    "original_url",
    "custom_alias",
    "is_active",
    "expires_at",
)
FORGET_AGAIN_AFTER = 5


def _forget(*values: str | None) -> None:
    """Drop the keys on commit, and again ``FORGET_AGAIN_AFTER`` seconds later."""
    forget_url(*values)
    transaction.on_commit(lambda: _forget_again(*values))


def _forget_again(*values: str | None) -> None:
    """Queue the second delete; with the broker down only the TTL is left."""
    if is_open():
        logger.warning("Second cache delete skipped: Redis circuit open")
        return
    try:
        forget_again_task.apply_async(values, countdown=FORGET_AGAIN_AFTER, retry=False)
    except OperationalError:
        trip()
        logger.warning("Second cache delete skipped: broker unreachable")


@receiver(pre_save, sender=ShortURL)
def compare_redirect_fields(instance: ShortURL, **_: Any) -> None:
    """Read the saved row first: did a redirect field change, and what was the alias?"""
    # New URL: its code or alias may be cached as missing.
    instance.redirect_changed = instance.pk is None
    if instance.pk is None:
        return
    old = ShortURL.objects.filter(pk=instance.pk).values(*REDIRECT_FIELDS).first()
    if old is None:
        return
    instance.old_alias = old["custom_alias"]
    instance.redirect_changed = any(
        old[field] != getattr(instance, field) for field in REDIRECT_FIELDS
    )


@receiver(post_save, sender=ShortURL)
def forget_saved(instance: ShortURL, **_: Any) -> None:
    """New URL or a redirect field changed: drop the code's and both aliases' keys."""
    if instance.redirect_changed:
        _forget(instance.short_code, instance.old_alias, instance.custom_alias)


@receiver(post_delete, sender=ShortURL)
def forget_deleted(instance: ShortURL, **_: Any) -> None:
    """The row is gone: drop its keys."""
    _forget(instance.short_code, instance.custom_alias)
