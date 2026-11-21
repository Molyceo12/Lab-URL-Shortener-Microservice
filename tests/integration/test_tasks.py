"""Celery tasks: the queued click and the nightly archive."""

from datetime import timedelta
from typing import Any
from unittest.mock import MagicMock

import pytest
from django.test import Client
from django.utils import timezone

from shortener.models import Click, ShortURL
from shortener.services.cache import get_cached, set_cached
from shortener.tasks import archive_expired_urls, track_click_task
from tests.helpers import expire, make_url


@pytest.mark.django_db
def test_redirect_queues_the_click(
    client: Client, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The redirect hands the click to Celery with plain values, then 302."""
    url = make_url()
    delay = MagicMock()
    monkeypatch.setattr("shortener.services.redirect.track_click_task.delay", delay)
    response = client.get("/abc1234/", HTTP_USER_AGENT="pytest")
    assert response.status_code == 302
    delay.assert_called_once_with(
        url.pk, ip_address="127.0.0.1", user_agent="pytest", referrer=None
    )
    assert not Click.objects.exists()


@pytest.mark.django_db(transaction=True)
def test_click_on_a_deleted_url_is_dropped(caplog: pytest.LogCaptureFixture) -> None:
    """The URL is gone when the task runs: no click, a warning, no error."""
    track_click_task.delay(999, "127.0.0.1", "pytest", None)
    assert not Click.objects.exists()
    assert "Click dropped: url_id=999" in caplog.text


@pytest.mark.django_db
def test_archive_switches_off_only_expired_active_urls(
    django_capture_on_commit_callbacks: Any,
) -> None:
    """Active + expired → inactive and uncached; every other URL is untouched."""
    expired = make_url("old1111", custom_alias="old")
    set_cached("old1111", expired)
    set_cached("old", expired)
    assert get_cached("old") is not None
    expire(expired)
    future = make_url("new2222", expires_at=timezone.now() + timedelta(days=1))
    forever = make_url("all3333")
    off = make_url("off4444", is_active=False)
    expire(off)
    with django_capture_on_commit_callbacks(execute=True):
        assert archive_expired_urls() == 1
    active = dict(ShortURL.objects.values_list("short_code", "is_active"))
    assert active == {
        expired.short_code: False,
        future.short_code: True,
        forever.short_code: True,
        off.short_code: False,
    }
    assert get_cached("old1111") is None
    assert get_cached("old") is None
