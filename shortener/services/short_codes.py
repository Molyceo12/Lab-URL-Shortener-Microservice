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
    """Save a long URL; an owner who already has it gets that row, updated.

    One row per long URL keeps its clicks together, so the details sent (title,
    alias, expiry, tags...) are saved on it. A new row's code comes from its ID,
    so codes never clash.
    """
    own = _owners_row(owner, original_url)
    if own is not None:
        return _resubmit(own, tags, details)
    check_active_limit(owner, None, details.get("is_active", True))
    try:
        with transaction.atomic():
            url = ShortURL.objects.create(
                original_url=original_url, owner=owner, **details
            )
    except IntegrityError:
        # Another request saved this long URL first, or took the alias.
        own = _owners_row(owner, original_url)
        if own is None:
            raise Conflict(ALIAS_TAKEN) from None
        return _resubmit(own, tags, details)
    url.short_code = code_for(url.pk)
    url.save(update_fields=["short_code"])
    if tags:
        set_tags(url, tags)
    return url


def _owners_row(owner: Any, original_url: str) -> ShortURL | None:
    """The owner's row for this long URL, if there is one."""
    row: ShortURL | None = ShortURL.objects.filter(
        owner=owner, original_url=original_url
    ).first()
    return row


def _resubmit(url: ShortURL, tags: Iterable[str], details: dict[str, Any]) -> ShortURL:
    """Save the details sent on the owner's existing row; mark it as resubmitted."""
    check_active_limit(url.owner, url, details.get("is_active", url.is_active))
    for field, value in details.items():
        setattr(url, field, value)
    try:
        with transaction.atomic():
            url.save()
    except IntegrityError:
        raise Conflict(ALIAS_TAKEN) from None
    if tags:
        set_tags(url, tags)
    url.resubmitted = True
    return url


def set_tags(short_url: ShortURL, names: Iterable[str]) -> None:
    """Replace the URL's tags; a name that doesn't exist yet becomes a new tag."""
    tags = [Tag.objects.get_or_create(name=name.strip().lower())[0] for name in names]
    short_url.tags.set(tags)
