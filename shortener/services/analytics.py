"""Click numbers for one short URL, counted by the database."""

from dataclasses import dataclass
from typing import Any

from django.db.models import Count
from django.db.models.functions import TruncDate

from shortener.models import ShortURL
from url_shortener.utils.concurrency import run_together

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


def clicks_per_day(url: ShortURL) -> list[dict[str, Any]]:
    """Clicks per day, oldest first."""
    per_day = url.clicks.annotate(day=TruncDate("clicked_at")).values("day")
    return list(per_day.annotate(total=Count("id")).order_by("day"))


def top_referrers(url: ShortURL) -> list[dict[str, Any]]:
    """The sites that sent the most clicks."""
    referrers = url.clicks.exclude(referrer__isnull=True).values("referrer")
    totals = referrers.annotate(total=Count("id")).order_by("-total", "referrer")
    return list(totals[:TOP_REFERRERS])


def url_analytics(url: ShortURL) -> UrlAnalytics:
    """The three counts don't depend on each other, so they run at the same time."""
    per_day, by_country, referrers = run_together(
        lambda: clicks_per_day(url),
        lambda: clicks_by_country(url),
        lambda: top_referrers(url),
    )
    return UrlAnalytics(
        short_code=str(url.short_code),
        click_count=url.click_count,
        clicks_per_day=per_day,
        clicks_by_country=by_country,
        top_referrers=referrers,
    )
