"""Record a visit to a short URL."""

import logging
import uuid
from dataclasses import dataclass

from django.db import transaction
from django.db.models import F
from rest_framework.request import Request

from shortener.models import Click, ShortURL
from shortener.services.geo import locate

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ClickDetails:
    """Plain values from the request: a Celery task can't take the request."""

    ip_address: str | None
    user_agent: str
    referrer: str | None
    click_id: str

    @classmethod
    def from_request(cls, request: Request) -> "ClickDetails":
        """The IP comes from ``REMOTE_ADDR`` only: ``X-Forwarded-For`` can be faked."""
        return cls(
            ip_address=request.META.get("REMOTE_ADDR") or None,
            user_agent=request.META.get("HTTP_USER_AGENT", ""),
            referrer=(request.META.get("HTTP_REFERER") or "")[:2048] or None,
            click_id=str(uuid.uuid4()),
        )


@transaction.atomic
def record_click(
    url_id: int,
    ip_address: str | None,
    user_agent: str,
    referrer: str | None,
    click_id: str | None = None,
) -> None:
    """Save a ``Click`` and add 1 to ``click_count``; a ``click_id`` already saved
    is skipped.

    ``F()`` adds 1 in the database, so two clicks at the same moment both count.
    Country and city come from the IP (MaxMind GeoLite2).
    """
    if click_id and Click.objects.filter(url_id=url_id, click_id=click_id).exists():
        logger.warning("Click skipped: click_id=%s already saved", click_id)
        return
    country, city = locate(ip_address)
    Click.objects.create(
        click_id=click_id,
        url_id=url_id,
        ip_address=ip_address,
        country=country,
        city=city,
        user_agent=user_agent,
        referrer=referrer,
    )
    # DEBUG and no IP: one line per click is heavy, and the IP is personal data.
    logger.debug(
        "Click on url_id=%s country=%s city=%s referrer=%s",
        url_id,
        country,
        city,
        referrer,
    )
    ShortURL.objects.filter(pk=url_id).update(click_count=F("click_count") + 1)
