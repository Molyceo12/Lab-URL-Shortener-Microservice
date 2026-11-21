"""Follow a short URL: Redis first, the database on a miss, then record the visit."""

from django.db import IntegrityError
from django.db.models import Q
from rest_framework.exceptions import NotFound
from rest_framework.request import Request

from shortener.models import ShortURL
from shortener.services.cache import CachedURL, get_cached, set_cached
from shortener.services.clicks import record_click
from url_shortener.exceptions import Gone


def _from_database(value: str) -> CachedURL:
    """Look the code or alias up in the database and cache it.

    Unknown or switched off → 404, expired → 410; those are never cached.
    """
    short_url = ShortURL.objects.filter(
        Q(short_code=value) | Q(custom_alias=value)
    ).first()
    if short_url is None or not short_url.is_active:
        raise NotFound("Short code not found.")
    if short_url.is_expired:
        raise Gone("This short URL has expired.")
    set_cached(value, short_url)
    return {"id": short_url.pk, "original_url": str(short_url.original_url)}


def follow(value: str, request: Request) -> str:
    """The original URL for a code or alias; the visit is saved as a click.

    A cached URL is active and not expired: its key dies at ``expires_at`` and
    is deleted on every change.
    """
    url = get_cached(value) or _from_database(value)
    try:
        record_click(url["id"], request)
    except IntegrityError:
        # The owner deleted the URL between our lookup and the click's save.
        raise NotFound("Short code not found.") from None
    return url["original_url"]
