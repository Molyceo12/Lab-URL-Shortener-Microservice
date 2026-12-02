"""Background work run by the Celery worker."""

import logging

from celery import shared_task
from django.db import IntegrityError, OperationalError
from django.utils import timezone

from shortener.cache.forget import forget
from shortener.models import Click, ShortURL
from shortener.services.clicks.buffer import drain
from shortener.services.clicks.click_details import ClickDetails
from shortener.services.clicks.flush_batch import flush_batch

logger = logging.getLogger(__name__)


@shared_task(autoretry_for=(OperationalError,), retry_backoff=True, max_retries=3)
def track_click_task(
    url_id: int,
    ip_address: str | None,
    user_agent: str,
    referrer: str | None,
    click_id: str | None = None,
) -> None:
    """Save one click in bulk (write-behind: the redirect doesn't wait for it).

    Database unreachable → retried after 1s, 2s, 4s. URL deleted before the task
    ran → the click is dropped: retrying can't bring the URL back. Run twice with
    one ``click_id`` (crash before the ack) → saved once.
    """
    details = ClickDetails(ip_address, user_agent or "", referrer, click_id)
    try:
        flush_batch([(url_id, details)])
    except IntegrityError:
        # Two runs at once can both pass the click_id check; the unique rule stops one.
        if click_id and Click.objects.filter(url_id=url_id, click_id=click_id).exists():
            logger.warning("Click skipped: click_id=%s already saved", click_id)
        else:
            logger.warning("Click dropped: url_id=%s no longer exists", url_id)


@shared_task
def archive_expired_urls() -> int:
    """Switch off every active URL whose expiry has passed (Beat runs it nightly).

    The rows stay, with their clicks; only ``is_active`` changes. Their cache keys
    already died at ``expires_at`` (see ``ttl_for``).
    """
    expired = ShortURL.objects.filter(is_active=True, expires_at__lte=timezone.now())
    count = expired.update(is_active=False)
    logger.info("Archived %s expired short URLs", count)
    return count


@shared_task
def forget_again_task(*values: str | None) -> None:
    """Second delete, a few seconds after a change: drops an old address a racing
    redirect cached between its database read and the first delete."""
    forget(*values)


@shared_task(autoretry_for=(OperationalError,), retry_backoff=True, max_retries=3)
def flush_clicks_task() -> int:
    """Save every click waiting in Redis (at 20 clicks, and by Beat every 5 s)."""
    saved = drain()
    if saved:
        logger.info("Saved %s buffered clicks", saved)
    return saved
