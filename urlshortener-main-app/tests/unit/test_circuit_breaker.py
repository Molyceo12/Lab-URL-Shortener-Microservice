"""Unit tests for the fail-open circuit breaker."""

import importlib
from unittest.mock import MagicMock

import pytest
from django_redis.exceptions import ConnectionInterrupted
from pybreaker import STATE_CLOSED, STATE_OPEN
from redis.exceptions import RedisError

from shortener.cache import (
    CircuitBreaker,
    breaker,
    call_cache,
    get_cached,
    set_cached,
    set_missing,
)
from shortener.cache.forget import forget
from shortener.models import ShortURL
from shortener.services.clicks import ClickDetails
from shortener.services.clicks.add_click import add_click
from shortener.signals import _forget_again


def test_breaker_opens_and_closes() -> None:
    """Closed → open via ``open()`` → closed via ``close()``."""
    cb = CircuitBreaker(reset_timeout=30.0)

    assert cb.current_state == STATE_CLOSED
    cb.open()
    assert cb.current_state == STATE_OPEN
    cb.close()
    assert cb.current_state == STATE_CLOSED


def test_call_cache_returns_default_when_open() -> None:
    """When open, ``call_cache`` returns the default without calling the action."""
    breaker.open()

    action = MagicMock(side_effect=RuntimeError("should not run"))
    result = call_cache(action, "default")
    assert result == "default"
    action.assert_not_called()
    breaker.close()


def test_call_cache_runs_action_when_closed() -> None:
    """When closed, ``call_cache`` runs the action and returns its result."""
    CircuitBreaker(reset_timeout=30.0)

    action = MagicMock(return_value="ok")
    result = call_cache(action, "default")
    assert result == "ok"
    action.assert_called_once()


@pytest.mark.parametrize(
    "exc",
    [RedisError("timeout"), ConnectionInterrupted("timeout", parent=None)],
)
def test_cache_helpers_trip_breaker_and_skip_when_open(
    monkeypatch: pytest.MonkeyPatch, exc: Exception
) -> None:
    """A cache error trips the breaker; later cache calls skip Redis."""
    fake_cache = MagicMock()
    fake_cache.get.side_effect = exc
    monkeypatch.setattr("shortener.cache.store.cache", fake_cache)
    monkeypatch.setattr("shortener.cache.forget.cache", fake_cache)

    breaker.open()

    assert get_cached("abc1234") is None
    assert breaker.current_state == STATE_OPEN
    fake_cache.get.assert_not_called()

    breaker.close()

    url = ShortURL(pk=1, original_url="https://example.com/", short_code="abc1234")
    set_cached("abc1234", url)
    set_missing("missing1")
    forget("abc1234")

    fake_cache.set.assert_called()
    fake_cache.delete_many.assert_called_once()


def test_add_click_flushes_at_batch_size(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The 20th click in Redis asks Celery to save the batch, once."""
    flush_task = MagicMock()
    # The package exports functions named like its modules, so get the module.
    add_click_module = importlib.import_module("shortener.services.clicks.add_click")
    monkeypatch.setattr(add_click_module.flush_clicks_task, "apply_async", flush_task)
    details = ClickDetails(
        ip_address="127.0.0.1", user_agent="", referrer=None, click_id="c1"
    )

    for _ in range(20):
        add_click(1, details)

    flush_task.assert_called_once_with(retry=False)


def test_forget_again_skips_when_open(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """``_forget_again`` skips while the breaker is open."""
    breaker.open()

    send = MagicMock()
    monkeypatch.setattr("shortener.signals.forget_again_task.apply_async", send)

    _forget_again("abc1234")

    send.assert_not_called()
