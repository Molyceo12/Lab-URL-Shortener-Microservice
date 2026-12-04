"""Celery tasks."""

import logging
from typing import Any

import pybreaker
from celery import shared_task
from django.db import OperationalError
from django.utils import timezone

from shortener.cache.forget import forget
from shortener.models import ShortURL
from shortener.services.clicks.buffer import BATCH_SIZE, drain, push
from shortener.services.clicks.click_details import ClickDetails
from url_shortener.network.circuit_breaker import build_breaker

logger = logging.getLogger(__name__)

# After 3 failed saves, stop trying the database for 30 s.
db_breaker = build_breaker("database", cooldown=30, fail_max=3)


@shared_task
def archive_expired_urls() -> int:
    """Switch off expired URLs (nightly, by Beat)."""
    expired = ShortURL.objects.filter(is_active=True, expires_at__lte=timezone.now())
    count = expired.update(is_active=False)
    logger.info("Archived %s expired short URLs", count)
    return count


@shared_task
def forget_again_task(*values: str | None) -> None:
    """Delete the cache again a few seconds after a change."""
    forget(*values)


@shared_task(autoretry_for=(OperationalError,), retry_backoff=True, max_retries=3)
def flush_clicks_task() -> int:
    """Save all waiting clicks; database down → they wait in RabbitMQ."""
    try:
        saved = db_breaker.call(drain)
    except pybreaker.CircuitBreakerError:
        return 0
    if saved:
        logger.info("Saved %s buffered clicks", saved)
    return saved


@shared_task
def enqueue_click_task(url_id: int, details: dict[str, Any]) -> None:
    """Queue one click; save the batch at 20."""
    if push(url_id, ClickDetails(**details)) >= BATCH_SIZE:
        flush_clicks_task()
