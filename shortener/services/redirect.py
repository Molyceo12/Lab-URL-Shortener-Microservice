"""Follow a short URL: Redis first, the database on a miss; the click goes to Celery."""

import logging
from collections.abc import Callable
from dataclasses import asdict
from typing import Any

from django.db.models import Q
from kombu.exceptions import OperationalError
from rest_framework.exceptions import NotFound
from rest_framework.request import Request

from shortener.cache import MISSING, CachedURL, get_cached, set_cached, set_missing
from shortener.models import ShortURL
from shortener.services.clicks import ClickDetails
from shortener.tasks import track_click_task
from url_shortener.exceptions import Gone
from url_shortener.utils.concurrency import run_together

logger = logging.getLogger(__name__)


def _from_database(value: str) -> ShortURL:
    """The live URL: unknown (cached as missing) or off → 404, expired → 410."""
    short_url: ShortURL | None = ShortURL.objects.filter(
        Q(short_code=value) | Q(custom_alias=value)
    ).first()
    if short_url is None:
        set_missing(value)
        raise NotFound("Short code not found.")
    if not short_url.is_active:
        raise NotFound("Short code not found.")
    if short_url.is_expired:
        raise Gone("This short URL has expired.")
    return short_url


def shorturl_redirect(value: str, request: Request) -> str:
    """The original URL for a code or alias; the click is queued, not awaited.

    On a miss, caching and queuing the click both wait on Redis, so they run together.
    """
    cached = get_cached(value)
    if cached == MISSING:
        raise NotFound("Short code not found.")
    url: CachedURL | None = cached
    details = ClickDetails.from_request(request)
    jobs: list[Callable[[], Any]] = []
    if url is None:
        short_url = _from_database(value)
        url = {"id": short_url.pk, "original_url": str(short_url.original_url)}
        jobs.append(lambda: set_cached(value, short_url))
    url_id = url["id"]
    jobs.append(lambda: _queue_click(url_id, details))
    run_together(*jobs)
    return url["original_url"]


def _queue_click(url_id: int, details: ClickDetails) -> None:
    """Queue the click; with the broker down it is lost, not the redirect."""
    try:
        # No publish retries: a down broker would hold the redirect for seconds.
        track_click_task.apply_async((url_id,), asdict(details), retry=False)
    except OperationalError:
        logger.warning("Click lost: broker unreachable, url_id=%s", url_id)
