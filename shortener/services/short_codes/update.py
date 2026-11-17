"""Save changes to one of the owner's short URLs."""

from collections.abc import Iterable
from typing import Any

from django.db import IntegrityError, transaction

from shortener.models import ShortURL
from shortener.services.short_codes.tags import set_tags
from shortener.utils.messages import ALIAS_TAKEN
from shortener.validations.tier import check_active_limit
from shortener.validations.url import check_not_duplicate
from url_shortener.exceptions import Conflict


def update_short_url(
    url: ShortURL, *, user: Any, tags: Iterable[str] | None = None, **details: Any
) -> ShortURL:
    """Save the details sent, then the tags; the Free limit is checked under a lock.

    The lock and the save share one transaction, so two changes at the same
    moment can't both pass the limit.
    """
    try:
        with transaction.atomic():
            check_active_limit(user, url, details.get("is_active"))
            for field, value in details.items():
                setattr(url, field, value)
            url.save()
    except IntegrityError:
        # Another request took the alias (or long URL) after the checks ran.
        check_not_duplicate(url, details.get("original_url"))
        raise Conflict(ALIAS_TAKEN) from None
    if tags is not None:
        set_tags(url, tags)
    return url
