"""Queue clicks in memory; flushes to the DB in bulk (20 clicks or 5 seconds)."""

import logging

from shortener.services.clicks import ClickDetails, add_click

logger = logging.getLogger(__name__)


def queue_click(url_id: int, details: ClickDetails) -> None:
    """Buffer the click; it is written to the DB in bulk, never lost to Redis/Celery."""
    add_click(url_id, details)
