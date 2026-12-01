"""Persist one batch of clicks with a single bulk insert."""

import logging

from django.db import IntegrityError, transaction
from django.db.models import F

from shortener.models import Click, ShortURL
from shortener.services import clicks
from shortener.services.clicks.click_details import ClickDetails

logger = logging.getLogger(__name__)


def _new_entries(
    batch: list[tuple[int, ClickDetails]],
) -> list[tuple[int, ClickDetails]]:
    """The batch without repeats and without clicks whose ``click_id`` is saved."""
    seen: set[tuple[int, str | None]] = set()
    new_entries: list[tuple[int, ClickDetails]] = []
    for url_id, details in batch:
        key = (url_id, details.click_id)
        if key in seen:
            continue
        seen.add(key)
        if (
            details.click_id is not None
            and Click.objects.filter(url_id=url_id, click_id=details.click_id).exists()
        ):
            logger.warning("Click skipped: click_id=%s already saved", details.click_id)
            continue
        new_entries.append((url_id, details))
    return new_entries


def _insert(new_clicks: list[Click]) -> list[Click]:
    """Save in bulk; on a clash, one by one so only the clashing click is skipped."""
    try:
        with transaction.atomic():
            Click.objects.bulk_create(new_clicks)
        return new_clicks
    except IntegrityError:
        saved: list[Click] = []
        for click in new_clicks:
            try:
                with transaction.atomic():
                    click.save()
                saved.append(click)
            except IntegrityError:
                logger.warning(
                    "Click skipped: click_id=%s already saved", click.click_id
                )
        return saved


@transaction.atomic
def flush_batch(batch: list[tuple[int, ClickDetails]]) -> None:
    """Persist one batch of clicks with a single bulk insert."""
    new_entries = _new_entries(batch)
    if not new_entries:
        return

    ip_geo: dict[str, tuple[str | None, str | None]] = {}
    for _, details in new_entries:
        if details.ip_address and details.ip_address not in ip_geo:
            ip_geo[details.ip_address] = clicks.locate(details.ip_address)

    new_clicks = [
        Click(
            url_id=url_id,
            ip_address=details.ip_address,
            country=ip_geo.get(details.ip_address or "", (None, None))[0],
            city=ip_geo.get(details.ip_address or "", (None, None))[1],
            user_agent=details.user_agent,
            referrer=details.referrer,
            click_id=details.click_id,
        )
        for url_id, details in new_entries
    ]

    counts: dict[int, int] = {}
    for click in _insert(new_clicks):
        counts[click.url_id] = counts.get(click.url_id, 0) + 1

    for url_id, count in counts.items():
        ShortURL.objects.filter(pk=url_id).update(click_count=F("click_count") + count)

    for url_id, details in new_entries:
        geo = ip_geo.get(details.ip_address or "", (None, None))
        logger.debug(
            "Click on url_id=%s country=%s city=%s referrer=%s",
            url_id,
            geo[0],
            geo[1],
            details.referrer,
        )
