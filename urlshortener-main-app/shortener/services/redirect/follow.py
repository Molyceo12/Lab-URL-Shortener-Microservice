"""The redirect itself: cache, then database, then buffer the click."""

from rest_framework.exceptions import NotFound
from rest_framework.request import Request

from shortener.cache import MISSING, CachedURL, get_cached, set_cached
from shortener.services.clicks import ClickDetails
from shortener.services.clicks.enqueue_click import enqueue_click
from shortener.services.redirect.database import from_database


def shorturl_redirect(value: str, request: Request) -> str:
    """The original URL for a code or alias; the click is buffered, not awaited."""
    cached = get_cached(value)
    if cached == MISSING:
        raise NotFound("Short code not found.")
    url: CachedURL | None = cached
    if url is None:
        short_url = from_database(value)
        set_cached(value, short_url)
        url = {"id": short_url.pk, "original_url": str(short_url.original_url)}
    enqueue_click(url["id"], ClickDetails.from_request(request))
    return url["original_url"]
