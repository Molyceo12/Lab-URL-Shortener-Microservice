"""Click numbers for one short URL, counted by the database."""

from dataclasses import dataclass
from typing import Any

from django.db.models import Count
from django.db.models.functions import TruncDate

from shortener.models import ShortURL

TOP_REFERRERS = 10


@dataclass(frozen=True)
class UrlAnalytics:
    """Total clicks, clicks per day (oldest first), per country and per referrer."""

    short_code: str
    click_count: int
    clicks_per_day: list[dict[str, Any]]
    clicks_by_country: list[dict[str, Any]]
    top_referrers: list[dict[str, Any]]


def clicks_by_country(url: ShortURL) -> list[dict[str, Any]]:
    """Clicks per country, most first, counted in SQL (one ``GROUP BY`` query)."""
    totals = url.clicks.values("country").annotate(total=Count("id"))
    return list(totals.order_by("-total", "country"))


def url_analytics(url: ShortURL) -> UrlAnalytics:
    """Count the clicks of ``url`` in SQL: one ``GROUP BY`` per list."""
    per_day = list(
        url.clicks.annotate(day=TruncDate("clicked_at"))
        .values("day")
        .annotate(total=Count("id"))
        .order_by("day")
    )
    return UrlAnalytics(
        short_code=str(url.short_code),
        click_count=url.click_count,
        clicks_per_day=per_day,
        clicks_by_country=clicks_by_country(url),
        top_referrers=list(
            url.clicks.exclude(referrer__isnull=True)
            .values("referrer")
            .annotate(total=Count("id"))
            .order_by("-total", "referrer")[:TOP_REFERRERS]
        ),
    )
