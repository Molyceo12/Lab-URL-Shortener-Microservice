"""Find a short URL in the database when the cache doesn't have it."""

import rest_framework.exceptions
from django.db.models import Q

from shortener.cache import set_missing
from shortener.models import ShortURL
from url_shortener.exceptions import Gone


def from_database(value: str) -> ShortURL:
    """The live URL: unknown (cached as missing) or off → 404, expired → 410."""
    short_url: ShortURL | None = ShortURL.objects.filter(
        Q(short_code=value) | Q(custom_alias=value)
    ).first()
    if short_url is None:
        set_missing(value)
        raise rest_framework.exceptions.NotFound("Short code not found.")
    if not short_url.is_active:
        raise rest_framework.exceptions.NotFound("Short code not found.")
    if short_url.is_expired:
        raise Gone("This short URL has expired.")
    return short_url
