"""Hand a click to Celery: the redirect doesn't wait for the click queue."""

import logging
from dataclasses import asdict

from django.db import transaction
from django.db.models import F
from kombu.exceptions import OperationalError

from shortener.models import Click, ShortURL
from shortener.services import geo
from shortener.services.clicks.click_details import ClickDetails
from shortener.tasks import enqueue_click_task

logger = logging.getLogger(__name__)


def enqueue_click(url_id: int, details: ClickDetails) -> None:
    """Send the click as a task; broker down → save it here so it isn't lost."""
    try:
        # No publish retries: a down broker would hold the redirect.
        enqueue_click_task.apply_async((url_id, asdict(details)), retry=False)
    except (OperationalError, OSError):
        logger.warning("Broker unreachable: saving the click for url_id=%s", url_id)
        save(url_id, details)


@transaction.atomic
def save(url_id: int, details: ClickDetails) -> None:
    """Save one click and add it to the URL's count."""
    country, city = (
        geo.locate(details.ip_address) if details.ip_address else (None, None)
    )
    Click.objects.create(url_id=url_id, country=country, city=city, **asdict(details))
    ShortURL.objects.filter(pk=url_id).update(click_count=F("click_count") + 1)
