"""Hand a click to Celery without making the redirect wait or fail."""

import logging
from dataclasses import asdict

from kombu.exceptions import OperationalError

from shortener.services.clicks import ClickDetails
from shortener.tasks import track_click_task

logger = logging.getLogger(__name__)


def queue_click(url_id: int, details: ClickDetails) -> None:
    """Queue the click; with the broker down it is lost, not the redirect."""
    try:
        # No publish retries: a down broker would hold the redirect for seconds.
        track_click_task.apply_async((url_id,), asdict(details), retry=False)
    except OperationalError:
        logger.warning("Click lost: broker unreachable, url_id=%s", url_id)
