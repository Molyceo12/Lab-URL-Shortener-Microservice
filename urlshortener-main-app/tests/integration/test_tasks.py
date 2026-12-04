"""Celery tasks: the redirect hands off the click, and the nightly archive."""

from datetime import timedelta
from unittest.mock import MagicMock

import pytest
from django.test import Client
from django.utils import timezone

from shortener.models import Click, ShortURL
from shortener.tasks import archive_expired_urls
from tests.helpers import expire, make_url


@pytest.mark.django_db
def test_redirect_queues_the_click(
    client: Client, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The redirect hands the click to the buffer, then 302."""
    url = make_url()
    send = MagicMock()
    monkeypatch.setattr("shortener.services.redirect.follow.enqueue_click", send)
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
