"""Create short URLs with unique short codes, and set their tags."""

import string
from collections.abc import Iterable
from typing import Any

from django.db import IntegrityError, transaction
from sqids import Sqids

from shortener.models import ShortURL, Tag
from shortener.utils.messages import ALIAS_TAKEN
from shortener.validations.tier import check_active_limit
from url_shortener.exceptions import Conflict

CODE_LENGTH = 7
_SQIDS = Sqids(alphabet=string.ascii_letters + string.digits, min_length=CODE_LENGTH)


def code_for(pk: int) -> str:
    """The row's ID scrambled by Sqids: unique because the ID is."""
    return str(_SQIDS.encode([pk]))


@transaction.atomic
def create_short_url(
    original_url: str, *, owner: Any, tags: Iterable[str] = (), **details: Any
) -> ShortURL:
    """Save a long URL; an owner who already has it gets their row back.

    Its clicks then aren't split. A new alias replaces the old one, and a new
    row's code comes from its ID, so codes never clash.
    """
    check_active_limit(owner, None, details.get("is_active"))
    try:
        with transaction.atomic():
            url = ShortURL.objects.create(
                original_url=original_url, owner=owner, **details
            )
    except IntegrityError:
        own: ShortURL | None = ShortURL.objects.filter(
            owner=owner, original_url=original_url
        ).first()
        # Not the owner's long URL, so the clash was the alias another request took.
        if own is None:
            raise Conflict(ALIAS_TAKEN) from None
        url = own
        if details.get("custom_alias"):
            url.custom_alias = details["custom_alias"]
            try:
                with transaction.atomic():
                    url.save(update_fields=["custom_alias", "updated_at"])
            except IntegrityError:
                raise Conflict(ALIAS_TAKEN) from None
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
