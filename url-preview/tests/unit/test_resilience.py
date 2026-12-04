"""Retries with backoff and the per-domain circuit breaker."""

from typing import Any
from unittest.mock import MagicMock

import pytest
import requests
from redis.exceptions import ConnectionError as RedisConnectionError

from preview_app.exceptions import DomainUnavailable, FetchFailed
from preview_app.services import fetch_preview
from short_url_preview.network import circuit_breaker as breaker

PAGE = b"<html><head><title>Hi</title></head></html>"


def _page() -> Any:
    """A streamed 200 HTML response."""
    response = MagicMock()
    response.__enter__.return_value = response
    response.headers = {"Content-Type": "text/html"}
    response.raw.read.return_value = PAGE
    response.encoding = None
    response.is_redirect = False
    return response


def _status(code: int) -> Any:
    """A response whose ``raise_for_status`` raises for ``code``."""
    response = _page()
    error = requests.HTTPError(str(code), response=MagicMock(status_code=code))
    response.raise_for_status.side_effect = error
    return response


def test_transient_error_is_tried_3_times(monkeypatch: pytest.MonkeyPatch) -> None:
    """Site unreachable → 3 attempts, then ``FetchFailed``."""
    get = MagicMock(side_effect=requests.ConnectionError("down"))
    monkeypatch.setattr(requests, "get", get)
    with pytest.raises(FetchFailed):
        fetch_preview("https://a.io/")
    assert get.call_count == 3


def test_retry_recovers(monkeypatch: pytest.MonkeyPatch) -> None:
    """A 503 then a page → the preview comes back."""
    monkeypatch.setattr(requests, "get", MagicMock(side_effect=[_status(503), _page()]))
    assert fetch_preview("https://a.io/")["title"] == "Hi"


def test_4xx_is_not_retried_or_counted(monkeypatch: pytest.MonkeyPatch) -> None:
    """A 404 won't change on retry: one attempt each, and 3 of them don't open."""
    get = MagicMock(return_value=_status(404))
    monkeypatch.setattr(requests, "get", get)
    for _ in range(3):
        with pytest.raises(FetchFailed):
            fetch_preview("https://a.io/missing")
    assert get.call_count == 3
    monkeypatch.setattr(requests, "get", MagicMock(return_value=_page()))
    assert fetch_preview("https://a.io/")["title"] == "Hi"


def test_failing_domain_opens_its_circuit(monkeypatch: pytest.MonkeyPatch) -> None:
    """3 failed fetches → ``a.io`` gets 503 without a request; ``b.io`` still works."""
    monkeypatch.setattr(
        requests, "get", MagicMock(side_effect=requests.ConnectionError("down"))
    )
    for _ in range(3):
        with pytest.raises((FetchFailed, DomainUnavailable)):
            fetch_preview("https://a.io/")
    get = MagicMock(return_value=_page())
    monkeypatch.setattr(requests, "get", get)
    with pytest.raises(DomainUnavailable):
        fetch_preview("https://a.io/")
    get.assert_not_called()
    assert fetch_preview("https://b.io/")["title"] == "Hi"


def test_redis_down_opens_the_circuit(monkeypatch: pytest.MonkeyPatch) -> None:
    """Redis unreachable → the circuit is open: 503, the site isn't requested."""

    def redis_down() -> None:
        """Redis can't be reached."""
        raise RedisConnectionError("down")

    monkeypatch.setattr(breaker.redis_client, "ping", redis_down)
    get = MagicMock(return_value=_page())
    monkeypatch.setattr(requests, "get", get)
    with pytest.raises(DomainUnavailable):
        fetch_preview("https://a.io/")
    get.assert_not_called()
