"""Clicks wait in RabbitMQ; Celery saves them at 20 clicks and every 5 s (Beat)."""

from typing import Any

import pytest
from kombu.exceptions import OperationalError

from shortener.models import ShortURL
from shortener.services.clicks import ClickDetails
from shortener.services.clicks.buffer import QUEUE, drain
from shortener.services.clicks.enqueue_click import enqueue_click
from shortener.tasks import enqueue_click_task, flush_clicks_task
from tests.helpers import make_url
from url_shortener import celery_app


def _click(url: ShortURL, n: int) -> None:
    """Click ``url`` once with a unique ``click_id``."""
    enqueue_click(url.pk, ClickDetails("127.0.0.1", "pytest", None, f"{n:032}"))


def _waiting() -> int:
    """Clicks in the queue now."""
    with celery_app.connection_for_write() as connection:
        return int(connection.SimpleQueue(QUEUE).qsize())


@pytest.mark.django_db
def test_the_20th_click_saves_the_batch() -> None:
    """19 clicks wait in the queue; the 20th runs the flush task (eager in tests)."""
    url = make_url()
    for n in range(19):
        _click(url, n)
    url.refresh_from_db()
    assert (url.click_count, _waiting()) == (0, 19)
    _click(url, 19)
    url.refresh_from_db()
    assert (url.click_count, _waiting()) == (20, 0)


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
def test_failed_save_keeps_the_clicks(monkeypatch: pytest.MonkeyPatch) -> None:
    """Database fails mid-flush → nothing acked, the clicks wait for the next flush."""
    url = make_url()
    for n in range(3):
        _click(url, n)

    def db_down(_batch: Any) -> None:
        """The bulk insert fails."""
        raise RuntimeError("db down")

    monkeypatch.setattr("shortener.services.clicks.buffer.flush_batch", db_down)
    with pytest.raises(RuntimeError):
        drain()
    monkeypatch.undo()
    assert drain() == 3
    url.refresh_from_db()
    assert url.click_count == 3


@pytest.mark.django_db
def test_broker_down_saves_the_click_at_once(monkeypatch: pytest.MonkeyPatch) -> None:
    """Can't publish to RabbitMQ → the request saves its click itself."""

    def down(*_: Any, **__: Any) -> None:
        """RabbitMQ refuses the task."""
        raise OperationalError("down")

    monkeypatch.setattr(enqueue_click_task, "apply_async", down)
    url = make_url()
    _click(url, 1)
    url.refresh_from_db()
    assert url.click_count == 1
