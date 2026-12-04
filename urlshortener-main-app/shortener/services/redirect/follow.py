"""The redirect itself: cache, then database, then buffer the click."""

from rest_framework.exceptions import NotFound
from rest_framework.request import Request

from shortener.cache import MISSING, CachedURL, get_cached
from shortener.services.clicks import ClickDetails
from shortener.services.clicks.enqueue_click import enqueue_click
from shortener.services.redirect.refill import refill_once


def shorturl_redirect(value: str, request: Request) -> str:
    """The original URL for a code or alias; the click is buffered, not awaited."""
    cached = get_cached(value)
    if cached == MISSING:
        raise NotFound("Short code not found.")
    url: CachedURL = cached if cached is not None else refill_once(value)
    enqueue_click(url["id"], ClickDetails.from_request(request))
    return url["original_url"]
