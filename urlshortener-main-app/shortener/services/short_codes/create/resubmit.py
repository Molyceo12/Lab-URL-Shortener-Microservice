"""Update an existing row when its owner submits it again."""

from collections.abc import Iterable
from typing import Any

from django.db import IntegrityError, transaction

from shortener.models import ShortURL
from shortener.services.short_codes.tags import set_tags
from shortener.utils.messages import ALIAS_TAKEN
from shortener.validations.tier import check_active_limit
from url_shortener.exceptions import Conflict


def resubmit(url: ShortURL, tags: Iterable[str], details: dict[str, Any]) -> ShortURL:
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
