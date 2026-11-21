"""Record a visit to a short URL."""

import logging
from typing import TypedDict

from django.db import transaction
from django.db.models import F
from rest_framework.request import Request

from shortener.models import Click, ShortURL
from shortener.services.geo import locate

logger = logging.getLogger(__name__)


class ClickDetails(TypedDict):
    """Plain values from the request: a Celery task can't take the request."""

    ip_address: str | None
    user_agent: str
    referrer: str | None


def click_details(request: Request) -> ClickDetails:
    """The visitor's IP, user agent and referrer.

    The IP comes from ``REMOTE_ADDR`` only: ``X-Forwarded-For`` is sent by the
    client, so it can be faked.
    """
    return {
        "ip_address": request.META.get("REMOTE_ADDR") or None,
        "user_agent": request.META.get("HTTP_USER_AGENT", ""),
        "referrer": (request.META.get("HTTP_REFERER") or "")[:2048] or None,
    }


@transaction.atomic
def record_click(
    url_id: int, ip_address: str | None, user_agent: str, referrer: str | None
) -> None:
    """Save a ``Click`` and add 1 to ``click_count``.

    ``F()`` adds 1 in the database, so two clicks at the same moment both count.
    Country and city come from the IP (DB-IP Lite).
    """
    country, city = locate(ip_address)
    Click.objects.create(
        url_id=url_id,
        ip_address=ip_address,
        country=country,
        city=city,
        user_agent=user_agent,
        referrer=referrer,
    )
    logger.info(
        "Click on url_id=%s from ip=%s country=%s city=%s referrer=%s",
        url_id,
        ip_address,
        country,
        city,
        referrer,
    )
    ShortURL.objects.filter(pk=url_id).update(click_count=F("click_count") + 1)
