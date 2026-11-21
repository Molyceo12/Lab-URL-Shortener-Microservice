"""The short URL cache: TTL and forgetting keys."""

from datetime import timedelta
from typing import Any

import pytest
from django.utils import timezone

from shortener.models import ShortURL
from shortener.services.cache import (
    MAX_TTL,
    forget_url,
    forget_urls,
    get_cached,
    set_cached,
    ttl_for,
)
from tests.helpers import make_url


def _url(**fields: Any) -> ShortURL:
    """An unsaved short URL; the TTL only reads ``expires_at``."""
    return ShortURL(
        pk=1, original_url="https://example.com/", short_code="abc1234", **fields
    )


@pytest.mark.parametrize(
    ("expires_in", "expected"),
    [(None, MAX_TTL), (timedelta(days=3), MAX_TTL), (timedelta(hours=1), 3599)],
)
def test_ttl_is_one_day_or_until_expiry(
    expires_in: timedelta | None, expected: int
) -> None:
    """No or far expiry → one day; sooner expiry → seconds left, rounded down."""
    expires_at = timezone.now() + expires_in if expires_in else None
    assert ttl_for(_url(expires_at=expires_at)) == expected


def test_expired_url_is_not_cached() -> None:
    """A TTL of zero or less stores nothing."""
    set_cached("abc1234", _url(expires_at=timezone.now() - timedelta(seconds=1)))
    assert get_cached("abc1234") is None


@pytest.mark.django_db
def test_forget_url_clears_code_alias_and_old_alias(
    django_capture_on_commit_callbacks: Any,
) -> None:
    """All three keys go once the transaction commits."""
    url = make_url(custom_alias="new")
    for value in ("abc1234", "new", "old"):
        set_cached(value, url)
    with django_capture_on_commit_callbacks(execute=True):
        forget_url(url, old_alias="old")
    assert [get_cached(value) for value in ("abc1234", "new", "old")] == [None] * 3


@pytest.mark.django_db
def test_forget_urls_clears_every_row(django_capture_on_commit_callbacks: Any) -> None:
    """Codes and aliases of every URL in the queryset are forgotten."""
    urls = [make_url("aaa1111", custom_alias="a"), make_url("bbb2222")]
    for value, url in (("aaa1111", urls[0]), ("a", urls[0]), ("bbb2222", urls[1])):
        set_cached(value, url)
    with django_capture_on_commit_callbacks(execute=True):
        forget_urls(ShortURL.objects.all())
    assert [get_cached(value) for value in ("aaa1111", "a", "bbb2222")] == [None] * 3
