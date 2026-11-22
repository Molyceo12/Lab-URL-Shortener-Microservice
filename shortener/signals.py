"""Clear a short URL's cache keys when a change affects its redirect.

Signals catch every ``save()`` / ``delete()``: the API, admin, cascades, the shell.
Bulk ``.update()`` / ``.delete()`` skip them and must call ``forget_urls``.
"""

from typing import Any

from django.db.models.signals import post_delete, post_save, pre_save
from django.dispatch import receiver

from shortener.models import ShortURL
from shortener.services.cache import forget_url

# Only these change where or whether a redirect goes; title, tags... don't.
REDIRECT_FIELDS = ("original_url", "custom_alias", "is_active", "expires_at")


@receiver(pre_save, sender=ShortURL)
def compare_redirect_fields(instance: ShortURL, update_fields: Any, **_: Any) -> None:
    """Read the saved row first: did a redirect field change, and what was the alias?"""
    instance.redirect_changed = False
    if instance.pk is None or (
        update_fields and not set(update_fields) & set(REDIRECT_FIELDS)
    ):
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
    """A redirect field changed: drop its keys (and the old alias)."""
    if instance.redirect_changed:
        forget_url(instance, instance.old_alias)


@receiver(post_delete, sender=ShortURL)
def forget_deleted(instance: ShortURL, **_: Any) -> None:
    """The row is gone: drop its keys."""
    forget_url(instance)
