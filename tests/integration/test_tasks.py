"""Celery tasks: the queued click and the nightly archive."""

from unittest.mock import MagicMock

import pytest
from django.test import Client

from shortener.models import Click
from shortener.tasks import track_click_task
from tests.helpers import make_url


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
