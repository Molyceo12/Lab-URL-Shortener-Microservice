"""Celery tasks: the queued click and the nightly archive."""

from datetime import timedelta
from typing import Any
from unittest.mock import MagicMock

import pytest
from django.test import Client
from django.utils import timezone

from shortener.models import Click, ShortURL
from shortener.tasks import archive_expired_urls, track_click_task
from tests.helpers import expire, make_url


@pytest.mark.django_db
def test_redirect_queues_the_click(
    client: Client, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The redirect hands the click to the buffer, then 302."""
    url = make_url()
    send = MagicMock()
    monkeypatch.setattr("shortener.services.redirect.click_queue.add_click", send)
    response = client.get("/abc1234/", HTTP_USER_AGENT="pytest")
    assert response.status_code == 302
    send.assert_called_once()
    args, _ = send.call_args
    assert args[0] == url.pk
    assert args[1].ip_address == "127.0.0.1"
    assert args[1].user_agent == "pytest"
    assert args[1].referrer is None
    assert args[1].click_id is not None
    assert not Click.objects.exists()


@pytest.mark.django_db
def test_a_rerun_click_task_is_saved_once() -> None:
    """Same ``click_id`` twice (worker crashed before the ack) → one click."""
    url = make_url()
    for _ in range(2):
        track_click_task.delay(url.pk, "127.0.0.1", "pytest", None, "a" * 32)
    url.refresh_from_db()
    assert Click.objects.count() == 1
    assert url.click_count == 1


@pytest.mark.django_db
def test_same_click_id_on_two_urls_saves_both() -> None:
    """``click_id`` is unique per URL: a clash on another URL is still a click."""
    first, second = make_url("abc1234"), make_url("xyz9876")
    for url in (first, second):
        track_click_task.delay(url.pk, "127.0.0.1", "pytest", None, "c" * 32)
    assert Click.objects.count() == 2


@pytest.mark.django_db(transaction=True)
def test_racing_duplicate_click_is_logged_as_duplicate(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """Both runs pass the check at once; the unique rule stops the 2nd → duplicate."""
    url = make_url()
    track_click_task.delay(url.pk, "127.0.0.1", "pytest", None, "b" * 32)
    real_filter = Click.objects.filter
    misses = [True]  # only the service's check misses the saved click

    def racing_filter(**fields: Any) -> Any:
        """The first check finds nothing, as if the other run hadn't saved yet."""
        if misses:
            misses.pop()
            return MagicMock(exists=lambda: False)
        return real_filter(**fields)

    monkeypatch.setattr(Click.objects, "filter", racing_filter)
    track_click_task.delay(url.pk, "127.0.0.1", "pytest", None, "b" * 32)
    monkeypatch.undo()
    assert Click.objects.count() == 1
    url.refresh_from_db()
    assert url.click_count == 1
    assert "Click skipped" in caplog.text
    assert "no longer exists" not in caplog.text


@pytest.mark.django_db(transaction=True)
def test_click_on_a_deleted_url_is_dropped(caplog: pytest.LogCaptureFixture) -> None:
    """The URL is gone when the task runs: no click, a warning, no error."""
    track_click_task.delay(999, "127.0.0.1", "pytest", None)
    assert not Click.objects.exists()
    assert "Click dropped: url_id=999" in caplog.text


@pytest.mark.django_db
def test_archive_switches_off_only_expired_active_urls() -> None:
    """Active + expired → inactive; every other URL is untouched."""
    expired = make_url("old1111")
    expire(expired)
    future = make_url("new2222", expires_at=timezone.now() + timedelta(days=1))
    forever = make_url("all3333")
    off = make_url("off4444", is_active=False)
    expire(off)
    assert archive_expired_urls() == 1
    active = dict(ShortURL.objects.values_list("short_code", "is_active"))
    assert active == {
        expired.short_code: False,
        future.short_code: True,
        forever.short_code: True,
        off.short_code: False,
    }
