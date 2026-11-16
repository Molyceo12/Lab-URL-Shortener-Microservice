"""Follow a short URL: find it, check it, record the visit."""

from django.db.models import Q
from rest_framework.exceptions import NotFound
from rest_framework.request import Request

from shortener.models import ShortURL
from shortener.services.clicks import record_click
from url_shortener.exceptions import Gone


def follow(short_code: str, request: Request) -> str:
    """The original URL for a code or alias; the visit is saved as a click.

    Unknown or switched off → 404, expired → 410.
    """
    short_url = ShortURL.objects.filter(
        Q(short_code=short_code) | Q(custom_alias=short_code)
    ).first()
    if short_url is None or not short_url.is_active:
        raise NotFound("Short code not found.")
    if short_url.is_expired:
        raise Gone("This short URL has expired.")
    record_click(short_url, request)
    return str(short_url.original_url)
