"""Clear a short URL's cache keys whenever its row is saved or deleted.

Signals catch every ``save()`` / ``delete()``: the API, admin, cascades, the shell.
Bulk ``.update()`` / ``.delete()`` skip them and must call ``forget_urls``.
"""

from typing import Any

from django.db.models.signals import post_delete, post_save, pre_save
from django.dispatch import receiver

from shortener.models import ShortURL
from shortener.services.cache import forget_url


@receiver(pre_save, sender=ShortURL)
def remember_old_alias(instance: ShortURL, update_fields: Any, **_: Any) -> None:
    """Read the alias before this save, so a renamed alias is forgotten too."""
    if instance.pk is None or (update_fields and "custom_alias" not in update_fields):
        return
    instance.old_alias = (
        ShortURL.objects.filter(pk=instance.pk)
        .values_list("custom_alias", flat=True)
        .first()
    )


@receiver(post_save, sender=ShortURL)
def forget_saved(instance: ShortURL, **_: Any) -> None:
    """The row changed: drop its keys (and the old alias)."""
    forget_url(instance, instance.old_alias)


@receiver(post_delete, sender=ShortURL)
def forget_deleted(instance: ShortURL, **_: Any) -> None:
    """The row is gone: drop its keys."""
    forget_url(instance)
