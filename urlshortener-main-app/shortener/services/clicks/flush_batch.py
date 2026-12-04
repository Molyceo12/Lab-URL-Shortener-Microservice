"""Save a batch of clicks with one bulk insert."""

import logging
from collections import Counter

from django.db import transaction
from django.db.models import F

from shortener.models import Click, ShortURL
from shortener.services import geo
from shortener.services.clicks.click_details import ClickDetails

logger = logging.getLogger(__name__)


@transaction.atomic
def flush_batch(batch: list[tuple[int, ClickDetails]]) -> None:
    """Save new clicks and add them to each URL's count; saved click_ids are skipped.

    A rare clash with a click saved at the same moment fails the whole batch, which
    the caller puts back: the next try skips that click.
    """
    saved = Click.objects.filter(
        click_id__in=[d.click_id for _, d in batch if d.click_id]
    ).values_list("url_id", "click_id")
    seen: set[tuple[int, str | None]] = {(u, str(c)) for u, c in saved}
    new: list[tuple[int, ClickDetails]] = []
    for url_id, details in batch:
        key = (url_id, details.click_id)
        if details.click_id and key in seen:
            continue
        seen.add(key)
        new.append((url_id, details))

    places = {d.ip_address: geo.locate(d.ip_address) for _, d in new if d.ip_address}
    Click.objects.bulk_create(
        Click(
            url_id=url_id,
            ip_address=d.ip_address,
            country=places.get(d.ip_address or "", (None, None))[0],
            city=places.get(d.ip_address or "", (None, None))[1],
            user_agent=d.user_agent,
            referrer=d.referrer,
            click_id=d.click_id,
        )
        for url_id, d in new
    )
    for url_id, count in Counter(url_id for url_id, _ in new).items():
        ShortURL.objects.filter(pk=url_id).update(click_count=F("click_count") + count)
    for url_id, d in new:
        country, city = places.get(d.ip_address or "", (None, None))
        logger.debug("Click on url_id=%s country=%s city=%s", url_id, country, city)
