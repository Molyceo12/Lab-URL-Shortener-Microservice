"""Clicks wait in Redis; Celery saves them at 20 clicks and every 5 s (Beat)."""

from typing import Any

import pytest
from kombu.exceptions import OperationalError
from redis.exceptions import RedisError

from shortener.models import ShortURL
from shortener.services.clicks import ClickDetails
from shortener.services.clicks.buffer import KEY, drain
from shortener.services.clicks.enqueue_click import enqueue_click
from shortener.tasks import flush_clicks_task
from tests.conftest import FakeRedis
from tests.helpers import make_url


def _click(url: ShortURL, n: int) -> None:
    """Click ``url`` once with a unique ``click_id``."""
    enqueue_click(url.pk, ClickDetails("127.0.0.1", "pytest", None, f"{n:032}"))


@pytest.mark.django_db
def test_the_20th_click_saves_the_batch(redis: FakeRedis) -> None:
    """19 clicks wait in Redis; the 20th runs the flush task (eager in tests)."""
    url = make_url()
    for n in range(19):
        _click(url, n)
    url.refresh_from_db()
    assert url.click_count == 0
    _click(url, 19)
    url.refresh_from_db()
    assert url.click_count == 20
    assert not redis.lists[KEY]


@pytest.mark.django_db
def test_beat_saves_a_small_batch() -> None:
    """Under 20 clicks nothing is saved until Beat runs the task."""
    url = make_url()
    for n in range(3):
        _click(url, n)
    assert flush_clicks_task() == 3
    url.refresh_from_db()
    assert url.click_count == 3


@pytest.mark.django_db
def test_redis_down_saves_the_click_at_once(
    redis: FakeRedis, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Can't push to Redis → the request saves its click itself."""

    def down(*_: Any) -> int:
        """Redis refuses the push."""
        raise RedisError("down")

    monkeypatch.setattr(redis, "rpush", down)
    url = make_url()
    _click(url, 1)
    url.refresh_from_db()
    assert url.click_count == 1


@pytest.mark.django_db
def test_broker_down_keeps_the_clicks_for_beat(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """Task not sent at 20 → clicks stay in Redis; the next flush saves them."""

    def down(*_: Any, **__: Any) -> None:
        """The broker refuses the task."""
        raise OperationalError("down")

    monkeypatch.setattr(flush_clicks_task, "apply_async", down)
    url = make_url()
    for n in range(20):
        _click(url, n)
    assert "Broker unreachable" in caplog.text
    assert drain() == 20
    url.refresh_from_db()
    assert url.click_count == 20
