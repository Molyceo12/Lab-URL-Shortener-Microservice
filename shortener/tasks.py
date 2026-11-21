"""Background work run by the Celery worker."""

import logging

from celery import shared_task
from django.db import IntegrityError, OperationalError

from shortener.services.clicks import record_click

logger = logging.getLogger(__name__)


# Celery ships no type hints, so mypy can't check the decorator.
@shared_task(  # type: ignore[untyped-decorator]
    autoretry_for=(OperationalError,), retry_backoff=True, max_retries=3
)
def track_click_task(
    url_id: int, ip_address: str | None, user_agent: str, referrer: str | None
) -> None:
    """Save one click (write-behind: the redirect doesn't wait for it).

    Database unreachable → retried after 1s, 2s, 4s. URL deleted before the task
    ran → the click is dropped: retrying can't bring the URL back.
    """
    try:
        record_click(url_id, ip_address, user_agent, referrer)
    except IntegrityError:
        logger.warning("Click dropped: url_id=%s no longer exists", url_id)
