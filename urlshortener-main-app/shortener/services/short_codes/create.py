"""Create a short URL, or update the owner's row when they already have it."""

from collections.abc import Iterable
from typing import Any

from django.db import IntegrityError, transaction

from shortener.clients.preview import fetch_preview
from shortener.models import ShortURL
from shortener.services.short_codes.codes import code_for
from shortener.services.short_codes.tags import set_tags
from shortener.utils.messages import ALIAS_TAKEN
from shortener.validations.tier import check_active_limit
from url_shortener.exceptions import Conflict

# Preview fields and their column lengths on ShortURL.
PREVIEW_FIELDS = {"title": 200, "description": 500, "favicon": 2048}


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
    check_active_limit(owner, None, details)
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
    _add_preview(url)
    return url


def _add_preview(url: ShortURL) -> None:
    """Fill the empty title, description and favicon from the preview service."""
    preview = fetch_preview(url.original_url)
    if preview is None:
        return
    filled = []
    for field, limit in PREVIEW_FIELDS.items():
        value = preview.get(field)
        if value and not getattr(url, field):
            setattr(url, field, value[:limit])
            filled.append(field)
    if filled:
        url.save(update_fields=filled)


def _owners_row(owner: Any, original_url: str) -> ShortURL | None:
    """The owner's row for this long URL, if there is one."""
    row: ShortURL | None = ShortURL.objects.filter(
        owner=owner, original_url=original_url
    ).first()
    return row


def _resubmit(url: ShortURL, tags: Iterable[str], details: dict[str, Any]) -> ShortURL:
    """Save the details sent on the owner's existing row; mark it as resubmitted."""
    check_active_limit(url.owner, url, details)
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
