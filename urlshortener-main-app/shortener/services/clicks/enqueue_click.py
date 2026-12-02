"""Queue a click in Redis; every 20th click asks Celery to save the batch."""

import logging

from kombu.exceptions import OperationalError
from redis.exceptions import RedisError

from shortener.services.clicks.buffer import BATCH_SIZE, push
from shortener.services.clicks.click_details import ClickDetails
from shortener.services.clicks.flush_batch import flush_batch
from shortener.tasks import flush_clicks_task

logger = logging.getLogger(__name__)


def enqueue_click(url_id: int, details: ClickDetails) -> None:
    """Push the click; a full batch → flush task now (Beat also flushes every 5 s)."""
    try:
        waiting = push(url_id, details)
    except RedisError:
        logger.warning("Redis unreachable: saving the click for url_id=%s", url_id)
        flush_batch([(url_id, details)])
        return
    if waiting % BATCH_SIZE == 0:
        try:
            # No publish retries: a down broker would hold the redirect.
            flush_clicks_task.apply_async(retry=False)
        except OperationalError:
            logger.warning("Broker unreachable: Beat will save the clicks later")
