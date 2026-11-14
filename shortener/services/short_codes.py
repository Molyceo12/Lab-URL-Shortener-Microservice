"""Create short URLs with unique short codes, and set their tags."""

import string
from collections.abc import Iterable
from typing import Any

from django.db import IntegrityError, transaction
from sqids import Sqids

from shortener.models import ShortURL, Tag

CODE_LENGTH = 7
_SQIDS = Sqids(alphabet=string.ascii_letters + string.digits, min_length=CODE_LENGTH)


def code_for(pk: int) -> str:
    """The row's ID scrambled by Sqids: unique because the ID is."""
    return str(_SQIDS.encode([pk]))


@transaction.atomic
def create_short_url(
    original_url: str, *, owner: Any = None, tags: Iterable[str] = (), **details: Any
) -> ShortURL:
    """Save a long URL; an owner who already has it gets their row back.

    Its clicks then aren't split. A new alias replaces the old one, and a new
    row's code comes from its ID, so codes never clash.
    """
    try:
        with transaction.atomic():
            url = ShortURL.objects.create(
                original_url=original_url, owner=owner, **details
            )
    except IntegrityError:
        url = ShortURL.objects.get(owner=owner, original_url=original_url)
        if details.get("custom_alias"):
            url.custom_alias = details["custom_alias"]
            url.save(update_fields=["custom_alias", "updated_at"])
        return url
    url.short_code = code_for(url.pk)
    url.save(update_fields=["short_code"])
    if tags:
        set_tags(url, tags)
    return url


def set_tags(short_url: ShortURL, names: Iterable[str]) -> None:
    """Replace the URL's tags; a name that doesn't exist yet becomes a new tag."""
    tags = [Tag.objects.get_or_create(name=name.strip().lower())[0] for name in names]
    short_url.tags.set(tags)
